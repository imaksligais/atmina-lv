# HANDOFF 2026-12-11 (vakars) — dienas rutīna publicēta

## Izdarīts
- Ielāde 5/5; ekstrakcija 245/245 pāri + atgūšana 24 web pāri → 102 pozīcijas; stance-checker 102/102 (7 labotas + 2 «Tet»); NEEDS_REVIEW 23 no 24.
- Pretrunu medības: pozīcijas 102/102, balsotāji 24/24 (5 grupas), 1 atrasta, 41 noraidīta (`.scratch/hunt-2026-12-11/`).
- Spriedzes 11 (#852–#862), 8 priekšlikumi noraidīti; piezīmes 938–940.
- Dienas pārskats 941 publicēts ar operatora «jā»: QR kārtas 14 + 1 + 2 + 0, `check.sh` 4271 izturēti / 3 izlaisti, deploy **03beacbe**, `verify_host` 9/9, attēla varianti 4/4 live.
- **Pretruna #85 publicēta** ar operatora atļauju (tikai #85): kopsavilkums saīsināts uz 46 + 39 vārdiem (pagrieziens pirmajos teikumos), nepārbaudāmā «LETA» atribūcija → nra.lv, virsraksts «Igaunijas robežas slēgšana: no kritikas līdz atbalstam», `confirmed=1` (`data/fix_`/`rollback_contradiction_85_publish_2026-12-11.sql`). `check_contradiction --id 85` 0/0. Renders `pretrunas,pozicijas,dashboard,politiki,blog,saeima,temas,partijas,personas,saites,static`; koks: 246 mainīti + 2 jauni, visi izskaidroti (#85 vai šīsdienas skaiti). Deploy **13daee66**, `verify_host` 9/9, live lapa izlasīta pārlūkā. Konsultēti Astra 6.3 un advisor.

- **Pretrunu lapu veidne publicēta 12.12.** (operators: «A», «Vari publicēt»): virsraksts visur, konteksts zem pusēm, birka = smagums, «pēc N dienām», «Vēlāk»; telefona izvēlnē «Vairāk» divās kolonnās. `check.sh` secīgi 4272/3 izlaisti, pilns renders, koks pret dzīvo: 1052 tikai `?v=`, 491 saturs (pretrunas + ikdienas atsvaidzinājums). Deploy **88adf026**, `verify_host` 9/9, dzīvā lapa pārbaudīta. CHANGELOG 2026-12-12.

- **Telefona izvēlne publicēta 12.12.** (operators: «dari tālāk… vari man nerādīt… smooth un seksīgi»): ekrāna augstumā, lapa aiz tās stāv, «Vairāk» divās kolonnās vienmēr, meklētājs augšā, apakšā «Par mums · Kontakti · Atbalstīt». `ecf1ea360` + bāzlīnijas `46f2e1046`; `check.sh` secīgi 4272/3 izlaisti; koks pret 88adf026: 1532 tikai `<nav>`, 7 izskaidroti (CSS/JS, `security.txt`, matricu `generated_at`, tendenču 14 dienu logs), 0 jaunu/pazudušu. Deploy **2c62dcde**, `verify_host` 9/9, Pixel 9a dzīvajā vietnē abi joslas stāvokļi un abas tēmas. CHANGELOG 2026-12-12 (2). Pierādījumi: `.scratch/menu-v2/`.
  - Dzīvā vietne, 14 lapu veidnes × 390/320 px (lapa ritināta uz vidu): 28/28 izvēlne no galvenes līdz ekrāna apakšai, nekas to nepārklāj (`elementFromPoint` 5 punktos), lapa nekustas (`.scratch/menu-v2/sweep.py`).
  - Nav pārbaudīts: īsts iPhone Safari (tikai WebKit simulācija — lapas bloķēšana tur balstās uz `overflow: hidden`, iOS 16+), ekrāna tastatūra (emulatorā neparādās).
  - Zināms kompromiss: meklētājs ekrānā ir augšā, bet ar Tab tas nāk pēdējais (HTML secība paliek datora secība).
  - Atgriešanās, ja vajag: iepriekšējā versija `88adf026`; vai revert `ecf1ea360` + `46f2e1046`, pilns renders, deploy.
  - Ārpus izvēlnes, nelabots: pie 200 % teksta galvenes rinda (logo + 3 pogas) ir 2–72 px platāka par ekrānu, 320 px tēmas poga aiz malas (tāpat pirms izmaiņām); skaņas/tēmas pogām `:hover` nav ierobežots uz peli, tāpēc telefonā pēc pieskāriena pelēks fons «pielīp».

## Gaida operatoru
- **11.12. pārskata kājene** tagad rāda «1 pretruna» (automātisks skaitītājs); pārskata tekstā #85 nav. Teksts nav labots — tas prasītu jaunu apstiprinājumu.
- **767214 stance** («Pašlaik» puse #85) satur nra.lv frāzi par transporta plūsmu, kas pretrunai nav vajadzīga; atstāta (atribūta «saka», maiņa = claim labojums + re-embed).
- **767298** (Stankevics, RT no @LLatviesiem) — operators lēma: paliek NEEDS_REVIEW.

## Atlikts (apzināti)
- Liepiņa (107) izstājās no LPV frakcijas, ne pierādīti no partijas — `party` nemainīts.
- Bolevics: Saeima raksta bez garumzīmes, nra.lv ar — lietojam «Bolevics».
- Melņa teikums «ar aizsardzības nozari par LMT vadības maiņu sarunas nav bijušas» (doc 179728) nav glabāts kā pozīcija.
- LSM un LETA atšķiras par robežas satiksmi pēc Igaunijas slēgšanas.
- 17 Vēstneša atgūšanas pāri neaiztikti.
- Commiti nav nosūtīti (`git push`); publiskais spogulis nav sinhronizēts.
