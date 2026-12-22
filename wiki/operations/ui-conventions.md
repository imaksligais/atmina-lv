# UI / render konvencijas

Frontend un chrome noteikumi, kas nav acīmredzami no koda. Pārcelts no privātās sesiju atmiņas 2026-07-16 (gaišās tēmas, landing redesign un uzmanības centra darbu mācības). Katrs punkts ir vismaz vienreiz maksājis pārstrādi.

## Tēmas (light/dark)

- **GAIŠAIS = noklusējums** (flip `c634c47`); tumšais = opt-in caur `localStorage['atmina:theme']`. **`:root` apzināti tur DARK vērtības** — light dzīvo `html[data-theme="light"]` blokā, un bootstrap skripts uzliek `data-theme="light"`, ja localStorage ≠ 'dark'. JS-disabled → tumšais fallback (apzināti pieņemts). NElabo `:root` uz light — tas NAV bugs. golden-rules § 3.1 «tumšais pēc noklusējuma» atmina.lv NEattiecas (avīzes/lasīšanas vietne; operators 2026-11-25).
- **Datu-vadītas krāsas tekstā emitē caur CSS custom property** (`--party-color` / `--topic-color`), NEKAD inline `color:HEX` (inline pārspēj stylesheet → light režīmā nevar pārrakstīt). Resting: `color: var(--party-color, var(--text-muted))`. Light patumšināšana: `color-mix(in srgb, var(--party-color) 47%, #1f1b14)` → WCAG AA uz krēma fona pat gaišiem zīmola toņiem.
- **Tēmas-adaptīvi attēli = divi `<img>` + CSS kaskāde** (`img.theme-img-dark`/`img.theme-img-light`, style.css pie `.analysis-feat-media`): noklusējums bez `data-theme` rāda TUMŠO (JS-disabled atkāpe), `html[data-theme="light"]` pārslēdz — momentāni, bez JS. Analīžu kartītēm to ieslēdz `image_light:` frontmatter (`_load_analyses`). Bāzes slēpšanas noteikums ir `html img.theme-img-light` (0,1,2) — ar nolūku PĀRSIT jebkuru `.konteiners img` (0,1,1) neatkarīgi no vietas failā; kaila `.klase` (0,1,0) un pat `img.klase` pirms vēlāka `.brief-hero img` abas reizes izgāzās dzīvajā pārbaudē 2026-07-29. Sedz kartītes (analizes/sintēzes/landing) un rakstu hero (`blog-post.html.j2`, sintēzēm `image_light_src`). Teksta kaveriem (Siliņas, Sprūda sintēzes) dvīņu NAV ar nolūku — LV teksts ģenerētā attēlā ir halucināciju risks.
- **`<meta name="darkreader-lock">` NEDZĒST** (base.html.j2 head): vietnei ir pati sava tumšā tēma, un bez šī taga DarkReader-saimes rīki (t.sk. Brave iOS Night Mode) gaišo tēmu pārkrāso olīvbrūnā puskrāsojumā. Pāris: `meta[name=color-scheme]` ir DINAMISKS (id `meta-color-scheme`, sinhronizē bootstrap + pārslēgs) — statisks `light` tumšajā tēmā aicina auto-dark rīkus tumšot jau tumšu lapu. Sedz `tests/test_base_theme_meta.py`; vēsture CHANGELOG § 2026-07-17.

## Stingrā CSP — nekāda inline JS (invariants)

