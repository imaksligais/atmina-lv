---
name: dienas-rutina
description: Drive the atmina.lv daily routine — status check, afternoon analysis fan-out, contradiction + devils-advocate pass, brief (human-gated), narrow render + --no-delete deploy. Encodes the timing + publish-pause + LV-style guardrails.
argument-hint: "[YYYY-MM-DD] (defaults to today)"
---

# Dienas rutīna — atmina.lv

Pirms pārskata glabāšanas izlasi [`quality-bars.md`](../../wiki/operations/quality-bars.md) — tur ir izturēts/neizturēts kritēriji.

**Kā uzturēt šo failu:** te stāv tikai tas, ko orķestrators dara, pārbauda vai aptur. Kāpēc un kad noteikums radies, raksti commit ziņā; vecās versijas ar vēsturi: `git log -- .claude/commands/dienas-rutina.md`. Ko var izdarīt skripts, tam šeit pienākas viena rinda.

`PY` zemāk = `.venv/Scripts/python.exe`. Nekad kails `python`: sekas ir daļēja rakstīšana, ne kļūda.

## 0. Statuss

```bash
".venv/Scripts/python.exe" "scripts/routine_status.py"      # --json: date, next_step, details
```

- Soļa `state`: `done`, `n/a`, `waiting`, `blocked`. Izejas kods 0 — diena pabeigta, 3 — jāgaida, 1 — ir nepabeigts solis. Pirms darbību atkārto, izlasi iemeslu.
- Rutīnas dienas robeža ir 05.00 pēc Latvijas laika; pabeidz līdz tai. Ja tomēr turpini pēc 05.00: `--day <diena>` dod visur, kur skriptam tāds ir (`routine_status`, `vote_candidates`, `resolve_needs_review --list`, `quality_checks`, `check_brief_images`), `log_hunt_trace` dod `day='<diena>'`. `apply_stance_fixes.py` un `resolve_needs_review.py --decisions` ņem jauno dienu: tur pārbaudi rollback faila vārdu.
- Ielādi, rutīnu un testus palaid secīgi. Ja ielāde vēl iet, nogaidi un statusu nolasi no jauna.
- Atvērtie darbi: `BACKLOG.md`, `backlog/*.md`, jaunākais `docs/HANDOFF-*.md`. Soļi dzīvo `src/routine.py`.

**Laiks.** Ielāde drīkst iet visu dienu; «0/N analizēti» no rīta ir normāli. Ekstrakciju un pārskatu sāc ne agrāk kā ap 15.00. Pārskatu (5.–7. soli) raksta tikai pēc dienas pēdējās, vakara ielādes un tās analīzes: pēcpusdienas skrējiens apstājas pēc 3. soļa, un vakarā 1.–3. soli atkārto jaunajiem dokumentiem.

**Nav rutīnas soļi, dienu neaptur:**
- *Statistikas lapa.* Ja statusā ir «⚠ Statistikas lapa: CSP ir jaunāki dati», nosauc operatoram novecojušos rādītājus un piedāvā atsvaidzināt kopā ar dienas deploy. `python -m src.csp --apply` un publicēšana — tikai ar operatora «jā» ([`commands.md`](../../wiki/operations/commands.md) § CSP statistikas datu atsvaidzināšana).
- *Pasts* (`redakcija@atmina.lv`). Sesijas sākumā atgādina hook; skaties, kad operators palūdz. Atbildes — tikai ar operatora «jā».
- *TypeSafe matcher veto* ir izslēgts (operators 2026-10-12); `typesafe_veto_report.py` nav jālaiž. Saišu priekšlikumi (5. solis) paliek.

**Darbs fonā, bez operatora klāt.** Pirms aģentu palaišanas pārbaudi Opus modeli ar `medium` iestatījumu, advisor pieejamību un, ja operators aģentu skaitu ir ierobežojis, šo skaitu. Ja kāds posms ar tiem nav izpildāms, atgriez tā nosaukumu un paveikto. Apstājies pirms operatora jautājuma, `approve_publish.py` un publicēšanas. Nodod: datumu, ielādes pārklājumu, korektūras atradumus pa kārtām, testu rezultātu, attēlu, pretrunas ar `confirmed=0`, neatrisinātās `NEEDS_REVIEW` ar iemesliem un statusu. Par publicēšanu, attēlu un pretrunām lemj operators.

