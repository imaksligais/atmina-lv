# Nedēļas pārskata lapa: jauns līmenis (27.12.2026.)

Operatora mērķis: «parāda pavisam jaunu līmeni, ko varam ieviest tā, ka man nav kur piesieties un viss ir sexy». Kritiku prasīt caur skilu `ant-api`. Vispirms rāda bildes, tad būvē kodā, tad publicē ar atsevišķu «jā».

**Publicēts 27.12. (44. deploy); operators 27.12.: «Ok, bet telefonā vajag visu apakšu uzlabot» — telefona apakša pārtaisīta.**

## Stāvoklis 27.12. naktī: prototips «vāks atveras»
- **Kas tas ir:** katrs vāka panelis ir savs attēls. Atvērtajam stāsts ir blakus, pārējie paliek šauras malas ar savu virsrakstu; piespiežot atveras turpat. Attēla augstumu nosaka teksts, tāpēc abas puses beidzas vienā līnijā. Telefonā paneļi ir rindas ar sīkattēlu.
- **Skats:** `.scratch/lvl2/salidzini.html` (tagad / jaunais, dators / telefons, 8 nedēļas). Prototips: `.scratch/lvl2/build.py` (paneļu robežas un piesaiste stāstiem), `v4.py`, `v4.css`, `v4.js`, `base.css`; mērītājs `mer4.py`; kritika `crit1.md`, `crit2.md`.
- **Mērījums:** 8 nedēļas × 5 platumi × katrs atvērtais stāsts: attēls pret stāstu 5 px (burtu apakšmala), «Īsumā» pret «Ko gaidīt» 0, atvērto rindu slejas ≤ 1 rinda, pārplūdes nav. Zināms: 23.–29.11. pie 900 px starp divām «Ko gaidīt» rindām līdz 53 px liekas atstarpes.
- **Atmests:** A un B, arī teksta slejas pret teksta slejām (līdz 3 rindu starpība), sadalīti attēli pie rindām.
- **Būvējot kodā:** paneļa piesaiste stāstam un griezuma fokuss ir jauni dati (parakstu lauks nav vajadzīgs, der stāsta virsraksts); paneļus izgriež renderis no PNG; `lbv1.js` jāizlaiž attēli pogās (`closest('a, button')`); JS atsevišķā failā; bez JS visi stāsti redzami; 02.–08.11. attēlam ir tikai divi paneļi (vidējais neatbilst nevienam stāstam).

## Kur esam
- Prototips (kodā vēl nav): `.scratch/lvl/proto.py`, `proto.css`, `shot.py`; salīdzinājums `.scratch/lvl/varianti.html`; kritika `.scratch/lvl/crit.md` (1. kārta), skripti `crit.py`, `crit2.py`. Lapas `.scratch/gm6/out/atmina/blog/{A,B}-<pirmdiena>.html`.
- A = attēls teksta plūsmā divās slejās; B = attēls visā platumā. Abiem kopīgs: «Nedēļa punktos» (viens punkts = viena reģistrēta pozīcija, tumšie = lielākā tēma, dienu virsraksti, seši cilvēki), paraksti zem attēla paneļiem, «Īsumā» + «Ko gaidīt» vienā plūsmā, atvērto rindu teksts divās slejās.
- Izvēle starp A un B vēl nav pateikta. **A noraidīts tādā veidā, kā ir:** LMT nedēļā labā sleja beidzas ap 90 px agrāk nekā kreisā (attēls + paraksti + ievads), un operators šo tukšumu parādīja ar bildi.

## Kāpēc A paliek caurums
Slejas var līdzsvarot tikai starp nedalāmiem gabaliem: rindkopām ir `break-inside: avoid`, un attēls ar ievadu ir viens augsts bloks. Teksta garums mainās, attēla augstums ne.

## Idejas (nav pārbaudītas pārlūkā)
1. **Attēls pielāgojas tekstam (ieteikta).** Ievads pilnā platumā zem virsraksta. Zem tā divas kolonnas: labajā stāsts nosaka augstumu, kreisajā attēls aizpilda tieši to pašu augstumu, paraksti apakšā. Abas puses beidzas vienā līnijā līdz pikselim. Lai, attēlam mainot proporcijas, malējie paneļi netiktu nogriezti, katru paneli rāda atsevišķi (savs izgriezums no tā paša PNG, `object-fit: cover`, centrēts). Vajag paneļu robežas: parasti trešdaļas, bet 02.–08.11. attēlam ir citādas. Noteikt robežas, ja teksts ir ļoti īss vai garš.
2. **Paneļi ir stāstu durvis.** B ar trim lieliem paneļiem; piespiežot paneli, zem visa attēla atveras tā stāsts pilnā platumā. Rindas «Vēl šonedēļ» paliek tikai stāstiem bez paneļa, tāpēc virsraksti neatkārtojas.
3. **Brīvajā vietā nekas netiek «pielikts».** Citātu vai skaitli, lai tikai aizpildītu, nelikt: katrs fakts vienreiz.

## Pārbaude, ko nevar apiet
- Mērījums visiem 8 pārskatiem (26.10.–20.12.), 900, 1024, 1280, 1440 un 1920 px: starpība starp blakus esošu bloku apakšām ≤ 1 rinda; arī ar visām rindām atvērtām. Tas kļūst par testu.
- 390 un 320 px, gaišā un tumšā tēma, 200 % teksts, WebKit simulācija, tastatūra.
- «Nedēļa punktos»: skaitļi pa dienām summējas ar `WEEKLY_STATS` vai pasaki, kāpēc ne; pozīciju skaits nav svarīgums, tāpēc bez vārdiem «aktīvākie» un «svarīgākie». Neizslēgt dienas bez publicēta pārskata (saites nav).
- Paneļu paraksti ir jauns lauks pārskata tekstā: sadalītājs `src/weekly_page.py`, rakstītāja norādes, apstiprinājuma hešs mainās visiem 8 pārskatiem.
- Mērītājs `my-look` krīt uz SVG saitēm; lietojama kopija `.scratch/slv/parbaude.py`.

## Pēc tam
Publicē kopā: izkārtojumu un sešus gatavos tekstus (`data/fix_nedela_2026-1[01]-*_jauna_forma.sql`), ar operatora «jā». 14.–20.12. un 07.–13.12. jau ir vietnē un pāriet uz jauno izkārtojumu līdzi.
