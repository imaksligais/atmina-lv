# Rīku atsauce — atmina analīzes funkcijas

_Visas funkcijas, ko var izsaukt analīzes sesijas laikā._

---

## 1. Analīzes pipeline

### get_pending_politicians(days=1) → list[dict]
**Avots:** `src/analyze.py`
Atgriež politiķus, kam ir jauni dokumenti kopš pēdējās analīzes.
```python
from src.analyze import get_pending_politicians
pending = get_pending_politicians(days=1)
for p in pending: print(f"{p['name']} ({p['party']}): {p['doc_count']} docs")
```

### get_politician_documents(pid, days=1, max_results=20) → list[dict]
**Avots:** `src/analyze.py`
Atgriež nesenos dokumentus politiķim divās joslās (`platform='vestnesis'` izslēgts):
- **Pirmā josla:** `role='subject'` saites ar `reviewed_at IS NULL` (vēl neapskatītie dokumenti).
- **Otrā josla:** citēti `mentioned` runātāji, kuru junction rinda vēl nav apstrādāta (`extracted_at IS NULL`; `src/quoted_speaker.py::pending_quoted_mentioned`). Dokumenta `reviewed_at` šeit apzināti netiek skatīts. Šīs rindas nes `role='mentioned'` un `quoted_mentioned_lane=True`, un tās aizpilda tikai to `max_results` daļu, kas paliek pēc pirmās joslas.

Saturs saīsināts līdz ~2000 vārdiem. Ja rindā ir vairāk dokumentu nekā `max_results`, uz stderr tiek izvadīts brīdinājums, un katrs atgrieztais dokuments nes `queue_total`.
```python
from src.analyze import get_politician_documents
docs = get_politician_documents(pid=42, days=1)
```

### get_existing_claims(pid, days=90, claim_types=("position", "commentary"), stated_around=None) → list[dict]
**Avots:** `src/analyze.py`
Atgriež esošos apgalvojumus pretrunu noteikšanai. Katrs: {id, topic, stance, quote, confidence, salience, stated_at, source_url, claim_type}.
- **`claim_types`** — noklusējums izslēdz `saeima_vote`; `None` atgriež visus tipus.
- **`stated_around`** (raksta datums) — `created_at` loga vietā ņem `stated_at` ±5 dienas no šī datuma, un `days` tad netiek ņemts vērā. Tā ir tā paša notikuma dublikātu pārbaude.
```python
from src.analyze import get_existing_claims
claims = get_existing_claims(pid=42, days=90)
same_event = get_existing_claims(pid=42, stated_around="2026-05-14")
```

### link_politician_to_document(document_id, politician_id, role="subject") → None
**Avots:** `src/db.py`
Manuālai junction pievienošanai (piem., matcher nepamanīta runātāja piesaiste jau ievāktam dokumentam — 78573 klase). Idempotents (`INSERT OR IGNORE`) — lieto ŠO, ne kailu SQL INSERT, lai atkārtots izsaukums nerada dublikātu. Repo kodā izsaucēju nav ar nolūku: tas ir interaktīvo sesiju rīks (lēmums 2026-08-04, sk. CHANGELOG).
```python
from src.db import link_politician_to_document
link_politician_to_document(document_id=78573, politician_id=243, role="subject")
```

### save_analysis(pid, analysis_date, sentiment, topics, quotes, brief, confidence, claims=None, position_shifts=None, empty_doc_ids=None) → dict
**Avots:** `src/analyze.py`
Saglabā analīzi + apgalvojumus + automātiski atzīmē reviewed dokumentus. Viens izsaukums visam.
- `sentiment` vienmēr `0.0` (neitrāls)
- `claims` = saraksts ar dict: {document_id, topic, stance, quote, **support**, confidence, reasoning, salience, source_url, stated_at, **claim_type**}
  - `support` pozīcijām ir obligāts: 1–3 burtiski fragmenti no ŠĪ dokumenta teksta. Bez tā pozīcija netiek glabāta (`failures`: `missing_support` / `support_not_in_source`)
  - `claim_type` ir neobligāts; noklusējums `'position'` (mediju/X retorika). `@claim-extractor` to nekad nemaina. `'saeima_vote'` ir rezervēts `@saeima-tracker` balsojumu ierakstiem un to uzstāda `generate_claims_from_votes()` automātiski.