**Ja sesija pārtrūkst ekstrakcijas vidū:** (1) palaid `plan_extraction.py --days 2` no jauna — vecie kārtu numuri vairs neder; (2) pārtraukto aģentu `failures` neviens nav lasījis: saskaiti dienas pozīcijas pa `opponent_id` un aģentiem bez atskaites salīdzini ar viņu glabāšanas skriptiem sesijas scratchpad mapē; (3) pirms `check.sh` nekas nav jātīra.

## Aģenti

- **Modelis.** Nosauktajiem projekta aģentiem Opus un `effort: medium` nosaka frontmatter. `Workflow` / `agent()` un `general-purpose` izsaukumos `model: 'opus'` un `effort: 'medium'` raksti pats — tie citādi manto sesijas iestatījumus (CLAUDE.md § Standing Decisions).
- **Advisor.** Ja advisor rīka sesijā nav, tā vietā — atsevišķs Opus palīgs, kam iedod tekstus un avota teikumus, bet ne savu spriedumu; atskaitē to nosauc. Tas ir aģents, tāpēc reizē ar `check.sh` neiet.
- Priekšplāna aģents bloķē orķestratoru, tāpēc reizē ar aģentiem var iet tikai tas, kas ir TAJĀ PAŠĀ rīku blokā.

### Kas iet reizē

| Kad | Vienā rīku blokā |
|---|---|
| pēc ekstrakcijas UN atgūšanas | 2d `@stance-checker` + `resolve_needs_review.py --list` + `saites_proposals.py --days 1` |
| pēc `@brief-writer` | vispirms `wiki_sync()` (9. solis; citādi korektors krīt uz nesinhronizētām lapām) un `check_brief_draft.py`, tad `@quality-reviewer` + `@graphics-designer` |
| kad 1. korektūras kārta UN attēls ir gatavi | `bash "scripts/check.sh"` **viens pats** (§ Kvalitātes vārti) |
| beigās | viens `AskUserQuestion` ar visu izlemjamo → viens renders ar visiem domēniem → deploy |

## Soļi

### 1. Ielāde
Vispirms statusā paskaties, vai šīs kārtas ielāde jau nav notikusi (to palaiž arī operators); ja ir, nepalaid vēlreiz. Citādi `PY scripts/morning_ingest.py` fonā (ilgst ~15–20 min). Pārbaudi, ka ķēde ir 5/5, izejas kods 0 un jaunu dokumentu skaits nav nulle; ja nav, pārbaudi nosaukto soli.
- **X profili:** skaties pilnībā pārbaudīto kontu skaitu un `failed_handles`. Pēc cēloņa novēršanas `PY scripts/morning_ingest.py --retry-x-profiles` atkārto tikai šīs dienas izlaistos kontus un piesaisti; bez derīga saraksta komanda apstājas.
- **X pieminējumi:** pēdējā `mentions_fetch` ierakstā (`logs`) nolasi statusu, stratēģiju, iegūto un saglabāto skaitu, kļūdas. Tukša atbilde pirms filtrēšanas ir kļūme. Automātiska pāreja no `search` uz `timeline` ir daļēja ielāde: ziņo, bet dienu tā neaptur; arī operatora izvēlētu `timeline` atskaitē nosauc par šaurāku pārklājumu.
- Pie kļūmes apstājies un ziņo; daļējais rezultāts paliek DB. Visu ielādi automātiski neatkārto — tikai skarto soli, tad pārbaudi statusu.

**Saeimas sēdes dienā vispirms `/saeima-ingest`.** Vai sēde bija, skaties titania kalendārā (`https://titania.saeima.lv/LIVS15/SaeimaLIVS2_DK.nsf/DK?ReadForm`), ne DB.

