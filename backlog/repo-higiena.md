# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Repo higiēna / kods

### [OPEN] Testu vide pēc 2026-10-29 iekāršanās labojuma — atlikušais (2026-10-29)

Iekāršanos novērsa testu `socketpair` aizvietotājs (`tests/_socketpair_shim.py`) un 3 darbinieki (CHANGELOG 2026-10-29). Atlikušais:
- **`embed_text` autouse aizstājējs testos** — katrs xdist darbinieks ielādē iegulšanas modeli (≈2 GB); aizstājējs ļautu atkal vairāk darbinieku. *Pirms:* atrast testus, kam vajag īsto modeli.
- **Ražošanas kodam tā pati vaina:** jebkurš jauns asyncio cikls (`src/render/_common/og_render.py` caur `sync_playwright()`, `src/ingest.py`, `src/x_pool.py`, `src/social*.py`) var iekārties uz pazudušu loopback savienojumu. Labojums ražošanā = tas pats aizvietotājs, uzstādīts ieejas punktos; vispirms operatora draivera eksperiments (`docs/arhivs/handoffs/HANDOFF-2026-10-29.md` § Testi un vide).
- `pytest-timeout` / `pytest-rerunfailures` — **operators 2026-10-29 atteica** (jaunas atkarības); atgriezties tikai, ja iekāršanās atkārtojas ar aizvietotāju.
- `Page.goto` noildzes testos izlabotas 2026-11-06 (`tests/_browser_env.py`, CHANGELOG). Īstais savienojumu zudums datorā paliek; WAIT vērtības nepalielina. Ja pytest brīdinājumos atkal parādās «Page.goto atkārtots», mēri ar `.scratch/testdiag/goto_variants.py` metodi.

*Īpašnieks:* koda darbs (pirmie divi), operators (draiveris).

### [OPEN] «Kurš un kas redzams vietnē» — noteikums ~90 vietās bez īpašnieka; paplašināt `src/scope.py` (2026-10-11)

Aktīvā politiķa filtrs render slānī 31 kopijā trijās formās, 7 auditorijas saraksti ar 4 dažādiem saturiem, «publicēta pretruna» trijos pierakstos. Latentas novirzes: `render/contradictions.py`, `topics.py:200`, `links.py:286` nefiltrē neaktīvos (10-08 kopijā 0 skartu rindu); `render/focus.py:26` izlaiž `influencer`, `briefs.py:817` to iekļauj; `src/dashboard/views/backlog.py:57` apiet `scope.queue_politician_sql()`.

