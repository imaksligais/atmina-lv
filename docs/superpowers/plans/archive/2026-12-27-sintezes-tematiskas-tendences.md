# Sintēzes, Tematiskās un Tendences: plāns (2026-12-27)

Statuss: izpildīts un publicēts 27.12.2026. (0. daļa 49. deploy, A–D 50. deploy).

## Kas pārbaudīts
- 21 lapa: 11 sintēzes, 7 tematiskās, 3 cilnes. Opus 5.6 kritika caur API (`.scratch/analizes-tabi/api/*.json`, 21 pieprasījums, 282 tūkst. ievades un 166 tūkst. izvades žetonu). 546 no 550 citātiem burtiski atrasti lapās. **Kritika ir norādes, ne pierādījums:** katru punktu pirms labošanas pārbauda pret avotu.
- Ekrānuzņēmumi 1280 un 390 px: `.scratch/analizes-tabi/shots/`, garumi `stats.json`. Sānu pārplūdes 0 no 42.
- Datumi: `.scratch/analizes-tabi/datumi.py` salīdzina X ieraksta laiku (no tā ID, Rīgas laikā) ar datumu tajā pašā rindā. 56 saites, 18 nesakrīt; no tām 9 ir viltus trauksmes (datums rindā attiecas uz ko citu).

- Astra 6.3 pārbaudīja plānu (12 punkti). Visi tālāk iestrādāti. Punktus 0.1–0.4 galvenā sesija pārbaudīja vēlreiz pret DB un pirmavotiem.

## Galvenie secinājumi
1. **Vispirms fakti, tad forma.** Sintēzēs ir kļūdas un secinājumi, kas stiprāki par pierādījumiem. Rindas tos izceltu.
2. **Rakstiem der «Atradumu» rindas**, bet pa jautājumiem, ne mehāniski pa esošajām sadaļām.
3. **Ciļņu saraksti nav raksti.** Tiem vajag īsu, sagrupētu sarakstu.
4. **«Tendences» tendences nerāda.** Tur ir 14 dienu skaiti bez salīdzinājuma un 20 piezīmes par četrām dienām.

## 0. Steidzami labojumi publicētajos tekstos
Atsevišķs commits un atsevišķa publicēšana pirms jebkādas pārbūves. Maina tikai tekstu.

