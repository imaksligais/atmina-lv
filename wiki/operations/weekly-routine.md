# Nedēļas rutīna

Izpilda reizi nedēļā (pārskats — pirmdienas rītā, sk. 2. sadaļu).

`".venv/Scripts/python.exe" "scripts/routine_status.py"` rāda pēdējo reģistrēto izpildi un atgādina par darbiem pēc septiņām dienām. Atgādinājumi neaptur dienas rutīnu. Ja izpilde nav reģistrēta, vispirms pārbaudi pēdējo atskaiti.

Pēc darba reģistrē rezultātu ar `".venv/Scripts/python.exe" "scripts/routine_status.py" --weekly DARBS --checked N --findings M`. Izmanto `deep_check` (pārbaudītie politiķi un kandidāti), `saeima_vote_audit` (pārbaudītie balsojumi un nesakritības) vai `weekly_checks` (izpildītie testi un kļūmes). Pilno integritātes auditu, kopiju un `.scratch` tīrīšanu nolasa no `integrity_audit` ar `scope=all`, `db_backup` un `scratch_cleanup` žurnāla ierakstiem.

## 1. Pretrunu medības — `/deep-check`

Nedēļas pretrunu pāreja ir `/deep-check` nedēļas aktīvākajiem politiķiem (@contradiction-hunter → @devils-advocate; izdzīvojušie `confirmed=0` operatora pārskatam). Iepriekšējais `src/cross_check.py` pilnais pāru saraksts izņemts 2026-10-01 (operatora verdikts D5): pie 0,80 tas deva 56 871 pāri, ko neviens nevarēja izskatīt.

## 2. Nedēļas pārskats

Raksta **pirmdienas rītā** par iepriekšējo nedēļu (pirmdiena–svētdiena). Svētdien tikai dienas pārskats.

```python
from src.briefs import generate_weekly_brief
skeleton = generate_weekly_brief(week_start="YYYY-MM-DD")  # kandidāti + norādes + tabula «Visvairāk runāja»
```

Skeletu bagātina `@weekly-brief-writer` aģents (**NE** `@brief-writer` — tas ir daily). Struktūra (kopš 2026-11-01):

- `weekly_story_candidates()` dod kandidātus skeleta komentārā `STORY_CANDIDATES` (pretrunas, frakciju šķelšanās, dienu «Galvenais», tēmu lēcieni, spriedzes, pagājušās nedēļas solījumi, jaunas balsis).
- Aģents izvēlas vienu galveno stāstu (ievads, 90–130 vārdi, zem tā viena pretrunas kartīte, puslokis vai nekas) un 2–4 «Vēl šonedēļ» stāstus (60–100 vārdi, atveramas rindas). Lauks «Paneļi» blokā «Vizuālais brief» nosauc, kuru stāstu atver katrs vāka panelis; pēc attēla apstiprināšanas pārbaudi, ka secība sakrīt ar attēlu. Tad `## Īsumā` un `## Ko gaidīt` (datumi; abas izlaiž, ja nav ko teikt).
- Objektu izvēlas ar marķieri `<!-- PRETRUNA: id | … -->`, `<!-- BALSOJUMS: id | … -->` vai bloku `<!-- SKAITĻI: … -->` (skaitļu grafiks, forma rakstītāja norādēs). Glabāšana, `quality_checks.py` un `approve_publish.py` atsaka marķieri, ko lapa nevar parādīt; renderī skaties stderr «nedēļas pārskati jaunajā formā: N; kļūdas: 0».
- Formas sadalītājs visiem ir `src/weekly_page.py`; lapa `src/render/weekly_brief.py`. Pārskati līdz 14.–20.12.2026. paliek vecajā izskatā un tekstā.
- Kandidātu dizains: `docs/superpowers/specs/2026-11-01-nedelas-stasti-design.md` § 2.

Saglabā ar:

```python
from src.tools import store_context_note
store_context_note(topic="nedēļas analīze START līdz END", note_type="weekly_brief",
    content=md, source="atmina analīze")
```

> **Formāts** — pilnais SAGLABĀ/PAPILDINI apraksts dzīvo `.claude/agents/weekly-brief-writer.md`; koplietotie noteikumi `wiki/operations/agenti/brief-shared-rules.md`.

**Vārti pirms deploy: `@quality-reviewer` PASS (obligāts, tāpat kā dienas rutīnā).** Nedēļas pārskatam ir tie paši vārti, kas dienas pārskatam ([quality-reviewer.md](../../.claude/agents/quality-reviewer.md)) — QR pārbauda datu integritāti, operators pieņem publicēšanas lēmumu, un abi notiek **pirms** `deploy.sh`; pēc atļaujas — `scripts/approve_publish.py nedela-<YYYY-MM-DD>` (T15). Labojums pēc apstiprināšanas → apstiprini vēlreiz; citādi deploy preflight atsaka. 2026-09-21 šis solis tika izlaists (QR palaists pēc publicēšanas) un atrada reālu kļūdu jau dzīvā lapā: bloku komentārs rakstīja „pret balsoja ZZS un LPV (27)", kaut Pret=27 bija ZZS 9 + LPV 5 + AS 4 + ārpusfrakciju 9 — premjera partija bija sašķēlusies, un tieši tas bija tēzes kodols. Labošana prasīja `store_context_note` UPSERT, pārrenderēšanu un otru deploy.

**Labojumi un atkārtota pārbaude — kā dienas rutīnā (kopš 2026-11-15).** `/dienas-rutina` noteikumi «QR labojumus piemēro pēc domas» un «Operatoram jautā tikai pēc tīras kārtas» attiecas arī uz nedēļas pārskatu: labojumus pirms piemērošanas redz advisor, `@quality-reviewer` lasa vēlreiz, līdz atradumu ir 0, un operatora jautājumā stāv atradumi pa kārtām. 02.11. un 09.11. bija viena kārta (9 un 13 atradumi), un pārskatu publicēja pēc labojumiem bez atkārtotas pārbaudes. Rakstītāja promptā iedod nedēļas zināmās kļūdas publicētajos dienas pārskatos (jaunākais handoff) — `daily_lead` kandidāta teksts nāk no pārskata, kāds tas publicēts. Nedēļā bez Saeimas balsojumiem atskaitē raksti «balsojumu 0», ne «skaitļi sakrīt».

**Rīki (kopš 2026-11-16).** Vārdus rakstītājs un `@quality-reviewer` skaita ar vienu komandu: `.venv/Scripts/python.exe scripts/weekly_brief_words.py --note <id>` (definīcija `src.weekly_page.length_report`; tikai ziņo, glabāšanu neaptur). QR labojumus piemēro `scripts/apply_brief_fixes.py --note <id> --fixes F.json --tag rN` (dry-run → `--write-rollback` → commit → `--apply`): tas pats atrod pārskatu, nedēļas konteksta piezīmes un spriedzes, un atsaka, ja vecais teksts nav atrasts, labojums ievieš jaunu lint atradumu vai teksts stāv jau publicētā piezīmē. Dienas rakstu pēc labojuma neraksti no jauna.

