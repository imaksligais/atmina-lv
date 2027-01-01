# atmina — CHANGELOG arhīvs (2026-12-01 — 2026-12-31)

> **IESALDĒTS 2027-01-01.** Šim failam vairs neko nepievieno un saturu nelabo. Jaunie lēmumi — `CHANGELOG.md`; 2026-11 — `CHANGELOG-arhivs-2026-11.md`; vecāki — to pašu nosaukumu faili pa mēnešiem un `CHANGELOG-arhivs.md`. Atšķelts no `CHANGELOG.md` 2027-01-01 (fails bija 62 KB).

## 2026-12-31 — Reizi nedēļā tīra `.scratch`
- Bija 28 GB (30.12.), no tiem 19,6 GB 82 vietnes priekšskatījumos (katrā visi attēli) un piecās pilnās DB kopijās; neviens tos netīrīja. Operatora pastāvīga atļauja: `scripts/clean_scratch.py --apply` reizi nedēļā dzēš abus, ja vecāki par 7 dienām; DB kopiju tikai tad, ja pēc tās ir ārējā kopija.
- Priekšskatījums = mape, kurā visi nosaukumi ir arī `output/atmina` saknē, citādi tiktu dzēstas saglabātas CVK lapas (`partiju-tests-audit`). Atgādina statuss (`WEEKLY_TASKS`), apraksts `weekly-routine.md` § 7. Tests: `test_clean_scratch.py`.

## 2026-12-30 (2) — Testi aiz sevis satīra `.pytest-tmp`
- Trijās darba kopijās bija 14,8 GB: pytest glabāja arī izturēto testu mapes no trim skrējieniem, un pārtrauktu skrējienu `.lock` trīs dienas skaitījās dzīvs. Tagad zaļš skrējiens neatstāj neko (pēc pilnās kopas 3,4 MB kešs, pašā skrējienā līdz 1,4 GB), pārtrauktu satīra nākamais: `pyproject.toml` `tmp_path_retention_policy`, `tests/conftest.py` § 0.
- Vecās darba kopijas labojumu saņem tikai pēc apvienošanas ar `master`. Tests: `test_pytest_tmp_cleanup.py`.

## 2026-12-30 — Palīgiem `effort: medium`, nekad `max`
- Operatora lēmums; 30.12. rutīna tā izgāja pilnībā. Dzīvo `CLAUDE.md` § Standing Decisions, 12 aģentu frontmatter un septiņos `.claude/workflows/*.js` izsaukumos; `/dienas-rutina` darbam bez operatora agrāk prasīja `xhigh`, tagad arī `medium`. Galvenās sesijas iestatījumu tas neskar.
- Tests: `test_prompt_frontmatter.py::test_frontmatter_parses_with_description`.

## 2026-12-29 (6) — «Nebalsoja» kopsummu skaita no deputātu rindām; balsojumu datu kopu nepublicē
- `total_nebalso` bija 0 59 balsojumiem ar 259 «Nebalsoja» (10.09., 08.10., 03.12.): `parse_vote_snapshot()` lasīja «NEBALSO: n» no rindas nosaukuma, kura dzīvajā momentuzņēmumā nav. Tagad skaita rindas; DB izlabota (`data/fix_total_nebalso_2026-12-29.sql`, rollback blakus). Tests: `test_nebalso_total_survives_unnamed_rows`.
- Atsevišķs balsojumu datu repozitorijs atlikts: `BACKLOG.md` § Ne-darīt.

## 2026-12-29 (5) — Komisiju darbs «15. Saeima» lapā, ne atsevišķas komisiju lapas
- Operators izvēlējās papildināt sadaļu «Komisijas» (`saeima.html`): 16 atsevišķās lapās būtu tas pats saturs, sešās tikai sastāvs un viens līdzatbildīgs projekts, un 14. Saeimas komisijām ar līdzīgiem nosaukumiem lapas jau ir (`vietas/`).
- Rindā kvadrāts = likumprojekts, par kuru komisija tagad ir atbildīgā (72; pieprasījumi 12, DB 29.12.); atvērtā rindā projekti, referents, priekšlikumu termiņš, līdzatbildīgie, sastāvs. Loģika: `bills.committee_work()`, tikai šī sasaukuma dokumenti ar statusu «procesā».
- «Termiņš beidzies» un «nav norādīts» ir dažādas lietas. Komisija, kuras nav `saeima15_amati.yaml`, dod brīdinājumu un skaitu rendera rindā (`nezināmu_komisiju_dokumenti`). Tests: `test_saeima_committee_work`.
- Sastāvs pārlasīts saeima.lv 29.12.: 199 no 200 vietām bez izmaiņām, J. Viļums no 17.12. ir Juridiskajā, ne Aizsardzības komisijā (`docs/audits/2026-12-29-saeima-komisijas/`). Komisijas lapā ir arī bijušie locekļi, tāpēc skaties «Līdz šobrīd», ne tikai vārdu.

## 2026-12-29 (4) — «Vēl var ierosināt izmaiņas» likumprojektu lapā, ne atsevišķa lapa
- Operators: atsevišķa «Termiņi» lapa nav vajadzīga («Ko tas vispār nozīmē termiņi?»). `likumprojekti.html` ir spiežama rinda, kas sarakstā atstāj projektus ar spēkā esošu priekšlikumu termiņu (44, `_fetch_bills()` `due`, DB 29.12.), grupās pēc dienas.
- Skaitu un tuvāko datumu `lpv1.js` pārrēķina, atverot lapu un ieslēdzot rindu; ja termiņu nav, rindas nav. Teksts pēc Kārtības ruļļa 95. p.: iedzīvotājs priekšlikumu iesniegt nevar, tikai rakstīt komisijai.
- Diagrammu skices (pa dienām, pa komisijām) atmestas. Pārbaudīja arī Astra 6.3. Tests: `test_likumprojekti_page.py`.

## 2026-12-29 (3) — Likumprojektiem komisija, referents un priekšlikumu termiņi
- Avots ir titania dokumenta lapa; raksta tikai `bill_sync.write_facts()`: `saeima_bills.{submitted_on, referent, referent_id, page_read_at}`, `saeima_bill_committees`, `saeima_bill_deadlines`. Glabā to, kas lapā ir tagad, bez vēstures. Pazudušu lauku nedzēš, bet nosauc (T12, T19).
- Lēmumus bez balsojuma lasa arī Lm un P. Pieprasījuma «sēde I» ir nodošana komisijai, «II» lēmums, «III» atbilde (jauns posms `atbilde`); datums bez iznākuma ir tikai plāns. DB kopijā 43 lēmumi, no tiem 9 tie paši, kas `fix_pieprasijumi_2026-12-29.py`; 1083/Lm14 bija nodots komisijai, ne noraidīts, 1124/Lm14 atsaukts.
- Sarakstā filtrs «Komisija» skaita tikai atbildīgo; termiņš redzams, kamēr nav pagājis. «Vēl nav noteikta» raksta tikai par nolasītu lapu. Pārbaudīja arī Astra 6.3 (visas 749 lapas); atradumi izlaboti.

## 2026-12-29 (2) — Likumprojektu saraksts: kvadrāti un rindas pa mēnešiem
- `likumprojekti.html`: kvadrāts = likumprojekts (483), rinda = dokuments (749: vēl 53 numuri, kas turpināti vai iekļauti citā, 171 lēmuma projekts, 42 pieprasījumi; `_fetch_bills()`, DB 29.12.). Abus skaitļus nosauc arī pēc filtra; kvadrāti ārpus filtra ir bāli.
- Rindas kārto pēc dienas Saeimā, ne mūsu ieraksta dienas; 17 dokumenti bez posma (pēc `fix_pieprasijumi_2026-12-29.py`) ir grupā «Bez sēdes datuma». Stāvokļu nosaukumi vienā vietā: `bills.BILL_STATES` (lieto arī likuma lapas).
- Visi filtri paliek; statuss, veids un biežāk grozītie likumi tagad ir izvēlnēs. Grupa atlasa pēc rindas stāvokļa: «Nav turpināti» 43 rindas, 40 kvadrāti (3 projekti ar diviem numuriem). Atteikta iekļaušana darba kārtībā nav «noraidīts». Pārbaudīja arī Astra 6.3. Tests: `test_likumprojekti_page.py`.

## 2026-12-29 — Likumu saraksts un likuma lapa: rindas kastīšu vietā
- `likumi.html`: viens kvadrāts = viens likumprojekts, krāsa = kur tas ir tagad; `likumi/<slug>.html`: pantu numuri malā, ievads, fakti, «Kas mainīsies», normas, likumprojekti. Teksts tas pats (`wiki/laws/*.md`): 647 teikumi un 1038 saites ir lapās visi (salīdzināts katrs ar uzbūvēto HTML).
- Vecais un jaunais projekta numurs ir viena rinda (`laws._law_bills`): 180 numuri → 166 projekti. «Iekļauts citā» un «Nav turpināts» ir dažādas grupas. Wiki tabula `wiki/laws/*.md` joprojām rāda katru numuru.
- 1. pants, kas tikai skaidro terminus (citātā «termins — …»), nav rindas lielais cipars; ja tas ir pati norma (Satversme, vēlēšanu likums), ir.
- «Pamatlikumi» → «Likumi»; filtrs «Ar / Bez likumprojektiem» izņemts (dzīvajā lapā tas nebija redzams: likumprojekti ir visiem 46). Galva kopīga ar `likumprojekti.html`, pārējais tur nav mainīts.

