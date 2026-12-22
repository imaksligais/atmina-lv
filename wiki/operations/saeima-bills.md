# Saeima bills — operatorinstrukcija

## Mērķis

Likumprojektu (saeima_bills) izsekošana ļauj atmīnai sekot deputātu balsojumiem
**lielākā kontekstā**: katrs balsojums tiek piesaistīts likumprojektam → likumprojekta
stadijai → pamatlikumam (`base_law_slug`). Politiķa profila Likumprojekti tabs un
publiskā `/likumi.html` lapa atklāj šo plūsmu.

## Tipisks cikls (jauna sēde)

1. Palaiž `@saeima-tracker` ar sēdes datumu tajā pašā dienā (nākamajā dienā dzīvās lapas ir tukšas).
2. Sēdes lapas saglabā `scripts/ingest_saeima_session.py fetch`; sēžu sarakstu tas ņem no titania kalendāra.
3. Aģents uzraksta kopsavilkumus, un `store --apply` glabā balsojumus, pozīcijas un likumprojektu
   stadijas; pirms tam `store` bez `--apply` pārbauda visu un pie jebkura STOP neraksta neko.
4. Pārskata aģenta atskaiti — STOP rindas prasa operatora darbību pirms turpināšanas.
5. Palaiž site renderēšanu — šaurais renders (~15–30 s), nevis pilnais:
   ```bash
   PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m src.render --only=bills,likumi,balsojumi,static
   # tikai balsojumi.html: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/render_balsojumi_only.py
   ```
   Pilnais `generate_public_site()` (`from src.render import ...`, ~3 min) — tikai release/baseline gadījumiem.
6. Pārbauda:
   - `output/atmina/likumprojekti/<slug>.html` — jauni bill detail lapas
   - `output/atmina/likumi.html` — pamatlikumu indekss ar atjauninātu bill_count
   - `output/atmina/likumprojekti.html` — visu likumprojektu katalogs (`--only=bills`)

## Manuālā iesniedzēja pievienošana

Ja `store` ziņo «nezināms iesniedzējs …»: ar operatora «jā» pievieno nosaukumu sarakstam
`KNOWN_INSTITUTIONAL_SUBMITTERS` (`src/saeima/bills.py`) un palaiž `store` vēlreiz.

## Backfill atkārtošana

Šie skripti ir idempotenti (`WHERE base_law_slug IS NULL` filter aizsargā):

```bash
.venv/Scripts/python.exe scripts/backfill_base_law_slug.py       # restore base_law_slug matches
```

Drošs re-run, ja kāda lauka aizpilde palika nepilna pēc DB restore vai migration. Balsojumus, kas palikuši bez `bill_id`, piesaista `scripts/link_unbound_votes_to_bills.py` (caur `append_bill_stage()`, kopsavilkumus neaiztiek); vecais `backfill_saeima_bills.py` izdzēsts 2026-10-20 — tas pārrakstīja kopsavilkumus.

## Troubleshooting

### Agenda parse atgriež `[]`
HTML struktūra titania.saeima.lv mainīta. Atver sesijas URL pārlūkprogrammā,
salīdzina ar `parse_agenda_snapshot` regex (`src/saeima/parsing.py`). Ja .html ir
mainījies, fix parser pirms re-run.

### `base_law_slug=NULL` spītīgi
`title` lauks varbūt nesatur kanonisku likuma nosaukumu. Pārbaudi vai pareizais
`wiki/laws/<slug>.md` fails eksistē. Manuāli var iestatīt:
```sql
UPDATE saeima_bills SET base_law_slug='...' WHERE document_nr='...';
```
Tas ir viens no maziem izņēmumiem, kas NEIET caur Pipeline Invariant 12, jo
`base_law_slug` nav denormalizācija — tā ir join key.

### Junction empty pēc agent run
`match_submitters_to_politicians` fail-loud — pārbaudi `unmatched submitters`
logus. Visdrīzāk submitter_names lauka parsēšana neizdevās — atver
`parse_agenda_snapshot` output un salīdzina pret faktisko agenda HTML.

### Vote stored, bet bill_id NULL
`resolve_bill_from_motif()` neatpazina motif (Tier-3 gadījums, log+turpina).
Pārbaudi vai bill ar šo `document_nr` jau eksistē DB — ja nē, Step 2 droši vien
izlaida to (vai parse_agenda_snapshot to nesaprata).

## Saistītie faili
- `src/saeima/` pakete — helper funkcijas pa moduļiem:
  - `parsing.py` — `parse_agenda_snapshot`
  - `bills.py` — `upsert_bill`, `append_bill_stage`, `resolve_bill_from_motif`
  - `votes.py` — `match_submitters_to_politicians`, `process_vote_snapshot`
  - `schema.py` — `init_saeima_tables`, `init_saeima_bills`
  - `claims.py` — `_motif_to_topic`, `_vote_salience`
  Visi pieejami ar `from src.saeima import …` (paketes __init__.py re-eksports).
- `.claude/agents/saeima-tracker.md` — aģenta operatorinstrukcija
- `tests/test_saeima_bills*.py` — Phase 1A unit + integration
- `wiki/CHANGELOG.md` — Phase 1A/B/C lēmumu vēsture
- `docs/superpowers/specs/2026-04-22-saeima-bills-design.md` — master spec
