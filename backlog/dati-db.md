# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Dati / DB

> Shēma, denormalizācijas dreifs, tēmu taksonomija, vektori, laikspiedoli.

### [OPERATOR] 15. Saeima — atlikums pēc valdības apstiprināšanas: Personu lapas rail, Štāla un Siliņas T6 (2026-10-04)

Pāreja izpildīta (CHANGELOG 2026-11-03 (5); valdība 2026-11-17: AS+NA `coalition`, ZZS un «Stabilitātei!» `not_in_saeima`, `coalition_periods` 4 rindas). **Pārmērīts 2026-12-08:** 15. Saeimā balsojuši 109 politiķi, nepiesaistītu deputātu vārdu 0; partija pret frakciju — 0 īstu neatbilstību (SV/AJ ↔ SV-AJ ir tikai etiķete; Bartaševičs (pid 181, KL) ievēlēts LPV sarakstā — T6 likumīgi). Visi 27 `data/saeima15_amati.yaml` amati (Prezidijs 5, frakciju vadītāji 6, komisiju priekšsēdētāji 16) sakrīt ar `role`.

- **Paliek:** Personu lapas partiju rail grupēšana → [`backlog/vietne-ui.md`](vietne-ui.md). T6 no handoffiem 10-04…10-09: Štāls (pid 173) — JKP apsver likvidāciju vai zīmola maiņu; Siliņas (pid 2) `role` pēc JV ārkārtas kongresa.
- **Neverificēts 2026-12-08:** Saeimas lapas lēcas «Balsoja 14. Saeimā» vaicājums (`src/render/saeima.py`) — vai tas filtrē sasaukumu.
- **Ministra maiņa:** atjaunot `data/saeima15_amati.yaml` § `mandates` (ne `cvk_sv2026_ievēlētie.yaml`) un attiecīgās komisijas sastāvu — ielādētājs krīt, ja aizstājējs nav nevienā komisijā. Komisiju priekšsēdētāju biedru un sekretāru amatus `role` neraksta (CHANGELOG arhīvs 2026-11-25).
- *Īpašnieks:* operators.

### [OPERATOR] Jev keša atslēga jaucē `jev-latest`, ne atbildējušo modeli — jaukums notiek kopš aliasa maiņas 2026-10-22 (2026-10-17)

`src/jev_filter.py::cache_key()` atslēgā liek PIEPRASĪTO nosaukumu (`DEFAULT_MODEL="jev-latest"`, `src/typesafe_client.py:22`), un `JevCache.get_many()` atgriež kešoto atbildi neatkarīgi no tā, kurš modelis to deva — jaukums redzams tikai `JevStats.summary()` modeļu rindā. Veto žurnāls modeli neraksta vispār. Izvēle: eksplicīts modelis izsaukumos vai atbildējušais modelis atslēgā. Mērījums un 1.14 salīdzinājums: [`docs/audits/2026-10-17-jev-1.14/README.md`](../docs/audits/2026-10-17-jev-1.14/README.md) (1.14 nemaina nevienu lēmumu).

- **Pārmērīts 2026-12-08:** alias pārslēdzās 2026-10-22 — `data/jev_cache.db` 245 543 atbildes no `jev-1.13.0` (līdz 10-20) un 188 050 no `jev-1.14.0` (10-22…12-08); vecās 1.13 atbildes joprojām atgriežas zem tās pašas atslēgas.
- **Ieteiktais noklusējums:** izsaukumos norādīt konkrētu versiju (`jev-1.14.0`), lai nākamā aliasa maiņa vairs nejauc atbildes klusi. Cena: atslēgā ir pieprasītais nosaukums, tāpēc bez lasīšanas rezerves visas ~434 tūkst. kešotās atbildes kļūtu par garām trāpījumiem; rezerve — pieņemt vecās atslēgas rindu, ja tās `model` ir piespraustā versija (1.13.0 atbildes tad prasa no jauna, kad vajag). *Īpašnieks:* operators.

### [DEFERRED] "Aizsardzības industrija" topika splits

Tēmā `Aizsardzība un drošība` **970** pozīcijas (`SELECT COUNT(*) FROM claims WHERE claim_type='position' AND topic='Aizsardzība un drošība'`, 2026-10-21; 09-25 — 810, 06-10 ~409). Industrijas/iepirkumu klasteris (ASCOD, lokalizācija, SAFE iegādes) pēc atslēgvārdu zondes (`industrij|ASCOD|SAFE|iepirkum|lokaliz|ražotn`) pa mēnešiem: 04 — 5, 05 — 11, 06 — 13, 07 — 13, 08 — 7, 09 (līdz 25.) — **19**. Trigeris «turpina augt vēlēšanu sezonā» izskatās izpildīts, bet tā ir zonde, ne lasīta kopa (T18). *Rīcība:* izlasīt septembra 19 rindas; ja klasteris apstiprinās — jauns kanoniskais topiks + aliasi + backfill + tēmas lapa (CHANGELOG 2026-06-10). **Operators 2026-11-09: pagaidām NĒ.** *Trigeris:* lasītāju signāls vai tēma pārsniedz 1 500 pozīciju (**pārmērīts 2026-12-08: 1 193**, tas pats vaicājums). *Īpašnieks:* operators.

