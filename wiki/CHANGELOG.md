# atmina — lēmumu žurnāls

Šeit dzīvo **tikai lēmumi un invariantu izmaiņas**: kas izlemts, kāpēc, kad un kur tas dzīvo (commit, fails, tests). Viens ieraksts — **ne vairāk par 5 rindām**.

Šeit **nedzīvo sesiju hronika** — tā ir `git log`. Konkrētas dienas darbu meklē ar `git log --since=2026-09-13 --until=2026-09-15` vai `git log --grep=<atslēgvārds>`; ierakstus, kas agrāk stāvēja šeit kā dienas apraksts, sk. [CHANGELOG-arhivs-2026-09.md](CHANGELOG-arhivs-2026-09.md) § Izlaistie sesiju ieraksti. Iepriekšējo mēnešu lēmumi: `CHANGELOG-arhivs-<gads-mēnesis>.md` (saraksts § Arhīvs).

Skaitlis bez vaicājuma nav skaitlis: ja ieraksts nes skaitli, tajā pašā rindā stāv arī tā izcelsme.

## 2027-01-01 (4) — Balsojumu aprakstos «sarakstā pirmais», ne «pirmais parakstītājs»
- Titania rāda tikai iesniedzēju secību, ne to, kurš parakstīja pirmais. Jaunajiem balsojumiem to nosaka `.claude/agents/saeima-tracker.md` 6. punkts (operatora «jā» 01.01.2027.); dokumentu aprakstos (`saeima_bills.summary`) tā jau ir 53 reizes.
- Vecie nav pārrakstīti: 61 balsojuma apraksts 43 dokumentos (`saeima_votes.summary LIKE '%pirmais parakstītājs%'`, arī sieviešu forma), 5486 balsu rindas (`claims.stance`) un septiņi 11.06.2026. lēmumi (1076–1082/Lm14, «pirmais parakstījās»). Ja kādu labo, secību vispirms pārbauda titania.

## 2027-01-01 (3) — Kopijas un kārtošana: failu dzēš vai aizstāj tikai pēc pārbaudes
- Neatkarīga koda pārbaude atrada deviņas vietas, kur šodien ieviestie rīki varētu klusi zaudēt failu vai pasniegt nepilnu iznākumu kā pilnu. Jau pārvietotajā nekas nebija zudis (46 929 no 46 929 failiem ir arhīvā). Katram labojumam ir tests, kas bez tā krīt.
- `archive_scratch.py` dzēš tikai failu, kas kopēšanas laikā nav mainījies, un neaiztiek to, kas `.scratch` nonācis pēdējās 14 dienās. `rotate_migrations.py` visus mērķus pārbauda pirms pirmās pārvietošanas un salabo saites pēc pārtraukta skrējiena.
- `backup_db.py` mainīta attēla vai video iepriekšējo kopiju patur (`faili/_ieprieksejie/`), un tukšs oriģināls to neaizstāj. Kods 4: DB kopija ir, daļa pārējo failu nav nokopēta.
- `check.sh` bez `data/atmina.db` beidzas ar kodu 3, ne 0: lapu pārbaude tad ir izlaista.

## 2027-01-01 (2) — Likumu lapas: statuss brīdina, kad nolasītā redakcija beigusies
- 1. janvārī reizē novecoja 14 no 46 lapām (`scripts/check_law_pages.py`: 32 pazuduši citāti); par to atgādināja tikai backlog ieraksts ar datumu. Lapas pārrakstītas un neatkarīgi pārlasītas (11 neprecizitātes izlabotas).
- `print_routine` tagad izdrukā `expired_line()` (`src/saeima/law_pages.py`): cik lapu no visām ir ar pagājušu termiņu un kuras. Nākamā: Būvniecības likums 08.01. Tests: `test_expired_redaction_is_named_with_denominator`.

## 2027-01-01 — Kur kas glabājas: SQL pāri pa mēnešiem, vienreizējie skripti atsevišķi, noraidītais savā failā
- Operators: «izdoma kaa sakartot musu failus un projektu». `data/` saknē 2137 → 29 izsekoti faili (`git ls-files data`, tikai sakne), `scripts/` saknē 350 → 143. Vecāki SQL pāri: `data/rollback/<mēnesis>/`; vienreizēji DB skripti: `scripts/oneoff-db/` (nekas nav dzēsts, 11.10. lēmums «paturēt» spēkā). Abas mapes uz publisko spoguli neiet.
- Slazds: audita 13. un 23. pārbaude skatījās tikai `data/` saknē un pēc ceļa pirmā commit, tāpēc pēc pārvietošanas klusētu. Tagad meklē apakšmapēs pēc nosaukuma; `test_rotate_migrations.py` bez tā krīt.
- `BACKLOG.md` sākas ar atvērto; noraidītais pa tematiem ir `backlog/ne-darit.md`, pretrunu pāri — `docs/audits/pretrunu-pari.md`, ne handoffos.
- Mēneša kārtošana: `weekly-routine.md` § 8 (`rotate_migrations.py`, `archive_scratch.py`). Nedēļas `backup_db.py` kopē arī attēlus, video un avotu kopijas (18 267 faili, 4,3 GB), kas līdz šim nebija nevienā kopijā.