*Rīcība:* `src/scope.py` papildināt ar `profile_exists_sql`, `AUDIENCE_TYPES`, `published_contradiction_sql`; pozīcijām DIVI predikāti (redzama vietnē / derīga pārskatam — operatora lēmums #689559, #704196); `claim_type='position'` atstāt inline. Viens uzvedības tests ar neaktīvu politiķi un influenceri visās virsmās. Vairāku failu darbs — plāns pirms diff. *Trigeris:* nākamā sesija vai jauna `relationship_type` vērtība. *Īpašnieks:* koda darbs. Pierādījumi: [`docs/audits/2026-10-11-arhitekturas-parskats.md`](../docs/audits/2026-10-11-arhitekturas-parskats.md) § 1.

### [FIX] Koda sīkumi no handoffiem 09-25…10-13 — divu pulksteņu daļa izlabota 2026-10-18 (2026-10-11)

**Izlabots 2026-10-18:** `_check_diacritic_health` tagad skaita rutīnas dienu (`routine_day_window`), `stale_pol_politicians` robežu rēķina no LV pulksteņa (`now_lv_dt`), ne `date('now')` (T17). Testi: `tests/test_routine.py::TestDiacriticHealthRoutineDay`, `tests/test_coverage.py::test_stale_pol_cutoff_uses_lv_clock` (bez labojuma krīt).

**Atlikušie sīkumi (nav steidzami):** `TestTensionDayBoundaryTimezone` publiskajā CI (UTC runneris) varētu izlaisties — CI kopš 09-24 liek `TZ=Europe/Riga`; nākamajā sync pārbaudīt ar `-rs` (skipu skaits CI 15 pret lokāli 3; mutāciju izlase 2026-09-24); `src/briefs.py` nedēļas loga kortežs būvēts divreiz, divi pretrunu skaita palīgi dala SQL; promptu vārts neķer `strftime('%Y-%m-%d', col) = ?` / `substr(col,1,10) = ?` (šobrīd 0 tādu); audita 3. vārti pārgadu turpinājumā (dec. → jan.) iziet ar 2 un maldinošu padomu; `src/quality.py` garumzīmju vārti noraidīja pareizu īsu teikumu bez garumzīmēm (pid 167, #11270); skeletā SV-AJ/SV/AJ apzīmējums, tēmu secība. **Slēgti (pārbaudīts 2026-10-19):** čips «20 atturas» — `c8b22197`/`96acaf31`, tests `test_unsplit_faction_chip_shows_minority_not_total`; «Abu Meri» — `0429f5f0`, `test_bloc_speakers_keep_two_word_surname`; pmo.ee = «tvnet.lv» ir PAREIZI (verdikts 41), spriedzes saskaņotas `0429f5f0`, `tests/test_source_domain_label.py`. *Īpašnieks:* koda darbs. Pierādījumi: [`docs/audits/2026-10-11-arhitekturas-parskats.md`](../docs/audits/2026-10-11-arhitekturas-parskats.md) § 9.

**No 2026-10-18 zara recenzijām (nav labots):** ~~`search_index.py` balsojumu `OperationalError` aizsargs~~ izlabots 2026-10-19 (`test_fetch_raises_when_vote_ledger_is_broken`; līdzīgs aizsargs `parties` vaicājumam ~160. rindā paliek); laika zonas vārti (`tests/test_timestamp_timezone_gate.py`) neredz `:vārds` parametrus, daļu `BETWEEN` formu, ar `sql +=` saliktus literāļus un komatu JOIN otro tabulu; `check.sh` — `test_toggle_aria_pressed` reizēm krīt zem xdist. *Trigeris:* nākamā koda sesija šajos failos.

**Pārbaudīts 2026-12-08 (nav labots):** `store_tension()` (`src/db.py`) neizsauc `normalize_topic`, kaut CLAUDE.md § Output Conventions saka «`store_*()` auto-normalize» — jāpievieno izsaukums vai jāprecizē teikums (2026-12-09: DB nekanoniska bija 1 no 778 spriedzēm, #51 «Arlietas» no aprīļa, — izlabota datos ar `data/rollback_atvertie_2026-12-09.sql`; kods nav mainīts); `src/saeima/claims.py:309` atgriež nekanonisko «Irāna» bez normalizēšanas (DB 0 rindu — latents); `src/routine.py` (`print_routine`) trīs `except Exception: pass` (ap 503., 539. un 549. rindu) kļūdu klusi norij; `tests/test_party_short_name.py:33` importē `DB_PATH`, ne `src.db.PRODUCTION_DB_PATH`, tāpēc dzīvās DB testi, visticamāk, vienmēr izlaižas (nav palaists).

**No HANDOFF-2026-10-19 (nav labots):** `check.sh` 10-19 divreiz atstāja novecojušu `.git/index.lock` (07:37, 07:55) — kāds tests nogalina git procesu; atkārtojas → izmeklēt, kurš tests sauc `git`. «Testi ierakstīja ražošanas DB», kad paralēli strādā ekstrakcija, ir procesu sacīkste, ne regresija — testus palaiž, kad DB neviens neraksta.

### [OPEN] Svaigā klonā nav parauga DB — `check.sh` jaunam līdzautoram krīt (2026-10-11)

Stāvoklis 2026-12-08: norādes saskan — README:120, CONTRIBUTING:25 un dev-setup:30 visas saka, ka `check.sh` svaigā klonā nestrādās un ka līdzautora vārti ir CI pāris (`ruff` + `pytest`). Parauga dati jau ir publiski: `tests/fixtures/render_fixture_data.sql.gz` (ielādētājs `tests/fixture_sql.py`), un pytest no tiem renderē visas sadaļas, tātad sēklas datu publicēšanas lēmums vairs nav vajadzīgs. Krīt tikai `check.sh` 3. solis (`generate_public_site` smoke) un pēc tā `check_output`, jo tie lasa `data/atmina.db`. *Rīcība (mazākais labojums):* ja `data/atmina.db` nav, šie soļi izlaižas ar skaļu paziņojumu (~6 rindas `scripts/check.sh`); alternatīva — sēklas skripts no fikstūras. *Trigeris:* pirmais ārējais līdzautors vai PR. *Īpašnieks:* operators izvēlas (ieteikums: skaļā izlaišana), tad koda darbs. Pierādījumi: [`docs/audits/2026-10-11-arhitekturas-parskats.md`](../docs/audits/2026-10-11-arhitekturas-parskats.md) § 8.

### [OPEN] 2026-11-07 koda pārskata atlikums — drošība, atkarības, mirušais kods (2026-11-07)

Pārskats (36 aģenti, tikai lasīšana; katru atradumu pārbaudīja vēl viens aģents) — pilns saraksts ar `file:line` un pierādījumiem: [`docs/audits/2026-11-07-koda-parskats/README.md`](../docs/audits/2026-11-07-koda-parskats/README.md). Atlikušais:
- **`src/social_agent` paliek kokā** (verdikts 39 nesakrīt ar mērījumu): to importē `scripts/oneoff-content/render_infografiku_tweet_bank.py`, `render_pretrunu_tweet_bank.py`, `gen_spruds_tour_image.py` un `tests/test_contradiction_labels.py`; pēdējā maiņa modulī ir 2026-11-04 (`77511fdbd`). Jauns fakts: šie importi pārcelti citur.
- **KNAB partiju finanses** (redzamas 2 no 19 partijām, plūsma stāv kopš 07-24): operators 2026-11-09 — tagad datuma etiķete lapā, atjaunošana atsevišķs darbs pēc valdības maiņas. Etiķete izdarīta 2026-11-10 (partijas cilnē «Finanses»: «KNAB dati uz 24.07.2026», no `MAX(knab_donations.scraped_at)`); live (pārbaudīts 2026-11-23). Atjaunošana nav sākta.
- **Atkarības un mirušais kods (S), atlikušie:** 11 neizmantotas keyring atslēgas (`src/credentials.py` `KNOWN_KEYS`: 2026-12-08 11 no 15 atslēgām nelasa neviens `src/`, `scripts/`, `.claude/` vai `wiki/operations/` fails — tās tikai liek `verify_all()` ziņot par trūkstošām), `requirements.txt` komentāri par `social_agent`, matcher uzvārdu rezerves ceļš, KNAB HTML ceļš, `og-image.png`, lieki DB indeksi. `requirements.lock`: 2026-11-10 izņemtas `crawl4ai`, `anthropic` un 38 tikai to atkarības; pārējās versijas nav mainītas. Fails joprojām neapraksta venv (koda pārskats 11-07: 102 no 217 ierakstiem neatbilst, neviens to nelasa, CI to neizmanto). Atliek izvēlēties: ģenerēt kā soli vai dzēst.
- **`embed_text` aizstājējs testos** (§ Testu vide augstāk) nav sākts: prasa pilnu testu skrējienu vienatnē.

*Trigeris:* nākamā koda sesija. *Īpašnieks:* koda darbs; KNAB — operators.

### [FIX] Nestabils tests `test_goto_retries_once_and_a_truly_broken_page_still_fails` (2026-12-05)

`tests/test_browser_env.py` — 05.12. nokrita vienreiz. Iespējamais cēlonis: īsts loopback zudums šajā datorā pieliek trešo savienojumu, un `len(calls) == 2` krīt. *Trigeris:* nākamā nejaušā krišana vai nākamā koda sesija. *Rīcība:* skaitīt tikai tos savienojumus, ko tests pats pārtrauc; ja neizdodas — testu dzēst (nejauši krītošu testu neatkārto un neizlaiž). *Īpašnieks:* koda darbs.

### [OPEN] Fable pārskats 2026-12-10 — vietnes teksti, divi mērījumi (2026-12-10)

Pārskats un plāns: [`docs/audits/2026-12-10-fable-parskats/README.md`](../docs/audits/2026-12-10-fable-parskats/README.md). Kļūdas 1.–3., 6. un DB samazināšana izdarītas (CHANGELOG 2026-12-10 (2)). Atlikušais:
- **Atbalsta ceļš — publicēts 2026-12-11** (CHANGELOG 2026-12-11). Atlikušais:
  - Saņemtā summa un mēnesis stāv `templates/_support_facts.html.j2` un paši nemainās: lapā oktobris un novembris (operators 2026-12-11 vakarā deva novembra summu un eiro izmaksām).
  - Patreon «About» vēl min «serverus un datu glabāšanu» (mitināšana ir bez maksas); `docs/data-policy.md` § 4 un § 12 jāsaskaņo ar «Par mums».
  - PVN: gala summa Patreon apmaksas solī nav redzēta, tāpēc lapā «var pieskaitīt». Kad operators to apskata — precizēt.
  - Klikšķus uz atbalsta pogu nekas neskaita (Umami redz tikai lapas `atbalsts.html` apmeklējumus). Ja vajag: `data-umami-event` uz pogas un teikums privātuma sadaļā — operatora «jā».
- **Piecas publicētas pretrunas ir virs tagadējā frakcijas noteikuma** (>80 % frakcijas balsoja tāpat → augstākais `minor_shift`; `quality-bars.md`, kopš 2026-11-06): #59, #60, #61 (JV 23/23), #63, #64 (AS 9/10) ir `reversal`. Publicētas pirms noteikuma; frakcijas balsojums ir kontekstā. Vaicājums: `saeima_individual_votes` pēc `saeima_votes.url` = balsojuma pozīcijas `source_url`. Vai pazemināt — operatora lēmums.
- **Izslēgts avots pats neatgriežas** (3 neveiksmes → `sources.active=0`): kopš 2026-12-10 tas katrā ielādē redzams kā neveiksme, bet ieslēdz ar roku.
- **`scripts/quality_gate.py <diena>`** — korektūras mehāniskās pārbaudes ar saucējiem (papildina `backlog/agenti-pipeline.md` 1. ierakstu); **`in_shortlist` mērījums** — cik izdzīvojušo pretrunu bija īsajā sarakstā; līdz tam mednieka tvērumu nešaurināt.

*Trigeris:* nākamā koda sesija. *Īpašnieks:* aģents; publicēšana — operatora «jā».

### [OPERATOR] DMARC `p=quarantine` → `p=reject` (atļauts kopš 2026-11-03)

`_dmarc.atmina.lv` 2026-12-08 atbild ar `p=quarantine` (2. solis 2026-10-20). *Trigeris:* tīri pārskati kopš 2. soļa. *Rīcība:* izskatīt DMARC pārskatus, tad panelī pāriet uz `p=reject` ([cloudflare-security.md](../wiki/operations/cloudflare-security.md) § 3). *Īpašnieks:* operators.

### [OPERATOR] Ārējā DB kopija nekad nav atstājusi šo datoru — vajag mērķi ārpus tā (2026-12-08)

*Pierādījums:* `logs` 2026-12-08 — 14 no 14 `db_backup` rindām ir `dest_kind: local`, jaunākā 2026-12-08 (`SELECT COUNT(*), MAX(timestamp) FROM logs WHERE action='db_backup'`); `wiki/operations/db-snapshots.md` § Ārējā kopija kopiju ārpus datora sauc par atvērtu darbu, bet ieraksta te nebija. *Trigeris:* datora zudums (zādzība, ugunsgrēks, barošanas bloks) = zaudēta DB un visas tās kopijas vienlaikus. *Rīcība:* operators izvēlas galamērķi ārpus šī datora; `scripts/backup_db.py` jau atbalsta `BACKUP_DEST=ssh:<alias>:<mape>` (bez tā — `local:<mape>`), tātad vajag tikai SSH mērķi un `.env.backup` ierakstu. *Īpašnieks:* operators.
