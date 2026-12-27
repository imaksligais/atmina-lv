---
name: social-thread
description: Uzraksti X/Twitter pavedienu par dienas vai nedēļas pārskatu (pēc pieprasījuma arī Facebook/Reddit postu) — rindkopu tvīti katrs savā kopējamā blokā, DB-verificēti @tagi, citātu kartīte (sepia tikai rezervē), saite tikai pēdējā tvītā.
argument-hint: "[YYYY-MM-DD vai nedēļa] (pārskata datums; noklusējums — jaunākais daily_brief)"
---

# Social thread — dienas vai nedēļas pārskata pavediens

> **Pirms nodošanas izlasi [`wiki/operations/quality-bars.md`](../../wiki/operations/quality-bars.md) § «Sociālais pavediens», arī «Ierāmējuma vārti».**

Kad operators prasa pavedienu par pārskatu, izpildi VISU šo procedūru. Noteikumi kodē agrākus incidentus, ne gaumi.

## 0. Priekšnosacījumi

- Pārskats ir `context_notes` (`daily_brief` vai `weekly_brief`) un publicēts: `https://atmina.lv/blog/{brief_publish_key(note_type, subject_date)}.html` → 200 (`src.briefs`); citādi vispirms rutīna.
- Atlasi pēc `note_type`, NE pēc ar roku rakstītas topic virknes (vēsturiski līdzās pastāv četras formas); dienu nosaki ar `brief_subject_date()`, rakstīšanai `daily_brief_topic()` (CHANGELOG § Telegram topic diverģence).
- Noslēguma plakāts = tas, uz ko rāda lapas `og:image` (`curl -s URL | grep -o 'og:image" content="[^"]*'`; var būt vairāki hash varianti) → 200.
- **Pirmdienās** nedēļas pārskata svētdiena = svētdienas dienas pārskats. Nedēļas pavediens ņem pārklājošās tēmas; dienas pavedienā tikai pārējais, postē otro — un tikai, ja operators to grib (2026-10-12: postēja tikai nedēļas).

## 1. Saturs no pārskata

Seko pārskata «Galvenais» (nedēļas pārskatā — stāstu secībai): **1. tvīts = perioda vadošā tēma** (tikai tas, kas TAJĀ dienā/nedēļā jauns, ne stāvoši fakti), tālāk pa tēmu blokam tvītā, ~5 satura tvīti + noslēgums. Katram apgalvojumam claim ID melnraksta «Avotu piezīmēs».

## 2. Tagi (HARD)

- @tago TIKAI ar rokturi DB: `SELECT handle FROM social_accounts WHERE opponent_id=? AND platform='twitter'` (ne 'x'; `tracked_politicians.x_handle` ir legacy). Ja rokturis neatklāj personu (`@Chapis`), raksti vārdu blakus: «Kristaps Krištopans (@Chapis, LPV)».
- Bez DB roktura → vārds bez @, melnrakstā «Bez DB handle: …».
- **Tvīts NEDRĪKST sākties ar @tagu** (X to uztver kā reply → krīt redzamība).
- **Apzīmējums pēc `role`, ne pēc `party`.** «Politiķis» / «deputāts» / «ministrs» — tikai ja `role` to apstiprina; neievēlētu kandidātu sauc pēc viņa paša statusa («AS saraksta kandidāts», «biedrības X biedrs»). `party` lauks grupē sarakstus, tas nav amats (2026-10-19: «AS politiķis» par neievēlētu kandidātu — publisks labojums).

## 3. Teksta forma (HARD)

