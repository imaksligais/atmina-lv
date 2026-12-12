# Izpildītie handoffi

Šeit guļ handoffi, kuru darbs ir pabeigts. Tie netiek uzturēti un var saturēt novecojušus skaitļus — **nelasi tos kā pašreizējo stāvokli**.

Pirms arhivēšanas (2026-09-22) katrs tika pārbaudīts pret dzīvajiem dokumentiem: neizpildītie punkti jau bija pierakstīti backlogā, tāpēc nekas netika zaudēts.

- `HANDOFF-2026-09-07-verdiktu-izpilde.md` — 2 atvērti punkti pārcelti: `BACKLOG.md` r. 116 (tukšo `name_forms` ASCII varianti) un `backlog/matcher.md` r. 133 (Toro/Gobzems formas paliek; verdikta rinda 29 ir pretrunā faktam un netiek izpildīta).
- `HANDOFF-2026-09-15-cloudflare.md` — pabeigts: `atmina.lv` NS rāda uz `gail/jakub.ns.cloudflare.com`, deploy iet caur `scripts/deploy.sh`.
- Pārējie septiņi bija bez atvērtiem punktiem.

## 2026-09-27 — vēl 12 faili

Pārvietoti 11 handoffi un viens to-do fails; `docs/` paliek tikai pašreizējais `HANDOFF-2026-09-27-15-saeima.md`. Katrs atvērtais punkts pārbaudīts pret git vēsturi, CHANGELOG, backlogu un DB (tikai lasot). Neizsekotie punkti pārcelti uz `docs/HANDOFF-2026-09-27-15-saeima.md` § Gaida operatoru — turpmāk «09-27 handoffs».

- `HANDOFF-2026-09-02-doc-audit.md` — dokumentācijas labojumi izpildīti 09-07 (pārbaudīts `claim-extractor.md` 7. noteikums un `daily-routine.md`), Toro/Gobzems `1ad3af9c`, avota etiķete no `source_domain` `1fbf37ee`, 418 nechunkoti doki — `BACKLOG.md` § Ne-darīt. Atvērts palika tikai doc 95002 (pid=1 `subject` bez vārda tekstā) → 09-27 handoffs.
- `HANDOFF-2026-09-06-temas-airbaltic.md` + `TODO-2026-09-06-temas-airbaltic.md` — izpildīti (`2b48c541`, `8a82c5ae`, `f9f9c3e2`); 2. kārta — `backlog/vietne-ui.md` § Tēmu direktorija; `quality-bars.md` jau saka «visi seši» un tam ir sadaļa «Sintēze». Novērojums bez rīcības (to-do pats teica «pierakstīt, nelabot»): direktorijas pretrunu skaits (bez JOIN) un detaļu lapa (INNER JOIN) var atšķirties, ja `opponent_id` ir bārenis. Relatīvās saites pārrakstītas uz `../../../`.
- `HANDOFF-2026-09-22-rutina.md` — TypeSafe ēna un (a)–(f) atlikumi `backlog/dati-db.md`; Melbārdes `party` labots 09-23 (`data/rollback_melbarde_party_2026-09-23.sql`); 09-22 pavediens publicēts (09-23 handoffs). Vēstneša akts «1 no 19» — novecojis, diena publicēta.
- `HANDOFF-2026-09-23-backfill.md` — pārlāde un ievads `backlog/avoti.md`, izmēģinājuma atlikums `backlog/dati-db.md` § 2026-09-23; DB momentuzņēmums dzēsts (`145f1aa7`).
- `HANDOFF-2026-09-23-diena2.md` — momentuzņēmumi `145f1aa7`, spoguļa sync `255dc20a`, garumzīmju vārtu FP `61a50919`, 3. partija `backlog/avoti.md`, kailie claim ID `backlog/agenti-pipeline.md`. Uz 09-27 handoffu: pretruna #52, 80 pazeminātie politiķi.
- `HANDOFF-2026-09-23-nakts.md` — push izdarīts; DST, dublikātu vārti un RT pakošana ieviesti (`docs/plans/2026-09-23-rutinas-uzlabojumi.md` § Statuss); ieplānotā ielāde — § Ne-darīt; Putras `role` DB jau labots; releja sloti rindā `backlog/matcher.md` § «`subject`» lomai; graphics CLI `backlog/dati-db.md` 09-22 (f). Uz 09-27 handoffu: doc 114881, Baško divas tēmas, #718086/#718085.
- `HANDOFF-2026-09-23-vakars.md` — karodziņu noteikums CHANGELOG 2026-09-23 (6); 1. partijas atradumi `backlog/dati-db.md` § 2026-09-23; `analizes.html` 15 px `backlog/vietne-ui.md`; momentuzņēmumi un spoguļa sync — izdarīti. Bez atvērtiem punktiem.
- `HANDOFF-2026-09-24-rutina.md` — 09-24 sēdes audits izdarīts 09-27; A / B etiķetes slēgtas 09-25; rollback faili komitēti; 1120/Lm14 ir DB (balsojums 8310); Ašeradena `role` — `BACKLOG.md` § Atliktais 61; Stepaņenko veto — `backlog/dati-db.md` (a4)–(a6); Ceļapīters — § Ne-darīt. Uz 09-27 handoffu: Saeimas kods un dati, Kulberga dienasgrāmatas pārbaude, #718013, doc 115440.
- `HANDOFF-2026-09-25-higiena-varti.md` — Task E `2dfd3dd7`; 15. Saeimas gatavība izdarīta 09-27; 09-25 sociālie melnraksti publicēti (`cbc9bb54`); F5, @AtminaLV retvīti un Zīle — backlogā. Uz 09-27 handoffu: četri koda sīkumi un `print_routine()` pēc pusnakts.
- `HANDOFF-2026-09-26-pecpusdiena.md` — laika joslas `mentioned` `backlog/matcher.md`, #718094 `backlog/dati-db.md`. Uz 09-27 handoffu: aklās zonas josla, 9 Vēstneša pāri.
- `HANDOFF-2026-09-26-vakars.md` — divi punkti jau IZDARĪTI (CHANGELOG 2026-09-26 (4), (5)); vecie dublikātu pāri `BACKLOG.md` § Atliktais 57. Piezīmes #647 partiju apzīmējumi — nav rīcības (inv. #8, publicēta piezīme). Uz 09-27 handoffu: #718005, sv#1739, 1168/Lp14, #724919.