### 1b. Vēstneša paraksta pāri
`PY scripts/stamp_vestnesis_signatures.py`. Ja pāru > 0: `--write-rollback` → commitē `data/rollback_vestnesis_stamp_<datums>.sql` (`git commit -F`) → `--apply`. Raksta tikai pāra `extracted_at`, nekad `reviewed_at`.

### 2. Pozīciju analīze
1. `PY scripts/plan_extraction.py --days 2` — nepako ar roku. Katrs `#N` = viens `@claim-extractor`. Nākamo kārtu sāc tikai pēc iepriekšējās; kārtā ne vairāk kā 10 aģentu (katrs ielādē embedding modeli); `rt` aģenti iet pēdējā kārtā.
2. Dispatch promptā: pāri (doks, politiķis), un ka katrai pozīcijai ir SAVA politiķa `opponent_id`; ±5 dienu dublikātu pārbaude — pirms glabāšanas `get_existing_claims(pid, stated_around=<raksta datums>)`, un to pašu izteikumu no cita avota neglabā, bet piemin atskaitē. «Izlasi claim-extractor.md» neraksti — tas jau ir aģenta sistēmas prompts.
3. No atskaitēm: apstrādāto pāru summa = plāna `pāri`, citādi STOP un salīdzini. Saglabāto skaits = iecerētajam. Izlasi katru `failures` ierakstu. Nav saglabāts: `missing_support`, `support_not_in_source`, `stance_too_long` (>45 vārdi) — aģents izlabo un glabā vēlreiz; `missing_source_url` — ziņo, URL neizdomā. Pārējie (`quote_end_mismatch`, `qualifier_dropped`, `paywall_stub`) ir saglabāti, un atkārtota glabāšana tos nemaina: labojums iet 2d failā. `possible_duplicate` tikai ziņo; aģents to izvērtē atskaitē (cita politiķa dublikātus un RT slotus tas neredz).
4. Netiešas atsauces un vājš konteksts → `NEEDS_REVIEW` (`.claude/agents/claim-extractor.md`). Ja kādā kontekstā krīt diakritikas pārbaude, to aptur un sāk jaunu (T4).

**Atgūšana pēc ekstrakcijas** — citēts runātājs ar lomu `mentioned` rindā pats nenonāk:
```bash
.venv/Scripts/python.exe scripts/recovery_survey.py --days 2
```
Atrastajiem pāriem dispatchē `@claim-extractor`. Pāri, ko aģents izlasīja un apzināti neglabāja, atzīmē (citādi tas paliek rindā):
`PY -c "from src.quoted_speaker import mark_recovery_evaluated as m; m(<doc_id>, <pid>, '<iemesls>')"`.

| Josla | Ko pateikt atgūšanas aģentam |
|---|---|
| `inversion`, `beside_subject` | parasts pāris: runā `mentioned` politiķis (`beside_subject` — blakus subjektam) |
| `relay_quote` (TV24 tvīti) | ja tvīts nenosauc raidījuma dienu, `stated_at` = tvīta Latvijas diena; virsraksts pēdiņās ir TV24 atlase, ne vienmēr burtisks citāts |
| `retweet_author` | ja DB ir tikai pārpublicējums, pārbaudi oriģinālā autora vārdus, datumu un dublikātu; pārpublicējums nepierāda pārpublicētāja nostāju; neskaidru autorību neglabā |
| `vestnesis` pāri | nav ekstrakcijas rindā; lemj operators, ne aģents |

Tvītu joslās liela daļa ir viltus trāpījumi, visbiežāk satīra ar izdomātiem citātiem: pāris nekad nav apstiprināta pozīcija, šķiro `@claim-extractor` satīras un RT vārti. «Aklā zona» ir tikai skaits. Ja raksti savu papildu vaicājumu, nefiltrē pēc platformas — citādi tas atkārto koda aklo zonu.

### 2b. Veci neizskatīti pāri
Tikai, ja statusā 2b ir ◐ (>20 pāru): `PY scripts/plan_stale_sweep.py`, tad Opus `@claim-extractor` pa plāna gabaliem (≤12 doku) ar brīfu `wiki/operations/stale-sweep-brief.md`. Runbook: `operacijas.md` § Veci neizskatīti pāri.

