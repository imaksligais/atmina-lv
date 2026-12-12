"""Vienreizēja migrācija 2026-11-27: Jekaterina Dorošķeviča (pid 217) → Jekaterina Drelinga (pid 87).

Viena persona, uzvārda maiņa 2023. g. (pierādījumi `docs/audits/2026-11-27-drelinga/`:
Saeimas 2023. g. rudens sesijas apmeklējumā Drelingai statuss visās 21 sēdē no 04.09.;
lv.wikipedia «dzimusi Dorošķeviča»). DB: 0 kopīgu balsojumu, 0 kolīziju uz
(opponent_id, source_url, topic). Operatora «jā» 2026-11-27 (arī `name_forms`).

Pārvieto uz 87: saeima_individual_votes, claims (tikai saeima_vote), saeima_question_politicians,
saeima_debate_speeches; 87 `name_forms` += 217 formas; 217 rindu dzēš (citādi
`src.saeima.votes._build_name_index` kanonisko vārdu «Jekaterina Dorošķeviča» piesaistītu 217).

Soļi (CLAUDE.md escalation 8 — rollback commit PIRMS apply):
    .venv/Scripts/python.exe scripts/_merge_doroskevica_into_drelinga_2026-11-27.py --write-rollback
    git add + commit data/rollback_merge_doroskevica_drelinga_2026-11-27.sql
    .venv/Scripts/python.exe scripts/_merge_doroskevica_into_drelinga_2026-11-27.py --apply
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from src.db import get_db  # noqa: E402

OLD, NEW = 217, 87
ROLLBACK = REPO_ROOT / "data" / "rollback_merge_doroskevica_drelinga_2026-11-27.sql"
MOVES = [  # (tabula, kolonna)
    ("saeima_individual_votes", "politician_id"),
    ("claims", "opponent_id"),
    ("saeima_question_politicians", "politician_id"),
    ("saeima_debate_speeches", "politician_id"),
]
EXPECTED = {"saeima_individual_votes": 1481, "claims": 1356,
            "saeima_question_politicians": 5, "saeima_debate_speeches": 6}


def _ids(db, table, col, pid):
    return [r[0] for r in db.execute(f"SELECT id FROM {table} WHERE {col}=? ORDER BY id", (pid,))]


def _check_state(db):
    names = dict(db.execute("SELECT id, name FROM tracked_politicians WHERE id IN (?, ?)", (OLD, NEW)))
    if names != {OLD: "Jekaterina Dorošķeviča", NEW: "Jekaterina Drelinga"}:
        raise SystemExit(f"ATTEIKTS: negaidīts stāvoklis tracked_politicians: {names}")
    for t, c in MOVES:
        n = len(_ids(db, t, c, OLD))
        if n != EXPECTED[t]:
            raise SystemExit(f"ATTEIKTS: {t}.{c}={OLD} ir {n}, gaidīts {EXPECTED[t]}")
    bad = db.execute("SELECT COUNT(*) FROM claims WHERE opponent_id=? AND claim_type!='saeima_vote'",
                     (OLD,)).fetchone()[0]
    coll = db.execute(
        "SELECT COUNT(*) FROM claims a JOIN claims b ON a.source_url=b.source_url AND a.topic=b.topic "
        "WHERE a.opponent_id=? AND b.opponent_id=?", (OLD, NEW)).fetchone()[0]
    shared = db.execute(
        "SELECT COUNT(*) FROM saeima_individual_votes a JOIN saeima_individual_votes b USING(vote_id) "
        "WHERE a.politician_id=? AND b.politician_id=?", (OLD, NEW)).fetchone()[0]
    if bad or coll or shared:
        raise SystemExit(f"ATTEIKTS: ne-vote claims {bad}, kolīzijas {coll}, kopīgi balsojumi {shared}")


def write_rollback(db):
    _check_state(db)
    cols = [c[1] for c in db.execute("PRAGMA table_info(tracked_politicians)")]
    quoted = db.execute(
        "SELECT " + ", ".join(f"quote({c})" for c in cols) + " FROM tracked_politicians WHERE id=?",
        (OLD,)).fetchone()
    old_forms = db.execute("SELECT quote(name_forms) FROM tracked_politicians WHERE id=?", (NEW,)).fetchone()[0]
    lines = [
        "-- Rollback: 2026-11-27 apvienošana Dorošķeviča (pid 217) → Drelinga (pid 87).",
        "-- Uz priekšu: scripts/_merge_doroskevica_into_drelinga_2026-11-27.py --apply (apply 2026-11-27).",
        "-- Atjauno 217 rindu, atgriež tieši pārvietotās rindas uz 217 un 87 name_forms.",
        "PRAGMA foreign_keys = ON;",
        "BEGIN;",
        f"INSERT INTO tracked_politicians ({', '.join(cols)}) VALUES ({', '.join(quoted)});",
        f"UPDATE tracked_politicians SET name_forms = {old_forms} WHERE id = {NEW};",
    ]
    for t, c in MOVES:
        ids = _ids(db, t, c, OLD)
        for i in range(0, len(ids), 500):
            chunk = ",".join(map(str, ids[i:i + 500]))
            lines.append(f"UPDATE {t} SET {c} = {OLD} WHERE {c} = {NEW} AND id IN ({chunk});")
    lines.append("COMMIT;")
    ROLLBACK.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[rollback] {ROLLBACK.relative_to(REPO_ROOT)} — {len(lines)} rindas")


def apply(db):
    rel = ROLLBACK.relative_to(REPO_ROOT).as_posix()
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO_ROOT,
                             capture_output=True).returncode == 0
    dirty = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO_ROOT).returncode != 0
    if not tracked or dirty:
        raise SystemExit(f"ATTEIKTS: {rel} nav komitēts (escalation 8)")
    _check_state(db)
    before_new = {t: len(_ids(db, t, c, NEW)) for t, c in MOVES}
    old_forms = json.loads(db.execute("SELECT name_forms FROM tracked_politicians WHERE id=?", (OLD,)).fetchone()[0])
    new_forms = json.loads(db.execute("SELECT name_forms FROM tracked_politicians WHERE id=?", (NEW,)).fetchone()[0])
    merged = new_forms + [f for f in old_forms if f not in new_forms]
    try:
        db.execute("BEGIN")
        for t, c in MOVES:
            db.execute(f"UPDATE {t} SET {c}=? WHERE {c}=?", (NEW, OLD))
        db.execute("UPDATE tracked_politicians SET name_forms=? WHERE id=?",
                   (json.dumps(merged, ensure_ascii=False), NEW))
        db.execute("DELETE FROM tracked_politicians WHERE id=?", (OLD,))
        for t, c in MOVES:
            got_old, got_new = len(_ids(db, t, c, OLD)), len(_ids(db, t, c, NEW))
            if got_old or got_new != before_new[t] + EXPECTED[t]:
                raise RuntimeError(f"{t}: 217={got_old}, 87={got_new} (gaidīts {before_new[t] + EXPECTED[t]})")
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    for t, c in MOVES:
        print(f"[ok] {t}: {before_new[t]} → {before_new[t] + EXPECTED[t]} (pid {NEW})")
    print(f"[ok] name_forms pid {NEW}: {len(new_forms)} → {len(merged)}; pid {OLD} dzēsts")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write-rollback", action="store_true")
    g.add_argument("--apply", action="store_true")
    p.add_argument("--db", help="DB ceļš (izmēģinājums uz kopijas); noklusējums — produkcija")
    args = p.parse_args(argv)
    db = get_db(args.db)
    db.isolation_level = None
    write_rollback(db) if args.write_rollback else apply(db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
