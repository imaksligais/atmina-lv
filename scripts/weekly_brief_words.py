#!/usr/bin/env python
"""Nedēļas pārskata garums pa daļām un tas, ko glabāšana nepasaka.

Garums: `src.weekly_page.length_report`. «AVOTS DIVREIZ» — saite vairākās
sadaļās; «SKAITLIS» — vērtība, ko `parse_visual_brief()` izmet.

    .venv/Scripts/python.exe scripts/weekly_brief_words.py --note 840
    .venv/Scripts/python.exe scripts/weekly_brief_words.py --file .scratch/draft.md

Rakstītājs un `@quality-reviewer` lieto šo pašu komandu. Tikai ziņo — izejas
kods ir 0 arī ārpus latiņas; rindas ārpus latiņas atzīmētas ar «!».
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.briefs import parse_visual_brief  # noqa: E402
from src.db import get_db  # noqa: E402
from src.weekly_page import length_report, parse_weekly_page, repeated_sources  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="Nedēļas pārskata garums (tikai ziņo).")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--note", type=int, help="context_notes.id (weekly_brief)")
    g.add_argument("--file", help="markdown fails")
    args = ap.parse_args(argv)

    if args.file:
        content = Path(args.file).read_text(encoding="utf-8")
    else:
        db = get_db()
        try:
            row = db.execute(
                "SELECT content FROM context_notes WHERE id = ? AND note_type = 'weekly_brief'",
                (args.note,),
            ).fetchone()
        finally:
            db.close()
        if row is None:
            print(f"Nav nedēļas pārskata ar id {args.note}.")
            return 2
        content = row[0]

    page = parse_weekly_page(content)
    if page is None:
        print("Vecās formas pārskats: garuma latiņu tam nav.")
        return 2
    visual = parse_visual_brief(content) or {}
    headline = visual.get("headline", "")
    for what, n, lo, hi in length_report(page, headline):
        print(f"{n:5d} {' ' if lo <= n <= hi else '!'} {what} (latiņa {lo}–{hi})")
    for problem in page.problems:
        print(f"FORMA: {problem}")
    for url, where in repeated_sources(page):
        print(f"AVOTS DIVREIZ: {url} — {', '.join(where)}")
    stat = re.search(r"^[ \t]*-[ \t]*\*\*Skaitlis:\*\*[ \t]*(.*?)[ \t]*$", content, re.M)
    if visual and stat and stat[1] not in ("", "-", "–", "—", "nav") and not visual["stat"]:
        print(f"SKAITLIS: «{stat[1]}» tekstā burtiski nav, tāpēc attēls to nesaņems")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