Atsauces uz vecajiem ceļiem atstātas iesaldētos pierakstos (`docs/audits/`, `docs/funding/repo-sync.md`, pabeigtais `docs/plans/2026-09-05-strukturas-tirisanas-plans.md`); dzīvajos dokumentos (`backlog/vietne-ui.md`, `docs/plans/2026-09-23-rutinas-uzlabojumi.md`) tās nomainītas uz šo mapi.

## 2026-10-05 — vēl 10 faili

Pārvietoti 10 handoffi (09-27…10-03). `docs/` paliek `HANDOFF-2026-09-30-claim-extractor-parbuve.md` (uz to kā dzīvo plānu atsaucas `BACKLOG.md` 50(e)), `HANDOFF-2026-10-04-velesanu-rezultati.md` un `HANDOFF-2026-10-05-15saeima-seed.md`. Katrs atvērtais punkts pārbaudīts pret git vēsturi, CHANGELOG, backlogu, abiem jaunākajiem handoffiem un DB (tikai lasot). Neizsekotie punkti pārcelti uz `docs/HANDOFF-2026-10-05-15saeima-seed.md` § Pārcelts no arhivētajiem handoffiem (10-05) — turpmāk «10-05 handoffs».

- `HANDOFF-2026-09-27-15-saeima.md` — pārslēgšana uz 15. Saeimu — `backlog/saeima.md` [OPERATOR] 15. Saeima; doc 95002 → `mentioned` 09-28 (`8a57f192`); #51/#52 izlemti (NEpublicēt); citāti, datumi un pārklājošās pozīcijas pārbaudīti 09-28 bez izmaiņām (09-28 nedēļas handoffs); posmu klasifikators — CHANGELOG 2026-09-28 (3); balsojuma 7190 kopsavilkums ir māsas balsojuma konvencija (`BACKLOG.md` § Ne-darīt); Vēstneša doki 116793/116794 izskatīti 10-05 sweep; aklā zona — `backlog/agenti-pipeline.md` § `find_inversions` (a). Uz 10-05 handoffu: 6192/sv#1739/«Paziņojums», 80 pazeminātie politiķi + doc 115440, doc 114881, `print_routine()` un koda sīkumi.
- `HANDOFF-2026-09-28-dienas-rutina.md` — a8 un doc 119004 slēgti 10-01 (`docs/audits/2026-10-01-rutinas-atlikumi-triaza.md`); doc 118974 ir tas pats «X stunda Silgalē» raidījums kā 119337 (09-15 lēmums — neizvilkt). Uz 10-05 handoffu: Kulberga citāts doc 118396.
- `HANDOFF-2026-09-28-nedelas-parskats.md` — `focus.py` 8 dienu logs paliek apzināti (CHANGELOG 2026-09-28 (2)); `date.today()` render kodā vairs nav; #29 frāze «Apvērsuma tendence» DB un `output/` vairs nav; #770 — `backlog/saeima.md`. Uz 10-05 handoffu: balsojumu kartītes čips, piezīmes nedēļas pārskatam 28.09.–04.10.
- `HANDOFF-2026-09-29-dienas-rutina.md` — Hermaņa veto — `backlog/dati-db.md` TypeSafe žurnāls; doc 119337 izlemts; Valaiņa pirmavots glabāts kā #725092, LDDK — dublikāts #724749. Bez atvērtiem punktiem.
- `HANDOFF-2026-09-30-citatu-triaza.md` — 17 OPERATOR un 4 HOLD izpildīti verdiktos (`docs/verdikti-2026-10-01.md` C1–C8, atvērtie jautājumi 1–5); visa korpusa pārbaude — `BACKLOG.md` 50(e); #689653 gaida pārskatīšanas rindā (`review_status='needs_review'`); claim-extractor pārbūve — `docs/HANDOFF-2026-09-30-claim-extractor-parbuve.md`; sociālie melnraksti komitēti (`f4dd442b`). Bez atvērtiem punktiem.
- `HANDOFF-2026-09-30-dienas-rutina.md` — Uzulnieks izdarīts 10-01; #725113 `reviewed`; doc 120742 atrisināts 10-01 (`ffcba51f`); TypeSafe — `backlog/dati-db.md` a10; X pavediena melnraksti arhivēti (`0359beb0`). Uz 10-05 handoffu: junction lomas (120049, 120019, 120172, 120749, Abu Meri), #725139, #725159, #725092, Tavars.
- `HANDOFF-2026-10-01-dienas-rutina.md` — Uzulnieks izdarīts. Uz 10-05 handoffu: redakcionālā noteikuma ratifikācija, 10-01 paritāte, Siliņa / 1380/Lp14, doc 121897, garumzīmju vārti, likumu tests, spogulis un DMARC.
- `HANDOFF-2026-10-01-matcher-un-dokumentu-tirisana.md` — dokumentu tīrīšana izpildīta (CHANGELOG 2026-10-01 (4), (5)); (a)–(d) un 384 rindas — verdikti B1–B4, A2 (atlikums `backlog/matcher.md` (b)); Zalāns — `BACKLOG.md` «2026-10-01 verdiktu atlikums». Uz 10-05 handoffu: spogulis.
- `HANDOFF-2026-10-02-dienas-rutina.md` — publicēts; #729774 dzēsts 10-03; 13 Vēstneša pāri izvilkti 10-03; Gātere izdarīts (`aef8e5d7`); `title[:1]` labots `c990e4f3`; melnraksti arhivēti; TypeSafe — `backlog/dati-db.md`. Uz 10-05 handoffu: apzīmējumi 729761/729767/729770, #725099, 10-01 paritāte, Ņenaševas RT.
- `HANDOFF-2026-10-03-dienas-rutina.md` — CVK rezultāti — 10-04 un 10-05 handoffi; stenogrammas 122684/122685 izskatītas 10-05; Kozlovska veto — `backlog/dati-db.md`; KNAB klusuma perioda vārdi neminēti apzināti. Uz 10-05 handoffu: vārdabrālis doc 123460, 9 Rinkēviča pozīcijas nedēļas pārskatam.

