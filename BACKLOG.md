# atmina — Atvērtais backlog

Kas vēl nav izdarīts. Šeit ir indekss; pats ieraksts ir tēmas failā `backlog/*.md`, un to izlasi pirms darba šajā tēmā. Pabeigta darba pēda ir commit, kas to slēdz (`git log --grep=<atslēgvārds>`).

> Statusa tagi: **[BLOKĒTS]** ārējs šķērslis · **[WIP]** sākts, nepabeigts · **[OPEN]** atvērts, cēlonis zināms, risinājums nav sākts · **[DEFERRED]** apzināti atlikts, zema prioritāte · **[OPERATOR]** gaida manuālu operatora darbību · **[FIX]** mazs konkrēts labojums.

## Atvērto darbu indekss

_Detalizētie ieraksti dzīvo tēmas failos `backlog/*.md` (sadale 2026-08-19). Pirms darba tēmā izlasi attiecīgo failu. „§ <Sadaļa>" atsauces no citiem dokumentiem rezolvējas caur šo indeksu._

> **Indeksa forma (2026-09-05): rinda ir tēmas faila `### ` virsraksts VERBATIM** — statusa tags un teksts abi. Agrāk rindas bija pārrakstīti kopsavilkumi, un tas ražoja divus driftus, ko skaitītājs pēc uzbūves neredzēja: `[DEFERRED]` indeksā pret `[SLĒGTS 2026-08-20]` failā, un trīs pārrakstīti nosaukumi. Kopš šī datuma `tests/test_backlog_index_sync.py` salīdzina **skaitu UN pilnu virsrakstu** (tags + teksts) katram ierakstam (tikai tagu kopš 2026-09-05, pilnu virsrakstu kopš 2026-09-25 — tagu salīdzinājums palaida garām 5/86 aizdreifējušus virsrakstus); pārrakstīts kopsavilkums indeksā tagad nokrīt kā tests. Ja gribi indeksā citu tekstu, maini virsrakstu tēmas failā.

**[`backlog/saeima.md`](backlog/saeima.md)** — 8 ieraksti:
- **[DEFERRED]** `saeima_votes.parent_vote_id` — priekšlikuma balsojuma sasaiste ar bāzes balsojumu
- **[OPEN]** Dienas no iesniegšanas līdz likumam pa komisijām (komisiju dati dzīvajā kopš 2026-12-29)
- **[DEFERRED]** Komisiju balsojumu ievilkšana — jauns datu avots (operatora lēmums 2026-08-20)
- **[OPEN]** Komisiju priekšlikumu tabulas netiek ievāktas — deputātu iesniegtie grozījumi nav redzami
- **[OPEN]** Likumu lapas jāpārlasa, kad beidzas nolasītā redakcija — nākamā Būvniecības likums 08.01.2027.
- **[DEFERRED]** 1 109 vecajiem 14. Saeimas likumprojektiem ir balsojumi, bet nav lapas
- **[OPEN]** Dzīvās sēdes ceļš — pirmā pārbaude ar `ingest_saeima_session.py` 2027. gadā
- **[OPEN]** Saeimas balsojumu tēmas — partijas pabeigtas 2026-11-11; atlikums ielādē

**[`backlog/agenti-pipeline.md`](backlog/agenti-pipeline.md)** — 8 ieraksti:
- **[OPEN]** Aģentu promptu optimizācija — 2026-12-21 kārta ieviesta; atlikums: pirmie īstie skrējieni
- **[DEFERRED]** Tvnet maksas ievadi nav atšķirami pēc teksta (2026-11-10)
- **[OPEN]** Medību pēdas @contradiction-hunter (07-25 adversārā pārbaude + 08-03 ekstrakcija)
- **[OPEN]** `find_inversions` — tvērums ekstrakcijas rindā un audita 15. pārbaudē
- **[OPEN]** Stance šūnas pārskata tabulās garas — divas trešdaļas pārsniedz 30 vārdus
- **[OPEN]** Pretrunu teksti — kartītes un virsraksts lapā (2026-12-10)
- **[OPEN]** Pretrunu meklēšana pēc 2026-11-13 — solījumu saraksts, stenogrammu pāri
- **[OPEN]** Puntulis: #615925 (2026-07-30) pret gaidāmo lēmumu par Nacionālā teātra direktoru (2026-12-01)

