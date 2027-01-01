# atmina — CHANGELOG arhīvs (2026-11-01 — 2026-11-30)

> **IESALDĒTS 2026-12-02.** Šim failam vairs neko nepievieno un saturu nelabo. Jaunie lēmumi — `CHANGELOG.md`; 2026-10 — `CHANGELOG-arhivs-2026-10.md`; 2026-09-07…09-30 — `CHANGELOG-arhivs-2026-09.md`; vecāki — `CHANGELOG-arhivs.md`. Atšķelts no `CHANGELOG.md` 2026-12-02 (fails bija 95 KB).

## 2026-11-30 (3) — Saeimas stenogrammas pa runātājiem: B un C fāze (operatora «jā visam» 30.11.)
- 10 sēdes (15.10.–20.11.), 271 pāris — `plan_transcripts.py --docs DOCS --json`: `pending_pairs` 0; 254 pozīcijas 78 politiķiem (#758289–#758542; SQL `claims WHERE document_id IN DOCS AND created_at >= '2026-11-30'`), `stated_at` visām = sēdes diena; 8 trūkstošās saites `--link-missing` (applied 8 = intended 8, `data/rollback_transcript_links_2026-11-30.sql`).
- B pilots 147027: 41/41, `@stance-checker` A0 B3 C0 D38 (7,3 %), tukšo izlase 10 no 11 — 0 palaistu garām, cits runātājs 0 → C palaists. C: 20 ekstraktori + 5 pārbaudītāji, A0 B5 C5 D203 (4,7 %; 141308 viena pati 3/22). 16 labojumi pēc paša avota lasījuma (`data/rollback_stance_2026-11-30_stenogrammas-{B,C}.sql`). `--audit-stored` 384 → 380 (4 vecās, A fāzē zināmas).
- Prese: B 5 pāri glabāti abi — pārbaudīti, nav dublikāti (#747389 zem publicētās #59; 4 ar saturu, kā stenogrammā nav; T19); C pēc `datumi-dublikati.md` stenogrammas versiju neglabāja (58 pēc aģentu atskaitēm). Saraksti un D fāzes koda piezīmes: `docs/audits/2026-11-30-stenogrammas-bc.md`.
- #58 kopsavilkumā «debatēs» → «dienā, kad Saeima atcēla …»: citāts ir no LSM, ne no 22.10. sēdes runas (`scripts/fix_contradiction_58_summary_2026-11-30.py` + rollback); 22.10. pārskatā (note 737) frāze paliek — labojums prasa atkārtotu `approve_publish`.

## 2026-11-30 (2) — Trīs koda labojumi pirms rutīnas (operatora «jā» 30.11.)
- Atgūšanas `relay_quote` josla ņem arī `mention_target` saites TV24 tvītos bez subjekta (24.11. Indriksones 3 citāti atradās nejauši); citos tvītos `mention_target` neieskaitās nevienā joslā (`tests/test_recovery_survey.py::test_relay_quote_band_takes_listed_relay_account_only`, 2 mutanti krīt).
- `store_claim` bez `stated_at`: tvītam rezerve ir `published_at` → LV diena 00:00:00, ne `scraped_at` (#11388 klase); web paliek `scraped_at` (`test_save_analysis_without_stated_at_dates_x_claim_by_tweet_lv_day`, mutants bez LV zonas krīt).
- `insert_document`: tas pats X statusa ID ar citu rokturi = tas pats ieraksts (konta pārdēvēšana, doc 170875 = 164776); glabātais URL paliek (`test_store_tweets_renamed_account_same_status_stays_one_document`). DB 30.11.: 46 statusa ID ar 2 rindām — 45 ar identisku URL no 03-25…04-01 testēšanas posma, 1 = Jaunzems.

## 2026-11-30 — Operatora deleģētie lēmumi (HANDOFF-2026-11-29 saraksts)
- #758258 dzēsts (Liepnieks, KNAB «īstais cilvēks»: ironija nenosakāma, burtiska stance varētu apgriezt domu; doc 171206 paliek); 170409 paliek bez pozīcijas; 756120 paliek (171093 = tā paša teikuma otrs avots). 15 X pozīcijām `stated_at` → tvīta LV diena (#11388 klase, 15/15, 0 pretrunu atsauču; `scripts/fix_operator_decisions_2026-11-30.py` + rollback).
- Lapiņš (218) `vad_disambig` += 4 iestādes → +15 dekl. (dry-run new=15, skip 27 = Ventspils vārdabrālis; ģimenes paraksts + SIA + biedrība + īpašumi; LSM a58012, CVK kandidati/82420); Pučkas 2002. g. policijas dekl. = vārdabrālis. `audit_vad_family_clusters.py`: 2/222 karogi (zināmie).
- Īsā saraksta robi (29.11. «trūka 4»): `Lm` ķēdes ar tikai procedurāliem balsojumiem izmestas + top-10 griezums (34., 33. vieta); Kučinskis, Vitenbergs ar roku, Putra @contradiction-hunter — 0 kandidātu. Dizains: 3 px svītras paliek (nes `--pc`/`--topic-color`), cilnes skaitlis un tēmu ikonas paliek. #74 Ne-darīt sarakstā.
- Nedēļas pārskats 23.–29.11. (note 888, QR 8+3+1+0) LIVE `05444161` ar operatora «publicē»; attēls #479; verify_host 9/9.

## 2026-11-29 — Atradums «Kas finansē Latvijas biedrības» LIVE
- `analizes/kas-finanse-biedribas-2026` LIVE `0ed7a633` ar operatora «publicē»; lasītāji: advisor + divi Astra lasījumi (`gpt-6.2-astra`; Sol katalogā nebija). Ārēja izpēte p13 (4 kārtas). Avoti un arhīvs `docs/audits/2026-11-29-kas-finanse-biedribas/AVOTI.md` (12 no 15 iesniedza operators; aģents Wayback neiesniedz — OSINT noteikums). verify_host 9/9.
- Valsts kancelejas NVO maksājumu tabula ir septembra precizētā versija (ne 07.08.); meklētāja `nvo-valsts-maksajumi` kopsummas (168,1 / 168,7) ar to nav saskaņotas — nav labots.

## 2026-11-28 (4) — Vakara rutīna LIVE; nepareizas saites dzēstas ar operatora «jā»
- Pārskats 883 LIVE `0cb7dca6` (QR 3 + 0, PASS). Operatora «jā»: dzēsts claim 758204 (Ašeradens «ieminējās», 0.45, bez nostājas virziena) un saites 170404↔239 (Kiršteina «VDK „jurista" Krastiņa» = Krastiņš, T1), 170309↔241 (Lietuvas Valsts kontrole, T1), 170875↔309 (tas pats statusa ID kā 164776). `data/rollback_op_fixes_2026-11-28.sql` commitēts pirms apply; saites apspiestas (3/3). LIVE `e62ba04a`, verify_host 9/9. X dedup pēc statusa ID → `backlog/avoti.md`.

## 2026-11-28 (3) — 9b: pieci jaunie ministri pieņemti; Jaunzema X konts pārdēvēts
- Operatora «jā»: `ACCEPTED_9B` += 240 (AS), 306, 307, 308, 309 (bezpartejiski; LSM 17.11. doc 161203). Lipšāns 306: «(AS)» LSM 22.11. = kandidēja AS sarakstā (CVK SV2026 Zemgale 12.), biedrības pirmavota nav (UR portāls nenolasās, CVK lapā lauka nav). Audits pēc: 9b jauni 0.
- Jaunzems 309 `@GirtsJaunzems13` → `@GirtsJaunzemsLV` (pēdējā tvīta 2125624379690082568 autors; `data/jaunzems_x_handle_2026-11-28.sql` + rollback, piemērots 28.11.; 6 tvīti kopš 25.11. gaida nākamo ielādi).

## 2026-11-28 (2) — Dizaina vienādošana pēc golden-rules (LIVE)
- Etiķetes teikuma reģistrā (0 `uppercase` publiskajos avotos, `tests/test_sentence_case.py`; 29 lapās 16 589 → 0 elementu), bez dekoratīviem punktiem, katrs skaitlis vienreiz, laika līnijas rindās, pretrunu kartītes bez sānu svītras; leģendas punkti filtros paliek. Operatora «Ok, jā» uz C-A, D-A, S-B, L-A. Pārskats: advisor + Codex gpt-6.2-astra (2 kārtas). pytest 4220 passed; detaļu lapām 48 px zem galvas. LIVE `bfee289e` (deploy preflight ar visiem trim vārtiem, verify_host 9/9).

## 2026-11-28 — Ģimenes vārti ir deploy preflight trešais solis
- `scripts/deploy.sh` pēc publish-gate palaiž `audit_public_family_names.py --output output/atmina/`; radinieka vārds paša profilā vai saucējs 0 = deploy bloķēts; `--no-output-check` izlaiž arī šo. Tests `test_family_names_gate_blocks_deploy` (redzēts krītam pirms vārtiem). Dry-run 28.11.: 1 085 vārdi, 1 482 faili, 0 profilos; preflight ~2,5 min → paneļa noildze 600 s. `src/vad/diff.py` iterē `sorted()`: 59 032 rindas pie 3 hash seed — viens hešs (pirms tam 3 dažādi).

## 2026-11-27 (6) — Atraduma subjekta atbilde ierakstīta rakstā (Biķe, `amatpersonas-un-biedribas` § 3)
- Biķes X atbilde uz mūsu 26.11. tvītu ielikta atstāstījumā + burtisks 3/3; «Ko nezinām» sašaurināts tikai tik, cik sedz viņas vārdi; viņas apgalvojumi nekad mūsu balsī. Advisor + Sol (2 lasījumi) pirms deploy; pierādījumi `docs/audits/2026-11-27-bike-atbilde/` (SHA256SUMS). LIVE `6e1cd0f6` ar operatora «jā».

## 2026-11-27 (5) — Dorošķeviča (pid 217) apvienota ar Drelingu (pid 87), operatora «jā»
- Viena persona, uzvārda maiņa 2023. g.: Saeimas 2023. g. rudens sesijas apmeklējumā Drelingai statuss visās 21 sēdē no 04.09.; lv.wikipedia «dzimusi Dorošķeviča» (`docs/audits/2026-11-27-drelinga/`). Pirms: 0 kopīgu balsojumu, 0 kolīziju (opponent_id, source_url, topic), 0 pretrunu uz 217 claims.
- `scripts/_merge_doroskevica_into_drelinga_2026-11-27.py`: uz 87 pārvietoti 1 481 balsojums, 1 356 `saeima_vote` claims (bez vektoriem), 5 jautājumi, 6 runas; 87 `name_forms` += 8 Dorošķevičas formas; 217 dzēsts (citādi `_build_name_index` kanoniskais vārds piesaistītu 217). Rollback `data/rollback_merge_doroskevica_drelinga_2026-11-27.sql` (commit 872f4e280 pirms apply), izmēģināts uz kopijas: apply → rollback → identisks nospiedums.
- Drelingai tagad 8 074 balsojumi 17.11.2022.–29.10.2026.; audit_integrity 11/14 (saeima_vote) 0; LIVE (operatora «jā»): pilns renders, deploy `1247a167`, verify_host 9/9, dzīvais Drelingas profils = lokālais. `_add_more_historic_deputies_2026-05-27.py` atsaka palaišanu.

## 2026-11-27 (4) — VAD: 15 bijušie 14. Saeimas deputāti ielādēti (245 dekl.), vārdabrāļi izslēgti
- `ingest_vad_declarations.py --pids` ņem arī `inactive` (kā dry-run). Dry-run 307 VID rindas; `vad_peek` ģimenes paraksts → 62 vārdabrāļu rindas izslēgtas ar `vad_disambig` (Vilks 31, Deksnis 27, Brante 3, Pučka 1 — viena dekl., nav pārbaudīta); atkārtots dry-run 62/62 skip. Ielāde 245/245, errors 0; vecās formas 59/59 ar iestādi. Rollback `data/rollback_vad_load_14saeima_2026-11-27.sql` (commit e7cf2e446 pirms apply).
- `audit_vad_family_clusters.py`: 3 093 dekl., 222 politiķi, 2 karogi — Treija (zināms) un Brante (meita tā pati, mainīts uzvārds + jauns laulātais → viltus karogs). Vietne neskarta: profilu nav, «Vietas» izlaiž `inactive`; `audit_public_family_names.py` jaunos datus neredz (0).
- Dorošķeviča (217) = Drelinga (87), uzvārda maiņa 2023. g. (Saeimas 2023. g. rudens apmeklējums — statuss visās 21 sēdē; `docs/audits/2026-11-27-drelinga/`); DB apvienoti — (5).

## 2026-11-27 (3) — Politiķu ģimenes dati publiski netiek rādīti (operatora lēmums)
- Profila deklarāciju panelī noņemta sadaļa «Ģimene — publiska VID portālā» (1 778 deklarācijām rādīja radinieku vārdus); `vad_family` render vairs nelasa. Tests `test_vad_panel_ep.py::test_family_members_never_rendered`.
- `docs/data-policy.md` § 1: radinieku vārdus glabājam tikai iekšēji — vārdabrāļu atšķiršanai un interešu konflikta izvērtēšanai; publiski svarīgie dati ir deputātu un bijušo deputātu amati uzņēmumos un organizācijās.
- Radinieka vārds arī citās sadaļās (dāvinājuma/mantojuma maksātājs, amata otra puse, kreditors, karjeras uznirstošais logs) → «ģimenes loceklis»: 157 rindas (141 ienākumi, 16 amati) 52 profilos; salīdzina vārdu kopas bez garumzīmēm, jebkurā secībā, arī ar papildu tekstu; izņēmumu politiķiem nav (`src/vad/family.py`, Astra pārskats). Vārti `scripts/audit_public_family_names.py`: bez slēpšanas 249 trāpījumi profilos, ar to 0 (+1 izskaidrots).
- LIVE: deploy `dab914e7` (renders `politiki,static`), verify_host 9/9; dzīvajā vietnē 53/53 skartie profili — «ģimenes loceklis» 52/52, ģimenes sadaļa 0/53, vārti 0. Politika atstāj izņēmumu radiniekam, kas pats ir politiķis/amatpersona (publicētais `vad-2026` min Stepaņenko pāri); kods slēpj arī tos.

## 2026-11-27 (2) — VAD vecā forma: parsētājs + ģimenes audits pār visām deklarācijām; vecās ģimenes rindas nerakstām
- Parsētājs: sadaļas pēc virsraksta (vecajā formā brīvteksts §11, ģimene §12), iestāde no «Darbavieta:» (`header.is_old_form`); `scripts/reparse_vad_old_format_2026-11-27.py`: 1 073 `institution` (1 064 vecās + 9 «'…'»), 227 `other_info`; jaunajai formai 0 izmaiņu (skripta vārti); rollback `data/rollback_vad_old_format_reparse_2026-11-27.sql` (commit 4dd37e754 pirms apply).
- `audit_vad_family_clusters.py`: paraksts = visa ģimene (+ Sieva/Vīrs/Pus- aliases), vecā ģimene no `raw_html`. Mērījums DB kopijā ar atjaunotām 31 dekl.: visa ģimene 5/5 vārdabrāļi, dzīvajā DB 1 karogs; laulātais+bērni 4/5 un 21 karogs. Bez ģimenes datiem 8/2 842.
- Vecās formas ģimene `vad_family` NETIEK rakstīta (arī ingestā): panelis rāda ģimeni publiski, data-policy § 1 saka pretējo — operatora lēmums (`backlog/vad.md`).
- Astra (gpt-6.2-astra): Mežals 163, Treija 65 (vienīgais audita karogs), 6 visu-vecu politiķi — REAL; avoti `docs/audits/2026-11-27-vad-springe/README.md`.
- `declaration_identity()` noņem «'…'» (citādi resweep ielādētu dublikātus); resweep dry-run 128 pid ar vecām dekl.: 2 374 jau ir, 3 jaunas (visas 2026. g.), 0 neviennozīmīgu, 0 kļūdu.

## 2026-11-27 — VAD: 31 vārdabrāļu deklarācija izņemta 5 politiķiem (operatora «jā»)
- Augulis, Kalniņa, Krasta, Vitenbergs, Ķirsis — vecās (2002–2014) deklarācijas ar citu ģimeni (vecāki/brāļi/laulātais no `raw_html` pret jaunajām): 1 095 vecās dekl., 1 091 ar ģimeni, 968 sakrīt, 30 konflikts, 1 neizšķirta (ta pati sērija). Sol (gpt-6.1-sol) neatkarīgi atrada tos pašus 4 deputātus.
- `scripts/_purge_vad_vardabrali_2026-11-27.py` + `data/rollback_vad_vardabrali_2026-11-27.sql` (commit pirms apply); `data/vad_denylist.json` +31 identitātes kāja; resweep dry-run: 31/31 izlaisti, 0 jaunu.
- Cēlonis: vecā formāta ģimene un iestāde netiek parsēta, tāpēc `audit_vad_family_clusters.py` tās neredzēja — `backlog/vad.md`. Atklāts, pārbaudot datus pirms izraksta (`docs/audits/2026-11-27-vad-springe/`).

## 2026-11-26 (4) — Vakara rutīna: biroja balss, #74 nepublicēta, noraidīta iekļaušana ≠ noraidīts likumprojekts (deploy bb193d95)
- Operators 26.11.: Rinkēviča #758021, #758022 (padomnieka pārstāsts par slēgtu tikšanos) dzēstas — `sloti.md` § Biroja balss papildināts ar šo gadījumu. Pretruna #74 (Zivtiņš, airBaltic) paliek `confirmed=0`.
- `derive_bill_denorm()`: likumprojektam (Lp) «Noraidīts» darba kārtības iekļaušanas balsojumā vairs nedod `noraidīts` — pārrēķināts 1 no 617 (17/Lp15 → `procesā`); lēmuma projektam (Lm) atteikta iekļaušana paliek `noraidīts` (operators 2026-10, 1083/Lm14, 1124/Lm14) (`scripts/recompute_bill_status.py`, rollback `data/rollback_recompute_bill_status_2026-11-26.sql`). Tests `test_rejected_agenda_inclusion_does_not_reject_bill` krita pirms labojuma.
- NEEDS_REVIEW: 22 + 5 izvērtētas (5 ar operatora lēmumu), #758011 gaida 26.11. stenogrammu Vēstnesī.

## 2026-11-26 (3) — Komentāru lūgums nav obligāts; «Atradumu» jaunumi 11 rakstos (deploy 2f14791f, bf65eead)
- Operators 26.11.: atmina.lv nav oficiāla organizācija — drīkst publicēt sausus faktus no publiskiem avotiem bez komentāra lūguma, ja tekstā pateikts, ko nezinām, un nav pārkāpuma piedēvējuma (`wiki/operations/quality-bars.md` § analīzes). Pirmais gadījums: Biķe, `amatpersonas-un-biedribas` § 3.
- Izpēte un labojumi: `docs/audits/2026-11-26-atradumu-jaunumi.md` (Sol divas kārtas, avotu kopijas ar SHA-256).

## 2026-11-26 (2) — `personas.html` atveras ar «Visi profili» (deploy cd40e08b)
- Operators 26.11.: noklusējuma filtrs «Ievēlētie» (kopš 2026-10-05) noņemts — saite no posta par 14. Saeimu citādi neatrada 14. Saeimas deputātus (piem., Jakovinu). `assets/pnv1.js` `saeima15: "visi"` + veidnes `is-active`; `tests/test_personas_v2.py::test_default_filter_is_all_in_template_and_js` krita pirms maiņas. Pārlūkā (Chrome, 390 px): «Rāda 269 no 269».

## 2026-11-26 — «Balso kopā ar savu frakciju»: «Atturas» skaitās kopā ar «Pret»
- Operators 26.11.: profila bloks skaita balsis pēc iznākuma (Par / ne-Par), jo Saeimā atturēšanās aptur lēmumu tāpat kā «Pret» (CLAUDE.md § Abstention). `faction_alignment_data` (`src/render/_common/enrich.py`), sīkraksts `politician.html.j2`, plāna § Definīcija 3. p.
- Iemesls: 14. Saeimā vecā metode JV rādīja 96,4 % (zemākā), pēc iznākuma 99,6 %; Reirs 86 %, gandrīz tikai «Pret» pret frakcijas «Atturas» grozījumu priekšlikumos. Skaitļi + divi neatkarīgi Codex pārrēķini: `docs/tweet_bank/2026-11-26-14-saeima-frakciju-vienotiba.md`.
- Dzīvajā lapā tagad bez izmaiņām: 15. Saeimā nevienam deputātam vēl nav ≥ 20 skaitītu balsojumu (`faction_alignment_data(db)` → 0 ierakstu, 26.11.). Testi `test_faction_alignment_*` pārrakstīti; pirms koda maiņas krita abi.

## 2026-11-25 (5) — Sēdošo deputātu `role` un `personas.html` aizstājēji (deploy d491c5bd)
- `role`: 9 aizstājējiem «(mandāts uz laiku)» (kā Klotiņam), Sprūdam (16), Kučinskim (105), Šleseram (3) pievienots «Saeimas deputāts» (bija «Aizsardzības ministrs (atkāpies)» u.c.); `data/fix_roles_sedosie_deputati_2026-11-25.sql` + rollback, 11 rindas, `derive_profile_kind` visiem `deputy` pirms un pēc.
- `personas.html` filtrā «Ievēlētie» arī 9 deputāti ministru vietā (`data-saeima15="aizstājējs"`), saraksts no tā paša `saeima15_amati.yaml` § `mandates` (`read_substitutes`); ministri paliek (ievēlēti). `tests/test_personas_v2.py` TestSaeima15Flags, mutācija krīt (3 testi).
- Lēmums: komisiju biedru/sekretāru amatus `role` neraksta (32 pārbaudīti, kļūdu nav; sastāvs `saeima.html`).

## 2026-11-25 (4) — `saeima.html`: sēdošais sastāvs (ministru vietā aizstājēji) un komisiju bloks (deploy 156d14fa)
- Pusloks rāda SĒDOŠOS: ievēlētie − 9 ministri, kas nolikuši mandātu, + 9 deputāti viņu vietā (`data/saeima15_amati.yaml` § `mandates`; avots saeima.lv deputātu saraksts 25.11., kopija `docs/audits/2026-11-25-saeima-komisijas/`). `cvk_sv2026_ievēlētie.yaml` paliek «kā ievēlēts» (to lasa arī `personas.html`). Pārus (kurš kura vietā) neglabā; sakrīt skaits pa sarakstiem (AS 6, NA 3).
- Komisiju bloks: 16 komisijas, 200 locekļu ar verbatim amatu (`committees.items`, izvilkts ar vienreizēju skriptu ārpus repo — parseris joprojām NĒ, § Ne-darīt 37). Ielādētājs krīt: nesēdošs vārds, ≠16 komisiju, ≠1 priekšsēdētājs/biedrs/sekretārs, deputāts ārpus 1–2 komisijām, mandātu skaits nesakrīt — 4 sargi redzēti krītam (mutācija), `tests/test_render_saeima.py` (e2e (i) + 6 bojājumi).
- Sekas: uzticības lēcā 9 sēdvietām «nav ieraksta» (aizstājēji 17.11. vēl nebija deputāti; lapa to pasaka). `role` 6 komisiju priekšsēdētājiem labots (`data/fix_roles_komisiju_vaditaji_2026-11-25.sql` + rollback, `derive_profile_kind` visiem `deputy` pirms un pēc).

## 2026-11-25 (3) — Projekta pārskata labojumi: SEO galvenes, komisijas, «tu» uzruna (deploy cef30e5b)
- Gemini projekta pārskats (fails tikai lokāli, ārpus repo), pārbaudīts kodā 22 apgalvojumi. `output/atmina` (1404 lapas) pirms (pārskata skaitļi) → pēc pilna rendera (mūsu grep): bez canonical 627 → 0 (likumprojekti/likumi caur `_render_page`), vispārīgs `<meta description>` 1312 → 25, vispārīgs `og:title` 1030 → 1 (sākumlapa, apzināti); sitemap bez `<lastmod>` (īstu datumu nezinām). Mērījums: grep pa `output/atmina/**/*.html` galvām, `tests/test_seo_head.py`.
- `saeima.html`: komisijas ievēlētas (saeima.lv kopijas 25.11., `fb3001eac`). Pārskata `<title>` = «‹virsraksts› — Dienas pārskats, 24.11.2026» tikai renderī (glabātais H1 = apstiprinātais saturs, hešs nemainās).
- Operatora lēmumi 2026-11-25: lasītāju uzrunā ar «tu»; profila bio dekoratīvā svītra un tēmu kartīšu sānu svītra noņemtas; CI Python 3.12; gaišais noklusējums un prozas tabulu kartītes = apzināti izņēmumi no golden-rules (`ui-conventions.md`). LIELIE BURTI u.c. → viena dizaina kārta (`backlog/vietne-ui.md`).

## 2026-11-25 (2) — Garā tvīta 1. attēls: citātu kartīte, ne sepia
- Operators: sepia attēli «visiem šķiet garlaicīgi»; 24.11. pārskata tvīts postēts ar citātu kartīti (`src/graphics/templates/citatu-kartite.html`, 1080×1350). `/social-thread` § 3a un § 4: kartīte pēc noklusējuma, sepia tikai, ja nav īsu burtisku citātu. Skatījumu mērījuma nav — tas ir spriedums.
- Neskarts: pārskata plakāts (`cli brief`, `SEPIA_STYLE`) — atsevišķs lēmums.

## 2026-11-25 — `AGENTS.md` atjaunots kā norāde uz `CLAUDE.md`; backloga tīrīšana
- Operators: Codex lasa tikai `AGENTS.md` (vientuļu `CLAUDE.md` ignorē), bet seko norādei uz to (pārbaudīts 24.11.). `AGENTS.md` = viena rinda, noteikumu NAV (2026-08-01 dzēstā kopija novecoja); `.gitignore` `!/AGENTS.md`, BACKLOG § Ne-darīt un `portability.md` atjaunoti. Pārbaude: `codex exec -s read-only` atbild no `CLAUDE.md` (avots + `.venv/Scripts/python.exe` noteikums).
- Backloga audits (163 ieraksti): dzēsti 4 izpildīti/novecojuši (Vītols, Bartaševičs #11, #63, 8666/8667 saites), atjaunināti 18 (valdība 17.11., `document_nr` normalizēts, Uzulnieks bezpartejisks u.c.); `tests/test_backlog_index_sync.py` 17/17.

## 2026-11-24 — RSS plūsma `feed.xml` (deploy a6a88daa)
- 30 jaunākie publicētie pārskati un «Atradumi»; ieraksti no tiem pašiem sarakstiem kā lapas (`publish_approvals`, bez `draft: true`), `pubDate` = satura datums. `src/render/feed.py`, commit `7114cabe4`; renderē `blog`/`dashboard`/`static` (`commands.md` § render recepte).
- Dzīvajā `curl -s https://atmina.lv/feed.xml | grep -c "<item>"` → 30 (24.11.). `output/atmina/**/*.html`: `rel="alternate"` (`application/rss+xml`) galvenē 1388/1403 lapās, jebkura `feed.xml` saite 1402/1403; bez nevienas tikai `analizes/partiju-tests.html` (atsevišķa veidne).
- `tests/test_feed.py`: derīgs XML, katra saite uz esošu lapu, secība; mutācija (apgriezta secība) krīt.

## 2026-11-23 (2) — Tēmu ikonas (deploy 51d58620); testu veidņu vides no `_make_env()`
- 35 tēmām Lucide (ISC) ikona tēmu direktorijā un tēmas lapā; `TOPIC_ICONS`, `assets/topics.svg`, `scripts/build_topic_sprite.py`, noteikumi `ui-conventions.md` § Tēmu ikonas. Commit `d93d37d1e`; publicēts ar operatora atļauju (pilns renders, `check_output` tīrs, verify_host 9/9, dzīvajā ikonas 37/37); sānu svītras un ikonu izvēle vēl gaida operatoru (`backlog/vietne-ui.md`).
- Pārlūkā: Chrome 108 ielādes (36 lapas × 320/390/1280 px) un WebKit iPhone 36 ielādes — platāka lapa 0, neuzzīmēta ikona 0 (`.scratch/temu-ikonas/measure_all.py`). Krāsu jaukšana `in srgb`, jo `in oklch` WebKit maina toni.
- Testi vairs nebūvē Jinja vidi ar roku (46 vietas 27 failos → `_make_env()`, `3cf5e74a6`); jauns filtrs veidnē testus nelauž.
- `temas.html` saites priekšskatījums: savs `assets/og/temas.png` ar ikonu režģi (`og-temas.html.j2`, `a67dbf852`; deploy a7eca3ef, dzīvajā `og:image` → 200, verify_host 9/9). X posta melnraksts `docs/tweet_bank/2026-11-23-temu-ikonas-social.md`.

## 2026-11-23 — Skaitļu formāts visā vietnē, telefona mērķi, `check.sh` smoke tvērums (deploy 63895ba5)
- Skaitītāji ar tūkstošu atstarpi: veidnēs `|lv_number`, JS `window.atminaFmtN`; noteikums `wiki/operations/ui-conventions.md` § Skaitļi. Pārbaudīts pārlūkā 30 lapās (`.scratch/rsf-2026-11-23/measure.py`): neformatētu skaitītāju 0. Commit `b11a34086`.
- Telefonā 44 px: sākumlapas meklētāja lauks un pārskata kartīšu vārda/«Avots» saites (22.11. pārskatā 101/101 → 0/101 zem 44 px; `tests/test_phone_tap_targets.py` «raksts», «sakumlapa», abi krīt bez kārtulām). `.badge-red` tumšajā 4,23 → 5,18:1; likuma lapā no galvenes līnijas līdz saturam 96 → 48 px (`8483544a1`).
- `scripts/check.sh` smoke noklusējums `dashboard,blog,static,politiki,bills` (bija bez pēdējiem diviem): dienā ar jaunu politiķi vai likumprojektu vairs nekrīt uz sitemap; deploy preflight nemainīts (`c8bb04e6d`).
- 21.11. pārskats papildināts pēc lasītāja norādes (RSF 2023. gadā nosauca LŽA vadītāju par savu korespondenti Latvijā; deploy 9a4dcc0e, rollback `data/rollback_qr_fixes_2026-11-21_rsf.sql`).

## 2026-11-22 (3) — Saites v2, 2. posms: «Kopīgās vietas» (komisijas, delegācijas, organizācijas; deploy b92128c6)
- Jaunas lapas `vietas/<slug>.html` (79: 39 komisijas, 6 delegācijas, 34 organizācijas; `src/render/vietas.py::build_places` uz prod DB). Vieta tikai tad, ja ≥2 izsekoti politiķi bijuši vienlaikus: komisijā ≥30 d (14. Saeima, titania), organizācijā kopīgs deklarācijas gads (VID). Teksts «abi deklarējuši», nekad «strādāja kopā».
- Organizācijas tikai no slēgta `ORG_ALLOWLIST` (34); partijas, apvienības un politiskas biedrības `ORG_EXCLUDED` (51, 4 pēc Codex gpt-6.2-astra pārbaudes); jauna organizācija pēc VID ielādes netiek publicēta (renders brīdina ar skaitu). Neaizvērts 14. Saeimas amats beidzas 03.11.2026, kā profila Saeimā cilnē.
- Saites lapā sadaļa «Kopīgās vietas», profila «Saites» cilnē «Kur ceļi krustojas» (127 profili), pāra kartītē kopīgā vieta. Kopīgie likumprojekti, uzņēmumi, ģimene — vēlāk. Plāns: `docs/plans/archive/2026-11-22-saites-v2-posms2-plans.md`.
- `tests/test_render_vietas.py`: 5 mutācijas (30 d slieksnis, allowlist, sasaukuma beigas, amata maiņas artefakts, profila padeve) — katra krīt. `vietas/` dzēš vecās lapas tikai, ja renderā ir gan `saites`, gan `politiki`.

## 2026-11-22 (2) — Saites v2, 1. posms: jaunākās saiknes, partiju tabula, tīkla izcelšana ar pieskārienu (deploy e778f021)
- `saites.html` augšā 5 jaunākās saiknes (vienam cilvēkam ≤2 rindas; prod 21.11. Kulbergs bija 4 no 12 jaunākajiem pāriem), partiju kastu vietā tabula ar visiem 4 veidiem (summa = «Saiknes»), rinda atver pārus (`ssv1.js`). Plāns: `docs/plans/archive/2026-11-22-saites-v2-posms1-plans.md`.
- Tīklā izcelšana uz klikšķa/pieskāriena (hover tikai ar peli), partiju leģenda, panelis atveras uz «Saites», resize pārbūvē tikai platuma maiņā.
- Balsojumu sakritība: nav pastāvīgu līniju (sliekšņi deva 0); izvēlētajam mezglam 3+3 partneri no `_vote_alignment_for` (tie paši skaitļi kā profilā). Globālais top/bottom N noraidīts: augšā tikai koalīcijas 99 %, apakšā viens fakts (operators 22.11.).
- `VOTE_ALIGN_MIN_SHARED` 10 → 100 kopīgu balsojumu (ceturtdaļai pāru ≤18) — maina arī profila sarakstu. Mutācija: `test_saites_default_view` krīt bez ≤2 vāciņa un ar paneli uz «Pozīcijas».

## 2026-11-22 — Stenogrammu `stated_at` = sēdes diena (101 rinda); `negative_patterns` tikai pēc dry-run; 1. tvītam ne plakāts (nav deployots)
- 101/130 Vēstneša stenogrammu pozīcijām `stated_at` bija publicēšanas datums (visas 2026-10, pirms `datumi-dublikati.md` § 3) → sēdes diena (`scripts/fix_stenogram_stated_at_2026-11-22.py` + rollback; mērījuma vaicājums skripta galvenē). Strukturālā atkārtotā pārbaude 94/102: 0 jaunu pretrunu, kontrole 743319 atrada #73.
- `negative_patterns` ir doka līmeņa veto — paterns tikai no pierādīta vārdabrāļa teksta un pēc dry-run ar 0 zaudētām īstām saitēm (`seeding.md`). 218: 20 formas (4 vārdabrāļi, 0 īstu), 241: «Segalovič» (2 Lietuvas VK doki, 0 LV).
- `check_output` plain režīms uzskaita arī publish-gate allowlist trāpījumus: kopīgs saraksts katrā režīmā rādīja otra režīma paternus kā mirušus (2 + 2 viltus; pilnajā 4/4 trāpa). Izdomāts paterns joprojām nosaukts (mutācija).
- `/social-thread` § 3a: vienā garā tvītā 1. tvītam cits attēls, ne `og:image` — 2. tvīta saites kartīte jau rāda plakātu (operators 22.11.).

## 2026-11-21 — Ingest preflight kļūme vairs nav «OK»; brief-writer teikuma un verba noteikumi; mednieka per-pid pēda (deploy 7bf094f2)
- `ingest_all()` pie preflight kļūmes met `RuntimeError`, nevis atgriež `[]`: 21.11. embedding modelis nenoslodzējās (os error 1455), RSS deva 0 rakstu, bet `morning_ingest` rādīja 5/5 OK. Tests `tests/test_morning_ingest.py::test_rss_preflight_failure_is_a_failure` (redzēts krītam pirms labojuma).
- Brief-writer: noteikums B «viens teikums — viens runātājs» (`brief-shared-rules.md`), pašpārbaude 22 «verbs nav stiprāks par avotu», 20. punkta citātu pārbaude arī tabulu rindām. Pamats: 14.–20.11. korektūras 147 pāri / 24 kārtas — teikuma uzbūve 33 (6 dienas), verba spēks 9 (4 dienas); 21.11. QR kārtas 5 + 1 + 0.
- `@contradiction-hunter` Step 5: per-pid tabula (izlasītās `saeima_vote` rindas, `document_nr` ķēdes); pēdā `politician_ids` tikai pid ar skaitļiem (20.11. #73 atrada tieši izlaistā pāreja). 21.11.: 14/14 ar skaitļiem.
- Tabulu citātu pārbaude neskaita skeleta stance šūnas (`quality-reviewer.md` § H 4; orķestratora lēmums pēc deleģējuma, kā 2026-11-20 «locīts vārds pēdiņās» — tikai ziņošanai). Vēlā kārta: dzēstas 755950, 755949 (dublikāti), 755929; 4 vārdabrāļu saites noņemtas (`scripts/fix_delete_nr_and_namesakes_2026-11-21.py` + rollback).
- Kulberga 755901 dzēsta (operatora «jā»): Purgaiļa atvaļinājuma rīkojumu Vēstnesī parakstīja p. i. E. Tavars, ne Kulbergs, kā rakstīja Diena/NRA (`scripts/fix_delete_claim_755901_2026-11-21.py` + rollback). Balsojumi 8666/8667 → pastāvīgās saites (`data/{fix,rollback}_parentid_vote_urls_2026-11-21.sql`, 95 claims).

## 2026-11-20 — `save_analysis` atsaka stance >45 vārdiem; 6 jauni deputāti (deploy b4c64fc5)
- `stance_too_long`: pozīciju ar stance >45 vārdiem `save_analysis()` atsaka pirms glabāšanas un ziņo `failures` (`src/support.py::stance_too_long`, `src/analyze.py`). Pamats: 10.–19.11. 7 no 134 labotajām stance bija >45 vārdi (rollback_stance_2026-11-1*.sql), un glabātu stance atkārtota saglabāšana nemaina. Tests `tests/test_support_gate.py::test_stance_over_45_words_is_refused` (mutācija pierādīta). 20.11.: 0 no 94 pārsniedz.
- «Locīts vārds pēdiņās» paliek tikai ziņošanai: 41 no 528 nedēļas pozīcijām, lielākā daļa — `claim-extractor.md` atļautais «raksturo kā «…»» akuzatīvs.
- Seed (operatora atļauja): pid 310–315 (AS, mandāts uz laiku) + Ģ. Lapiņš (218) aktīvs, bez vēsturiskā rescan; `negative_patterns` 310/311 vārdabrāļiem (`data/{seed,rollback_seed}_saeima_aizstajeji_2026-11-20.sql`, `data/{fix,rollback}_negative_patterns_liepins_gruntmanis_2026-11-20.sql`).

## 2026-11-18 (3) — «Valdība» sasniedzama: Saeimas lapas bloks, izvēlne «Vairāk», pārskata 845 saite (deploy 9ea3856b)
- `saeima.html` bloks «Valdība» zem Prezidija: tie paši dati, ko `valdiba.html` (`fetch_cabinet`), katra rinda ved uz savu ministrijas rindu (`valdiba.html#<ministrija>`, enkurs no `fetch_cabinet`); `chrome-v1.js` atver `<details>`, uz kuru rāda hash. Testi: `test_render_saeima.py` (h), `test_render_valdiba.py` enkurs (abi pierādīti ar mutāciju).
- Prezidijs, 17 frakciju vadītāji un komisiju statuss pārbaudīti 18.11. pret saeima.lv — izmaiņu nav (`docs/audits/2026-11-18-saeima-amati/SHA256SUMS`); komisijās 0 deputātu. `checked: 2026-11-18`.
- Pārskatam 845 viens teikums ar saitēm uz «Valdība» un `saeima.html#lens=uzticiba` (`data/{fix,rollback_fix}_brief_845_valdiba_saite_2026-11-18.sql`). Saturs mainīts → pirms deploy atkārtots `approve_publish.py 2026-11-17`.

## 2026-11-18 (2) — Nakts sakopšana: 754600 datums, Purgaiļa X, Kulberga partija nemainīta
- 754600 (Braže) `stated_at` → 17.11. (tvīta ID un `published_at` 13:43 LV; `data/{fix,rollback}_stated_at_754600_2026-11-18.sql`); tā pati klase 17.11. pozīcijās 0/166.
- X: Purgailis @KarlisPurgailis (identitāte: bio saite → citadele.lv; kluss kopš 2025-01-24; `data/{seed,rollback_seed}_x_handle_purgailis_2026-11-18.sql`). NAV: otrs Purgaiļa kandidātkonts (1 tvīts) un Staņēviča konts (kluss kopš 2018) — neizmantoti.
- **Kulbergs paliek «Apvienotais saraksts» (operatora lēmums gaida):** «bezpartejisks» viņu sauc 3 avoti (161203, 102908, tvīts 126259; 91 doks ar abiem vārdiem, teikumu filtrs). Bet `party_status("Bezpartejisks")` = «other» — premjers izkristu no koalīcijas grupas personās (`personas.py`) un pārskatu koalīcijas/opozīcijas joslā (`briefs.py`), kā jau tagad Purgailis u. c. bezpartejiskie ministri. Tas ir dizaina lēmums, ne etiķete.
- Valdības deklarācija paliek 5 Kulberga pozīcijas (754595–754599), `program_promise` netiek veidots. «Garumzīmju regresija» 2/167 = burtiski citāti bez garumzīmju vārdiem (viltus trauksme, vārti nemainīti).

## 2026-11-18 — Lapa «Valdība» publicēta; Saeimas lapā lēcas «Koalīcija» un «Uzticības balsojums» (deploy ecc2c821)
- `VALDIBA_PUBLISHED = True` (operatora «jā»), saite no `personas.html` kategorijas «Valdība»; IZM tēmām pievienots «Sports».
- `saeima.html`: lēcas no jaunākās `coalition_periods` rindas, ja tā ir šī sasaukuma; balss tikai caur precīzā vārda `politician_id`, bez rindas «nav ieraksta» (8649: 96/100 ar rindu). Tests `tests/test_render_saeima.py` (2 mutācijas).
- X konti: Lipšāns @krisslipsans, Jaunzems @GirtsJaunzems13 (`data/{seed,rollback_seed}_x_handles_ministri_2026-11-18.sql`).

## 2026-11-17 (3) — Kulberga 2. valdība DB; publicēts deploy f75e33fa
- Uzticības balsojums 8649 (57:34; `saeima_individual_votes`); `coalition_periods` + AS/NA, JV opozīcijā, ZZS/ST ārpus Saeimas, 18 lomas pēc Saeimas paziņojuma 14/Lm15 (Kulbergs arī KEM) — `data/{fix,rollback}_valdiba_2026-11-17.sql`, audit 24 = 0.
- `government_switch.py`: frakcijas etiķete «SV/AJ» ↔ partija «SV-AJ» (sagatave to lika «nav Saeimā»). pid 306–309 `party='Bezpartejisks'` pēc LETA doc 161203 (operatora «jā»; rollback).
- Pirmā dzīvā sēde ar `--tech` paritāti: rīks krīt (defises ID), reģistrācijas zūd — `backlog/saeima.md`.

## 2026-11-17 (2) — 4 jaunās valdības ministru kandidāti iesēti; Purgailis un Jaunzems tikai ar pilnu vārdu
- pid 306–309 (Lipšāns, Purgailis, Staņēvičs, Jaunzems; `data/seed_ministri_kulbergs2_2026-11-17.sql` + rollback): `party` NULL (nav neatkarīgi pārbaudīts), loma «… ministra amata kandidāts» — ministra amatu ieraksta `government_switch` pēc balsojuma ielādes.
- `src/matcher.py::_FULL_NAME_ONLY` + Purgailis («Purgaili» = Santas Purgailes akuzatīvs, doc 12883) un Jaunzems (vietvārdi, cita persona: 3543, 22158).
- Saites 205 (`data/fix_links_ministri_kulbergs2_2026-11-17.sql`, `doc_ids` = 232 dokumenti ar celmiem, uz kopijas), T13 paraugs 32/32 pareizi. Neekstrahēti `subject` pāri: Purgailis 24 (bankas ekonomista komentāri), Staņēvičs 7 — operatora lēmums.

## 2026-11-17 — Lapa «Valdība» aiz publicēšanas slēdža
- `valdiba.html`: ministrs pēc `role`, pozīcijas viņa ministrijas tēmās, uzticības balsojums; ministri bez ministrijas nepazūd. `VALDIBA_PUBLISHED = False` — pilns build un sitemap to neliek (pārbaudīts ar `--only=static`). Tests `tests/test_render_valdiba.py` (5 mutācijas noķertas). `profile_kind.active_role_chunks()` — viens «pašreizējās lomas» noteikums abām vietām.
- Publicēšanas priekšnosacījumi: `backlog/vietne-ui.md` § Lapa «Valdība».

## 2026-11-16 (4) — 2d: ekstraktoru paš-atzīmes iet tajā pašā labojumu partijā
- **Mērīts** (16.11. rutīna, `.scratch/rutina-2026-11-16/`): ekstraktori atskaitēs nosauca 4 stance defektus, ko atkārtota saglabāšana nelabo (753951, 753933, 753984, 753980); `@stance-checker` no tiem atzīmēja 1 (753980).
- **Lēmums:** `/dienas-rutina` 2d — šādas atzīmes orķestrators pēc avota lasījuma liek tajā pašā `apply_stance_fixes.py` failā.

## 2026-11-16 (3) — Pārbaudes, kas palaida garām zināmu defektu: citāts, «norāda», `document_nr`
- **`apply_stance_fixes.py` raksta `quote`**, tikai ja tas burtiski (arī garumzīmes) ir pozīcijas dokumentā, citādi atsaka partiju; rollback atjauno arī `quote`. Abi sargi redzēti krītam (mutācijas). 753856 citāts ierakstīts.
- **RUBRIKA 6. klase:** faktu pasniedzošs verbs («norāda») uz pārmetumu nosauktai personai = B, arī aiz semikola; norāde `claim-extractor.md` § 3.6. Viens `@stance-checker` skrējiens (`docs/audits/2026-11-16-norada/`): zināmie 753546, 753867 noķerti, bet NE akli (noteikums bija rakstīts pēc tiem); 32 aklajās kontrolēs 1 jauns īsts (753843, izlabots), viltus 0; prognoze/skaitlis 0 no 3 — `backlog/agenti-pipeline.md`.
- **`document_nr`:** NULL ar numuru motīvā 118 (ne «daži»), visi no ielādēm 04–08. Labojums 138 rindām (ar 6449), tēmas atslēga nemainās (izņemot 6449), sagatavots ar rollback, izmēģināts uz kopijas; piemērots ar operatora «jā» (138 no 138). Audita 23. pārbaude: `DELETE` un `UPDATE` bez `role` vairs neizpilda — «SQL kļūdas» 9 → 0, citi skaitļi nemainīti (`tests/test_audit_dp_readds.py`).

## 2026-11-16 (2) — Atgūšanas josla `relay_quote` TV24 tvītiem
- **Mērīts** (`docs/audits/2026-11-16-relay-citati.md`): 2026-11-09…15 17 releja kontos 205 tvīti ar 251 `mentioned` pāri, izlasīti 118; žurnālistu kontos jaunu pozīciju 0, mediju kontos ar rakstu aiz saites politiķim pozīcija jau ir; TV24 — 6 no 7 ir citāts bez raksta.
- **Lēmums (operators 2026-11-16):** vispārīgu joslu nebūvēt; `recovery_survey` josla `relay_quote` tikai `RELAY_QUOTE_HANDLES` (`tv24_lv`), bez runas signāla prasības; jauns konts = operatora lēmums. Pirmais skrējiens (8 dienu logs): 1 pāris, doc 159050. `seeding.md`: relay tvītā pieminētie ir `mentioned`, ne `subject`.

## 2026-11-16 — Pārskata labojumu skripts un kopīgs nedēļas vārdu skaitītājs
- **Mērīts:** pirmais nedēļas skrējiens pēc 15.11. vārtiem — QR 5 + 0 + 0 (02.11.: 9, 09.11.: 13), nepareizu dienu 0, `unverbatim_quotes` 0; rakstītājs un QR ar vienu skaitītāju abi 974 (09.11.: 754 pret 618). `.scratch/` krājas 16 rokas `qr_fix*.py`.
- **`scripts/apply_brief_fixes.py`** aizstāj rokas skriptus (`/dienas-rutina`, `weekly-routine.md` § 2): vietas atrod pats (pārskats + rutīnas dienas vai nedēļas piezīmes un spriedzes), atsaka pie neatrasta teksta, jauna lint atraduma, publicētas piezīmes (inv. #8), necommitēta vai novecojuša rollback; agrākas dienas pārskatam patur `created_at`. Rollback teksts ir pa rindām ar `char(10)` — CRLF izrakstīts fails atjauno baitu baitā. 10 no 10 sargiem redzēti krītam (mutācijas).
- **`src.briefs.weekly_brief_word_counts`** + `scripts/weekly_brief_words.py`: viena definīcija rakstītājam un QR; tikai ziņo.

## 2026-11-15 (2) — Nedēļas pārskats: diena tikai no avota, citāti, dienas rutīnas vārti
- **Mērīts** (sesiju žurnāli `c6847bdc` 02.11., `56e83080` 09.11., QR atskaites): atradumi 9 un 13; diena ņemta no publicēšanas datuma 2 un 5 reizes; abās reizēs viena QR kārta un publicēts pēc labojumiem bez atkārtotas. `unverbatim_quotes` uz 09.11. melnraksta (`.scratch/weekly-2026-11-02/draft.md`, 26 no 29 saitēm DB): 2 trāpījumi, 1 no 3 QR citātu atradumiem.
- **`@weekly-brief-writer`:** diena tikai tvītam vai no avota teksta; citāts burtiski un nenogriezts; Self-check 11–12. **`weekly-routine.md` § 2:** dienas rutīnas labojumu un tīrās kārtas noteikumi attiecas arī uz nedēļas pārskatu.
- **`@brief-writer` Self-Check 21 precizēts:** izteikuma dienu raksta tikai tvītam vai no avota teksta — `stated_at` rakstam bieži ir publicēšanas diena. Vārti vēl nav redzēti krītam; pirmais nedēļas skrējiens 16.11.

## 2026-11-15 — Rutīnas vārti pēc 14.11. izvērtējuma: tīra QR kārta, datums «Galvenais» punktos, Jev saraksts
- **Mērīts** (sesiju žurnāli `74e93556`, `fcfe4a1e`; `claims` pēc `created_at` rutīnas dienas loga): 14.11. trešā QR kārta 22:42 — BLOCKED, 2 labojumi 22:43, apstiprināts 22:51 un deploy 22:57 bez ceturtās kārtas; 9 no 44 dienas pozīcijām ar `stated_at` 13.11., otrais «Galvenais» punkts tikai no tām; Jev izdruku nesaņēma 2 no 3 medniekiem.
- **`/dienas-rutina`:** operatoram jautā tikai pēc kārtas ar 0 § H atradumiem (atkārtotā kārta lasa visu prozu, labojumus pirms tās redz advisor; pēc piektās kārtas — stop un operatoram); Jev īso sarakstu katram balsotājam palaiž orķestrators (maksas zvani). **`@brief-writer` Self-Check 21:** punkts ar agrākas dienas avotiem nosauc dienu.
- Neviens no trim vārtiem vēl nav redzēts krītam — pirmais skrējiens 15.11. Mērķis salīdzināšanai: § H pirmajā kārtā ≤ 2 (14.11.: 5), 0 no orķestratora paša teksta (14.11.: vismaz 3).

## 2026-11-14 (5) — Docs sakārtoti: 46 arhivēti, 173 dzēsti, testēšanas recepte vienuviet
- **Atlase** (`.scratch/docs_inventory.py`, ārpus repo): docs vienība, uz kuru neatsaucas nekas dzīvs (kods, testi, `data/*.sql`, `content/`, backlogs, prasmes, aģenti, `wiki/operations`) vai tikai cits arhivējams dokuments. Pirmās kārtas nenoteiktie izlasīti; otrā kārta atlasīta pēc atsauču ķēdes, nelasot (T18). Atsauces no paliekošajiem dokumentiem nomainītas. Pierādījumu kopijas paliek bez atsaucēm. 46 dokumenti (63 faili, tīrs `git mv`) arhīvā tajā pašā spoguļa līmenī; saraksts `docs/arhivs/README.md` § 2026-11-14.
- **Dzēsti:** 172 sociālie melnraksti pirms 2026-10-15 bez atsaucēm (precedents 09-27); 12 ne-pārskatu melnraksti bez atzīmes «postēts» atjaunoti pēc statusa galvenes, `wiki/operations/monthly-routine.md`.
- **Vārti:** mirušo ceļu skaits dzīvajās virsmās (prasmes, aģenti, `wiki/operations`, backlog, CLAUDE.md) pirms 11 / pēc 13 no ~1000 (visi apzināti: plānots vai izņemts; 2 jaunie — arhīva README nosauc vecos ceļus); neizsekoto failu saraksts nemainīgs.
- **`commands.md` § Verifikācija:** «Testēšana īsumā» — iterē ar vienu failu, pilnais `check.sh` vienreiz fonā, ne reizē ar DB rakstītājiem vai otru Playwright.

## 2026-11-14 (4) — Rutīnas advisor vārti: pašu teksts, partijas, QR labojumi
- **Mērīts 14.11. rutīnā** (sesijas žurnāls, QR atskaites, `.scratch/qr_fix*_2026-11-14.py`): QR § H 5 + 1 + 2 atradumi trijās kārtās (13.11.: 7 divās) un 1 advisor labojums. Vismaz 3 no 9 radās orķestratora paša tekstā (spriedze #666, piezīmes 834 un 835), kas glabāts bez advisor; 1 radīja paša labojums; 2c 4 vakara rindas gāja bez advisor.
- **`/dienas-rutina`:** advisor pirms spriedžu un piezīmju glabāšanas (5. solis); 2c katrai partijai savs advisor izsaukums, skaitus atskaitē dala; QR labojumus piemēro pēc domas visās vietās, pēc labojuma lint + blakus teikumi, labojumus pēc pēdējās QR kārtas pirms operatora jautājuma parāda advisor.
- Strādāja: `vote_candidates` 0 procedūras rindu 11 sarakstos; Self-Check 20 — 0 locītu citātu atradumu (vārti šajā skrējienā nav redzēti krītam).

## 2026-11-14 (3) — Pretruna #69 atsaukta pēc Krištopana iebilduma
- **Operatora «jā» 14.11.** Krištopans X atbildē (doc 158160) iebilda; pilnā 1149/Lp14 ķēde (titania 2. lasījuma priekšlikumu tabula, dok. 4621): 16.04. «Par» apturēšanas priekšlikumiem Nr. 1, 17–20, viņš viens no pieciem pārvaldības priekšlikuma Nr. 10 iesniedzējiem (iekļauts Nr. 11). Publicētais teksts tos izlaida — T14 pārkāpums. `@devils-advocate`: ATSAUKT.
- `withdraw_contradiction(69)`, rollback `data/rollback_withdraw_contradiction_69_2026-11-14.sql`; claims 20702, 21177 paliek. Live `59692200`, `verify_host` 9/9, labojuma lapa izlasīta dzīvajā vietnē; 13.11. pārskatā vecais teksts paliek (precedents 13.11.).
- **Mācība:** `check_contradiction.py` ķēdē rāda priekšlikumu balsojumus ar likumprojekta aprakstu, ne priekšlikuma saturu — «Par priekšlikumu Nr. N» jāizlasa tabulā. Tāda paša ķēde ar paša balsīm vēl #65, #68 (`backlog/agenti-pipeline.md`).

## 2026-11-14 (2) — TV24 kā relay plūsma; pozīcija 18256; wiki pretrunu skaits
- **Operatora «jā» 14.11.** `tv24_lv` iesēts kā `relay` (pid 305, `organization`); `name_forms` — retas frāzes, jo tukšs saraksts liktu matcherim lietot vārdu «TV24». Tvīti ir atstāsti: pozīciju ietīt «TV24 atstāsta…» (kā 753760). Rollback `data/rollback_seed_tv24_relay_2026-11-14.sql`.
- **Pozīcija 18256** lasījās pretēji avotam (iebilst JV, ne autors) — pārrakstīta, pārembedota; `data/{fix,rollback}_claim_18256_stance_2026-11-14.sql`.
- **Wiki frontmatter `contradictions:`** skaita tikai `confirmed=1` (personas, partijas, tēmas; wiki ir spogulī). Spoguļa CI atkal zaļa (rerun 43048997029).

## 2026-11-14 (1) — X: viens garš tvīts pavediena vietā (izmēģinājums)
- **Operators 14.11.:** dienas pārskata pavedieni X «nav baigi populāri». Izmēģinājums: viens garš tvīts par vienu dienas stāstu (citāts pirmajās ~280 zīmēs, bez saites) + saite atbildē; posts kopā ar FB un Reddit par 13.11. pārskatu postēts 14.11.
- **Skatījumu skaitļu repo nav** — formāts ir spriedums, ne mērījums; operators salīdzina ar pēdējo pavedienu. Procedūra: `/social-thread` § 3a; 6 tvītu pavediens paliek kā otrs variants, līdz operators izlemj.
- Faili: `docs/tweet_bank/2026-11-14-dienas-parskats-social.md`, `docs/social/2026-11-14-dienas-parskats-{facebook,reddit-atminalv}.md`.

## 2026-11-13 (6) — Rutīna 13.11. (~103 min) un trīs labojumi 14.11. skrējienam
- **Rutīna publicēta** (live `46561b4b`): 57 pozīcijas, 6 spriedzes, 1 pretrunu kandidāts nepublicēts (operators: gaidīt). Saucēji: `docs/audits/2026-11-13-rutinas-merijumi/README.md`.
- **`src/vote_candidates.py`:** sēdes vadības balsojumi (pārtraukums, debašu laiks, kvorums, klātbūtne; 647 balsojumi) vairs nav īsajā sarakstā; zelta tests nemainīgs (top-10 12/15), 13.11. saraksti 6 → 0 procedūras rindu.
- **`@brief-writer` Self-Check 20:** citāts paša prozā burtiski (`unverbatim_quotes`), saiklis tikai no avota — 4 no 7 QR § H atradumiem 13.11. bija šīs klases.
- **`/dienas-rutina`:** operatoram QR pēdējais verdikts, kāds tas ir; rindas nemainoši labojumi drīkst iet `check.sh` laikā; sēdi pārbaudīt titania kalendārā. RT pakošana nav mainīta (31 pozīcija no 1 902 RT 30 d).

## 2026-11-13 (5) — Pretrunas #69 un #70 publicētas; #71 paliek kandidāts
- **Operatora «jā» 13.11.** pēc pārskata ar advisor: #69 Krištopans (Rail Baltica) un #70 Švinka (Rail Baltica valdes amatu savienošana) `confirmed=1`; rollback `data/rollback_confirm_69_70_2026-11-13.sql`. Live `676f8402`, `verify_host` 9/9, abas lapas izlasītas dzīvajā vietnē, `pretrunas/71.html` → 404.
- **Pirms publicēšanas pārbaudīts pirmavotos:** #70 datums likumi.lv/ta/id/369888, tvīta saite ved uz ministra priekšlikumu, debašu citāti ir Švinkas runā (doc 83269); #69 tvīts nav ne atbilde, ne citāts (X publiskais ieraksts), pozīcijas 20702 `stated_at` 21.05. → 20.05. Teksti pārrakstīti (`data/{fix,rollback}_pretrunas_69_70_71_2026-11-13.sql`): pirmais teikums pasaka, ko balsojums dara; lapas pirms «jā» renderētas no DB kopijas un izlasītas telefona platumā.
- **#71 Mieriņa nav publicēta** (`confirmed=0`): fakti pareizi, bet solījumu viņa daļēji izpildīja (atbalstīja šauro likumu, noraidīja lietderības revīzijas), un lapas «Darbi» kartīte priekšlikuma balsojumam nepasaka, ko priekšlikums paredzēja. Atvērts: `backlog/agenti-pipeline.md`.

## 2026-11-13 (4) — Vēsturiskais pārgājiens: vecās pozīcijas pret balsojumiem, 3 nepublicēti kandidāti
- **Ceļš:** īsais saraksts (top-10 likumprojekti pozīcijai) → Jev priekššķirotājs (`src/vote_candidates.py` `VOTE_INSTRUCTIONS` v2; zelta tests `eval_vote_jev.py`: pie θ = 0,3 zelts 8/13, nejaušo pāru paliek 1,6 %) → filtri (pieprasījumi `/P14`, procedūra) → `@contradiction-hunter` → `@devils-advocate` ar bināru verdiktu → `store_contradiction()`.
- **Mērīts:** 3 385 pozīcijas pirms 19.08., 30 412 pāri, Jev 0,93 USD; Opus lasīja 347 pārus divās kārtās (~1,4 milj. tokenu): 1. kārtā 2 no 187, 2. kārtā 1 no 160. Glabāti ar `confirmed=0`: #69 Krištopans, #70 Švinka, #71 Mieriņa (visi `minor_shift`). Skaitļi un rīki: `docs/audits/2026-11-13-pretrunu-faktu-parbaude/README.md` § 6.
- **Apstājos pie p 0,4;** slānis 0,3–0,4 (443 pāri) nav lasīts — lēmums operatoram pēc triju kandidātu izvērtēšanas. Dienas rutīnā Jev solis balsojumiem NAV iesiets (tikai īsais saraksts).
- **Faktu vārti pirmo reizi īstā glabāšanā:** 3 rindas, 0 atteikumu. `PĀRBAUDI [priekšlikums]` atdalīts no `[procedūra]` — priekšlikuma balsojums ir saturisks grozījums.

## 2026-11-13 (3) — Solījumu izmēģinājums: jaunu pretrunu nav, paliek gaidīšanas saraksts
- **Mērīts:** 15 amatpersonu 148 pozīcijas ar solījuma vai izslēgšanas vārdu, 4 `@contradiction-hunter` + 1 `@devils-advocate` (~1,05 milj. Opus tokenu): īsti solījumi 92, turēti 35, gaida notikumu 33, lauzts 1 (jau publicētā #39), jaunu pretrunu 0 (2 kandidāti, abi noraidīti). Tabula `docs/audits/2026-11-13-pretrunu-faktu-parbaude/solijumi_triage.json`, README § 5.
- **Lēmums pēc iepriekš noteikta kritērija:** medības pārējiem 79 politiķiem nepaplašina, kamēr 33 gaidošie nav pārbaudīti pie pirmā notikuma — jaunās valdības uzticības balsojuma (pēc tam 2027. gada budžets). Saraksts pa notikumiem: README § 5 «Gaida».

## 2026-11-13 (2) — Pretrunas faktu pārbaude ir pastāvīgs solis
- **`scripts/check_contradiction.py`** (`--draft` pirms glabāšanas, `--id` pirms jautājuma operatoram, `--published`) izdrukā faktu lapu — paša balss, frakcijas sadalījums tajā balsojumā, visa `document_nr` ķēde — un salīdzina ar kopsavilkumu. `KĻŪDA` aptur: izdomāts citāts, «visa frakcija» pie sadalītas frakcijas, nepieminēta atturēšanās.
- **Mērīts** (`docs/audits/2026-11-13-pretrunu-faktu-parbaude/replay.py`): veco tekstu 37, ar kļūdu 7. Viltus trāpījumu īpatsvars nav izmērīts (33 publicētās rakstītas pret to pašu pārbaudi); 13 atteiktie citāti izlasīti: 5 pārstāsti, 6 locīti vai saīsināti, 2 saīsināti nosaukumi. Mašīna noķer daļu, tāpēc faktu lapu lasa `@devils-advocate` arī pie tīra rezultāta.
- **Cietie vārti (operators 2026-11-13):** `src.db.store_contradiction()` rindu ar `KĻŪDU` atsaka (`ValueError`), `src.tools` apvalks atgriež `fact_check`; partiju pretrunām nepiemēro. Locīts citāts pēdiņās ir atteikums — stingrāk nekā `store_tension()` (12.11.), jo pretruna ir publisks apgalvojums par cilvēka vārdiem. Tests `tests/test_check_contradiction.py` (3), 5 mutācijas.
- **Balsojumu īsais saraksts** `scripts/vote_candidates.py`: dienas pozīcijai 10 tuvākie likumprojekti ar paša balsīm; sēdes dienā `--votes-day` likumprojektam 10 tuvākās pozīcijas. Zelta tests (`eval_vote_candidates.py`, 13 publicētās, mērīts paraugā): top-10 ir 10 un 12. Palaiž orķestrators, mednieks lasa pirmo; T9 strukturālā pārbaude paliek. Divas vecas puses (#65, #66, #68) saraksts pats neatrod. Tests `tests/test_vote_candidates.py` (2), 3 mutācijas.
- Medību raža (57 % noraidīto kandidātu ir «cits jautājums» vai «savienojamas pozīcijas») un kur vēl meklēt (706 solījumu pozīcijas, 276 programmu solījumi, 3 405 pozīcijas bez balsojumu pārbaudes): tā paša audita README § 2 un § 4.

## 2026-11-13 — Pretrunu teksti: vispirms «par ko», konteksts atsevišķi; 5 atsauktas
- **Operators par #68: «grūti saprast, nezinu, par ko tie balsojumi».** Visas 37 publicētās pretrunas pārskatītas (4 Opus palīgi + savstarpēja pārbaude pret avotiem, `.scratch/c-rewrite/check.py`, `facts_diff.py`): 32 pārrakstītas (12 ar kļūdainu publicētu faktu, piem. «visa frakcija atturējās»), 5 atsauktas ar `withdraw_contradiction()` pēc `@devils-advocate` (#4, #6, #15, #18, #24 — pamata nav). Rollback `data/rollback_pretrunas_parrakstitas_2026-11-13.sql`; live `3adbf092`.
- **Noteikums** `quality-bars.md` § Pretruna: pirmais teikums pasaka, par ko bija balsojums; konteksts tikai `[Konteksts: …]`. `src/models.py` atsaka tukšu «[Konteksts]» un kvadrātiekavas citātā (#68 renderējās ar tukšu kastīti).
- **Rūts «Likumprojekts»** abās pusēs, ne tikai jaunākajā; priekšlikuma balsojumam bloku nerāda (#65: «Pieņemts 89:0» blakus noraidītam priekšlikumam). Testi `test_og_card_vote_side.py` (2 jauni, mutācija).
- Saglabātajos pārskatos paliek vecie pretrunu teksti (labojums mainītu satura hešu un prasītu jaunu apstiprinājumu) — apzināti nelabots.

## 2026-11-12 (2) — Rutīna: 2c solim pastāvīgs rīks; spriedzes apraksta pēdiņas pret avotu
- **`scripts/resolve_needs_review.py`** aizstāj ikdienas vienreizējo skriptu (20 tādi `scripts/`): `--list` izdrukā dienas rindas ar avotu, `--decisions` → `--write-rollback` → commit → `--apply`; raksta tikai `claims.reasoning`, atsaka visu partiju, ja rinda nesākas ar marķieri vai rollback nav commitēts. Pārbaude: 11.11. izvērtējuma atkārtojums uz DB kopijas — 18 no 18 `reasoning` sakrīt ar produkciju; 2 testi, 4 mutācijas.
- **`store_tension()` ziņo (stderr, glabā tāpat)** par «…» fragmentu, kas nav burtiski avota vai mērķa dokumentā (`src.support.unverbatim_quotes`; nosaukumi — lielais sākumburts un ≤ 3 vārdi — izlaisti). Mērīts: seši no 12 `@quality-reviewer` spriedžu labojumiem četrās rutīnas dienās (05., 07., 08., 11.11.) bija šī klase; 30 dienās 15 karogi 140 spriedzēs, izlasē 3 no 5 ir locījums, tāpēc atteikuma nav.
- Mērījumi, ielādes laika sadalījums un neieviestais priekšlikums (RSS reizē ar X): `docs/audits/2026-11-12-rutinas-uzlabojumi/README.md`.

## 2026-11-12 — Atradumi: arhīva kopija ar 404 nav pazudusi; UR akcionāru datu kopa slēgta
- **Wayback kopiju, kas atbild 404, nenomaina un neizņem — pieliek otru blakus.** Četras kopijas, kas 08.–11.11. atbildēja 404 ar tukšu CDX, 12.11. atkal atvērās, tāpat 11 no 14 agrāk nomainītajām (`docs/audits/2026-11-12-arhivs/README.md`). Noteikums: `wiki/operations/deploy.md`. Saites rakstos atjaunotas blakus 11.11. kopijām.
- **UR datu kopa `stockholders` vietnē data.gov.lv 12.11. vairs nav publiska** (404; CKAN «Pieeja liegta»). Trijos rakstos un tāfelē piezīme ar atsauci uz Satversmes tiesas 09.11. spriedumu; cēlonību neapgalvojam, saites paliek. Jauniem atradumiem tas neko nemaina (CHANGELOG 2026-11-09 (3)).
- **Pilna avotu pārbaude:** 262 no 272 adresēm atbild 200; 84 lapām mainīts teksts, 76 pamatteksts identisks (`docs/audits/2026-11-12-avoti/README.md`, `check.py` + `retry.py` + `triage.py`).
- Abus labojumus pirms deploy lasīja advisor un Sol; live `f1fa7a28`.

## 2026-11-11 (2) — Balsojumu tēmas: visas partijas piemērotas; Jev neievēro 8. noteikumu nodokļos
- **Piemērots un live** (deploy `b49509f7`): b04–b10, b04k, kor1111 — 4 338 balsojumi, 380 629 pozīcijas snapshotā, visur `collisions=0`, `parity_mismatch=0`; `vote_topics.py status`: ar lēmumu 2 746 no 2 750 (bez lēmuma 4 budžeta likumi, `pending` 863/Lp14). Skaitļi un rollback: `data/saeima_topic_gold/BATCH_LOG.md`.
- **Jev auto nodokļu likumprojektos kļūdās 33/110** (vienas nozares PVN, akcīze, IIN atvieglojums → «Budžets un finanses» pret 8. noteikumu); visi laboti, atlikušie 52 auto ar nodokļu vārdiem izlasīti — 0. Ielādē tas paliek: priekšlikums `pending` nodokļu likumprojektiem — `backlog/saeima.md`.
- **Partijas pārbaudes kārtība** (rīki `docs/audits/2026-11-11-balsojumu-temas/`): pārskatāmie + 20 auto izlase + visi auto nodokļu dokumenti pret avotu; rubrikas piemēri pirms freeze (`rubcheck.py`, 116/116). 7 operatora jautājumi `backlog/saeima.md`.
- **Atradums Višvanati:** HEA reģistra 9. augusta Common Crawl kopija (pārbaudīja Sol un advisor; operatora «jā» 11.11.).
- **Operatora lēmumi (rubrika):** 863/Lp14, 74/P14 → «Budžets un finanses» (kor1111b); grupu nodokļu atvieglojumi, budžeta pārdales, 420/Lp14, 1240/Lp14, 570/Lp14 paliek; precedenti RUBRIKA.md § Operatora lēmumi 2026-11-11, `RUBRIC_VERSION` nemainās (Jev promptā tikai «Ietver»).

## 2026-11-11 (1) — Saeimas lapa: amati no kurēta YAML, iepriekšējās Saeimas lēca, partiju krāsas pēc logo
- **Amati** (Prezidijs, frakciju vadība, komisiju statuss): `data/saeima15_amati.yaml` no saeima.lv (kopijas ar SHA `docs/audits/2026-11-11-saeima-amati/`; 100/100 vārdi = CVK saraksts, 18/18 amati vārds vārdā); lapa `tracked_politicians.role` nelasa. Ielādētājs krīt pie neievēlēta vārda, saraksta bez frakcijas ieraksta vai cita komisiju statusa. § Ne-darīt 37 paliek. Dizains: `docs/superpowers/specs/2026-11-11-saeimas-lapa-amati-design.md`.
- **Lēca «Balsoja N. Saeimā» = `SAEIMA_CONVOCATION − 1`:** pēc 03.11. pārslēgšanas tā rādīja pašreizējo Saeimu (98/100), tagad iepriekšējo (41/100; skaits = deputāti ar ≥1 nodotu balsi titania URL `LIVS<N>`, renderētā `saeima.html` 11.11.). `tests/test_render_saeima.py`, pierādīts ar mutāciju.
- **Partiju krāsas pēc logo** (operators 11.11.): AS #f5ae00, LPV #d4264e, SV-AJ #6a55d0, NA #7e1c3a, PRO #f06a1c, JV #4cae5a — `data/{fix,rollback}_party_colors_2026-11-11.sql`; logo kopijas `docs/audits/2026-11-11-partiju-krasas/`. dataviz validators (visi pāri): normālai redzei ≥ 15,1, CVD 6,8 (iepriekš PRO↔JV 0,9).
- **Krāsu vai veidņu maiņai vajag pilnu `.venv/Scripts/python.exe -m src.render`:** `check.sh` renderē tikai `dashboard,blog,static` (11.11. pēc `check.sh` kokā vēl bija vecās krāsas).

## 2026-11-10 (3) — X: citētais tvīts un atbildes vecāks kā konteksts
- **Defekts:** `fetch_user_replies` no sarunas bloka ņēma tikai pirmo elementu (svešu vecāku), politiķa paša atbilde pazuda (pašu `@`-tvīti 56 no 8 251 / 30 d, plāns `docs/plans/2026-11-10-citetais-tvits.md`). Tagad atgriež tikai pašu tvītus; svešs vecāks, sarunas sākums un citētais tvīts glabājas `documents.context_json`, nekad `content` (matcher, `support`, embeddingi to neredz).
- **Operators (2026-11-10):** sveši vecāki vairs nav dokumenti (esošās rindas paliek); publiski tikai «↪ Atbild @x» / «Citē @x» ar saiti, bez svešā teksta; ekstraktors kontekstu redz `get_politician_documents()['context']`.
- **Dedup:** identisks tvīta teksts no cita autora vai ar citu vecāku tagad ir atsevišķs dokuments (URL-sālīts `content_hash`), agrāk to klusi nometa. `log_action` raksta `ctx_quote`, `ctx_reply`, `ctx_missing`, `foreign_parents_skipped`.
- **Pārbaude:** `tests/test_x_context_e2e.py`, pierādīts ar mutāciju. Īsta X ielāde DB kopijā (15 kontu): 74 dokumenti, 0 dubultu pēc tvīta ID, svešs teksts renderā 0 trāpījumu. Atbilžu ceļam ir fiksēta robeža `REPLIES_DATE_FLOOR` = 03.11. (`replies_before_floor`). Avota lasītāji (`@stance-checker`, `@devils-advocate`, 2c) lieto `get_claim_source()`. Kolonna produkcijā kopš 10.11. 20:00 (`data/rollback_context_json_2026-11-10.sql`). Atpakaļaizpilde (7. solis) nav darīta.

## 2026-11-10 (2) — Valdības maiņas diena: periods bez frakcijām un pārslēgšanas skripts
- **Defekts pirms notikuma:** `seed_coalition_periods.py` koalīciju atvasināja tikai pēc `faction`; 15. Saeimā tā ir NULL visām rindām, tāpēc jaunās valdības periods būtu ar tukšu koalīciju. Tagad šādā balsojumā grupē pēc `tracked_politicians.party` → `parties.short_name` un izdrukā saucēju; tukša koalīcija ir STOP.
- **`scripts/government_switch.py`:** partiju `coalition_status` un ministru `role` pēc plāna — sagatave, sausais skrējiens ar audit 24 simulāciju, fix + rollback SQL, piemērošana vienā transakcijā. Secība: `wiki/operations/seeding.md` § Valdības maiņas diena.
- **Pārbaude:** `tests/test_seed_coalition_periods.py` 3, `tests/test_government_switch.py` 2 passed, jaunie pierādīti ar mutāciju; ražošanā sausais skrējiens «3 periodi jau ir». Uz īsta 15. Saeimas balsojuma vēl nav darbināts.
- **Nav sagatavots:** ja titania vēlāk reģistrēs frakcijas ar citām etiķetēm nekā `short_name`, perioda rinda būs jāsaskaņo ar roku (audit 24 to parādīs).

## 2026-11-10 (1) — Verdikti 2026-11-09: četri jauni vārti un kolonna VAD paterniem
- **Saraksts un statusi:** [`docs/verdikti-2026-11-09.md`](../docs/verdikti-2026-11-09.md) (48 lēmumi; operators apstiprināja visus ieteikumus).
- **`store_tension()` atsaka avotu, kas vecāks par 7 dienām** (`TENSION_MAX_SOURCE_AGE_DAYS`; spriedze datējas ar izveides dienu). Mērīts: 587 no 588 spriedzēm ir avota `published_at`, pēdējās 30 dienās 0 no 123 būtu atteiktas. Bez nolasāma datuma — glabā ar brīdinājumu.
- **Paywall ievads pēc teksta, ne `is_paywall`:** `src.quality.paywall_marker()`; `save_analysis` tādai pozīcijai pieliek `NEEDS_REVIEW` un ziņo `paywall_stub`. Delfi frāze ir 456 no 2 119 delfi.lv web dokiem un 0 no 1 663 pārējiem; 38 izlasīti, 0 viltus trāpījumu.
- **`tracked_politicians.vad_negative_patterns`:** VAD filtrs lasa to kopā ar `negative_patterns`, ziņu matcher tikai `negative_patterns`. VAD tādvārža paternu turpmāk liek jaunajā kolonnā (`/seed-entity`, `vad-declarations.md`); esošās vērtības nav pārvietotas (`backlog/matcher.md`).
- **Atgūšanas zīme** `mark_recovery_evaluated()` (`logs`, derīga līdz doka `scraped_at` maiņai); attēla prompts no pašreizējā `content` (`current_visual_brief()`); noteikumi «retvīts par sevi» un «nozieguma pārmetums bez apsūdzības» promptos.

## 2026-11-09 (4) — Instrukciju pārskats: `@stance-checker` pastāvīgs, frakcijas pārbaude 15. Saeimā
- **`@stance-checker`** no izmēģinājuma (10-15) kļūst par `/dienas-rutina` soli 2d (operators). `print_routine` to nerāda; pēda — JSON fails un rollback commits.
- **Frakcijas disciplīna, kamēr `faction` NULL visām balsojuma rindām** (8643: 96/96, 8644: 98/98; handoff 09.11.): `faction IS NULL` atgriež visu Saeimu, tāpēc mednieks un `@devils-advocate` grupē pēc `tracked_politicians.party` un to pasaka kontekstā. Pagaidu izņēmums no T6 korolāra (operators); beidzas ar pirmo ne-NULL frakciju balsojumā.
- **No privātās atmiņas uz repo:** pārskats tikai pēc vakara ielādes (09-07) un Saeimas dienā pēc `/saeima-ingest` (`/dienas-rutina` 7. solis); Atradumu labojumiem advisor + Astra (`deploy.md`, 11-04); `CLAUDE.md` § Session Start nosauc `docs/HANDOFF-*.md`.
- Atsauču pārbaude: 778 ceļi un simboli 75 instrukciju failos, 15 neatrisināti, visi vēsturiskas piezīmes vai paraugi (skripts nav repo; vienreizējs).

## 2026-11-09 (3) — Satversmes tiesa: AS akcionāru dati vairs nav publisks avots
- **Fakts:** lieta Nr. 2024-01-01 (09.11.2026) — normas, kas ļauj ikvienam bez pamatojuma iegūt AS akcionāru (fizisko personu) datus, neatbilst Satversmes 96. pantam; zaudē spēku publicēšanas dienā.
- **Lēmums (operators):** uz pilnām UR `stockholders` kopām (arī mūsu Wayback kopija, izveidota pēc sprieduma publicēšanas) publiski NEsaitējam; Višvanati rakstā tikai ziņa par spriedumu un par saglabāto kontrolsummu. Pierādījums: `docs/audits/2026-11-09-akcionari/README.md`.
- **Sekas:** jauniem atradumiem (arī NVO×VAD) UR akcionāru atvērtie dati nav avots; privātus AS akcionārus vārdā nenosaucam.

## 2026-11-09 (2) — Ops panelis pieņem POST tikai no sevis
- **Lēmums:** `src/dashboard/server.py` atsaka POST bez `HX-Request: true` vai ar svešu `Origin` (403) un svešu `Host` (400, `TRUSTED_HOSTS`). Jaunai paneļa darbībai jābūt HTMX `hx-post`, parasta `<form method=post>` saņems 403. Audits 2026-11-07 § 1 (4): svešas lapas POST sasniedza deploy.
- **Aktivitāšu panelis:** kursors = tabulas `MAX(id)` pirms nolasīšanas, atbilde to nes `hx-swap-oob`; lapošana pēc apvienošanas, filtrs SQL pirms `LIMIT`. Budžets = `MONTHLY_BUDGET_USD` (20, ne 5).
- **Pārbaude:** `test_cross_site_post_cannot_trigger_deploy` un divi aktivitāšu testi pirms labojuma krita; dzīvais panelis: svešs POST 403, svešs Host 400, savs 404 (neesošs attēls), «guardrail» 0 → 20 rindas.

## 2026-11-09 (1) — B2 priekšvārda veto salīdzina vārdus bez garumzīmēm
- **Lēmums:** priekšvārda pārbaudes (B2 veto, kopīgā uzvārda izšķiršana, parastā vārda uzvārds) salīdzina arī diakritiku salocīto formu (`src/matcher.py::_fold_diacritics`): «Ainārs Latkovskis» tekstā apstiprina DB «Ainars» un otrādi (doc 148016; 6 doki / 5 saites kopš 09-01, `backlog/matcher.md` vēsture `git log --grep=B2`).
- **Pārbaude:** `tests/test_matcher.py::test_foreign_first_name_veto_folds_diacritics` pirms labojuma krita; `scripts/eval_matcher_collisions.py` (jauns `fold` slēdzis, rinda `B2D2HC_nofold`): fp_links 2 → 2, gold 3800 → 3803 / 3895, silver_added bez izmaiņām (1540 abās rindās), fidelity 943 doki / 0 neatbilstību. Kopīgā uzvārda zaru tests pierādīts ar mutāciju; parastā vārda zaram testa nav.
- Vēsturiskās saites nav pārskenētas; labojums darbojas uz jaunām ielādēm. Blakus: «Ilja Ivanovs» → pid 92 (agrāk `None`; vecais un jaunais `match_politician` salīdzināti), tāpēc § Ne-darīt rinda par `audit_matcher_name_forms` mūžīgo karogu izņemta — nākamajā `/audit-integrity` karogam jāpazūd.

## 2026-11-07 (2) — Koda pārskats: CI labojums, aģentu frontmatter, instrukciju drifts
- **Pārskats** (36 aģenti, tikai lasīšana): [`docs/audits/2026-11-07-koda-parskats/README.md`](../docs/audits/2026-11-07-koda-parskats/README.md); atlikums — `backlog/repo-higiena.md`.
- **CI sarkans kopš 04.11.:** `_TextFinder._pending` pārrakstīja Python 3.11.18/3.14 `HTMLParser` lauku (`5467998a`). **`@weekly-brief-writer` neielādējās kopš 01.11.:** `: ` aprakstā salauza YAML; vārti `tests/test_prompt_frontmatter.py` (bez labojuma krīt uz abiem failiem).
- **Noteikumi saskaņoti ar kodu:** T15 — renders pārskatu bez `publish_approvals` rindas kokā neliek, tāpēc atļauju ieraksta pirms rendera (`/dienas-rutina`); frakcijas disciplīnas noteikums (11-06) pārnests uz `/deep-check`, `@devils-advocate` un `historic-engine.js` (tur arī `reviewed=True`, `headline`); nesasaistīts deputāts = STOP un ziņojums operatoram (trīs pretrunīgas vietas → viens noteikums), `name_forms` aģents nepievieno.
- **Sīkumi:** `wiki-tools.md` paraksti, budžets = `MONTHLY_BUDGET_USD`, `file:line` → `file::simbols`, X sīkdatņu sloti 1–5; saraksts — audita beigās.

## 2026-11-07 (1) — `store_vote()` balsojuma identitāte ir arī (datums, laiks ar sekundēm)
- **Lēmums:** tas pats brīdis ar citu saiti = tas pats balsojums; patur esošo saiti, `logs` `saeima_vote_same_moment`; citas kopsummas → `ValueError`. Mērīts: `saeima_votes` 8 528 rindās 0 sakritību pēc (`vote_date`, `vote_time`).
- **Pārbaude:** `tests/test_saeima_vote_same_moment.py` pirms labojuma krita 2 no 3. Dzīvā darba kārtība pastāvīgo saiti nerāda, tāpēc `parentID=` sēdes dienā paliek (`backlog/saeima.md`).
- **Noraidīts ar mērījumu:** iestāžu `subject` demotēšana web dokos (`BACKLOG.md` § Ne-darīt).

## 2026-11-06 (3) — Rutīna: pretruna #66 nepublicēta; relay tvīts atnesa dienas galveno faktu
- **#66** (Šmits, `minor_shift`) `confirmed=0`; četri Kulberga 753287 pāri noraidīti, jo likumprojekta saturs nav zināms (`logs` `contradiction_hunt` 06.11.).
- **753284** `stated_at` → 2026-11-04 (intervija doc 150012); **role** Bartaševičam, Kozlovskai, Šmitam (`data/rollback_roles_2026-11-06.sql`). NEEDS_REVIEW rinda 92 → 1 (#123): 41 izvērtēta, 35 pārrakstītas un pārembedotas, 15 dzēstas (`docs/audits/2026-11-07-needs-review/plan.json`, `data/rollback_needs_review_queue_2026-11-07.sql`).
- **Mācība:** ingest atnesa TV3 tvītu (152184), ne rakstu; pozīciju atrada `@brief-writer` lasījums. Vārti nav uztaisīti, sk. `backlog/avoti.md`.

## 2026-11-06 (2) — Operatora lēmumi: frakcijas disciplīna, #65, balsojuma puse pretrunā
- **Noteikumu konflikts:** frakcijas disciplīna ierobežo smagumu līdz `minor_shift`, nevis noraida (`quality-bars.md`, precedents #58). Noraida, ja nav paša runātāja vārdu par to pašu jautājumu.
- **Balsojuma puse:** pretrunu kartītēs un saišu grafā `saeima_vote` pusē ir politiķa balss un rezultāts (`ballot_line()`), ne likumprojekta apraksts (T20 stance nemainās). Tests `test_detail_page_pane_shows_the_politicians_ballot_not_the_bill_line`.
- **#65** (Ņenaševa): stenogramma un balsojumi 8/8 pārbaudīti, konteksts papildināts, paliek `confirmed=0`, līdz operators atļauj publicēt. **Rancāne** paliek noraidīta; atvērt tikai, ja atrodas viņas pašas izteikums par atcelšanas atbalstu (FP6 izņēmums, 2026-10-23).
- **Dati:** Velps 753195 konteksts atrasts un izvērtēts; T1 saites: 4 noņemtas, 2 → `mentioned` (`data/rollback_lemumi_2026-11-06.sql`). Slēgti bez izmaiņām: Vītols 7322→14452, Kulbergs 20541→724941, Kulbergs 753176 (LSM apstiprina saturu), 8644, #602, Mūrniece 151221, Stepaņenko 151214.

## 2026-11-06 — Pārlūka testi: statiskās lapas no diska, viena vieta iestatījumiem
- **Cēlonis mērīts** (`saites.html`, 400 ielādes, 8 s limits; `.scratch/testdiag/goto_variants.py`): HTTP/1.0 serveris 50 noildzes, HTTP/1.1 0 un 1, bez TCP 0. Agrākais novērtējums «~1 uz 1000 lapu» bija par zemu; svešie saimnieki un slodze nav cēlonis (5/300 arī miera stāvoklī). Kļūst redzams arī `ERR_CONNECTION_RESET`.
- **`tests/_browser_env.py`** (viena vieta, ap 35 failu nepārraksta): vienkāršs statiskais serveris → atbildes no diska; pārējie HTTP/1.1 un rinda 128; `reduced_motion` pēc noklusējuma (`::details-content` pāreja kopš 10-23 sagāza `inner_text()`); `Page.goto` 1 atkārtojums ar pytest brīdinājumu. Testu nedzēsa, atkarības nepievienoja.
- **Pierādījums:** `tests/test_browser_env.py`; `check.sh` 2× pēc kārtas 4115 passed, 0 atkārtojumu, 6 min 15–45 s (pirms: 13–15 kļūmes, 10 min 54 s).
- Testu skaita griešana nav izlemta: vispirms jāmēra dublēšanās (24.09. mērījums mērīja mutāciju, ne pārklājumu pārklāšanos).

## 2026-11-05 — Arhīva saišu pārbaude: 8 citētas kopijas vairs neatveras
- 44 adreses (`docs/audits/2026-11-04-avoti/atkartojums/recheck.json` + `probe-lens.json`): 32 HTTP 200, 11 HTTP 302, 1 HTTP 404; citētas bojātas 8. Nomainītas Višvanatu un S-Baltic rakstos; iemesls nav zināms, tāpēc par izņemšanu neapgalvojam.
- archive.ph kopiju saturu skripts nevar atkārtoti apstiprināt (429): `e1SRB` un `s6Xx4` apstiprināja operators pārlūkā; pierādījums README.
- Pārbaude: advisor + Astra. Astras precizējumi rakstā: «licensed» palicis `alt` tekstā, «cheapest» sākumlapā, Counsel kopijas stunda.

## 2026-11-04 (10) — Pagājuša sasaukuma neaizvērts amats vairs nav «pašreizējs»; titania 15 stāvoklis
- Profils `date_to NULL` no pagājuša sasaukuma rāda kā beigušos līdz `CURRENT_TERM_START` (renderā, DB nemainīta): 489 amati (`SELECT COUNT(*) FROM saeima_deputy_positions WHERE date_to IS NULL AND level!='10'`) 97 profilos rādījās kā pašreizēji. Datums sakrīt ar saeima.lv (Butāns, 14. sasaukuma profils). Tests `tests/test_render_saeima_activity.py`.
- `Saeima15_DepWeb_Public` = Basic Auth 401, ne formāta maiņa; `ingest_saeima_activity` tagad dod STOP, ne traceback (`tests/test_saeima_activity_positions.py`). 14. Saeima avotā joprojām neaizvērta: pārbaudītas 1053 rindas, 0 aizvērtu no 589.
- Atvērts, bet tukšs: 15. Saeimas jautājumi 0; debates 1 fails bez `-dkp` (2 rindas, datums NULL) nav ielādētas. Balsojumos frakcija avotā tukša (`voteFullListByNames`). Atkārtot ap 18.11.; saeima.lv ceļš — `backlog/dati-db.md`.

## 2026-11-04 (9) — X konta uzmeklēšana vienreiz, ne divreiz
- `fetch_all_x_accounts` un `fetch_twitter` tvītiem un atbildēm izmanto vienu `get_user_by_screen_name`; neveiksmīgu uzmeklēšanu atkārto. Tests `tests/test_x_lookup_once.py`.
- Dzīvi 04.11. uz 3 kontiem: 6 → 3 uzmeklēšanas, tvītu un atbilžu ID kopas vienādas. 175 aktīvajiem kontiem tas ir par 175 pieprasījumiem mazāk skrējienā.
- Laika ietaupījums troksnī nav redzams: pirmajā īstajā skrējienā X solis 690,2 s, iepriekšējo žurnālu diapazons 564–892 s (`logs/ingest*.log`).

## 2026-11-04 (8) — Tier 2 avotus ielādē vienlaikus
- `_ingest_all_async`: tier 1, tad tier 2 vienlaikus; viens domēns joprojām apstrādā vienu avotu reizē, pārlūka avoti iet pa vienam. Tests `tests/test_ingest_concurrency.py`.
- `ingest_all(dry_run=True)` uz dzīvajiem avotiem 04.11.: 367,4 s → 161,9 s (11/11 avotu, 77 → 78 dokumenti). Pirmais īstais skrējiens 04.11.: 278,4 s ar 63 dokumentiem, 22.10. bija 451,6 s ar 19 (`logs/ingest*.log`).
- X pieprasījumi un rakstu ielāde vienā vietnē paliek apzināti secīgi: pirmie konta bloķēšanas riska dēļ, otrā pieklājības dēļ.

## 2026-11-04 (7) — 31 balsojuma `summary` izlabots pret pirmavotu
- 31 `saeima_votes.summary` un 2655 no tā atvasinātās `claims.stance` (fix ar sargu katram UPDATE, `total_changes` 2748 = 31 + 2655 + 62 sarga rindas). Procedurālie, neatbilstošie un saturiski tukšie: rindas un pirmavoti `docs/audits/2026-11-04-summary-defekti/README.md`. Rollback `data/rollback_vote_summaries_2026-11-04.sql`, uz kopijas atjauno 3 tabulas pa rindām pēc SHA-256.
- Dzīvē ar pilnu renderu un deploy `16a270f1` (operatora «jā» 04.11.; `verify_host` 9/9). `document_nr` 2609/6686 un 8 atlikuma punkti — tajā pašā README.

## 2026-11-04 (6) — `parentID=` saites: atkārtojams labojums un vārti; Kulberga medību robs slēgts
- `scripts/fix_parentid_vote_urls.py`: tikai lasa, `--write` raksta SQL pāri un kartējumu; DB nemaina. Paritātes audits dod kodu 1, ja `parentID=` saite vecāka par 7 dienām (`SELECT COUNT(*) FROM saeima_votes WHERE url LIKE '%parentID=%'` tagad 0). Tests `tests/test_saeima_parentid_vote_urls.py`; 04.11. rollback uz DB kopijas: 480/480 tīri, SQL vienāds ar 04.11. pāri. Jaunā sēdē vēl nav darbināts.
- Kulbergs: 03.11. medību robs (Jev HTTP 400) atkārtots ar dzīvu Jev: #753072 ar 61 pāri, bez atzinuma 0, virs θ=0,3 0 (augstākais 0,27). 400 cēlonis nav atkārtojies, nav noskaidrots.
- Rollback `data/rollback_vote_salience_2026-11-03.sql`: tabula atrasta 03.11. ārējā kopijā (236 016 rindu); kopija rotācijā izkrīt ~decembra sākumā.

## 2026-11-04 (5) — Budžeta likumu balsojumu tēma paliek «Budžets un finanses» (operators)
- 4 budžeta likumi (836 balsojumi) paliek izslēgti no partijām; pa balsojumiem nemarķējam. Vaicājums, cena un nākamā secība: `backlog/saeima.md` § Saeimas balsojumu tēmas.

## 2026-11-04 (4) — Operatora lēmumi: #17 atsaukta, stance, saites renderā
- Pretruna #17 → `confirmed=-1` (avotā nav Siliņas vārdu; divi citāti kopsavilkumā avotos nav atrasti). #123 → 0,6 + marķieris. #11210, #548302 dzēstas (biroja balss). 8644 → `Paziņojums`/`agenda_label`.
- 18 stance pārrakstīti un pārembedoti, 5 marķieri noņemti; `open_review_queue()` 111 → 89 (`SELECT COUNT(*) FROM claims WHERE review_status='needs_review'`). Rollback `data/rollback_c065_followups_2026-11-04.sql`; rindas `docs/audits/2026-11-04-c065-triaza/parbaude.md`.
- Render pārskatos nomaina `parentID=` saites pēc kartējuma, heši nemainās (`tests/test_blog_dead_vote_links.py`); 3 sintēzes laboto tieši, bāzlīnija `render_baseline_analyses.json` atjaunota (3 rindas).

## 2026-11-04 (3) — Balsojumu saites: 480 tukšās `parentID=` → pastāvīgās
- `SELECT COUNT(*) FROM saeima_votes WHERE url LIKE '%parentID=%'`: 480 → 0; `claims.source_url`: 38 733 → 0. Kartēts pēc `(vote_date, vote_time)`, kopsummas, deputātu skaits un motīvs sakrīt 480/480; rollback `data/rollback_vote_permanent_urls_2026-11-04.sql`.
- 17 publicētajos pārskatos un 3 sintēzēs saites nav mainītas (operatora lēmums). Jaunas sēdes atkal uzkrāj `parentID=` — `backlog/saeima.md`.

## 2026-11-04 (2) — 572 pozīcijas c>0,65 bez citāta: klase tukša
- Verdikts 18 izpildīts ar 12 Codex palīgiem: 414 → 0,65; 37 tvīti ar citātu; 111 → 0,6 + `NEEDS_REVIEW`; 10 → 0,65 bez marķiera. Vaicājums un rindu lēmumi: `docs/audits/2026-11-04-c065-triaza/`; rollback `data/rollback_c065_triaza_2026-11-04.sql`.
- Novirze: šaubu rindām 0,6, ne 0,65 (claim-extractor § 4). `open_review_queue()` 0 → 111. Operatora lēmumus gaida #123 (zem publicētas pretrunas #17), #11210, #548302.

## 2026-11-04 — Četri backlog koda labojumi
- Sociālo melnrakstu kandidāti ievēro `COALESCE(confirmed,1)=1`; atgūšanu aptur tikai paša politiķa `position` no tā paša URL.
- Matcher eval `--db` nosaka arī formu un reālā matcher DB; kešs pēc skrējiena notīrīts. `link_audit_row` pie 0 atjauninātām rindām atgriež `None`.
- Regresiju testi: `test_candidates_pretrunas`, `test_recovery_survey`, `test_eval_matcher_collisions`, `test_graphics_storage`; pirms labojuma defekti reproducēti.

## 2026-11-03 (6) — Operatora lēmumi par atvērtajiem punktiem; politiķu lodziņi dienas pārskatos
- Lodziņi: dienas pārskatā pirmā pilnā vārda pieminēšana ved uz profilu ar lodziņu (`link_politicians`, tikai renderētais HTML; apstiprinājumu heši nemainās). Saiti saņem tie, kam tajā dienā ir pozīcija vai publiska pretruna (`brief_day_politician_ids()`; pret skeleta predikātu 211 dienās 0 atšķirību). Pārskata renderā 6252 / 6216 / 4468 (listed / resolved / linked). Tests `tests/test_blog_politician_links.py`.
- Kājene: klātbūtnes reģistrācija un kvoruma pārbaude nav balsojumi (`src/render/blog.py`; 588 no 8528 `saeima_votes` rindām). Mainās arī vecās kājenes.
- Pretrunu robežgadījumi (`@devils-advocate`): Ņenaševa → #65 `minor_shift`, `confirmed=0`; Kūtris (FP2), Rancāne (FP6), Daugavietis (FP3) noraidīti, pēda `robezgadijumi-2026-11-03`. Vaļējs: `quality-bars.md` («nav koalīcijas disciplīna») nesakrīt ar smaguma rubriku («whole coalition abstained» → `minor_shift`).
- `party`: `Bezpartejisks` = pārbaudīts fakts, NULL = nav pārbaudīts (`wiki/operations/seeding.md`). 753070, 753101 paturētas; T1 saites doc 149332/149309 noņemtas (`data/rollback_junction_t1_2026-11-03.sql`).

## 2026-11-03 (5) — Pāreja uz 15. Saeimu (plāns `docs/plans/archive/2026-09-27-15-saeima-sasaukums.md`)
- `SAEIMA_CONVOCATION = 15` (`01ea0218`), `CURRENT_TERM_START = 2026-11-03` (`a417d2cb`). `get_profile_kind_map`: deputy 165→91, politician 22→89, former 6→13; no 100 deputātiem, kas 03.11. reģistrēti: 91 deputy, 8 minister, 1 regional (Bartaševičs).
- 03.11. trīs sēdes: 5 atklāti balsojumi (`saeima_votes` 8641–8645), 194 balsojumu claims, 100/100 deputāti; piecas aizklātās vēlēšanas `src/saeima/unloadable.py` (`babe71e0`, 24 ieraksti). Paritāte: darba kārtībā 8, trūkst 0, neielādējami 5.
- `role`: `data/{fix,rollback}_roles_{prezidijs_frakcijas,14saeima_outgoing,15saeima_deputies}_2026-11-03.sql` (20+59+62 rindas). Operatora lēmums vakarā: SV-AJ `coalition_status` → `opposition` (`data/rollback_coalition_status_svaj_2026-11-03.sql`); ZZS un «Stabilitātei!» — pēc jaunās valdības.
- Nav izdarāms šovakar: `Saeima15_DepWeb_Public` atbild 401 (15. Saeimas amati), 14. Saeimas amati `closed=0` (589 atvērti `saeima_deputy_positions`).

## 2026-11-03 (4) — Likumprojekta lapa: procedūras balsojums nav lasījums
- Posms DB paliek `N.lasījums` (statusa noteikums 10-09 nemainās); lapā nosaukums nāk no balsojuma motīva: «Atzīšana par steidzamu» / «Iekļaušana darba kārtībā» (`src/render/bills.py::_timeline_stage_name`).
- Gadījums: 1521/Lp14 rādīja «1.lasījums Pieņemts» + 2× «Noraidīts». Pārbaudīti 1700 posmi, pārdēvēti 134 (127 steidzamība + 7 iekļaušana; visi motīvi sākas ar «Par »). Tests `tests/test_generate_bills.py::test_procedural_votes_not_labelled_as_reading` (redzēts krītam pirms labojuma).
- Vienas dienas posmi lapā balsošanas secībā (`vote_time`), ne ielādes (`id`); posms bez balsojuma — dienas beigās. Mainās 112/571 likumprojektu lapas (salīdzināta abu kārtojumu secība prod DB). Tests `test_same_day_stages_ordered_by_vote_time`; paraugs `render_baseline_bills.json` (1286/Lp14) atjaunots.

## 2026-11-03 (3) — Verdikti: noteikumu maiņas ([`docs/verdikti-2026-11-03.md`](../docs/verdikti-2026-11-03.md))
- `_vote_salience`: «Par priekšlikumu iesniegšanas termiņu/termiņa pagarināšanu…» = procedurāls 0,4 (`a5f7bae3`); glabātās `saeima_vote` vērtības pārrēķinātas — 236 016/694 604 rindu, 171 mantotā 0,3/0,6 atstāta (`scripts/recompute_vote_salience_2026-11-03.py`, rollback `data/rollback_vote_salience_2026-11-03.sql`).
- `Nebalsoja`: divi noteikumi — reitingi/sakritība to neskaita (prombūtne ≠ nepiekrišana), skaitītāji skaita (`1e3f87bd`, `tests/test_vote_count_single_rule.py::test_rankings_sample`).
- Ekstrakcijas rinda izlaiž `journalist`+`relay` twitter/x_mention dokus; `relay_media_pids()` nemainīts (`dfeb344c`). Paraksts zem iestādes dokumenta ≠ runas akts (`sloti.md`). T21 CLAUDE.md (`719241af`).
- 14. Saeima noslēgta, 15. Saeimas konstante vēl 14 (`6e639b21`); pārslēgšana — `docs/HANDOFF-2026-11-03.md`.

## 2026-11-03 (2) — Publicēšanas apstiprinājums attiecas uz saturu (audits A1)
- Operatora lēmums: jebkurš labojums pēc apstiprināšanas → atkārtoti `approve_publish.py <key>`. `publish_approvals.content_sha256` = `publish_content_hash()` (`src/briefs.py`; avota teksts, CRLF→LF); `check_output.py --publish-gate-only` atsaka, ja hešs mainījies vai ir NULL. `is_brief_published()` nemainīts. Testi `tests/test_check_output.py` (pierādīti ar mutāciju), `tests/test_publish_approvals.py`.
- Dzīvā DB kolonnu saņēma ar `init_db()` (idempotenta migrācija, to palaiž katra ielāde). Backfill `scripts/backfill_publish_approval_hashes.py --apply`: 250 rindas, 250 aizpildītas, 0 bez satura (`SELECT COUNT(*), COUNT(content_sha256) FROM publish_approvals` → 250, 250). Rollback `data/rollback_publish_approval_hashes_2026-11-03.sql`.
- Pēc backfill `--publish-gate-only`: 0 «saturs mainījies», 0 «bez satura heša» (236 pārskata lapas, 16 analīžu lapas) — pēc konstrukcijas: backfill pieņēma pašreizējo saturu par apstiprināto. Vārti krīt: DB kopijā viens bojāts hešs → bloķēta tieši viena lapa (`blog/2026-11-02.html`).

## 2026-11-03 — Rutīnas 11. solis skaita tikai veiksmīgu deploy (audits A2)
- `_check_deploy` (`src/routine.py`) lasa tikai `logs.status='success'`; paneļa `/api/deploy` pēc veiksmes vairs neraksta otru rindu (to dara `deploy.sh` ar `approved_slugs`). Testi `TestDeployStep::test_failed_deploy_*`, `test_deploy_endpoint_writes_no_success_row` — visi 3 krita pirms labojuma.
- Kļūda bija tikai iespējama, ne notikusi: `SELECT status, COUNT(*) FROM logs WHERE action='deploy'` → 243 rindas, visas `success` un no `deploy.sh`, neviena no paneļa. Audits: `docs/audits/2026-11-02-implicitie-stavoklu-automati.md`.

## 2026-11-02 — Atradums «Mākslīgā intelekta centrs» publicēts
- `content/analizes/maksliga-intelekta-centrs-2026.md` (deploy 06604f0a, operatora atļauja 11-02): 416 000 € ← Valsts kancelejas tabula (2 rindas); 6.03.2025. balsojums 73/9/0 ← titania (nav `saeima_votes`); forma 20 jautājumi / 18 obligāti ← `docs/audits/2026-11-02-mic/ms-forms-startup-2026-11-02.json`. Grafiki `scripts/oneoff-content/mic_2026_11_viz.py`.
- `@quality-reviewer` FAIL→labots: citāts «rezultāti pagaidām ir pieticīgi» bija piedēvēts Ašeradenam, stenogrammā runā Kalniņa-Lukaševica (64 apgalvojumi pret 27 avotiem; atkārtota pārbaude 13/13).
- Arhīvs `docs/audits/2026-11-02-mic/`: Wayback 14 (CDX), archive.today 5 (operators ar roku). Izņēmums: LETA 14.06.2026. nav arhivējama — tikai mūsu kopija.

## 2026-11-01 (6) — Nedēļas stāsti: nedēļas pārskats = 3–5 stāsti no koda kandidātiem
- `weekly_story_candidates()` (`src/briefs.py`) dod skeletā `STORY_CANDIDATES` komentāru (7 veidi); tēmu, bloku, «Pārējās tēmas» un pretrunu sadaļas skeletā izņemtas. Validators atsaka neaizpildītu skeletu; vecās formas pārskati paliek derīgi. Tests `tests/test_weekly_stories_e2e.py`.
- Raksta pirmdienas rītā par iepriekšējo nedēļu. Lint 7. likums «iezīmē» (`analytic-filler-iezime`) attiecas arī uz dienas pārskatiem — apzināti.
- Spec/plāns: `docs/superpowers/specs/2026-11-01-nedelas-stasti-design.md`, `docs/superpowers/plans/archive/2026-11-01-nedelas-stasti.md`.
- 11-02: «atkārtojas» slieksnis 3 dienas. Pilots 10-26…11-01 = `context_notes` #777 (5 stāsti, 61 kandidāts → 27 izmantoti; 928 vārdi pret 1 452 #699, tas pats skaitīšanas veids; aģents ~225 tūkst. tokenu, 10-11 bāzes nav). Nepublicēts.
- 11-02: QR § H #777 (59 teikumi, FIX ne BLOCKED) + advisor → 18 labojumi saglabāti #777 (svarīgākie: izdevumi «par», ne «līdz» 500 milj.; Kučinska atruna). Attēlu stils `stories` (tinte + nedēļas zelts, bez teksta), kandidāti 427–430 `approved=0`.
- 11-02: operators izvēlējās #428 (trīs paneļi); `cli brief` nedēļas noklusējums = `stories`, bez teksta (`_resolve_style`, `graphics-designer.md`). Pārskats apstiprināts publicēšanai.

## 2026-11-01 (5) — Politiķu saites ar lodziņu Atradumos
- Frontmatter `politicians:` (pilni slugi) tagad dod arī saiti + lodziņu PIRMAJAI pieminēšanai tekstā: `link_politicians()` (`src/render/_common/politician_links.py`, `assets/polpop.js`), tests `tests/test_politician_links.py`. Plāns `docs/superpowers/plans/archive/2026-11-01-politiku-lodzini.md`.
- Tikai pilnais vārds burtiski ar vārdu robežām; uzvārdu/locījumu meklēšanas nav (T1). Vārds, kas minēts tikai avota `<a>` iekšā, paliek bez saites. Neatrasts vārds = stderr ar saucēju (listed / resolved / linked), ne izņēmums — dienas pārskati to lietos tālāk.
- Lodziņā balsojumu skaits = profila čips (viss vēsturiskais bez klātbūtnes); «apmeklējuma» rādītāja vietnē nav, netiek izgudrots.

## 2026-11-01 (4) — Atradums «Sabiedriskais medijs skaitļos» (LSM) publicēts; dati publiskajā spogulī
- `content/analizes/lsm-2026-skaitlos.md` (operatora atļauja 11-01): finanses no LSM 2025. g. pārskata un SEPLP izpildes analīzes (SHA-256 sakrīt), TV/portāla skaitļi pārrēķināti no CSV, balsojumi `saeima_votes` 6076, 8518–8519, 8535–8538 (frakcijas pa `vote_id`). Grafiki `scripts/oneoff-content/lsm_2026_11_viz.py`.
- Operatora lēmums: `docs/audits/2026-11-01-lsm/` (ar `dati/`, `-text`) ir publiskajā spogulī — vienīgais izņēmums no `docs/audits` izslēguma.
- Atrasts: analīžu attēlu atvasinājumi netiek pārzīmēti pēc PNG maiņas (`backlog/vietne-ui.md` [FIX]); CI `runs-on: ubuntu-24.04` (26.04 bez Playwright).

## 2026-11-01 (3) — Atradums «Pilsonība ar Saeimas balsojumu» publicēts; Saeimas avotus nearhivē
- `content/analizes/pilsoniba-ar-likumu-14-saeima.md` (deploy b2035f72, operatora atļauja): 11 akti 14. Saeimā; galīgie balsojumi `saeima_votes` id 4364…8476, frakcijas pa `vote_id` (T6). Pārbaudes: Codex gpt-6.1-sol 191 PASS / 12 FIX (ievērsti), `@quality-reviewer` FAIL→labots. Grafiki `scripts/oneoff-content/pilsoniba_2026_11_viz.py`.
- Operatora lēmums: `*.saeima.lv`, «Latvijas Vēstnesis», likumi.lv skaitās oficiāls reģistrs — nearhivē (`wiki/operations/quality-bars.md`). Publicēts ar apzinātu izņēmumu: mediju avoti (LSM ×5, LETA, press.lv) vēl nav arhivēti — `backlog/saeima.md`.
- archive.ph automatizētam pārlūkam rāda CAPTCHA → mediju lapas saglabā operators ar roku; avotu kopijas + SHA-256 `docs/audits/2026-11-01-pilsoniba/`.

## 2026-11-01 (2) — Atradumu avotu pārbaude: S-Baltic portāls pārrakstīts 3. reizi, 6 jauni Zenodo ieraksti
- `docs/audits/2026-11-01-parbaude/` (`diff01.py` pret 31.10. kopijām): 152 salīdzinātas, 104 identiskas; būtiskas izmaiņas tikai euresidencies.com/sbaltic.com (Hoppstaedter vārds 0 no 12 lapām, «5-year» → «up to 2 years», /counsel → 301) un Zenodo (konts 24258, 6 ieraksti 31.10.). Pārējie 7 atradumi: 31/31 saite 200.
- S-Baltic: rindkopa «Portāla izmaiņas 1. novembrī», laika līnija, 3 teikumi pagātnē; Wayback 1.11. kopijas pārbaudītas ar CDX. Višvanatu raksts: rindkopa par 6 ierakstiem (PDF darbavieta = JRN Rajasthan Vidyapeeth). Abiem «Papildinājumi».
- Ārējās izpētes salīdzinājums (Codex gpt-6.1-sol, tikai lasīšana): 0 pretrunu; 1 formulējuma + 9 papildinājumu ierosinājumi lokālā piezīmē — operatora lēmums, nav ieviesti.

## 2026-11-01 — Rīta ielādes `--help` un rutīnas dienas robeža ielādes uzskaitē
- `scripts/morning_ingest.py` nolasa argumentus PIRMS jebkura soļa: `--help` → palīdzība, nezināms arguments → kods 2, nekas nesākas (22.10. un 31.10. `--help` palaida īstu ielādi). Tests `test_arguments_are_parsed_before_any_step` (pirms labojuma krita).
- 1. solis (`src/routine.py::_check_ingest`) un pārskata «DIENAS STATS» dokumentu skaits (`src/briefs.py`) skaita rutīnas dienu (`routine_day_window`, 05:00 LV), ne kalendāro: ielāde, kas beidzas 00:11, ir vakardienas darbs. Dzīvā DB 25.10.: tagad «5/5, 622 dokumenti (67 web + 540 Twitter/X + 15 vestnesis)», agrāk «nav palaists» un «0 Twitter/X». Testi `*_after_midnight_*`, `test_counts_the_routine_day_not_the_calendar_day`.
- Dokumentu ATLASE analīzei (2. solis, Vēstneša saraksts) paliek pie kalendārās `scraped_at` dienas — nemainīts.