Atsauces uz jaunajiem ceļiem nomainītas dzīvajos dokumentos `docs/HANDOFF-2026-09-30-claim-extractor-parbuve.md` un `docs/plans/2026-10-01-dokumentu-tirisana.md`; iesaldētie pieraksti nav aiztikti.

## 2026-10-09 — vēl 7 faili

Pārvietoti 7 handoffi (10-04…10-07). `docs/` paliek abi pašreizējie (`HANDOFF-2026-10-08-atlikumi.md`, `HANDOFF-2026-10-08-vad-x.md`) un `HANDOFF-2026-09-30-claim-extractor-parbuve.md`: uz to kā dzīvo plānu joprojām atsaucas `BACKLOG.md` 50(e), un slānis `later` (5 315 pozīcijas, ievade `later_tviti/`) vēl nav palaists. Katrs atvērtais punkts pārbaudīts pret git vēsturi, CHANGELOG, backlogu un DB (tikai lasot). Neizsekotie punkti pārcelti uz `docs/HANDOFF-2026-10-08-atlikumi.md` § Gaida operatoru (pārcelts 2026-10-09) — turpmāk «10-09 handoffs».

- `HANDOFF-2026-10-04-velesanu-rezultati.md` — pārskats par 10-04 publicēts (`4449c2f6`); Žuravļevs #729909 dzēsts; Šlesera 7 saites, lomu inversijas 123749/124191 un Stepaņenko vārdabrāļa saite (doc 122050) laboti 10-05; quality WARN #729877/#729878/#729934 izvērtēti 10-06 triāžā; ievēlēto saraksts — `backlog/dati-db.md` [OPEN] 15. Saeimas 54 jaunie deputāti; Indriksones «52:0» un `1058/Lp14` — `BACKLOG.md` § Ne-darīt; Ceriņa TypeSafe veto → `backlog/dati-db.md` ēnas žurnāls. Uz 10-09 handoffu: Smiltēns #729887, Urbanovičs, Šlesera citāts doc 123761.
- `HANDOFF-2026-10-05-15saeima-seed.md` — 52 seedēti un publicēti (`b2fb9095`, `0790b530`); vārdabrāļi (Kleinberga, A. Klementjevs, Eduards Zivtiņš, J. Ivanova, V. Stepaņenko) seedēti; Lūses saites un `@StepanenkoJulij` — 10-05; 6192 kopsavilkums ir (CHANGELOG 2026-10-07 (8)); Tavaram `@Edgars_T` (CHANGELOG 2026-10-08 (11)); 10-04/10-05 NEEDS_REVIEW izvērtēti 10-06; apzīmējumi 729761/729767/729770 — operatora lēmums 10-06 (CLAUDE.md § Standing Decisions: asums nav iemesls dzēst); likumu tests — `backlog/repo-higiena.md`; CVK oficiālais saraksts — `backlog/dati-db.md`; Lūses `negative_patterns` — `backlog/matcher.md` § Lūša; spogulis sinhronizēts 10-07 (`docs/funding/repo-sync.md`); DMARC — `wiki/operations/cloudflare-security.md`. Uz 10-09 handoffu: no 10-05 pārceltā bloka — junction lomas, 123460, #725139, pozīcijas pēc izvēles, redakcionālais noteikums, Saeimas paritāte un dati, 80 pazeminātie + doc 115440, doc 114881, koda sīkumi, nedēļas pārskats 28.09.–04.10.; no paša faila — «Šleseri», 30 deputāti bez `subject` dokiem, Dimants, Kulbergs doc 85876, `--xv1-*` CSS.
- `HANDOFF-2026-10-05-dienas-rutina.md` — publicēts (`abd491a7`); Vaidere → Rosļikovs saite salabota (CHANGELOG 2026-10-08); `coalition_status` — `backlog/dati-db.md`; 651213/655623 — T20 / § Ne-darīt; pretruna #27 atsaukta apzināti (CHANGELOG 2026-09-30 (2)); Levrence, Braže, Līdaka, Abu Meri #730611 — operatora lēmumi 10-05; MMN izslēgšana — 10-08 vad-x handoffs (Krusts); 2b solis rāda vecos pārus katrā rutīnā. Uz 10-09 handoffu: skeleta sīkumi, Čulkova ↔ #704157, Urbanovičs, R. Šlesera un Abu Meri lomas.
- `HANDOFF-2026-10-06-dienas-rutina.md` — publicēts (`5652328a`); #730684 dzēsts; pretruna #54 publicēta (CHANGELOG 2026-10-07 (10)); 6 NEEDS_REVIEW izvērtēti vai dzēsti (DB); A grupa atjaunota; TypeSafe — `backlog/dati-db.md`; 651239/651192 — konvencija. Uz 10-09 handoffu: `review_status` filtrs skeletā, Pujāts/126730, Štāls, 52 dzēsto pozīciju tvīti X cilnē, #689653.
- `HANDOFF-2026-10-06-saeimas-aktivitate.md` — funkcija live (CHANGELOG 2026-10-06 (2)); Briškena `role` — `backlog/dati-db.md` § Pilna amatu pārskatīšana; nulles cilnes slēptas (CHANGELOG 2026-10-08 (7)); Task 9 — `BACKLOG.md` 67. Uz 10-09 handoffu: divi 10-06 X pavedieni ar statusu «NEPOSTĒTS».
- `HANDOFF-2026-10-07-nakama-sesija.md` — polaritāte, pusloks, FP7, EP bio, ≤10 aģenti — izdarīts (CHANGELOG 2026-10-08 (2), (5), (6), (7), (8)); autora uzvārda grep — 10-08 atlikumu handoffa 4. punkts. Uz 10-09 handoffu: T21, Kļaviņa foto CF kešs.
- `HANDOFF-2026-10-07-vad-parrekins.md` — pabeigts (`9c760fbb`); ģeneratora § 5/§ 6 kārtošana slēgta (CHANGELOG 2026-10-08 (10)). Bez atvērtiem punktiem.

