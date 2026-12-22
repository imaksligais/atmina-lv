# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Aģenti / pipeline

### [OPEN] Aģentu promptu optimizācija — 2026-12-21 kārta ieviesta; atlikums: pirmie īstie skrējieni un Saeimas ielādes skripts

Princips (v4 mērījums, `docs/eval/claim-extractor-prompt-v4-2026-09-30.md`): ieguvumu dod noteikums kodā, ne īsāks teksts; īsina tikai tur, kur ir izmērīta problēma vai reālas izmaksas.

**2026-12-21 kārta (`wc -c`):** `/dienas-rutina` 43,0 → 24,2 KB; `@quality-reviewer` 31,2 → 16,2 KB (vaicājumi `scripts/quality_checks.py`; § A vērtēšanas noteikumi nemainīti); `@graphics-designer` 16,2 → 4,5 KB; `@saeima-tracker` 47,0 → 24,4 KB un `/saeima-ingest` 11,2 → 6,1 KB (ielāde ir skriptā, sk. 2.; pilnais vecais teksts: `git show 259020c6b:.claude/agents/saeima-tracker.md`). Jauni palīgi: `store_day_notes.py`, `check_brief_images.py`, `vote_candidates.py --hunt`.

1. **Pirmie īstie skrējieni:** rutīna, attēls un Saeimas sēde ar jaunajiem promptiem. Ja prompts klūp, labo prompta teikumu, ne tikai iznākumu.
2. **`scripts/ingest_saeima_session.py` ir uzrakstīts (2026-12-22), dzīvā sēdē nav lietots.** Izmēģināts tikai ar 17.12. sēdi uz DB kopijas: 119 no 119 balsojumiem, 9 781 pozīcija, 110 stadijas un visi iznākumi sakrīt ar dzīvo DB (kopsavilkumi ņemti no dzīvās DB). Atlikums: pirmā dzīvā sēde 2027. gadā, īpaši `actual=1` lapa un pārbalsošana.
3. **Mednieku fakti:** 12 dienās 806 vienreizēji palīgskripti; `scripts/vote_facts.py` (balsojuma ķēde, frakcijas sadalījums, dokumenta teksts) būtu viens izsaukums.
4. **`quality_checks.py` un `quote_end_mismatch` precizēti 2026-12-22** (operatora «jā»): dzīvajā DB 253 → 189 karogi, 64 noņemtie izlasīti. Atlikums: karogs paliek, ja žurnālista atribūcija sākas ar raidījuma vai pasākuma nosaukumu (18233, 548421).

*Īpašnieks:* operators.

### [DEFERRED] Stance-fidelity atlikums: matcher neskenē `title`; tvnet maksas ievadi nav atšķirami (2026-11-10)

- **(b6) matcher neskenē `title`.** `src/matcher.py` skenē tikai `content`. Pārmērīts 2026-09-25: `match_politicians(title)` pret junction, web, `scraped_at>=2026-08-26` → **23 pāri / 22 doki no 3 011** web dokiem ar virsrakstu — NElasīti (T18). Instances: doc 4909 (vārds tikai virsrakstā), doki 80022/79087. *Rīcība:* 2. fāze ar `mentioned` lomu (`docs/plans/2026-07-27-matcher-koliziju-plans.md` § 4). *Trigeris (operators 2026-11-09):* skaits aug virs ~23 pāriem mēnesī.
- **(c) paywall vārti ieviesti 2026-11-10** (`src.quality.paywall_marker`, CHANGELOG 2026-11-10 (1)). *Atlikums:* tvnet maksas ievadus pēc teksta atšķirt nevar (266 vecie `is_paywall` karogi bez redzama marķiera, 1 doks ar frāzi) — vajadzētu lapas HTML. *Trigeris:* pozīcija no tvnet maksas ievada, ko noķer `@stance-checker`.

*Īpašnieks:* operators. Rīks: `scripts/audit_quote_fidelity.py` (read-only).

