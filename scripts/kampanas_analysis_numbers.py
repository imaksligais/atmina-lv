"""Skaitļi rakstam content/analizes/kampanas-izdevumi-2026.md: KNAB deklarācijas × CVK rezultāti.

Tikai lasa: `knab_declarations` (2026. gada Saeimas vēlēšanu deklarācijas, jaunākais
iesniegums katram sarakstam) un `data/cvk_sv2026_rezultati.yaml` (oficiālie rezultāti).
Partijas labo deklarācijas, tāpēc pēc katras KNAB ielādes palaid vēlreiz.
Palaišana: .venv/Scripts/python.exe scripts/kampanas_analysis_numbers.py [--csv FAILS]
Publicējot: --csv assets/sources/kampanas-izdevumi-2026/kampanas-2026.csv (līdz tam failu assets/ neliec).
"""
import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.knab.queries import latest_declarations  # noqa: E402
from src.render.finanses import _campaign, _party  # noqa: E402

CVK = ROOT / "data" / "cvk_sv2026_rezultati.yaml"
OTHER = {
    "pasts": "2. Pasta", "reklāmas sagatavošana": "3. Visu veidu", "plānošana": "4. Vēlēšanu",
    "algas": "5. Vēlēšanu", "īre": "6. Kustamas", "iespieddarbi": "7. Laikrakstu",
    "labdarība, pabalsti, dāvinājumi": "8. Labdarības", "citi": "9. Citu",
}


def load(db_path: Path = ROOT / "data" / "atmina.db") -> tuple[list[dict], dict]:
    db = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    decls = {_party(d["party"]).name: d
             for d in latest_declarations(db, "Vēlēšanu deklarācija", 2026).values()}
    cvk = yaml.safe_load(CVK.read_text(encoding="utf-8"))
    rows = []
    for item in cvk["lists"]:
        party = _party(item["cvk_name"])
        decl = decls.pop(party.name)
        camp = _campaign(decl)
        raw = json.loads(decl["raw_data"])
        rows.append({
            "name": party.name, "short": party.short, "votes": item["votes"], "percent": item["percent"],
            "seats": item["seats"], **camp, "per_vote": camp["expenses"] / item["votes"],
            "capped": next(v for k, v in raw.items() if k.startswith("Priekšvēlēšanu izdevumu apmērs")),
            "other": {n: next((v for k, v in raw.items() if k.startswith(p)), 0) for n, p in OTHER.items()},
        })
        parts = camp["ads"] + sum(rows[-1]["other"].values())
        assert abs(parts - camp["expenses"]) < 1, (party.name, parts, camp["expenses"])
    assert not decls and len(rows) == 14, decls
    return sorted(rows, key=lambda r: -r["per_vote"]), cvk


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    channels = sorted({name for r in rows for name, _ in r["channels"]})
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["saraksts", "izdevumi_eur", "balsis", "balsis_proc", "vietas", "eur_uz_balsi",
                      "kampanas_ienemumi_eur", "ierobezotie_izdevumi_eur", *(f"reklāma: {c}" for c in channels),
                      *OTHER, "deklaracija_iesniegta", "deklaracija"])
        for r in rows:
            ads = dict(r["channels"])
            out.writerow([r["name"], round(r["expenses"], 2), r["votes"], r["percent"], r["seats"],
                          round(r["per_vote"], 2), round(r["income"], 2), round(r["capped"], 2),
                          *(round(ads.get(c, 0), 2) for c in channels),
                          *(round(r["other"][n], 2) for n in OTHER), r["date"], r["url"]])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path)
    args = ap.parse_args()
    rows, cvk = load()
    if args.csv:
        write_csv(rows, args.csv)
    total, votes = sum(r["expenses"] for r in rows), sum(r["votes"] for r in rows)
    print(f"saraksti {len(rows)} | izdevumi {total:,.2f} | balsis {votes} (CVK zīmes {cvk['valid_marks']})"
          f" | vidēji {total / votes:.2f} €/balsi | ieņēmumi {sum(r['income'] for r in rows):,.2f}")
    for r in rows:
        seat = f"{r['expenses'] / r['seats']:,.0f} €/vieta" if r["seats"] else "–"
        print(f"{r['name'][:38]:38} {r['expenses']:>12,.2f} {r['votes']:>7} {r['percent']:>6} % {r['seats']:>3}"
              f" {r['per_vote']:>6.2f} €/balsi {seat:>16} | ierobežotie {r['capped']:>10,.0f} | {r['date']}")
    out = [r for r in rows if not r["seats"]]
    print("neiekļuva:", len(out), f"{sum(r['expenses'] for r in out):,.2f} €")
    sums: dict[str, float] = {}
    for r in rows:
        for name, v in [*r["channels"], *r["other"].items()]:
            sums[name] = sums.get(name, 0) + v
    for name, v in sorted(sums.items(), key=lambda x: -x[1]):
        top = max(rows, key=lambda r: dict([*r["channels"], *r["other"].items()]).get(name, 0))
        print(f"  {name:34} {v:>12,.2f} {v / total * 100:5.1f} % | visvairāk {top['short']}"
              f" {dict([*top['channels'], *top['other'].items()])[name]:,.2f}")
    print("vides reklāma lielākais kanāls:", [r["short"] for r in rows if r["channels"][0][0].startswith("telpās")])


if __name__ == "__main__":
    main()