### [OPEN] LSM slug dreifs — 60 raksta ID ar divām `documents` rindām (51 slugs, 9 `utm`)

- **Problēma:** izdevējs starp ievākumiem nomaina virsrakstu un slugu (vai pievieno `?utm_source=rss`), un URL-dedup (`src/db.py`) rindas uzskata par dažādiem rakstiem; `content_hash` dedup nenostrādā, ja teksts pārstrādāts. Instance: `a662064` → doki 102911/103500, 2026-09-07 pārskatā divas saites uz vienu rakstu.
- **Saucējs 2026-09-25:** regex `\.a(\d{6})` pār `documents.source_url LIKE '%lsm.lv%'` → 2 822 LSM doki, 2 773 atšķirīgi raksta ID; **40** ID ar >1 doku — 32 atšķirīgs slugs, 8 tikai query (`utm`). Tajā skaitā `utm` pāri 15297↔33398 un 23328↔33354 (no 09-23 backfill atskaites). ~1,4 % → triāža, ne koda dedup atslēga. **2026-10-21:** 3 457 LSM doki / 3 393 ID, **51** ID ar >1 doku.
- **Jauna instance 2026-10-09:** doki 127349 (bez `utm`) ↔ 127395 (ar `utm`) — viens LSM raksts par Stambulas konvenciju (Rinkēvičs); pozīcija glabāta vienreiz (#730734), atrasta 10-09 veco pāru sweep.
- **`utm` daļa IZPILDĪTA 2026-10-08:** `normalize_source_url()` (`src/db.py`, 90a85126); kopš 2026-10-09 `platform='web'` 927 doki, ar `utm_` URL 0. Slugu maiņu kods nesedz.
- **Pārmērīts 2026-12-08** (tas pats regex): 4 369 LSM doki / 4 296 ID, **60** ID ar >1 doku — 51 atšķirīgs slugs, 9 tikai `utm` (visi pirms 2026-10-08 labojuma; jaunu `utm` pāru 0). Kopš 2026-10-21 nākušas 9 jaunas slugu grupas. Pozīcijas abos dokos ir 7 grupām, no tām līdzīgs dublikāts tikai #135 ↔ #153 (pid 19, 31.03./01.04., radies pirms 2026-09-24 — § Atliktais 57 to nepārmērīt neļauj); 669838 un 672265 ir tiešraides (glabā apzināti).
- **Rīcība:** pāru triāža (dublikātu claims, divas saites pārskatos) ar pāra rollback. **Ieteiktais noklusējums:** slēgt kā pieņemtu cenu un dedup atslēgu nebūvēt — kopš 2026-10-21 neviena dublēta pozīcija.
- **Īpašnieks:** operators. Pierādījumi: `docs/audits/2026-09-25-backlog-triaza/triage_dati-db.md`.

### [OPERATOR] 2026-09-25 profila bio un NEEDS_REVIEW triāžas atlikumi — Zalāna radiosakaru deklarācijas (3)

`x_mention` pašcitēšanas ceļš slēgts 2026-09-25 (`data/fix_project_account_x_mention_junctions_2026-09-25.sql` + rollback); ceturtais ceļš (RT) slēgts 2026-10-14 (verdikts C8, `0429f5f0`). (d) Melnis izpildīts (`6edfaec1`); triāža 2026-10-01 (D8): [`docs/audits/2026-10-01-rutinas-atlikumi-triaza.md`](../docs/audits/2026-10-01-rutinas-atlikumi-triaza.md).

**(b) SLĒGTS 2026-10-14 (verdikts A4): nav ievēlēts, paliek `relay`.** ~~Krišjānis Kļaviņš (pid=231, `journalist`, `feed_type='relay'`) kandidē NA sarakstā~~ (CVK SV2026 85450, nodarbošanās «Žurnālists»). Vai slots paliek `relay` vai kļūst `first_party` kā Seržantam — operatora lēmums (CLAUDE.md #11). Termiņš: vēlēšanas 2026-10-03; bez lēmuma paliek `relay`.

**(c) Zalāna (pid=186) VID deklarācijās — divas citas personas ar tādu pašu vārdu.** 2026-10-01 ģimenes paraksts (runbook `vad-declarations.md` § Homonīmu piesārņojums 2.–3. solis): decl 2208–2223 (16) — **pierādīts vārdabrālis**, jo ģimenes sastāvs nav savienojams ar kandidāta dzimšanas gadu (CVK: dz. 1987); decl 2224–2226 (3) — cita ģimene nekā pirmajai grupai, un vai tas ir kandidāts, nav pierādāms. Ģimenes un amatu detaļas ir tikai `data/vad_denylist.json` un purge skriptā (publiskajā spogulī tie nenonāk). (1) **Izpildīts 2026-10-01** (operatora «jā»): 16 dekl. dzēstas, denylist +16 (14 stabili, 2 uuid), `data/{purge,rollback}_vad_zalans_2026-10-01.sql`. *Paliek:* (2) flagged — atrisināms tikai ar ārēju avotu par kandidāta darba vēsturi.

### [OPERATOR] 2026-10-20 rutīnas atlikums — Mieriņas un Liepiņas partija
- **Mieriņa (pid 17)** saka, ka līdz ZZS kongresam lems par dalību partijā (claim 743270) — pēc kongresa pārbaudīt `party` (T6). **Pārmērīts 2026-12-08:** kongress gaidāms janvārī (doc 148074, viņas pašas vārdi); 15. Saeimā balsu nav. `role` «(14. Saeima)» nemainīt (§ Ne-darīt 2026-12-05).
- **Liepiņa (pid 107)** (no handoffa 06.12.): izstājas no LPV frakcijas, no janvāra — neatkarīga deputāte (doc 176526, claim 762985); partijas maiņu nosauc tikai la.lv (176511). `party` kopš 2026-12-14 ir «Bezpartejisks» (pašas iesniegums, doc 181543; `d6cdf30ad`). *Trigeris:* 2027-01-13 viņa sola dibināt jaunu partiju (claim 767507) — tad `party` pārbaudīt vēlreiz.

### [OPEN] Implicītie stāvokļu automāti — ~38 dzīves cikli bez noteiktām pārejām, 10 ar reālu risku (2026-11-02)
- **Problēma:** statusi iekodēti kolonnās, NULL laikspiedolos, teksta marķieros un failu esamībā; pārejas izkaisītas un nesargātas. Smagākie: publicēšanas apstiprinājums pārdzīvo pārskata pārrakstīšanu; rutīnas deploy solis skaita arī neizdevušos deploy (viltus «done»); rediģēta raksta ielāde atiestata tikai `reviewed_at`; X kursors zaudē tvītus >20; deaktivēts avots nekad neatkopjas. Pilns saraksts ar `file:line`: [`docs/audits/2026-11-02-implicitie-stavoklu-automati.md`](../docs/audits/2026-11-02-implicitie-stavoklu-automati.md).
- **A2 daļēji 2026-11-03** (CHANGELOG 2026-11-03): `status=success` filtrs + panelis neraksta otru rindu — izdarīts. Atvērts: 11. solis pārbauda tikai dienas pārskata atslēgu, ne nedēļas un `analizes/<slug>` — skatīt kopā ar A1.
- **A1 izpildīts 2026-11-03** (CHANGELOG 2026-11-03 (2)): apstiprinājums nes satura hešu, deploy preflight atsaka pēc labojuma. Atvērts: hero attēla maiņa pēc apstiprināšanas (atsevišķi `brief_images` vārti); rutīnas 11. solis nedēļas un `analizes/` atslēgām (sk. A2).
- **Rīcība:** nākamais — pārējie audita punkti pēc riska (A3…). *Īpašnieks:* koda darbs.

### [OPEN] Vektoru audita 13. pārbaude neredz labojumus no `.py` skriptiem (2026-12-10)

Tēma vai nostāja labota bez vektora pārrēķina (eskalācija 8) — līdzīgo pozīciju meklēšana tās kārto pēc vecā teksta. 162 novecojušie vektori pārrēķināti 2026-12-21 (`data/rollback_reembed_stale_vectors_2026-12-21.sql`); pilnā pārmērīšana pār 15 402 ne-balsojumu rindām tajā dienā jaunus neatrada.
- **Paliek:** 13. pārbaude kandidātus ņem tikai no `data/fix_*.sql`, ne no `.py` labojumu skriptiem, tāpēc tādus klusē.
- **Rīcība:** kandidāti = visas ne-balsojumu rindas, embedo partijās un salīdzina pēc kosinusa (< 0,9999), ne baitiem. Mērīts 21.12.: ~3,5 min uz CPU, tātad atsevišķa nedēļas pārbaude, ne katrā auditā.

*Trigeris:* nākamā koda sesija. *Īpašnieks:* aģents.

