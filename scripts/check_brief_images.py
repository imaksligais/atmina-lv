"""Pārskata attēla varianti: vai visi četri ir deploy kokā un (ar `--live`) vai dzīvā vietne tos atdod.

`src/graphics/cli.py` variantu ģenerēšanas kļūmi apzināti norij, tāpēc šis ir vienīgais nesējs
(quality-bars § Dienas pārskats). Bez `--live` — pēc rendera, pirms deploy; ar `--live` — pēc deploy.
Pamata PNG dzīvo `output/images/briefs`; deploy kokā renders kopē tikai variantus.

Usage:
  .venv/Scripts/python.exe scripts/check_brief_images.py                     # šodienas rutīnas diena
  .venv/Scripts/python.exe scripts/check_brief_images.py --day 2026-12-21 --live
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.briefs import current_routine_day  # noqa: E402
from src.db import get_db  # noqa: E402
from src.image_variants import VARIANTS, variant_filename  # noqa: E402

TREE = Path("output/atmina/images/briefs")


def approved_images(db, day: str) -> list[str]:
    """Dienas apstiprināto attēlu PNG vārdi; neapstiprinātos renders kokā neliek."""
    return [Path(r[0]).name for r in db.execute(
        "SELECT image_path FROM brief_images WHERE approved = 1 ORDER BY id") if Path(r[0]).name.startswith(day)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--day", help="rutīnas diena YYYY-MM-DD (noklusējums: šodienas)")
    ap.add_argument("--live", action="store_true", help="pārbaudīt arī https://atmina.lv")
    ap.add_argument("--base", default="https://atmina.lv")
    a = ap.parse_args(argv)
    day = a.day or current_routine_day()
    db = get_db()
    images = approved_images(db, day)
    db.close()
    names = [variant_filename(n, v) for n in images for v in VARIANTS]
    if not names:
        print(f"KĻŪDA: dienai {day} nav apstiprināta attēla — nav ko pārbaudīt")
        return 1
    missing = [n for n in names if not (TREE / n).exists()]
    print(f"kokā: pārbaudīti {len(names)} varianti ({len(images)} attēls), trūkst {len(missing)}")
    for n in missing:
        print(f"  trūkst {n} — vispirms approve_publish.py, tad renderē blog,dashboard; ar roku nekopē")
    bad = []
    if a.live:
        import httpx
        with httpx.Client(timeout=30) as client:
            for n in names:
                try:
                    code = client.head(f"{a.base}/images/briefs/{n}").status_code
                except httpx.HTTPError as e:
                    code = type(e).__name__
                if code != 200:
                    bad.append(f"{code} {n}")
        print(f"dzīvajā: pārbaudīti {len(names)} URL, 200: {len(names) - len(bad)}, cits: {len(bad)}")
        for b in bad:
            print(f"  {b}")
    return 1 if missing or bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