## 2026-12-28 (9) — Rutīnas 11. solis redz arī nedēļu un «Atradumus»; mirušais kods izņemts
- Ja apstiprināts nedēļas pārskats vai `analizes/<slug>` nav jaunākajā deploy vai ir labots pēc tā, solis ir `stale` un nosauc lapas. Tests: `TestDeployStep`.
- Izņemts: KNAB HTML lapu ceļš (dati kopš jūlija nāk no JSON API), matchera uzvārdu rezerves ceļš (5589 dokumentos 0 izsaukumu, kolīziju eval vienāds), `requirements.lock`.

## 2026-12-28 (8) — Likumu lapas no likuma teksta; ko Saeima lemj bez balsojuma, ielādē nonāk pats
- Operators: «var izvilkt likumus … un turpināt darboties, lai izdarītu visu, kas vēl nav labi». 33 aprīļa lapas (bez avotiem, ar nepareiziem datumiem un vērtējumu) pārrakstītas, 13 jaunas likumiem ar ≥5 projektiem. Teikums drīkst balstīties tikai uz pantu vai mūsu DB; burtiskais citāts stāv blakus, un `scripts/check_law_pages.py` to salīdzina ar nolasīto tekstu.
- Ielāde lasa arī likumprojekta lapu titania: lēmumi bez balsojuma (trūka 290), iesniedzēji (trūka 208 no 529; 6 bija nepareizi), apraksts un tēma (15. Saeimas projektiem nebija nevienam). Projekta apraksts ir tā satura balsojuma teksts; ja balsojuma nav, to raksta aģents, citādi `store` ziņo «NEPABEIGTS».
- Visiem reizē: `scripts/sync_bills_from_titania.py` (plāns, atgriešanas fails, `--apply`). Tests: `test_law_pages.py`, `test_ingest_saeima_session.py` (bez labojuma krīt), `test_bill_sync.py`.
- Neatkarīgs lasītājs (API, Opus 5.6) pārbaudīja visus 647 likumu lapu teikumus un atrada arī trīs tīši ieliktās kļūdas. Vēl divi lasītāji pārbaudīja kodu un 54 projektu aprakstus. Izlabotas 21 neprecizitāte lapās, 14 veci apraksti un kļūda, kurā balsojums par steidzamību aizsedza pašu lēmumu (4 projekti). Pievienoti 7 iztrūkstoši 20.08. sēdes projekti (16 balsojumi, divi projekti ir likumi).

## 2026-12-28 (7) — Vecās Saeimas likumprojekti nav «procesā»; likumu saites pēc pilna nosaukuma
- 79 no 176 «procesā» bija 14. Saeimas. Visi 529 Lp salīdzināti ar titania: 48 vecajiem ir jauns numurs (`saeima_bills.continues_nr`, 69 pāri), 27 nav turpināti, 3 noraidīti, 2 iekļauti citos likumos; 1030/Lp14 prezidents atdeva, tas nebija likums. Jauni statusi `iekļauts` un `nav izskatāms`; lēmumi bez balsojuma ierakstīti kā `stage_kind='decision'`.
- Joslā katrs projekts ir vienreiz (476). Posmu nosaukumi lasāmi, ne iekšējie kodi («Lm14 cits»).
- Likumprojektu likumam piesaista tikai pilns nosaukums: 30 no 109 saitēm bija nepareizas (tiesnese Mežale pie Meža likuma), 11 trūka (Satversmes lapa rādīja 0). «Pašreizējie grozījumi» 32 lapās bija aprīļa teksts, tagad ar datumu.
- Testi vairs neraksta īstajā `wiki/log-ingest/` (672 viltus rindas; «F ievākšanas žurnāls» nevarēja nokrist). Tests: `test_bill_stage_bucket.py`, `TestResolveBaseLawSlug`, `test_ingest_log.py`.

## 2026-12-28 (6) — Otrais lasītājs ir API, ne Astra
- Operators: Astra drīz vairs nebūs pieejama, tāpēc neatkarīgās pārbaudes veic caur API (Opus 5.6). Lasītājs tikai lasa, saņem avotus bez autora secinājuma, un pirms partijas nosauc summu.
- Tas ir tas pats modelis, kas raksta, tāpēc uzdevums ir atspēkot, ne novērtēt. Noteikums: `wiki/operations/deploy.md` § Preflight.

## 2026-12-28 (5) — Partiju ideoloģijas vārdi izņemti no vietnes
- Operators: «ideoloģijas vārdus izņem». «Populisms», «Prokrievisks» u. c. bija mūsu vērtējums bez avota; izņemti no `partijas.html` un partijas lapām. Kolonna `parties.ideology` DB paliek, bet to nerāda; atgriezt drīkst tikai partijas pašas formulējumu ar saiti.

## 2026-12-28 (4) — Gada lapa: pretrunas augstāk, divi balsojumi, «kas no tā iznāca»
- Operators apstiprināja: «Toreiz un tagad» uzreiz aiz valdībām; ciešo balsojumu ir divi (Satversmes grozījumi, Švinka), jo pārējie divi bija grūti saprotami procedūras lēmumi. Kopskaits paliek.
- Operators: «vai viss ir clickable un interaktīvs? Tā lai ir next level». Zāles punkti ir īsti deputāti, un 30 palicēji aizslīd uz jauno vietu; frakcijas, valdību josla, mēnešu skala, pretrunu kartītes un balsojumu punkti ir spiežami. Balsis mainīt («kas būtu, ja») neļauj: ekrānuzņēmums ar viltotu deputāta balsi maldinātu.
- Mēneša ziņai drīkst būt `talak` (kas no tās iznāca) ar savu avotu; tā mēnesis var atšķirties. Astra 28.12. pārbaudīja 57 teikumus un 370 punktus: Liepiņu frakcija izslēdza (dok. 178485), viņa neizstājās; ievada animācijas paraksts neatbilda redzamajam. Abi laboti.
- Sākumlapā saite `.hero-year` līdz `gads.LINK_LAST_DAY` (15.01.), tikai kad `GADS_PUBLISHED`. Tests: `test_year_link_waits_for_publication_and_expires`.

## 2026-12-28 (3) — Gada lapa pārbūvēta: vispirms varas maiņa, ne datubāzes skaitlis
- Operators: «izskati kritiski pats un arī palūdz Astra 6.3». Pirmā pārbūve datorā noraidīta (tukša puse ekrāna); tagad viena liela zāle ar 14./15. Saeimas pārslēgu (CSS, bez JS) un viss uz 12 kolonnām līdz navigācijas malām. Secība: Saeima, trīs valdības vienā joslā, 12 mēneši ar redzamu ziņu, ciešākie balsojumi (par, pret un atturas atsevišķi), pretrunas, skaitļi beigās. Vēl nav publicēta.
- Pretrunas ir pa vienai no katras 15. Saeimas frakcijas; renderis nosauc frakciju, kuras trūkst. Siliņas #29 izņemta: citāta pirmais teikums ir LSM virsraksts, ne viņas vārdi (dok. 33371).
- 14. Saeimas sastāvs ir no 29. oktobra, pēc vēlēšanām, tāpēc paraksts ir datums, ne «pirms vēlēšanām». Astra pārbaudīja 48 teikumus; 6 kļūdas izlabotas.
- Renderis krīt, ja mēneša ziņas pārskats nav publicēts, balsojums ir no cita mēneša vai teikums ir pretējs iznākumam. Tests: `tests/test_gads_page.py`.

## 2026-12-28 (2) — Partijas lapa: frakcijas balsis, bez svešiem tvītiem, vietas puslokā
- Partijas balsojumi ir FRAKCIJAS balsis balsojuma brīdī (`saeima_individual_votes.faction`), ne šodienas biedru (T6): MMN un GKR «50 balsojumi» bija viena cilvēka balsis no laika citur. Partijai, kurai frakcijas nav bijis, cilnes nav.
- «Pēdējā aktivitāte» izņemta: 12 no 17 lapām tā rādīja svešu `x_mention` tvītu blakus politiķa vārdam. Cilnes skaitlis ir kopskaits, ne saraksta griesti; politiķi grupēti pēc tā, kur strādā tagad, vadība pirmā.
- Balsojuma rinda sākas ar to, par ko tieši lēma («Par priekšlikumu Nr. 2 · Noraidīts»), jo virsraksts apraksta likumprojektu (T14, T20; piemērs 8887 un 8888). Neatkarīga pārbaude: Opus 5.6, 9 atradumi, 8 izlaboti.
- Partijas dome nav pašvaldība (`derive_profile_kind`, Ašeradens). Noteikumi: `ui-conventions.md` § Partijas lapa. Tests: `tests/test_render_parties_page.py`.