### [OPEN] Medību pēdas @contradiction-hunter (07-25 adversārā pārbaude + 08-03 ekstrakcija)

Punkti 1, 7, Smiltēns no 8 un Dombravas 80/P14 pārbaudīti `/deep-check` 2026-12-15 — neviens nav pretruna (iemesli `logs` `contradiction_hunt`, `date='deep-check-2026-12-15'`); 2–5 un 9 izmesti ar 2026-11-09 verdiktu 22. Numuri paliek, jo uz tiem atsaucas verdikti.

6. **Šlesers Rail Baltica interešu leņķis** (2026-08-12) — pretruna 2019↔2026 atspēkota, bet paliek iespējams **interešu stāsts** (ģimenes tranzīta biznesa plāns 2019, doc 85794, pret #17916); nesējs būtu analīze/sintēze, ne pretrunu virsma.
8. **No handoffiem 10-04…10-10 (nav glabāts):** Čulkova par Rosļikova neatgriešanos pret #704157 — pozīcija nav izvilkta; Siliņa / 1380/Lp14 — vai JV atmeta savu 3 % priekšlikumu; sv#1739 (217/Lp14 Nr. 16) — vai tas ir DUS alkohola aizliegums, kas skar Bērziņa #532031.
10. **No 24.11. (nav glabāts, tikai pēda):** Šuvajeva 742/Lp14 priekšlikumu 5–8 un Šlesera 709/Lp14 saturs nav izlasīts.
11. **Smiltēns un Stambulas konvencija (2026-12-15):** Velps 06.09. (#709114) raksta, ka Smiltēns TV24 «Cīņa par Latviju» 06.09.2026. teicis, ka neatbalstīs denonsēšanu; 30.10.2025. viņš balsoja «Par» izstāšanos (#92471). Tas ir konkurenta atstāsts — vajag raidījuma ierakstu.

*Īpašnieks:* operators — kurš punkts iet `/deep-check`, kurš uz analīzi, kurš tiek izmests.

### [OPEN] Krossavota/divvalodu dublikāti — `possible_duplicate` tīkls kopš 2026-09-24; pārmērīts 2026-12-04, atvērta tikai aklā zona ārpus ±5 d loga

- **Problēma:** viens izteikums ienāk korpusā vairākas reizes ar atšķirīgu `source_url` (divvalodu tvīts; viens notikums vairākos izdevumos, arī dažādos datumos; paša RT par savu tvītu), tāpēc idempotences trijnieks `(opponent_id, source_url, topic)` to nesedz. 08-25 vienā dienā noķerti 12 dublikāti; 08-12 #689553/#689555 (LETA → diena.lv) uzpūta pārskata sadaļu. Jauna instance: 52682 (lsm.lv) ↔ 52696 (nra.lv) no 09-23 backfill atskaites.
- **Kas ir:** koda tīkls `src/analyze.py:743–790` `possible_duplicate` (`stated_at` ±5 d + vektors; `beac0d35`, 2026-09-24, `tests/test_possible_duplicate.py`); `logs` nostrādāšanu neglabā, tāpēc dzīvā pierādījuma vēl nav.
- **Pirmā reālā nostrādāšana 2026-09-30:** Bražes 3 tās pašas dienas tvīti par Krievijas pilsoņa uzturēšanās atļauju — #725120 un #725121 pret #725119 (vektora attālums 0,373/0,374); aģents izvērtēja, ka saturs atšķiras (kompetence / «4 mēneši» / konkrēta prasība), un glabāja visus trīs. Tīkls ziņo, nebloķē — kā paredzēts.
- **2026-10-10:** Gorkšs #737551 pret #737520 (attālums 0,33) — aģents izvērtēja, ka saturs atšķiras, glabāja abus. Tīkla aklā zona: Bergholca #737561 (doc 130723, angļu valodas atkārtojums 10-09) dublēja #731042 (09-30) — 9 dienas, ārpus ±5 d loga; noķēra tikai pretrunu meklēšana, dzēsts ar `data/rollback_rutina_vakars_2026-10-10.sql`.
- **Pārmērīts 2026-12-04** ([`docs/audits/2026-12-04-vienas-dienas-dublikati.md`](../docs/audits/2026-12-04-vienas-dienas-dublikati.md)): 30 d logā 352 grupas, 869 pāri ar dažādu avotu; zem tīkla sliekšņa (L2 ≤ 0,398) 90 pāri 66 grupās — tīru dublikātu 0, daļēji 35, atšķirīgi 55; kontrolē no 779 atkritušajiem 0 dublikātu un 2 daļēji no 24. Attālums daļējos no atšķirīgiem nešķir (mediāna 0,378 pret 0,385).
- **Rīcība:** nav. Četri pāri no 09-17 izšķirti 2026-12-04 (§ Atliktais 57). Atvērts paliek tikai tīkla aklā zona ārpus ±5 d loga (Bergholca gadījums); jauns fakts: tīrs dublikāts, kas radies pēc 2026-09-24.
- **Īpašnieks:** operators. Pierādījumi: `docs/audits/2026-09-25-backlog-triaza/triage_agenti-pipeline.md`.

### [OPEN] `find_inversions` — `speaks()` nosaka lomu pēc pieminējuma; aklās zonas raža nav triāžēta

- **(b) Viltus inversija:** `speaks()` joprojām nosaka lomu pēc pieminējuma, ne pēc runas akta (doc 99611: runājošs subjekts Hermanis atgriezts kā inversija). `find_inversions(days=7)` 2026-09-25 → **39 inversijas / 342 kandidāti** (nelasīti).
- **(a) Aklā zona — doki ar `mentioned`, bet bez neviena `subject`:** tagad skaitīta (`recovery_survey` `blind_no_subject`, `ae9d926d`, 09-24) → **543 doki / 7 d**; ražas triāža nav izdarīta. Blakus: ATGŪŠANA 7 dienās 34 pāri (web 32, vestnesis 2, twitter 0, x_mention 0) — pārbaudīt, vai josla vispār var trāpīt tvītam.
- **Secība:** vispirms labot (b), tad (a) ražas triāža uz 543 dokiem — citādi triāžā skaitās tie paši viltus pozitīvie. Ja raža < ~10 %, verdikts uz § Ne-darīt ar skaitli.
- **Raža izmērīta 2026-10-15 (D4, joslas ar subjektu, ne aklā zona):** `inversion`+`beside_subject`, web, ≥2 signāli, 90 d — 303 pāri → 155 pozīcijas (51 %). Atlikums (web 1 signāls 196, twitter 60, vestnesis 76) — operators. [`docs/audits/2026-10-15-d4-atgusana/`](../docs/audits/2026-10-15-d4-atgusana/README.md)
- **(f) IZPILDĪTS 2026-10-18:** `recovery_survey` un `pending_quoted_mentioned` izlaiž (doc, pid) pāri, kam claim ar to pašu `opponent_id` + `source_url` jau ir; skaits `already_claimed` ATGŪŠANA rindā. Dzīvajā DB 90 d: 1/142 atgrieztajiem (doc 96603 pid 189 — stampēts subjekts ar vēlāk pieliktu NULL `mentioned` saiti), izlaisti 3. `find_inversions` (audita pārbaude 15) tos joprojām skaita. **Atlikums:** izlaistie pāri netiek zīmogoti, tāpēc 15. pārbaudes bāzlīnija tos joprojām skaita (piezīme pie tās). *Īpašnieks:* koda darbs.
- **(d) IZPILDĪTS 2026-11-10:** `mark_recovery_evaluated(doc, pid, iemesls)` ieraksta `logs` zīmi; apsekojums tādu pāri izlaiž, kamēr zīme ir jaunāka par doka `scraped_at` (`tests/test_recovery_survey.py`). Dzīvajā DB lietots kopš 2026-11-10 (221 zīme līdz 2026-11-24).
- **(e) Rindā nonāk pāri, kur politiķis tikai `mentioned`** (2026-10-11: doc 131135 Stendzenieks, 131197/131200/131202 Tavars) — `plan_extraction` tvēruma jautājums, nav labots.
- **Īpašnieks:** operators (izmeklēšana pirms koda). Pašcitēšanas daļa (c) slēgta 2026-10-14 (verdikts C8, `0429f5f0`).

### [OPEN] Stance šūnas pārskata tabulās arvien garākas — 26/41 pārsniedz 30 vārdus
- **Problēma:** 2026-10-25 26 no 41 dienas pozīcijas stance ir > 30 vārdi (10-24: 12). Pārskata proza tiek pārbaudīta (§ H), šūnas — nē; tās nāk no `claims.stance`. Vaicājums: `SELECT count(*), sum(length(trim(stance))-length(replace(trim(stance),' ',''))+1 > 30) FROM claims WHERE claim_type='position' AND id BETWEEN 747481 AND 747524 AND stated_at >= '2026-10-25'`.
- **Rīcība (operators 2026-11-09):** garuma robeža ekstraktorā — NĒ (§ Ne-darīt, 2026-08-22). Risināt pārskata tabulā: īsāka šūna vai izvēršams teksts (`@brief-writer` vai veidne). *Īpašnieks:* koda darbs nākamajā UI kārtā. Kopš 2026-11-20 ekstraktorā gan ir >45 vārdu robeža (`stance_too_long`).
- **Pārmērīts 2026-12-08 — vairs neaug:** 14 rutīnas dienās (24.11.–07.12., `src.briefs.routine_day_window` pār `claims.created_at`, `claim_type='position'`) > 30 vārdiem ir 967 no 1 447 pozīcijām (67 %), mediāna 34 vārdi; 10-26…11-08 — 504 no 766 (66 %). > 45 vārdiem — 3 (758023, 758606, 758807), visas pēc `scripts/apply_stance_fixes.py` labojuma, kas `stance_too_long` līdz 2026-12-08 nepārbaudīja (tagad atsaka).

### [OPEN] «Norāda» prognozei vai skaitlim — plašā klase ārpus RUBRIKA 6. klases (2026-11-16)
- **Ieviests 16.11.:** šaurais noteikums — faktu pasniedzošs verbs uz pārmetumu nosauktai personai/organizācijai = B (RUBRIKA 6. klase, `claim-extractor.md` § 3.6). Mērījums (viens `@stance-checker` skrējiens, `docs/audits/2026-11-16-norada/`): 37 pozīcijas — 5 zināmie vecie teksti + 32 ar «norāda» kopš 12.11. Šaurie zināmie 2 no 2 (753546, 753867) — NE akli, noteikums rakstīts pēc tiem; 32 aklajās kontrolēs 1 jauns īsts trāpījums (753843, izlabots), viltus karogu 0. Īstais tests — vakara 2d.
- **Atlikums:** plašā klase — «norāda» prognozei, skaitlim vai strīdīgam faktam bez nosauktas personas (753771, 753797, 753800; rutīnā laboti uz «raksta/saka») — noteikums to nenoķer (0 no 3). Apjoms: `SELECT count(*) FROM claims WHERE claim_type='position' AND lower(stance) LIKE '%norāda%'` (16.11.: ~660 sākas ar «Norāda» no 11 442). Paplašināt tikai ar mērījumu, cik kontroļu tas karogo.
- **Pārmērīts 2026-12-08 — klase sarukusi:** 14 rutīnas dienās (24.11.–07.12.) ar «Norāda» sākas 36 no 1 447 pozīcijām (2,5 %; 10-26…11-08 — 55 no 766, 7,2 %), «norāda» satur 112 (7,7 %; agrāk 160, 20,9 %). Pēc stance teksta (avoti nav lasīti) ~8 no 36 pasniedz skaitli vai prognozi. Visā DB ar «Norāda» sākas 714 no 13 592.

### [OPEN] Pretrunu teksti par gariem — īsais formāts (2026-12-10)
- **Izdarīts 10.12. (operatora «jā»):** 8 garākie kopsavilkumi īsi (152–403 → 75–109 vārdi) un 4 kartīšu labojumi; `scripts/fix_pretrunas_isi_2026-12-10.py`, deploy 40ee3351. Griesti: `quality-bars.md` § Pretruna.
- **Atvērts:** (1) pārējās publicētās pretrunas virs griestiem, partijām pa ~8, katra caur `check_contradiction.py --draft`; (2) balsojuma kartītē rādīt frakcijas sadalījumu, ķēdi un procedūras zīmi; (3) virsrakstu rādīt pretrunas lapā. (2) un (3) vajag plānu.
- `extra_sources` glabājas pie pretrunas. Pārbaude ar `--id` izmanto citāta fragmentu, lasītājs pēc publicēšanas saņem saiti (`tests/test_check_contradiction.py`).

### [OPEN] Pretrunu meklēšana pēc 2026-11-13 — nākamais slānis, Jev solis rutīnā, solījumu saraksts
- **(14.11., pēc #69 atsaukuma) #65 un #68 pārbaudītas — paliek.** #65: visi 8 balsotie priekšlikumi ir Mitrevica «minimālais uzturlīdzekļu apmērs» (titania 3868B), kā tekstā. #68: 11 balsotie priekšlikumi — PRO/ZZS/LPV citas ministriju struktūras un procedūra, visur «Pret», kas atbilst KEM atbalstam; pret-KEM priekšlikumi Nr. 3, 5, 18, 19, 21 netika balsoti (stenogramma: «Deputāti neiebilst»), DB ķēde pilna. `check_contradiction.py` priekšlikuma balsojumam rāda likumprojekta aprakstu (`saeima_votes.summary`), ne priekšlikuma saturu.
- **Stāvoklis:** `docs/audits/2026-11-13-pretrunu-faktu-parbaude/README.md` (§ 3 īsais saraksts, § 5 solījumi, § 6 pārgājiens). Vēsturiskais pārgājiens deva 3 kandidātus no 347 Opus lasītiem pāriem: #69 un #70 publicēti, #71 nepublicēts.
- **Atvērts:** (1) slānis p 0,3–0,4 — 443 pāri, ~1,5 milj. tokenu, sagaidāmi 1–2 kandidāti (operatora lēmums); (2) Jev īsais saraksts ir rutīnā kopš 2026-11-15 (`dienas-rutina.md` 3. solis, `scripts/jev_contradiction_shortlist.py`), un mednieku noraidīto kandidātu failos `in_shortlist` tiek pierakstīts (08.12.: 55 faili `.scratch/hunt*`, 779 kandidāti — 484 sarakstā, 295 ārpus tā); kopsavilkums kopā ar izdzīvojušajiem nav izdarīts, filtru (pieprasījumi, procedūra) statuss nav pārbaudīts; (3) **33 gaidošo solījumu (`solijumi_triage.json`, `status=waiting`) pārbaude 2026-11-30 — 16 izšķirti, 0 pretrunu:** 12 «valdības» (Šlesers ×4, Ašeradens ×3, Šuvajevs ×2, Jurēvics, Siliņa, Indriksone) — turēti: uzticības balsojumā 8649 «Par» AS 40, NA 10, LPV 7 (5 «Pret», 2 nebalsoja — #72 klase, operators 19.11.), «Pret» JV 6, PRO 10, SV/AJ 13; JV, PRO, SV/AJ un LPV ārpus valdības; Indriksones 729927 nav pārbaudāms solījums. Valainis ×4 — ZZS ārpus Saeimas: 20409 turēts, 532503/532505/532506 nosacījums «ZZS valdībā» neiestāsies. Solījumu medības uz pārējiem 79 politiķiem NEpaplašina (13.11. kritērijs). **Gaida balsojumu (17):** 2027. gada budžets (9), Stambulas konvencija (2), Šlesers 717657 (Satversmes 110. p.) un 753244 (deputātu kompensācijas), Jurēvics 615820 (KNAB konkurss) un 747518 (TUA), Indriksone 704104; nekonkrēts — Šlesers 717744; (4) `@devils-advocate` prompta cietais DB ceļš (`get_db('data/atmina.db')`; «When to Run» un «Delete via DB» laboti 2026-12-08); (5) pretrunas lapas «Darbi» kartīte priekšlikuma balsojumam nepasaka, ko priekšlikums paredzēja (#71 dēļ tā nav publicēta).
- **(18.12., pēc 10.12. un 17.12. rindas) Gaida 17.12. sēdes stenogrammu (~25.12.):** N. Ābola #777870 ↔ 8808 (7/Lp15 galīgais «Pret»; melnraksts `.scratch/hunt-2026-12-18/G3_draft_1.json`), V. Stepaņenko #777872 ↔ 8869 (26/Lp15). Spriedumu iepriekš nenoteikt; kad stenogramma ir, — `@contradiction-hunter` šiem pāriem. Pāri, kas gaidīja 03.12. stenogrammu (Kučinskis, Lībiņa-Egnere, Žemaitis, Putra), 18.12. izvērtēti: nav pretrunas (`rejected-G1/G6/G13.json`).
- **(30.11.) Balsojumu īsā saraksta divi robi** (29.11. «trūka 998/Lm14, 1084/Lm14, 15/Lm15, 14/Lm15»): (a) `load_bills()` lēmuma projektu (`Lm`) ķēdi, kurā visi balsojumi ir procedurāli (iekļaušana darba kārtībā, nodošana komisijai), atzīmē kā nebūtisku un izmet — bet `Lm` projektam noraidīta nodošana komisijai ir tā liktenis; (b) top-10 griezums: 15/Lm15 Kučinskim 34. vietā, 14/Lm15 Vitenbergam 33. vietā. Pārbaudīts ar roku 30.11.: Kučinskis 758283 un Vitenbergs 758274 — pretrunas nav; Putra 758276 pret abām LVM ķēdēm — @contradiction-hunter 0 kandidātu (visi 5 balsojumi procedurāli, T14; projekti prasīja vienreizēju uzkrājuma iemaksu, pozīcija ir par kārtējām dividendēm). Labojums (a) skar T14 robežu — lēmums pirms koda.
- **(15.12.) Robs (a) otrreiz:** `shortlist()` (`src/vote_candidates.py`) pozīcijas virzienā izlaiž nenosauktas procedūras ķēdes, tāpēc neviens šīs dienas saraksts nerādīja 51/Lp15, 977/Lp14, 836/Lp14, 826/Lp14 (pretruna #89) un 12/Lp15 (graudu tranzīts, Vitenbergs); visas atrada tikai SQL. *Rīcība:* tādas ķēdes rādīt atsevišķā blokā ar «TIKAI PROCEDŪRA (T14)», kā `--votes-day` to jau dara.
- **Īpašnieks:** operators izlemj (1); pārējais — orķestrators.

### [OPEN] Puntulis: #615925 (2026-07-30) pret gaidāmo lēmumu par Nacionālā teātra direktoru (2026-12-01)

Jūlijā Puntulis apturēja projektu «līdz galīgā tiesas nolēmuma spēkā stāšanās brīdim» (#615925); par apsūdzēto teātra direktoru 02.12. saka, ka lēmumu nepieņems steigā (#758754; fons — doc 176482). Punkts bija handoffos 01.–05.12. un pēc tam izkrita. *Trigeris:* Kultūras ministrijas lēmums par direktora palikšanu amatā. *Rīcība:* pretrunu pārbaude #615925 pret jauno pozīciju caur `@contradiction-hunter` un `@devils-advocate`; līdz lēmumam pāra nav. *Īpašnieks:* orķestrators.

