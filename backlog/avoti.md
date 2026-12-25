# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Avoti

### [OPEN] Vēsturisko dokumentu atlikums — deputāti bez dokumentiem un pozīcijas pēc izvēles

`subject` backlogs iztukšots 2026-10-05 ([atskaite](../docs/audits/2026-10-05-backlog-sweep/README.md)); jaunu neuzkrāj [vārti](../docs/plans/2026-10-05-backlog-uzkrasanas-varti.md). Neizlasītu dokumentu nezīmogo ar `empty_doc_ids` (T5/T11).
- **15. Saeimas deputāti:** 2026-12-08 no 109 balsojušajiem 14 bez `subject` doka, 15 bez pozīcijas — `/historic-backfill`, operatora laiks.
- **`mentioned` josla** (Šnore, Staķis, Ozols, Pūpols, Lindberga; 2026-09-25: 157–1 196 doki katram) — izskatīšanas vērta tikai mērķēti.
- **Pēc izvēles (handoffi 10-04…10-12):** Kulbergs doki 118396 un 85876; Valainis doc 120027 («ZZS vērsies Satversmes tiesā»); Rinkēviča JEF detaļa #725099; Zeltīta #725159 avots ir Velpa RT; Šlesera citāts doc 123761; Judins doc 26496 (pārlāde); doc 64398 (atvēršana — operatora lēmums). Nav DB: LSM a665578, Diena 2026-03-20 Smiltēna intervija.

*Īpašnieks:* operators (sesijas laiks).

### [OPEN] diena.lv un lsm.lv vecajiem dokiem trūkst ievada

Ielāde salabota 2026-09-23, vēsturiskie doki nav; pārējās partijas izpildītas 2026-10-05. Apakšējā robeža: 63 no 1 270 diena.lv dokiem kopš 07-15 sākas ar atsauces vārdu («Viņš», «Vienlaikus» …). `backfill_truncated_docs.py` to nelabo (`not_longer` 4 no 4). *Rīcība:* backfill ceļā pievienot lapas `description` kā ievadu ([ieteikumi](../docs/audits/2026-10-15-d4-atgusana/needs-review-ieteikumi.md)). *Īpašnieks:* operators.

### [DEFERRED] diena.lv RSS ievāc saistīto virsrakstu sānjoslu → viltus `subject` (doc 87866)

Doc 87866 ir laika prognozes raksts; Rinkēviča vārds tajā ir tikai navigācijas blokā ar saistītajiem virsrakstiem (`instr(content,'Rinkēvič')` = 720), bet junction rinda ir `subject`, un `match_politicians` to atjaunotu (pārbaudīts 2026-09-25). **nra.lv tā pati klase izlabota 2026-12-15** («Lasi arī:» aste, `src/ingest.py::_READ_ALSO_TAIL`); diena.lv sānjosla paliek. Tā nav namesake kolīzija (`negative_patterns` neder) — korpusā ir par daudz, ne par maz. *Trigeris:* otrā instance. *Rīcība:* `_clean_extracted_text` / trafilatura robežu pastiprināšana, ne matcher; rindas dzēšana ar rollback. *Īpašnieks:* operators. Pārcelts no `matcher.md` 2026-08-15 (b).

### [OPEN] Saeimas stenogrammas — pirmais īstais rutīnas solis 2e

Plāna fāzes A–D ieviestas ([plāns](../docs/plans/2026-11-30-stenogrammas-pa-runatajiem.md), CHANGELOG 2026-12-22); 03.12. un 10.12. sēdes apstrādātas ar roku.
- **Pirmais īstais skrējiens:** 17.12. stenogramma, 25.12. «Vēstnesī» vēl nebija (`/dienas-rutina` § 2e). Pirms pārskata pārbaudi, ka skeletā nav sēdes runu.
- **Komisijas balss** kopš 2026-12-24 pārnesas arī uz ziņotāja turpinājuma rindām (45 stenogrammās 714 → 3150 no 6272 runām; 22 no 22 izlasē pareizi). Pārbaudi pirmajā skrējienā.

*Īpašnieks:* nākamā rutīna.

### [OPEN] X citētā un atbildētā tvīta konteksts — atpakaļaizpilde 153 dokiem (plāna 7. solis)

- **Stāvoklis:** konteksta glabāšana ieviesta 2026-11-10 (CHANGELOG 2026-11-10 (3), `documents.context_json`); vecajiem dokumentiem konteksta nav.
- **Rīcība:** `docs/plans/2026-11-10-citetais-tvits.md` 7. solis — vispirms 3 ID zonde, ziņot «aizpildīti N no 153»; izmanto X kontu. Plašākais kandidātu loks: `replies_before_floor` = 2142.
- **Atbilžu robs (15.12.) labots 23.12.:** partija ņem visu pirmo lapu (`limit=40`), ne 10 jaunākās; pieprasījumu skaits nemainās. 8 aktīvākajiem kontiem ar 10 bija zuduši 11 garāki tvīti. Ja kontekstā joprojām parādās nesaglabāti pašu tvīti, tad paņemt tos ar `fetch_tweets_by_ids()`.
- **Īpašnieks:** orķestrators, kad operators saka.

### [BLOKĒTS] tv3.lv raksti netiek ielādēti — gaida TV3 atbildi uz atļaujas lūgumu (2026-11-07)

Releja tvīti rāda uz rakstiem, kuru nav DB (2026-11-07: tv3.lv 49 no 50). TV3 noteikumu 2.3.–2.4. punkts bez atļaujas aizliedz lejupielādi; lūgums nosūtīts ([vēstule un mērījums](../docs/audits/2026-11-07-relay-raksti/README.md)). Līdz atbildei automātiski nelasām. Pēc «jā»: `keyword_filter: true` un ≥2 ielādes dienā (`/feed/` dod ~10 stundas). *Īpašnieks:* operators.

## Video ingest

### [DEFERRED] Video ingest — pirmais reālais ievākums (Kola LTV intervija) + diarizācijas crosstalk sanity-check

- **Stāvoklis:** `SELECT COUNT(*) FROM documents WHERE platform='video'` → **0** (2026-09-25). Ceļš pārbaudīts tikai ar vienu E2E testu (2026-07-22, KNL klips): `@video-extractor` STOP vārti nostrādāja (0 claims), bet diarizācijas robežas uz crosstalk asiņo abos virzienos (CLAUDE.md #13).
- **Rīcība:** pirmais reālais ievākums = **Kola LTV intervija** (mierīgs formāts); Briškena airBaltic debašu video NĒ. Pirms rakstīšanas: (a) brīdinājums, ja `suggested_speakers.json` confidence 0.0; (b) per-segment pārbaude «saturs atbilst runātājam?» (ministra pirmās personas frāzes pret intervētāja «Jūs sakāt»).
- **Trigeris:** operatora atsevišķa sesija (verdikts 51, § Atliktais 51). **Īpašnieks:** operators.