### 2e. Saeimas stenogrammas
Tikai, ja statusā 2e nav ○ (~1 sēde nedēļā, 5–12 dienas pēc sēdes). Sāc, kad 2. solis un atgūšana ir pabeigti: stenogrammas glabāšana ieraksta runātājam šodienas analīzi, un neizlasīts ziņu pāris pēc tam izskatītos izlasīts.
1. Ja statusā ir «bez saites»: `PY scripts/plan_transcripts.py --link-missing --rollback data/rollback_transcript_links_<diena>.sql` → commitē → tas pats ar `--apply`. `applied` = `intended`, citādi STOP.
2. `PY scripts/plan_transcripts.py` — katrs `packets` ieraksts ir viens `@claim-extractor` (parasti 5–7, kārtā ne vairāk kā 10). Dispatch promptā: doka ID, pid saraksts un «strādā pēc `.claude/references/claim-extractor/stenogrammas.md`».
3. Pārbaude: `pending_pairs` = 0; katrs `not_in_speaker_turns` un `silent_dedup` izlabots vai nosaukts.
4. 2d atsevišķā grupā (`<diena>-stenogrammas.json`), 3. solis kā citām pozīcijām. Dienas pārskatā tās nenonāk (skelets tās liek tikai pie sēdes dienas) — ar roku nepievieno.

### 2c. Dienas NEEDS_REVIEW pozīcijas
1. `PY scripts/resolve_needs_review.py --list` — rindas ar avota tekstu. Konteksts ir tikai lasīšanai; citāts un `support` — tikai no runātāja vārdiem. Ja `open_review_queue()` rāda vecākas rindas, izskati arī tās.
2. Neskaidro vispirms mēģini pierādīt pats: tās dienas balsojumi, lapas `<title>`, cits avots, kas runātāju nosauc vārdā. Operatoram atstāj tikai nepierādāmo (apmelošanas risks, neatšifrējams konteksts) ar nosauktu iemeslu — skelets šīs rindas izlaiž pats.
3. Lēmumus `[{"id": …, "evidence": "<pierādījums no avota>"}]` parādi advisor (katru vēlāko partiju atsevišķi), tad `--decisions F.json` → `--write-rollback` → commitē `data/rollback_needs_review_rutina_<diena>.sql` → `--apply`. Otram skrējienam tajā pašā dienā `--tag vakars`. Izvadē jābūt «bez statusa «reviewed»: 0».
4. Stance labojumi iet atsevišķi (2d). Atskaitē skaitus dali pa partijām.

### 2d. Neatkarīgā pārbaude
- Pēc ekstrakcijas un atgūšanas, pirms 3. soļa; 2c nav jāgaida. `@stance-checker` pār visām dienas pozīcijām, ≤60 uz aģentu, dali pēc `opponent_id`. Izvade `.scratch/stance-check/<diena>.json`, dalītām grupām `<diena>-<grupa>.json`.
- Atzīmes piemēro pēc `.claude/agents/stance-checker.md` § Orķestratoram: B un C tikai pēc paša avota lasījuma, A nekad automātiski. `fixes-<diena>.json` → `scripts/apply_stance_fixes.py` (dry-run → `--write-rollback` → commit → `--apply`). Vakara kārtai: izvade `<diena>-vakars.json` un `--tag vakars`, citādi tā pārraksta pēcpusdienas failus.
- Tajā pašā failā ieliec stance labojumus, ko ekstraktori atskaitēs atstāja tev (atkārtota glabāšana stance nemaina) — katru pēc avota izlasīšanas.
- Tieši pirms jautājuma operatoram palaid `print_routine(<diena>)`. Ja 2d trūkst pozīciju ID, dod tikai tos atsevišķā grupā un pārbaudi vēlreiz; nederīgu atskaiti izlabo. Bez pabeigta 2d apstiprinājumu neprasa. Atskaitē: «vērtētas N no M».