**[`backlog/matcher.md`](backlog/matcher.md)** — 5 ieraksti:
- **[OPEN]** Stale junction atlikums — 8 X rindas jāizlasa, 545 vecās X saites
- **[OPERATOR]** Tvīti ar `@LapinsGirts` pirms 2026-11-21 — piesaistīt kā `mentioned`?
- **[OPERATOR]** Junction lomas apgrieztas pārstāstos — `mentioned` runātājs nesasniedz rindu
- **[DEFERRED]** Vārds tikai virsrakstā (ne autors sākumā) — plāna 2026-07-27 2. fāze, loma `mentioned`
- **[OPEN]** Citētā runātāja joslas atlikums — runātājs bez nominatīva blakus («pauda ministrs»)

**[`backlog/dati-db.md`](backlog/dati-db.md)** — 5 ieraksti:
- **[OPERATOR]** T6 gaida notikumu — Štāls (JKP), Siliņa (JV), Mieriņa (ZZS), Liepiņa (jauna partija)
- **[OPERATOR]** Jev keša atslēga jaucē `jev-latest`, ne atbildējušo modeli
- **[DEFERRED]** "Aizsardzības industrija" topika splits
- **[OPERATOR]** Zalāna (pid 186) 3 radiosakaru deklarācijas (decl 2224–2226) — vajag avotu par viņa darba vēsturi
- **[OPEN]** Implicītie stāvokļu automāti — ~38 dzīves cikli bez noteiktām pārejām, 10 ar reālu risku (2026-11-02)

**[`backlog/avoti.md`](backlog/avoti.md)** — 7 ieraksti:
- **[OPEN]** Vēsturisko dokumentu atlikums — deputāti bez dokumentiem un pozīcijas pēc izvēles
- **[OPEN]** diena.lv un lsm.lv vecajiem dokiem trūkst ievada
- **[DEFERRED]** diena.lv RSS ievāc saistīto virsrakstu sānjoslu → viltus `subject` (doc 87866)
- **[OPEN]** Saeimas stenogrammas — pirmais īstais rutīnas solis 2e
- **[OPEN]** X citētā un atbildētā tvīta konteksts — atpakaļaizpilde 153 dokiem (plāna 7. solis)
- **[BLOKĒTS]** tv3.lv raksti netiek ielādēti — gaida TV3 atbildi uz atļaujas lūgumu (2026-11-07)
- **[DEFERRED]** Video ingest — pirmais reālais ievākums (Kola LTV intervija) + diarizācijas crosstalk sanity-check

**[`backlog/vad.md`](backlog/vad.md)** — 2 ieraksti:
- **[OPEN]** VAD: 15. Saeimas «stājoties amatā» deklarācijas — Stērniniekam VID vēl nav publicēta
- **[OPERATOR]** NVO maksājumi × VAD deklarācijas — 24 jauno pāru triāža gaida UR izrakstus

**[`backlog/vietne-ui.md`](backlog/vietne-ui.md)** — 11 ieraksti:
- **[OPERATOR]** Nākamie «Atradumi» — Toca deklarācijas un tiesas lieta par policijas izpostītu dārzu (sadaļa kopš 2026-10-17)
- **[DEFERRED]** Wiki pārskati grafā izolēti — pārskatiem nav strukturēta dalībnieku saraksta (2026-10-18)
- **[OPEN]** Partiju krāsas — atlikums pēc 2026-11-11 (ārpus Saeimas partijas, kontrasts)
- **[OPEN]** Sava vizuālā identitāte — unikāls fonts (2026-10-08, zema prioritāte)
- **[OPEN]** UI audits 2026-10-27 — atlikums (S1 nedēļas diagramma, kastes→līnijas, S2)
- **[OPEN]** UI review — atlikums pēc 1.–3. fāzes (2026-07-04 dizaina audits)
- **[OPEN]** Profilu UI parāds — sintēzes ports, Bloks 3, UX tier 3
- **[OPEN]** Vecais izskats: lapas, kas vēl nav pārbūvētas (pārskats 2026-12-25, 40 lapas, tikai augšdaļa)
- **[OPEN]** Mērītāja atradumi ārpus 24.12. labojuma (`my-look` `parbaude.py`, 2026-12-24)
- **[DEFERRED]** Tēmu direktorija un tēmas lapa — 2. kārta (meklēšana, kārtošana, jautājumu salīdzinājums)
- **[OPEN]** good-css 5. kārtas atlikums — operatora jautājumi (2026-10-21)