- **Katrs izpildāms skripts dzīvo `assets/*.js` failā** — dzīvā vietne servē `script-src` BEZ `'unsafe-inline'` (`assets/_headers`, Cloudflare), tāpēc pārlūks KLUSI nogalina katru `<script>` bez `src=` un katru `on*=` atribūtu, arī innerHTML-injicētu. Nekādas kļūdas konsolē pievienošanas brīdī — poga vienkārši nedara neko. Noslēgts ar `tests/test_no_inline_js.py` (templotes + curated + JS virknes).
- **Jaunas lapas JS paterns:** jauns `assets/XXv1.js` (nosaukumu konvencija kā ixv1/ppv1/sav1…) — `_resolve_assets_version()` glob to uzņem cache-bust automātiski; templotē `<script src="{{ assets_prefix }}assets/XXv1.js?v={{ assets_version }}" defer>`. Per-lapas dati → `<script type="application/json" id="…">{{ dati | tojson | safe_json }}</script>` (ne-izpildāms → CSP neskar; `safe_json` ekranē `</`) un `JSON.parse(getElementById(…).textContent)`; sīki skalāri → `data-*` atribūti. Notikumi → `data-*` + deleģēts `addEventListener`, nekad `onclick=`.
- **Ielādes kārtība:** `defer` saglabā secību starp defer skriptiem (chart-atkarīgie aiz `chart.min.js`); ja lapa sauc citu skripta `window.*` TŪLĪT (balsojumi → `bmv1.js`, saites → d3), jaunais fails jālādē SINHRONI tieši aiz atkarības. `theme-init.js` galvā ir bloķējošs AR NOLŪKU (FOUC aizsargs + fontu media-swap uz `link[data-font-async]`) — nepievieno tam defer.
- **Jauns ārējs hosts (skripts/stils/fonts/fetch) = CSP saraksta papildinājums** `assets/_headers` — citādi resurss klusi nolūst TIKAI produkcijā (lokālam priekšskatam galvenes nav). Multi-select meklēšanas filtru visām lapām dod `ms-a11y.js` delegācija (`.multi-select-search`/`.xv1-select-search`) — jaunam widgetam savs `filterOptions` nav jāraksta. Atvēršanu, atlasi, etiķeti un klikšķi ārpusē dod `assets/msv1.js` (`atminaMultiSelect({...})`, ielādē pirms lapas skripta) — savu `setupMultiSelect` nekopē. Lapas galvene = `pagehead` makro no `templates/_macros.html.j2`, ne roku marķējums. Cilnes = `assets/tabs-v1.js` (`atminaTabs`, profila `pp-tabs` ARIA kontrakts); filtrs, kas nepārslēdz paneļus, nav cilne → `aria-pressed`. Partiju krāsas (`src.coalition.party_color_map`) un spriedžu tipu etiķetes (`TENSION_TYPE_LV`/`TENSION_BADGE`) nāk no viena avota — JS tās saņem JSON blokā, savu kartējumu neraksta. Cilnes (paneļu pārslēgšana lapā) = profila ARIA kontrakts; jaunai joslai tastatūru un `aria-selected`/tabindex dod `assets/tabs-v1.js` (`atminaTabs({...})`, `tests/test_tabs_keyboard.py`); pogas, kas filtrē VIENU sarakstu, nav cilnes — tām `aria-pressed`.

## Uzruna

- **Lasītāju uzrunā ar «tu»** visā vietnē (pārbaudi avotu, raksti, pārlādē lapu; bez «pats/pati» — vārds nedrīkst pieņemt dzimti), nekad ar «Jūs» (operators 2026-11-25). Izņēmums: publicēts saturs, kura labojums prasītu jaunu publicēšanas atļauju (T15).

## Chrome (nav/footer) un kurētās lapas

