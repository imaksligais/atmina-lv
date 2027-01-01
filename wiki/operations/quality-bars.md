# Kvalitātes latiņas — pārbaudāmi kritēriji katram nodevumam

_Izveidots 2026-07-07. Katrs punkts ir pass/fail — pārbaudi PIRMS `store_*()` / commit / publicēšanas, ne pēc tam. Rādītājs dzīvo CLAUDE.md § Quality Bars. Kanoniskajiem nesējiem (aģentu prompti, prasmes) jāsakrīt ar šo lapu — ja atšķiras, labo abus vienā piegājienā._

## Pozīcija (claim)

Kanoniskais nesējs: [`.claude/agents/claim-extractor.md`](../../.claude/agents/claim-extractor.md)

- [ ] `source_url` nav NULL un nāk no dokumenta
- [ ] Katrai `position` ir `support` — 1–3 burtiski fragmenti no ŠĪ dokumenta teksta, uz kuriem balstās stance; `save_analysis` bez tiem pozīciju neglabā (`src/support.py`, kopš 2026-09-30)
- [ ] LV teksts iziet diakritiku validāciju + gramatikas/stilistikas vārtus (MŪSU teksti: stance, reasoning; **`quote` ir verbatim — politiķa paša kļūdas NElabo**, operatora lēmums 2026-07-07)
- [ ] `confidence` pēc [rubrics.md](rubrics.md): šaubu pazīme (`claim-extractor.md` § 4) → ≤0.6 un `reasoning` PREFIKSĀ `NEEDS_REVIEW: <pazīme>`; marķieri nosaka pazīme, ne skaitlis — 0.5 bez pazīmes ir normāls (operatora lēmums 2026-10-14); <0.5 → marķieris obligāts + iemesls tajā pašā rindā. Skaidrs atstāsts bez citāta = 0.65 bez marķiera (kopš 2026-09-23). Rakstīšana un lasīšana: CLAUDE.md eskalācija 2
- [ ] Pārskatīšanas rinda ir IEROBEŽOTA, ne tukša: **neviena `review_status='needs_review'` rinda nav vecāka par 14 dienām** (operatora lēmums 2026-08-03). Šodienas rindas rindā ir gaidītas — tas ir marķieris, kas strādā. Ziņo abus skaitļus: kopā atvērtas + cik vecākas par 14 d. **Vecumu mēra no MARĶIERA, ne no claim** — `COALESCE(review_status_at, created_at)`, kopš 2026-09-07; rindu iegūst ar `src.db.open_review_queue()`, nevis pārrakstot SQL.
- [ ] Neizlasīts dokuments NAV atzīmēts ar `empty_doc_ids` (tas uzliktu `reviewed_at` un izņemtu to no rindas uz visiem laikiem — T5 + T11)
- [ ] `salience` pēc rubrikas
- [ ] Pareizs `claim_type` (+ `speaker_id` / `party_id`, kur piemērojams)
- [ ] Netieša atsauce / tikai retweet → NEEDS_REVIEW, ne first-party pozīcija
- [ ] Vēsturiskam ingestam `stated_at` = raksta publicēšanas datums, ne šodiena
- [ ] Saglabāto claim skaits == plānotais skaits (T2 — klusā apvienošana uz idempotences atslēgas)
- [ ] `sentiment=0.0`

## Pretruna

Kanoniskie nesēji: `/deep-check` + [`.claude/agents/devils-advocate.md`](../../.claude/agents/devils-advocate.md)