- `empty_doc_ids` = dokumentu ID, ko skatījies bet neizvilki claims (ceremoniāli/dublikāti). Obligāts, lai tie netiktu atkal atgriezti backlog.
- **Atomicity (S10, 2026-04-11):** viss analīzes + claims + reviewed-docs saglabājums iet vienā SQLite transakcijā. Katastrofāls DB write failure (disk full, lock timeout) atgriež `status="failed"` ar `transaction_rolled_back` failure un pilnībā atceļ izmaiņas. Validation-level drops (missing source_url) paliek best-effort skip ar `status="partial"`.
- **Indirect-reference gate (2026-04-22):** ja claim `reasoning` satur stiprus indirect-reference markerus (`nav paša pozīcij`, `pašam nav ekstraktēj`, `bare retweet`, `pure retweet`, `does not speak`, `tikai pieminē` u.c. — sk. `_INDIRECT_MARKERS_LOWER` tuple `src/analyze.py`), `save_analysis` automātiski prepend `NEEDS_REVIEW:` prefiksu reasoning laukam pirms `store_claim`. Claim tiek saglabāts (nevis nomests) — `@quality-reviewer` triāžē NEEDS_REVIEW ierakstus. Soft gate ir ar nolūku, jo hard-drop false-positive uz likumīgiem "netiešs citāts caur LETA" saglabājumiem (~50% no round-1 saves). Sk. [[CHANGELOG]] § 2026-04-22 batch-drift fixes.
- Contradictions vairs netiek automātiski salīdzinātas no `save_analysis` — analītiķis manuāli izsauc `search_similar_claims` (ar `claim_type_filter=['position']`) un `store_contradiction` kad atrod reālu pretrunu.

---

## 2. Datu saglabāšana

### store_claim(opponent_id, document_id, topic, stance, quote=None, confidence=0.5, reasoning="", salience=0.5, source_url=None, stated_at=None, claim_type="position", speaker_id=None, party_id=None, embedding_bytes=None, db=None) → str
**Avots:** `src/tools.py`
Saglabā vienu apgalvojumu. `topic` automātiski normalizēts caur topic_map.
- **`claim_type`** — `'position'` (noklusējums, mediju/X retorika) vai `'saeima_vote'` (Saeimas balsojumu ieraksti). Phase C filtri izmanto šo kolonnu, lai nodalītu "pozīcijas" no "balsojumiem" visās galvenēs un lapās.
- **`db`** — neobligāts externally-managed SQLite connection. Kad nodots, caller pārvalda transakcijas lifecycle (`save_analysis` to izmanto, lai visu partiju saglabātu vienā atomiskā transakcijā). Parasti nav jāizsauc tieši.
- **`speaker_id`**, **`party_id`** — sk. CLAUDE.md Data Contract #5 un #4a. **`embedding_bytes`** — gatavs vektors; bez tā claim vektoru aprēķina automātiski, izņemot `saeima_vote`.
- Idempotents uz `(opponent_id, source_url, topic)` — atkārtota izsaukšana atgriež esošo claim_id bez jauna ieraksta.
```python
from src.tools import store_claim
store_claim(opponent_id=42, document_id=100, topic="Budžets", stance="Atbalsta nodokļu samazināšanu", confidence=0.7, salience=0.6, source_url="https://...")
```

### store_contradiction(opponent_id, old_claim_id, new_claim_id, topic, summary, severity, salience, reviewed=False, headline=None, party_id=None) → str
**Avots:** `src/tools.py`
Reģistrē pretrunu ar `confirmed=0` (publicē tikai operators). `severity`: "direct_contradiction", "reversal", "minor_shift". Kļūdu atgriež kā JSON (`status != "success"`), nevis met izņēmumu.
- **`reviewed=True`** — tikai `@devils-advocate` izdzīvojušajam; citādi `print_routine` 4. solis rindu skaita kā nepārskatītu.
- **`headline`** — konkrētais jautājums OG kartītei: ne vairāk par 60 zīmēm, viena rinda, bez vērtējuma.
- **`party_id`** — tikai partiju pretrunām (`scripts/partiju_pretrunas.py`).
```python
from src.tools import store_contradiction
store_contradiction(opponent_id=42, old_claim_id=100, new_claim_id=200, topic="Budžets", summary="Iepriekš atbalstīja, tagad iebilst", severity="reversal", salience=0.8, reviewed=True, headline="Nodokļu samazināšana")
```

### store_context_note(opponent_id=None, topic=None, note_type="context", content="", source=None, expires_at=None, visual_brief=None) → str
**Avots:** `src/tools.py`
Pievieno konteksta piezīmi. `note_type`: "context", "polling", "event", "tip", "correction", "daily_brief", "weekly_brief".
- **`visual_brief`** — pārskata ilustrācijas dati ({topic, headline, stat, metaphor_hint}). Ja `daily_brief`/`weekly_brief` piezīmei tas nav padots, to nolasa no satura bloka `## Vizuālais brief` (`src/briefs.py::parse_visual_brief`).
```python
from src.tools import store_context_note
store_context_note(opponent_id=42, topic="Rail Baltica", note_type="context", content="Ministru kabinets apstiprinājis jaunu finansējuma modeli", source="https://...")
```

