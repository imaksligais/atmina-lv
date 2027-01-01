"""Piesaista likumprojektus likumu lapām (`saeima_bills.base_law_slug`), piem., pēc jaunas lapas.

Skata tikai projektus bez saites; saiti dod `_resolve_base_law_slug` pēc virsraksta.

    .venv/Scripts/python.exe scripts/backfill_base_law_slug.py --rollback data/rollback_<x>.sql          # plāns
    .venv/Scripts/python.exe scripts/backfill_base_law_slug.py --rollback data/rollback_<x>.sql --apply  # raksta

`--apply` prasa, lai atgriešanas fails jau ir (gitā) un sakrīt ar plānu.
"""

import argparse
import logging
import sys
from pathlib import Path

# Permit running as script: ensure parent dir on sys.path
_PARENT = Path(__file__).resolve().parent.parent
if str(_PARENT) not in sys.path:
    sys.path.insert(0, str(_PARENT))

from src.db import get_db
from src.saeima import _resolve_base_law_slug, load_laws_index

logger = logging.getLogger(__name__)


def plan_links(db, laws_index: dict[str, str]) -> tuple[list[tuple[int, str, str, str]], int]:
    """→ ([(id, numurs, virsraksts, likuma lapa)], cik projektu bez likuma lapas)."""
    rows = db.execute("SELECT id, document_nr, title FROM saeima_bills WHERE base_law_slug IS NULL ORDER BY id").fetchall()
    links = [(r[0], r[1], r[2], slug) for r in rows if (slug := _resolve_base_law_slug(r[2], laws_index))]
    return links, len(rows) - len(links)


def backfill_base_law_slug(
    db_path: str = "data/atmina.db",
    wiki_dir: Path | None = None,
) -> dict:
    """Retroactively populate saeima_bills.base_law_slug.

    Returns {'matched': N, 'unmatched': M, 'coverage_pct': P}.
    - matched/unmatched: this-run counts (bills WHERE base_law_slug IS NULL).
    - coverage_pct: population-level (all bills), stable across idempotent re-runs.
    """
    if wiki_dir is None:
        wiki_dir = _PARENT / "wiki"

    laws_index = load_laws_index(wiki_dir)
    if not laws_index:
        logger.warning("laws_index is empty — wiki/laws/ missing or has no .md files. Aborting.")
        return {"matched": 0, "unmatched": 0, "coverage_pct": 0.0}

    logger.info("Loaded %d laws from index", len(laws_index))

    db = get_db(db_path)
    links, unmatched = plan_links(db, laws_index)
    matched = len(links)
    db.executemany("UPDATE saeima_bills SET base_law_slug=? WHERE id=?", [(slug, i) for i, _, _, slug in links])
    db.commit()

    # Compute GLOBAL coverage for warning (not per-run)
    total_bills = db.execute("SELECT COUNT(*) FROM saeima_bills").fetchone()[0]
    populated = db.execute(
        "SELECT COUNT(*) FROM saeima_bills WHERE base_law_slug IS NOT NULL"
    ).fetchone()[0]
    db.close()

    global_coverage_pct = (populated / total_bills * 100) if total_bills else 0.0
    result = {
        "matched": matched,
        "unmatched": unmatched,
        "coverage_pct": global_coverage_pct,
    }

    logger.info("backfill_base_law_slug: %s", result)
    if global_coverage_pct < 30 and total_bills > 0:
        logger.warning(
            "Low global coverage (%.1f%%); apsver Phase 1.5 manuālo pārklasifikāciju",
            global_coverage_pct,
        )

    return result


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Backfill saeima_bills.base_law_slug")
    parser.add_argument("--db", default="data/atmina.db", help="Path to SQLite DB")
    parser.add_argument("--rollback", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(args.db)
    links, unmatched = plan_links(db, load_laws_index(_PARENT / "wiki"))
    db.close()
    sql = "\n".join(["-- Atgriež scripts/backfill_base_law_slug.py: likumprojektu saites uz likumu lapām.", "BEGIN;",
                     *(f"UPDATE saeima_bills SET base_law_slug=NULL WHERE id={i}; -- {nr} {slug}" for i, nr, _, slug in links),
                     "COMMIT;", ""])
    if not args.apply:
        for _, nr, title, slug in links:
            print(f"{nr}\t{slug}\t{title}")
        args.rollback.write_text(sql, encoding="utf-8", newline="\n")
        print(f"plāns: {len(links)} saites, {unmatched} bez likuma lapas; DB nav rakstīts nekas. Atgriešana: {args.rollback}")
        return 0
    if not args.rollback.exists() or args.rollback.read_text(encoding="utf-8").replace("\r\n", "\n") != sql:
        print("STOP: atgriešanas faila nav vai tas neatbilst plānam", file=sys.stderr)
        return 2
    result = backfill_base_law_slug(args.db)
    print(
        f"Matched: {result['matched']}, Unmatched: {result['unmatched']}, "
        f"Coverage: {result['coverage_pct']:.1f}%"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
