# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Publiskā vietne — renderēšana un veiktspēja

### [OPERATOR] Nākamie «Atradumi» — Toca deklarācijas un tiesas lieta par policijas izpostītu dārzu (sadaļa kopš 2026-10-17)

Sadaļa ieviesta 2026-10-17 (`kind: atradums`, `src/render/analyses.py`, `tests/test_atradumi.py`; pirmais — `visvanati-pilsoniba-2026`, CHANGELOG 2026-10-17 (1)). *Trigeris:* X izplatās īsi izmeklējumi, kuriem vietnē nav lapas: tiesas lieta par policijas izpostītu dārzu (09-09). Toca deklarācijām lapa jau ir — `analizes/vad-izmeklesana-2026` (09-19, papildināta 10-20, nav `kind: atradums`); **atsevišķu atradumu neveido** (operators 2026-11-03). Dārza tiesas lietai — tikai, ja to nes oficiāli avoti (tiesu nolēmumi, reģistri). *Rīcība:* nākamās lapas pēc plāna `docs/superpowers/plans/2026-10-16-atradumi-sadala.md` (Task 6); privātpersonām tikai oficiāli reģistri un tikai tas, kas tieši skar publisku lēmumu. Katrai lapai — atsevišķa operatora atļauja. *Īpašnieks:* operators.

### [DEFERRED] Wiki pārskati grafā izolēti — pārskatiem nav strukturēta dalībnieku saraksta (2026-10-18)

`context_notes.opponent_id` ir NULL visiem pārskatiem (2026-12-08: 276 no 276), tāpēc wiki grafā tie stāv izolēti (Saites redizaina plāna B3, `cfbe7f9e`). Ceļš caur citēto URL ↔ `claims.source_url` NAV dalībnieku saraksts — raksts nes arī pārskatā neapspriestu politiķu pozīcijas; to neieviest. *Trigeris:* pārskatu glabāšanā parādās strukturēts dalībnieku saraksts (piem. no skeleta). *Rīcība:* tad wiki saites no šī saraksta. *Īpašnieks:* operators.

### [OPEN] Divas izskata kļūdas, atrastas atbalsta lapas darbā (2026-12-10)

- **`assets/style.css:2411` ir lieka `}`** (kopš 2026-08-12, `3cfc4808e`): pārlūks izlaiž nākamo likumu `.post-related-analysis`, tāpēc dienas pārskata bloks «Jaunākais atradums» stāv bez kastes un atstarpes. *Rīcība:* izņemt iekavu un reizē izlemt izskatu — vecajā likumā ir krāsaina sānu svītra.
- **OG kartītēs latīņu burti un cipari ir Georgia, ne Source Serif 4:** `og_render._font_css()` abus apakšfontus liek vienā `src` sarakstā, un pārlūks ņem tikai pirmo (latin-ext). *Rīcība:* divi `@font-face` ar `unicode-range`; kartīšu hešs fontus neiekļauj, tāpēc visas jāpārzīmē ar roku.

*Trigeris:* nākamais UI darbs. *Īpašnieks:* aģents; jaunais izskats — operatora «jā».

## Profili / UI