### store_analysis(opponent_id, period_start, period_end, analysis_json, db=None) → str
**Avots:** `src/tools.py`
Saglabā perioda analīzi kā JSON.

---

## 3. Datu izgūšana

### retrieve_context(opponent_id, days=1, max_results=20) → str
**Avots:** `src/tools.py`
Atgriež politiķa jaunākos dokumentus. Semantiskās dokumentu meklēšanas nav kopš 2026-12-10 (dokumentu vektori izņemti; meklē ar SQL `documents.content LIKE`).
```python
from src.tools import retrieve_context
import json
result = json.loads(retrieve_context(opponent_id=42, days=7))
```

### get_opponent_summary(opponent_id) → str
**Avots:** `src/tools.py`
Pilna politiķa kopsavilkuma JSON: profils, apgalvojumu skaits, pretrunas, pēdējās analīzes.

### query_claims(opponent_id, topic=None) → str
**Avots:** `src/tools.py`
Atgriež visus apgalvojumus politiķim (filtrējami pēc tēmas).

### search_similar_claims(opponent_id, claim_text, top_k=10, claim_type_filter=None, speaker_scope="first_party") → str
**Avots:** `src/tools.py`
Embedding meklēšana — atrod līdzīgus apgalvojumus. Izmanto pretrunu noteikšanai.
- **`claim_type_filter`** (Phase A, 2026-04-11) — neobligāts `list[str]`, piem. `['position']`. `None` = visi tipi (legacy).
  - Pretrunām vienmēr `['position']`. Balsojumu vektoru DB nav (2026-12-10), tāpēc vārdus pret balsojumu šī meklēšana neredz — to dara `@contradiction-hunter` ar SQL (T9)
- **`speaker_scope`** — `'first_party'` (noklusējums: tikai paša politiķa claims), `'commentary'` (trešo personu komentāri par viņu) vai `'all'`.
- Filtri (`opponent_id`, `claim_type_filter`, `speaker_scope`) kopš 2026-07-24 tiek piemēroti k-NN vaicājuma IEKŠIENĒ (`claim_id IN` apakšvaicājums) — `top_k` ir budžets politiķa paša filtrēto claims ietvaros, nevis pret visu indeksu. `top_k` uzpūšana kompensācijai vairs nav vajadzīga.

### get_contradictions(opponent_id, confirmed_only=False, min_salience=0.0) → str
**Avots:** `src/tools.py`
Atgriež pretrunas ar vecā/jaunā apgalvojuma detaļām.

### get_context_notes(opponent_id=None, topic=None) → str
**Avots:** `src/tools.py`
Atgriež konteksta piezīmes, filtrējamas pēc politiķa vai tēmas.

### last_log(action=None) → str
**Avots:** `src/tools.py`
Pēdējais audit log ieraksts (vai pēdējais ar norādīto action).

---

## 4. Wiki pārvaldība

### wiki_sync(db_path="data/atmina.db", wiki_dir="wiki") → dict
**Avots:** `src/wiki.py`
Sinhronizē DB datus uz wiki. Automātiski palaiž wiki lint beigās.
Eksportē arī katru `daily_brief` / `weekly_brief` rindu uz `wiki/dailies/<datums>.md` un `wiki/weeklies/<datums>.md` (datums = pārskata temata diena, `brief_subject_date()`); failu pārraksta tikai tad, ja teksts mainījies. Pārskatu labo DB, ne vault kopijā — nākamais sync to pārrakstīs.
```python
from src.wiki import wiki_sync
result = wiki_sync()
# result = {persons: N, topics: N, parties: N, briefs: {daily_brief: {rows, written, unchanged, ...}, ...}, updated_at: "...", lint: {...}}
```

### lint_wiki_with_db(wiki_dir="wiki", db_path=None) → dict
**Avots:** `src/wiki_lint.py`
Pārbauda wiki integritāti: orphaned pages, broken links, stale frontmatter, isolated topics.
```python
from src.wiki_lint import lint_wiki_with_db
r = lint_wiki_with_db()
print(r["stats"])  # {total_issues, orphans, broken_links, stale, isolated}
for issue in r["issues"]: print(f"  {issue['type']}: {issue.get('path', issue.get('target'))}")
```

---

## 5. Papildu funkcijas