Nedēļas pārskatam papildus dienas pārbaudēm: frakciju sadalījums katram citētajam `vote_id` jāņem no `weekly_vote_breakdown(week_start="YYYY-MM-DD")` (`src/briefs.py`), ne no pārstāstījuma (CLAUDE.md T6 „party ≠ faction"); `saeima_votes.summary` satur balsojuma satura aprakstu, ne skaitļus. Izvade grupē balsojumus pa `document_nr`, tāpēc ķēdi izlasi pilnībā (T14); `ārpusfrakciju` ir atsevišķa grupa, un rinda `⚠ NESAKRĪT` nozīmē, ka individuālās balsis nesakrīt ar kopsummām — tādu balsojumu necitē. `@quality-reviewer` salīdzina katru prozā minēto frakciju skaitli ar šo izvadi.

## 3. Saeimas sesijas

Palaid `/saeima-ingest` (vada `@saeima-tracker` ar pilnīguma vārtiem, T8), lai ielādētu jaunas sesijas no titania.saeima.lv.

Pēc tam Saeimas aktivitāte (amati, debašu runātāji, deputātu jautājumi; ~15 min, palaid fonā): `.venv/Scripts/python.exe -m scripts.ingest_saeima_activity --what all`. Izejas kodi un robi: [operacijas.md § Saeimas aktivitāte](operacijas.md).

## 4. Sanity audits

- **`/audit-integrity`** — read-only DB integritātes pārbaude; triāža un labojumi tikai ar operatora atļauju un rollback pārī.
- **Saeima vote-result audit** — palaid `.venv/Scripts/python.exe scripts/audit_saeima_vote_results.py` (exit 0 = clean). Ja exit 1, palaid ar `--verbose` lai redzētu konkrētus vote_id un izmeklē, vai `78d87fb` style fallback bug ir atgriezies vai jauns parser drift. **Gaidāmā vērtība ir 0** (datu labojums izpildīts 2026-08-17, sk. `backlog/saeima.md`; 2026-09-07 mērījums: `rows=8012 asserted=7442 unknown=570 aliased=30 mismatches=0`, exit 0). Jebkurš nenulles `mismatches` ir jauns parsera dreifs, ne vecais 562 atlikums — līdz 2026-09-07 šeit stāvēja novecojusi instrukcija «salīdzini ar 562».
- **Pozīciju vektoru audits pa visu korpusu** — `.venv/Scripts/python.exe scripts/audit_vector_staleness.py --all` fonā (~4 min, tikai lasa). Atrod pozīcijas, kam tēma vai nostāja labota bez vektora pārrēķina, arī ja to darīja `.py` skripts; `/audit-integrity` 13. pārbaude redz tikai `data/fix_*.sql` labojumus. Gaidāms `stale=0 missing=0`, kontrole 25/25 (2026-12-22: 15 556 rindas, 1 novecojusi, salabota). Exit 1 → `scripts/reembed_claims.py <id…>` ar rollback; exit 2 = metodes kļūda, rezultātam neticēt.
- **Pilnais testu skrējiens** — `CHECK_PYTEST_MARKERS="" bash "scripts/check.sh"`. Dienas `check.sh` kopš 2026-08-01 izlaiž `slow` marķieri, jo tie divi testi iet uz **dzīvo KNAB vietni** — trešās puses nepieejamība nedrīkst apturēt mūsu publicēšanu. Reizi nedēļā tie tomēr jāpalaiž: tie ir vienīgā pārbaude, ka KNAB skrāpis vēl atbilst avota formātam (T12 klase — formāta maiņa, ne noņemšana).

## 5. NEEDS_REVIEW triāža (pievienots 2026-07-16, operatora lēmums)

Bez kadences NR rinda aug ~4/dienā (07-04 triāža 126→0; 12 dienās atkal 49). Reizi nedēļā:

```bash
.venv/Scripts/python.exe -X utf8 -c "from src.db import open_review_queue as q; [print(r['id'], r['age_days'], r['name'], r['topic']) for r in q()]"
```

`age_days` ir dienas kopš marķiera LV laikā; savu SQL neraksti (`CLAUDE.md` eskalācija 2).

Dienas pozīcijas izvērtē jau dienas rutīnas solis 2c; šeit paliek rindas, kas tur atstātas operatoram, un vecākas.

Katram: apstiprināt topiku VAI pārkartēt. **Topic maiņa:** `topic` ir idempotences atslēgas daļa, tāpēc vispirms palaid kolīziju vaicājumu pēc `(opponent_id, source_url, topic)` (CLAUDE.md eskalācija 8); pēc maiņas pārrēķini vektorus ar `.venv/Scripts/python.exe scripts/reembed_claims.py <id …>` (vai `--ids-from data/rollback_….ids`). **Nekad nedod tam `saeima_vote` id** — skripts balsojumu claimiem izveidotu vektoru, lai gan kopš 2026-08-21 lēmuma tiem vektora nav. Marķieri aizstāj ar `Izvērtēts YYYY-MM-DD:` (audit trail paliek reasoning laukā, publiskās virsmas reasoning nerāda). VIENMĒR pārī rollback `data/rollback_needs_review_triage_YYYY-MM-DD.sql` ar oriģinālo topic+reasoning PIRMS piemērošanas. Pēc topic pārkartēšanas — šaurs renders `--only=temas,pozicijas,politiki,dashboard` + `bash scripts/deploy.sh --no-delete` (karogs kopš Cloudflare ir bez efekta — deploy vienmēr augšupielādē pilnu koku).

## 6. Ārējā DB kopija

`.venv/Scripts/python.exe scripts/backup_db.py` — šifrēta, pārbaudīta `data/atmina.db` un `data/csp.db` kopija uz cita diska (noklusējums D:). Ilgst ~1,5 min (2026-10-12: 2,9 GB → 0,56 GB). Izejas kods 3 nozīmē, ka kopija jau ir jaunāka par 7 dienām — tā nav kļūda; 4 — DB kopija ir, bet daļa attēlu vai video nav nokopēta (cēlonis izdrukā). Apraksts un atjaunošana: [db-snapshots.md § Ārējā kopija](db-snapshots.md#ārējā-kopija-reizi-nedēļā).

## 7. Darba mapes `.scratch` tīrīšana

Pēc 6. sadaļas kopijas: `.venv/Scripts/python.exe scripts/clean_scratch.py` parāda, ko dzēstu; tas pats ar `--apply` dzēš un ieraksta žurnālā. Atļauja ir pastāvīga (operators 2026-12-31).

Dzēš tikai par 7 dienām vecākus vietnes priekšskatījumus un pilnas `atmina.db` kopijas, pēc kurām jau ir ārējā kopija. Skices, ekrānuzņēmumus, avotu lapas un rutīnas `drafts` neaiztiek. `NEIZDEVĀS` parasti nozīmē, ka failu tur atvērtu kāds process; darbs tad paliek nepabeigts un atgādinājums ⚠ nepazūd.

## 8. Mēneša kārtošana (mēneša pirmajā nedēļā)

Katru soli commito atsevišķi; `.scratch` un arhīvs D: diskā nav gitā.

1. **SQL pāri:** `.venv/Scripts/python.exe scripts/rotate_migrations.py` (plāns), tad ar `--apply`. Iepriekšējo mēnešu faili no `data/` aiziet uz `data/rollback/<mēnesis>/`, ceļi dzīvajos failos izlabojas. Pēc tam `tests/test_rotate_migrations.py`, `tests/test_saeima.py` un `/audit-integrity` 13. un 23. pārbaude: to saucēji nedrīkst sarukt.
2. **`.scratch`:** `scripts/archive_scratch.py` (plāns), tad ar `--apply`. Vecākus par 14 dienām pārceļ uz `D:/atmina-archive/scratch-<mēnesis>/` un katru failu salīdzina; ko nosauc dzīvs fails, atstāj.
3. **CHANGELOG:** pagājušā mēneša ierakstus nemainītus pārceļ uz `wiki/CHANGELOG-arhivs-<mēnesis>.md`, pieraksta § Arhīvs un `tests/test_changelog_anchors.py`.
4. **Dokumenti:** izpildītos plānus uz `docs/plans/archive/`, aizstātos handoffus uz `docs/arhivs/handoffs/`.
