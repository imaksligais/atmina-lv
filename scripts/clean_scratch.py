#!/usr/bin/env python
"""Iknedēļas `.scratch` tīrīšana: veci vietnes priekšskatījumi un pilnas DB kopijas.

    .venv/Scripts/python.exe scripts/clean_scratch.py            # tikai parāda
    .venv/Scripts/python.exe scripts/clean_scratch.py --apply    # dzēš un ieraksta žurnālā

Dzēš tikai to, ko var uztaisīt no jauna (30.12.2026. tie bija 19,6 no 28 GB):

- vietnes priekšskatījumu: mapi ar `assets/` un .html, kurā VISI nosaukumi ir tādi
  paši kā `output/atmina` saknē. Svešs nosaukums (saglabāta avota lapa,
  ekrānuzņēmums) nozīmē, ka tas nav priekšskatījums;
- pilnu galvenās datubāzes kopiju, ja pēc tās ir taisīta ārējā kopija
  (`scripts/backup_db.py`). Līdz tam tā var būt vienīgais atgriešanās punkts.

Abi tikai tad, ja jaunākais fails ir vecāks par `--days` (7). Rutīnas `drafts` paliek,
saitēm neseko. Operatora pastāvīgā atļauja: 2026-12-31.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
import time
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import LV_TZ, get_db, log_action  # noqa: E402

SCRATCH = ROOT / ".scratch"
SITE = ROOT / "output" / "atmina"
KEEP = {"drafts"}
MIN_DB_BYTES = 500_000_000


def _entries(folder: Path) -> list[os.DirEntry]:
    with os.scandir(folder) as it:
        return [e for e in it if not e.is_symlink() and not e.is_junction()]


def _files(folder: Path) -> Iterator[os.stat_result]:
    stack = [folder]
    while stack:
        for e in _entries(stack.pop()):
            if e.is_dir():
                stack.append(Path(e.path))
            else:
                yield e.stat()


def _is_main_db(path: Path) -> bool:
    uri = Path(str(path).removeprefix("\\\\?\\")).as_uri() + "?mode=ro&immutable=1"
    try:
        con = sqlite3.connect(uri, uri=True)
        try:
            return con.execute("SELECT 1 FROM sqlite_master WHERE name='tracked_politicians'"
                               ).fetchone() is not None
        finally:
            con.close()
    except sqlite3.Error:
        return False


def find(scratch: Path, known: set[str]) -> tuple[list[Path], list[Path]]:
    """(vietnes priekšskatījumi, galvenās datubāzes pilnās kopijas)."""
    sites, copies, stack = [], [], [scratch]
    while stack:
        folder = stack.pop()
        entries = _entries(folder)
        names = {e.name for e in entries}
        if "assets" in names and names <= known and any(n.endswith(".html") for n in names):
            sites.append(folder)
            continue
        for e in entries:
            if e.is_dir():
                if not (folder == scratch and e.name in KEEP):
                    stack.append(Path(e.path))
            elif e.name.endswith(".db") and e.stat().st_size >= MIN_DB_BYTES and _is_main_db(Path(e.path)):
                copies.append(Path(e.path))
    return sorted(sites), sorted(copies)


def last_backup(db_path: str | None) -> float:
    db = get_db(db_path)
    try:
        row = db.execute("SELECT MAX(timestamp) FROM logs WHERE action='db_backup' "
                         "AND status='success'").fetchone()
    finally:
        db.close()
    return datetime.fromisoformat(row[0]).replace(tzinfo=LV_TZ).timestamp() if row[0] else 0.0


def delete(path: Path, scratch: Path) -> bool:
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        for p in (path, path.with_name(path.name + "-wal"), path.with_name(path.name + "-shm")):
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
    if path.exists():
        return False
    parent = path.parent
    while parent != scratch and not any(parent.iterdir()):
        parent.rmdir()
        parent = parent.parent
    return True


def main(argv: list[str] | None = None, *, db_path: str | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    ap.add_argument("--apply", action="store_true", help="dzēst (citādi tikai parāda)")
    ap.add_argument("--days", type=float, default=7, help="dzēst vecākus par tik dienām")
    args = ap.parse_args(argv)
    if not (SITE / "index.html").exists():
        print(f"Nav {SITE}: bez uzbūvētas vietnes priekšskatījumus nevar atpazīt.", file=sys.stderr)
        return 1
    # Windows: bez šī priedēkļa ceļš virs 260 zīmēm nav ne lasāms, ne dzēšams.
    scratch = Path("\\\\?\\" + str(SCRATCH)) if os.name == "nt" else SCRATCH
    sites, copies = find(scratch, {p.name for p in SITE.iterdir()})
    cutoff = time.time() - args.days * 86400
    backup = last_backup(db_path)

    plan, stays = [], []
    for path in sites + copies:
        stats = list(_files(path)) if path.is_dir() else [path.stat()]
        newest = max(s.st_mtime for s in stats)
        why = (f"jaunāks par {args.days:g} dienām" if newest > cutoff
               else "pēc tās nav ārējas kopijas" if path in copies and newest > backup else "")
        line = (f"{sum(s.st_size for s in stats) / 1e6:7.0f} MB  "
                f"{datetime.fromtimestamp(newest):%d.%m.%Y}  {path.relative_to(scratch)}")
        (stays if why else plan).append((path, sum(s.st_size for s in stats), line, why))

    freed, failed = 0, []
    for path, size, line, _ in plan:
        ok = not args.apply or delete(path, scratch)
        print(("dzēsts  " if args.apply else "dzēstu  ") + line if ok else "NEIZDEVĀS " + line)
        if ok:
            freed += size
        else:
            failed.append(str(path.relative_to(scratch)))
    for _, _, line, why in stays:
        print(f"paliek  {line} ({why})")
    print(f"Atrasti: priekšskatījumi {len(sites)}, datubāzes kopijas {len(copies)}. "
          f"{'Dzēsti' if args.apply else 'Dzēstu'} {len(plan) - len(failed)} ({freed / 1e9:.1f} GB), "
          f"paliek {len(stays)}, neizdevās {len(failed)}."
          + ("" if args.apply else " Nekas nav dzēsts; dzēš ar --apply."))
    if args.apply:
        log_action("scratch_cleanup", status="failure" if failed else "success", db_path=db_path,
                   details={"found": len(sites) + len(copies), "deleted": len(plan) - len(failed),
                            "freed_bytes": freed, "failed": failed})
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