### mark_documents_reviewed(doc_ids: list[int], db=None) → int
**Avots:** `src/analyze.py`
Atzīmē dokumentus kā caurskatītus (ar vai bez claims). Atgriež atjaunoto skaitu. Automātiski izsaukts no `save_analysis()` gan claim dokumentiem, gan `empty_doc_ids` — tātad parasti nav jāizsauc manuāli.
- **`db`** — neobligāts externally-managed connection; `save_analysis` to izmanto, lai iekļautu reviewed update vienā atomiskā transakcijā kopā ar claims.
```python
from src.analyze import mark_documents_reviewed
mark_documents_reviewed([101, 102, 103])
```

### writeback_insight(politician_name=None, topic=None, insight="", source="analysis") → str
**Avots:** `src/tools.py`
Ieraksta ieskatu wiki lapā (## Writeback sadaļā). Automātiska dedup.
```python
from src.tools import writeback_insight
writeback_insight(politician_name="Evika Siliņa", insight="3x mainījusi pozīciju par Rail Baltica 2 mēnešos", source="daily analysis 2026-04-08")
writeback_insight(topic="Imigrācija", insight="Koalīcijas dalībnieki sašķēlušies — JV un PRO pretējas pozīcijās", source="weekly review")
```
**Kad lietot:** Tikai netriviāliem ieskatiem, ko nevar iegūt ar SQL query — konteksts, modeļi, novērojumi.

### append_ingest_entry(log_path, source_name, source_tier, documents_added, documents_skipped, status, error=None, extra=None)
**Avots:** `src/ingest_log.py`
Pievieno ierakstu ingest žurnālam. Automātiski izsaukts no `ingest_all()` un `fetch_all_twitter/mentions()`.

### read_ingest_log(log_path="wiki/log-ingest", last_n=20) → list[str]
**Avots:** `src/ingest_log.py`
Nolasa pēdējos N ingest ierakstus (jaunākie pirmie). `log_path` tagad ir MAPE ar mēneša rotāciju (`wiki/log-ingest/<YYYY-MM>.md`), ne viens fails — `DEFAULT_LOG_PATH="wiki/log-ingest"`.
```python
from src.ingest_log import read_ingest_log
for line in read_ingest_log(last_n=10): print(line)
```

### get_coalition_map(db) → dict[str, str]
**Avots:** `src/coalition.py` (2026-04-11)
Atgriež {partijas_nosaukums_vai_īsais_nosaukums: coalition_status} no `parties` tabulas. Atslēgo gan uz pilno nosaukumu, gan uz `short_name` (tāpēc 'Mēs mainām noteikumus' un 'MMN' abi rezolvējas uz to pašu statusu). Vērtības: `coalition` | `opposition` | `not_in_saeima` | `other`.
```python
from src.coalition import get_coalition_map
cmap = get_coalition_map(db)
cmap.get("Jaunā Vienotība")  # → "coalition"
cmap.get("MMN")               # → "not_in_saeima"
```
**Kad lietot:** Kad klasificē daudzas rindas vienā pārliecinājumā (briefs, spriedzes aggregations). Batchā izmanto `get_coalition_map` vienreiz, nevis sauc `party_status` cikla iekšā.

### party_status(party, db=None) → "coalition" | "opposition" | "not_in_saeima" | "other"
**Avots:** `src/coalition.py` (2026-04-11)
Viena politiķa/partijas statusa lookup. Autoritatīvais koalīcijas truth source ir `parties.coalition_status` kolonna, nav hardkodēts saraksts. **Nekad** nelieto `tracked_politicians.relationship_type` koalīcijas klasifikācijai — tas ir legacy per-politician tracking role bez koalīcijas semantikas.
```python
from src.coalition import party_status
party_status("Nacionālā apvienība")  # → "coalition"
party_status(None)                    # → "other"
```

---

## Ātrā atsauce — biežākie workflow

### Dienas analīze vienam politiķim
```python
from src.analyze import get_pending_politicians, get_politician_documents, get_existing_claims, save_analysis
pending = get_pending_politicians(days=1)
# Izvēlies politiķi, tad:
docs = get_politician_documents(pid=42)
existing = get_existing_claims(pid=42)
# Analizē docs, salīdzini ar existing, sagatavo claims sarakstu
save_analysis(pid=42, analysis_date="2026-04-08", sentiment=0.0, topics=[...], quotes=[...], brief="...", confidence=0.6,
              claims=[{..., "support": ["burtisks fragments no dokumenta"]}])   # lauki — § save_analysis; pēc tam izlasi atgrieztos `failures`
```

### Pārbaudi ingest vēsturi
```python
from src.ingest_log import read_ingest_log
print("\n".join(read_ingest_log(last_n=10)))
```

### Pārbaudi wiki veselību
```python
from src.wiki_lint import lint_wiki_with_db
r = lint_wiki_with_db()
print(r["stats"])
```