- **Katrs tvīts savā ``` blokā** ar numuru (1/6 …); viens kopīgs bloks neder (2026-07-03 recidīvs). Bloka priekšā `**N/6** · attēls: fails.png`.
- Rindkopas, ne aizzīmes; ≤3 īsas rindkopas tvītā. Projekta konts: @atminaLV (`@atmina_lv` neeksistē; 2026-07-22).
- Saite un domēnu nosaukumi (`saeima.lv`, `atmina.lv` — X tos pārvērš saitēs) TIKAI noslēgumā (2026-10-06); citur avotu nosauc vārdos. Noslēgumā pārskata saite + plakāts kā MEDIJS — OG-kartīti X nerāda droši (2026-07-20, 07-21). Ja saite postēta, kamēr lapa vēl bija 404, X kešo tukšu kartīti — pēc deploy posti pēdējo tvītu ar `?v=2` (2026-10-20).
- 1. tvītā nav kailas skaitļu rindas (2026-06-08); saite — kails URL, ne markdown; datumi «D. mēnesī», ne ISO.
- **Pēdiņas „šādas“, ne «šādas»** — visos postos (X, FB, Reddit) un attēlos (operators 2026-12-11). Citātu no pārskata pārliekot, nomaini tikai pēdiņas, vārdi paliek burtiski. Iepostotos nelabo. Vietnes tekstos un DB paliek «…»: citātu pārbaudes (`src/support.py`, `src/lv_style.py`, `scripts/lint_analysis.py`) atpazīst tikai tās.
- LV gramatikas + stilistikas vārti pirms nodošanas.
- **Nedēļas dienu aprēķini** (`date(Y,M,D).weekday()`) vai neraksti; «vakar/šodien» nav droši — pārskata datums ir rutīnas diena (2026-07-25).
- **Skaitļa vārti (2026-10-06, divas kļūdas vienā tvītā).** Katram skaitlim melnrakstā: (a) ko tieši tas skaita, (b) par kādu periodu un vai persona visu periodu bija amatā («visilgāk runājis» deputāts, kas Saeimā bija 2,5 no 4 gadiem), (c) vai tas salīdzināms ar blakus esošo (146 = jautājumi + pieprasījumi blakus «no 144 pieprasījumiem»). Ja (b) vai (c) lasītājam nav acīmredzams — precizē vai izvēlies citu skaitli.

## 3a. Viens garš tvīts (izmēģinājums kopš 2026-11-14)

Operators 14.11.: 6 tvītu pavedieni ir maz skatīti. Kamēr operators nav izlēmis, piedāvā **šo formātu pēc noklusējuma**, pavedienu — ja prasa.
- **Viens dienas stāsts**, ne kopsavilkums: tas, ap kuru dienā visvairāk spriedžu / pozīciju (pārskata «Galvenais» + «Spriedzes»). Pārējās tēmas — FB/Reddit postā.
- **Āķis pirmajās ~280 zīmēs** (tās redz bez «Rādīt vairāk»): burtisks, īss citāts; datums «13. novembrī» tekstā — tvīts ceļo bez atbildes. ≤3 rindkopas (~600–900 zīmes), visi § 2–3 noteikumi (tagi, nesākt ar @, skaitļa un ierāmējuma vārti) paliek.
- **Bez saites;** otrs tvīts kā atbilde: viena rinda par pārskatu + saite. **1. tvītam — CITS attēls, ne plakāts** (operators 2026-11-22: saites kartīte 2. tvītā jau rāda `og:image`, citādi abiem tvītiem viens attēls): **pēc noklusējuma citātu kartīte** (operators 2026-11-25: sepija «visiem šķiet garlaicīga»; kartīte postēta tās vietā). Kartīte: virsraksts + skaitļu skaidrojums tumšajā panelī, zemāk 3–5 politiķu burtiski citāti ar vārdu un amatu, avotu rinda; 1080×1350 (telefonā liela), stils un renderēšana pēc § 4 «Datu vizuāļi». Paraugs: `src/graphics/templates/citatu-kartite.html` + `docs/tweet_bank/2026-11-25-dienas-parskats-social.md`. Sepia attēls (§ 4) tikai tad, ja stāstam nav īsu burtisku citātu.
- Paraugs: `docs/tweet_bank/2026-11-14-dienas-parskats-social.md`.

## 4. Attēli

- Garā tvīta (§ 3a) 1. attēls pēc noklusējuma ir citātu kartīte, ne sepia. Pavedienā (pēc pieprasījuma) — katram satura tvītam unikāls attēls: kartīte vai sepia, 16:9, **bez teksta**, **full-bleed** (2026-07-08): promptā «full-bleed, edge-to-edge, NO border/frame/paper margins»; ja malas tomēr ir — PIL crop ~3 % katrā pusē, ne pārģenerēšana.
- **Vide LATVISKA** (2026-08-21). Saeima: kompakts gaiša ozolkoka sēžu pusloks koncentriskos lokos, zaļi krēsli, mikrofoni un klēpjdatori (ekrāni tukši), koka paneļi, publikas balkons, paaugstināts prezidijs ar tribīni, Latvijas karogs kreisajā malā, ES karogs pie prezidija, moderni uzvalki. Citur — Rīgas siluets, Latvijas ainava, ne ģenēriska Rietumeiropa vai debesskrāpji.
- Prompti → `docs/tweet_bank/{PUB_DATE}-thread-prompts.json` (`{"1-slug": "…"}`), ģenerē:
  `.venv/Scripts/python.exe -m src.graphics.cli thread --date {PUB_DATE} --prompts FILE --backend codex` → `output/images/threads/{PUB_DATE}-thread-{key}.png` (codex vienmēr, līdz operators to atsauc; 2026-10-12).
- **Divi komplekti vienā dienā** (nedēļas + dienas): atsevišķi faili `{PUB_DATE}-nedelas-thread-prompts.json` / `-dienas-…` UN atšķirīgas atslēgas `n1-…` / `d1-…` — izvade iet pēc atslēgas, viens komplekts citādi pārraksta otru.
- Vizuāli pārbaudi katru PNG; halucinēts teksts, kropļotas garumzīmes, sveša vide vai zila nokrāsa → pārģenerē konkrēto.
- **Datu vizuāļi (diagrammas, shēmas, skaitļu kartītes) — VIENMĒR atmina.lv stilā un pēc `my-look` skill** (operators 2026-10-16: «daudz labāk»; ģenēriska kartīšu tabula noraidīta kā «nesmuka»). Sāc no `src/graphics/templates/izpete-shema.html`: tumšais panelis + krēmkrāsas papīrs, Source Serif 4 + JetBrains Mono, logotips, OKLCH krāsas; krāsas pārbaudi ar `dataviz` validatoru, katrai krāsai blakus vārds. Renderē `.venv/Scripts/python.exe scripts/render_shema.py <in.html> <out.png>` (1600×900, gaida fontus), apskati PNG. Privātpersonu vārdus attēlā nelieto.
  - **Posti par pašu projektu** (atbalsts, izmaksas, Patreon pārskats) — `src/graphics/templates/kvits.html` (zaļš akcents), lai tos nevar sajaukt ar politiskajiem; sarkanais paliek politikai.

## 5. Melnraksts + nodošana

- **`{PUB_DATE}` = publicēšanas diena** (kad taisi pavedienu), ne pārskata subjekta diena; pārskata URL un plakāts paliek pēc subjekta datuma. Pirms rakstīšanas `ls docs/tweet_bank/{PUB_DATE}-* docs/social/{PUB_DATE}-* output/images/threads/{PUB_DATE}-*`; esošs komplekts NAV tavējais — nepārraksti (2026-08-17).
- Melnraksts → `docs/tweet_bank/{PUB_DATE}-{dienas|nedelas}-parskats-social.md`: galvene (statuss, stils, tagi, attēli), tvīti, `## Handles (no DB)`, `## Avotu piezīmes` + izlaistais.
- Operatoram: tvīti un attēli (arī plakāts) vienā lokālā HTML lapā, attēls virs sava tvīta, un atver to pārlūkā — Markdown attēlu ceļi čatā nerādās. NEPOSTĒ pats — publicē tikai operators.