**[`backlog/repo-higiena.md`](backlog/repo-higiena.md)** — 7 ieraksti:
- **[OPEN]** Testu vide pēc 2026-10-29 iekāršanās labojuma — atlikušais (2026-10-29)
- **[DEFERRED]** «Kurš un kas redzams vietnē» — noteikums bez īpašnieka; paplašināt `src/scope.py` (2026-10-11)
- **[FIX]** Koda sīkumi, kas nav steidzami (2026-10-11 … 2026-12-08)
- **[OPEN]** 2026-11-07 koda pārskata atlikums — drošība, atkarības, mirušais kods (2026-11-07)
- **[OPERATOR]** Atbalsta lapa — skaitļi atjaunojami ar roku, divi teksti jāsaskaņo (2026-12-11)
- **[OPERATOR]** DMARC `p=quarantine` → `p=reject` (atļauts kopš 2026-11-03)
- **[OPERATOR]** Ārējā DB kopija nekad nav atstājusi šo datoru — vajag mērķi ārpus tā (2026-12-08)

## Atliktais pēc 2026-09-06 verdiktiem

Bijusī § Operatora verdikti. 2026-09-06 verdikti (52 lēmumi) izpildīti 2026-09-07: rindu statusi — [`docs/verdikti-2026-09-06.md`](docs/verdikti-2026-09-06.md), pēdas — `wiki/CHANGELOG-arhivs-2026-09.md` `## 2026-09-07 (1)`–`(9)`. Rindu numuri ir verdikta numuri; uz tiem atsaucas kods un tēmu faili.

**Šeit paliek TIKAI tas, kas pēc 09-07 ir atvērts.** Katram datu labojumam pāra rollback ar unikālu scope sufiksu; `stance`/`topic` maiņai obligāts `reembed_claims.py`.


**Atlikts pēc paša verdikta ieteikuma (gaida ārēju avotu vai atsevišķu sesiju):**

- **32 — Guna Puče → pid=189 Pūce.** Viena instance nepamato eval vārtu palaidienu; pārmērīt, ja parādās otra. 2026-09-25: no 907 pid 189 dokiem 6 satur Puče/Puči (5 — TV24 vadītājs Armands Puče ar īstu Pūces klātbūtni, pareizi), kļūda tikai 93527 — joprojām viena instance. *Īpašnieks:* operators.
- **43 — komisiju balsojumu ievilkšana.** → [`backlog/saeima.md`](backlog/saeima.md).
- **45 / 46 — UI.** Konsekvences rādītājs = NĒ (§ Ne-darīt); laika ass profilā un dalīšanās kartiņas → [`backlog/vietne-ui.md`](backlog/vietne-ui.md) § Profilu UI parāds; tēmu direktorijas 2. kārta → § Tēmu direktorija ([DEFERRED]). Abi līdz lasītāju signālam.
- **49a — repo tīrīšanas Brief (c) grupa.** c3 NVO, c4 publicēto attēlu apcirpšana, c5 plānu arhīvs, c7 sīkumi. c8 `data/saeima_snapshots` NEAIZTIKT. 08-19 papildus izpildīta § A sīkā dzēšana (~6,3 MB) un divu audita dokumentu arhivēšana.
- **50 — citātu un stance triāža: slānis pabeigts 2026-10-14 pēc sliekšņa noteikuma** (operators; CHANGELOG 2026-10-14 (2)–(6)). Pa vienai NAV pārbaudītas 08/09 web 455 un v4 ~1 400 rindas. Paliek: HOLD #20389 un 9 rindas ar palīga šaubām ([`docs/audits/2026-11-04-c065-triaza/README.md`](docs/audits/2026-11-04-c065-triaza/README.md)). *Īpašnieks:* operators.
- **51 — video ingest (NAV palaists).** → [`backlog/avoti.md`](backlog/avoti.md) § Video ingest (`platform='video'` = 0, 2026-09-25).
- **52 — NVO × VAD 24 jauno pāru triāža.** Gaida UR izrakstus; bez tiem sesija apstātos pirmajā pārī. → [`backlog/vad.md`](backlog/vad.md).
- **2026-10-01 verdiktu atlikums** → Zalāna (pid=186) 3 radiosakaru deklarācijas: [`backlog/dati-db.md`](backlog/dati-db.md) § Zalāna. Pārējais: [`docs/verdikti-2026-10-01.md`](docs/verdikti-2026-10-01.md).

- **57 — vienas dienas dublikāti: slēgts 2026-12-04** → § Ne-darīt (6. pārbaudes grupas nav dzēšanas saraksts).

**Infra stāvoklis:**

- **X pūls (2026-12-22): strādā 4 no 5 slotiem.** `1.json` konts apturēts (`AccountSuspended`) — operators 25.12.2026.: atteikties, nepārsūdzēt. Nepilnīga ielāde dod kļūmi un izlaisto kontu sarakstu (`scripts/morning_ingest.py --retry-x-profiles`). Pārbaude: `scripts/probe_x_cookies.py` (`get_pool().status()` neder); diagnostika: [twikit-notes.md § 2026-12-12](wiki/operations/twikit-notes.md).

