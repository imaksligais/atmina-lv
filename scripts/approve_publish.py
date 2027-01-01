#!/usr/bin/env python
"""Operatora eksplicītā publicēšanas atļauja vienam pārskatam (T15 atlikums).

Kāpēc šis eksistē. `deploy.sh` preflight sauc `check_output.py
--publish-gate-only`, un tā v1 patiesības avots bija `brief_images.approved=1`
— t.i. attēla apstiprinājums. Attēls pierāda TIKAI to, ka hero ir izvēlēts;
korektūra, quality-reviewer un CLAUDE.md § „Publish pause" atļauja tur nav.
Melnraksts ar apstiprinātu attēlu vārtus izietu. Šis CLI ieraksta to trūkstošo
faktu — un ir vienīgais `publish_approvals` rakstītājs.

Atslēga = blog lapas slugs, ne `context_notes.id`:
    dienas pārskats   2026-08-18
    nedēļas pārskats  nedela-2026-08-10
    analīze (Atradumi) analizes/vad-2026   (2026-10-19; lapa analizes/<slug>.html)
Tāpēc atļauja pārdzīvo brief pārģenerēšanu ar jaunu id (UPSERT vai
delete+insert) — tieši tā, kā to prasa BACKLOG § Deploy publish-gate. Satura
maiņu tā NEpārdzīvo.

Atļauja attiecas uz saturu: pēc jebkura labojuma palaid vēlreiz (2026-11-03,
audits A1). Rindā tiek ierakstīts satura SHA-256 (`src.briefs.
publish_approval_hash`), un deploy preflight (`check_output.py
--publish-gate-only`) atsaka, ja saturs pēc apstiprināšanas ir mainījies.
Atslēgai bez satura (nav pārskata ar šo slugu, nav content/analizes/<slug>.md)
apstiprinājums netiek ierakstīts. Pārskatam kopš 2026-12-28 klāt ir arī attēla
faila SHA-256: vispirms apstiprina attēlu, tad pārskatu.

Lietošana:
    .venv/Scripts/python.exe scripts/approve_publish.py 2026-08-18
    .venv/Scripts/python.exe scripts/approve_publish.py nedela-2026-08-10
    .venv/Scripts/python.exe scripts/approve_publish.py analizes/vad-2026
    .venv/Scripts/python.exe scripts/approve_publish.py 2026-08-18 --revoke
    .venv/Scripts/python.exe scripts/approve_publish.py --list

Teksta labojums vecā pārskatā, kura tabulu skaiti nesakrīt jau kopš uzrakstīšanas
(82 no 265 dienas pārskatiem, 2026-12-30): PIRMS labojuma saglabā apstiprināto
tekstu failā un pēc labojuma palaid ar `--pirms FAILS`. Nesakritība ir tikai
brīdinājums, ja fails ir tieši apstiprinātais teksts (hešs) un abi skaiti nav
mainījušies.

Izejas kods: 0 = izdarīts, 1 = nekas netika ierakstīts/atsaukts.
"""

from __future__ import annotations

import argparse
import hashlib
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.briefs import (  # noqa: E402
    PUBLISH_KEY_RE,
    bloc_table_position_sum,
    brief_subject_date,
    count_brief_position_rows,
    publish_approval_hash,
)
from src.db import DB_PATH, now_lv  # noqa: E402


def _connect(db_path: str | None) -> sqlite3.Connection:
    db = sqlite3.connect(db_path or DB_PATH)
    db.row_factory = sqlite3.Row
    # Vārti nedrīkst „iziet" tāpēc, ka tabulas nav — tā ir nemigrēta DB.
    exists = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='publish_approvals'"
    ).fetchone()
    if not exists:
        db.close()
        raise SystemExit(
            "publish_approvals tabulas nav — palaid init_db() vai "
            "data/rollback/2026-08/fix_publish_approvals_backfill_2026-08-18.sql"
        )
    return db


def _valid(key: str) -> bool:
    if PUBLISH_KEY_RE.match(key):
        return True
    print(
        f"nederīga atslēga: {key!r} — gaidīts 'YYYY-MM-DD', 'nedela-YYYY-MM-DD' "
        "(blog lapas slugs bez .html) vai 'analizes/<slug>'",
        file=sys.stderr,
    )
    return False


def _position_count_mismatch(db: sqlite3.Connection, key: str) -> tuple[int, int] | None:
    """(tēmu tabulu rindas, bloku tabulas summa), ja dienas pārskatā tās atšķiras.

    2026-10-07: brief-writer ar roku izņem rindas no tēmu tabulām; ja bloku
    tabulu neizlabo, lapa rāda divus skaitļus (#672: 47 rindas, bloki 48). None = sakrīt, nav ko salīdzināt (0 rindu vai nav
    bloku tabulas — vecs pārskats) vai šim slugam nav dienas pārskata.
    """
    if key.startswith(("nedela-", "analizes/")):
        return None  # tikai dienas pārskatam ir bloku tabula
    for r in db.execute(
        "SELECT topic, content, created_at FROM context_notes"
        " WHERE note_type = 'daily_brief' ORDER BY created_at DESC"
    ):
        if brief_subject_date(r["topic"], r["content"], r["created_at"]) != key:
            continue
        rows = count_brief_position_rows(r["content"])
        bloc = bloc_table_position_sum(r["content"])
        if rows and bloc is not None and rows != bloc:
            return rows, bloc
        return None  # DESC — pirmā atbilstošā rinda ir jaunākā
    return None


