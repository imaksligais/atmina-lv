# UI / render konvencijas

Frontend un chrome noteikumi, kas nav acīmredzami no koda. Pārcelts no privātās sesiju atmiņas 2026-07-16 (gaišās tēmas, landing redesign un uzmanības centra darbu mācības). Katrs punkts ir vismaz vienreiz maksājis pārstrādi.

## Tēmas (light/dark)

- **GAIŠAIS = noklusējums** (flip `c634c47`); tumšais = opt-in caur `localStorage['atmina:theme']`. **`:root` apzināti tur DARK vērtības** — light dzīvo `html[data-theme="light"]` blokā, un bootstrap skripts uzliek `data-theme="light"`, ja localStorage ≠ 'dark'. JS-disabled → tumšais fallback (apzināti pieņemts). NElabo `:root` uz light — tas NAV bugs. golden-rules § 3.1 «tumšais pēc noklusējuma» atmina.lv NEattiecas (avīzes/lasīšanas vietne; operators 2026-11-25).
- **Datu-vadītas krāsas tekstā emitē caur CSS custom property** (`--party-color` / `--topic-color`), NEKAD inline `color:HEX` (inline pārspēj stylesheet → light režīmā nevar pārrakstīt). Resting: `color: var(--party-color, var(--text-muted))`. Light patumšināšana: `color-mix(in srgb, var(--party-color) 47%, #1f1b14)` → WCAG AA uz krēma fona pat gaišiem zīmola toņiem.
- **Tēmas-adaptīvi attēli = divi `<img>` + CSS kaskāde** (`img.theme-img-dark`/`img.theme-img-light`, style.css pie `.analysis-feat-media`): noklusējums bez `data-theme` rāda TUMŠO (JS-disabled atkāpe), `html[data-theme="light"]` pārslēdz — momentāni, bez JS. Analīžu kartītēm to ieslēdz `image_light:` frontmatter (`_load_analyses`). Bāzes slēpšanas noteikums ir `html img.theme-img-light` (0,1,2) — ar nolūku PĀRSIT jebkuru `.konteiners img` (0,1,1) neatkarīgi no vietas failā; kaila `.klase` (0,1,0) un pat `img.klase` pirms vēlāka `.brief-hero img` abas reizes izgāzās dzīvajā pārbaudē 2026-07-29. Sedz kartītes (analizes/sintēzes/landing) un rakstu hero (`blog-post.html.j2`, sintēzēm `image_light_src`). Teksta kaveriem (Siliņas, Sprūda sintēzes) dvīņu NAV ar nolūku — LV teksts ģenerētā attēlā ir halucināciju risks.
- **`<meta name="darkreader-lock">` NEDZĒST** (base.html.j2 head): vietnei ir pati sava tumšā tēma, un bez šī taga DarkReader-saimes rīki (t.sk. Brave iOS Night Mode) gaišo tēmu pārkrāso olīvbrūnā puskrāsojumā. Pāris: `meta[name=color-scheme]` ir DINAMISKS (id `meta-color-scheme`, sinhronizē bootstrap + pārslēgs) — statisks `light` tumšajā tēmā aicina auto-dark rīkus tumšot jau tumšu lapu. Sedz `tests/test_base_theme_meta.py`; vēsture CHANGELOG § 2026-07-17.

- **Sarkans teksts = `--accent-highlight-text`, sarkana mala vai pildījums = `--accent-highlight`** (2026-12-24): #B71C1C uz tumšās tēmas ir 2,2–2,9:1. Blāvu tekstu ar saiti iekšā blāvina ar krāsu, ne `opacity` — citādi saite zem peles paliek nesalasāma.
- **`font-size` vienmēr `rem`** (izņēmums: SVG un `.tf` tāfeles), lai burti seko lasītāja iestatījumam. Izkārtojuma robeža lielam tekstam ir `em` (`@media (max-width: 19.9em)`) vai konteinera `rem`; pārbauda ar Chrome `--blink-settings=defaultFontSize=32`.

## Stingrā CSP — nekāda inline JS (invariants)

- **Katrs izpildāms skripts dzīvo `assets/*.js` failā** — dzīvā vietne servē `script-src` BEZ `'unsafe-inline'` (`assets/_headers`, Cloudflare), tāpēc pārlūks KLUSI nogalina katru `<script>` bez `src=` un katru `on*=` atribūtu, arī innerHTML-injicētu. Nekādas kļūdas konsolē pievienošanas brīdī — poga vienkārši nedara neko. Noslēgts ar `tests/test_no_inline_js.py` (templotes + curated + JS virknes).
- **Jaunas lapas JS paterns:** jauns `assets/XXv1.js` (nosaukumu konvencija kā ixv1/ppv1/sav1…) — `_resolve_assets_version()` glob to uzņem cache-bust automātiski; templotē `<script src="{{ assets_prefix }}assets/XXv1.js?v={{ assets_version }}" defer>`. Per-lapas dati → `<script type="application/json" id="…">{{ dati | tojson | safe_json }}</script>` (ne-izpildāms → CSP neskar; `safe_json` ekranē `</`) un `JSON.parse(getElementById(…).textContent)`; sīki skalāri → `data-*` atribūti. Notikumi → `data-*` + deleģēts `addEventListener`, nekad `onclick=`.
- **Ielādes kārtība:** `defer` saglabā secību starp defer skriptiem (chart-atkarīgie aiz `chart.min.js`); ja lapa sauc citu skripta `window.*` TŪLĪT (balsojumi → `bmv1.js`, saites → d3), jaunais fails jālādē SINHRONI tieši aiz atkarības. `theme-init.js` galvā ir bloķējošs AR NOLŪKU (FOUC aizsargs + fontu media-swap uz `link[data-font-async]`) — nepievieno tam defer.
- **Jauns ārējs hosts (skripts/stils/fonts/fetch) = CSP saraksta papildinājums** `assets/_headers` — citādi resurss klusi nolūst TIKAI produkcijā (lokālam priekšskatam galvenes nav). Multi-select meklēšanas filtru visām lapām dod `ms-a11y.js` delegācija (`.multi-select-search`/`.xv1-select-search`) — jaunam widgetam savs `filterOptions` nav jāraksta. Atvēršanu, atlasi, etiķeti un klikšķi ārpusē dod `assets/msv1.js` (`atminaMultiSelect({...})`, ielādē pirms lapas skripta) — savu `setupMultiSelect` nekopē. Vienai izvēlei (grupēšana, secība) — makro `single_select` + `single: true`, nevis `.seg-ctl` blakus izvēlnēm (pretrunas, operators 2026-12-25). Lapas galvene = `pagehead` makro no `templates/_macros.html.j2`, ne roku marķējums. Cilnes = `assets/tabs-v1.js` (`atminaTabs`, profila `pp-tabs` ARIA kontrakts); filtrs, kas nepārslēdz paneļus, nav cilne → `aria-pressed`. Partiju krāsas (`src.coalition.party_color_map`) un spriedžu tipu etiķetes (`TENSION_TYPE_LV`/`TENSION_BADGE`) nāk no viena avota — JS tās saņem JSON blokā, savu kartējumu neraksta. Cilnes (paneļu pārslēgšana lapā) = profila ARIA kontrakts; jaunai joslai tastatūru un `aria-selected`/tabindex dod `assets/tabs-v1.js` (`atminaTabs({...})`, `tests/test_tabs_keyboard.py`); pogas, kas filtrē VIENU sarakstu, nav cilnes — tām `aria-pressed`.

