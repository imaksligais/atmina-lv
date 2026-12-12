#!/usr/bin/env python
"""Skaitļi atradumam `content/analizes/mediju-atbalsta-fonds-2026.md`.

Lasa `docs/audits/2026-12-02-maf/ligumi-2023-2026.csv` (SIF noslēgto līgumu
saraksti, izveidoti ar `fetch_sif_lists.py`) un izdrukā katru rakstā lietoto
skaitli ar tā logu. Summas ir līgumcenas pie VADOŠĀ īstenotāja; partneru daļas
sarakstos nav.

    .venv/Scripts/python.exe scripts/maf_analysis_numbers.py
"""
import csv
import re
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "docs/audits/2026-12-02-maf/ligumi-2023-2026.csv"

# Mežala 17.06.2026. ieraksta rindas → kā tās atrodam sarakstā.
MEZALS = [
    ("IR", "apmēram 140 000", "ist", "CITS MEDIJS"),
    ("TVNet", "apmēram 264 000", "ist", "TVNET GRUPA"),
    ("Rīgas Viļņi", "apmēram 175 000", "ist", "IZDEVNIECĪBA RĪGAS VIĻŅI"),
    ("Delfi", "apmēram 164 000", "ist", "DELFI"),
    ("Radio SWH", "apmēram 163 000", "ist", "RADIO SWH"),
    ("Santa", "apmēram 92 000", "ist", "ŽURNĀLS SANTA"),
    ("«Komediantu ekspedīcija»", "100 000", "proj", "KOMEDIANTU EKSPEDĪCIJA"),
    ("«Nekā personīga»", "gandrīz 100 000", "proj", "NEKĀ PERSONĪGA"),
    ("Lilita", "vairāk nekā 75 000", "ist", "ŽURNĀLU IZDEVNIECĪBA LILITA"),
]


def norm(s: str) -> str:
    s = re.sub(r"^\s*Sabiedrība ar ierobežotu atbildību", "SIA", s)
    s = re.sub(r"^\s*Akciju sabiedrība", "AS", s)
    s = re.sub(r"[“”„\"'«»]", "", s)
    return re.sub(r"\s+", " ", s).strip().upper()


def eur(x: Decimal) -> str:
    q = f"{x:,.2f}".replace(",", " ").replace(".", ",")
    return q + " €"


def main() -> int:
    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    for r in rows:
        r["sum"] = Decimal(r["liguma_summa_eur"])
        r["ent"] = norm(r["istenotajs"])
        r["prj"] = norm(r["projekts"])
    print(f"Līgumi kopā: {len(rows)} (saucējs: 8 saraksti, 2 programmas × 2023–2026)")

    print("\n## Gadi (abas programmas)")
    for y in ("2023", "2024", "2025", "2026"):
        ys = [r for r in rows if r["gads"] == y]
        nac = sum(r["sum"] for r in ys if r["programma"] == "nacionalie")
        reg = sum(r["sum"] for r in ys if r["programma"] == "regionalie")
        print(f"{y}: {len(ys)} līgumi, {eur(nac + reg)} (nacionālie {eur(nac)}, reģionālie {eur(reg)})")
    old = [r for r in rows if r["gads"] != "2026"]
    print(f"2023–2025: {len(old)} līgumi, {eur(sum(r['sum'] for r in old))}")

    print("\n## Mežals 17.06.2026. pret 2026. gada līgumiem")
    r26 = [r for r in rows if r["gads"] == "2026"]
    for label, said, kind, key in MEZALS:
        hit = [r for r in r26 if key in (r["ent"] if kind == "ist" else r["prj"])]
        nac = [r for r in hit if r["programma"] == "nacionalie"]
        print(f"{label} ({said}): nacionālajā {len(nac)} līg. {eur(sum(r['sum'] for r in nac))}; "
              f"abās {len(hit)} līg. {eur(sum(r['sum'] for r in hit))}")
        for r in hit:
            print(f"    {r['projekta_id']} | {r['istenotajs']} | {r['projekts'][:60]} | {eur(r['sum'])}")
        prev = {y: len([r for r in rows if r["gads"] == y and key in (r["ent"] if kind == "ist" else r["prj"])])
                for y in ("2023", "2024", "2025")}
        print(f"    līgumu skaits iepriekš (vadošais īstenotājs / projekts): {prev}")
    named = [r for r in r26 if any(k in (r["ent"] if kd == "ist" else r["prj"]) for _, _, kd, k in MEZALS)]
    print(f"Nosauktie kopā 2026: {len(named)} līg. {eur(sum(r['sum'] for r in named))} "
          f"no {eur(sum(r['sum'] for r in r26))}")

    print("\n## TV24 projekti (nosaukumā «TV24» vai «TV 24»)")
    tv = [r for r in rows if re.search(r"\bTV ?24\b", r["prj"])]
    for r in tv:
        print(f"  {r['gads']} {r['projekta_id']} | {r['istenotajs']} | {r['projekts']} | {eur(r['sum'])}")
    print(f"TV24 kopā: {len(tv)} līg. {eur(sum(r['sum'] for r in tv))}")
    for y in ("2023", "2024", "2025", "2026"):
        print(f"  {y}: {eur(sum(r['sum'] for r in tv if r['gads'] == y))}")
    tvl = [r for r in rows if "TV LATVIJA" in r["ent"]]
    print(f"AS «TV Latvija» visi līgumi: {len(tvl)}, {eur(sum(r['sum'] for r in tvl))}")

    print("\n## Rēzeknes Panorāma")
    rp = [r for r in rows if "PANORĀM" in r["ent"] or "PANORĀM" in norm(r["partneri"])]
    for r in rp:
        print(f"  {r['gads']} {r['projekta_id']} | {r['projekts'][:70]} | {eur(r['sum'])}")
    print(f"Kopā: {len(rp)} līg. {eur(sum(r['sum'] for r in rp))}")

    print("\n## Lielākie vadošie īstenotāji 2023–2026")
    agg = defaultdict(lambda: [0, Decimal(0)])
    for r in rows:
        agg[r["ent"]][0] += 1
        agg[r["ent"]][1] += r["sum"]
    total = sum(r["sum"] for r in rows)
    top = sorted(agg.items(), key=lambda kv: -kv[1][1])
    print(f"Vadošo īstenotāju skaits: {len(agg)}")
    for k, (n, s) in top[:12]:
        print(f"  {eur(s)} ({n}) {k}")
    t10 = sum(s for _, (_, s) in top[:10])
    print(f"10 lielākie: {eur(t10)} = {t10 / total * 100:.1f} %")
    return 0


if __name__ == "__main__":
    sys.exit(main())