## FB posts (ja prasa)

- → `docs/social/{PUB_DATE}-{dienas|nedelas}-parskats-facebook.md`. Viens posts, **bez @-tagiem** (vārds + partija iekavās), ~1900–3000 zīmes, skaidrojošs tonis.
- Beigās: `Diena skaitļos: …` no dienas pārskata Koalīcija vs Opozīcija tabulas (summa sakrīt) / `Nedēļa skaitļos: …` no nedēļas pārskata teksta komentāra `WEEKLY_STATS` (kopš 2026-12-26 lapā tas nav redzams; bloku tabulas nedēļā nav), tad `Atmiņa nepieraksta vērtējumu, bet secību: datums, pozīcija, avots.` + saite.
- Piezīmēs: skaitļu atšifrējums, izlaistais, plakāta fails.

## Reddit (ja prasa)

- → `docs/social/{PUB_DATE}-{dienas|nedelas}-parskats-reddit-atminalv.md`. Primāri **r/Atmina_LV**; r/latvia tikai reizēm atsevišķiem atradumiem, ne pārskatiem (2026-08-14).
- Teksta posts bez attēliem, lietotāju tagiem un aicinājuma sekot; beigās saite un aicinājums norādīt kļūdas komentāros. Pēc pieprasījuma angliska versija šaurākai tēmai.