Atsauces uz jaunajiem ceļiem nomainītas dzīvajos dokumentos `backlog/dati-db.md` un `docs/plans/2026-10-05-15-saeimas-deputati.md`. Iesaldētie pieraksti nav aiztikti: `docs/funding/repo-sync.md`, `docs/social/2026-10-07-rlatvia-jaunumi.md`, `scripts/fix_links_2026-10-05b.py` docstring un savstarpējās atsauces arhivētajos failos.

## 2026-10-14 — vēl 6 faili

Pārvietoti 6 handoffi (10-08…10-12). `docs/` paliek pašreizējais `HANDOFF-2026-10-14.md` un `HANDOFF-2026-09-30-claim-extractor-parbuve.md`: uz to kā dzīvo plānu joprojām atsaucas `BACKLOG.md` 50(e), un slānis `later` nav palaists (tā «Atvērtie operatora jautājumi» izlemti `docs/verdikti-2026-10-01.md`). Katrs atvērtais punkts pārbaudīts pret git vēsturi, CHANGELOG, backlogu, 10-13 handoffu un DB (tikai lasot). Atšķirībā no iepriekšējām reizēm neizsekotie punkti pārcelti tieši uz `backlog/*.md`, ne uz jaunāko handoffu.

- `HANDOFF-2026-10-08-atlikumi.md` — Par/Pret/Atturas josla, `aria-label`, `[NESKAIDRS]`, fonts, Personas rail — `backlog/vietne-ui.md`; Morozs/Plaude — `backlog/dati-db.md`; 10-01 paritāte — 10-12 (trūkst 0); `print_routine()` ņem rutīnas dienu; `--xv1-*` — `2d046910`; Kļaviņa foto live = lokālais (md5); #689653 izvērtēts; Urbanovičs — 10-12; Ņenaševas RT — `backlog/avoti.md`; `Paziņojums` — `backlog/saeima.md` (e2); skeleta `review_status` — CHANGELOG 2026-10-10 (2); nedēļas pārskats 28.09.–04.10. — izlemts neuzrakstīt; autora uzvārda grep — spoguļa sync solis (`docs/funding/repo-sync.md`). Uz backlogu: junction lomas, 123460, #725139, pozīcijas pēc izvēles, redakcionālais noteikums, Siliņa/sv#1739, 80 pazeminātie + 115440, 114881, koda un skeleta sīkumi, Smiltēns, Čulkova, T6 (Štāls, «Stabilitātei!»), «Šleseri», 30 deputāti bez `subject`, Dimants, 52 dzēsto pozīciju tvīti, T21. Abi 10-06 X pavedieni joprojām «NEPOSTĒTS» — novecojuši, operatora ziņā.
- `HANDOFF-2026-10-08-vad-x.md` — punkti 1–8 izpildīti; Kulberga citāts doc 129543 — lēmums; 731045/731047 izvērtēti; TypeSafe — veto izslēgts (CHANGELOG 2026-10-12 (8)); @D_Straubergs — `4fa9f661`; atgūšanas pāri — `backlog/agenti-pipeline.md` § `find_inversions` (d); Krusts — `backlog/dati-db.md`. Uz backlogu: spriedzes notikuma datums (jauns ieraksts `backlog/dati-db.md`), 12 doku robeža RT pakām, 125359, 128309, LSM a665578 / Diena.
- `HANDOFF-2026-10-09.md` — Gemini limits — operators 10-12: attēli caur Codex (`50037da1`); skeleta filtrs — 10-10; Gorkšs — `backlog/dati-db.md`. Uz backlogu: 129930, LDDK autors (129933/#729892), Siliņas loma. Keiša #737527 tēma — tikai jautājums, bez rīcības.
- `HANDOFF-2026-10-10.md` — publicēts; X konti seedēti; @J_Urbanovics — § Ne-darīt. Uz backlogu: «Event loop is closed», Jurēvica/Kulberga koalīcijas izteikumi vērošanai.
- `HANDOFF-2026-10-11.md` — publicēts; Zeltīts, Rajevskis (rindā `needs_review`), 15 veci priekšlikumi — 10-12 lēmumi; nedēļas atlikušie soļi — 10-12. Uz backlogu: `mentioned`-tikai pāri rindā, «pauda ministrs». Budžeta sintēzes 53 vārdu teikums publicētajā #698 — bez rīcības.
- `HANDOFF-2026-10-12.md` — audits 5/9b/17 un reakcijas uz bijušā Progresīvo deputāta lietu izvērtētas; tiešraides — `1b638f8c`; Jurēvics — `backlog/saeima.md`; promptu saīsināšana — `backlog/agenti-pipeline.md` § Aģentu promptu optimizācija; Vēstneša 132688 — nekas nav jādara. Bražes Euronews intervija (tikai RT) — bez rīcības.
- `HANDOFF-2026-10-13.md` (pārcelts tajā pašā dienā, vēlāk) — operatora lēmumi izpildīti 10-14 (#57, Kalējs, Gendele, #27); koda sīkumi («Abu Meri», pmo.ee etiķete) — `docs/verdikti-2026-10-14.md` E1/E2.

Atsauces uz jaunajiem ceļiem nomainītas `docs/audits/2026-10-11-arhitekturas-parskats.md`, `docs/plans/2026-10-09-parskats-frakcijas-sakritiba.md` un `HANDOFF-2026-10-07-nakama-sesija.md`; šī README agrākās sadaļas apraksta tā brīža stāvokli un nav labotas.

## 2026-10-21 — vēl 6 faili

Pārvietoti 6 handoffi: 09-30 claim-extractor pārbūve, 10-14, 10-18, 10-19, 10-19b, 10-19c. `docs/` paliek 10-15, 10-16, 10-17, 10-17b, 10-17c, 10-20 un 10-21. Claim-extractor pārbūves handoffs vairs nav dzīvs plāns: 50(e) stance slānis pabeigts (CHANGELOG 2026-10-14 (5)). Faili pārvietoti ar tīru `git mv`, saturs nav mainīts (R100 — `docs/funding/repo-sync.md` § Slazdi). Katrs atvērtais punkts pārbaudīts pret CHANGELOG, backlogu un dzīvajiem handoffiem.

- `HANDOFF-2026-09-30-claim-extractor-parbuve.md` — HOLD 8 un #27 izpildīti 09-30 (CHANGELOG 2026-09-30 (2)); slānis `later`: tvīti — CHANGELOG 2026-10-14 (2), web izlase un 2. kārta — (4), (5), 08/09 < 5 %, pilna pārbaude nav vajadzīga; kļūdu komplekts — (6); atvērtie operatora jautājumi izlemti `docs/verdikti-2026-10-01.md`; promptu optimizācija — `backlog/agenti-pipeline.md` § Aģentu promptu optimizācija. Bez atvērtiem punktiem.
- `HANDOFF-2026-10-14.md` — 26 `[OPERATOR]` ieraksti izpildīti un publicēti (CHANGELOG 2026-10-14 (1)); 50(e), #42 un #20389 — (2)–(6); datu kvalitāte un D2 — (7)–(12), turpinājums `docs/HANDOFF-2026-10-15.md` (tur arī trigeri un 588 pāri ar divām lomām); Gorkšs un LIVS15 — `BACKLOG.md`, `backlog/saeima.md`. `ACCEPTED_5` {729721, 729888, 730619} — slēgts pēc operatora lēmuma, allowlist neveido (`docs/HANDOFF-2026-10-15.md`, CHANGELOG 2026-10-14 (7)).
- `HANDOFF-2026-10-18.md` — Višvanati raksts publicēts; komentāra lūgumu iznākums un papildinājuma tvīts — `docs/HANDOFF-2026-10-20.md` «22.10. rītā»; nepublicējamās piezīmes paliek privātajā izpētes failā `docs/tweet_bank/`.
- `HANDOFF-2026-10-19.md` — zars `backlog-izpilde-2026-10-18` apvienots; 18.10. pārskats publicēts (`abf50002`); 743198 un 743189 — `docs/HANDOFF-2026-10-20.md` «Operatoram atvērts»; Dejus/TUA un UR izraksti — `docs/tweet_bank/2026-10-19-*`, operatora ziņā. Novecojis `.git/index.lock` pēc `check.sh` un «Testi ierakstīja ražošanas DB» paralēlas ekstrakcijas laikā — `backlog/repo-higiena.md` § Koda sīkumi.
- `HANDOFF-2026-10-19b.md` — Patreon publicēts (CHANGELOG 2026-10-19 (3)); deploy `602c8c1b`; «Atradumu» vārti — CHANGELOG 2026-10-19 (4). `CLOUDFLARE_DNS_TOKEN` — operators anulēja panelī, rinda izņemta no `.env.deploy` (10-21).
- `HANDOFF-2026-10-19c.md` — `.br/.gz` — CHANGELOG 2026-10-19 (5); likumprojektu kopsavilkumi — CHANGELOG 2026-10-19 (6) un 2026-10-20; deploy izdarīts 10-20; «Likums» bez `bill_id` = 0 (`docs/HANDOFF-2026-10-20.md`); LSM slug dublikāti — `backlog/dati-db.md` § LSM slug dreifs. Patreon «Payouts» un ieraksta pārbaude inkognito logā — `docs/HANDOFF-2026-10-21.md` «Atvērts operatoram».

Atsauces uz jaunajiem ceļiem nomainītas `docs/HANDOFF-2026-10-15.md`, `wiki/CHANGELOG.md` un `scripts/_fix_stance_leftovers_2026-10-01.py` komentārā. Iesaldētie pieraksti nav aiztikti: `docs/tweet_bank/2026-10-18-kanans-visvanats-*.md` un savstarpējās atsauces arhivētajos failos.

**Kur skatīties tā vietā:** `BACKLOG.md` (indekss) → `backlog/*.md` (tēmas) → `wiki/CHANGELOG.md` (kas mainījās) → `docs/plans/` (aktīvie plāni).

- `HANDOFF-2026-10-23.md` (arhivēts 2026-10-24) — atvērtie punkti pārnesti uz `docs/HANDOFF-2026-10-24.md`.

## 2026-11-02 — vēl 6 faili

Pārvietoti 6 handoffi (10-28…11-01) ar tīru `git mv`. `docs/` paliek tikai jaunais `HANDOFF-2026-11-02.md`: tajā pārcelti punkti, kas 02.11. joprojām atvērti un nav backlogā. Katrs punkts pārbaudīts pret git vēsturi, CHANGELOG, backlogu un DB (tikai lasot).

- `HANDOFF-2026-10-28.md` — UI labojumi un LZA/S-Baltic papildinājumi publicēti (10-29 handoffs); S1 diagramma — `backlog/vietne-ui.md`; Rivža, Bērziņš — backlogā. Uz 11-02: doc 143515, hunter dedup.
- `HANDOFF-2026-10-29.md` — pretrunas #62–#64 `confirmed=1`; NEEDS_REVIEW izvērtēti; 747721 dzēsta; Batņas konts atslēgts; sepia labojums `9095890c`; 8627 kopsavilkums — CHANGELOG 2026-10-30; loopback — `backlog/repo-higiena.md`; 142937 — `backlog/saeima.md`. Uz 11-02: 144569, 8577, 8585, paritāte, [18, 223], `cannot_verify`, robežgadījumi, amati.
- `HANDOFF-2026-10-30.md` — 752706 izvērtēta; 31.10. Atradumu papildinājumi aizgāja ar 11-01 deploy; doc 147027 — `backlog/avoti.md`. Uz 11-02: Daugavietis 548198.
- `HANDOFF-2026-10-31.md` — publicēts; 752761/752771 paturētas, 752773 dzēsta. Uz 11-02: amati pēc 03.11.
- `HANDOFF-2026-11-01-parskatu-lodzini.md` — NEEDS_REVIEW izvērtēti (`8dd2a91e`); B2 veto un 747688/747689 — backlogā; sociālie melnraksti komitēti 11-02; «Nedēļas stāsti» #777 publicēts 11-02 (deploy `0bec2aec`). Uz 11-02: lodziņi pārskatos, Bezpartejiskie, 15. Saeima, `backup_db.py`.
- `HANDOFF-2026-11-01-politiku-lodzini.md` — izpildīts (`65715b99`, CHANGELOG 2026-11-01 (5)).

Atsauces nomainītas `wiki/CHANGELOG.md`, `backlog/repo-higiena.md` un `docs/superpowers/plans/2026-11-01-politiku-lodzini.md`; savstarpējās atsauces arhivētajos failos nav aiztiktas.

## 2026-11-09 — `HANDOFF-2026-11-07.md`

Fails nesa trīs dienas (07.–09.11.). Atvērtie punkti pārcelti uz `docs/HANDOFF-2026-11-09.md`; aizvērtie (#123, `vad-2026`, 22 Krištopans, Brēmanis 753073, vārdabrāļu atsaiste, Melnis 730655, Braže 154165) paliek tikai šeit un `git log`.

## 2026-11-11 — `HANDOFF-2026-11-09.md`, `HANDOFF-2026-11-10.md`, `HANDOFF-2026-11-10-rutina.md`

Atvērtie punkti pārcelti uz `docs/HANDOFF-2026-11-11.md`; 11-09 saraksti «gaida notikumu» un «apzināti nelabots» paliek spēkā un ir norādīti no jaunā handoffa. Atsauce nomainīta `docs/verdikti-2026-11-09.md`; plānos (`docs/plans/`) un arhivētajos failos nav aiztiktas.

## 2026-11-16 — `HANDOFF-2026-11-14.md`, `HANDOFF-2026-11-15.md`

Atvērtie punkti pārcelti uz `docs/HANDOFF-2026-11-16.md`. Izpildītais paliek tikai šeit un `git log`: 11-14 § 3 visi trīs būvdarbi (labojumu skripts, vārdu skaitītājs, releja citātu josla — CHANGELOG 2026-11-16, (2)), `zinas`/`saites` renders, rutīnu 14. un 15.11. skaitļi un mērījumi. Atsauce nomainīta `docs/audits/2026-11-16-relay-citati.md`.

## Kopš 2026-11-17

Dienas handoffus arhivē nākamajā dienā; atvērtie punkti iet ķēdē uz jaunāko `docs/HANDOFF-*.md`. Atsevišķus ierakstus šeit vairs neveido.