## 2026-12-28 — Pārskata atļauja aptver attēlu; KNAB summa un spriedžu diena ar vienu īpašnieku
- `publish_approvals.content_sha256` pārskatam ir «teksts+attēls» (`src.briefs.publish_approval_hash`): pēc atļaujas nomainīts vai pārrakstīts attēls aptur deploy. Vecās atļaujas (tikai teksts) paliek derīgas. Paplašina esošos vārtus, nav jauni; Astra 6.3 piekrita. Tests: `test_image_swapped_after_approval_blocks`.
- Partijas lapas KNAB summu dod `finanses.party_donations()` (tā pati nosaukumu karte un aprēķins kā `finanses.html`); apvienībai dalībpartijas nosauc, nepieskaita. Maksātājs = kam ir vismaz viens maksājums, ne tikai atmaksa.
- Izteikuma dienu visur dod `tension_days()`: avota publicēšanas diena LV laikā (X laiks ir UTC). `saites.html` ar nolūku rāda ierakstīšanas dienu.
- 41 pēc izlasīšanas rediģēts raksts pārlasīts: trūka 5 pozīciju, un cēlonis nav atkārtotā ielāde, tāpēc audita 2026-11-02 A3 kodu nemaina.

## 2026-12-27 (5) — Sintēzes, Tematiskās un Tendences
- Operators pēc skicēm: saraksts ar attēliem un rindas 13 rakstos; imigrācija un PISA paliek īsas ar «Īsumā». Cilnes grupē pēc `group`, rindu dod `list_line`; «Tendences» rāda izmaiņas procentpunktos, bez `chart.js`.
- Teksti pārbaudīti pret avotiem: divas API pārlasīšanas (Opus 5.6) un Astra 6.3 (24 punkti, 22 laboti). Mācība: pirms agrāka apgalvojuma atsaukšanas izlasi visu `documents.content`, ne `claims.quote` (Smiltēna 13. maija ieraksts).
- Rindkopa vai punkts nesākas ar datumu («28. maijā» lapā kļūst par «1. maijā»); saīsinājumus skaidro rindkopa «Saīsinājumi: …». Politiķu radniecību no deklarācijām neraksta arī tad, ja abi ir politiķi.
- Noteikumi: `quality-bars.md`, `ui-conventions.md`. Tests: `test_analizes_tabs.py`, `test_article_paragraphs_and_bullets_do_not_start_with_a_date`.

## 2026-12-27 (4) — «Atradumu» raksti rindās
- Operators pēc salīdzinājuma lapas (tagad, A, B): «ņemam A un būvējam, un pieliekam to, ko ieteici»; iemesls — «lai nav tāds palags» un apakšā arī papildinājumi. Visi 12 raksti pārveidoti; teikumi, saites, enkuri un attēli salīdzināti ar dzīvajām lapām, 0 pazudušu.
- Kritika: Opus 5.6 caur API par katru rakstu un Astra 6.3 par uzbūvi. No tās: atrunas aizvērtās rindas tekstā, derīgs `summary`, Ctrl+F un druka. Atceļ 24.10. vietu «Vienkāršiem vārdiem» (tagad lapā pirmā) un «Īsumā» kasti.
- Noteikumi: `quality-bars.md` (Atradumam), `ui-conventions.md` § «Atraduma» lapa rindās. Tests: `tests/test_finding_page.py`.

## 2026-12-27 (3) — «Par mums» un «Kontakti» jaunā izkārtojumā
- Operators pēc salīdzinājuma lapas: «Droši būvē». Abām lapām viens divu sleju režģis bez kastēm; «Kontakti» sākas ar kļūdas ziņošanu un pogu ar iesāktu vēstuli. Kritiķis: Opus 5.6 caur API, divas kārtas, un valodas redaktora kārta.
- Fakti «Par mums» nav mainīti; precizēti seši teikumi, izmaksas ir tabulā. Privātuma teksts tas pats.
- Noteikumi: `ui-conventions.md` § «Par mums» un «Kontakti». Tests: `test_contact_page_starts_with_error_report_and_about_columns_end_together`.

## 2026-12-27 (2) — Dienas pārskata apakša, kājene un sākumlapa
- Operators pēc salīdzinājuma lapas «jā, būvē» visiem trim. Dienas pārskatā fons un spriedzes ir savā tēmā, un aizvērta rinda rāda, kas runāja; «Plašāk» paliek tikai nepiesaistāmajam. Pārskata teksts un hešs nemainās.
- Spriedzes apraksts lapā pazūd, ja tas pats runātājs ar to pašu avotu jau ir tēmā; pilnais teksts paliek `spriedzes.html`. Sākumlapā izņemta josla «Šonedēļ» (`week_fact`) un abas diagrammas.
- Noteikumi: `ui-conventions.md` § Dienas pārskata lapa, § Chrome, § Sākumlapa. Tests: `test_background_and_tensions_move_into_their_topics`, `test_recent_briefs_are_three_days_and_the_latest_week`.

## 2026-12-27 — Nedēļas pārskats: vāka paneļi atver stāstus
- Operators: blakus tekstam nedrīkst palikt tukšums, un «telefonā vajag visu apakšu uzlabot». Katrs vāka panelis tagad ir sava stāsta durvis; attēlu augstumu nosaka atvērtais teksts. Lapas beigās «Nedēļa punktos» aizstāj «Plašāk» un «Dienu pārskati».
- Jauns obligāts lauks «Paneļi» blokā «Vizuālais brief» (`src/weekly_page.py::parse_panels`); robežas atrod `image_variants.panel_boxes`, neatbilstības gadījumā lapa rāda veselu vāku. Noteikumi: `ui-conventions.md`. Tests: `test_cover_panels_open_their_story_and_leave_no_hole`.

## 2026-12-26 (4) — Nedēļas pārskats: attēls lapā un skaitļu grafiks
- Operators pēc A/B bildēm īstajā lapā: apstiprinātais attēls atgriežas blakus galvenajam stāstam, pretruna, puslokis vai grafiks iet zem tā pilnā platumā; bez attēla objekts stāv blakus. Atceļ ieraksta (2) «bez ilustrācijas lapā».
- Trešais objekts `<!-- SKAITĻI: … -->` (tikai galvenajā stāstā): glabāšana atsaka skaitli, kura nav avota `documents` tekstā, un rindu summu virs kopskaita. Tests: `test_weekly_stories_e2e.py`.

## 2026-12-26 (3) — Nedēļas pārskata pārbaudes pēc ģenerālmēģinājuma
- `quality_checks.py --note` nedēļas pārskatam pretrunas un C2 skata visu nedēļu (līdz tam vienu dienu: 8 no 60 rindām), noklusējuma diena ir svētdiena; jauna rinda «Visvairāk runāja» salīdzina ar skeletu. `weekly_brief_words.py` nosauc pazudušu «Skaitli» un avotu divās sadaļās.
- Glabāšana prasa precīzu `topic`, pirmdienas sākumu un dienu saites nedēļas robežās. `adjacent-surname-repetition` neskaita avotu iekavas.
- Norādēs: «Ko gaidīt» ir tikai pārskata stāstu turpinājumi (parasti 3–6), ne visi DB datumi; persona ar amatu katrā stāstā; pie kritikas arī kritizētā nostāja. Mēģinājums un Astra 6.3 pārbaude: `.scratch/gm/`.

## 2026-12-26 (2) — Nedēļas pārskats: viens galvenais stāsts, pārējie rindās
- Operators pēc skices (Opus un Astra 6.3 kritika): viens virsraksts un ievads, galvenais stāsts ar vienu objektu vai bez tā, pārējie atveramās rindās, «Ko gaidīt» kā datumu tabula; bez ilustrācijas lapā, skaitļu kastītēm un koalīcijas joslas. 700 vārdu minimums atcelts.
- Formu glabāšanai, renderim un skaitītājam sadala viens `src/weekly_page.py`; objektu, ko lapa nevar parādīt, atsaka gan glabāšana, gan `approve_publish.py`. Kods objektu pats neizvēlas (T14). `src/graphics/weekly_chart.py` izņemts.
- 33 agrākie pārskati paliek vecajā izskatā; saturs un hešs nemainās. Noteikumi: `ui-conventions.md` § Nedēļas pārskata lapa. Tests: `test_weekly_stories_e2e.py`.

## 2026-12-26 — Raksta galva: virsraksts, ievads un vāks vienā ekrānā
- Operators: vāks aizņēma visu pirmo ekrānu 26 analīžu, atradumu un sintēžu lapās; pēc paraugiem «zīmējumā dīvainas brīvās vietas», grafikā «divi uzraksti viens pēc otra» → uzlabotajam «jā». Zīmējums tagad tikpat augsts kā teksts blakus, datu vākam lapā izgriezts logo un virsraksts.
- Jauni frontmatter lauki `lead` un `cover` (`src/render/article_cover.py`); noteikumi: `ui-conventions.md` § Raksta galva. Tests: `test_article_cover.py` (aizstāj `test_atradums_mob_cover.py`).
- `lead` maina atraduma failu, tāpēc 14 lapām (11 atradumi, 3 analīzes) pirms deploy vajadzēja jaunu `approve_publish.py` apstiprinājumu.
- Trīs sintēzēs NA bija nosaukta par koalīcijas partneri 2026. gada martā–maijā (valdībā bija JV, PRO, ZZS); izlabots ar «Labojums» piezīmi. Pagātnes statusu ņem no `coalition_at()`, ne no šodienas.

## 2026-12-25 (3) — Dienas pārskats datorā: ziņas pilnā platumā, pretruna pirms skaitļiem
- Operators pēc bildēm izvēlējās B: attēla dienā «Vēl šajā dienā» iet pilnā platumā zem teksta un attēla, balsojuma dienā paliek kreisajā kolonnā. Pretrunas stāv pirms «Visvairāk runāja», balsojuma paraksts virs pusloka. Noteikumi: `ui-conventions.md` § Dienas pārskata lapa.
- Pirmā punkta ievads vairs neatkārto «Galveno tēzi» (`.claude/agents/brief-writer.md` 27. punkts); attiecas uz nākamajiem pārskatiem. Tests: `test_daily_page_through_the_real_renderer`.