### 3. Pretrunu pārbaude
Pozīcija pret pozīciju — katrai jaunajai `search_similar_claims` ar `claim_type_filter=['position']` (dara ekstrakcijas aģenti); vārdi pret balsojumu — `@contradiction-hunter`. Dziļākām medībām `/deep-check`. Slēgtie pāri un tie, kas gaida faktu: `docs/audits/pretrunu-pari.md` — dienas politiķu rindas iedod medniekam; izšķirtu vai jaunu neskaidru pāri ieraksti tur, ne handoffā.

1. **Sagatave** (palaid tu, ne mednieks):
   ```bash
   .venv/Scripts/python.exe scripts/vote_candidates.py --hunt
   ```
   Katram dienas balsotājam uzraksta balsojumu īso sarakstu un vajadzīgos sēžu dienu sarakstus mapē `.scratch/hunt-<diena>/` un izdrukā grupas pa 5, pozīciju ID un pēdas argumentus. Sēžu dienu saraksti vajadzīgi arī dienā, kad sēdes nebija. **Vakara kārtai pieliec `--new-only`**: tikai pozīcijas, ko dienas pēda vēl nenosauc, atsevišķā mapē `.scratch/hunt-<diena>-vakars/`, ko dod arī pēdai. Ja pa vidu ielādēta sēde, laid pilno `--hunt --out .scratch/hunt-<diena>-vakars`. Zīmes: «NOSAUKTS POZĪCIJĀ» = virs saraksta; «TIKAI PROCEDŪRA (T14)» = nav balss pēc būtības.
2. **Jev īsais saraksts** (centi, atļauja nav jāprasa; apjoms ar `--dry-run`): katram balsotājam `PY scripts/jev_contradiction_shortlist.py <pid>`, izdruku ieliek mednieka promptā.
3. **Dispatch** — viens `@contradiction-hunter` uz grupu, paralēli. Promptā: grupas vārds; precīzs pid saraksts ar dienas claim ID (nekad «aktīvākie»); viņu failu ceļi; mape, kur ierakstīt `rejected-<grupa>.json` (tukšs `[]` der) un kur paša skriptiem likt grupas prefiksu; «pretrunas neglabā». Atkārtotai kārtai savs grupas vārds.
4. **Kandidāts** → `PY scripts/check_contradiction.py --draft <fails>` (`KĻŪDA` — labo tekstu; katram `PĀRBAUDI` atbildi ar faktu lapas rindu) → `@devils-advocate` → tikai izdzīvojušos `src.tools.store_contradiction(..., reviewed=True, headline=…)`; `headline` = konkrētais jautājums, ≤60 zīmes, bez vērtējuma. Paliek `confirmed=0` līdz operatora lēmumam. Pretrunai, ko liksi operatora jautājumā, palaid arī `--id <N>` un rezultātu nosauc («faktu pārbaude: 0 kļūdu, 2 pārbaudāmie izlasīti»).
5. **Pēda — arī pie 0 atradumiem:**
   ```bash
   .venv/Scripts/python.exe -c "from src.routine import log_hunt_trace; log_hunt_trace(claim_ids=[...], politician_ids=[...], found=<M>, rejected_dir='.scratch/hunt-<diena>', groups=['G1', 'G2'])"
   ```
   - `claim_ids` — pozīcijas, kurām izpildīta embedding pāreja. `politician_ids` — tikai balsotāji, kam mednieka atskaitē ir per-pid skaitļi (izlasītās balsojumu rindas, `document_nr` ķēdes); pārējos dispatchē vēlreiz.
   - `groups` — tevis dispatchētās grupas, ne mapes saturs. Ja pēda krīt, mednieku turpini ar `SendMessage`; ierakstus nepārraksti pats. Lauku līgums: [`contradiction-hunter.md`](../agents/contradiction-hunter.md) § Step 5.
   - Pirms 05.00 datumu neraksti: to noteic kods. Ārpus rutīnas medībām: `day='<darbs>-YYYY-MM-DD'`, tur drīkst arī `rejected_candidates=[…]`. Ja bija Jev saraksts: `denominators={'shortlist_pairs_read': N}`, kandidātiem `in_shortlist`.
   - Statusā jābūt «pozīcijas N/N, balsotāji K/K»; `partial` nosauc nepārbaudītos.
