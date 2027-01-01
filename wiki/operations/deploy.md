# Deploy (atmina.lv)

## Cloudflare Workers Static Assets (kopš 2026-09-16, 3. fāze)

Statiskā vietne (`output/atmina/`, pilns koks) tiek publicēta Cloudflare ar
`wrangler deploy` pēc `wrangler.json` (`html_handling: none` — publiskie URL
nes `.html` un atbild 200 bez redirect; `not_found_handling: 404-page`).
Migrācijas spec + plāns: `docs/superpowers/specs/2026-09-15-cloudflare-pages-migracija-design.md`,
`docs/superpowers/plans/archive/2026-09-15-cloudflare-migracija.md`.

```bash
# 1. Renders — domēnu saraksts: .claude/commands/dienas-rutina.md § Renders un deploy, nekad šaurāk
#    (`static` kopē arī _headers/_redirects/.assetsignore)
.venv/Scripts/python.exe -m src.render --only=DOMAIN1,DOMAIN2

# 2. Sausais reiss: visi preflight vārti + failu skaits, wrangler NETIEK saukts
bash scripts/deploy.sh --dry-run --no-delete

# 3. Īstais deploy (pilns koks, ~10–60 s; pirmajā reizē npx lejupielādē wrangler)
bash scripts/deploy.sh --no-delete

# 4. Dzīvā pārbaude — 9 pārbaudes, katra ar denominatoru n=; exit 1, ja kāda krīt
.venv/Scripts/python.exe scripts/verify_host.py --base https://atmina.lv
```