- **`_CHROME_SPECS` regex prasa `<nav>…</nav>` + VIENU `<script src=…chrome-v1.js…>` tagu** — nepievieno otru skriptu vai markup starp tiem, citādi `_base_chrome_blocks()` met RuntimeError katrā būvē. Jauni nav elementi iet IEKŠĀ `<nav>`, to JS loģika — IEKŠĀ `assets/chrome-v1.js`. Fragmentā drīkst lietot `{{ assets_prefix }}`, `active_page` un `{{ assets_version }}` (kopš stingrās CSP `_rendered_chrome` to padod; citus mainīgos curated pārrenderēšana joprojām nepadod). Curated-mērķa regex idempotenti norij arī novecojušu inline chrome skriptu tieši aiz `</nav>` — vēsture CHANGELOG § 2026-07-23.
- **UI skaņas (cuelume) ir opt-in, noklusēti IZSLĒGTAS** — slēdzis navigācijā, stāvoklis `localStorage['atmina:sound']`; bibliotēka `assets/cuelume/` (cuelume@0.1.2, MIT, vendorēta VERBATIM ar LICENSE — atjaunināšana = visa direktorija nomaiņa, ne rediģēšana) lādējas tikai ar lazy `import()` no `chrome-v1.js`, URL atvasināts caur `document.currentScript` (Jinja prefiksa ceļš beidzās ar inline JS evakuāciju). Jaunas skaņas pievieno esošajā chrome-v1.js delegācijā; hover skaņas neliekam (mobilajā hover neeksistē, desktopā uzbāzīgi). Sedz `tests/test_base_sound.py`.
- **Kurētās lapas (`finanses.html`, `analizes/*`) deploy izmaiņu sarakstā (wrangler `+`/`~` rindas; agrāk rsync) ir GAIDĪTAS** — `_sync_curated_chrome` katrā renderā iešuj dzīvo nav/footer, tāpēc `output/` kopija apzināti atšķiras no `curated/atmina/`. Tas nav drift.
- **Kurēta analīze `analizes/` apakšmapē = `standalone: true` paterns:** lapa dzīvo `curated/atmina/analizes/<slug>.html` (chrome sync par brīvu; `active_page` no pirmā ceļa segmenta), un indeksa kartīti dod `content/analizes/<slug>.md` ar `standalone: true` frontmatter — `render_analyses()` tad lapu NEģenerē. Slug jāsakrīt abās vietās. Pirmais lietojums + detaļas: [CHANGELOG § 2026-07-29](../CHANGELOG.md#2026-07-29--kurētās-analīzes-standalone-true-paterns--nvo-dotāciju-lapa).
- **Statistika renderē parastajā plūsmā** (kopš 2026-12-19, domēns `statistika`; līdz tam — iesaldēta `curated/`). `finanses.html` = roku kurēts, bez ģeneratora.
- **Pozīcija blakus skaitlim nav faktu pārbaude** (2026-12-19, bloks «Ko saka politiķi»): zem grafika, tikai teksts ar datumu, politiķi, partiju un avotu; bez partijas krāsām, bez atzīmēm, secība pēc datuma, un piezīme to pasaka. Atlases kritērijs vienāds visām partijām — `src/csp/positions.py`.

## Balsojumi (saraksts)

- **Balsojumu kartītēm ir VIENS renderēšanas ceļš — klients** (`assets/bmv1.js::balsojumiArchiveRender` no kompaktā matricas JSON; Option-2 pārbūve 2026-07-17, lapa 6,4 MB → 425 KB). SSR vote-card bloku veidnē NEatjaunot — dubultais ceļš bija lapas uzpūšanās sakne un divu identiski uzturamu markup kopiju slazds. Sākuma renders no recent-sharda (~105 KB br), pilnais arhīvs tikai pie filtriem / lappošanas eskalācijas (`opts.wantFull`).
- **"Deputātu klātbūtnes reģistrācija" ir izslēgta render līmenī** (`_fetch_votes` prefiksa filtrs; DB rindas paliek — T8 auditi neskarti). Jauni balsojumu patērētāji, kas iet garām `_fetch_votes` (tiešs SQL), reģistrācijas notikumus izslēdz paši ar to pašu prefiksa formu — nekad `%reģistrācij%`.
- **Dziļo linku kontrakts (kopš 2026-10-16, Matrica izņemta):** `balsojumi.html#vote-<id>` — ja mērķis ir pirmajā renderā, filtri nemainās; citādi saraksts atver balsojuma sēdes DIENU (`?menesis=…&sede=…`, datums, ne sēdes ID), dienā >200 ielādē nākamo lapu līdz mērķim. Pilnais arhīvs tiek ielādēts tikai, ja datums ir tikai tajā. «Balsojums nav atrasts arhīvā.» ≠ «neizdevās ielādēt». Ģeneratori: `likumprojekts.html.j2`, `index.html.j2`, `enrich.py`, `sav1.js`. Tests `tests/test_balsojumi_vote_deeplink.py`; mainot — atkārto saišu auditu (plāns `docs/superpowers/plans/archive/2026-10-16-matrica-iznemsana.md` Task 1 Step 6).
- **Deputāta frakcija kartītē = frakcija PIE BALSOJUMA** (JSON `politicians[].fr`, `bmv1.js::factionAt`; T6), ne `f` (jaunākā). Profila saite tikai ar `pp` (tas pats predikāts kā `_fetch_politicians`, `PUBLIC_PROFILE_WHERE`). Zāles/frakcijas kvadrātiņš → viens kopīgs `#seat-pop` lodziņš (pele: uzbraucot, klikšķis = profils; pieskāriens: lodziņš, nenavigē). Tests `tests/test_balsojumi_seats.py`.

## Personas lapa un profilu kartītes

- **"alfabēts" sort = UZVĀRDS.** Kartītei jānes `data-sort-name` no `_persona_sort_name(name, category)` (personas flip uz "Uzvārds Vārds"; Mediji/Iestādes/Citi paliek pilni) — `pnv1.js` kārto un tie-breako pēc `sortName`, nekad pēc `data-name` (tas ir "Vārds Uzvārds", meklēšanas haystackam). Jaunai kartītei/kategorijai pārbaudi, kurā pusē `_PERSON_CATEGORIES` tai jābūt.
- **Nulles stati = `<div class="pnv1-card-stat is-zero">`, ne saite un ne izlaists šūnas.** Grid `grid-auto-columns: 1fr` tur kolonnas stabilas tikai tad, ja šūna paliek; `.is-zero` (opacity .38) norāda "nav klikšķināms". Izņēmums: `bals.` stat ne-deputātiem tiek IZLAISTS pavisam (maldinošs "0" — sk. komentāru personas.html.j2).
- **Aktivitātes datums kartītēs = `last_activity.display`** no `_get_last_activity()` (gada-apzinīgs: "07-25" šogad, "2025-11-03" vecākiem gadiem). Jaunās veidnēs nekad `date[5:]` — bez gada vecs ieraksts izlasās kā nesens.
- **Profila cilņu joslas `profile-stat-value` tikai REĀLIEM skaitļiem** (pozīcijas, balsojumi, pretrunas, saites). "Pārskats" cilnei value-span NAV — `parskats_data|length` ir bloku skaits (1–4), ne saturs, un lasījās kā viltus metrika. Bez-skaitļa cilnes augstumu tur `.profile-stat { justify-content:center }`.
- **Filtru/kārtošanas pogām `aria-pressed` vienmēr kopā ar aktīvo klasi** — veidnē sākumstāvoklis, JS vienā vietā (`setActive()` pzv1/pnv1); jauns pārslēgšanas punkts bez tā atstāj ekrāna lasītājam novecojušu stāvokli (`tests/test_toggle_aria_pressed.py`).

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
- **≤768 px tabula vairs nav tabula.** Rindas kļūst par kartītēm: 1. šūna = virsraksts, `Partija` = apakšvirsraksts bez etiķetes, `Pozīcija`/`Apraksts` bez etiķetes (šūna JAU ir kartītes teksts), pārējām etiķete virs satura. `Avots` paliek ar etiķeti — operatora lēmums 2026-09-08, kartītē tas nav traucēklis.

**Etiķetes nāk no servera, ne no JS.** `src/render/_common/filters.py::_label_table_cells()` (izcelta no `blog.py` 2026-09-23, lai sedz arī sintēzes) pieliek katrai `<td>` tās kolonnas nosaukumu kā `data-label`; CSS to lasa ar `attr()`. Pārskatos to sauc `_brief_markdown_to_html`, sintēzēs `_enhance_synthesis_html` — tikai uz AUTORU markdown tabulām, pirms vidžetu injekcijas: `syn-*` vidžetu tabulas etiķetes neiegūst (tās jau ir kartītes ar savu struktūru). Stingrā CSP inline skriptus nogalina, un ārējs skripts nozīmētu salauztu lapu, ja tas neielādējas. **Fail-safe:** ja rindas šūnu skaits nesakrīt ar galvenes kolonnu skaitu, tā tabula paliek pilnīgi neaiztikta — nepareizi piešķirta etiķete ir sliktāka par neviena, un klusa šūnas pazušana vēl sliktāka.

**Palaga sadalīšana.** `_segment_prose_cell()` garu šūnu dala pēc semikoliem, kas nav pēdiņās vai iekavās, un katru gabalu ietin `<span class="cell-seg">`. Uz datora tie ir `inline` (tabula izskatās tāpat kā līdz šim), telefonā — bloki. Konservatīvi ar nolūku: dala tikai ≥170 zīmju šūnas, tikai ja sanāk ≥2 gabali pa ≥40 zīmēm, un **nekad šūnu ar bērnu tagiem** — šūna ar saiti vai treknrakstu paliek neaiztikta. Mērījums 2026-09-08: 41 no 83 garajām šūnām sadalījās, 0 sadūrās ar saitēm.

**Ko šis NEsedz.** Kurētās analīžu lapas (`curated/atmina/analizes/`) lieto savu `.tbl` ar `min-width: 560px` inline lapā — tā ir salīdzināma skaitliska tabula, kur rindu stiepšana vienu zem otras atņemtu jēgu. 348 px ekrānā tā ritinās ~1,6 ekrānus; tas ir apzināti, ne aizmirsts.

**Pārbaude pēc jebkuras izmaiņas šajās kārtulās** — nosauc SAUCĒJU, ne tikai «izskatās labi»: cik tabulu, cik pāri malai, platākā pret konteineru, un **cik šūnu pret cik etiķetēm** (kartīšu izkārtojumā klusi var pazust vesela kolonna).

## Kartītes un saraksti

- **Jauns satura veids izmanto esošās sākumlapas virsmas** (operators 2026-04-22, nedēļas pārskata lēmums): aptaujas, izpētes, dziļās analīzes atšķir ar `type_label` / kickeru esošā režģī; jaunu slotu vai hero pievieno tikai ar operatora piekrišanu — vispirms pajautā. Nedēļas pārskata gadījums: `.claude/agents/weekly-brief-writer.md` § Izvietojums mājaslapā.
- **Bez bēšas kastes kastē** (operators 2026-10-21/23: «izskatās lēti»). Saraksta vienums = plakana rinda ar 3 px krāsainu `border-inline-start` + 1 px apakšlīniju (paraugs `.saites-pair-row`, `.prv2-detail-related`); kartīte = viena virsma (`--paper`), daļas atdala līnijas, ne fona toņi (paraugs `.prv2-card`). Dalīšanās = `share_buttons` makro, ne sava poga.
- **Sākumlapas galva = avīzes galva** (operators 2026-10-23): bez kastes, spīduma un punktu fona — matlīnijas, serif virsraksti, skaitļi kā kolonnas (`subgrid`); statiska taksonomija (tips, datums) ir teksts, pilulas tikai interaktīviem elementiem (meklētājs, ieejas saites).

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

## Layout slazdi

- **`.hero-top` mobilajā kļūst `flex-direction:column`** → bērna `flex-basis:320px` kļūst par AUGSTUMU (320px tukšums). Jauniem `.hero-top` bērniem mobilajā vajag `flex:0 0 auto` (tas pats paterns kā `.hero-search`).
- **`.prv2-card` der TIKAI grid-2/pusplatumam** — pilnā 1fr kolonnā (~350px+) persona-galva pārklājas ar sev-badge. Pilna platuma rindai: banneris `grid-column: 1/-1` + sloti zem tā.
- **CSS specifika koplietotos blokos:** `.prv2-summary p` (0,1,1) uzvar jaunu vienas klases selektoru — krāsu/stila overrides koplietotiem blokiem raksta `parent p.class` formā.
- **`.brief-hero` 100vw full-bleed** ietver ritjoslas platumu → ~5px h-scroll. ATRISINĀTS 2026-07-29: `html { overflow-x: clip }` (`assets/style.css`) nogriež pārkari, nesalaužot sticky pozicionēšanu. Jaunam 100vw blokam pārkare vairs neizlaužas — bet `overflow-x: clip` uz `html` nenoņem, citādi tā atgriežas.
- Kanoniskā breakpoint skala 600/768/900 dokumentēta pie `:root` (`assets/style.css`); vēsturiskos 480/560/640/700 migrē tikai pieskaroties komponentei.
- **Ievadlauku `font-size` skārienierīcēs neietekmē** — `@media (pointer: coarse)` tur visus `input/select/textarea` 16px ar `!important` (mazāk = iOS pietuvina lapu un neatgriež). Sīkāks teksts lauka klasē strādā tikai datorā; ar `user-scalable=no` šo NElabo.

## Verifikācijas (Playwright) slazdi

- **Pēc viewport resize Chart.js canvas dod STALE scrollWidth** (rāda viltus horizontālo pārplūdi) — horizontālā scroll pārbaudi dari ar SVAIGU lapas ielādi, ne resize. (Atkārtojies 07-04 un 07-07.)
- **Full-page screenshot + sticky nav = josla "iesprūst" lapas vidū** (scroll-šuves artefakts) — nav lapas defekts, nejaukt ar bugu.
