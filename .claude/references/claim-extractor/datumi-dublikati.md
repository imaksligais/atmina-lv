# claim-extractor — `stated_at` un dublikāti

Lasi pirms katras glabāšanas. Kodols: `.claude/agents/claim-extractor.md`.

## ±5 dienu dublikātu pārbaude (pastāvīgs solis)

Pirms glabāšanas izsauc `get_existing_claims(pid, stated_around=<raksta datums>)` (logs pēc `stated_at` ±5 d) un salīdzini pēc SATURA. Ja tas pats izteikums šim pid jau ir glabāts no cita avota (aģentūras pārstāsts, tas pats tvīts citā medijā, tā pati diena citā URL), dublikātu **neglabā** un piemin atskaitē. `store_claim()` idempotence to nenoķer, jo `source_url` atšķiras. Glabā pirmavotu (paša tvītu vai pilnāko tekstu), ne pārstāstu.

**Vēlāks pārstāsts par nosauktu raidījumu (kopš 2026-12-05).** Ja raksts atstāsta nosauktu raidījumu (piem., TV24 «Aktuālais par karadarbību Ukrainā»), bet raidījuma dienu nenosauc, izsauc `get_existing_claims` divreiz — `stated_around=<raksta datums>` un `stated_around=<raksta datums − 7 dienas>` — un salīdzini ar šī pid releja tvītu pozīcijām. Ja saturs sakrīt ar agrāku pozīciju par to pašu raidījumu: `stated_at` ņem no tās, glabā tikai jauno saturu un `reasoning` pasaki, ka datums ir secinājums no satura sakritības, ne avotā nosaukts (la.lv 04.12. pārstāstīja 27.11. raidījumu: #762901 ↔ #758165).

Drošības tīkls pēc glabāšanas: `failures` ieraksts `possible_duplicate` (`claim_id`, `similar_claim_id`, `distance`). Claim jau ir glabāts. Izlasi abus un atskaitē nosauc: dublikāts (dzēšanu ierosini operatoram ar rollback) vai atšķirīga nostāja (atstāj abus).

## `stated_at`

1. **Notikuma Latvijas kalendārā diena.** Tvītu `published_at` ir UTC: pēc 21:00 UTC vasarā (22:00 ziemā) LV datums jau ir nākamā diena. `2026-08-23T21:44 UTC` → `stated_at='2026-08-24'`.
2. **Ja izteikuma īstā diena ir ārpus 7 dienu loga, `stated_at` = publiskošanas diena**, bet īsto datumu pasaki `stance` tekstā («30. jūlijā datētā vēstulē …»). Iemesls: dienas pārskats ņem tikai claims, kuru `stated_at` nav vecāks par 7 dienām (`src/briefs.py::_BRIEF_DAY_CLAIM_SQL`). Tas attiecas uz vēstulēm, atbildēm uz deputātu jautājumiem, arhīva runām. Ja īstā diena ir logā — raksti to.
3. **Saeimas sēdes stenogramma (`platform='vestnesis'`) un saeima.lv komisijas sēdes stenogrammas PDF: `stated_at` = sēdes diena, arī ārpus 7 dienu loga** — 2. punkts uz stenogrammām neattiecas (operatora lēmums 2026-10-21; komisijām kopš 2026-10-29 — ar publicēšanas dienu pretrunas kartīte vārdus nolika aiz vēlāka balsojuma). Dienu ņem no stenogrammas galvenes (turpinājuma sēde var notikt citā dienā nekā virsrakstā minētā). Iemesls: ar publicēšanas dienu nedēļām vecas runas nonāca tās dienas pārskatā un «Aktīvāko politiķu» skaitļos. Dublikātu logs aptver sēdes un publicēšanas dienu.
4. **Kulberga dienasgrāmata («Diena Nr. N premjera krēslā»):** datums no iekavām («(PIEKTDIENA 18.Sept)»), ja tas ir 7 dienu logā; citādi publicēšanas diena + datums stance tekstā. Numuru datuma aprēķinam neizmanto (numuri atkārtojas un iet ne pēc kārtas). Ja iekavās ir tikai nedēļas diena («(CETURTDIENA)») — tuvākā tāda diena līdz publicēšanas LV dienai (ieskaitot): piektdien, 04.12., publicēts ieraksts par ceturtdienu → `stated_at` 03.12. (#762868, #762869; operators 2026-12-05). `reasoning` nosauc, no kā datums ņemts. Ja iekavās nav ne datuma, ne nedēļas dienas — publicēšanas diena. Abos gadījumos stance sāc ar «Dienasgrāmatas ierakstā Nr. N …».

Vēsturiskās rindas šie noteikumi NEbīda.