## 2026-12-25 (2) — Partiju finanses: lapa no datubāzes, bez secinājumiem par cilvēkiem
- Operators pēc parauga: «jā, būvē pēc parauga un atjauno KNAB datus bet vispirms izskati kritiski pats un ar astra 6.3». Roku rakstītā lapa izņemta; 9 «atklājumi» neturējās pretī avotam ([audits](../docs/audits/2026-12-25-finanses.md)).
- Lapā ir tikai KNAB skaitļi: radniecību, koordināciju un «bankrotu» neraksta, atmaksātais ir atņemts, trūkstošs skaitlis ir «–», ne 0. Kods `src/render/finanses.py`, domēns `finanses`; no partiju lapām izņemti «Brīdinājumi». Tests: `test_render_finanses.py`.
- KNAB ielāde aizstāj visu ziedojumu tabulu, nevis sapludina, un nepilnu atbildi atsaka; ziedotājus ar politiķiem automātiski vairs nesasaista (`knab-guide.md`). Tests: `test_knab.py`.

## 2026-12-25 — Profilu saraksts: rinda uz cilvēku kastītes vietā
- Operators pēc parauga («izskati kritiski ar astra 6.3 un tad sāc»): 269 kastītes un sānu josla → rindas ar izvēlnēm. No saraksta izņemts X konts, dokumentu skaits, avota saite un kopskaitļi; tie ir profilā.
- Secība pēc noklusējuma: pozīciju skaits (agrāk pēdējā aktivitāte). Noteikumi: `ui-conventions.md` § Personas lapa. Tests: `test_search_fold.py::profili`, `test_personas_v2.py`.

## 2026-12-24 (4) — Sarkanajam tekstam savs tonis, visi burti `rem`
- Tumšajā tēmā saites zem peles bija #B71C1C uz tumša fona (2,2–2,9:1). Tekstam tagad ir `--accent-highlight-text`; `--accent-highlight` paliek malām un pildījumam. Gaišajā tēmā tonis nemainās.
- `font-size` stilos ir `rem`, ne px (izņēmumi: SVG un tāfeles); 200 % tekstam robežas ir `em` vai konteinera `rem`. Noteikums: `ui-conventions.md` § Tēmas. Tests: `test_homepage_links_readable_on_hover_and_text_follows_reader_size`.

## 2026-12-24 (3) — Raksta autoru piesaista arī pēc virsraksta sākuma
- «Vārds Uzvārds: …» virsraksta sākumā dod `subject` saiti, ja vārds precīzi sakrīt ar vienu izsekotu personu un neviens `negative_patterns` paterns nav tekstā. Iestādes un vārds citur virsrakstā neder (T1). Kods: `src/matcher.py::_match_author_from_title`, tikai jaunu rakstu ielādē (`src/ingest.py`). Tests: `test_article_author_named_only_in_title_is_linked`.
- Šaubu risināšanai sarunu līdz sākumam nolasa ar `fetch_tweets_by_ids()` (kopš šodienas izlaiž apturēto X kontu); 24.12. tā atrisināja 12 no 16 `NEEDS_REVIEW`.

## 2026-12-24 (2) — Balsojumu lapa: sēdes protokols, viena rinda uz jautājumu
- Operatora lūgums uztaisīt sadaļu labāku. Lapu atver pēdējā sēde, sadalīta pēc iznākuma; 17.12. sēdes 113 balsojumi ir 36 rindās. Noteikumi: `ui-conventions.md` § Balsojumi. Publicēta tajā pašā dienā (deploy `e7093d69`).
- Secība sadaļā ir skaitlis (mazākās puses balsis), tāpēc «svarīga balsojuma» definīcija joprojām nav pieņemta (`backlog/vietne-ui.md`, Bloks 3).
- «Dalījās» vairs neskaita «nebalsoja»: tādu balsojumu ir 1488, ne 3035; 1 209 no agrākajiem neviens zīmētajā frakcijā nebija balsojis citādi (skaitīts visā `balsojumi-matrica.json`).
- No galvenes izņemti skaitļi «Pieņemti / Noraidīti / Cits iznākums / Pēdējā nedēļā»; paliek kopskaits. Tests: `test_balsojumi_{readability,seats,vote_deeplink,url_filters}.py`.

## 2026-12-24 — Dienas pārskats: galvenā ziņa ar balsojumu, pārējais atveramās rindās
- Operatora lēmums pēc skices («jā, būvē dienas pārskatu pēc skices»). Lapu saliek `src/render/daily_brief.py` no gatavā HTML; glabātais teksts un publicēšanas hešs nemainās, tāpēc jaunais izskats attiecas uz visiem 261 dienas pārskatiem.
- Balsojuma attēlu liek marķieris `<!-- BALSOJUMS: id | teikums -->` (`brief-writer.md` 26. punkts) vai vienīgais saturiskais balsojums, ko citē galvenā ziņa; priekšlikumi un procedūra automātiski neder (T14). Likumi: `ui-conventions.md` § Dienas pārskata lapa. Tests: `tests/test_daily_brief_page.py`.
- `zinas.html` nes 100 jaunākās publikācijas, pārējās `data/zinas.json` (telefona simulācijā 7 s → 1 s). Gada lapa `2026.html` ir gatava, bet izslēgta: `GADS_PUBLISHED = False` (`src/render/gads.py`).

## 2026-12-23 (3) — «Laimes liešana»: `laime.html` ar īso adresi `/laime`
- Operatora lēmums: svētku lapa dzīvo atmina.lv. Politiķu citātu tajā nav, datubāzi tā neizmanto; apzināti bez vietnes izvēlnes un kājenes.
- Avots ir atsevišķs projekts; `curated/atmina/laime/` un `laime.html` ar roku nelabo, bet aizstāj ar jaunu komplektu (failiem ir `?v=` pēc satura).
- Sākumlapā uz to ved alvas piliens «Izlej laimi» tikai 23.12.–6.01. (`LAIME_LINK_DATES`, `src/render/_common/constants.py`); tests — `tests/test_index_entry_points.py`.
- `/laime` rinda `assets/_redirects` paliek, kamēr lapa ir dzīva: adrese ir ierakstīta bildēs, ko cilvēki sūta tālāk.

## 2026-12-23 — Partijas programmas solījums drīkst būt politiķa pretrunas viena puse
- Operatora lēmums. Līdz šim vajadzēja paša vārdus. Noteikumi: `.claude/agents/contradiction-hunter.md` Step 1 4. punkts; latiņa — `quality-bars.md` § Pretruna; smaguma griesti pie >80 % frakcijas nemainās.
- Kods (`src/contradiction_check.py`) atsaka citas partijas programmu, divus solījumus vienā pārī un tekstu, kas nepasaka «programma». Lapā puse saucas «Partijas programma», pāris — «Solījums pret balsojumu» (`src/contradiction_labels.py`). Tests: `tests/test_check_contradiction.py`.

## 2026-12-23 (2) — Mednieka saraksts rāda procedūras ķēdes; X atbildes ņem visu lapu
- `shortlist()` zem katras pozīcijas liek atsevišķu bloku «TIKAI PROCEDŪRA (T14)», līdz 5 ķēdēm (operatora «droši vari darīt»). Mērs: pretrunas #89 pozīcijai tagad redzamas visas četras agrāk neredzētās Satversmes ķēdes (836, 826, 977/Lp14, 51/Lp15). T14 nemainās: tā nav balss pēc būtības.
- X partija ņem visu pirmo atbilžu lapu (`limit=40`), ne 10 jaunākās; pieprasījumu skaits tas pats (`src/x_scraper.py::fetch_all_x_accounts`).
- Sākumlapas 28 dienu līkne stenogrammas pozīcijas skaita sēdes dienā. Katrai galvenajai lapai ir savs apraksts (`tests/test_page_descriptions.py`).

## 2026-12-22 (2) — Testi divās daļās; `find_inversions` prasa runas aktu
- `check.sh` testus laiž caur `scripts/run_tests.py`: pārlūka faili secīgi, pārējie ar 2 darbiniekiem, kopā 3 procesi (vairāk neļauj atmiņa). Krīt arī tad, ja kāds tests nav izpildīts vai pārlūku palaiž otrajā daļā. `CHECK_PYTEST_WORKERS` lielāks par 2 vairs nedarbojas; `0` = secīgi. Kopš 23.12. sintēžu attēlu variantus testos saspiež vienreiz (`tests/_image_variant_cache.py`): bija 301 no 766 testu procesora sekundēm. Pārskatā dzēsti 19 dublikāti (316 mutācijas, nevienu nenoķēra tikai kāds no tiem).
- `speaks()` (`src/quoted_speaker.py`): vārds tajā pašā teikumā ar runas verbu un ne aiz «, ka»; politiķa paša tvītā runā autors. «Iepriekš paudis» skaitās tikai subjektam: pie pieminētā pozīciju deva 4 no 88 pāriem. Skaitļi un vaicājums: `.claude/references/audit-integrity/bazes-linijas.md` § 12./15.
- Vektoru audita slieksnis pilnajā režīmā (`--all`) ir 0,999999, ne 0,9999: tas palaida garām 36 no 300 vienas galotnes labojumiem.