## Uzruna

- **Lasītāju uzrunā ar «tu»** visā vietnē (pārbaudi avotu, raksti, pārlādē lapu; bez «pats/pati» — vārds nedrīkst pieņemt dzimti), nekad ar «Jūs» (operators 2026-11-25). Izņēmums: publicēts saturs, kura labojums prasītu jaunu publicēšanas atļauju (T15).

## Chrome (nav/footer) un kurētās lapas

- **`_CHROME_SPECS` regex prasa `<nav>…</nav>` + VIENU `<script src=…chrome-v1.js…>` tagu** — nepievieno otru skriptu vai markup starp tiem, citādi `_base_chrome_blocks()` met RuntimeError katrā būvē. Jauni nav elementi iet IEKŠĀ `<nav>`, to JS loģika — IEKŠĀ `assets/chrome-v1.js`. Fragmentā drīkst lietot `{{ assets_prefix }}`, `active_page` un `{{ assets_version }}` (kopš stingrās CSP `_rendered_chrome` to padod; citus mainīgos curated pārrenderēšana joprojām nepadod). Curated-mērķa regex idempotenti norij arī novecojušu inline chrome skriptu tieši aiz `</nav>` — vēsture CHANGELOG § 2026-07-23.
- **UI skaņas (cuelume) ir opt-in, noklusēti IZSLĒGTAS** — slēdzis navigācijā, stāvoklis `localStorage['atmina:sound']`; bibliotēka `assets/cuelume/` (cuelume@0.1.2, MIT, vendorēta VERBATIM ar LICENSE — atjaunināšana = visa direktorija nomaiņa, ne rediģēšana) lādējas tikai ar lazy `import()` no `chrome-v1.js`, URL atvasināts caur `document.currentScript` (Jinja prefiksa ceļš beidzās ar inline JS evakuāciju). Jaunas skaņas pievieno esošajā chrome-v1.js delegācijā; hover skaņas neliekam (mobilajā hover neeksistē, desktopā uzbāzīgi). Sedz `tests/test_base_sound.py`.
- **Kurētās lapas (`analizes/*`) deploy izmaiņu sarakstā (wrangler `+`/`~` rindas; agrāk rsync) ir GAIDĪTAS** — `_sync_curated_chrome` katrā renderā iešuj dzīvo nav/footer, tāpēc `output/` kopija apzināti atšķiras no `curated/atmina/`. Tas nav drift.
- **Kurēta analīze `analizes/` apakšmapē = `standalone: true` paterns:** lapa dzīvo `curated/atmina/analizes/<slug>.html` (chrome sync par brīvu; `active_page` no pirmā ceļa segmenta), un indeksa kartīti dod `content/analizes/<slug>.md` ar `standalone: true` frontmatter — `render_analyses()` tad lapu NEģenerē. Slug jāsakrīt abās vietās. Pirmais lietojums + detaļas: [CHANGELOG § 2026-07-29](../CHANGELOG.md#2026-07-29--kurētās-analīzes-standalone-true-paterns--nvo-dotāciju-lapa).
- **Statistika renderē parastajā plūsmā** (kopš 2026-12-19, domēns `statistika`; līdz tam — iesaldēta `curated/`). `finanses.html` tāpat kopš 2026-12-25, domēns `finanses` (KNAB dati).
- **Pozīcija blakus skaitlim nav faktu pārbaude** (2026-12-19, bloks «Ko saka politiķi»): zem grafika, tikai teksts ar datumu, politiķi, partiju un avotu; bez partijas krāsām, bez atzīmēm, secība pēc datuma, un piezīme to pasaka. Atlases kritērijs vienāds visām partijām — `src/csp/positions.py`.

- **Kājene** (`base.html.j2`, 2026-12-27): zīmols, saites un ikonas vienā rindā, zem tām viens teikums ar aicinājumu ziņot par kļūdu. Virsrakstu bez saites («Metodoloģija») un otru teikumu par MI neliek. Telefonā viss sākas no kreisās malas.

## Balsojumi (saraksts)

- **Saraksta vienība ir jautājums (dokuments vienā sēdē), ne balsojums** (2026-12-24). Rindu pārstāv lēmuma balsojums, pārējie ir zem tā (T14); lomu dod `votes_matrix.py::vote_kind` pēc motīva. Sadaļas ir pēc iznākuma, un katrā vispirms stāv balsojumi ar lielāko mazākuma pusi — skaitlis, ne «svarīgums». Rindas virsraksts ir kopsavilkuma pirmais teikums, ja tas apraksta tieši šo balsojumu (`headline_length`), citādi likuma nosaukums. Sēde pāri pusnaktij ir viena (`sitting_dates`).
- **Rindas zīmē TIKAI klients** (`assets/bmv1.js::balsojumiArchiveRender` no kompaktā JSON, kopš 2026-07-17); saturu un vecākas sēdes uzbūvē atverot. SSR rindas veidnē neatjaunot. Sākums lasa recent šķembu, pilno arhīvu — tikai filtri un «Vecākas sēdes» aiz tās (`opts.wantFull`).
- **«Dalījās»** = frakcijā ar 3+ nodotām balsīm vienādi balsoja mazāk nekā 80 % (`factionIsSplit`; «nebalsoja» neskaita kopš 2026-12-24). **«Citādi nekā pārējie frakcijā»** = tas pats noteikums, kas profila skaitlim (`faction_alignment_data`); abi jāmaina kopā.
- **Balsojumu lapai JS un HTML iet kopā:** šaurs renders kopē visus `assets/`, tāpēc pēc `bmv1.js`/`blv1.js`/veidnes maiņas renderē arī domēnu `balsojumi`, citādi vecā lapa saņem jauno JS un salūzt.
- **"Deputātu klātbūtnes reģistrācija" ir izslēgta render līmenī** (`_fetch_votes` prefiksa filtrs; DB rindas paliek — T8 auditi neskarti). Jauni balsojumu patērētāji, kas iet garām `_fetch_votes` (tiešs SQL), reģistrācijas notikumus izslēdz paši ar to pašu prefiksa formu — nekad `%reģistrācij%`.
- **Dziļo linku kontrakts (kopš 2026-10-16, Matrica izņemta):** `balsojumi.html#vote-<id>` — ja mērķis ir pirmajā renderā (arī citas rindas iekšienē), filtri nemainās un rinda atveras; citādi saraksts atver visu balsojuma sēdi (`?menesis=…&sede=…`, sēdes sākuma datums; otrs datums strādā kā `data-alias`). Pilnais arhīvs tiek ielādēts tikai, ja datums ir tikai tajā. «Balsojums nav atrasts arhīvā.» ≠ «neizdevās ielādēt». Ģeneratori: `likumprojekts.html.j2`, `index.html.j2`, `enrich.py`, `sav1.js`. Tests `tests/test_balsojumi_vote_deeplink.py`; mainot — atkārto saišu auditu (plāns `docs/superpowers/plans/archive/2026-10-16-matrica-iznemsana.md` Task 1 Step 6).
- **Deputāta frakcija rindā = frakcija PIE BALSOJUMA** (JSON `politicians[].fr`, `bmv1.js::factionAt`; T6), ne `f` (jaunākā). Profila saite tikai ar `pp` (tas pats predikāts kā `_fetch_politicians`, `PUBLIC_PROFILE_WHERE`). Pusloka sēdvieta → viens kopīgs `#seat-pop` lodziņš (pele: uzbraucot, klikšķis = profils; pieskāriens: lodziņš, nenavigē). Tests `tests/test_balsojumi_seats.py`.

## Personas lapa un profilu kartītes

- **"alfabēts" sort = UZVĀRDS.** Rindai jānes `data-sort-name` no `_persona_sort_name(name, category)` (personas flip uz "Uzvārds Vārds"; Mediji/Iestādes/Citi paliek pilni) — `pnv1.js` kārto un tie-breako pēc `sortName`, nekad pēc `data-name` (tas ir "Vārds Uzvārds", meklēšanas haystackam). Jaunai kategorijai pārbaudi, kurā pusē `_PERSON_CATEGORIES` tai jābūt.
- **Profilu saraksts = rinda uz cilvēku** (`personas.html`, 2026-12-25). Telefonā rindā ir viens skaitlis (tas, pēc kura kārto) un viens mērķis — profils; datorā skaitļi ir saites uz filtrētiem sarakstiem. Nulle ir teksts, ne saite; `Balsojumi` ne-deputātam ir «–», nevis maldinošs «0». Kārtošanas noklusējums ir pozīciju skaits: renderis (`_fetch_personas`), `data-sort` un `pnv1.js::DEFAULTS` jāmaina kopā.
- **«Partijas statuss» ir par partiju, ne cilvēku** (koalīcija pēc `parties.coalition_status` arī tiem, kas nav Saeimā); filtrs «Ievēlētie un aizstājēji» ietver ministru aizstājējus.
- **Aktivitātes datums kartītēs = `last_activity.display`** no `_get_last_activity()` (gada-apzinīgs: "07-25" šogad, "2025-11-03" vecākiem gadiem). Jaunās veidnēs nekad `date[5:]` — bez gada vecs ieraksts izlasās kā nesens.
- **Profila cilņu joslas `profile-stat-value` tikai REĀLIEM skaitļiem** (pozīcijas, balsojumi, pretrunas, saites). "Pārskats" cilnei value-span NAV — `parskats_data|length` ir bloku skaits (1–4), ne saturs, un lasījās kā viltus metrika. Bez-skaitļa cilnes augstumu tur `.profile-stat { justify-content:center }`.
- **Filtru/kārtošanas pogām `aria-pressed` vienmēr kopā ar aktīvo klasi** — veidnē sākumstāvoklis, JS vienā vietā (`setActive()` pzv1); jauns pārslēgšanas punkts bez tā atstāj ekrāna lasītājam novecojušu stāvokli (`tests/test_toggle_aria_pressed.py`).

## Partijas lapa (2026-12-28)

- **Galvenais objekts ir vietas Saeimas puslokā** (`_seat_arcs()`, tā pati ģeometrija un secība kā `saeima.html`). Skaitlis ir vēlēšanu rezultāts («ievēlēti no 100»), ne šodienas frakcija. Partijai bez vietām pusloka nav.
- **Politiķu rindas ir `.pnv1-row` no Profiliem**, dati no `_fetch_personas()`. Pozīcijām, solījumiem un spriedzēm viena rinda `.pty-row`: šaura kolonna | teksts, bez kastēm.
- **Cilnes skaitlis = kopskaits**; saraksts rāda jaunākos, beigās saite uz filtrētu pilno sarakstu. Finanšu cilnē summas nav: tā telefona pogā neietilpst.

## Spriedžu lapa (2027-01-01)

- **Galvenais objekts ir partiju tabula** (`tensions._party_matrix()`): rindā runātāja partija, kolonnā otra puse, septiņas lielākās un «Bezp.», «Nav» (partija nav norādīta), «Citas». Skaita visu, kas nav atbalsts; tabulas summa = visi ieraksti bez atbalstiem, mazās partijas nosauktas zem tabulas.
- **Šūnas skaitlis = atvērtais saraksts:** klikšķis notīra izvēlnes un rāda tieši tik ierakstu; `data-cell` uz pogas un rindas raksta Python, JS neko nepārrēķina. Adrese: `?type=`, `?party=`, `?person=` (uz tām saista citas lapas) un `?cell=AS>JV`; nezināmu vērtību ignorē.
- Visi ieraksti ir HTML, pa mēnešiem (`.lpv1-month`), jaunākais atvērts. Telefonā tabula ritinās pati; lipīgajai pirmajai kolonnai vajag savu fonu arī kājenē.
- Lapa paliek atsevišķa: `saites.html` rāda tikai jaunāko ierakstu pārī. Ar ekrānlasītāju nav pārbaudīta.

## Prozas tabulas (pārskati, sintēzes) — `.post-content table`

- **Kartītes telefonā ir apzināts izņēmums** no golden-rules `tehnika.md` «nepārvērt tabulas kartītēs» (operators 2026-11-25): tas attiecas tikai uz prozas tabulām; skaitliskās tabulas (`valdiba`, `saites`, `vieta`) paliek tabulas.

**Tās nav datu tabulas, tās ir rindkopas režģī**, un abos galos tas sāp citādi. Mērījums 2026-09-08, 7. septembra pārskats, 12 tabulas:

| Ekrāns | Platākā tabula | Konteiners | Pāri malai |
|---|---|---|---|
| 1440 px | 6 705 px | 900 px | 11 no 12 |
| 390 px | 3 980 px | 358 px | 12 no 12 |

Uz datora bija SLIKTĀK: `.table-scroll > table { min-width: max-content }` nozīmē «neviens teikums nelūzt», un platā ekrānā pārlūks kolonnai atdod visu dabisko platumu. Lasītāja sūdzība (X, 2026-09-08) nāca no telefona, bet cēlonis bija kopīgs.

**Kas tagad ir spēkā:**

- **`min-width: max-content` NEATTIECAS uz `.post-content`.** Skaitliskām tabulām (balsojumu matrica, `.tbl` kurētajās analīzēs) tas paliek pareizs — tur kolonna nedrīkst lūzt. Prozas tabulās to atceļ, un `auto` izkārtojums sašaurina platāko kolonnu pats.
- **Trim šaurajām kolonnām ir platuma grīda** (1., 2. un pēdējā; kopā ~23rem). Bez tās `auto` izkārtojums prozas kolonnai atdod visu un pārējās nomērdē — pirmajā mēģinājumā «Avots» sanāca `ls / m.l / v`, viens burts rindā.
- **`overflow-wrap: break-word`, NEKAD `anywhere`.** `anywhere` lauž vārdus pa burtiem arī tad, kad tas nav vajadzīgs; `break-word` lauž tikai vārdu, kas pats ir garāks par rindu.
- **Tabula atvērtā rindā (`.fp-in`) telefonā ir īss ieraksts, ne kartīte** (2026-12-27): bez rāmja, etiķete un vērtība vienā rindiņā, kolonna «#» paslēpta.
- **≤768 px tabula vairs nav tabula.** Rindas kļūst par kartītēm: 1. šūna = virsraksts, `Partija` = apakšvirsraksts bez etiķetes, `Pozīcija`/`Apraksts` bez etiķetes (šūna JAU ir kartītes teksts), pārējām etiķete virs satura. `Avots` paliek ar etiķeti — operatora lēmums 2026-09-08, kartītē tas nav traucēklis.

**Etiķetes nāk no servera, ne no JS.** `src/render/_common/filters.py::_label_table_cells()` (izcelta no `blog.py` 2026-09-23, lai sedz arī sintēzes) pieliek katrai `<td>` tās kolonnas nosaukumu kā `data-label`; CSS to lasa ar `attr()`. Pārskatos to sauc `_brief_markdown_to_html`, sintēzēs `_enhance_synthesis_html` — tikai uz AUTORU markdown tabulām, pirms vidžetu injekcijas: `syn-*` vidžetu tabulas etiķetes neiegūst (tās jau ir kartītes ar savu struktūru). Stingrā CSP inline skriptus nogalina, un ārējs skripts nozīmētu salauztu lapu, ja tas neielādējas. **Fail-safe:** ja rindas šūnu skaits nesakrīt ar galvenes kolonnu skaitu, tā tabula paliek pilnīgi neaiztikta — nepareizi piešķirta etiķete ir sliktāka par neviena, un klusa šūnas pazušana vēl sliktāka.

**Palaga sadalīšana.** `_segment_prose_cell()` garu šūnu dala pēc semikoliem, kas nav pēdiņās vai iekavās, un katru gabalu ietin `<span class="cell-seg">`. Uz datora tie ir `inline` (tabula izskatās tāpat kā līdz šim), telefonā — bloki. Konservatīvi ar nolūku: dala tikai ≥170 zīmju šūnas, tikai ja sanāk ≥2 gabali pa ≥40 zīmēm, un **nekad šūnu ar bērnu tagiem** — šūna ar saiti vai treknrakstu paliek neaiztikta. Mērījums 2026-09-08: 41 no 83 garajām šūnām sadalījās, 0 sadūrās ar saitēm.

**Ko šis NEsedz.** Kurētās analīžu lapas (`curated/atmina/analizes/`) lieto savu `.tbl` ar `min-width: 560px` inline lapā — tā ir salīdzināma skaitliska tabula, kur rindu stiepšana vienu zem otras atņemtu jēgu. 348 px ekrānā tā ritinās ~1,6 ekrānus; tas ir apzināti, ne aizmirsts.

**Pārbaude pēc jebkuras izmaiņas šajās kārtulās** — nosauc SAUCĒJU, ne tikai «izskatās labi»: cik tabulu, cik pāri malai, platākā pret konteineru, un **cik šūnu pret cik etiķetēm** (kartīšu izkārtojumā klusi var pazust vesela kolonna).

## Dienas pārskata lapa (2026-12-24)

- **Ķermeni saliek `src/render/daily_brief.py` no gatavā HTML; glabātais teksts un publicēšanas hešs nemainās.** Galvenā ziņa → balsojums vai attēls → pārējās ziņas → pretrunas → «Visvairāk runāja» → «Kas par ko runāja» → no kā tapis un «Lasi tālāk»; ziņas un tēmas ir `details.brief-row`. Neatpazīta sadaļa vai vecs «Galvenais» formāts paliek, kā rakstīts. Mainot moduli, salīdzini visu pārskatu vārdus un saites pirms un pēc: 2026-12-24 — 261 pārskats, 0 pazudušu saišu.
- **Pozīciju tabulas šajā lapā nav tabulas:** `_positions` un `_people_html` tās grupē pa cilvēkiem (seja, vārds, partija, visas viņa pozīcijas). Zemāk aprakstītās «Prozas tabulas» attiecas uz nedēļas pārskatiem, un sintēzēm.
- **Balsojuma attēls** = marķieris `<!-- BALSOJUMS: id | teikums -->` (raksta `@brief-writer`, 26. punkts) vai vienīgais saturiskais balsojums, ko citē galvenā ziņa. Vieta bez ieraksta pieder frakcijai tikai tad, ja tās dienas ieraksti dod tieši 100 deputātus. Paraksts stāv virs pusloka, jo balsojums var būt par pretējo virsrakstam (23.12.). Nederīgu marķieri renderis nosauc stderr rindā «[blog] balsojuma attēli».
- **Atkārtotas avota saites** (`collapse_repeated_sources`, arī nedēļas pārskatos): secīgi teikumi no viena raksta → viena saite aiz pēdējā.

- **Datorā (2026-12-25, operators izvēlējās B):** attēla dienā «Vēl šajā dienā» iet pilnā platumā zem teksta un attēla; balsojuma dienā paliek kreisajā kolonnā, jo tabula ir garāka par tekstu. «Visvairāk runāja» zem attēla neliek: tas ir pozīciju skaits, ne svarīgums.
- **Aizvērta rinda pasaka saturu** (operators 2026-12-27): tēmai sejas un uzvārdi, «Pārējām tēmām» tēmu nosaukumi, fonam bez pozīcijām tā virsraksts. Rindas kārto pēc pozīciju skaita. Cik cilvēku redzams, nosaka platums (`.br-m1`–`.br-m4`), robežas ir `em`.
- **«Plašāk» vairs nav noklusējums:** fons (`_merge_notes`) un spriedzes (`_merge_tensions`) ir savā tēmā, koalīcija un opozīcija ir saraksta pēdējā rinda. Spriedze ar to pašu runātāju un avotu kā pozīcija kļūst par «→ vārds», jo apraksts to pašu izteikumu atkārtotu; pārējās paliek ar aprakstu. «Plašāk» paliek tikai tam, ko tēmai nevar piesaistīt (vecie formāti). 2026-12-27: 264 pārskati, 11 356 pozīcijas pirms un pēc, no 888 spriedzēm 129 ar aprakstu.
- **«Visvairāk runāja»:** datorā viena rinda ar sejām, bez tēmām (tās ir tieši zemāk). Starp ziņu sarakstu un atbalsta rindu ir viena līnija.
- **Pārskatu saraksts `analizes.html` (`.daily-row`):** datums mazs virs virsraksta; telefonā bez apraksta. Atvērti jaunākie mēneši, līdz redzami vismaz 14 pārskati (`_post_months`), pārējie — `details.daily-month`.

## Nedēļas pārskata lapa (2026-12-26)

Veidne `_weekly_page.html.j2`, uzbūve `src/render/weekly_brief.py`, teksta forma `src/weekly_page.py`. Dienas pārskata izskats un komponentes; savs ir tikai `.wk-*` CSS.

- **Viens objekts pie galvenā stāsta** (pretrunas kartīte, puslokis vai skaitļu grafiks) vai neviens; izvēlas rakstītājs ar marķieri. Rindā drīkst būt puslokis.
- **Vāka paneļi ir stāstu durvis** (operators 2026-12-27: «Ok, bet telefonā vajag visu apakšu uzlabot»). Atvērtā stāsta teksts stāv blakus savam panelim un nosaka attēlu augstumu, pārējie paneļi ir šauras malas ar stāsta virsrakstu (`assets/wkv1.js`, `.wk-book`). Telefonā paneļi ir rindas ar sīkattēlu, galvenais vienmēr atvērts. Objekts zem visiem pilnā platumā.
- **Blakus mainīga garuma tekstam drīkst stāvēt tikai kaut kas elastīgs** (attēls ar `object-fit`), ne otra teksta sleja: divas līdzsvarotas slejas atšķiras līdz trim rindām, un operators arī 90 px sauc par caurumu. Atvērtās rindās slejas ir bez atstarpēm starp rindkopām (≤ 1 rinda); «Īsumā» un «Ko gaidīt» platumu attiecību rēķina `_split()`.
- **Paneļu piesaiste stāstiem ir pārskata tekstā** («Paneļi» blokā «Vizuālais brief»), robežas atrod `src/image_variants.py::panel_boxes`. Ja paneļu skaits nesakrīt vai lauka nav, lapa rāda veselu vāku blakus stāstam: nepareizs attēls pie stāsta ir sliktāks.
- **«Nedēļa punktos»:** viens punkts = viena pozīcija, krāsā nedēļas lielākā tēma no `WEEKLY_STATS`. Skaits nav svarīgums: bez vārdiem «aktīvākie» un «svarīgākie». Telefonā viena diagramma un zem tās dienu saraksts, cilvēki tabulā.
- **Attēla krēmīgajam fonam ir viegls tonis** (`.wk-pic::after`): lapas krāsā mala nav redzama un izskatās pēc tukšuma.
- Skaitļu grafika joslas ir vienā krāsā: zaļš un sarkans būtu vērtējums.
- **Lapā nav:** skaitļu kastīšu, koalīcijas un opozīcijas joslas, krāsainu izmaiņu.
- **Bultas ved uz blakus nedēļām.** Pārskati līdz 19.–25.10.2026. paliek vecajā veidnē `_weekly_body.html.j2`: tekstā nav, no kā noteikt galveno stāstu, objektu un datumus, un tie apstiprināti tādi.

## Raksta galva: analīzes, atradumi, sintēzes (2026-12-26, operators)

- **Virsraksts, īss ievads un vāks vienā blokā** (`blog-post.html.j2`, `src/render/article_cover.py`): agrāk 100vw vāks aizņēma visu pirmo ekrānu. Frontmatter `lead` ≤ 200 zīmes (bez tā rāda `description`).
- **`cover.layout`:** `fill` (noklusējums; zīmējums vai foto tikpat augsts kā teksts blakus, malas drīkst apgriezt), `side` (datu grafiks blakus), `wide` (plats datu grafiks zem ievada). Datu grafiku nesamazina, lai to pēc tam atvērtu ar klikšķi: galvenais jāredz uzreiz.
- **Datu vāks lapā ir bez sava logo un virsraksta:** `cover.crop` un `cover.crop_mob` = `[x1, y1, x2, y2]` vāka PNG un `-mob.png` pikseļos; pilnais vāks paliek kartītēm un sociālajiem tīkliem. Ja izgriežot pazūd atruna, to ieliek `cover.note`. Pēc vāka pārzīmēšanas izgriezumu pārbauda no jauna.
- Tēmu pārim `crop` griež tikai tumšo attēlu (drukas rāmis). `cover.image` = cits fails, ja vākā iezīmēts teksts nav izgriežams.
- **Tēmas maiņa neko nenobīda** (operators 2026-12-27): tumšajā tēmā gaišā mala ap datu vāku ir 8 px ēna, ne `padding`; tēmu pāra attēliem ir viens formāts 16:9. Tests: `test_theme_switch_does_not_move_the_article_head`.
- Teksta sleja 760 px, tabulas un attēli satura platumā.

## «Atraduma» lapa rindās (2026-12-27, operators)

- **Lasītājs izvēlas dziļumu:** kopsavilkums un galvenā atruna → katra sadaļa kā aizvērta rinda (skaitlis, virsraksts, atbilde, minūtes) → sadaļas teksts → «Sīkāk un avoti». Rindas pašas ir satura rādītājs, tāpēc «Saturs» un «Īsumā» šajās lapās nav. Ķermeni saliek `src/render/finding_page.py`, izskats `.fp-*` un `.fu-*`.
- **`<h2>` stāv tieši `<summary>` iekšā, saites — nekad:** rindas avoti ir pirmā rinda aiz atvēršanas. Virsraksta enkuru nemaina; ja sadaļu dala, vecais enkurs paliek kā `<span id>`.
- **Paslēptajam jābūt atrodamam:** `details` vai `hidden="until-found"`, nekad `display:none`, citādi Ctrl+F un druka to neredz. Bez JS viss ir pieejams.
- **Saiti uz jebko aizvērtā `details` iekšpusē atver `chrome-v1.js`** visā vietnē.
- **«Labojumi un papildinājumi» trīs grupās;** labojumi vienmēr vaļā. Galvas saite «Labots un papildināts …» rāda pēdējo satura izmaiņu, ne saišu remontu. `#labojumi` paliek.
- Grafikam rakstā nav sava logo un virsraksta; telefonam atsevišķs `-mob.png`.
- Tests: `tests/test_finding_page.py`.

## Sākumlapa un profils telefonā (2026-12-24)

- **Sākumlapai nav savas augšējās līnijas** (operators 2026-12-27, «dubultsvītra»): zem galvenes jau ir līnija, un no tās pil «Izlej laimi».
- **Katrs skaitlis vienreiz:** josla «Šonedēļ» un aktīvāko politiķu diagramma izņemta (tās atkārtoja augšu un «Līderu joslu»); jaunākais nedēļas pārskats ir ceturtā kartīte (`dashboard.recent_briefs`). Virs sadaļu virsrakstiem nav otra uzraksta.
- **Sarakstiem vienāda rinda:** līderi, «Tēmas 14 dienās» un balsojumi bez kastēm, sānu svītrām un krāsainām birkām. Telefonā līderi viens zem otra pa trim, balsojumam zem nosaukuma rezultāts un balsis.

- **Pusloks sākumlapā vienmēr ar parakstu** (`brief_vote_seats`): skaitlis blakus virsrakstam citādi lasās kā balsojums par pašu ziņu, kaut Saeima balsoja par ko citu.
- **Hero pretrunas kopsavilkumu slēpj tikai tad, ja tas burtiski satur abus citātus un ir virsraksts** (`summary_repeats_quotes`); citādi paliek T1 noteikums (pilns kopsavilkums pirms citātiem). Konteksts paliek vienmēr.
- **Profila laika rindā pozīcijas virsraksts ir tēma**, ne vārds «Pozīcija»; bloka «Pēdējā aktivitāte» vairs nav, jo tas atkārtoja pirmo rindu.
- **Profilam ir viens režģis** (2026-12-24): `--pp-split` un `--pp-gutter` uz `.pp`; galvenes biogrāfija, skaitļu joslas trešā kolonna un Pārskata labā puse sākas uz vienas līnijas. Virsraksta fonts sarūk pēc garākā vārda (`--name-ch`), tāpēc vārds nelūst. Sargā `tests/test_profile_hero.py`. Profila tabulām malējās šūnas ir bez ārējās atkāpes, lai teksts turas uz tās pašas malas (`tests/test_ui_tables_one_look.py`); pārējā vietnē tabulas nav mainītas.
- **Cilne «Saites»: viena rinda = viens cilvēks**, kārtība pēc jaunākā izteikuma, ne skaita. Zīmes forma un krāsa nosauc veidu; kolonna — kurš runā. Izteikumam zem cita cilvēka vārda vienmēr ir runātāja vārds (`lead_by`), citādi tas izskatās pēc viņa teiktā. Cilnes skaitlis = cilvēki. Rindas `id="saites-<pid>"` ir mērķis no `saites.html`.
- **X ieraksti un ziņas profilā izskatās kā laika līnija** (datums | teksts), ne bēšas kartītes.

## «Par mums» un «Kontakti» (2026-12-27)

- **Viens režģis abām lapām** (`.pg-*` failā `style.css`): divas vienādas slejas, starp sadaļām viena līnija, bez kastēm un ikonām. Galvenes labajā pusē stāv saturs («Kas mēs esam», adrese ar pogu), nevis tukšums.
- **«Kontakti» sākas ar kļūdas ziņošanu**, jo uz turieni ved kājene: virsraksts, adrese un poga ar iesāktu vēstuli (`mailto:` ar tematu un divām rindām) ir pirmajā ekrānā. Pārējais ir viens saraksts: kas, kurp ved, kāpēc.
- **Teksta slejas beidzas vienā līnijā** (`.pg-two`, `align-items: last baseline`). Dalījuma vieta ir teikuma sākums veidnē, ne automātiskas slejas (tās pārlauž teikumu). Mainot tekstu, pārbaudi 1280 px, vai slejas ir līdzīgā garumā.
- **«Sīkāk» rindai ir īss paskaidrojums** (`.pg-hint`), kas aizvērtai rindai pasaka saturu; atverot atbilde stājas tā vietā.
- Tests: `test_contact_page_starts_with_error_report_and_about_columns_end_together`.

## Kartītes un saraksti

- **Jauns satura veids izmanto esošās sākumlapas virsmas** (operators 2026-04-22, nedēļas pārskata lēmums): aptaujas, izpētes, dziļās analīzes atšķir ar `type_label` / kickeru esošā režģī; jaunu slotu vai hero pievieno tikai ar operatora piekrišanu — vispirms pajautā. Nedēļas pārskata gadījums: `.claude/agents/weekly-brief-writer.md` § Izvietojums mājaslapā.
- **Pirmajam blokam zem `.section-head` nav savas augšējās līnijas** (operators 2026-12-26: «kāpēc tur ir dubultsvītra»): virsrakstam līnija jau ir. Kopīgajai `summary::after` bultiņai ir `margin-inline-start: auto`; ja rindā jau ir vērtība ar `margin-left: auto`, bultiņai to noņem, citādi vērtība paliek rindas vidū.
- **Bez bēšas kastes kastē** (operators 2026-10-21/23: «izskatās lēti»). Saraksta vienums = plakana rinda ar 3 px krāsainu `border-inline-start` + 1 px apakšlīniju (paraugs `.saites-pair-row`, `.prv2-detail-related`); kartīte = viena virsma (`--paper`), daļas atdala līnijas, ne fona toņi (paraugs `.prv2-card`). Dalīšanās = `share_buttons` makro, ne sava poga.
- **Sākumlapas galva = avīzes galva** (operators 2026-10-23): bez kastes, spīduma un punktu fona — matlīnijas, serif virsraksti, skaitļi kā kolonnas (`subgrid`); statiska taksonomija (tips, datums) ir teksts, pilulas tikai interaktīviem elementiem (meklētājs, ieejas saites).

## Gada lapa (`gads.html.j2`)
- Datorā viss stāv uz 12 kolonnām līdz navigācijas malām: daļas pa trim (1, 5, 9), balsojumi pa diviem, frakcijas pa astoņām. Šaura kreisā sleja ar tukšu vietu zem virsraksta ir noraidīta (operators 28.12.2026.).
- Zālē viens punkts ir viens deputāts: kas ir abās Saeimās, pārslēdzot aizslīd, pirmajā skatā `gdv1.js` pārslēdz īsto slēdzi no 14. uz 15. (paraksts un vārdi nedrīkst atšķirties no redzamā). Pieskāriens (`assets/gdv1.js`) ņem tuvāko punktu un rāda, kas tas ir; frakcijas rinda izgaismo tās vietas un, ja vajag, pārslēdz Saeimu. Bez JS punkts ved uz profilu, frakcija uz partijas lapu.
- 14. un 15. Saeimu pārslēdz CSS (`:has(:checked)`); lielie skaitļi frakcijām pārslēdzas līdzi. Paraksts ir sastāva datums, ne «pirms vēlēšanām».
- Secība: Saeima, valdības, «Toreiz un tagad», mēneši, divi cieši balsojumi, skaitļi. Kas no ziņas iznāca, ir `.gd-after` zem tās, klusāks par pašu ziņu un ar savu avotu.
- Robeža starp telefonu un datoru ir `em`: ar palielinātu tekstu paliek viena sleja.

## Tēmu ikonas

- **Ikona tikai lielajās virsmās** (tēmu direktorija, tēmas lapas virsraksts) ar makro `topic_icon(icon, prefix)`; birkās, filtros un meklēšanā ikonu nav. Krāsu dod vecāka `--topic-color`.
- **Tēmu kartītei (`.tema-card`) nav 3 px sānu svītras** (operators 2026-11-25) — krāsu nes ikonas kvadrātiņš; izņēmums no § Kartītes un saraksti.
- **Pretrunu kartītēm (`.prv2-row`, `.prv2-related-card`) nav krāsainas sānu svītras** (operators 2026-11-28) — veidu pasaka birka «Neliela novirze» u. c.; citāta mala neitrāla.
- **Krāsu ikonai jauc `in srgb`, ne `in oklch`**: WebKit (iPhone) `in oklch` toni griež caur fona krāsu, un violetā tēma iznāk persiku krāsā (Playwright WebKit, 2026-11-23). Esošās tēmu birkas tumšajā tēmā vēl jauc `in oklch` — nav pārbaudītas.
- **Jauna ikona:** nosaukums `TOPIC_ICONS`, tad `scripts/build_topic_sprite.py <lucide-static/icons>`; licence `assets/topics-LICENSE.txt`.

## Teikuma reģistrs

- **Etiķetes, pogas, cilnes un navigācija teikuma reģistrā** (2026-11-28, dizaina likums §5.1): nekāda `text-transform: uppercase` un platu `letter-spacing` nevienā publiskajā avotā (`tests/test_sentence_case.py`); etiķetes svars ≤600. Teksts veidnē raksta lielo sākumburtu pats («Kārtot», «Datums ↓»); vienība aiz skaitļa paliek ar mazo («1 032 poz.», «100 deputāti»). Saīsinājumi (JV, NA, PRO) — lielie burti pašā tekstā.

## Skaitļi

- **Katrs skaitītājs, kas var pārsniegt 999, iet caur formatētāju** (2026-11-23): veidnē `{{ n|lv_number }}` («26 682», nedalāma atstarpe), Python kodā `_lv_number()`, JS — `window.atminaFmtN` (`assets/sgv1.js`). Skaitļa un lietvārda saskaņa JS — `window.atminaLvPlural(n, "pozīcija", "pozīcijas")` (tas pats fails; veidnē `lv_plural`). `toLocaleString('lv-LV')` četrciparu skaitli NEgrupē («7956») — to nelieto. Identifikatori (reģistrācijas numurs, likumprojekta numurs) nav skaitītāji un paliek kā ir.
- **Jaunu filtru reģistrē tikai `_make_env()`** (`src/render/_orchestrator.py`): testi vidi ņem no turienes (kopš 2026-11-23, `3cf5e74a6`), savus aizstājējus liek pēc tam. Testā nebūvē `Environment(loader=FileSystemLoader(...))` ar roku — tāda vide krīt ar `No filter named …`, tiklīdz veidne dabū jaunu filtru.
- Pārbaude pārlūkā, ne ar grep: `.scratch/rsf-2026-11-23/measure.py` metode — redzamā teksta mezgli ar ≥4 cipariem pēc kārtas, izņemot gadus un citētu avota tekstu; nosauc, cik lapu pārbaudītas.

- **Datu grafiks ritinot nemainās** (operators 2026-12-28: «skrollojot zemāk tie charti mainās, liekas jocīgi»): josla uzreiz rāda īsto vērtību, bez `animation-timeline: view()` un izaugšanas.
- **Partijas cilne «Finanses»** (2026-12-28): rindas ar līnijām (`.party-fin`), ne kastes; skaitļus dod `finanses.party_donations()`.

## Layout slazdi

- **`.hero-top` mobilajā kļūst `flex-direction:column`** → bērna `flex-basis:320px` kļūst par AUGSTUMU (320px tukšums). Jauniem `.hero-top` bērniem mobilajā vajag `flex:0 0 auto` (tas pats paterns kā `.hero-search`).
- **`.prv2-card` der TIKAI grid-2/pusplatumam** — pilnā 1fr kolonnā (~350px+) persona-galva pārklājas ar sev-badge. Pilna platuma rindai: banneris `grid-column: 1/-1` + sloti zem tā.
- **CSS specifika koplietotos blokos:** `.prv2-summary p` (0,1,1) uzvar jaunu vienas klases selektoru — krāsu/stila overrides koplietotiem blokiem raksta `parent p.class` formā.
- Kanoniskā breakpoint skala 600/768/900 dokumentēta pie `:root` (`assets/style.css`); vēsturiskos 480/560/640/700 migrē tikai pieskaroties komponentei.
- **Ievadlauku `font-size` skārienierīcēs neietekmē** — `@media (pointer: coarse)` tur visus `input/select/textarea` `max(16px, 1rem)` ar `!important` (mazāk = iOS pietuvina lapu un neatgriež). Sīkāks teksts lauka klasē strādā tikai datorā; ar `user-scalable=no` šo NElabo.

## Verifikācijas (Playwright) slazdi

- **Pēc viewport resize Chart.js canvas dod STALE scrollWidth** (rāda viltus horizontālo pārplūdi) — horizontālā scroll pārbaudi dari ar SVAIGU lapas ielādi, ne resize. (Atkārtojies 07-04 un 07-07.)
- **Full-page screenshot + sticky nav = josla "iesprūst" lapas vidū** (scroll-šuves artefakts) — nav lapas defekts, nejaukt ar bugu.
