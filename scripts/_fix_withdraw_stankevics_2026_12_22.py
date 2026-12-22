"""Atsauc #767298 (Stankevics, retvīts no @LLatviesiem par Krievijas maigo varu), 2026-12-22.

Tekstu publicējis kampaņas konts, Stankevics to tikai retvītojis; no teksta nevar noteikt, ka tie ir viņa vārdi
(video saturs nav pārbaudīts). Operators 2026-12-22: «Dzēst pozīciju». Avota tvīts (doc 179963) paliek profila
X cilnē (CLAUDE.md § Deleting a claim).
Bez karoga: pārbauda + uzraksta rollback (komitē PIRMS apply). `--apply`: dzēš claim + vektoru.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

CID = 767298
ROLLBACK = ROOT / "data/rollback_withdraw_stankevics_2026-12-22.sql"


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
                "-- Rollback: scripts/_fix_withdraw_stankevics_2026_12_22.py (apply 2026-12-22).",
                f"-- Forward: DELETE claim #{CID} (+ vektors) — kampaņas konta teksts, nav pierādīts, ka runā Stankevics.",
                f"-- Pēc šī: .venv/Scripts/python.exe scripts/reembed_claims.py {CID}",
                "BEGIN;",
                f"INSERT INTO claims ({', '.join(ins_cols)}) VALUES ({', '.join(lit(d[c]) for c in ins_cols)});",
                "COMMIT;",
            ]) + "\n",
            encoding="utf-8", newline="\n",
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