- **0.1 `vad-izmeklesana-2026`, 41. rinda:** publicēts deklarētājas radinieka vārds. `docs/data-policy.md` § 1 to aizliedz. Izņem vārdu, atstāj «no radinieka»; labojuma ierakstā vārdu neatkārto. Ar roku pārbaudi radinieku vārdus visās 7 tematiskajās un 11 sintēzēs (`audit_public_family_names.py` šīs lapas nesedz) un pasaki, cik lapu un personu apskatīts. Ja vārds ir arī publiskajā spogulī, pasaki operatoram.
- **0.2 `vad-izmeklesana-2026`, 104. rinda:** «algu arī 2020.–2024. pēc atlaišanas» ir nepatiess. Jaunzemes termiņu nepagarināja, un viņa atbrīvota ar 12.02.2024. ([LSM](https://www.lsm.lv/raksts/zinas/ekonomika/08.08.2023-jaunzeme-12-februari-atstas-vid-vaditajas-amatu.a519339/)). Tātad alga gandrīz visā periodā ir par amatu. Apgalvojumu atsauc ar `labots` ierakstu.
- **0.3 Atsauktas pretrunas:** DB #4, #17, #24 un #34 ir `confirmed=-1`. `airbaltic-30-miljoni` (ievads, `description`, `lead`, 80.–89. un 118.–123. rinda) joprojām raksta par «Valaiņa pretrunu», `airbaltic-2` 101. rindā #24 ir «vienīgā pretruna», `silinas-valdibas-krisana` min #34. Izņem apgalvojumu, pasaki, ka ieraksts atsaukts. Pārējām (#29, #32, #33, #36, #37) saskaņo tekstu ar pašreizējo `severity` un datumiem.
- **0.4 `silinas-valdibas-krisana-2026-05`:** Krauze atbrīvots 14.05. ([rīkojums](https://likumi.lv/ta/id/368364-par-a-krauzes-atbrivosanu-no-zemkopibas-ministra-amata)), Valsts kancelejas direktors atstādināts uz laiku 14.05. ([MK](https://www.mk.gov.lv/lv/jaunums/ministru-prezidente-atstadina-no-amata-valsts-kancelejas-direktoru)); tekstā abi 13.05. Izņem aizturēšanas pielīdzināšanu apcietināšanai un piedēvētos motīvus. Konsultācijas bija 15.05. ([prezidents](https://www.president.lv/lv/jaunums/valsts-prezidenta-pazinojums-pec-tiksanas-ar-visu-saeimas-frakciju-delegetajiem-parstavjiem)). Pienākumu pildīšanu pēc demisijas pārbaudi pret MK iekārtas likuma 21. pantu.
- **0.5 `kafijas-jura`:** sodi pēc [KP](https://www.kp.gov.lv/lv/jaunums/konkurences-padome-konstate-aizliegtu-vienosanos-par-jura-kafijas-automatu-talakpardosanas-cenu-noteiksanu-un-uzturesanu): 255 938,04, 232 636,20 un 23 525,93 €; kopā 512 100,17. Tekstā 23 535. Lēmums 02.04., publiskots 07.05. KP to sauc par vertikālu vienošanos, ne karteli. EUGESTA perioda sākumu pārbaudi lēmuma 330. punktā. Izņem minējumus par Staķa lomu pārvaldībā un imunitāti.
- **0.6 `spruda-uzbrukumu-konvergence`:** datumi (sk. A). Turklāt viens Lapsas ieraksts skaitīts divreiz, Zeltīta un Pūces ierakstos Sprūds nav nosaukts, Dombravas ierakstā nav demisijas prasības. Pārskaiti unikālos ierakstus un adresātus; no tā atkarīgs arī «14».
- **0.7 `amatpersonas-un-biedribas`:** EKK 2231 ir izdevumu veids un nepierāda, ka konkursa nav bijis. Biķes noliegums stāv blakus apgalvojumam. `vad-izmeklesana` 63.–89. rindā pārbaudi, vai amats un maksājums laikā pārklājas.

Sintēžu avots ir `wiki/synthesis/`. Tās `approve_publish.py` nesedz, tāpēc labojumu sarakstu parādi operatoram pirms publicēšanas.

### 0. daļas izpilde (publicēta 27.12., 49. deploy)
- Visi septiņi punkti ielikti; #36 un #37 dēļ labots arī `kulberga-valdibas-izveide`. Katrā lapā ir labojuma ieraksts.
- Papildus plānam atrasts un labots: `vad-izmeklesana` atsaukts ieraksts par Gaugeru (uzņēmums nav drošības firma) un precizēts, kuri amati un maksājumi sakrita laikā; `silinas` neburtiski citāti un prezidenta 13. maija paziņojums; `spruda` jauns virsraksts, jo «konverģence» neapstiprinājās; `kafijas` soda aprēķins pēc lēmuma.
- Četri sadaļu enkuri mainīti, jo virsraksti bija nepatiesi (`airbaltic-30` 1, `silinas` 1, `spruda` 2); saišu uz tiem vietnē nav.
- Paliek nākamajam posmam: `spruda` kopīgošanas attēlā rakstīts «Astoņas balsis», kas neatbilst tekstam; `kulberga` pieci citāti nav atrasti DB dokumentos; `kafijas` politiskās reakcijas sadaļa un salīdzinājums ar Sprūdu.
- Pēc publicēšanas jāsinhronizē publiskais spogulis: mainīta arī testu fixture.

## A. Pārējie faktu labojumi
Mašīnāli vai DB apstiprināts:
- `spruda-uzbrukumu-konvergence`: «30.04. četri vienā dienā» neatbilst. Kļaviņš, Seržants un Zeltīts rakstīja 29.04. (21:18–22:20), Pūce 22.04. 08:54. Nepareizi arī 28.03. → 27.03. (Dombrava), 11.04. → 09.04. (Mežals), 23.04. → 22.04. 20:10 (Lapsa). Pārbaudi arī rindas bez X saites, tabulas skaitus, «slāņus» un secinājumus, kas uz šiem datumiem balstās.
- `imigracijas-konsenss-2026-06`: Dombravas ieraksts ir 18.05., ne 19.05. (divās vietās).
- `silinas-valdibas-krisana-2026-05`: 16.05.2026. ir sestdiena, 15.05. piektdiena. Teksts saka «piektdien (16.05)» un «ceturtdien (15.05)».

Lapas iekšēja nesakritība (pareizo pusi nosaka pēc avota):
- `airbaltic-30-miljoni`: «koalīcijas vienotība sabrūk», bet 46 no 47 koalīcijas frakciju balsīm bija par; citātiem divas versijas; «ZZS ir gatava» pret «Esmu gatavs».
- `airbaltic-2`: «aina bija tāda pati» par aprīli; termiņu mainīja Saeima vai valdība.
- `imigracijas`: «konsenss» un «dažādi bloki», bet nosaukti trīs koalīcijas politiķi.
- `izglitibas-reforma`: trīs pret divām nedēļām; «bremze ir FM», bet projektu nesaskaņoja arī citi.
- `kafijas-jura`: divu uzņēmumu sodu starpība nosaukta par atlaidi; Staķim piedēvēta loma pārvaldībā.
- `kulberga-valdibas-izveide`: Rail Baltica pārziņa; #37 ir `minor_shift`, tekstā «strukturāla pretruna»; tikai 1 ārējs avots.
- `partiju-programmas`: «ārpussistēmas» partijas, starp kurām ir Saeimas opozīcija. CVK saites (14) pievieno vidžets; tekstā tās nav pie apgalvojumiem.
- `pisa-2025`: solīta saite katram skaitlim, bet tās nav; PIRLS paaudžu salīdzinājums.
- `saeima-2026-04-30`: «4 balsojumi» ir pareizi (DB 148, 149, 169, 6684), bet viens ir procedūras balsojums un lapā parādīti divi; nav pateikts, kā no dienas 68 balsojumiem izraudzīti 37; atturēšanās skaidrota divējādi; motīvi piedēvēti.
- `amatpersonas-un-biedribas`: ievads sola sešus gadījumus ar lēmuma varu, bet 2., 5. un 6. to nerāda.
- `deklaracijas-2026`: kopsumma un partiju tabula atšķiras par 1 550 €.
- `vad-2026`: 284 un 386 rindām var būt dažāds meklējuma tvērums, pasaki to; USD kurss 2025. gadam jāpārbauda pret ECB.
- `vad-izmeklesana-2026`: personu izlases kritērijs nav aprakstīts; «viss verificējams», «tīras», «lobijs»; labojums par rindām paslēpts metodē.
- `nvo-dotacijas-2025`, `nvo-valsts-maksajumi`: «apsteidz visas lielpilsētas», lai gan Rīga pirmā; 29 % pielikti organizāciju skaitam; pareizi: saņēmēji +12,8 % (1 720 → 1 940), maksājumi +28,9 % (130,85 → 168,66 milj. €); 22,9 milj. € divās kategorijās: noskaidro saistību, sakritība nav kļūdas pierādījums.
- `partiju-tests`: «tikai programmās», bet piecas atbildes ir no izteikumiem. Pašu testu nepaplašina (operatora 28.09. lēmums).

Pārējie `japarbauda` punkti ir JSON failos.

Labošanas noteikumi:
- Pareizo faktu ņem no pirmavota, DB vai `coalition_at()`. Nevar pārbaudīt → mīkstini teikumu vai pasaki, ka nav zināms; klusi nedzēs.
- Katrs mainīts fakts saņem ierakstu «Labojumi un papildinājumi» (`labots`). Stila labojums ierakstu nesaņem.
- Vārds «pretruna» tikai ar `contradictions` rindu.
- Vecās lapas ir datēti momentuzņēmumi. Augšā viena rinda «Stāvoklis: DD.MM.GGGG.» un, ja ir pārbaudīts turpinājums, viens teikums ar avotu. Jaunu analīzi neraksta.
- Virsraksta maiņa: URL (`slug`) paliek.
- `vad-izmeklesana` par privātpersonām un kriminālprocesiem: šaubu gadījumā jautā operatoram.
- Personas un ģimenes locekļi: `docs/data-policy.md` § 1.

## B. Rakstu lapas
- **Rindas** (`finding_page.py`, `fpv1.js`, `.fp-*`) tur, kur raksts ir garš un atbild uz vairākiem jautājumiem. Ja lapai pietiek ar redzamu atbildi, atrunām un dažiem atvērumiem, pārējo netaisi. Skices posmā izlem katrai no 15 lapām un pieraksti vienā tabulā.

Lēmums par 15 lapām (skices posms, 27.12.; «ekrāni» = garums 390 px pirms pārbūves; operators vēl nav apstiprinājis):

| Lapa | Ekrāni | Rindas | Rindas pa |
|---|---:|---|---|
| `airbaltic-2` | 14,1 | jā | jautājumiem: kas mainījās, instrumenti, balsojumu ķēde, kas ko teica, prognozes |
| `airbaltic-30` | 14,3 | jā | balsojums, koalīcijas strīds, Valaiņa izteikumi, opozīcija |
| `imigracijas` | 9,0 | nē | īss, viens stāsts; atbilde un atrunas redzamas, hronoloģija atverama |
| `izglitibas-reforma` | 28,6 | jā | 14 sadaļas → 7–8 jautājumi |
| `kafijas-jura` | 12,4 | jā | sodi, Staķa saikne, mehānisms, reakcijas, kas nav zināms |
| `kulberga-valdiba` | 13,7 | jā | balsojums, vienošanās, Melnis, resori, ZM strīds, divas nostāju maiņas |
| `partiju-programmas` | 22,0 | jā | ap 7 jautājumiem; karte un vidžeti paliek |
| `pisa-2025` | 9,9 | nē | īss; četri apgalvojumi uzreiz redzami augšā, pārējais zem tiem |
| `saeima-04-30` | 16,5 | jā | seši balsojumi |
| `silinas-valdiba` | 12,9 | jā | kas notika, spriedzes, piedāvājumi, Krauze, kas notika tālāk |
| `spruda` | 17,3 | jā | septiņi jautājumi (skice; 6,9 ekrāni) |
| `amatpersonas-un-biedribas` | 18,7 | jā | seši gadījumi |
| `deklaracijas-2026` | 20,2 | jā | datu jautājumi; pilnās tabulas atverot |
| `vad-2026` | 52,5 | jā | datu jautājumi; redzamas pirmās 3–5 vietas |
| `vad-izmeklesana` | 18,2 | jā | personām |

- `vad-izmeklesana`: rindas pa personām, redzams iekļaušanas iemesls, statuss un atruna. Skaita ierobežojuma nav.
- **Tehnika:** `syntheses.py` laiž tekstu caur `bleach.clean()`, kas izmet `FAKTS` komentārus, veco enkuru `span id`, laika līnijas klases un `time`. Vajag drošu marķieru pārnesi, kopīgu labojumu apstrādi (tematiskajām tās nav), `type_label` un pareizo «finding» karogu. Pārbaudi visu 11 sintēžu vidžetus un enkuru mērķus, ne tikai skaitu.
- **Rīki** (`nvo-dotacijas`, `nvo-valsts-maksajumi`, `partiju-tests`): uzbūvi atstāj. NVO lapas ir kurēts HTML, partiju testu ģenerē `scripts/render_partiju_tests.py`; Markdown ir tikai indekss. Labo tekstu un pieliec teikumu, kāpēc 2025. gadam ir gan 168, gan 202 milj. €. Salocītā daļā NVO grafiks var saņemt nulles platumu (`assets/nvv2.js`); `#org=` jāturpina strādāt. Publicēšanas hešs kurēto HTML nesedz, tāpēc šīs lapas operatoram parādi atsevišķi.

## C. Cilnes «Atradumi», «Sintēzes», «Tematiskās»
- Viens kopīgs saraksta makro trim cilnēm (tagad trīs vienādi bloki `templates/analizes.html.j2`).
- Rinda: virsraksts, mazs attēls (skicē pārbaudi arī bez tā), viens teikums, datums. Bez «Lasīt →», bez birkām, bez atkārtotas etiķetes. Visa rinda ir saite.
- Grupas. Sintēzes: Valdības maiņa · airBaltic · Vēlēšanas un nozares · Saeima un ministri. Tematiskās: Amatpersonu deklarācijas · Nauda biedrībām · Partijas.
- Telefonā aktīvo cilni ieritina redzamajā joslā (tagad «Tematiskās» un «Tendences» ir ārpus ekrāna) un malā rāda, ka josla turpinās.
- Garums tagad 390 px: Sintēzes 9,2 ekrāni, Tematiskās 5,8. Mērķis: ne vairāk kā 3.

## D. Cilne «Tendences»
- **Mainījies:** tēmas daļa no visām pozīcijām divos pilnos 14 dienu periodos pēc Rīgas kalendāra (tagadējais filtrs var aptvert 15 datumus). Rāda skaitu, daļu, izmaiņu procentpunktos un runātāju skaitu. Slieksnis: vismaz 40 pozīcijas abos periodos kopā un vismaz 2 procentpunkti; tas ir redakcionāls un lapā pateikts.
- Atruna blakus: tas ir atmina.lv fiksēto pozīciju sadalījums, ne sabiedrības prioritātes; avotu sastāvs mainās. 27.12. aprēķins: budžets +4,00, sociālā politika +3,58, kapitālsabiedrības +3,23, valodas +2,61, tieslietas −2,36, aizsardzība −2,22, imigrācija −2,18 (1 379 un 1 109 pozīcijas). Trīs «Latvijas Vēstneša» stenogrammas pirmajā periodā deva 130 pozīciju; bez tām tieslietas neiztur slieksni. Tādu avotu ietekmi parādi vai izslēdz abos periodos vienādi.
- Sākumlapas tēmu skaitus, kas nāk no tās pašas funkcijas, nemaini.
- **Kurš izteicies:** pilns saraksts ar skaitļiem, partiju un saiti uz profilu. Atruna blakus: skaits atkarīgs no tā, kam sekojam. Tagad 15 stabiņiem redzams katrs otrais vārds; otrais lielākais (Kulbergs, 61) ir bez vārda.
- HTML un CSS joslas canvas vietā: der telefonam, ekrānlasītājam un bez JavaScript. «Dokumentu» līniju izņem (mūsu ielādes apjoms). Dienu grafiku atstāj tikai, ja tas ko pasaka.
- **Piezīmes:** rindas, sagrupētas pa tēmām. Virsraksts ir teksts no iekavām; «Tendence (2026-12-26, …):» prefiksu nerāda. DB tekstu nemaina. Parsēšana, kas neizdodas, rāda visu tekstu un raksta stderr.
- 6 no 20 piezīmēm saraksts salīp, jo trūkst tukšas rindas pirms «- ». Labo renderī; `_clean_context_note()` izsauc tikai `blog.py`.
- Piezīmju atlasei `ORDER BY` pieliec `id`: 23.12. vienā sekundē ir 11 ieraksti, atlasīti septiņi.
- Bez JavaScript cilne tagad ir `display:none`. Pārbaudi visas piecas dziļsaites, tastatūru, «Atpakaļ» un skatu bez JS.
- `chart.min.js` lapā vairs nelādē, ja canvas nav; `statistika-detail.html.j2` to joprojām lieto.

## Kārtība
1. Zars un atsevišķs worktree bez `.venv` saites; ielādē `ant-api` un `my-look`; izlasi `quality-bars.md` § Sintēze un analīzes.
2. **0. daļa.** Labo, rāda operatoram sarakstu «bija → ir → avots», pēc «jā» publicē.
3. **Skice operatoram:** cilne «Sintēzes», «Tendences» un viens raksts (`spruda`) 1280 un 390 px. Tālāk tikai pēc «jā».
4. A daļa pa rakstam, tad B, C, D. Melnraksti `docs/drafts/`, ne build kokā. Sintēzes tekstu raksta un par to atbild galvenā sesija, ne automātisks ģenerators.
5. Testi: paplašina `test_finding_page.py`, `test_load_syntheses.py`, `test_context_notes.py`. Pilnais komplekts vienreiz. Ekrānuzņēmumi 320, 390, 1280 px, abas tēmas, 200 % teksts (zināma pārplūde 155 px, `backlog/vietne-ui.md`).
6. Astra 6.3 gala pārbaude, operatora «jā», `approve_publish.py` skartajām `analizes/*`, pilns renders, deploy, `verify_host.py`. Atgriešanas soļi handoff failā.

## API aģenti
- Modelis `claude-opus-5-6`, atslēga tikai no vides. Paraugi: `.scratch/analizes-tabi/kritika.py`, `.scratch/atradumi-forma/conv/`.
- Viens aģents = viens raksts, ar tā tekstu, kritikas JSON un DB izvilkumu. Atbilde strukturēta. Citātus pārbauda kods.
- Aģents failus neraksta un avotus neizdomā; bez avota atbilde ir «nevar pārbaudīt».
- Pirms katras partijas pasaki operatoram pieprasījumu skaitu, aptuvenās izmaksas un ko sūti, un sagaidi «jā». Sūta tikai publicētu tekstu, publiskus avotus un kritiku; radinieku vārdus un DB iekšējos laukus nesūta. `Credit balance is too low` → stop.

## Gatavs, kad
- `datumi.py` visas atlikušās nesakritības ir izskaidrotas; katrs A punkts ir labots vai atzīmēts ar iemeslu.
- 0. daļa ir publicēta.
- 0 pazudušu enkuru un labojumu; katra izmainīta vai izņemta saite un citāts ir izskaidrots.
- Katram rakstam uzrakstīts, cik apgalvojumu pārbaudīts pret pirmavotu un cik nevarēja.
- Telefonā aktīvā cilne redzama visās piecās; visiem grafiku stabiņiem ir vārds un skaitlis.
- Testi zaļi; tests pierāda salipušo sarakstu un cilnes ieritināšanu (ar mutāciju).

## A–D izpilde (27.12., zars `sintezes-parbuve`)
- Operators skici apstiprināja: saraksts ar attēliem, rindas 13 rakstos; imigrācija un PISA paliek bez rindām.
- Divas API pārlasīšanas pa 14 pieprasījumiem (`claude-opus-5-6`): pirmā 10,79 $, otrā 6,71 $. Otrajā 220 iebildumi: visi izlasīti un iestrādāti, daļa ar citu formulējumu pēc pārbaudes avotā.
- Saites 27.12.: 180 no 181 atbild (TAP priekšskatījums `e79c721b…` dod kļūdu 500, tāda pati saite bija arī vecajā rakstā); 90 no 91 X ieraksta ir DB. Pret publicētajām lapām 0 pazudušu enkuru.
- **Pirms deploy ar roku:** renders sintēžu attēlu kopē tikai tad, ja `output/images/synthesis/` tāda vēl nav. Galvenajā kokā iekopē jauno `spruda-uzbrukumu-konvergence.png` un `-mob.png` pāri vecajam; citādi renders apstājas ar «izgriezums ir ārpus attēla».
- `approve_publish.py` vajag visām izmainītajām `analizes/*` lapām.
- Astra 6.3 gala pārbaude: 17 teksti, ap 300 apgalvojumu un 180 citātu pret avotiem. 24 punkti, 22 izlaboti. Noraidīti divi par partiju testu (PRO par pensiju 2. līmeni, LPV par valodām): abas atbildes atbilst `jautajumi.yaml` kodēšanas kārtībai. Neviens nav pārbaudījis abu NVO lapu pamata skaitļus un visas amatpersonu biogrāfijas.
- Atgriež: `git revert -m 1 c2600368c`, `approve_publish.py` tām pašām `analizes/*`, renders `analizes,sintezes,politiki,temas,dashboard,blog,static`, deploy. Vecais Sprūda attēls jāiekopē atpakaļ no gita.