6. Ierakstus ar `verdict: NESKAIDRS` pieraksti — tie iet 7. soļa promptā. Noraidītos operators redz `serve.py` panelī «Pretrunu kandidāti».

### 4. Devils-advocate
Jau izdarīts 3. solī. Te paliek tikai rindas, ko statuss rāda kā nepārskatītas (glabātas bez `reviewed=True`).

### 5.–6. Spriedzes un konteksta piezīmes
1. `PY scripts/saites_proposals.py --days 1`. Katru priekšlikumu salīdzini ar avota dokumentu; modeļa `relation` ir tikai mājiens — `spriedze`, `uzbrukums` vai `atbalsts` izvēlies pats. Pievieno arī citas spriedzes, ko redzi (≥2 politiķi ar jaunām pozīcijām).
2. Piezīmes: vispirms izlasi esošās. Tikai jaunas rindas, vecās nepārraksti. Piezīme pārskatā nonāk vārds vārdā: ≤120 vārdi, 4+ nosaukti aktieri — sarakstā ([`brief-shared-rules.md`](../../wiki/operations/agenti/brief-shared-rules.md) § Prozas bloku forma).
3. Visu ieraksti vienā JSON failā (forma — skripta galvā) un pārbaudi:
   ```bash
   .venv/Scripts/python.exe scripts/store_day_notes.py .scratch/notes-<diena>.json
   ```
   Pārbauda diakritiku, stilu, teikumus >30 vārdiem, tēmu (jābūt kanoniskai, `src/topic_map.py`), iekšējos #ID un vārdus pēdiņās pret avotu (piezīmei avotus nosauc laukā `docs`); kamēr ir kaut viens atradums, neglabā neko. Pēdiņās — tikai burtisks citāts, pārējo pārstāsti bez pēdiņām.
4. Visus melnrakstus kopā ar avota teikumiem vienā izsaukumā parādi advisor: vai darbības vārda spēks («iebilst» / «apšauba») un daudzums («daudzi» / «visi») sakrīt ar avotu. Tad `--apply`; saglabāto skaitam jāsakrīt ar iecerēto.
5. **Balsojumu** (kas izlemts, ar kādu iznākumu) apraksti tikai pēc `FAKTS:` rindas (`votesday-*.txt` vai `vote_candidates.py <pid> --votes-day <diena>`) vai skeleta bloka `BALSOJUMU FAKTI`. Pie «iznākums nav citējams» raksti tikai skaitļus.

### 7. Dienas pārskats — `@brief-writer`
Promptā: diena; pozīciju, piezīmju un spriedžu ID; vai bija sēde; **visi `NESKAIDRS` pāri ar vārdiem «blakus nelikt»** (politiķis, pozīcijas ID, balsojums) — ar «0 pretrunu» vien nepietiek; lūgums pirms nodošanas visā melnrakstā, arī tabulās, salīdzināt nosaukumus, daudzumus un darbības vārdus ar avotu, pēc labojuma pārlasīt visu rindkopu un burtiskos citātus nemainīt. Atskaitē pašpārbaudē laboto nosauc atsevišķi no korektūras atradumiem.

Tās pašas dienas atkārtojums ir esošās `daily_brief` rindas **UPDATE**, ne pārrakstīšana. Agrākas dienas pārskatu bez vajadzības nepārglabā: atpakaļdatētās pozīcijas tad klusi izkrīt no šodienas pārskata.

### 8. Attēls — `@graphics-designer`
Reizē ar 1. korektūras kārtu. Ja korektūra maina bloku «Vizuālais brief», ģenerē no jauna. Apstiprina operators kopā ar pārskatu.

### 9. Wiki
`PY -c "from src.wiki import wiki_sync; print(wiki_sync())"` (~50 s) divreiz: pirms korektūras un pēc tās labojumiem. Ģenerētās wiki lapas ar roku nelabo.

## Valoda
Katram tekstam pirms glabāšanas pārbaudi gramatiku un stilu, diakritikai jābūt pilnai. Ne «ataka», «polemika», «melīšana», bet «uzbrukums», «diskusija» vai «domstarpības», «melošana».