## 2026-12-22 — 21 operatora lēmums: stenogrammas rutīnā, VAD paterni, pretrunas #13 un #34
- **Stenogrammas (D fāze):** rutīnas solis 2e (`src/routine.py::_check_transcripts`); sēdes pozīcijas dienas pārskata skeletā nonāk tikai sēdes dienā, nekad apstrādes dienā (`src/briefs.py::_NOT_TRANSCRIPT_SQL`, `tests/test_transcripts.py`). Simulācija ar 10.12. sēdi: 71 pozīcija pirms, 0 pēc, citas nezūd.
- **VAD paterni:** 11 iestāžu paterni pārcelti uz `vad_negative_patterns`; `negative_patterns` ir tikai ziņu vārdabrāļiem. `declaration_kind` kartējums ir viens: `norm_declaration_kind()`.
- **Pretrunas:** #13 atsaukta — vispārīga retorika nav izteikums par balsojuma jautājumu; #34 pazemināta uz `minor_shift`, tajā pašā dienā atsaukta kopā ar #8 (tas pats 929/Lm14; `scripts/_fix_pretrunas_8_34_548280_2026_12_22.py`).
- **Iesniedzēji:** titania rakstību («Valsts Prezidents», komati) pielīdzina `canonical_submitter()`; statusi un pierādījumi — `docs/arhivs/handoffs/HANDOFF-2026-12-22-lemumi.md`.

## 2026-12-19 — Statistikas lapas: salīdzinājums ar gadu iepriekš, bez vērtējuma krāsām
- Katrs rādītājs salīdzināts ar to pašu periodu gadu iepriekš; mērvienību nosaka `cfg["change"]` (`src/csp/tables.py`): procentu rādītājiem — procentpunkti, saldo — punkti. Iemesls: lapā stāvēja «−23,5 %» inflācijai, kas nokrita no 3,4 % uz 2,6 %. Zaļais un sarkanais izņemts: vietne nevērtē, vai skaitlis ir labs.
- IKP pieaugums ir salīdzināmajās cenās, valsts parāds — % no IKP, «Uzņēmēju konfidence» ir tikai rūpniecība, tāpēc pārsaukta. Lapa lasa vienu `breakdown`; papildu sērijas ir `cfg["extra"]`.
- Grafikos ir visas valdības un Saeimas vēlēšanas sērijas laikā vai nevienas — daļējs saraksts piedēvētu līkni nosauktajām (`data/events.yaml`, avoti turpat).
- Dati paši neatjaunojas (operatora lēmums par ieplānotu ielādi paliek): rutīnas statuss tikai pasaka, kuriem rādītājiem CSP ir jaunāki dati (`src/csp/freshness.py`); `--apply` un deploy ar operatora «jā».

## 2026-12-19 (2) — Statistikas lapās bloks «Ko saka politiķi»; lapas vairs nav iesaldētas
- Vārdu likums tikai atrod kandidātus, lapā iet tikai pārskatītie (operatora lēmums). Iemesls: no 43 pozīcijām, ko likums rādītu viens pats, neatkarīgs pārbaudītājs par rādītāju skaidri atzina 19. Kritērijs — `src/csp/positions.py`; lēmumi ar iemeslu — `data/statistika_pozicijas.yaml`; nepārskatītos rāda `scripts/statistika_pozicijas.py`.
- Līdz 5 jaunākajām gada laikā, viena no politiķa, mazāk par 3 → bloka nav. Stance maiņa atver pozīciju pārskatīšanai no jauna (hešs).
- `curated/atmina/statistika*` izņemts: pozīcijas mainās katru dienu, tāpēc lapas renderē domēni `statistika` un `pozicijas`.

## 2026-12-18 (2) — 03.12. un 10.12. stenogrammas apstrādātas; #92 un #94 publicētas
- 106 runātāju pāri, 130 pozīcijas (`claims` ar `document_id IN (179461, 179972, 185758)` un `id >= 777830`). Dienas pārskatā neviena: 10.12. ir 8 dienas vecs, logs ir 7. Jo ātrāk pēc sēdes stenogrammu apstrādā, jo lielāks plūdu risks — pirms pārskata pārbaudi skeletu.
- Pretrunas #92 (Vītols) un #94 (Tavars) publicētas ar operatora izvēli (`scripts/_publish_contradictions_92_94_2026-12-18.py`, deploy `6c2cc3e5`); #93 (Melnis) paliek `confirmed=0`.

## 2026-12-18 — Pārbalsotie balsojumi glabājas; #90 un #91 publicētas
- 17.12. trūka divu pārbalsoto pirmo mēģinājumu (darba kārtībā 164, DB 162); ielādēti pēc precedenta 6954 ar `result=NULL` (`data/rollback_revotes_2026-12-17.sql`). Dzīvās sēdes paritāti atkārto pret `nr=` darba kārtību (`backlog/saeima.md`).
- `fix_parentid_vote_urls.py` nelabo `contradiction_sources.url`; pēc labojuma pārbaudi to tabulu atsevišķi.
- `Valdis Kārkliņš` → `_FULL_NAME_ONLY` (`src/matcher.py`; operators «noņem kailo Kārkliņš»): kailo uzvārdu matcher pats pievieno, tāpēc `name_forms` izņemšana neko nedotu. Simulācija (`.scratch/parentid-2026-12-18/karklins_sim.py`): no 38 saitēm zūd 0, 10 vārdabrāļu doki vairs nesaistās; `eval_matcher_collisions.py` vārti izturēti.
- Pretrunas #90 un #91 (Šuvajevs) publicētas ar operatora «Ok, jā» (`scripts/_publish_contradictions_90_91_2026-12-18.py`, deploy `b31774b8`).

## 2026-12-16 — Misijas vēstule ministram ir premjera pozīcija (operatora lēmums)
- Izņēmums 2026-11-03 noteikumam «paraksts zem iestādes dokumenta nav runas akts»: 16 pozīcijas no 11.–14.12. paliek, jaunas glabā. Rīkojums bez paša vārdiem joprojām nav pozīcija. `.claude/references/claim-extractor/sloti.md`.
- Pretruna #88 (Kulbergs, «Telia» daļas) publicēta un aizstāj #86, kas paliek `confirmed=0`; abas kopā nepublicēt.

## 2026-12-15 — nra.lv «Lasi arī:» astes vairs neglabā
- Ielāde nogriež raksta beigu rindu «Lasi arī:» un līdz sešām rindām aiz tās (`src/ingest.py::_READ_ALSO_TAIL`): svešo rakstu virsraksti piesaistīja politiķus, par kuriem raksts nav (T1).
- Glabātie dati: 331 doks ar asti, 328 nogriezti (3 bez astes sakrīt ar tvnet kopiju, `content_hash` ir UNIQUE), dzēsta 31 saite, nevienai nebija pozīcijas (`scripts/fix_nra_lasi_ari_2026-12-15.py`, rollback `48ab1c4e5`, pārbaudīts uz DB kopijas).
- `format_context_note()`: teksts pēc «Tendence (…):» sākas ar lielo burtu, «airBaltic» virsrakstā paliek ar mazo. Jau formatētos pārskatos glabātais teksts nemainās.

## 2026-12-13 — Rutīnas atsākšana un avoti
- Nepilnīga X profila ielāde vairs nedod pilnu segumu. `--retry-x-profiles` atkārto izlaistos kontus un piesaisti (`tests/test_morning_ingest.py`).
- `scripts/routine_status.py` sasaista korektūru ar pārskata versiju un rāda nākamo soli. Nedēļas darbi ir atgādinājumi. `retweet_author` un `check_brief_draft.py` dod norādes pārbaudei.
- `contradiction_sources` saglabā ārpus abu pozīciju avotiem citētos fragmentus atkārtotai pārbaudei. Apstiprinātai pretrunai lapā pievieno avota saiti.

## 2026-12-12 (6) — Dienas rutīnas pārbaudes
- X pieminējumu ielādē tukša atbilde pirms filtrēšanas ir kļūme, automātiska pāreja uz sekoto kontu ierakstiem ir daļējs rezultāts. Abi redzami kopsavilkumā un žurnālā. X lapā pie nedēļas salīdzinājuma ir brīdinājums arī tad, ja kādā no abām nedēļām pārbaudīti tikai sekoto kontu ieraksti (`tests/test_morning_ingest.py`, `tests/test_render_x_author_role.py`).
- `src/routine.py` 2. solis un operatora panelis ievēro plkst. 05.00 robežu. Solis 2d pirms dienas pārskata apstiprināšanas pārbauda katras jaunās pozīcijas ID pret neatkarīgā vērtētāja atskaitēm, arī pēc vēlākas pozīciju pievienošanas (`tests/test_routine.py`).

## 2026-12-12 (5) — Wiki partiju skaitļi tikai aktīvajiem biedriem; `wiki/` pārģenerēta (operatora «jā»)
- **Lēmums:** partijas lapā un `partijas.md` pozīcijas, pretrunas, Par/Pret/Atturas, populārākie politiķi un tēmas attiecas uz tiem pašiem aktīvajiem profiliem (`relationship_type != 'inactive'`), kurus rāda biedru saraksts. Balsis ir pašreizējo biedru individuālās balsis visā periodā, ne frakcijas nostāja balsojuma dienā (T6). Tests `test_party_biedri_list_stays_in_sync`.
- Saglabātai tēmas lapai bez `claims` metadatus pārrēķina uz nulli, tekstu neaiztiek. `CLAUDE.md` 11. punkts: viens X konts ir parastais gadījums, izņēmumi `BACKLOG.md` § Ne-darīt.
- `wiki/` pārģenerēta no DB momentuzņēmuma 2026-12-12: 35 tēmas, 269 profili, 18 partijas — 0 nesakritību pret SQL; 175 daļēji ģenerētās lapās manuālā teksta atšķirību pret `HEAD` nav; lint 0. Publiskais spogulis NAV sinhronizēts.

