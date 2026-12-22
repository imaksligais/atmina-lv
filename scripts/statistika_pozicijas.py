"""Statistikas lapu bloka «Ko saka politiķi» pārskatīšana.

Bez argumentiem — izdrukā nepārskatītos kandidātus (datubāzi tikai lasa).
Kritērijs: ``src/csp/positions.py``.

    .venv/Scripts/python.exe scripts/statistika_pozicijas.py
    .venv/Scripts/python.exe scripts/statistika_pozicijas.py --apply .scratch/lemumi.yaml

Lēmumu fails — ``tabula: {pozīcijas id: [jā vai nē, hešs no saraksta, iemesls]}``:

    NVA011m:
      756208: [jā, "1a2b3c4d", "vērtē bezdarba līmeni"]
      767049: [nē, "5e6f7a8b", "bezdarbs tikai pieminēts"]

Hešs apliecina, ka izvērtēts tieši šis teksts. ``--apply`` pieņem tikai
kandidātus; ja kaut viens ieraksts neder, neieraksta neko.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.csp import positions  # noqa: E402
from src.csp.tables import DASHBOARD_ORDER, TABLES  # noqa: E402
from src.db import get_db, today_lv  # noqa: E402
from src.render.positions import _fetch_claims  # noqa: E402

HEADER = (
    "# Bloks «Ko saka politiķi» statistikas lapās: pārskatītie kandidāti.\n"
    "# Raksta scripts/statistika_pozicijas.py; kritērijs — src/csp/positions.py.\n"
)
ANSWERS = {"jā": True, "nē": False}


class _UniqueKeyLoader(yaml.SafeLoader):
    """PyYAML no divām vienādām atslēgām klusi patur pēdējo."""

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=True) for k, _ in node.value]
        if doubles := {k for k in keys if keys.count(k) > 1}:
            raise ValueError(f"lēmumu failā atkārtojas: {', '.join(map(str, sorted(doubles)))}")
        return super().construct_mapping(node, deep)


def _read_decisions(path: Path, by_table: dict[str, dict[int, dict]]) -> tuple[dict, list[str]]:
    """Lēmumi kā {tabula: {id: ieraksts}} un visas kļūdas."""
    out: dict[str, dict[int, dict]] = {}
    try:
        raw = yaml.load(path.read_text(encoding="utf-8"), _UniqueKeyLoader) or {}
    except ValueError as e:
        return {}, [str(e)]
    errors = []
    for table, rows in raw.items():
        for claim_id, decision in (rows or {}).items():
            claim = by_table.get(table, {}).get(claim_id)
            if claim is None:
                errors.append(f"{table} {claim_id}: nav kandidātu sarakstā")
            elif not (isinstance(decision, list) and len(decision) == 3
                      and decision[0] in ANSWERS and str(decision[2]).strip()):
                errors.append(f"{table} {claim_id}: vajag [jā vai nē, hešs, iemesls]")
            elif decision[1] != positions.stance_hash(claim["stance"]):
                errors.append(f"{table} {claim_id}: hešs nesakrīt — teksts mainīts pēc izvērtēšanas")
            else:
                out.setdefault(table, {})[claim_id] = {
                    "rada": ANSWERS[decision[0]],
                    "hash": decision[1],
                    "iemesls": str(decision[2]).strip(),
                }
    return out, errors


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(ROOT / "data" / "atmina.db"))
    ap.add_argument("--apply", type=Path, help="YAML fails ar lēmumiem")
    args = ap.parse_args(argv)
    if not Path(args.db).exists():
        ap.error(f"datubāzes nav: {args.db}")

    db = get_db(args.db)
    claims = _fetch_claims(db)
    db.close()
    today = today_lv()
    verdicts = positions.load_verdicts()

    if args.apply:
        by_table = {t: {c["id"]: c for c in positions.candidates(claims, t, today)} for t in TABLES}
        decisions, errors = _read_decisions(args.apply, by_table)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            print(f"Nekas nav ierakstīts. Kļūdu skaits: {len(errors)}", file=sys.stderr)
            return 1
        for table, rows in decisions.items():
            old = verdicts.setdefault(table, {})
            for claim_id, row in rows.items():
                if claim_id in old and old[claim_id]["rada"] != row["rada"]:
                    print(f"Mainīts lēmums: {table} {claim_id}, rāda {old[claim_id]['rada']} → {row['rada']}")
            old.update(rows)
        positions.VERDICTS_PATH.write_text(
            HEADER + yaml.safe_dump(verdicts, allow_unicode=True, sort_keys=True, width=1000),
            encoding="utf-8", newline="\n")
        print(f"Ierakstīto lēmumu skaits: {sum(map(len, decisions.values()))}")

    waiting = 0
    for table in DASHBOARD_ORDER:
        total = len(positions.candidates(claims, table, today))
        shown, pending = positions.select(claims, table, today, verdicts)
        waiting += len(pending)
        print(f"{table} {TABLES[table]['label']}: kandidāti {total}, lapā {len(shown)}, "
              f"nepārskatīti {len(pending)}")
        for c in pending:
            print(f"  {c['id']} {positions.stance_hash(c['stance'])} · {c['date_iso']} · {c['politician_name']} "
                  f"({c['party'] or 'bez partijas'}) · {c['stance']}")
    print(f"Kopā nepārskatīti: {waiting}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