## Kvalitātes vārti (pirms rendera)

**Korektūra — `@quality-reviewer`, līdz tīrai kārtai:**
1. `PY scripts/check_brief_draft.py --note ID`; aizdomīgās vietas salīdzini ar avotiem, izdruku iedod korektoram.
2. Dispatchē ar skaidru dienu: `scripts/quality_checks.py --day YYYY-MM-DD` (nedēļas pārskatam `--note ID` bez `--day`). «Pārskats nav atrasts» dienā, kad rutīna gāja, nozīmē nepareizu dienu.
3. **QR labojumus piemēro pēc domas, ne pēc vienas frāzes.** Atrodi visas vietas, kur tā pati doma stāv (pārskats, piezīmes, spriedzes). Pārbaudi: (a) ja tavs teksts atšķiras no ieteiktā, salīdzini to ar avotu vai balsojuma fakta rindu; (b) visiem viena avota teikumiem paliek tā pati atribūcija; (c) līdz ar minējumu nepazūd blakus fakts — lasījums, skaitlis, datums.
4. Labojumus parādi advisor, tad `PY scripts/apply_brief_fixes.py --note <ID> --fixes F.json --tag r1` → `--write-rollback` → commitē `data/rollback_qr_fixes_<slugs>_r1.sql` → `--apply`. `F.json` = `[["vecais", "jaunais"], …]`. Dry-run beigās izlasi katru mainīto rindkopu līdz galam. Skripts labo pārskatu, dienas piezīmes un spriedzes reizē; `UZMANĪBU` = trāpīta tikai viena kopija, un citādi formulētai kopijai vajag savu pāri. Ja trāpīta jau publicēta piezīme, skripts atsaka visu partiju: pieliec `--skip-published-notes`.
5. Dispatchē korektoru vēlreiz: vispirms mainītie teikumi, tad visa proza. Atkārto, līdz § H atradumu ir 0. **Labojumu pēc pēdējās kārtas nav** — katrs labojums prasa jaunu kārtu. Ja atradumi ir arī piektajā kārtā, vairs nelabo: ieraksti `--review BLOCKED` un parādi operatoram atradumus, nevis publicēšanas jautājumu.

`lint_lv_style` bez atradumiem korektūru neaizstāj; pierādījums ir § H tabula ar saucēju.

**Testi — `bash "scripts/check.sh"`, viens pats, fonā** (~9–10 min; testus pats dala divās daļās un saskaita — skaitlis `--tests-passed` ir rindā «==> testi: … izturēti N»):
- reizē neiet neviens aģents, arī korektors un advisor aizstājējs: pietrūkst atmiņas, un DB sargs jaunu rindu nolasa kā testa noplūdi;
- drīkst mainīt esošu rindu (jau pārbaudīts `apply_brief_fixes.py`, `wiki_sync()`), nedrīkst pievienot jaunu (piezīme, spriedze, pretruna, pēda, attēls);
- rezultātu lasi no pēdējās rindas («all checks passed» vai «CHECK FAILED»); «IZLAISTS» ar kodu 3 nozīmē, ka nav datubāzes, un publicēšanai ar to nepietiek.

Zaļš `check.sh` neaizstāj korektoru, un otrādi. Kad abi izturēti, nolasi `steps.quality.sha256` no `routine_status.py --json` (katrs labojums to maina, tāpēc tikai tagad) un reģistrē:
```bash
".venv/Scripts/python.exe" "scripts/routine_status.py" --day YYYY-MM-DD --review PASS --sha256 HASH --rounds 21,2,0 --tests-passed N
```
Raksti īstos skaitļus. Ja darbs apstājies — `--review BLOCKED` ar faktiskajām kārtām. Mainīts pārskats prasa jaunu pārbaudi. Šis ieraksts publicēt neatļauj.

## Publicēšanas vārti (nekad automātiski)

**Operatoram jautā tikai pēc tīras kārtas**, vienā `AskUserQuestion`: pārskats, attēls (parādi to), pretrunas. Jautājumā nosauc korektora pēdējo verdiktu, kāds tas ir, kārtas («21 + 2 + 0»), testu skaitu un neizlemtās `NEEDS_REVIEW`; nekad «visas pārbaudes izturētas», ja verdikts bija BLOCKED.

