# BACKLOG tēmas fails

_Statusa tagi un uzturēšana: [`BACKLOG.md`](../BACKLOG.md). Noraidītais šajā tēmā: [`ne-darit.md`](ne-darit.md#vietne-un-izskats)._

## Publiskā vietne — renderēšana un veiktspēja

### [OPERATOR] Nākamie «Atradumi» — Toca deklarācijas un tiesas lieta par policijas izpostītu dārzu (sadaļa kopš 2026-10-17)

Sadaļa ieviesta 2026-10-17 (`kind: atradums`, `src/render/analyses.py`, `tests/test_atradumi.py`; pirmais — `visvanati-pilsoniba-2026`, CHANGELOG 2026-10-17 (1)). *Trigeris:* X izplatās īsi izmeklējumi, kuriem vietnē nav lapas: tiesas lieta par policijas izpostītu dārzu (09-09). Toca deklarācijām lapa jau ir — `analizes/vad-izmeklesana-2026` (09-19, papildināta 10-20, nav `kind: atradums`); **atsevišķu atradumu neveido** (operators 2026-11-03). Dārza tiesas lietai — tikai, ja to nes oficiāli avoti (tiesu nolēmumi, reģistri). *Rīcība:* nākamās lapas pēc plāna `docs/superpowers/plans/archive/2026-10-16-atradumi-sadala.md` (Task 6); privātpersonām tikai oficiāli reģistri un tikai tas, kas tieši skar publisku lēmumu. Katrai lapai — atsevišķa operatora atļauja. *Īpašnieks:* operators.

### [DEFERRED] Wiki pārskati grafā izolēti — pārskatiem nav strukturēta dalībnieku saraksta (2026-10-18)

`context_notes.opponent_id` ir NULL visiem pārskatiem (2026-12-08: 276 no 276), tāpēc wiki grafā tie stāv izolēti (Saites redizaina plāna B3, `cfbe7f9e`). Ceļš caur citēto URL ↔ `claims.source_url` NAV dalībnieku saraksts — raksts nes arī pārskatā neapspriestu politiķu pozīcijas; to neieviest. *Trigeris:* pārskatu glabāšanā parādās strukturēts dalībnieku saraksts (piem. no skeleta). *Rīcība:* tad wiki saites no šī saraksta. *Īpašnieks:* operators.

## Profili / UI

### [OPEN] Partiju krāsas — atlikums pēc 2026-11-11 (ārpus Saeimas partijas, kontrasts)
- **Problēma:** 11.11. sešas Saeimas partijas pārkrāsotas pēc logo (CHANGELOG 2026-11-11 (1)). Partiju lapā AS #f5ae00 ir tuvu ASL #fbbf24 un GKR #f59e0b, JV #4cae5a — ZZS #84cc16. Kontrasts pret fonu (dataviz validators): tumšajā tēmā NA 1,75:1, gaišajā AS 1,67:1 — atšķiramas tikai ar leģendas nosaukumiem.
- **Rīcība:** ārpus Saeimas partiju krāsas pārskatīt pret logo ar to pašu metodi (`fix`+`rollback`, validators, pilns renders); ja kontrasts traucē — tumšās tēmas tonis kodā (`parties.color` ir viena kolonna abām tēmām).
- *Trigeris:* operatora lūgums vai lasītāja signāls. *Īpašnieks:* operators.
- **Ieteikums (2026-12-08):** atstāt, kā ir, līdz lasītāja signālam — partijas atšķir leģendas nosaukumi. Mērījums pret `--bg` žetoniem joprojām zems: gaišajā (#f7f3e8) AS 1,73:1, ZZS 1,78:1; tumšajā (#0d1014) NA 1,92:1; pāri AS↔GKR 1,12:1, AS↔ASL 1,15:1.

### [OPEN] Sava vizuālā identitāte — unikāls fonts (2026-10-08, zema prioritāte)
- **Signāls:** lasītāja komentārs Reddit: lapa izskatās pēc «noklusējuma Claude izvades», tāpēc dati šķiet mazāk ticami. Fakts: Styrene netiek lietots (sistēmas sans + serifs + JetBrains Mono; serifs kopš 2026-10-11 ir pašmitināts Source Serif 4, Georgia tikai rezerve — CHANGELOG 2026-10-11), bet serifa virsraksti + mono etiķetes + krēmīgi toņi + sepijas attēli veido atpazīstamu AI-ģenerētu stilu.
- **Rīcība (operators 2026-10-08: «vēlāk darīsim ar savu unikālo fontu»):** savs burtveidolu pāris (LV diakritika!), krāsa, logotips. Paralēli — redzamāka «Kā mēs strādājam» un labojumu žurnāls. Tumšās tēmas toņi: `--bg` viens avots (`chrome-v1.js`, `theme-init.js` literālis piesprausts testā). *Īpašnieks:* operators.

### [OPEN] UI audits 2026-10-27 — atlikums (S1 nedēļas diagramma, kastes→līnijas, S2)
Audits ar 6 pārbaudītājiem, ~240 ekrānuzņēmumi: [`docs/audits/2026-10-27-ui-audits/README.md`](../docs/audits/2026-10-27-ui-audits/README.md). Izlabots 28.10. (S1 + skaitļi LV + emoji + galvene/kājene; sk. § Statuss). Nedēļas diagramma → HTML komponente 28.10. (`_weekly_movers_for_render`, `tests/test_render_weekly.py`). *Atlikums:* ēnotas kartītes → hairline (2026-12-08 palikušas 3: `.prv2-card` gaišajā tēmā, kartītes `:hover` ēna un `.party-card:hover` `assets/style.css`; pārējās ēnas ir pārklājumiem); pilulas uz neinteraktīva teksta; Tailwind krāsu tokeni; S2 saraksts (profils, pozīciju filtri telefonā, analīžu 5 dizaina ģimenes). *Īpašnieks:* operators (prioritāte).

### [OPEN] UI review — atlikums pēc 1.–3. fāzes (2026-07-04 dizaina audits)
Pabeigtais darbs — trīs fāzes, sākumlapas pārveide un visi commit heši — pārcelts uz [CHANGELOG arhīvu § 2026-07-04 UI dizaina audits](../wiki/CHANGELOG-arhivs.md) 2026-08-03. Šeit paliek TIKAI atlikums.

- **Dizaina parāda paliekas:** font-size/line-height TOKENIZĀCIJA (apzināti atlikta — simtiem deklarāciju, mazs redzamais ieguvums); vēsturiskie breakpointi 480/560/640/700 (dokumentēti pie :root, migrē tikai pieskaroties komponentei).
- **A11y paliekas (no 2. fāzes):** nav `aria-label="Galvenā izvēlne"` prasa `_CHROME_SPECS` regex paplašināšanu `<nav class="nav"[^>]*>` (`src/render/_assets.py`, simbols `_CHROME_SPECS`; backward-compatible — vajag operatora svētību frozen-regex maiņai; ieteikums 2026-12-08: jā); zinas/pretrunas feed-item virsraksti; skip-link + typeahead nav uz curated lapām (nav sgv1.js → plain GET fallback, apzināti pieņemts).
- **Atlikums no 2026-11-25 pārskata** (`docs/audits/2026-11-25-projekta-un-dizaina-review.md`): viens dublēts `<title>` starp `vietas/` un `politiki/` (LDDK; 2026-12-25),
- **Operatora jautājums:** `blog.html` nesaista neviena lapa, un tie paši 276 pārskati ir `analizes.html`. Ieteikums: izņemt no sitemap, failu paturēt vecajām ārējām saitēm (`_redirects` avots nedrīkst beigties ar `.html`).

### [OPEN] Profilu UI parāds — sintēzes ports, Bloks 3, UX tier 3

Trīs ieraksti, apvienoti 2026-08-05, skar vienu virsmu — **pārbaudi, kas jau izdarīts, pirms sākt.** 2. līmeņa plāns: `docs/plans/2026-07-26-profila-ux-tier2.md`; ātrviežu pakete DONE (CHANGELOG § 2026-07-26). Plāna 2. punkts (tēmu čipu deep-link) IZPILDĪTS 2026-09-05 (`60665b11`, `tests/test_profile_topic_deeplink.py`); 1. un 3. punkts (citāts Pozīciju cilnē, `Atturas` skaidrojums) IZPILDĪTI 2026-10-09 (`tests/test_profile_positions_quote.py`); atvērts — pretrunu flags. Agrākais pilnais teksts: [`docs/audits/2026-10-01-backlog-narativi.md`](../docs/audits/2026-10-01-backlog-narativi.md).

- **Wiki sintēzes bloku ports uz publisko UI:** `wiki_sync()` raksta synthesis bloku (top tēmas / 30 d / spriedzes / pretrunas) starp `<!-- SYNC-AUTO -->` markeriem (plāns `docs/superpowers/plans/archive/2026-04-20-wiki-synthesis-block.md`) — tos pašus datus parādīt **publiskajās politiķu profila lapās**.
- **Bloks 3** (slāņi 1+2+3 MERGED 2026-05-14): Saeimā cilnes redizains (prasa „svarīga balsojuma" definīciju; balsojumu lapa kopš 2026-12-24 to apiet ar saskaitāmu secību — mazākās puses balsis, `bmv1.js::contest`); Publikācijas filtri žurnālistiem (prasa documents metadata paplašinājumu); data freshness + citation poga (dalīšanās pogas — 2026-10-23); VAD delta bloks Pārskatā (atsevišķs spec). Review saturs: `git show c03ce566^:wiki/profile-page-review.md`.
- **Pārskats cilne tieva** lielākajai daļai profilu (Bloks B prasa `confirmed=1 AND salience≥0.5`). Izdarīts: aktivitātes grafiks (`monthly`), «Balso kopā ar savu frakciju» (CHANGELOG 2026-10-09 (8)). Par/Pret/Atturas mini-bar — NĒ (§ Ne-darīt, 2026-11-09). Atvērts: žurnālistiem/analītiķiem Pārskata nav (`politicians.py` izslēdz) — dominējošās komentāru tēmas + visvairāk komentētie politiķi.
- **Saeimā cilne:** frakcijas-diverģences highlight (alignment SQL eksistē); grupēšana pa sēdēm.
- **Timeline cilne:** mēnešu grupu virsraksti (tipa filtrs jau ir — `templates/politician.html.j2` `pp-tl-filter`). (Ārējās recenzijas «laika ass profilā», verdikts 45 — ATLIKTA.)
- **Dalīšanās kartiņas** (verdikts 45 — ATLIKTS; plāns `docs/superpowers/plans/archive/2026-04-21-shareable-pretrunu-kartinas.md`).
- **Saites v2 — atlikušie posmi** (ieteikums `docs/plans/2026-11-22-saites-v2-ieteikums.md`; 1. un 2. posms live 22.11.). **2b:** kopā iesniegtie likumprojekti (`saeima_bill_politicians`, 51 starppartiju) kā vēl viens vietu veids. **3. posms:** ģimene — 7 vārda sakritības pāri, publicē tikai operatora pārbaudītos (T1/T13). `ORG_ALLOWLIST` (34) operators var pārskatīt jebkurā brīdī; jauna organizācija pēc VID ielādes parādās renderā kā brīdinājums «nav pārbaudītas», līdz to ieliek vienā no sarakstiem. *Īpašnieks:* operators (kad sākt).
- **[OPEN] Izteikumu atlikums (Astra, 2026-12-24).** Pozīciju filtrs «Bez partijas» (`src/render/positions.py`) lasāms kā «bezpartejisks», lai gan tur partija nav zināma (NULL). Atrisina jaunā Pozīciju lapa (§ Vecais izskats).
- **Mediju un iestāžu profiliem** trūkst skaidrojuma, kāpēc tos izsekojam (saite uz medija lapu jau ir). Profils bez satura (TV24) rāda cilnes «0».

### [OPEN] Vecais izskats: lapas, kas vēl nav pārbūvētas (pārskats 2026-12-25, 40 lapas, tikai augšdaļa)

- **Publicētas 2026-12-29:** `likumi.html`, `likumi/<slug>.html` un `likumprojekti.html`. Viena likumprojekta lapa ir atsevišķs darbs.
- **Pozīcijas: skice gatava 30.12., gaida operatora izvēli** (`.scratch/skices/out/salidzini-pozicijas.html`; `build.py pozicijas`, pārbaude `parbaudi-pozicijas.py`). Visas 15 534 pozīcijas pa dienām, citāts un avots atvērtā rindā, sešas izvēlnes ar skaitiem, izvēle paliek adresē. Pārbaudē 122 punkti pret DB un Chrome, 0 kļūdu; Astra: «var rādīt».
  - *Operatoram jāizlemj:* skicē nav tēmu krāsu, labas ticamības daļas procentos un rindu «Visas tēmas» / «Visas partijas»; avots ir vienu klikšķi tālāk.
  - *Būvējot:* kopīgais `msv1.js` raksta «21 tēmas»; pārbaudi pārlūka «Atpakaļ» no profila. Tagadējās lapas galvenē «Pēdējā nedēļā» izlaiž pirmo dienu (216, filtrā 286): `positions.py::_fetch_pozicijas_metrics` datumu salīdzina ar pulksteņa laiku; jaunajā lapā ir viens skaitlis.
- **Partijas: skice gatava 30.12., gaida operatora izvēli** (`…/out/salidzini-partijas.html`; `build.py partijas`, pārbaude `parbaudi-partijas.py`). Pusloks, koalīcija un opozīcija, viena tabula visām 19 partijām, 5 % līnija pēc procentiem, grupa «Nestartēja ar savu sarakstu», procentu bāze nosaukta. Pārbaudē 87 punkti, 0 kļūdu; skaitļi sakrīt ar CVK failu un DB.
  - *Operatoram jāizlemj:* vairs nevar atlasīt tikai viena statusa partijas; nav krāsaino joslu un solījumu kartes attēla.
- **Abām:** nav pārbaudīts īstā telefonā un ar ekrānlasītāju. Būvē pa vienai, deploy ar atsevišķu «jā».
- **Pēc tam:** X (sīki burti, malas), tēmas lapa, mediji, Ziņu kastītes. Rindas paraugs: `personas.html` (`.pnv1-row`).
- **Sīkumi:** 404, Prezidija kartītes; partijas cilnē «Finanses» ar 200 % tekstu telefonā summai nogriežas mala; nedēļas pārskatā 23.–29.11. pie 900 px starp divām «Ko gaidīt» rindām ir par liela atstarpe (abi redzēti līdz 28.12., nav pārbaudīti no jauna). (Salipušie saraksti četrās sintēzēs laboti 2026-12-25.)
- **Skices 2026-12-28, 8 lapas ar īstiem datiem** (`.scratch/skices-pirms-3012/out/salidzini.html`; būvē `../skices/build.py`; vietnes kodā ir tikai abas likumu lapas): likumprojekta lapa un X gaida operatora izvēli. **Astra 6.3 iesaka** abas vispirms pārstrādāt. Pirms būves izlabo:
  - *Dati:* 56/Lp14 lokā trūkst balsojuma pēc otrreizējas caurlūkošanas (60 par, 26 pret). Projektu saraksta labojumi izdarīti 2026-12-29.
  - *X:* autors un pieminētais atsevišķi, blakus piezīme par nepilniem datiem; telefonā laiks pārklāj «Atbild @…».
  - *Telefons:* lokam lasījuma nosaukums, leģenda un par/pret/atturas virsraksti; garš iesniedzēju saraksts = skaits, pārējie izvēršami.
  - *Saglabā:* «nav ieraksta» arī viena balsojuma tabulā.
- *Īpašnieks:* operators (secība).

### [OPEN] Mērītāja atradumi ārpus 24.12. labojuma (`my-look` `parbaude.py`, 2026-12-24)

- **200 % teksts, 390 px, lapa platāka par ekrānu** (bija arī pirms labojuma): `analizes` +155 (sintēžu un tematisko cilnes un raksti izlaboti 27.12.), profils +110, `partijas` un `atbalsts` +72, `blog` +68, `saeima` +67, pārskats +55, `temas` +46 px; 1280 px: `statistika` +257, `temas` +62, profils +29.
- **Kontrasts:** balsojumu rindā zem peles gaišajā tēmā skaitlis 4,4:1. (`.chip-n` izlabots 25.12.: bija no 3,97, tagad vismaz 4,78:1; tests `test_chip_counts_are_readable`.)
- **Citi:** `balsojumi.html` datorā satura lēciens CLS 0,19; telefonā mazas saites «Visi likumprojekti» (19 px) un vārds pie balss pārskatā (21 px), seja 40 px.
- *Trigeris:* operatora vārds vai nākamais UI darbs attiecīgajā lapā. *Īpašnieks:* operators.

### [DEFERRED] Tēmu direktorija un tēmas lapa — 2. kārta (meklēšana, kārtošana, jautājumu salīdzinājums)

Pirmā kārta izpildīta 2026-09-06 (`2b48c541`; `docs/arhivs/handoffs/HANDOFF-2026-09-06-temas-airbaltic.md`). **Verdikts 46: ATLIKTS līdz lasītāju signālam** — vēlēšanu sezonā datu integritāte atmaksājas vairāk nekā UI. Paliek produkta virziens:

- **Direktorija (`temas.html`):** meklēšana pēc tēmas/sinonīma (`pzv1.js` jau lasa `q` parametru), kārtošana alfabētiski / pēc jaunākās aktivitātes / pēc apjoma, pēdējās pozīcijas datums kartītē. (Globālais meklētājs tēmas jau atrod un ved uz `temas/<slug>.html` — `assets/sgv1.js`.)
- **Tēmas lapa:** tvērums un periods → konkrētie jautājumi → analīzes → filtrējamas pozīcijas → balsojumi / programmu solījumi atsevišķi → saistītās tēmas. `RELATED_TOPICS` sedz 2 no 35 tēmām — paplašināt, kad tēma tiek lasīta.
- **Lielākais iespējamais papildinājums:** konkrēta jautājuma salīdzinājums pa personām/partijām ar nosacījumiem, datumu, avotu un «nav fiksētas pozīcijas» šūnu. `program_promise` nejaukt ar pozīcijām; balsojumus — ar mediju izteikumiem. Bez auto-sintēzes, bez konsekvences reitinga (§ Ne-darīt).

*Trigeris:* lasītāju signāls. *Īpašnieks:* operators.

### [OPEN] good-css 5. kārtas atlikums — operatora jautājumi (2026-10-21)

Kārta: `docs/plans/archive/2026-10-21-good-css-5-karta.md`, kopsavilkums `docs/audits/2026-10-21-good-css-5/kopsavilkums.md`. Daļa (a) izdarīta 2026-11-23 (mazie mērķi telefonā, tūkstošu atstarpes, likuma lapas atstarpe, `.badge-red` tumšajā; `tests/test_phone_tap_targets.py`). `<title>` datumi jau LV formā (2026-12-08: 276 no 276 pārskatiem), statistikas skaitļi — `lv-LV` (`assets/stv1.js`). Paliek: operatora jautājumi (kopsavilkums § D): multi-select → `popover`, mobilais filtrs → `<details>`, X filtrs telefonā; fontu skala; redzamie ISO datumi 122 lapās (lielākoties `tracked_politicians.role` teksts «(no 2026-11-24)» un publicētu pārskatu proza) — ieteikums: render filtrs tikai `role` laukam, publicētos pārskatus nepārrakstīt. D2 (ziņu/X lapošana) NEceļ — § Ne-darīt. *Trigeris:* operatora atbilde. *Īpašnieks:* operators.

