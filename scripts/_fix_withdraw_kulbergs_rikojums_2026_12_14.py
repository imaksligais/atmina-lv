"""Atsauc #767571 (Kulbergs, «airBaltic» tematiskā komiteja) — rutīnas diena 2026-12-14.

Avots (doc 181465, diena.lv/LETA) saka tikai «liecina premjera rīkojums»; Kulbergs pats nerunā.
Pēc `.claude/references/claim-extractor/sloti.md` (operators 2026-11-03) paraksts zem rīkojuma nav
runas akts → nav pozīcija. Precedents #730299 glabāts 2026-10-05, pirms šī noteikuma.
Avota dokuments paliek (CLAUDE.md § Deleting a claim). Pretrunu atsauču un pārskata vēl nav.
Bez karoga: pārbauda + uzraksta rollback (komitē PIRMS apply). `--apply`: dzēš claim + vektoru.
Rollback: data/rollback_withdraw_kulbergs_rikojums_2026-12-14.sql (pēc tā reembed_claims.py 767571).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

CID = 767571
ROLLBACK = ROOT / "data/rollback_withdraw_kulbergs_rikojums_2026-12-14.sql"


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

    cols = [r[1] for r in db.execute("PRAGMA table_info(claims)")]
    row = db.execute(f"SELECT {','.join(cols)} FROM claims WHERE id=?", (CID,)).fetchone()
    refs = db.execute(
        "SELECT count(*) FROM contradictions WHERE claim_old_id=? OR claim_new_id=?", (CID, CID)
    ).fetchone()[0]
    nvec = db.execute("SELECT count(*) FROM claim_vectors WHERE claim_id=?", (CID,)).fetchone()[0]
    print(f"claim {'1' if row else '0'}/1, vektori {nvec}, pretrunu atsauces {refs}")
    if not row or refs:
        sys.exit("STOP: trūkst rindas vai ir pretrunu atsauces")

    if not apply:
        d = dict(zip(cols, row))
        ins_cols = [c for c in cols if c not in ("review_status", "review_status_at")]
        ROLLBACK.write_text(
            "\n".join([
                "-- Rollback: scripts/_fix_withdraw_kulbergs_rikojums_2026_12_14.py (apply 2026-12-14).",
                f"-- Forward: DELETE claim #{CID} (+ vektors) — premjera rīkojums bez paša vārdiem (sloti.md 2026-11-03).",
                f"-- Pēc šī: .venv/Scripts/python.exe scripts/reembed_claims.py {CID}",
                "BEGIN;",
                f"INSERT INTO claims ({', '.join(ins_cols)}) VALUES ({', '.join(lit(d[c]) for c in ins_cols)});",
                "COMMIT;",
            ]) + "\n",
            encoding="utf-8",
        )
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)} — komitē, tad --apply")
        return

    if not ROLLBACK.exists():
        sys.exit("STOP: nav rollback faila")
    with db:
        db.execute("DELETE FROM claim_vectors WHERE claim_id=?", (CID,))
        db.execute("DELETE FROM claims WHERE id=?", (CID,))
    left = db.execute("SELECT count(*) FROM claims WHERE id=?", (CID,)).fetchone()[0]
    print(f"dzēsts; atlikušas rindas ar id {CID}: {left}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