## 2026-12-12 (4) — `wiki_sync()` vairs nedzēš tēmas lapu ar manuālu tekstu
- Ja tēmai pazūd pēdējā `claims` rinda, lapu izņem tikai tad, ja tajā ir vienīgi ģenerētie metadati. Lapa ar tekstu zem tiem (šobrīd viena: `topics/degviela-un-energetika.md`) vai bez nolasāmiem metadatiem paliek, un rezultāts to nosauc `topics_kept_manual` (arī `logger.warning`); tās metadati paliek pēdējās sinhronizācijas stāvoklī.
- Tests `test_wiki_sync_prunes_topic_page_when_claims_gone` (bez labojuma krīt: visas trīs lapas izdzēstas). `src/wiki.py`.

## 2026-12-12 (3) — Wiki indeksi: tikai publicētās pretrunas, tēmu tabulā bez dubultas skaitīšanas
- Četri indeksi (`index.md`, `personas.md`, `partijas.md`, `temas.md`) skaita tikai `confirmed = 1`, kā lapu metadati kopš 2026-11-14 (2). `_build_topics_index` pozīcijas un balsis saskaita atsevišķi no pretrunām: vecais `claims LEFT JOIN contradictions ON topic` pavairoja rindas.
- Sākumlapā «Saeimas balsojumi» → «deputātu balsis Saeimas balsojumos» (`claims` ar `claim_type='saeima_vote'`); mērvienības paskaidrotas «Saucēji» rindkopā un tēmu indeksa piezīmē.
- Tests `test_wiki_frontmatter_counts_only_published_contradictions`: 5 mutācijas, katra atsevišķi to gāž. DB kopijā 2026-12-12: 35 tēmas, 269 profili, 18 partijas — 0 nesakritību pret SQL; sākumlapā 40 pretrunas (`SELECT COUNT(*) FROM contradictions WHERE confirmed=1`), agrāk 66.
- **Nav izdarīts:** repozitorija `wiki/` un spogulis nav pārģenerēti; partijas lapa skaita arī neaktīvos biedrus, indekss tikai aktīvos (`docs/plans/archive/2026-12-12-wiki.md` § E.1).

## 2026-12-12 (2) — Telefona izvēlne ekrāna augstumā, lapa aiz tās stāv (operators: «dari tālāk… smooth un seksīgi»; `ecf1ea360`, deploy `2c62dcde`)
- Cēlonis «neritinās»: `max-height: calc(100vh - 56px)` — ar redzamu adreses joslu 100vh (869) > ekrāns (813). Tagad ≤960 px izvēlne `100dvh − --nav-block-size`, `overscroll-behavior: contain`, lapa aiz tās `html:has(.nav.nav-open)` + `inert` (pozīcija saglabājas). Pixel 9a dzīvajā vietnē: apakšmala = ekrāns abos joslas stāvokļos, `scrollY` nemainās.
- Mana 12.12. kļūda: datora `:hover/:focus-within/.is-open` atvēršana tagad tikai ≥961 px — telefonā «Vairāk» divās kolonnās jebkurā stāvoklī; «Vairāk» telefonā ir virsraksts, ne mirusi poga.
- Telefonā: meklētājs augšā (16 px), apakšā aiz līnijas «Par mums», «Kontakti», «Atbalstīt» (10.12. audits; «Atbalstīt» nav izcelts); visām saitēm 15 px mono, 44 px, teksts uz logo līnijas; atvēršana 180 ms. Dators pikseļprecīzi nemainīgs (16/16 skati).
- Tests `test_phone_menu_keeps_two_columns_reaches_everything_and_holds_page` (sarkans ar veco CSS: viena kolonna, mirusi poga, lapa ritinās); bāzlīnijas 152/152 (`46f2e1046`).

## 2026-12-12 — Pretrunu lapas: virsraksts, konteksts zem pusēm, birka = smagums; telefona izvēlne (operatora «jā», variants A; deploy `88adf026`)
- `headline` redzams visur (detaļlapā lapas h1, sarakstā virs izvilkuma, profilā, sākumlapā, tēmā); konteksts `prv2_card` zem abām pusēm (sākumlapas lielajā kartītē paliek 09-05 T1 secība). Telefonā abas puses sākas augstāk: 390 px mediāna −103 px, 320 px −85 px (40/40 lapas, `.prv2-pane-old` top, pirms/pēc).
- Birka visās HTML virsmās = smagums (`badge_label` = `severity_lv`, sakrīt ar saraksta filtriem); kategorija paliek pušu etiķetēs «Vārdi»/«Darbi» un OG kartītē. Aizstāj 10-23 «Vārdi pret darbiem» birku profilā (`test_profile_contradiction_labels.py`).
- «ΔT 16d» → `lv_after_gap` «pēc 16 dienām» (no 2 gadiem — gadi, arī OG `lv_gap_label`); «Pašlaik» → «Vēlāk» (`test_lv_card_date_labels`).
- Telefona izvēlnē «Vairāk» divās kolonnās: «Atbalstīt» bija 874 px dziļumā aiz 844 px ekrāna (`test_phone_menu_shows_support_link_without_scrolling`, sarkans ar veco CSS).

## 2026-12-11 (4) — Atbalsta skaitļi eiro, klāt novembris; postos pēdiņas „šādas“ (operatora lēmumi)
- Izmaksas „ap 200 €“ (agrāk „vismaz 200 $“; ECB 10.12.: 184 €), saņemts pēc Patreon maksām: oktobrī 10,10 €, novembrī 10,45 € (Patreon → Finalized earnings). Viss `templates/_support_facts.html.j2`; jaunu mēnesi pieliek sarakstā `received`. „Par mums“ tagad summas nosauc pati. Deploy `0b97977c`.
- X/FB/Reddit tekstos un attēlos pēdiņas „šādas“ (`/social-thread` § 3); vietnē un DB paliek «…», jo citātu pārbaudes atpazīst tikai tās.