## Arhīvs (2026-04 — 2026-12-31)

Ieraksti 2026-12-01 — 2026-12-31 (piem., citētie «CHANGELOG 2026-12-28 (8)») dzīvo [CHANGELOG-arhivs-2026-12.md](CHANGELOG-arhivs-2026-12.md), iesaldēts 2027-01-01.

Ieraksti 2026-11-01 — 2026-11-30 (piem., citētie «CHANGELOG 2026-11-04 (2)») dzīvo [CHANGELOG-arhivs-2026-11.md](CHANGELOG-arhivs-2026-11.md), iesaldēts 2026-12-02.

Ieraksti 2026-10-01 — 2026-10-31 (piem., citētie «CHANGELOG 2026-10-08 (6)») dzīvo [CHANGELOG-arhivs-2026-10.md](CHANGELOG-arhivs-2026-10.md), iesaldēts 2026-11-08.

Ieraksti 2026-09-07 — 2026-09-30 (piem., citētie «CHANGELOG 2026-09-24 (2)») dzīvo [CHANGELOG-arhivs-2026-09.md](CHANGELOG-arhivs-2026-09.md), iesaldēts 2026-10-09.

Vecākie ieraksti dzīvo [CHANGELOG-arhivs.md](CHANGELOG-arhivs.md), kas **iesaldēts 2026-09-16** — tam vairs neko nepievieno. Zemāk enkuru-stubi ierakstiem, uz kuriem atsaucas `CLAUDE.md` un aģentu prompti; virsrakstu teksts saglabāts identisks, lai saites turpina strādāt.

## 2026-07-29 — Kurētās analīzes `standalone: true` paterns + NVO dotāciju lapa

→ pilnais ieraksts: [CHANGELOG-arhivs.md § Kurētās analīzes](CHANGELOG-arhivs.md#2026-07-29--kurētās-analīzes-standalone-true-paterns--nvo-dotāciju-lapa)

## 2026-07-27 — Matcher B2+D2+H: vārda robežas, paplašinātais priekšvārda veto, @handle formas

→ pilnais ieraksts: [CHANGELOG-arhivs.md § Matcher B2+D2+H](CHANGELOG-arhivs.md#2026-07-27--matcher-b2d2h-vārda-robežas-paplašinātais-priekšvārda-veto-handle-formas)

## 2026-07-24 — T7 slēgts: brief skelets vairs klusi nemet tēmas (Pārējās tēmas tabula)

→ pilnais ieraksts: [CHANGELOG-arhivs.md § T7 slēgts](CHANGELOG-arhivs.md#2026-07-24--t7-slēgts-brief-skelets-vairs-klusi-nemet-tēmas-pārējās-tēmas-tabula)

## 2026-07-23 — Stingrā CSP: drošības galvenes + viss inline JS uz assets/*.js

→ pilnais ieraksts: [CHANGELOG-arhivs.md § Stingrā CSP](CHANGELOG-arhivs.md#2026-07-23--stingrā-csp-drošības-galvenes--viss-inline-js-uz-assetsjs)

## 2026-04-25 — Strukturālā sanācija: pub_at meta tag fix + Saeima vote-as-document anti-pattern noņemšana

→ pilnais ieraksts: [CHANGELOG-arhivs.md § Strukturālā sanācija](CHANGELOG-arhivs.md#2026-04-25--strukturālā-sanācija-pub_at-meta-tag-fix--saeima-vote-as-document-anti-pattern-noņemšana)

## 2026-04-25 — Commentator demotion + profila X subtaba

→ pilnais ieraksts: [CHANGELOG-arhivs.md § Commentator demotion](CHANGELOG-arhivs.md#2026-04-25--commentator-demotion--profila-x-subtaba)

## 2026-04-23 — `social_accounts.feed_type` (relay vs first_party)

→ pilnais ieraksts: [CHANGELOG-arhivs.md § feed_type](CHANGELOG-arhivs.md#2026-04-23--social_accountsfeed_type-relay-vs-first_party)

## 2026-04-23 — Komentētāji (speaker_id on claims)

→ pilnais ieraksts: [CHANGELOG-arhivs.md § Komentētāji](CHANGELOG-arhivs.md#2026-04-23--komentētāji-speaker_id-on-claims)

## 2026-04-11 — claim_type split (`position` vs `saeima_vote`)

→ pilnais ieraksts: [CHANGELOG-arhivs.md § claim_type split](CHANGELOG-arhivs.md#2026-04-11--claim_type-split-position-vs-saeima_vote)
