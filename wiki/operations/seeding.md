# Politiķu / entītiju seedēšana

Jaunu `tracked_politicians` ierakstu pievienošana — institucionālās balsis un partijas-piederības lamatas.

## Institucionālā balss — `relationship_type='organization'`

Slots interešu grupām, arodbiedrībām, darba devēju asociācijām, profesionālām struktūrām, kas publicē politiskas pozīcijas, bet nav politiķi vai žurnālisti (pirmā: LDDK #193, 2026-04-30, commit `dad3928`). NEder `journalist` (nav komentārs), `neutral` (nav objektīvs — institucionālas intereses) vai `tracked` (piesārņotu koalīcija/opozīcija skaitus).

**Onboarding:**

1. `tracked_politicians` rinda: `relationship_type='organization'`, `party=NULL`, `name` = oficiālais LV nosaukums, `role` = apraksts (piem. "Darba devēju interešu organizācija"), `x_handle` = handle bez `@`.
2. `name_forms` = gan abreviatūra, gan pilnais nosaukums + varianti (piem. LDDK: `["LDDK", "Latvijas Darba Devēju Konfederācija", "Darba devēju konfederācija"]`). **Seedējot diakritiku saturošus nosaukumus — iekļauj gan diacritic, gan ASCII variantus** (matcher nenostrippo diakritikas). NB: `scripts/audit_matcher_name_forms.py` ķer tikai trūkstošos ASCII variantus, NE nepareizu celmu — vēsturiskais piemērs: Šnore (#7) formās bija palatalizētais `Šņore` vietā `Šnore` (fiksēts 2026-05-16, `ba66f6f`); celmu pareizību verificē ar acīm.
3. `social_accounts`: `feed_type='first_party'`, `active=1`, `platform='twitter'`.
4. **Nav koda izmaiņas** — slot-B refaktorings (commit `031820f`, 2026-04-30) pievienoja `'organization'` visiem 9 audience-exclusion sites (`briefs.py`, `social.py`, `render/{blog,x,positions}.py`, `social_agent/candidates.py`). *(Vēsturisks apraksts: `social_agent/candidates.py` izmests 2026-07-29 politracker tīrīšanā — sk. CHANGELOG; commit 031820f saturs paliek patiess par savu brīdi.)*

**Uzvedība platformā:** izslēgts no koalīcija/opozīcija blokiem; iet "Neitrāli" rindā; "Komentētājs" etiķete (party=NULL); fetch priority 3 (kā žurnālistam).

**Multi-voice:** institūcijas runā caur vairākām personām (LDDK: prezidents, ģenerāldirektors, institucionālā balss). Visas claims = organizācijas pozīcijas; ja līderi vēlāk pievienoti atsevišķi, viņu claims kļūst par kandidātiem retroaktīvai `speaker_id` sasaistei.

Tas pats paterns bez koda izmaiņas: LBAS, LTRK, LPS, LBA u.c.

## Žurnālisti — `feed_type='relay'` pēc noklusējuma (operatora lēmums 2026-08-21)

**Likums:** seedējot personu ar `relationship_type='journalist'`, `social_accounts` rinda saņem `feed_type='relay'`, NE `first_party`. Relay tvīti ienāk, un tajos pieminētie politiķi caur teksta skenu kļūst `mentioned` — ne `subject` (tvītā `subject` ir tikai pats autors, `src/matcher.py`; 2026-11-09…15: 251 `mentioned`, 0 `subject`). Ekstrakcijas rinda `mentioned` pārus nelasa, tāpēc relay tvīts pats par sevi pozīciju nedod — sk. [`docs/audits/2026-11-16-relay-citati.md`](../../docs/audits/2026-11-16-relay-citati.md). Pazūd arī žurnālists-kā-pozīciju-turētājs (viņa paša "pozīcijas" neģenerējas, X subtabs profilā nepapildinās).

**Kāpēc:** misijas fokuss (platforma seko vēlētu politiķu atbildībai; 2026-08-20 pārskatā 14/57 pozīcijas bija komentētāju), redakcionālais risks (first_party žurnālistam nozīmē sistemātiski republicēt invektīvas kā verbatim citātus — quote NEDRĪKST labot), signāls/troksnis (Lapsa viens deva 3193 subject-dokus, lielākā atsevišķā plūsma).

**Izņēmumi (apzināti first_party):** politiskie komentētāji/stratēģi ar `relationship_type='neutral'` — Liepnieks (#61), Rajevskis (#63) — viņu konsekvences vēsture ir daļa no caurspīdības stāsta; un žurnālisti-kandidāti kā Seržants (#192, `tracked`). Jauns šāds izņēmums = operatora lēmums, ne noklusējums.

**Piemērots retroaktīvi 2026-08-21:** Lapsa, Madžiņš, Ozols, Kasems, Kļaviņš, Tetarenko-Supe pārcelti uz relay (rollback: `data/rollback/2026-08/rollback_journalist_feed_type_2026-08-21.sql`); Iļjinska jau bija relay no seedēšanas. Vēsturiskie claimi paliek neaiztikti.

## Partijas piederība — kopējo sarakstu lamatas

Ziņās bieži parādās apvienots saraksts (piem. "LPV/Kopā Latvijai") — tā ir **kopēja vēlēšanu saraksta** forma, NE partijas piederība.

- **Kopā Latvijai** = Bartaševiča 2023-04 dibinātā partija (pēc Saskaņas izformēšanas); Tutins ir līdzdibinātājs. 14. Saeimas vēlēšanās kandidēja LPV/Kopā Latvijai kopējā sarakstā Rēzeknē. **NEVIS** Latvija Pirmajā Vietā (Liepiņas vadītā).
- `parties` tabulā "Kopā Latvijai" nav reģistrēts → `get_coalition_map` atgriež `"other"` → UI rāda "Bez Saeimas frakcijas" (līdz 2026-07-22 "Ārpus Saeimas"; sk. CHANGELOG).

**Likums:** pievienojot Latgales / ex-Saskaņas politiķi, vienmēr **verificē partijas piederību** (Wikipedia LV / puaro.lv / ir.lv) PIRMS `party` lauka iestatīšanas. Ja politiķis publiski sevi sauc par X, lieto to neraugoties uz kopējā saraksta formulējumu ziņās. (2026-04-26 Tutins sākotnēji kļūdaini iesēdināts kā "Latvija Pirmajā Vietā", balstoties uz PDF "LPV/Kopā Latvijai" formulējumu.)

## Vārda maiņa — viena persona, divas vārdu paradigmas (Toro/Gobzems, operatora fakts 2026-09-05)

Arigo Toro (pid 234) ir bijušais Aldis Gobzems — oficiāla vārda maiņa, ne divas personas. `name_forms` tāpēc pamatoti nes ABAS paradigmas (`Aldis Gobzems`, `Gobzems`, `Gobzema`, `Gobzemu`, `Gobzemam` + `Arigo Toro`, `Toro`), un tās NAV izņemamas: 2022–2025 dokumenti viņu sauc tikai vecajā vārdā. Divas sekas, ko zināt pirms līdzīga seedēšanas gadījuma:

1. **Vecais uzvārds partijas nosaukumā («Gobzema saraksts») linko personu bez neviena pieminējuma.** 2026-09-05 mērījums: 45 no 97 slota dokiem saturēja TIKAI saraksta nosaukumu (reitingu tabulas). Risinājums — `negative_patterns` += `"Gobzema sarakst"`; cena — veto ir visa teksta līmenī (`src/matcher.py`), tāpēc arī doks, kur Toro pats runā UN ir nosaukts saraksts, atkrīt (6 no 97). Rollback `data/rollback/2026-09/rollback_toro_negative_pattern_2026-09-05.sql`.
2. **Priekšvārda veto strādā pret veco pilno vārdu:** `match_politician("Aldis Gobzems paziņoja")` → `None`, jo `Aldis` ≠ pirmais vārds `Arigo`. Vēsturiskā korpusa recall zudums, nav labots. Ja seedē vēl kādu pārdēvētu personu, pārbaudi šo ar `match_politician` PIRMS ražas mērīšanas.

## Vārdabrāļi, kurus NESĒJ — Daģis (id=81) ↔ Jelgavas mērs

Tie ir divi cilvēki: id=81 ir JV deputāts ar 6 473 `faction='JV'` balsojumiem — **nepārraksti viņa partiju uz «Par!»**. Mērs netiek sēts (operatora lēmums; guardi 2026-08-04). Doc 79730 jau ir `reviewed_at`, tāpēc, ja mēru kādreiz iesēj, šo dokumentu atver ar roku.

## Svešvārdu transliterācija — `negative_patterns` visos rakstības variantos

`negative_patterns` salīdzina burtiski, bez normalizācijas. Svešvārdam ar vairākām LV rakstībām (vienkāršs/dubults līdzskanis) ieraksti VISUS variantus: Kols (id=24) 2026-04-26 atkal piesaistījās amerikāņa «Cole Thomas Allen» rakstam, jo bija tikai «Tomass Alens», ne «Tomass Allens».

`negative_patterns` ir ziņu matcher veto visam dokumentam; VID deklarāciju tādvārža iestādes/amata paterns iet `vad_negative_patterns` ([vad-declarations.md](vad-declarations.md)).

## `negative_patterns` — doka līmeņa veto; vispirms dry-run (2026-11-22)

- Paterns noraida politiķi VISAM dokam, ja apakšvirkne ir jebkur tekstā — arī dokā, kurā īstais politiķis ir minēts blakus vārdabrālim. Tāpēc paternu ņem no pierādīta vārdabrāļa teksta (vārds + uzvārds vai iniciālis + uzvārds), ne vispārīgu («Lietuvas Valsts kontrol» vetotu LV stenogrammu 141308, «Seim» — 3 LV dokus).
- Pirms rakstīšanas — dry-run pār visiem politiķa saistītajiem dokiem: cik vārdabrāļu atmet, cik īstu saišu zaudē (`scripts/dry_run_negative_patterns.py --pid N --neg "a|b" [--grep X]`; 2026-11-22 skaitļi — `scripts/oneoff-db/fix_negative_patterns_lapins_vk_2026-11-22.py` galvenē). Īstu saišu zudums > 0 → paternu neliek.
- Pilnā vārda locījumi `name_forms` (piem., «Ģirtam Lapiņam») NEder kā aizvietotājs kailajam uzvārdam: forma bez nominatīva vārda («Ģirts») iekrīt svešā vārda veto (`src/matcher.py` B2), ja priekšā ir cits vārds — dry-run zaudēja 16 saites, t. sk. īstas.

## Amatu terminoloģija `role` laukā

«Rīgas domes priekšsēdētājs» IR mēra formālais tituls, tāpēc «priekšsēdētāja vietnieks» un «mērs» nav sinonīmi (Ķirša gadījums, 2026-08-18).

## Bezpartejiskie — divas atšķirīgas nozīmes (operatora lēmums 2026-11-03)

`party='Bezpartejisks'` = **pārbaudīts fakts** (ar avotu). `party IS NULL` = **nav pārbaudīts** vai partija neattiecas (organizācija, žurnālists). Tukšu lauku nekad nepārraksta masveidā uz `Bezpartejisks`: tas apgalvotu faktu, kura mums nav.

## Partijas maiņa — rokas UPDATE, nevis vēsture

Partijas maiņa = manuāls `UPDATE tracked_politicians SET party` + pāra rollback (T6). Atsevišķas `party_history` tabulas nav; to atver, ja pārskatam vajag partiju izteikuma brīdī (2026-09-25: `ls data/rollback_*party*` → 18 rokas labojumi, 4 no tiem 09-23…09-25).

**Deputāts pārstāj balsot** (kļūst par ministru, mandāts beidzas, cits amats) → rinda `data/bio/saeima_mandats.yaml` (`kind`, `since` = Saeimas puses datums, `office`, `source_url`); patiesības avots — titania.saeima.lv `deputiesByMandate`. Profila Saeimā cilne to rāda; sargs teikumu paslēpj pats, kad politiķis atkal balso, bet jaunu rindu nepievieno (CHANGELOG 2026-10-09 (9)).

## Valdības maiņas diena

Dienā, kad Saeima izsaka uzticību jaunam Ministru kabinetam, secība ir šāda:

1. `/saeima-ingest` par šo sēdi — uzticības balsojumam jābūt DB ar visām deputātu rindām.
2. `scripts/seed_coalition_periods.py` (dry-run) → rollback rinda `data/rollback_*.sql` commitā → `--apply`. Ja frakcijas balsojumā vēl nav, skripts grupē pēc deputātu partijas un izdrukā saucēju; tukša koalīcija ir STOP.
3. `scripts/government_switch.py --template --out <plāns>.yaml` — koalīcija no tā paša balsojuma, ieteiktie partiju statusi, ministru un parlamentāro sekretāru lomas.
4. Operators plānā aizpilda `new_role` (un, ja vajag, labo `new_status`); `status`/`role` nemaina — tās ir novecošanās pārbaude. Sagatavē ir tikai tie, kuru `role` jau min ministru vai parlamentāro sekretāru: jaunam ministram rindu pievieno ar roku (`id`, `name` un `role` tieši kā DB, `new_role` — jaunais amats).
5. `government_switch.py --plan <plāns>.yaml` (dry-run): izmaiņas, profila veids pirms/pēc, audit 24 pēc piemērošanas.
6. `--plan <plāns>.yaml --write-sql` → `data/fix_valdiba_<datums>.sql` + `data/rollback_valdiba_<datums>.sql`; abus commit.
7. `--plan <plāns>.yaml --apply` — viena transakcija; novecojis plāns vai labots SQL fails ir STOP.
8. `/audit-integrity` — pārbaudei 24 jābūt 0.
9. Render un deploy — tikai ar operatora skaidru atļauju.

Skripts nedara: Personu lapas grupēšanu sānjoslā (`backlog/vietne-ui.md`) un pilnu komisiju/frakciju lomu pārskatu (`backlog/dati-db.md`, gaida titania datus). Tos dara atsevišķi.