- [ ] Abi claim id eksistē, un "vecais" pēc `stated_at` tiešām ir vecāks
- [ ] `severity` ∈ {`direct_contradiction`, `reversal`, `minor_shift`} pēc rubrikas
- [ ] Izgājusi `@devils-advocate` (nav procedurāls konteksts, žurnālista pārstāsts vai divas savienojamas pozīcijas)
- [ ] Frakcijas disciplīna: ja >80 % frakcijas balsoja vienādi, smagums ne augstāks par `minor_shift`, un frakcijas balsojums ir `[Konteksts]`, izņemot, ja politiķis šajā jautājumā atklāti iebildis savai partijai. Ja par to pašu jautājumu nav ne paša runātāja vārdu, ne viņa partijas programmas solījuma, noraida. Programmas solījumu tekstā sauc par programmas solījumu, ne par paša vārdiem (operators 2026-12-23)
- [ ] Retorika-pret-balsojumu nāk no strukturālās SQL pārbaudes ar frakcijas salīdzinājumu (T9), ne no embeddings
- [ ] **Fakti salikti blakus avotam: `.venv/Scripts/python.exe scripts/check_contradiction.py --draft <fails>` pirms glabāšanas un `--id <N>` pirms jautājuma operatoram.** `KĻŪDA` (pēdiņās vārdi, kas nav burtiski avotā — arī locīti vai saīsināti; «visa frakcija» pie sadalītas frakcijas; nepieminēta atturēšanās) jāizlabo — `store_contradiction()` tādu rindu atsaka; uz katru `PĀRBAUDI` atbild atskaitē ar faktu lapas rindu. Mašīna noķer daļu: vecajos tekstos 7 no 37 (2026-11-13), tāpēc faktu lapu — paša balss, frakcijas sadalījums, visa `document_nr` ķēde — lasa arī tad, ja kļūdu nav
- [ ] Saglabāta `confirmed=0` līdz operatora apstiprinājumam
- [ ] Kopsavilkums latviski, smaguma apzīmējumi latviski, bez kailiem `#NNNNN`
- [ ] **Pirmais teikums pasaka, par ko bija balsojums vai notikums** (ko likums vai lēmums darīja, cilvēku valodā, pēc avota), tikai tad politiķa rīcība un vārdi ar datumiem. Likumprojekta numurs vai nosaukums viens nepietiek (operators 2026-11-13: «grūti saprast, nezinu, par ko tie balsojumi»; paraugs — pretruna #68). Konteksts tikai vienā `[Konteksts: …]` blokā ar kolu beigās; citur kvadrātiekavu nav (renders tās izceļ kastītē; `src/models.py` atsaka tukšu etiķeti un iekavas citātā)
- [ ] **Īsi: kopsavilkums ≤70 vārdi, konteksts ≤45** (operators 2026-12-10: «bez tādiem palagiem»). Neatkārto kartītes (datumu virteni, balsu ķēdi, otru citātu). Kontekstā tikai: paša skaidrojums vai atzīta kļūda, lomas maiņa, jauns apstāklis, noliegums un frakcijas vai ķēdes fakts, bez kā lasītājs par politiķi domātu nepareizi. `quote` laukā tikai paša vārdi, ne žurnālista atstāsts («neesot», «piedāvāšot»)
- [ ] Pēc apstiprināšanas izlasi live pretrunas lapu, ne tikai HTTP 200 (#68 aizgāja ar tukšu konteksta kastīti)

## Dienas pārskats

Kanoniskie nesēji: [`.claude/agents/brief-writer.md`](../../.claude/agents/brief-writer.md) + `/dienas-rutina`

- [ ] Datums = rutīnas diena (viens pārskats dienā; tās pašas dienas refresh = UPDATE DB rindu, nekad otrs pārskats; `wiki/dailies` failu ģenerē `wiki_sync()`)
- [ ] Ievadā tikai tas, kas šodien JAUNS — notikuma svaigums verificēts pret agrākiem claims/pārskatiem, pirms to ceļ uz "Galvenais"
- [ ] `### Pārējās tēmas` rindas nav klusi dzēstas; dienai būtiskas drīkst pārcelt uz pilnu sadaļu, skaitus pārrēķinot (T7)
- [ ] Katrs "X un Y kritizē Z" ar ≥1 saglabātu claim par Z katram nosauktajam
- [ ] Politiķa vārdi nav pretstatīti viņa paša balsojumam vai citai viņa nostājai bez publicējamas `contradictions` rindas tieši šim pārim (`COALESCE(confirmed, 1) = 1`); neitrāla hronoloģija bez pretstata drīkst palikt (2026-12-05; `brief-writer.md` 23. punkts — tas pats, kas § Ierāmējuma vārti prasa sociālajam tekstam)
- [ ] Vārdi par balsojumu (kas izlemts, iznākums) nāk no `BALSOJUMU FAKTI` rindas; «iznākums nav citējams» → prozā tikai skaitļi (`brief-writer.md` 24. punkts)
- [ ] Neviena rindkopa nesākas ar "N." (markdown `<ol>` slazds — pārbaude renderētajā HTML)
- [ ] **Tēmai ar konteksta kastīti zem tabulas ir ne vairāk kā VIENS teikums** (A noteikums, 2026-09-02) — skelets kastītes ņem no `routine_day_window()`, tāpēc kastīte un sintēze stāsta vienu un to pašu dienu; divi pilni prozas bloki pēc kārtas ir dublējums. Ziņo: cik tēmām bija kastīte, cik no tām sintēze pārsniedza vienu teikumu (jābūt 0)
- [ ] **Neviens aģenta rakstīts prozas bloks nepārsniedz 120 vārdus, un 4+ aktieri iet sarakstā, ne semikolu virtenē** (B noteikums). Ziņo: bloku skaits, garākā bloka vārdi, cik pāri 120. Etalons, kā NEdarīt: 2026-09-01 § Imigrācija, 206+149 vārdi pēc kārtas
- [ ] Abus iepriekšējos punktus kopš 2026-09-02 pārbauda `lint_lv_style()` 5. un 6. likums (`prose-block-too-long`, `context-box-synthesis-duplication`) — tie NAV pašpārbaudes aizvietotājs: aktieru sarakstus un teikumu skaitu lint neķer, tos skaiti pats
- [ ] Koalīcijas bloki pēc `parties.coalition_status`; bezpartejiskie politiķi → «Bezpartejiskie» (`src/briefs.py::generate_daily_brief`), komentētāji un organizācijas → «Neitrāli»; bez tukšām `()`
- [ ] Featured image `-hero/-og/-card/-thumb` varianti eksistē un live atgriež HTTP 200 (renders tos ģenerē PATS — `_ensure_image_variants()` iet pirms kopēšanas un sedz arī `images/briefs/`, `src/render/_orchestrator.py::generate_public_site`. `src.graphics.cli brief` variantus NEģenerē, tāpēc ārpus rendera palaists `--note-id` atstāj tikai pamata PNG līdz nākamajam renderam)
- [ ] Vizuālā brief "Skaitlis" = "–", ja vien skaitlis nav attēla burtiskais enkurs
- [ ] Publicē tikai pēc operatora skaidra apstiprinājuma (proofread + attēla confirm)

## Nedēļas pārskats

Kanoniskais nesējs: [`.claude/agents/weekly-brief-writer.md`](../../.claude/agents/weekly-brief-writer.md)

- [ ] Dienas pārskata punkti par avotiem, atribūciju, valodu un atļauju; dienas uzbūves punkti (`### Pārējās tēmas`, bloku tabula, kastītes, aktieru saraksti) un tā «Skaitlis» likums nedēļai neattiecas
- [ ] Īsta starpdienu sintēze, ne pārrakstīti daily
- [ ] Prozas bloki ≤120 vārdi (`lint_lv_style`), ieteicams līdz 55 vārdiem un trim cilvēkiem rindkopā
- [ ] Ministru/partiju atribūcija pārverificēta pret `tracked_politicians.role` + svaigu avota URL — nedēļas sintēze pār vecām piezīmēm gan manto novecojušus faktus, gan mēdz "izlabot" pareizos uz nepareiziem
- [ ] (2026-12-26) `parse_weekly_page(…).problems` = 0: viens galvenais stāsts ar divu teikumu ievadu, 2–4 «Vēl šonedēļ», «Ko gaidīt» tikai ar datumiem pēc nedēļas, skeleta komentāru nav
- [ ] (2026-12-27) Vāka paneļi: lapā katrs panelis atver stāstu, ko tas attēlo (lauks «Paneļi»); renderī stderr «[blog] nedēļas vāki bez paneļiem: 0»
- [ ] (2026-12-26) Garums (`scripts/weekly_brief_words.py`): virsraksts ≤60 zīmes, ievads 2 teikumi un ≤40 vārdi, galvenais 90–130, pārējie 60–100. Virs latiņas saīsina; zem latiņas paskaidro, nepiepilda; kopējā minimuma nav
- [ ] (2026-12-26) Virsraksts atbilst stāvoklim svētdienas vakarā; stāstu virsraksti nosauc precīzu lēmumu un tā stadiju; ievads neatkārto virsrakstu; viens jautājums stāstā; nav detaļu ar neizteiktu mājienu
- [ ] (2026-12-26) Objekts (ja ir) izskaidro tieši šo stāstu; pusloka skaitļi tekstā neatkārtojas; bez objekta ir derīgi
- [ ] Neviens `source_url` divās sadaļās (izņēmums: «Ko gaidīt» datums no stāsta raksta); `[x.com](` = 0; `Avoti:` rindu = 0; aizliegtie rāmji (`weekly-brief-writer.md` § Valoda) = 0; treknraksts prozā = 0; atskaitē «izskatīti N kandidāti, izvēlēti K»
- [ ] (2026-09-27) Katrs frakciju/balsojumu skaitlis prozā sakrīt ar `weekly_vote_breakdown(week_start=…)` izvadi (ieskaitot `ārpusfrakciju`); `<!-- AGENT` skaits = 0

## Sociālais pavediens

Kanoniskais nesējs: `/social-thread` (pilnā procedūra tur)

- [ ] Neviens tvīts nesākas ar `@`
- [ ] Katrs handle verificēts pret `social_accounts`
- [ ] Katrs tvīts savā kopējamā blokā; konts ir verified, tāpēc 280 zīmju limits nav saistošs — turi tvītu ≤3 īsām rindkopām
- [ ] Saite tikai pēdējā tvītā
- [ ] LV gramatikas/stilistikas vārti

### Ierāmējuma vārti (attiecas uz VISU ārējo sociālo tekstu — X pavediens, Reddit, Facebook)

- [ ] **Virsraksts un ievadteikums neapgalvo pretrunu, pozīcijas maiņu vai nekonsekvenci, ja `contradictions` rindas nav.** Kontrasta konstrukcijas — «X vienā dienā: A — un B», «abi virzieni», «bet tajā pašā laikā» — ir pretrunas apgalvojums bez datiem. Pārbaude: `SELECT * FROM contradictions WHERE claim_old_id IN (...) OR claim_new_id IN (...)` pār visiem citētajiem claim ID.
- [ ] **Sociālā teksta ierāmējums nav asāks par pārskata paša formulējumu.** Ja pārskats saka «vērsts atpakaļ, ne uz jaunu lēmumu», postā tas nekļūst par «abi virzieni». Pārskats ir avots; posts ir tā atstāsts, ne interpretācijas pastiprinājums.
- [ ] **«Vienā dienā» / «tajā pašā dienā» pārbaudīts pret PIRMAVOTA NOTIKUMA datumu, ne pret `stated_at`.** `stated_at` mēdz būt raksta publicēšanas datums, kas runu pārceļ uz nākamo dienu; tā pati runa var DB stāvēt divreiz ar diviem datumiem no diviem izdevējiem.

_Cēlonis (2026-08-22, r/latvia): virsraksts «Kulbergs vienā dienā: 14,5 % darījums bija kļūda — un aicinājums dot pēdējo valstisko iespēju» pasniedza kā pretrunu to, kam DB nav nevienas `contradictions` rindas, kamēr pārskats pats rakstīja «divos virzienos» un tēzē «sasaista valsts naudu ar nosacījumiem». Turklāt «vienā dienā» bija nepatiess — aicinājums izskanēja 08-20 Saeimas ārkārtas sēdē (visi seši 1495/Lp14 balsojumi `vote_date='2026-08-20'`), 14,5 % vērtējums 08-21; claim #703862 `stated_at` bija raksta datums, un tā pati runa jau stāvēja DB pareizi datēta kā #690497. Kļūdu publiski norādīja lasītājs, ne mūsu vārti._

## Sintēze (`wiki/synthesis/*.md`) un analīzes (`content/analizes/*.md`)

Kanoniskie nesēji: rakstīts ar roku (standing lēmums 2026-04-22) + [`.claude/agents/quality-reviewer.md`](../../.claude/agents/quality-reviewer.md) § H (valoda) un § E (neitralitāte). Sadaļa pievienota 2026-09-06 — līdz tam sintēzēm vārtu nebija.

- [ ] Frontmatter: `title`, `description`, `created`, `politicians`, `topics` (kanoniskie nosaukumi vai to slugi — `_normalize_synthesis_topics` nezināmu vērtību raksta stderr; 0 brīdinājumu renderī)
- [ ] `group` (atļautās grupas: `SYNTHESIS_GROUPS`/`TEMATIC_GROUPS`, `src/render/dashboard.py`; cita vērtība nonāk grupā «Pārējie» ar brīdinājumu), `list_line` (viens teikums ciļņu sarakstam) un `as_of`
- [ ] Gara sintēze vai tematiskais raksts ir rindās ar to pašu marķējumu kā atradums (FAKTS, «Vienkāršiem vārdiem», «Ko mēs neapgalvojam», «Labojumi un papildinājumi»); izņēmums ir īsi raksti, kur četrus punktus var pateikt «Īsumā». Pārbūvējot vecās sadaļas saiti saglabā ar `<span id="…"></span>`
- [ ] VID deklarācijas summu pārbauda oriģinālā: vai dāvinājums ir saņemts vai dots, vai «citi ienākumi» nav paša izsniegta aizdevuma atmaksa, vai viens mantojums vai atlikums nav saskaitīts divreiz (2026-12-27: `vad-izmeklesana-2026` tā bija kļūdījusies par septiņiem cilvēkiem)
- [ ] Katram ārpus-citāta skaitlim un notikumam saite uz pirmavotu; visas saites HTTP 200 (skaits atskaitē)
- [ ] Vārds «pretruna» / «mainīja nostāju» tikai ar `contradictions` rindu; pārējais ir hronoloģija
- [ ] Teikumā «X un Y [darbība] Z» katram nosauktajam runātājam DB ir vismaz viena `claims` rinda tieši par Z; kopīga pieminēšana vai tēmas grupējums nav pierādījums ([brief-shared-rules.md](agenti/brief-shared-rules.md) § Per-speaker atribūcija; 2026-05-21 incidents)
- [ ] Darījuma stadija nosaukta (piedāvāts / pilnvarots / noslēgts / izmaksāts); nenoslēgts darījums nav pagātnes formā
- [ ] Balsojumu ķēdes citētas veselas (T14); frakcijas apgalvojumi no `faction` sadalījumā TAJĀ `vote_id` (T6)
- [ ] Analīzes beigu datums tekstā; turpinājums saitē uz iepriekšējo daļu, iepriekšējā — uz turpinājumu (abas publicē kopā)
- [ ] `lint_lv_style` 0 (izņemot verbatim citātus) UN `@quality-reviewer` § H pārlasījums ar saucēju
- [ ] Melnraksts dzīvo `docs/drafts/`, ne `wiki/synthesis/` — build kokā nonāk tikai publicējamais
- [ ] Katrai nosauktai personai amata etiķete ir PAŠREIZĒJAIS stāvoklis ar vienu svaigu avotu (iestādes lapa vai ziņa ≤3 mēn.), bijušajiem «b.» ar gadiem — sweep vai deklarācijas rinda nav statuss (2026-09-20: 12 no 18 VAD lapas etiķetēm bija novecojušas, CHANGELOG 2026-09-20 (2))
- [ ] VAD/UR datiem — homonīma pārbaude pa personai: visas citētās deklarācijas nes vienu ģimenes parakstu un amata līniju; «tikai X deklarācijās, ne Y» = divi cilvēki, kamēr nav pierādīts pretējais (Baltiņš, 2026-09-20)
- [ ] Katrs lapas skaitlis, ko var pārrēķināt no DB/probe datiem, pirms publicēšanas PĀRRĒĶINĀTS un logs nosaukts («~232 000 €» nebija atkārtojams ne no viena gadu loga — Jaunzeme, 2026-09-20)
- [ ] Lapai, kuras skaitļi nāk no DB, ir ģenerators + audits pret profiliem, un pēc katras datu kopas maiņas (ielāde, purge, reparse) skaitļi pārrēķināti — `vad-2026` četrus mēnešus rādīja tādvārža rindu bez viena sarkana vārta (2026-09-20; paraugs `scripts/vad_analysis_numbers.py` + `audit_vad_profile_match.py`)
- [ ] `content/analizes/*.md` lints: `scripts/lint_analysis.py <fails>` (bez frontmatter un «…» citātiem; saucējs `likumi N/6` — 4/6 nozīmē, ka uzvārdu likumi neskrēja). Kalkus tas neķer — pirms rendera arī grep pēc IT-žargona un aizdomīgiem darinājumiem (`dedup|parsē|fetč|neviendār`); «dedupēts», «neviendārtā» nostāvēja live dienu (2026-09-20)
- [ ] **Arhivē, pirms citē (operators 2026-10-26).** Katru atraduma vai tāfeles avotu, kas nav oficiāls reģistrs (Saeimas dokumenti `*.saeima.lv`, «Latvijas Vēstnesis» un likumi.lv skaitās reģistrs — tie paliek pastāvīgi; operators 2026-11-01), pirmajā citēšanas reizē: Wayback «Save Page Now» + Common Crawl indeksa pārbaude (`index.commoncrawl.org/<CC-MAIN-…>-index?url=<domēns>/*`); mūsu kopija ar SHA-256 → `docs/audits/<datums>-<tēma>/`, lasītājam redzama kopija → `assets/sources/<slug>/`. Ja lapa vēlāk izzūd vai mainās — dzīvo saiti aizstāj ar arhīva kopiju, izzušanas datumu ieraksta hronoloģijā un «Labojumos». Dzīva saite nav pierādījums: 2026-10-26 trīs vietnes (Zoar konsultatīvā padome, ddv.world/research, S-Baltic) pēc publiskas uzmanības izņēma vai mainīja citētās lapas.
- [ ] **Wayback saite der tikai pēc pārbaudes (2026-10-31).** «Save Page Now» uzreiz atdod adresi ar laika zīmogu, bet tas nav pierādījums, ka lapa saglabāta: ja uzņēmuma nav, Wayback klusi pāradresē uz citu datumu vai rāda 404. Pirms saiti liec rakstā, `HEAD` uz to bez pāradresācijas jāatgriež 200 (vai CDX ar tieši šo laika zīmogu un `text/html`/PDF). 2026-10-31 astoņas citētās saites rādīja citu lapu vai 404 (`docs/audits/2026-10-31-arhivs/`, pārbaudes skripts `wayback_cdx31.py`).
- [ ] Atradumam (`kind: atradums`): `scripts/lint_analysis.py` = 0; § Ierāmējuma vārti attiecas uz virsrakstu; privātpersonām augstāka latiņa — tikai oficiāli reģistri un tikai tas, kas tieši skar publisku lēmumu (balsojumu, piešķīrumu, spriedumu); privātpersonas vārdu raksta tikai, ja tas jau ir oficiālā publiskā lēmumā par viņu (piem., Saeimas lēmums par pilsonību), citādi apraksta («pensionāre Viļānu novadā»); šaubās izlemj operators. Izņēmums (operators 2026-10-17): ja privātpersonas nopelni ir oficiāla lēmuma pamatojums (piem., pilsonība), tos drīkst pārbaudīt arī publikāciju katalogos (Crossref, OpenAlex) un pašas publiskajās lapās — ar datumu, saitēm uz meklējumiem un atrunu, ka neatrasts ≠ nepatiess.
- [ ] **Komentāru lūgums nav obligāts (operators 2026-11-26).** atmina.lv nav oficiāla organizācija: drīkst publicēt sausus faktus no publiskiem avotiem bez komentāra lūguma, ja tekstā skaidri pateikts, ko nezinām (piem., «vai viņa piedalījās lēmumos, publiskajos avotos nav»), un nav pārkāpuma piedēvējuma. Lūgumu sūta tikai, ja operators to grib.
- [ ] Atradumam sadaļa «## Vienkāršiem vārdiem» (lapā tā ir pirmā; vieta failā nav svarīga, operators 2026-12-27): 3–4 īsas rindkopas (kopā līdz ~120 vārdiem) bez žargona, kas pasaka, ko fakti nozīmē; tikai fakti no paša raksta, bez jauniem avotiem un secinājumiem, kas pārsniedz raksta saturu; rindkopa un saraksta punkts nesākas ar «N. », jo lapā «28. maijā» kļūst par «1. maijā» (operators 2026-10-24). Partiju un iestāžu saīsinājumus skaidro šīs sadaļas pēdējā rindkopa «Saīsinājumi: JV – …»; lapā tā ir aizvērta. `lint_analysis.py` uz `<ol class="post-timeline">` dod prose-block-too-long — zināms viltus signāls (kā dzīvajā Višvanatu rakstā).
- [ ] Atraduma uzbūve (operators 2026-12-27; marķējums `src/render/finding_page.py`, nepilns aptur renderu): katrai stāsta sadaļai aiz virsraksta `<!-- FAKTS: skaitlis | paraksts -->` un viena atbildes rindkopa. **Aizvērtā rindā jābūt visam, bez kā tā maldina:** atruna, kas maina fakta nozīmi, un iesaistītā cilvēka atbilde vai noliegums. Paraksts nosauc, ko skaitlis mēra (nominālvērtība, plāns, līgumcena, aplēse). Skaitli atstāj tukšu, ja tas tikai atkārto virsrakstu. «Īsumā» kastes vairs nav. Laika līnijā 5–6 notikumi ar `tl-key`.
- [ ] Izmaiņas pēc publicēšanas — «## Labojumi un papildinājumi», rinda `- GGGG-MM-DD | veids | teksts`: `labots` tikai tad, ja rakstījām nepareizi vai neprecīzi; `papildināts` = jauna informācija; `saites` = saite, izkārtojums vai norāde uz citu mūsu rakstu. Vienas dienas labojums un papildinājums ir divas rindas.
- [ ] Atraduma OG kartīte: frontmatter `og:` ar 2 zīmogiem (`label` + `note`), `gap` un ≤2 skaitļiem (`value` + `note`) no raksta faktiem; PNG `assets/og/atradumi/<slug>.png` apskatīta ar acīm (paraugs — pilsonību atradums).

## Render + deploy

Kanoniskie nesēji: `scripts/check.sh` + [`.claude/agents/quality-reviewer.md`](../../.claude/agents/quality-reviewer.md)

- [ ] `bash scripts/check.sh` iziet — baseline drifts pēc ingest ir normāla ikdiena (REGEN + commit); īsta render regresija = STOP, ne REGEN
- [ ] Renderēts šauri ar `--only=DOMAIN` skartajai virsmai (pilns render tikai release/baseline)
- [ ] Deploy ar `deploy.sh` (pilns koks; `--no-delete` ir no-op); kurētās lapas (`finanses.html`, `analizes/*`) ir kokā (`_copy_curated`)
- [ ] Deploy preflight visi trīs vārti zaļi (automātiski, `deploy.sh`; [deploy.md](deploy.md) § Preflight vārti): `check_output.py` (ref/sitemap) + `--publish-gate-only` (T15: pārskats vai «Atradums» bez `publish_approvals` rindas, pārskats bez approved=1 attēla vai orfāna lapa = bloķē) + `audit_public_family_names.py` (radinieka vārds profilā = bloķē); `--no-publish-gate` ir apzināta apiešana, ne noklusējums
- [ ] `@quality-reviewer` PASS ir cietie vārti — FAIL gadījumā nekas nepublicējas

## Seedēšana (politiķis / partija / organizācija)

Kanoniskais nesējs: [seeding.md](seeding.md)

- [ ] `name_forms` satur GAN diakritiku, GAN ASCII variantus; celmi pārbaudīti ar acīm (audita skripts ķer tikai trūkstošos ASCII, ne nepareizu celmu)
- [ ] Katra ģenerētā forma ≤4 zīmes atzīmēta pārskatīšanai (T1 — substring kolīziju risks)
- [ ] Dublikātu/pārrakstīšanās pārbaude pret esošajām rindām
- [ ] Partija verificēta pret neatkarīgu avotu, nekad pret kopējā saraksta formulējumu ziņās
- [ ] `x_handle` un `social_accounts.handle` saskaņoti (klusi šķiras)
- [ ] Koalīcija uz `parties.coalition_status`, ne per-politiķa laukiem
- [ ] Pārī `data/rollback_*.sql` komitēts kopā ar seed

## Saeimas sesija

Kanoniskais nesējs: [`.claude/agents/saeima-tracker.md`](../../.claude/agents/saeima-tracker.md)

- [ ] Visi vote-URL paterni noskrāpēti un apvienoti (saraksts: `scripts/p3_backfill_year_urllib.py::_page_vote_urls`; to lieto `ingest_saeima_session.py fetch`)
- [ ] 0 balsojumu pie sēdes ar darba kārtības punktiem = STOP + ziņo, ne "tukša diena"
- [ ] Katrs nesasaistīts deputāts (`unmatched_deputies`) = STOP + ziņo operatoram: jauns deputāts (operators lemj par `/seed-entity` pirms atkārtotas ielādes) vai izsekota politiķa rakstības variants (par `name_forms` lemj operators; aģents formu nepievieno)
- [ ] Katram bill-tipa balsojumam kopsavilkums PIRMS store; pirmais teikums saka, kas mainītos un kam (noteikums: `saeima-tracker.md` 3.B 5. punkts), `votes_summary_readability()` problēmas = 0 ar saucēju
- [ ] Pilnīgums/dedupe pēc `(vote_date, vote_time)`, nekad pēc URL
