# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Dati / DB

> Shēma, denormalizācijas dreifs, tēmu taksonomija, vektori, laikspiedoli.

### [OPERATOR] T6 gaida notikumu — Štāls (JKP), Siliņa (JV), Mieriņa (ZZS), Liepiņa (jauna partija)

- **Štāls (pid 173):** JKP apsver likvidāciju vai zīmola maiņu. **Siliņa (pid 2):** `role` pēc JV ārkārtas kongresa.
- **Mieriņa (pid 17):** līdz ZZS kongresam (gaidāms janvārī) lems par dalību partijā (claim 743270, doc 148074) — pēc kongresa pārbaudīt `party`. `role` «(14. Saeima)» nemainīt.
- **Liepiņa (pid 107):** `party` kopš 2026-12-14 «Bezpartejisks»; 2027-01-13 sola dibināt partiju (claim 767507) — tad pārbaudīt vēlreiz.
- **Ministra maiņa:** atjaunot `data/saeima15_amati.yaml` § `mandates` un komisijas sastāvu — ielādētājs krīt, ja aizstājējs nav nevienā komisijā.

*Īpašnieks:* operators.

### [OPERATOR] Jev keša atslēga jaucē `jev-latest`, ne atbildējušo modeli

`src/jev_filter.py::cache_key()` liek pieprasīto nosaukumu, tāpēc 245 543 vecās `jev-1.13.0` atbildes atgriežas kopā ar 1.14 (alias pārslēdzās 2026-10-22). 1.14 nevienu lēmumu nemainīja ([mērījums](../docs/audits/2026-10-17-jev-1.14/README.md)). *Ieteikums:* izsaukumos norādīt `jev-1.14.0` un pieņemt vecās atslēgas rindu, ja tās `model` sakrīt; bez šīs rezerves ~434 tūkst. atbilžu jāprasa no jauna. *Īpašnieks:* operators.

### [DEFERRED] "Aizsardzības industrija" topika splits

Operators 2026-11-09: pagaidām NĒ. *Trigeris:* lasītāju signāls vai tēma «Aizsardzība un drošība» pārsniedz 1 500 pozīciju (2026-12-25: 1 287; `SELECT COUNT(*) FROM claims WHERE claim_type='position' AND topic='Aizsardzība un drošība'`). *Rīcība:* izlasīt iepirkumu klasteri (`industrij|ASCOD|SAFE|iepirkum|lokaliz|ražotn`), tad jauns topiks + aliasi + backfill. *Īpašnieks:* operators.

### [OPERATOR] Zalāna (pid 186) 3 radiosakaru deklarācijas (decl 2224–2226) — vajag avotu par viņa darba vēsturi

16 vārdabrāļa deklarācijas dzēstas 2026-10-01 (`data/{purge,rollback}_vad_zalans_2026-10-01.sql`). Atlikušās trīs ir ar citu ģimeni nekā pirmajai grupai, un vai tas ir kandidāts, bez ārēja avota nav pierādāms. *Īpašnieks:* operators.

### [OPEN] Implicītie stāvokļu automāti — ~38 dzīves cikli bez noteiktām pārejām, 10 ar reālu risku (2026-11-02)

Pilns saraksts ar `file:line`: [`docs/audits/2026-11-02-implicitie-stavoklu-automati.md`](../docs/audits/2026-11-02-implicitie-stavoklu-automati.md). A1 izpildīts, A2 daļēji (CHANGELOG 2026-11-03).
- **Atvērts:** hero attēla maiņa pēc apstiprināšanas; rutīnas 11. solis pārbauda tikai dienas pārskata atslēgu, ne nedēļas un `analizes/<slug>`; tad pārējie punkti pēc riska (A3…). Izslēgts avots (3 neveiksmes → `sources.active=0`) ir redzams ielādē, bet ieslēdz ar roku.

*Īpašnieks:* koda darbs.