## 2026-12-11 (3) — Spriedzes: viens ieraksts par vairākiem politiķiem = viena rinda (operatora «jā»)
- Lasītājs X norādīja, ka teikums pārskatā atkārtojas (#832/#833). DB paliek rinda katram pārim (profili, saišu karte); `generate_daily_brief` apvieno rindas ar vienu tipu, autoru, tēmu, tekstu un avotu, mērķus raksta ar komatu (`tests/test_briefs.py`).
- Vēsturē tādas bija 2 grupas no 809 rindām (`GROUP BY source_pid, source_url, description HAVING COUNT(*)>1`): pārskati #937 un #813 laboti (`data/rollback_qr_fixes_*_spriedzes-viena-rinda.sql`), deploy `01b103e0`. `spriedzes.html` rāda kartīti katram pārim, kā līdz šim.

## 2026-12-11 (2) — Balsojumu kopsavilkumi vienkāršā valodā: noteikums, vārti, 84 pārrakstīti (operators «salabo»)
- Noteikums vienuviet: `saeima-tracker.md` 3.B 5. punkts — pirmais teikums saka, kas mainītos un kam; līdz 30 vārdiem; iesniedzējs un «Šis balsojums izšķīra tikai to, vai …» beigās. Projekts līdz pieņemšanai — vēlējuma izteiksmē («varētu»), jo tas pats teksts stāv arī zem «Noraidīts».
- Vārti `src/saeima/summaries.py` (pirms 3.C, Step 5, `/saeima-ingest` a4): vecajiem tekstiem krīt 82 no 84 balsojumiem, jaunajiem 0 (`votes_summary_readability(db, '2026-12-03' | '2026-12-10')`: saucējs 43 un 41). Redz tikai formu, ne patiesumu.
- Dati 03.12. un 10.12.: 84 `summary` + 7646 `saeima_vote` stances (`scripts/fix_vote_summaries_plain_2026-12-11.py`, rollback pārbaudīts uz kopijas). Fable 5.2 trīs pieprasījumi; katrs teksts pret dokumentu, tad neatkarīgs Opus lasītājs — 13 faktu un nosacījumu labojumi. Vecie teksti bija izlaiduši, piem., apgādājamā atvieglojuma ierobežojumu (28/Lp15).
- LIVE 11.12. (operatora «publicē»): deploy `4fd7e1ce`, dzīvajā `balsojumi-matrica.json` jaunie 84/84. Vecākos nelabo bez operatora: pirms 03.12. garš teikums 1739 no 7980, 15. Saeimā 22 no 33.

## 2026-12-11 — Atbalsta ceļš un «Par mums» publicēti (operatora «jā»; `cb63c24c4`, deploy `11ff2651`)
- Kājene, Kontakti un izvēlne «Vairāk» ved uz `atbalsts.html` (īsi `atmina.lv/atbalsts`), ne pa taisno uz Patreon; poga ved uz `atbalsts.atmina.lv/membership`, jo Patreon sākumlapā galvenā poga ir «Join for free» un 3 € nav redzami. Patreon domēnu nepāradresē.
- Atbalsta teikums pārskatā stāv vienreiz, aiz ievada sadaļas vai pirms «Īsumā» (`blog._place_support_line`), «Atradumos» beigās. Nekad politiķu profilos, pretrunu lapās un sākumlapas saturā: blakus vienam uzvārdam tas grauj uzticēšanos neitralitātei.
- «Par mums» ir viens panelis; augšā saite uz atbalsta lapu, ne poga (operatora izvēle). Summas tikai `templates/_support_facts.html.j2`; pārējo «sedzam paši».
- Slēdzis `ATBALSTS_PUBLISHED` izņemts; testi `tests/test_atbalsts.py`. Pārskats: `docs/audits/2026-12-10-fable-parskats/`.

## 2026-12-10 (2) — Fable pārskata kļūdas; balsojumu un dokumentu vektori izņemti (operatora «jā»)
- **X kursors:** ID salīdzina kā skaitli; jaunais kursors = lielākais no esošā un laika joslas ID, atbildes to nebīda; rokturis X adresē neatkarīgi no burtu lieluma (`tests/test_x_cursor.py`). Cēlonis nebija piesprausts ieraksts: 18 ciparu «972…» kā teksts ir «lielāks» par «2130…», tāpēc 2018. gada tvīts izgāja kā jauns un kļuva par kursoru. Datus ar roku nelabo — kursors sakārtojas nākamajā ielādē.
- **Ielāde nepazaudē klusi:** «konfidenciāli» atmet tikai kā zīmogu (lielie burti, pirmās 500 zīmes); katrs atmetums skaitīts `logs.details.rejected`; RSS ievads glabātu rakstu nepārraksta (`lede_only`); pēc 3 neveiksmēm izslēgts avots katrā ielādē rādās kā neveiksme (`tests/test_ingest_rejections.py`). Pieminējumos der tikai vesels `@rokturis`; 17 vecas aplamas saites noņemtas (`data/fix_mention_handle_prefix_2026-12-10.sql`).
- **Vektori:** aizstāj 21.08. «vēsturiskie vektori paliek» un § Ne-darīt 25. `scripts/shrink_vectors.py`: 3,3 → 1,7 GB, meklēšana 1 930 → 35 ms, atbildes identiskas 300/300 (kopijas mēģinājums; dzīvā DB 15:01, `logs.action='shrink_vectors'`, kopija pirms tam `D:/atmina-backups/atmina-2026-12-10`). `claim_vectors` glabā tikai ne-balsojumu rindas (14 074); `document_chunks` iesaldēts. Partiju solījumu ranžētājs balsojuma vektoru rēķina pats; audita 13. pārbaudes kontrole tagad ir 25 pozīcijas (`data/vector_control_positions.ids`), jo agrākā bija balsojumi.
- **Deploy karogi** (operatora «jā»): `--no-output-check` izlaiž tikai atsauču pārbaudi; publicēšanas atļaujām un radinieku vārdiem atsevišķs `--no-publish-gate` (`tests/test_deploy_script.py`).
- Izņemts: `insert_chunks`, `search_similar`, `embed_document`, `retrieve_context(query=)`, `lemmatize` + `simplemma`, mirušais `reply_strategy` zars.

## 2026-12-10 — Rutīnas laika uzlabojumi A–D (operatora «jā»; `fdacd5b3a`, `998e2d1c8`)
- A: `check.sh` iet viens pats, arī bez `@quality-reviewer` (10.12. 00:40 paralēli → 24 failed + 8 errors, «VirtualAlloc failed»); tā vieta — pēc 1. QR kārtas un attēla, reizē tikai orķestratora labojumi (`dienas-rutina.md` tabula).
- B: `src.lv_style.long_sentences()` (teikums >30 vārdiem, QR § H) — melnrakstiem pirms glabāšanas un `store_tension()` stderr brīdinājums; nav `lint_lv_style` likums. Kopš 25.11. atzīmē 13/95 spriedzes un 6/42 piezīmes (`political_tensions`/`context_notes` ar `created_at >= '2026-11-25'`).
- C: `apply_brief_fixes.py` dienas pārskatam drukā «piezīmes N/N, spriedzes M/M» pēc plānotā teksta un pēc `--apply`; pārskatos #874–#930 0 viltus trauksmju (42 piezīmes, 101 spriedze).
- D: `x_mentions` retvīta tekstu ņem caur `x_scraper._tweet_text`, tāpēc `content_hash` sakrīt ar laika joslas dokumentu. Kopijas bija tikai `timeline` dienās: 13.11. 151, 09.12. 76 (`x_mention` ar tādu pašu `source_url` kā `twitter` rindai); esošās atstātas. `insert_document`: pieminējumu ceļa tīrs retvīts pievienojas glabātajam RT dokumentam kā `mentioned` (kā laika joslas ceļš).

## 2026-12-08 — Projekta pārskats: dienas rendera noklusējums, 10. soļa nozīme, trīs jauni vārti
- Pamatojums un lēmumu saraksts: `docs/audits/2026-12-08-projekta-parskats/README.md`. Cēlonis: 06. un 07.12. šaurais renders (`dashboard,blog,static,politiki`) atstāja live bez divu dienu pozīcijām, un 10. solis rādīja ✓ (`pozicijas-data.json` mtime 06.12. 08:28 pret `SELECT MAX(created_at) FROM claims WHERE claim_type='position'`).
- `/dienas-rutina`: dienas rendera noklusējums `blog,dashboard,static,politiki,pozicijas,temas,spriedzes,saites,x,zinas`; `src.routine._check_generate` rāda `stale`, ja pozīciju datu lapa vecāka par jaunāko pozīciju (`tests/test_routine.py`). DB kopijas brīdinājums no 7. dienas.
- `/saeima-ingest` vārti «e»: `audit_integrity.py --only 14` = 0 (katrai balsij ir pozīcija). `scripts/apply_stance_fixes.py` atsaka stance virs 45 vārdiem — tā pati robeža kā `save_analysis`.
- § Ne-darīt 54(a) apgriezts: sintēžu saites bez `.html` kopš 2026-09-16 deva 404 (mērīts 08.12. ar HTTP); divas 301 rindas `assets/_redirects`. `@contradiction-hunter`: visu-NULL frakciju noteikums vairs nav «15. Saeimas pagaidu izņēmums», bet vispārīga pārbaude.

## 2026-12-05 — Pārskats pēc rutīnas 04.12.: pieci noteikumi (operators «piekrītu»)
- Pamatojums un mērījumi: `docs/audits/2026-12-05-pec-rutinas-04-12/README.md` § Ieviešanas tvērums. Nedarīt: B7, B9, B10, B11; § Ne-darīt papildināts ar «vienīgais politiķis = `subject`» un «(14. Saeima)» konvenciju.
- Pārskats: politiķa vārdi pretstatā viņa balsojumam tikai ar publicējamu `contradictions` rindu (`brief-writer.md` 23); vārdi par balsojumu tikai no `vote_fact_line()` rindas — skeleta `BALSOJUMU FAKTI`, `--votes-day` `FAKTS:` (24; `tests/test_vote_candidates.py`). Etiķetes → darbības vārda tabula paliek operatoram.
- Medības: `hunt_scope()` dod `votes_days` (sēžu dienas ar šodien glabātām pozīcijām + balsojumi kopš deputāta paša pēdējās pēdas; 04.12. datos 59 pāri, `SELECT` nav — `hunt_scope(db, '2026-12-04')`); nosaukts likumprojekts iet virs īsā saraksta. Noraidītos raksta mednieki (`rejected-<grupa>.json`, `verdict`), `log_hunt_trace(rejected_dir=, groups=)` krīt bez grupas faila.
- `stated_at`: tikai nedēļas diena iekavās → tuvākā tāda diena līdz publicēšanai; vēlāks pārstāsts par nosauktu raidījumu → otrs dublikātu logs −7 d (`datumi-dublikati.md`). Tikai uz priekšu.
- QR labojumi: trīs pārbaudes pirms labojuma (`dienas-rutina.md`), `apply_brief_fixes.py` rāda pilnu rindkopu pēc labojuma.

## 2026-12-04 — Stenogrammās pēc `qualifier_dropped` jācitē viss teikums
- Operators 04.12. «jā»: `.claude/references/claim-extractor/stenogrammas.md` 6. punkts — pēc `qualifier_dropped` ekstraktors pārlasa visu teikumu, no kura ņemta stance, un atskaitē to citē; «nozīme nemainās» bez citāta neder.
- Iemesls: doc 175005 skrējienā `@stance-checker` B+C 7/44 = 15,9 % (plāna slieksnis 10 %; `docs/audits/2026-12-04-stenogramma-175005.md` § Skaitļi); sešus koda brīdinājumus ekstraktori atstāja, vienā (#762822) zudums bija īsts — un ne tajā vārdā, ko kods nosauca.
- Tvērums: tikai stenogrammas; `glabasana.md` vispārīgais noteikums («ja nozīme nemainās, atstāj») nemainās.

## 2026-12-03 — SubQ Savant kā pretrunu meklētājs: pa paketēm stingrāks par Opus
- 347 pāri (pārgājiena § 6 paketes) vienā pieprasījumā: 3 mēģinājumi, serveris katru aizvēra ≤ 30 min bez atbildes; 443 pāru slānis nav piedāvāts (`BACKLOG.md` § Ne-darīt).
- 4. pieprasījums, tikai pakete 1B (47 pāri): 260 s, ≈ 0,008 USD; 3 no 5 Opus #69 pāriem, citu kandidātu 0, ar Opus sakrīt 37/47. #69 atsaukta (T14), tātad tā ir sakritība ar Opus, ne precizitāte.
- Pārējās 7 paketes pa vienai: 6 atbildēja, 1D klusi tukša (skripts labots). 301 pāris, ≈ 0,056 USD: Savant 2 gadījumi (#69, #70), Opus 3 (+ #71, ko operators 19.11. noraidīja); ārpus Opus 0; sakritība 243/301. Pārbaudītais zelts tikai #70 — atrod abi; mērījums slēgts.
## 2026-12-02 (3) — P14 pieprasījumu kopsavilkumi laboti un LIVE (`04ba7ebd`); SubQ izmēģināts
- Visi 67 `/P14` balsojumi ir deputātu pieprasījumi; vecais summary tos sauca par «lēmumprojektu»/«iniciatīvu», 24 gadījumos «Atbalsta: …» apgrieza virzienu (73/P14: Par = it kā par tālmācības aizliegumu). Pirmavoti — titania skenēti PDF; 5 + 2 Opus palīgi; verdikti un teksti `data/p14_summaries_2026-12-02{,b}.tsv`.
- Operators «piemērosim visiem, kam vajag»: 67 summary + 5881 stances (`data/{fix,rollback}_p14_summaries_2026-12-02{,b}.sql`; 2. kārta — 13 teksti pēc pārbaudes pret pirmavotu, atribūcija/fakti). Pretrunas/spriedzes 0; audits 10, 11, 14 — 0. Pilns renders + deploy 03.12. `04ba7ebd`, verify_host 9/9.
- Noteikums: `.claude/agents/saeima-tracker.md` 3.B — `/P` = pieprasījums, nosauc pieprasījumu, ne virsraksta politiku. 72/P14 oficiālais nosaukums («… vēstures skolotāja rīcību») laika joslā paliek (operators «ok»); nedēļas pārskati 26.04./03.05. 123, 125, 126/P14 sauc par «paziņojumu» — virziens pareizs, nelabots.
- SubQ Snap (`subq-snap-1.2`, ārpus repo `E:/typesafe/`): tēmās test 80,0 % pret Jev 1.14 90,7 % (10 no 31 «Saeimas darbs» → «Sociālā politika»); P14 virziena pārbaudē ar šo promptu un 100 dpi skeniem 0/24 pie p ≥ 0,5, AUC 0,64.
## 2026-12-02 (2) — Rutīna 02.12. LIVE (`4057a17a`); Apine `negative_patterns` pēc otrās instances
- Operators «piekrītu rekomendācijām»: pārskats note 899 + attēls #483 publicēti, pilns renders, verify_host 9/9. Pretruna #79 (Purgailis) `confirmed=0` — turēt līdz LTV tiešajam citātam. QR labojumi `366544ef1`.
- Doc 173774 (TV24 «Dr. Apinis», «Apines klīnikas» vadītāja) atsaistīts no pid 252 kā 173001 01.12. (`data/rollback_matcher_apine_2026-12-02.sql`). Otrā instance = verdikta 7 «jauns fakts» → `negative_patterns` «Apines klīnik»/«Apines klinik» (`scripts/fix_matcher_apine_2026-12-02.py`): korpusā 3 doki, Liene Apine nevienā; īstie 45/45 trāpa.
- Batņa → `backlog/saeima.md` § P14 (170 `saeima_vote` rindas, virziens nepierādīts).

## 2026-12-02 — «Atradumi» publicēti bez rutīnas: MAF (jauns) + 4 papildinātie
- Operators 02.12. «jā, publicēt visas 5»: `mediju-atbalsta-fonds-2026` (jauns) un papildinātie `kas-finanse-biedribas-2026` (Liepiņa/USAID), `lza-ieteikums-ekonomikas-instituts-2026`, `pilsoniba-ar-likumu-14-saeima`, `visvanati-pilsoniba-2026` (Kūtris). Deploy `2c30b055`, publish-gate 18/18, ģimenes vārti 0/3961, verify_host 9/9, check.sh 4245 passed.
- MAF vāks = datu grafiks (Mežala 9 summas pret SIF līgumiem); ģenerators `scripts/oneoff-content/maf_2026_12_viz.py` pārrēķina no CSV ar assert (402; 7 no 9; 16,45 milj. €). Advisor + Sol: der.
- Zināms sīkums: atradumu OG kartītē virsraksts var pārlūzt gadu intervālā («2023.–» / «2026.») — kopējā veidne `og-atradums.html.j2`, nelabots.

## 2026-12-01 (3) — Ekstraktora «3 tukši → STOP» atcelts; matcher izslēgumi Vītolam un Apinei
- Operators 01.12. «apstiprinu»: `claim-extractor.md` — 3 tukši pēc kārtas → pārbaudi T1 un ziņo, bet turpini; apstāšanās tikai pie konteksta novirzes (T4). Iemesls: 01.12. noteikums pameta doku ar skaidru pozīciju (#758663).
- Doc 172708 (Vītols ← «Vītolu apbedīšanas dienests»), 173001 (Apine ← «Apines klīnikas») atsaistīti ar supresiju (`scripts/fix_matcher_2026-12-01.py`, `data/rollback_matcher_2026-12-01.sql`). Tajā pašā skriptā pieliktie `negative_patterns` ATSAUKTI tajā pašā naktī (`data/rollback_matcher_revert_2026-12-01.sql`): BACKLOG § Ne-darīt «vienai instancei — NĒ» (verdikts 7), un katram bija viena instance. Skride — tas pats iemesls + klīnikas dokos runā pats.
- `subject` loma vienīgajam pieminētajam (Šlesers 172681/172661) → `backlog/matcher.md`, ar roku nelabots.

## 2026-12-01 (2) — #76 papildināts ar Kiršteina skaidrojumu
- Kiršteins 01.12. X atbildē @AtminaLV paskaidroja savu «Nebalsoja» (#758685); operators «Papildināt #76» → teikums «savus balsojumus … nav skaidrojis» aizstāts ar viņa burtisko citātu (`scripts/fix_contradiction_76_kirsteins_2026-12-01.py`, `data/rollback_contradiction_76_kirsteins_2026-12-01.sql`), deploy `cc07e565`. Viņš raksta «uz otro balsojumu», DB «Nebalsoja» ir trešajā (galīgajā) — atstāts viņa vārdos, nesaskaņots.

## 2026-12-01 — Pretrunas #75 un #76 publicētas; #75 paliek aprīļa pārī; sīkie datu labojumi
- Operators 01.12.: #75, #76 «var publicēt», #75 pēc Pleškānes 20.08. runas izskatīšanas. Runa glabāta kā pozīcija #758634; pāris ar to @devils-advocate: VĀJŠ (22/Lp15 5.¹ panta 4. p. prasa atsevišķu Saeimas piekrišanu — tieši to viņa augustā prasīja) → #75 paliek 16.04. balsojuma pārī, labots («1 atturoties», «16. aprīlī», 5.¹(4) un augusts kontekstā; likuma teksts — titania 22/Lp15 izsludinātā redakcija, kopija `.scratch/hunt-2026-11-30/law_22-Lp15/promulgated.html`, DB tā nav). QR 3 + 0. `data/rollback_pretrunas_75_76_2026-12-01.sql`, `rollback_contradiction_75_qr_2026-12-01.sql`.
- Pārskats 30.11. (note 891): sadaļa «Pretrunas» + #758609 rinda «Imigrācija» → «Sociālā politika» (`rollback_qr_fixes_2026-11-30_{topic758609,pretrunas7576}.sql`); atkārtoti apstiprināts, deploy `dffb4744`, verify_host 9/9, attēli 4/4 ×200, live konteksta kastītes abām lapām. #77, #78 — nav apstiprinātas (BACKLOG).
- Sīkie labojumi (operators «vari izlemt», `scripts/fix_dati_2026-12-01.py`, `data/rollback_dati_2026-12-01.sql`): Biķe → ĀM parlamentārā sekretāre (T6); Purgailis paliek «Bezpartejisks» (LSM 17.11. doc 161203; LETA «(AS)» = saraksts); #758008 stance — pēdiņās tikai burtiski vārdi; «Meistara» → «Meistera» 3 stance; doc 172314 ↔ Skride atsaistīts (T1). Pārrēķināti 5 vektori. Putra #758635 no TV24 169057; 169055 = dublikāts #758013.
- #75 saīsināts 332 → 222 vārdi (operators: «galvenā doma pazuda»; QR 2 + 0; pārskata izvilkums nemainās), deploy `68b378af`, `data/rollback_contradiction_75_short_2026-12-01.sql`. X tvītu melnraksti abām: `docs/tweet_bank/2026-12-01-pretrunas-75-76-social.md`.
- Nemainīts ar pamatojumu: Slaidiņš #758621 (viens raidījums ar #758065 nav pierādāms), Batņa #758594/#758166 (atšķirīgs saturs), Rinkēvičs #758587 (normatīvs apgalvojums, ne rituāls, sloti.md), Daugavietis #758628 (tvīta diena, raidījuma diena nezināma), Švinka #758309/#747370 (B fāzē jau izlemts — abi paliek).
