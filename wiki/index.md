# atmina — Indekss

_Atjaunots: 2026-12-25 20:56:17_

## Stāvoklis

- **239** politiķi, **15414** pozīcijas + **715348** deputātu balsis Saeimas balsojumos, **45** pretrunas, **177701** dokumenti
- Saucējs: «politiķi» = tikai `relationship_type='tracked'` ieraksti; mediju, žurnālistu un iestāžu sloti nav ieskaitīti
- **35** tēmas, **33** likumi
- Pēdējais ingest: 2026-12-25 20:34
- Media pārklājums: mediāns 17 claims/politiķi, 18/239 bez neviena media claim
- Nepārskatīts backlog: 3 ziņu raksti
- Pārskatīti bez claims: 5866 (ceremoniāli/dublikāti — re-extraction var atgūt daļu)
- Pēdējo 7 dienu media claims: Matīss Žuravļevs (35), Andris Kulbergs (30), Reinis Pozņaks (20), Maija Krastiņa (19), Ēriks Stendzenieks (19)

## Struktūra

- [[persons/personas|Politiķi]] — 269 profili, 15363 pozīcijas (tikai aktīvie)
- [[parties/partijas|Partijas]] — 18 partijas
- [[topics/temas|Tēmas]] — 35 tēmas
- [[mediji|Mediji]] — 11 mediju caurskatāmības profili (publiskā vietne `mediji.html`)
- [[laws/likumi|Likumi]] — 33 likumi
- `synthesis/` — 11 starppartiju analīzes
- [[operations/operacijas|Operācijas]] — rutīnas, rokasgrāmatas, aģentu apraksti
- [[operations/atmina-ops|atmina ops]] — lokāls operatora dashboard (`.venv/Scripts/python.exe serve.py`)
- [[log-ingest|Ielādes žurnāls]] — dokumentu ielādes vēsture

> **Saucēji.** «Stāvoklis» politiķi = `SELECT COUNT(*) FROM tracked_politicians WHERE relationship_type='tracked'` (īstie politiķi; mediju, žurnālistu un iestāžu sloti nav ieskaitīti). «Struktūra» profili = `SELECT COUNT(*) FROM tracked_politicians WHERE relationship_type!='inactive'` — tieši tik personu lapu `wiki_sync()` uzraksta, tāpēc šis skaitlis atbilst [[persons/personas]] virsrakstam. «Struktūra» pozīcijas = `SELECT COUNT(*) FROM claims c JOIN tracked_politicians tp ON tp.id=c.opponent_id WHERE c.claim_type='position' AND tp.relationship_type!='inactive'`; «Stāvoklis» pozīcijas skaita arī neaktīvo politiķu rindas, tāpēc ir lielākas. «Stāvoklis» deputātu balsis = `SELECT COUNT(*) FROM claims WHERE claim_type='saeima_vote'` — viens ieraksts par katra deputāta balsi vienā balsojumā (Par, Pret, Atturas vai Nebalsoja), nevis par Saeimas balsojumu; pašu Saeimas balsojumu skaits ir `SELECT COUNT(*) FROM saeima_votes` bez klātbūtnes reģistrācijām un kvoruma pārbaudēm (tāpat kā balsojumi.html un sākumlapā), bet sleja «Balsojumi» [[persons/personas]] tabulās skaita `saeima_individual_votes` rindas, tostarp klātbūtnes reģistrācijas ierakstus. «Stāvoklis» pretrunas = `SELECT COUNT(*) FROM contradictions WHERE confirmed=1` (tikai publicētās).

## Paneļi (Bases)

- [[politiki.base|Politiķu dzīvais panelis]] — filtrē/kārto pēc partijas, pozīcijām, pretrunām
- [[pretrunas.base|Pretrunu fokuss]] — politiķi un partijas ar pretrunām

![[pretrunas.base#Politiķi ar pretrunām]]