### [OPEN] Partiju krāsas — atlikums pēc 2026-11-11 (ārpus Saeimas partijas, kontrasts)
- **Problēma:** 11.11. sešas Saeimas partijas pārkrāsotas pēc logo (CHANGELOG 2026-11-11 (1)). Partiju lapā AS #f5ae00 ir tuvu ASL #fbbf24 un GKR #f59e0b, JV #4cae5a — ZZS #84cc16. Kontrasts pret fonu (dataviz validators): tumšajā tēmā NA 1,75:1, gaišajā AS 1,67:1 — atšķiramas tikai ar leģendas nosaukumiem.
- **Rīcība:** ārpus Saeimas partiju krāsas pārskatīt pret logo ar to pašu metodi (`fix`+`rollback`, validators, pilns renders); ja kontrasts traucē — tumšās tēmas tonis kodā (`parties.color` ir viena kolonna abām tēmām).
- *Trigeris:* operatora lūgums vai lasītāja signāls. *Īpašnieks:* operators.
- **Ieteikums (2026-12-08):** atstāt, kā ir, līdz lasītāja signālam — partijas atšķir leģendas nosaukumi. Mērījums pret `--bg` žetoniem joprojām zems: gaišajā (#f7f3e8) AS 1,73:1, ZZS 1,78:1; tumšajā (#0d1014) NA 1,92:1; pāri AS↔GKR 1,12:1, AS↔ASL 1,15:1.

### [OPEN] Sava vizuālā identitāte — unikāls fonts (2026-10-08, zema prioritāte)
- **Signāls:** lasītāja komentārs Reddit: lapa izskatās pēc «noklusējuma Claude izvades», tāpēc dati šķiet mazāk ticami. Fakts: Styrene netiek lietots (sistēmas sans + serifs + JetBrains Mono; serifs kopš 2026-10-11 ir pašmitināts Source Serif 4, Georgia tikai rezerve — CHANGELOG 2026-10-11), bet serifa virsraksti + mono etiķetes + krēmīgi toņi + sepijas attēli veido atpazīstamu AI-ģenerētu stilu.
- **Rīcība (operators 2026-10-08: «vēlāk darīsim ar savu unikālo fontu»):** savs burtveidolu pāris (LV diakritika!), krāsa, logotips. Paralēli — redzamāka «Kā mēs strādājam» un labojumu žurnāls; `about`/`kontakti` roku veidotā varoņa galvene → kopā ar šo (nav `pagehead`). Tumšās tēmas toņi: `--bg` viens avots (`chrome-v1.js`, `theme-init.js` literālis piesprausts testā). *Īpašnieks:* operators.

### [OPEN] Tēmu ikonas — live kopš 2026-11-23 (`51d58620`); atlikums: profila saraksts
- **Izdarīts:** 35 tēmām Lucide ikona tonētā kvadrātiņā tēmu direktorijā (`temas.html`) un tēmas lapas virsrakstā; `TOPIC_ICONS` blakus `TOPIC_COLORS` (`src/render/_common/constants.py`), sprite `assets/topics.svg` būvē `scripts/build_topic_sprite.py`; noteikumi `wiki/operations/ui-conventions.md` § Tēmu ikonas. Bildes un mērījumi `.scratch/temu-ikonas/`.
- **Publicēts 23.11.** ar operatora «Ok, lieliski … publish» (deploy `51d58620`); dzīvajā Chrome 390 px: ikonas uzzīmētas 37/37 trīs lapās, konsoles kļūdu 0 (`.scratch/temu-ikonas/live_check.py`).
- **Sānu svītra noņemta** tēmu kartītēm (operators 2026-11-25; `ui-conventions.md` § Tēmu ikonas).
- **Ikonu izvēle — paliek, kā ir** (operatora deleģēts lēmums 2026-11-30): visas 35 live kopš 23.11. ar operatora «Ok, lieliski»; tās sešas, par kurām bija šaubas (swords, hand-coins, piggy-bank, scroll-text, id-card, circle-star), nav maldinošas — maiņai vajag jaunu iemeslu.
- **Nav pārbaudīts:** Android emulators; WebKit (iPhone) tumšā tēma; esošās tēmu birkas, kas tumšajā tēmā krāsu jauc `in oklch` (ikonām tas WebKit mainīja toni).
- **Nav darīts:** profila tēmu saraksts (tur tēmas ir birkas — sākotnējais plāns birkās ikonas neliek); sākumlapā tēmu režģa vairs nav. `TOPIC_COLORS` nav pārtaisīts par `{color, icon}` — divas vārdnīcas ar vienādām atslēgām, ko sargā `tests/test_topics.py` (mazāks diffs: krāsu lasa 6 moduļi).
- *Jaunai tēmai:* ieraksts abās vārdnīcās + sprite pārbūve (tests krīt, ja aizmirsts).
- **Ieteikums (2026-12-08): ierakstu slēgt.** Profila tēmu birkās ikonas neliek pēc sākotnējā plāna; ierīču pārbaudes (Android, WebKit) bez ierīces nav izdarāmas, un tām vajag jaunu iemeslu (lasītāja signālu).

### [OPEN] UI audits 2026-10-27 — atlikums (S1 nedēļas diagramma, kastes→līnijas, S2)
Audits ar 6 pārbaudītājiem, ~240 ekrānuzņēmumi: [`docs/audits/2026-10-27-ui-audits/README.md`](../docs/audits/2026-10-27-ui-audits/README.md). Izlabots 28.10. (S1 + skaitļi LV + emoji + galvene/kājene; sk. § Statuss). Nedēļas diagramma → HTML komponente 28.10. (`_weekly_movers_for_render`, `tests/test_render_weekly.py`). *Atlikums:* ēnotas kartītes → hairline (2026-12-08 palikušas 3: `.prv2-card` gaišajā tēmā, kartītes `:hover` ēna un `.party-card:hover` `assets/style.css`; pārējās ēnas ir pārklājumiem); pilulas uz neinteraktīva teksta; Tailwind krāsu tokeni; vāka bilde pār visu ekrānu; S2 saraksts (profils, pozīciju filtri telefonā, analīžu 5 dizaina ģimenes). Pretrunām divas vārdnīcas (`templates/_macros.html.j2` `prv2-sevbadge`: `category_label or severity_lv`) — operatora lēmums; ieteikums: viena, smagums. *Īpašnieks:* operators (prioritāte).
- **Mirušie dati (2026-12-08):** `src/render/votes_matrix.py:312–316` `FACTION_COLORS` nes vecās Tailwind krāsas (AS cyan), bet JS lauku `c` nelasa — dzēst vai ņemt no `parties.color`. S.

### [OPEN] UI review — atlikums pēc 1.–3. fāzes (2026-07-04 dizaina audits)
Pabeigtais darbs — trīs fāzes, sākumlapas pārveide un visi commit heši — pārcelts uz [CHANGELOG arhīvu § 2026-07-04 UI dizaina audits](../wiki/CHANGELOG-arhivs.md) 2026-08-03. Šeit paliek TIKAI atlikums.

- **`#8b8fa3` atlikums veidnē** (Python kodā → `FALLBACK_COLOR` 2026-10-11): tikai `templates/politician.html.j2` `party_color` rezerves vērtība (`--text-muted` žetons `style.css` ir cita lieta); vietu atrod `git grep -n 8b8fa3 -- templates`.
- **Dizaina parāda paliekas:** font-size/line-height TOKENIZĀCIJA (apzināti atlikta — simtiem deklarāciju, mazs redzamais ieguvums); vēsturiskie breakpointi 480/560/640/700 (dokumentēti pie :root, migrē tikai pieskaroties komponentei); statistika-detail "N ieraksti" lv_plural (curated re-freeze vārti).
- **A11y paliekas (no 2. fāzes):** nav `aria-label="Galvenā izvēlne"` prasa `_CHROME_SPECS` regex paplašināšanu `<nav class="nav"[^>]*>` (`src/render/_assets.py`, simbols `_CHROME_SPECS`; backward-compatible — vajag operatora svētību frozen-regex maiņai; ieteikums 2026-12-08: jā); statistika canvas sparklines teksta alternatīva (curated); zinas/pretrunas feed-item virsraksti; skip-link + typeahead nav uz curated lapām (nav sgv1.js → plain GET fallback, apzināti pieņemts).
- **Statiskā pārbaude 2026-12-08** (izbūvētais koks, 1 477 lapas; bez renderēšanas un pārlūka):
  - 37 publicētajās pretrunu lapās nav `<h1>` (pārējām 1 440, arī atsauktajām, ir) — `templates/pretruna-detail.html.j2`. ~3 rindas.
  - LV formāta paliekas: `%` bez atstarpes `templates/index.html.j2:470,475`, `templates/politician.html.j2:820,831`; taisnās pēdiņas `templates/politician.html.j2:671`; decimālpunkts «≥0.9», «≥0.75» `templates/pozicijas.html.j2:130,135`; SVG «PRETRUNA · 0.62» ar lielajiem burtiem `templates/about.html.j2:205`. S.
  - 25 lapas nes sākumlapas `meta description` (14 saknes lapas, t. sk. `index.html`, un 11 statistikas curated lapas) — `{% block description %}` ~12 veidnēs + curated. S.
  - JetBrains Mono 500 faili baitu ziņā identiski 400 failiem (md5) — `assets/style.css` 500 `@font-face` (≈40., 48. rinda) var norādīt uz 400 failiem; dubultā ielāde pazūd. 2 rindas.
- **Atlikums no 2026-11-25 pārskata** (`docs/audits/2026-11-25-projekta-un-dizaina-review.md`): `src/render/vietas.py:321` `_politicians()` neizmanto `PUBLIC_PROFILE_WHERE` (S); CDN versijas nav piespraustas (`@4`, `src/render/_common/assets.py:57,82,107`, S); `.brief-hero` `width: 100vw` (`assets/style.css:4589`, S); 11 dublēti `<title>` pāri (23 lapas, piem. `mediji/leta.html` ↔ `politiki/leta.html`, S).
- **Operatora jautājums:** `blog.html` nesaista neviena lapa, un tie paši 276 pārskati ir `analizes.html`. Ieteikums: izņemt no sitemap, failu paturēt vecajām ārējām saitēm (`_redirects` avots nedrīkst beigties ar `.html`).

### [OPEN] Profilu UI parāds — sintēzes ports, Bloks 3, UX tier 3

Trīs ieraksti, apvienoti 2026-08-05, skar vienu virsmu — **pārbaudi, kas jau izdarīts, pirms sākt.** 2. līmeņa plāns: `docs/plans/2026-07-26-profila-ux-tier2.md`; ātrviežu pakete DONE (CHANGELOG § 2026-07-26). Plāna 2. punkts (tēmu čipu deep-link) IZPILDĪTS 2026-09-05 (`60665b11`, `tests/test_profile_topic_deeplink.py`); 1. un 3. punkts (citāts Pozīciju cilnē, `Atturas` skaidrojums) IZPILDĪTI 2026-10-09 (`tests/test_profile_positions_quote.py`); atvērts — pretrunu flags. Agrākais pilnais teksts: [`docs/audits/2026-10-01-backlog-narativi.md`](../docs/audits/2026-10-01-backlog-narativi.md).

- **Wiki sintēzes bloku ports uz publisko UI:** `wiki_sync()` raksta synthesis bloku (top tēmas / 30 d / spriedzes / pretrunas) starp `<!-- SYNC-AUTO -->` markeriem (plāns `docs/superpowers/plans/archive/2026-04-20-wiki-synthesis-block.md`) — tos pašus datus parādīt **publiskajās politiķu profila lapās**.
- **Bloks 3** (slāņi 1+2+3 MERGED 2026-05-14): Saeimā cilnes redizains (prasa „svarīga balsojuma" definīciju); Saites story-driven sub-summaries; Publikācijas filtri žurnālistiem (prasa documents metadata paplašinājumu); data freshness + citation poga (dalīšanās pogas — 2026-10-23); VAD delta bloks Pārskatā (atsevišķs spec). Review saturs: `git show c03ce566^:wiki/profile-page-review.md`.
- **Pārskats cilne tieva** lielākajai daļai profilu (Bloks B prasa `confirmed=1 AND salience≥0.5`). Izdarīts: aktivitātes grafiks (`monthly`), «Balso kopā ar savu frakciju» (CHANGELOG 2026-10-09 (8)). Par/Pret/Atturas mini-bar — NĒ (§ Ne-darīt, 2026-11-09). Atvērts: žurnālistiem/analītiķiem Pārskata nav (`politicians.py` izslēdz) — dominējošās komentāru tēmas + visvairāk komentētie politiķi.
- **Personas lapa:** partiju rail grupēts pēc koalīcijas statusa — **ATLIKTS 2026-10-09 (operators) līdz koalīcijas pārslēgšanai — atbloķēts 2026-11-17** (valdība apstiprināta, `coalition_status` pārslēgts; `backlog/dati-db.md` § 15. Saeima). Ieviešana bija ~12 rindas `render_personas()` (grupas coalition → opposition → other ar `get_coalition_map`, vārdi kā «Koalīcija» railā) + `.pnv1-rail-subtitle`; netika komitēta. 2026-12-08: partiju rails joprojām alfabētisks (`src/render/personas.py` `render_personas()`) — izdarāms bez operatora lēmuma, ~12 rindas; publicēšana — ar atļauju.
- **Saeimā cilne:** frakcijas-diverģences highlight (alignment SQL eksistē); grupēšana pa sēdēm.
- **Timeline cilne:** mēnešu grupu virsraksti (tipa filtrs jau ir — `templates/politician.html.j2` `pp-tl-filter`). (Ārējās recenzijas «laika ass profilā», verdikts 45 — ATLIKTA.)
- **«Turpini rakt» kastes** (pretrunas lapa; tas pats komponents profilos un tēmās) — vēl bēšas pildītas kastes; pieskaņot `ui-conventions.md` § Kartītes un saraksti (operators 2026-10-23 «nākamais solis»).
- **Dalīšanās kartiņas** (verdikts 45 — ATLIKTS; plāns `docs/superpowers/plans/archive/2026-04-21-shareable-pretrunu-kartinas.md`).
- **Saites v2 — atlikušie posmi** (ieteikums `docs/plans/2026-11-22-saites-v2-ieteikums.md`; 1. un 2. posms live 22.11.). **2b:** kopā iesniegtie likumprojekti (`saeima_bill_politicians`, 51 starppartiju) kā vēl viens vietu veids. **3. posms:** ģimene — 7 vārda sakritības pāri, publicē tikai operatora pārbaudītos (T1/T13). `ORG_ALLOWLIST` (34) operators var pārskatīt jebkurā brīdī; jauna organizācija pēc VID ielādes parādās renderā kā brīdinājums «nav pārbaudītas», līdz to ieliek vienā no sarakstiem. *Īpašnieks:* operators (kad sākt).
- **Saites mini-grafs:** vote alignment top/bottom 3 → pilna tabula. *Pilnajā tīklā atrisināts 2026-11-22* (3+3 izvēlētajam mezglam, CHANGELOG 2026-11-22 (2)); profila mini-grafā balsojumu līniju joprojām nav. **Mediju/iestāžu profiliem** trūkst „kāpēc mēs to izsekojam" skaidrojuma (saite uz medija lapu jau ir).

### [DEFERRED] Tēmu direktorija un tēmas lapa — 2. kārta (meklēšana, kārtošana, jautājumu salīdzinājums)

Pirmā kārta izpildīta 2026-09-06 (`2b48c541`; `docs/arhivs/handoffs/HANDOFF-2026-09-06-temas-airbaltic.md`). **Verdikts 46: ATLIKTS līdz lasītāju signālam** — vēlēšanu sezonā datu integritāte atmaksājas vairāk nekā UI. Paliek produkta virziens:

- **Direktorija (`temas.html`):** meklēšana pēc tēmas/sinonīma (`pzv1.js` jau lasa `q` parametru), kārtošana alfabētiski / pēc jaunākās aktivitātes / pēc apjoma, pēdējās pozīcijas datums kartītē. (Globālais meklētājs tēmas jau atrod un ved uz `temas/<slug>.html` — `assets/sgv1.js`.)
- **Tēmas lapa:** tvērums un periods → konkrētie jautājumi → analīzes → filtrējamas pozīcijas → balsojumi / programmu solījumi atsevišķi → saistītās tēmas. `RELATED_TOPICS` sedz 2 no 35 tēmām — paplašināt, kad tēma tiek lasīta.
- **Lielākais iespējamais papildinājums:** konkrēta jautājuma salīdzinājums pa personām/partijām ar nosacījumiem, datumu, avotu un «nav fiksētas pozīcijas» šūnu. `program_promise` nejaukt ar pozīcijām; balsojumus — ar mediju izteikumiem. Bez auto-sintēzes, bez konsekvences reitinga (§ Ne-darīt).

*Trigeris:* lasītāju signāls. *Īpašnieks:* operators.

### [OPEN] good-css 5. kārtas atlikums — operatora jautājumi (2026-10-21)

Kārta: `docs/plans/archive/2026-10-21-good-css-5-karta.md`, kopsavilkums `docs/audits/2026-10-21-good-css-5/kopsavilkums.md`. Daļa (a) izdarīta 2026-11-23 (mazie mērķi telefonā, tūkstošu atstarpes, likuma lapas atstarpe, `.badge-red` tumšajā; `tests/test_phone_tap_targets.py`). `<title>` datumi jau LV formā (2026-12-08: 276 no 276 pārskatiem), statistikas skaitļi — `lv-LV` (`assets/stv1.js`). Paliek: operatora jautājumi (kopsavilkums § D): lasīšanas platums garajiem rakstiem; multi-select → `popover`, mobilais filtrs → `<details>`, X filtrs telefonā; nedēļas pārskata galvene kā dienas; fontu skala; redzamie ISO datumi 122 lapās (lielākoties `tracked_politicians.role` teksts «(no 2026-11-24)» un publicētu pārskatu proza) — ieteikums: render filtrs tikai `role` laukam, publicētos pārskatus nepārrakstīt. D2 (ziņu/X lapošana) NEceļ — § Ne-darīt. *Trigeris:* operatora atbilde. *Īpašnieks:* operators.

### [OPERATOR] Lapa «Valdība» — ministriju↔tēmu karte (2026-11-18)

Lapa publicēta 2026-11-18 (CHANGELOG 2026-11-18, deploy ecc2c821). Atvērts operatora jautājums: ministriju↔tēmu karte `src/render/valdiba.py` ir aģenta minējums (Iekšlietām pieskaitīta «Aizsardzība un drošība» → arī NATO pozīcijas). Ieteikums (2026-12-08): Iekšlietām atstāt tikai «Imigrācija». *Trigeris:* operatora atbilde vai lasītāja signāls. *Rīcība:* pēc atbildes labot karti, `tests/test_render_valdiba.py`, `--only=valdiba,saeima`. *Īpašnieks:* operators.
