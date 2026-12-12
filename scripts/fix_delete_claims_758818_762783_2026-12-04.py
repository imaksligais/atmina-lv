"""Dzēš pozīcijas #758818 (Stendzenieks) un #762783 (Jurēvics) — operatora lēmums 2026-12-04.

#758818: dalīts Madrides video ar ironisku parakstu («ievelkošs», «Refjudžīs welkam»); paša
nostājas gandrīz nav, video saturs dokumentā nav redzams, confidence 0.45 — marķieri nevar
noņemt bez pierādījuma. Tvīts (doc 174332) paliek profila X cilnē.
#762783: La.lv 03.12. atstāsts; citāts vārds vārdā ir Jurēvica 23.11. tvīts (#756080) —
dublikāts ar aplamu stated_at. Zaudējums: La.lv atstāstītais «valdība budžetu šogad pieņemt
neplāno». Publicētā 03.12. pārskata rinda paliek kā vēsture. Dokumenti paliek.

    .venv/Scripts/python.exe scripts/fix_delete_claims_758818_762783_2026-12-04.py           # dry-run
    .venv/Scripts/python.exe scripts/fix_delete_claims_758818_762783_2026-12-04.py --apply

Rollback: data/rollback_delete_claims_758818_762783_2026-12-04.sql (pēc tam re-embed:
scripts/reembed_claims.py 758818 762783).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

CLAIMS = {758818: 60, 762783: 14}  # claim_id -> opponent_id
ROLLBACK = ROOT / "data/rollback_delete_claims_758818_762783_2026-12-04.sql"


def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def main(apply: bool) -> None:
    db = get_db(None)
    import sqlite_vec
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)
    cols = [r[1] for r in db.execute("PRAGMA table_info(claims)")
            if r[1] not in ("review_status", "review_status_at")]
    lines = ["-- Rollback: scripts/fix_delete_claims_758818_762783_2026-12-04.py (apply 2026-12-04).",
             "-- Forward: DELETE claims #758818 (Stendzenieks, bez nostājas), #762783 (Jurēvics, dublikāts #756080).",
             "-- Pēc tam: .venv/Scripts/python.exe scripts/reembed_claims.py 758818 762783",
             "BEGIN;"]
    for cid, pid in CLAIMS.items():
        cl = db.execute("SELECT * FROM claims WHERE id=?", (cid,)).fetchone()
        if cl is None or cl["opponent_id"] != pid:
            sys.exit(f"STOP: #{cid} nav atrasts vai opponent_id != {pid}")
        refs = db.execute("SELECT id FROM contradictions WHERE claim_old_id=? OR claim_new_id=?",
                          (cid, cid)).fetchall()
        if refs:
            sys.exit(f"STOP: uz #{cid} atsaucas pretrunas {[r[0] for r in refs]}")
        print(f"claim #{cid} dzēst: {cl['stance'][:80]}…")
        lines.append(f"INSERT INTO claims ({', '.join(cols)}) VALUES ({', '.join(lit(cl[c]) for c in cols)});")
    lines.append("COMMIT;")
    ROLLBACK.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    with db:
        for cid in CLAIMS:
            db.execute("DELETE FROM claim_vectors WHERE claim_id = ?", (cid,))
            db.execute("DELETE FROM claims WHERE id = ?", (cid,))
    q = f"SELECT COUNT(*) FROM claims WHERE id IN ({', '.join(map(str, CLAIMS))})"
    print(f"dzēstas {len(CLAIMS)}; atlikušas rindas: {db.execute(q).fetchone()[0]}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