Katru komandu palaid tikai par to, kam operators teica «jā»: atļauja attēlam nav atļauja pārskatam, un otrādi. Secība svarīga, jo bez apstiprinājuma rindas renders pārskatu klusi izlaiž:
```bash
.venv/Scripts/python.exe -c "from src.db import get_db; from src.graphics.storage import approve_image; approve_image(get_db(), <image_id>)"   # image_id no @graphics-designer atskaites
.venv/Scripts/python.exe scripts/approve_publish.py YYYY-MM-DD        # nedēļas pārskatam nedela-YYYY-MM-DD; atsaukt: --revoke
```
**Pretruna**, ja operators to apstiprināja: `data/rollback_publish_contradiction_<id>.sql` ar `UPDATE contradictions SET confirmed=0 WHERE id=<id>;` → commit → `UPDATE contradictions SET confirmed=1 WHERE id=<id> AND confirmed=0` (jāmaina tieši 1 rinda) → renderē arī `pretrunas`.

Atļauja der vienam publicējumam un šim saturam. Ja pēc tās kaut ko labo, vajag jaunu korektūras kārtu, jaunu operatora «jā» (parādi, kas mainīts), jaunu `approve_publish.py` un renderu; citādi deploy atsaka. HTML apskatei pirms atļaujas: `PY -m src.render --only=blog,dashboard,static --drafts --output=.scratch/drafts` (šo koku nekad nedeployē).

## Renders un deploy

1. **Statistikas bloks «Ko saka politiķi»** (neaptur dienu): `PY scripts/statistika_pozicijas.py` rāda nepārskatītās pozīcijas. Izvērtē pēc kritērija `src/csp/positions.py` galvā, vienādi visām partijām, un ieraksti ar `--apply <fails>`, arī noraidītās ar iemeslu. `data/statistika_pozicijas.yaml` iet rutīnas commitā.
2. **Renders — vienā izsaukumā, nekad šaurāk:**
   ```bash
   .venv/Scripts/python.exe -m src.render --only=blog,dashboard,static,politiki,pozicijas,temas,spriedzes,saites,x,zinas
   ```
   Klāt `bills,balsojumi,likumi`, ja ielādēta Saeimas sēde; `pretrunas`, ja pretruna publicēta vai atsaukta; `partijas,personas,valdiba`, ja mainījusies partija vai amats. Pilns renders tikai laidienam vai bāzlīnijai. Ja 10. solis pēc tam ir ◐, renders bija par šauru.
3. **Attēla varianti:** `PY scripts/check_brief_images.py` (pēc deploy — ar `--live`). Trūkstošu variantu pārrenderē, ar roku nekopē.
4. **Jauns ārējais hosts?** Ja mainīta veidne, `curated/` vai `assets/*`: katram jaunam ārējam resursam jābūt `assets/_headers` sarakstā. Lokāli kļūda nav redzama, tāpēc pēc deploy pārbaudi arī dzīvajā (CLAUDE.md § No inline JavaScript).
5. **Deploy** — vienmēr pilns koks; no `output/atmina/` neko nedzēs:
   ```bash
   bash scripts/deploy.sh --dry-run --no-delete
   bash scripts/deploy.sh --no-delete
   .venv/Scripts/python.exe scripts/verify_host.py --base https://atmina.lv
   .venv/Scripts/python.exe scripts/check_brief_images.py --live
   ```
   `verify_host` jābūt N/N, attēliem 4/4, statusā 11. solis ✓ (`missing` / `stale` = pārskats vēl nav dzīvajā: pārbaudi apstiprinājuma rindu un vai renders bija pēc tās, tad renderē un deployē vēlreiz). Ziņo skaitu, ne tikai «kārtībā».
6. Handoff `docs/HANDOFF-<diena>-rutina.md` (īss: tikai tas, kas atvērts vai gaida datumu; pāri — `docs/audits/pretrunu-pari.md`) un commit.