def _gap_was_approved(db: sqlite3.Connection, key: str, mismatch: tuple[int, int],
                      previous: Path | None) -> bool:
    """Vai `previous` ir tieši iepriekš apstiprinātais teksts ar to pašu tabulu nesakritību."""
    row = db.execute("SELECT content_sha256 FROM publish_approvals WHERE subject_key = ?", (key,)).fetchone()
    if previous is None or row is None or not row[0]:
        return False
    text = previous.read_bytes().decode("utf-8").replace("\r\n", "\n")
    return (hashlib.sha256(text.encode("utf-8")).hexdigest() == row[0].partition("+")[0]
            and (count_brief_position_rows(text), bloc_table_position_sum(text)) == mismatch)


def _weekly_object_problems(db: sqlite3.Connection, key: str) -> list[str]:
    """Nedēļas pārskata objekti, ko lapa nevar parādīt (piem., pēc glabāšanas atsaukta pretruna)."""
    if not key.startswith("nedela-"):
        return []
    from src.render.weekly_brief import weekly_object_problems

    for r in db.execute("SELECT topic, content, created_at FROM context_notes"
                        " WHERE note_type = 'weekly_brief' ORDER BY created_at DESC"):
        if brief_subject_date(r["topic"], r["content"], r["created_at"]) == key.removeprefix("nedela-"):
            return weekly_object_problems(db, r["content"])  # DESC — pirmā atbilstošā ir jaunākā
    return []


def approve(key: str, db_path: str | None = None, content_dir: Path | None = None,
            previous: Path | None = None) -> int:
    if not _valid(key):
        return 1
    db = _connect(db_path)
    mismatch = _position_count_mismatch(db, key)
    if mismatch and _gap_was_approved(db, key, mismatch, previous):
        print(f"BRĪDINĀJUMS: {key} — tēmu tabulās {mismatch[0]} pozīcijas, bloku tabulā {mismatch[1]}; "
              "tā bija jau apstiprinātajā tekstā.", file=sys.stderr)
    elif mismatch:
        db.close()
        print(
            f"NEAPSTIPRINĀTS: {key} — tēmu tabulās {mismatch[0]} pozīcijas, "
            f"bloku tabulā {mismatch[1]}. Labo bloku tabulu vai tēmu tabulas "
            "pirms apstiprināšanas.",
            file=sys.stderr,
        )
        return 1
    if problems := _weekly_object_problems(db, key):
        db.close()
        print(f"NEAPSTIPRINĀTS: {key} — {'; '.join(problems)}", file=sys.stderr)
        return 1
    digest = publish_approval_hash(db, key, content_dir=content_dir)
    if digest is None:
        db.close()
        print(
            f"NEAPSTIPRINĀTS: {key} — nav satura, ko apstiprināt "
            "(nav pārskata ar šo slugu vai content/analizes/<slug>.md).",
            file=sys.stderr,
        )
        return 1
    ts = now_lv()
    db.execute(
        "INSERT INTO publish_approvals (subject_key, approved_at, content_sha256)"
        " VALUES (?, ?, ?)"
        " ON CONFLICT(subject_key) DO UPDATE SET approved_at = excluded.approved_at,"
        " content_sha256 = excluded.content_sha256",
        (key, ts, digest),
    )
    db.commit()
    db.close()
    print(f"apstiprināts publicēšanai: {key} ({ts}, saturs {digest[:12]})")
    if digest.endswith("+nav"):
        print(f"UZMANĪBU: {key} nav apstiprināta attēla vai tā faila; pēc attēla "
              "apstiprināšanas palaid šo vēlreiz, citādi deploy atteiks.", file=sys.stderr)
    return 0


def revoke(key: str, db_path: str | None = None) -> int:
    if not _valid(key):
        return 1
    db = _connect(db_path)
    cur = db.execute("DELETE FROM publish_approvals WHERE subject_key = ?", (key,))
    db.commit()
    n = cur.rowcount
    db.close()
    # Klusa veiksme ir defektu klase: „atsaukts", kad nekas netika atsaukts,
    # ir tieši tas signāls, kas liktu operatoram pārstāt skatīties.
    if n == 0:
        print(f"nav ko atsaukt: {key} nav publish_approvals", file=sys.stderr)
        return 1
    print(f"atsaukts: {key}")
    return 0


def list_recent(limit: int = 10, db_path: str | None = None) -> int:
    db = _connect(db_path)
    total = db.execute("SELECT COUNT(*) FROM publish_approvals").fetchone()[0]
    rows = db.execute(
        "SELECT subject_key, approved_at FROM publish_approvals"
        " ORDER BY approved_at DESC, subject_key DESC LIMIT ?",
        (limit,),
    ).fetchall()
    db.close()
    for r in rows:
        print(f"  {r['subject_key']:<34} {r['approved_at']}")
    print(f"publish_approvals: {total} apstiprinājumi kopā, rādīti {len(rows)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("key", nargs="?",
                    help="YYYY-MM-DD, nedela-YYYY-MM-DD vai analizes/<slug>")
    ap.add_argument("--revoke", action="store_true", help="atsaukt apstiprinājumu")
    ap.add_argument("--list", action="store_true", help="pēdējie 10 apstiprinājumi")
    ap.add_argument("--pirms", type=Path, metavar="FAILS",
                    help="iepriekš apstiprinātais teksts (vecs pārskats ar tabulu nesakritību)")
    args = ap.parse_args()

    if args.list:
        return list_recent()
    if not args.key:
        ap.print_help()
        return 1
    return revoke(args.key) if args.revoke else approve(args.key, previous=args.pirms)


if __name__ == "__main__":
    sys.exit(main())