## Ne-darīt

Izmeklētais un noraidītais ir failā [`backlog/ne-darit.md`](backlog/ne-darit.md). **Pirms kaut ko piedāvā vai sāc, izlasi tur sava temata sadaļu:** [Avoti un ielāde](backlog/ne-darit.md#avoti-un-ielāde) · [Matcher un dokumentu saites](backlog/ne-darit.md#matcher-un-dokumentu-saites) · [Politiķi, partijas un X konti](backlog/ne-darit.md#politiķi-partijas-un-x-konti) · [Pozīcijas un citāti](backlog/ne-darit.md#pozīcijas-un-citāti) · [Pretrunas](backlog/ne-darit.md#pretrunas) · [Saeima](backlog/ne-darit.md#saeima) · [VID deklarācijas un Uzņēmumu reģistrs](backlog/ne-darit.md#vid-deklarācijas-un-uzņēmumu-reģistrs) · [Pārskati, sintēzes un «Atradumi»](backlog/ne-darit.md#pārskati-sintēzes-un-atradumi) · [Sociālie tīkli](backlog/ne-darit.md#sociālie-tīkli) · [Vietne un izskats](backlog/ne-darit.md#vietne-un-izskats) · [Drošība un mitināšana](backlog/ne-darit.md#drošība-un-mitināšana) · [Datubāze un vektori](backlog/ne-darit.md#datubāze-un-vektori) · [Repo, testi un aģenti](backlog/ne-darit.md#repo-testi-un-aģenti).

## Uzturēšana

**Uzturēšana (2026-08-01, pārrakstīts 2026-09-16):** kad ieraksts ir pabeigts, to izgriež šeit — **ne** ar svītrojumu —, un tā pēda ir tas commit, kas darbu slēdz (`git log --grep=`). `wiki/CHANGELOG.md` ieraksts (≤5 rindas) pienākas tikai tad, ja mainījās kāds noteikums vai invariants. Pirms griešanas pārbaudi, ka saturs tiešām ir nolasāms no commit ziņas vai CHANGELOG ieraksta: 2026-08-01 audits atrada 92 no 356 rindām (25 %) aizņemtas ar jau pabeigtu darbu, un divi ieraksti bija tikai šeit, tāpēc tos nedrīkstēja vienkārši izdzēst.

**Un pārbaudi apgalvojumu pret failu, pirms rīkojies.** 2026-08-01 auditā 23 no 29 ieteikumiem pazemināti recenzijā; grep skaitītājs mēdz melot (105 „neatbilstības" = īsais/pilnais nosaukums; 9 no 25 „defektiem" = paša testa artefakts). Skaitlis nav atradums, kamēr neesi izlasījis rindu.

**Ienākšanas bars (2026-08-19):** jauns ieraksts drīkst šeit tikai ar (trigeris + rīcība + lēmumu īpašnieks). Novērojumi bez rīcības → `wiki/operations/`, ne šeit. Ieraksta formāts: problēma + lēmums + pointeris; izmeklēšanas naratīvs dzīvo `docs/audits/`, ne ierakstā. Vecos ierakstus nemigrējam (08-15 lēmums par slēgto pārcelšanu paliek spēkā). **`docs/audits/` ir VERSIONĒTS kopš 2026-08-22** — līdz tam mape bija gitignorēta (08-14) un šis līgums sūtīja pierādījumus uz vietu, ko `git clean` iznīcina; 3 no 8 citētajiem audita dokumentiem bija jau pazuduši. Publiskajā spogulī mape nenonāk (izslēgumu saraksts; vienīgais izņēmums — `docs/audits/2026-11-01-lsm/`, operatora lēmums 2026-11-01), tāpēc sekošana nemaina anonimitāti.

**Pirms griešanas mēri pa sadaļām** (`wc -c` + sadaļu sadalījums; metode — CHANGELOG arhīvs 2026-08-27 (2)). Indekss aug pēc līguma; īsts drifts ir tikai rinda, kas nedrenējas (§ Atliktais). Iepriekšējās tīrīšanas: 2026-09-07 (`750f41cc`, 1 024 → 865 rindas), 2026-10-01 (CHANGELOG 2026-10-01 (4), 808 → 731 rindas), 2026-12-22 (159,7 → 98,5 KB; izgrieztais burtiski: `docs/audits/2026-12-22-backlog-tirisana.md`).
