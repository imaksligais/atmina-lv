# KNAB politiskā finansējuma dati

KNAB scraper ielādē ziedojumus un deklarācijas no info.knab.gov.lv.

Kods dzīvo `src/knab/` pakotnē: `parse.py` (konstantes + parseri), `ingest.py`
(JSON API + glabāšana), `queries.py` (lasīšana), `analyze.py` (anomālijas).
Pakotnes `__init__.py` re-eksportē publisko virsmu, tāpēc zemāk esošās
`from src.knab import ...` komandas paliek nemainīgas.

## Komandas

```bash
# Pilna atjaunināšana (~5 min); pēc tam `python -m src.render --only=finanses,partijas`
.venv/Scripts/python.exe -c "from src.knab import fetch_all; fetch_all()"

# Vaicājumu palīgi
.venv/Scripts/python.exe -c "from src.knab import get_party_summary; import json; print(json.dumps(get_party_summary(), indent=2, ensure_ascii=False))"
.venv/Scripts/python.exe -c "from src.knab import get_top_donors; import json; print(json.dumps(get_top_donors(10), indent=2, ensure_ascii=False))"
.venv/Scripts/python.exe -c "from src.knab import get_alerts; import json; print(json.dumps(get_alerts(severity='critical'), indent=2, ensure_ascii=False))"

# Tikai cross-reference pārbaudes (bez ielādes)
.venv/Scripts/python.exe -c "from src.knab.analyze import run_all_checks; run_all_checks()"
```

## Tabulas

| Tabula | Apraksts |
|--------|----------|
| `knab_donors` | Unikālas personas; saiti ar tracked_politicians (`link_donors_to_politicians()`) palaiž un pārbauda ar roku, jo tā skatās tikai vārdu |
| `knab_donations` | Visi individuālie maksājumi (62 821 rinda 25.12.2026.); atmaksas ir negatīvas |
| `knab_declarations` | Gada pārskati un vēlēšanu deklarācijas; labots pārskats ir jauna rinda, lasi ar `latest_declarations()` |
| `knab_alerts` | Konstatētas anomālijas |

## Kā notiek ielāde (kopš 2026-12-25)

- Ziedojumus vispirms lejupielādē visām izsekotajām partijām, tad aizstāj visu tabulu vienā transakcijā. Sapludināšanas vairs nav: tā pazaudēja 438 574 €.
- Ja partijai saņemts cits skaits, nekā sola API, ja id atkārtojas vai partijai pazuduši vairāk par 5 % ierakstu, ir `IncompleteSnapshotError` un DB paliek neskarta. Pazudusi partija parasti ir pārdēvēta: izlabo `TRACKED_PARTIES` un `PARTIES` (`src/render/finanses.py`).
- Pirms ielādes nokopē četras `knab_*` tabulas uz `data/backups/`; paraugs `data/rollback/2026-12/rollback_knab_refresh_2026-12-25.sql`.
- Lapa `finanses.html` nāk no šīm tabulām (`src/render/finanses.py`). Secinājumus par radniecību vai koordinētiem ziedojumiem tajā neraksti: KNAB tos nepierāda.

## Anomāliju tipi (tikai iekšēji, publiski nerāda)

| Tips | Apraksts |
|------|----------|
| `multi_party_donor` | Persona ziedo 2+ partijām |
| `family_cluster` | Viens uzvārds, viena partija, vairāki ziedotāji |
| `limit_violation` | Gada limits partijā pārsniegts |
| `declaration_mismatch` | KNAB ziedojumu summa vs deklarētie ienākumi >10% atšķirība |
