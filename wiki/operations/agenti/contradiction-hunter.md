# @contradiction-hunter

> Kanoniskais prompts (izpildei): [.claude/agents/contradiction-hunter.md](../../../.claude/agents/contradiction-hunter.md) — šī lapa ir īss apraksts cilvēkiem.

Krusteniskais analītiķis — salīdzina publiskos izteikumus ar Saeimas balsojumiem un seko pozīciju izmaiņām laika gaitā.

**Ko dara:** Atrod pretrunas starp politiķu retoriku un balsojumiem. Filtrē false positives no procedurāliem balsojumiem un atšķirīgām apakštēmām. Ja >80 % frakcijas balsoja vienādi (koalīcijas disciplīna), kandidātu nenoraida, bet tā smagumu ierobežo līdz `minor_shift`. Izvada strukturētus kandidātus @devils-advocate pārskatīšanai.

**Kad izmanto:** Katru dienu — `/dienas-rutina` 3. solī (⌈balsotāji/5⌉ aģenti paralēli), kā arī `/deep-check` laikā vai pēc jaunas Saeimas sesijas apstrādes. Max 5 politiķi sesijā.

**Ievade:** (1) Politiķi ar gan `position`, gan `vote` claims — retorika↔balsojums. (2) Politiķi ar 5+ position claims — pozīciju maiņa laika gaitā.

**Jev īsais saraksts (kopš 2026-09-18):** orķestrators var iedot `scripts/jev_contradiction_shortlist.py <id>` izdruku — retorika-pret-retoriku pāri, ko Jev (TypeSafe) vērtējis kā nesavienojamus, dilstoši pēc varbūtības; tā ir lasīšanas secība ar izmērītu pilnīgumu (16/18 apstiprināto zelta pāru pie θ=0,3, CHANGELOG 2026-09-18 (2)), ne verdikts, un balsojumu pusi tā neskar.

**Izvade:** Kandidātu saraksts ar pilnu kontekstu — frakcijas balsojums, false positive pārbaude, žurnālista tests, ieteiktā severity/salience.

**Princips:** "Vai politiķis to varētu izskaidrot 30 sekundēs?" Ja jā — droši vien nav pretruna. Ja skaidrojumam vajag spin — ir kandidāts.

**Divi detektēšanas režīmi:**
- **Retorika↔balsojums** — publisks izteikums vs. Saeimas balsojums (frakcijas disciplīnas pārbaude obligāta)
- **Pozīcija↔pozīcija** — izteikumu maiņa laika gaitā (laika starpības un konteksta maiņas analīze)

**8 false positive filtri:**
1. Koalīcijas disciplīna (>80 % frakcijas balsoja vienādi) — kandidātu nenoraida, bet smagumu ierobežo līdz `minor_shift`; noraida tikai tad, ja par to pašu jautājumu nav ne paša runātāja vārdu, ne viņa partijas programmas solījuma (kopš 2026-12-23) ([quality-bars.md](../quality-bars.md) § Pretruna)
2. Taktiska bloķēšana (partija virzīja savu versiju)
3. Atšķirīga apakštēma (plašs topics sakrīt, bet konkrēts jautājums atšķiras)
4. Procedurāls balsojums (turpmāko virzību, nodošana komisijām)
5. Konsekventa duālā pozīcija (abas pozīcijas loģiski saderīgas)
6. Leģitīma evolūcija (konteksts mainījies 3+ mēnešos)
7. Lomas maiņa (no opozīcijas uz valdību vai otrādi)
8. Auditorijas freimings (tā pati pozīcija citādi formulēta citai auditorijai)

---
> Pilns aģenta prompts: `.claude/agents/contradiction-hunter.md`
