#!/usr/bin/env python
"""Mēneša kārtošana: iepriekšējo mēnešu SQL pāri no `data/` uz `data/rollback/<GGGG-MM>/`.

    .venv/Scripts/python.exe scripts/rotate_migrations.py            # tikai parāda
    .venv/Scripts/python.exe scripts/rotate_migrations.py --apply    # git mv un saites dzīvajos failos

Pārvieto izsekotus `.sql`, `.sql.gz`, `.ids` un `.py` failus, kas stāv tieši `data/`. Mēnesis ir
jaunākais datums nosaukumā, bez datuma — pirmais commit. Šī mēneša faili un `.ids` bez datuma paliek.
Pārraksta ceļu kodā, testos, promptos un dzīvajos dokumentos, arī pēc agrāka pārtraukta skrējiena; citus
pārvietoto failu pieminējumus izdrukā. Vēstures pierakstos (CHANGELOG, auditi, arhīvs) paliek vecais, jo
failu atrod pēc nosaukuma: `git ls-files "*<nosaukums>*"`.
Commit taisa pats pēc pārbaudes. `data/rollback/` uz publisko spoguli neiet.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.audit_dp_readds import first_commits  # noqa: E402
from src.db import now_lv  # noqa: E402

SUFFIXES = (".sql", ".sql.gz", ".ids", ".py")
_MONTH = re.compile(r"(20\d\d)[-_]?(0[1-9]|1[0-2])(?!\d\d\d)")
# Dzīvie faili, kuros ceļam jābūt patiesam.
LIVE = ("src", "tests", ":(glob)scripts/*.py", ":(glob)scripts/*.sh", ".claude", "wiki/operations", "backlog",
        ":(glob)*.md", ":(glob)docs/HANDOFF-*.md", ":(glob)docs/plans/*.md", "docs/funding/repo-sync.md")
_REF = re.compile(r"data/(\{[a-z_,]+\})?([\w.\-]*\w)")
_CODE = re.compile(r"""(["'])data\1(\s*/\s*)\1([\w.\-]+)\1""")  # ROOT / "data" / "rollback_x.sql"


def month_of(name: str) -> str | None:
    """«rollback_x_2022_2026-09-02.sql» → «2026-09»; bez datuma → None."""
    found = _MONTH.findall(name)
    return "-".join(found[-1]) if found else None


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")


def plan(names: list[str], current: str, first: dict[str, str]) -> dict[str, str]:
    """Nosaukums → mēneša mape. `first`: nosaukums → pirmā commit laiks."""
    moves = {}
    for name in names:
        if not name.endswith(SUFFIXES):
            continue
        month = month_of(name)
        if month is None and name.endswith(".ids"):
            continue  # pastāvīgs saraksts, piem., vector_control_positions.ids
        month = month or first.get(name, "")[:7]
        if month and month < current:
            moves[name] = month
    return moves


def relink(text: str, moves: dict[str, str]) -> str:
    """`data/<fails>` → `data/rollback/<mēnesis>/<fails>`, arī pārim `data/{fix,rollback}_x.sql`
    un kodā saliktam ceļam `"data" / "<fails>"`."""
    def code(m: re.Match) -> str:
        q, sep, name = m.groups()
        if name not in moves:
            return m[0]
        return f"{q}data{q} / {q}rollback{q} / {q}{moves[name]}{q}{sep}{q}{name}{q}"

    def sub(m: re.Match) -> str:
        braces, rest = m.groups()
        names = [p + rest for p in braces[1:-1].split(",")] if braces else [rest]
        months = {moves.get(n) for n in names}
        if len(months) != 1 or None in months:
            return m[0]
        return f"data/rollback/{months.pop()}/{braces or ''}{rest}"
    return _CODE.sub(code, _REF.sub(sub, text))


def loose_mentions(text: str, moves: dict[str, str]) -> list[str]:
    """Rindas, kur pārvietots fails nosaukts bez jaunā ceļa: tās jāizlasa cilvēkam."""
    return [f"{i}: {line.strip()[:150]}" for i, line in enumerate(text.splitlines(), 1)
            if any(n in moves and f"{moves[n]}/{n}" not in line for n in re.findall(r"[\w.\-]*\w", line))]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)

    tracked = git("ls-files", "-z", "--", "data").split("\0")
    names = [p[len("data/"):] for p in tracked if p.count("/") == 1]
    moves = plan(names, now_lv()[:7], first_commits(ROOT / "data"))
    for month, n in sorted(Counter(moves.values()).items()):
        print(f"data/rollback/{month}/: {n}")
    print(f"Pārvietojami {len(moves)} no {len(names)} failiem `data/` mapē.")
    blocked = [f"data/{n}: nav uz diska" for n in moves if not (ROOT / "data" / n).is_file()]
    blocked += [f"data/rollback/{m}/{n}: jau ir" for n, m in moves.items()
                if (ROOT / "data" / "rollback" / m / n).exists()]
    if blocked:
        print("APTURĒTS, nekas nav mainīts:", *blocked, sep="\n  ")
        return 1

    # Arī agrāk pārvietotie: ja iepriekšējais skrējiens pārtrūka pēc `git mv`, saites salabo šis.
    placed = {p.rsplit("/", 1)[1]: p.split("/")[2] for p in tracked if p.startswith("data/rollback/") and p.count("/") == 3}
    links, loose = placed | moves, []
    edits = {}
    for rel in git("ls-files", "-z", "--", *LIVE).split("\0"):
        if not rel or not (ROOT / rel).is_file():
            continue
        raw = (ROOT / rel).read_bytes()
        try:
            text = relink(raw.decode("utf-8"), links)
        except UnicodeDecodeError:
            continue
        if (new := text.encode("utf-8")) != raw:
            edits[rel] = new
        loose += [f"{rel}:{line}" for line in loose_mentions(text, moves)]
    print(f"Saites jāpārraksta {len(edits)} failos:", *sorted(edits), sep="\n  ")
    if loose:
        print(f"Pieminēti bez ceļa {len(loose)} vietās, izlasi, vai kods tos neatver:", *loose, sep="\n  ")
    if not a.apply:
        print("Izmēģinājums, nekas nav mainīts.")
        return 0

    for month in sorted(set(moves.values())):
        target = ROOT / "data" / "rollback" / month
        target.mkdir(parents=True, exist_ok=True)
        batch = [f"data/{n}" for n, m in moves.items() if m == month]
        for i in range(0, len(batch), 100):  # Windows komandrindas garums
            git("mv", "--", *batch[i:i + 100], target.relative_to(ROOT).as_posix())
    for rel, new in edits.items():
        (ROOT / rel).write_bytes(new)
    print(f"GATAVS {datetime.now():%H:%M}: pārvietoti {len(moves)}, pārrakstīti {len(edits)}. Pārbaudi un commito.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