- **Akreditācija:** `.env.deploy` (gitignored) — `CLOUDFLARE_API_TOKEN` +
  `CLOUDFLARE_ACCOUNT_ID` (paraugs `.env.deploy.example`). Tokenam ir TIKAI
  `Account · Workers Scripts · Edit` (izveidots 2026-09-16 kā „atmina deploy
  (Workers Scripts:Edit only)"); tas neredz DNS, pastu, rēķinus. Ja `wrangler`
  prasa interaktīvu login — token nav eksportēts, pārbaudi `DEPLOY_ENV_FILE`.
- **Domēni `atmina.lv` + `www.atmina.lv` ir piesaistīti PANELĪ** (Workers & Pages →
  atmina → Domains → Add Domain), NEVIS `wrangler.json` `routes` blokā: `custom_domain`
  sinhronizācija prasa zonas tiesības (Workers Routes / DNS Edit), ko deploy token
  apzināti nesaņem — ar `routes` konfigā katrs deploy krita ar auth 10000 (2026-09-16).
  `workers_dev: false` — pagaidu adrese izslēgta (nav dubultsatura). `www → apex` 301 =
  zonas Redirect Rule (veidne „Redirect from WWW to root", preserve query string);
  `http → https` = SSL/TLS → Edge Certificates → Always Use HTTPS. Abi ir paneļa
  iestatījumi, ne repo — `tests/test_wrangler_config.py` sargā, ka `routes` nav konfigā.
- **Deploy jātaisa no native Windows shell (Git Bash / PowerShell / CMD), ne WSL.**
  WSL shellī `npx` ir Windows binārs caur interop, un Linux `export` env
  mainīgie uz Windows procesu neaiziet — `wrangler` krīt ar
  «CLOUDFLARE_API_TOKEN … non-interactive environment», lai gan `.env.deploy`
  ir korekts un `:?` guardi skriptā iet cauri (2026-09-19). WSL `WSLENV` to
  nepaglābj (pārbaudīts — vars ir WSL procesa env, bet interop to neizplata
  npx→node ķēdē). Apdare, ja nācies WSL: `powershell.exe -NoProfile -File
  <skripts>.ps1`, kas ielasa `.env.deploy` un sauc wrangler (tāds bija tikai
  lokāls, neversionēts palīgs — repo tā nav).
  **Uzmanību:** šajā mašīnā `C:\Windows\system32` ir PATH priekšā Git `usr/bin`,
  tāpēc kails `bash` = WSL bash. Ne-interaktīvā aģenta sesijā deploy palaid ar
  eksplicito Git Bash: `"/c/Program Files/Git/usr/bin/bash.exe" -c 'cd /e/atmina
  && export PATH="/usr/bin:$PATH" PYTHONUTF8=1 TEMP="C:\Windows\Temp"
  TMP="C:\Windows\Temp" SQLITE_TMPDIR="C:\Windows\Temp" && bash
  scripts/deploy.sh --no-delete'` (2026-09-21). Bez tam divi papildu slazdi:
  (a) bez `PYTHONUTF8=1` `check_output.py` krīt ar `UnicodeEncodeError` uz `ā`
  (stdout = cp1252 pipe); (b) bez `TEMP`/`TMP` sqlite `mode=ro` vaicājums ar
  `ORDER BY` krīt ar «unable to open database file» — sortējumam vajag temp
  failu, un tukšs `TEMP` to liedz (prettiesti: `SQLITE_TMPDIR`).
  **2026-11-05:** no PowerShell palaista šī recepte publish-gate solī krita ar to pašu
  kļūdu, lai gan `C:\Windows\Temp` ir rakstāms; iemesls nav noskaidrots. Aģenta Bash rīkā
  gāja cauri `PYTHONUTF8=1 bash scripts/deploy.sh --no-delete` bez `TEMP` eksportiem.
- **Jaunu `?v=` resursu neprasi uzreiz pēc deploy** (2026-10-23). Kamēr versija vēl izplatās, malas kešs zem JAUNĀ `style.css?v=…` var saglabāt VECO failu uz `max-age=86400` (`CF-Cache-Status: HIT`, lapa bez jaunajiem stiliem). Pārbaudi pēc ≥ 60 s; ja jau iekrita — `touch assets/style.css`, pilns renders, deploy (purge tokenam nav tiesību).
- **`wrangler` versija piesprausta** `scripts/deploy.sh` (`npx wrangler@4.132.0`);
  pārraksta ar `WRANGLER_CMD`. Cita versija = apzināts lēmums + šī rinda.
- **Deploy vienmēr ir PILNS koks.** `--no-delete` / `--delete` paliek pieņemti
  kā no-op (dashboard poga, runbooki un `.claude/commands/*` tos padod). Nav
  „additīvā" režīma: tas, kā nav `output/atmina/`, pēc deploy nav arī live.
  Tāpēc pirms deploy koks ir jāpārrenderē tik plaši, cik ir mainījies —
  šaurais renders NEIZMET citu domēnu lapas, tās paliek kokā no iepriekšējā.
- **Preflight:** trīs vārti pirms augšupielādes — § Preflight vārti zemāk. Papildu vārti
  transportā: >15 000 failu brīdinājums, >25 MiB fails = kļūda, `_headers`
  trūkst kokā = kļūda (renderē `static`).
- **Galvenes:** `assets/_headers` (vienīgais galveņu avots, tests
  `tests/test_headers_file.py`). **Pārrakstīšana:** `assets/_redirects` —
  `/ /index.html 200` (bez tās kailā adrese ir 404, jo `html_handling: none`
  neatvasina sakni; `tests/test_redirects_file.py` aizliedz `.html` avotus).
  **Neaugšupielādē:** `assets/.assetsignore` — `.htaccess` (vecs artefakts),
  `assets/_headers`, `assets/_redirects` (citādi publiski lasāmi).
- **Bezpaplašinājuma URL** (`/blog/2026-04-23`) — 404 kopš Cloudflare (apzināts,
  spec § Apzināts zaudējums); ja Umami rāda tādus, pievieno rindu `_redirects`.
- **Kurētās `finanses.html` + `analizes/*`** nāk no `curated/atmina/` caur
  `_copy_curated` un ir kokā — pilns deploy tās nes līdzi.
- **Drošības slēdži, DNS un Security Insights ieteikumi** — atsevišķs runbook:
  [cloudflare-security.md](cloudflare-security.md) (SPF/DMARC soļi, Bot Fight
  Mode un AI Labyrinth noraidījumi, `security.txt`, „ko nekad" saraksts). Neviens
  no tiem nav darāms no repo: šim tokenam nav zonas tiesību.

## Komandas — renders pirms deploy

Standarta režīms ir šaurais renders pēc tā, kas mainījies (`static` vienmēr līdzi —
about skaitļi + sitemap). Pilnais renders (visa vietne, ~3 min) — tikai
release/baseline vai pēc bāzes veidnes/assetu maiņas:

```bash
.venv/Scripts/python.exe -c "from src.render import generate_public_site; generate_public_site()"
```

Nekad `rmtree output/atmina` mērīšanai vai tīrīšanai — renderē uz tmp mapi. Tukšāks
koks = tukšāka vietne pēc nākamā deploy. (Līdz 2026-09-16 rsync deploy bija
additīvs; tagad `--no-delete`/`--delete` ir no-op.)

## Preflight vārti pirms wrangler (visi trīs obligāti, automātiski)

`deploy.sh` pirms `wrangler deploy` izpilda trīs pārbaudes ar `.venv` python;
katra kļūme = `exit 1`, deploy nenotiek. Apzināta apiešana, kopš 2026-12-10 divi karogi:
`--no-output-check` izlaiž tikai 1. pārbaudi, `--no-publish-gate` — 2. un 3.

1. **`scripts/check_output.py`** (kopš 2026-08-01) — uzbūvētā koka atsauces
   (`src=`/`href=`/og:image) izšķiras pret failu + `sitemap.xml` abos virzienos.
   Salauzta atsauce aizietu live un tur paliktu, tāpēc pārbaude ir pirms
   augšupielādes, ne pēc. Izņēmumi: `scripts/output_check_allowlist.txt` (ar iemeslu).
2. **`scripts/check_output.py --publish-gate-only`** (kopš 2026-08-09, T15) —
   neviens deploy nedrīkst aiznest `blog/<datums>.html`, kuras pārskats nav izgājis
   publicēšanas vārtus: (a) `brief_images.approved=1` UN (b) ieraksts
   `publish_approvals` (`scripts/approve_publish.py <YYYY-MM-DD>`, nedēļai
   `nedela-<YYYY-MM-DD>`). Kopš 2026-10-26 renders pārskatu bez `publish_approvals`
   rindas kokā NELIEK vispār (ne lapu, ne sarakstos, ne sitemap; `src.briefs.is_brief_published`,
   pārskati pirms 2026-08-18 skaitās publicēti), tāpēc šie vārti ir otrā aizsardzība.
   Orfāna lapa bez DB pārskata = bloķē; DB nepieejama = hard fail. Apzināti NAV
   `check.sh` daļa.
   Kopš 2026-10-19 arī `analizes/<slug>.html` («Atradumi»):
   `scripts/approve_publish.py analizes/<slug>` — tikai atļauja, bez attēla zara
   (CHANGELOG 2026-10-19 (4)). Renders «Atraduma» lapu kokā neliek tikai tad, ja tās
   frontmatter ir `draft: true` (`src/render/analyses.py`); bez šī karoga lapa kokā ir,
   tāpēc «Atradumiem» šie preflight vārti ir VIENĪGIE atļaujas vārti (pārskatiem — otrā aizsardzība).
   Kopš 2026-12-28 pārskata apstiprinājumā ir arī attēla faila SHA-256: nomainīts vai
   pārrakstīts attēls = apstiprini vēlreiz. Vispirms `approve_image`, tad `approve_publish.py`;
   vecākām atļaujām salīdzina tikai tekstu.
   Kopš 2026-11-03 apstiprinājums attiecas uz saturu (SHA-256 avota tekstam,
   audits A1): labojums pēc apstiprināšanas → apstiprini vēlreiz; citādi deploy
   preflight atsaka (`saturs mainījies pēc apstiprināšanas`).
   **Publicēta «Atraduma» labojumu pirms operatora «jā» pārbauda divi neatkarīgi
   lasītāji — advisor un otrs lasītājs (kopš 28.12.2026. vakara Opus 5.6 caur API, tikai lasa; līdz tam Codex: Astra `gpt-6.3-astra`, agrāk Sol `gpt-6.1-sol`)** (operatora lēmums
   2026-11-04); secība: abi lasītāji → operatora «jā» → `approve_publish.py` → renders → deploy.
   Raksta lapas pārrakstās tikai ar domēnu `analizes` (`--only=analizes,dashboard,blog,static`).
   **Wayback kopija, kas atbild 404, nav pazudusi** (2026-11-12): 4 kopijas, kas 08.–11.11.
   atbildēja 404 ar tukšu CDX, 12.11. atkal atvērās, tāpat 11 no 14 agrāk nomainītajām
   (`docs/audits/2026-11-12-arhivs/`). Tāpēc citētu kopiju nenomaini un neizņem — pieliec blakus
   otru kopiju vai mūsu pašu kopiju.

3. **`scripts/audit_public_family_names.py`** (kopš 2026-11-28, `docs/data-policy.md` § 1) —
   radinieka vārds no VID deklarācijām paša politiķa profilā = bloķē; saucējs 0 (0 vārdu
   vai 0 failu) arī bloķē. ~50 s; viss preflight ~2,5 min (paneļa noildze 600 s).

**Atļauju ieraksta pēc korektūras un operatora «jā», PIRMS rendera** (bez rindas renders pārskatu
kokā neliek, un deploy iziet veiksmīgi, tikai bez tā):

```bash
.venv/Scripts/python.exe scripts/approve_publish.py 2026-08-18            # dienas pārskats
.venv/Scripts/python.exe scripts/approve_publish.py nedela-2026-08-10     # nedēļas pārskats
.venv/Scripts/python.exe scripts/approve_publish.py analizes/<slug>       # «Atradums»
.venv/Scripts/python.exe scripts/approve_publish.py 2026-08-18 --revoke   # atsaukt
.venv/Scripts/python.exe scripts/approve_publish.py 2026-05-07 --pirms <fails>  # teksta labojums vecā pārskatā ar tabulu nesakritību; fails = apstiprinātais teksts
.venv/Scripts/python.exe scripts/approve_publish.py --list                # pēdējie 10
```

Atslēga ir lapas slugs (fails bez `.html`), tāpēc atļauja pārdzīvo pārskata pārģenerēšanu ar
jaunu id, bet ne satura maiņu.

Melnraksts gaida atļauju? Citus labojumus var deployēt kā parasti — tā lapa kokā nav.
Korektūrai renderētā HTML: `.venv/Scripts/python.exe -m src.render --only=blog,dashboard,static --drafts
--output=.scratch/drafts` (šo koku nekad nedeployē). Melnraksta lapu no `output/` ar roku
neizņem: atsauces uz to paliktu, un krīt 1. vārti (2026-10-26 catch-22).

## Arhitektūra

- `scripts/deploy.sh` — preflight vārti + transporta vārti (failu skaits, 25 MiB,
  `_headers`) + `npx wrangler@<versija> deploy`. Pēc īsta deploy raksta
  `logs.action='deploy'` (versijas ID, failu skaits, apstiprinātie slugi) — to lasa
  rutīnas solis «11. Deploy»; log kļūme deploy negāž.
- `wrangler.json` — Worker konfigurācija (`assets.directory` = `output/atmina/`,
  `html_handling: none`, `not_found_handling: 404-page`, bez `routes`).
- `.env.deploy` (gitignorēts) + `.env.deploy.example` (izsekots paraugs).
- `scripts/verify_host.py` — dzīvā pārbaude pēc deploy.

## Verifikācija pēc deploy

`verify_host.py --base https://atmina.lv` — 9 pārbaudes ar denominatoru `n=`
(galvenes, sitemap lapas 200 bez redirect, 404 lapa, robots/sitemap, JSON
kompresija, kurētās lapas, hero attēli, `security.txt`, `served_by_cloudflare`).
Versija: `npx wrangler@4.132.0 deployments list`.

**Vispirms — kurš hosts tev atbild (2026-09-16 vakara mācība).** Šīs mašīnas
resolvers `atmina.lv` vēl deva veco Namecheap IP
(`server: LiteSpeed`) arī pēc `ipconfig /flushdns`, kamēr `nslookup atmina.lv 1.1.1.1`
jau deva Cloudflare. Deploy bija dzīvs (`wrangler deployments list` → versija 100 %),
bet `curl https://atmina.lv/...` no šejienes rādīja VECO lapu un izskatījās pēc
nenostrādājuša deploy. `verify_host.py` pārbaude `served_by_cloudflare` to
tagad ķer; ja tā krīt — pārbaudi ar `curl --resolve atmina.lv:443:<CF IP no 1.1.1.1>`,
ne ar atkārtotu deploy. Pēc vecā hostinga anulēšanas novecojis resolvers
dos savienojuma kļūdu, ne vecu lapu.

## Politiķa deaktivācijas checklist (`relationship_type='inactive'`)

Deaktivēta politiķa lapa **pati nepazūd** no `output/` (2026-06-13 Kļaviņa/Freidenfelda mācība):

1. `generate_public_site()` pārstāj lapu ģenerēt, bet **NEdzēš** stale `politiki/{slug}.html` — dzēs to manuāli no `output/atmina/politiki/` un deploy: koks iet pilns, tāpēc lapa pazūd arī no live vietnes. Pirms deploy `check_output.py` pateiks, ja kāda cita lapa uz to vēl saista.
2. `inactive` filtrē: x.py, positions.py, dashboard, personas, parties, links (nodes), profila ģenerāciju. Pārbaudi `political_tensions` — ja deaktivētajam ir tensions rindas, dzēs tās vai pārliecinies, ka render filtrs tās izlaiž (dangling-link risks spriedzes.html / saites grafā).
3. Editorial sintēzes (manuāls teksts) var pieminēt vārdā — operatora editorial lēmums, ne automātika.
4. **`wiki/persons/<slug>.md` paliek un kļūst par orphan** — `wiki_sync()` deaktivēto no `wiki/persons/personas.md` izņem, bet pašu lapu nedzēš, tāpēc `wiki_lint` to mūžīgi rāda kā `orphan_page` un `index.md` statusā stāv „Lint: N orphans". Tas ir GAIDĪTS, ne defekts (2026-07-25: 1 orphan = Freidenfelds, id=190). Ja orphans krājas, dzēs lapu manuāli; pirms tam apsver, vai tās pozīcijas vēl vajag vēsturei.
5. Ja profils dzēšams PILNĪBĀ (privātuma lūgums, 2026-06-13 precedents): backup DB pirms purge; vec0 tabulai `claim_vectors` (→claim_id) vajag `sqlite_vec.load()`; agrākais raksta teksts var būt arī `document_chunks`.

## Vecais hostings — Namecheap (vēsture)

Līdz 2026-09-16 vietne gāja uz Namecheap koplietoto hostingu caur rsync over SSH
(vecais `scripts/deploy.sh`: `git show c4b5289d^:scripts/deploy.sh`; runbook:
`git show c0e9d15d:wiki/operations/deploy-namecheap-arhivs.md`). Rezerve vairs
netiek turēta; anulēšana un DNS tīrīšana izpildītas 2026-10-19 (BACKLOG 67) — `docs/superpowers/plans/archive/2026-10-19-cloudflare-task9-vecais-hostings.md` Task 2.
