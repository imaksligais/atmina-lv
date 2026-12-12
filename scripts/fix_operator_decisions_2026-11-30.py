"""Operatora deleģētie lēmumi 2026-11-30 (HANDOFF-2026-11-29 § Gaida operatoru).

1. Dzēš Liepnieka pozīciju #758258 (KNAB «īstais cilvēks», doc 171206). Tvīts citē KNAB
   aizsargājošo paziņojumu pirms TV3 «Nekā personīga» sižeta par kandidātu Jāni Rozi
   (docs 171080, 171084, 171113); teikumu var lasīt gan burtiski (atbalsts Rozem), gan
   ironiski (pretējā nozīme). Nostājas virziens nav nosakāms — glabātā burtiskā stance
   varētu apgriezt viņa domu. Tas pats pamats, kāpēc 170409 atstāts bez pozīcijas.
   Dokuments 171206 paliek (X apakšcilnē rādās paša tvīts).
2. `stated_at` 15 X pozīcijām (#11388 klase, backlog/dati-db.md) → tvīta publicēšanas
   diena LV laikā, 00:00:00 (tā pati forma, ko lieto 598/602 X pozīcijas kopš 20.11.).
   Pirms: ielādes diena vai ielādes laiks, 2–30 dienas pēc tvīta. Pretrunu atsauču 0.

    .venv/Scripts/python.exe scripts/fix_operator_decisions_2026-11-30.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_operator_decisions_2026-11-30.py --apply

Rollback: data/rollback_operator_decisions_2026-11-30.sql (pēc tam re-embed:
scripts/reembed_claims.py 758258).
"""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

DELETE_ID = 758258
DELETE_PID = 61
DATE_IDS = [11307, 11381, 11382, 11383, 11384, 11388, 11391, 11406, 11407,
            14327, 14345, 14363, 527707, 527708, 527709]
ROLLBACK = ROOT / "data/rollback_operator_decisions_2026-11-30.sql"
RIGA = ZoneInfo("Europe/Riga")


def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def lv_midnight(published_at: str) -> str:
    dt = datetime.fromisoformat(published_at)
    if dt.tzinfo is None:
        sys.exit(f"STOP: published_at bez laika joslas: {published_at}")
    return dt.astimezone(RIGA).strftime("%Y-%m-%d 00:00:00")


def main(apply: bool) -> None:
    db = get_db(None)
    import sqlite_vec
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)

    cl = db.execute("SELECT * FROM claims WHERE id=?", (DELETE_ID,)).fetchone()
    if cl is None or cl["opponent_id"] != DELETE_PID or cl["document_id"] != 171206:
        sys.exit(f"STOP: #{DELETE_ID} nav atrasts vai nav Liepnieka (pid 61, doc 171206)")
    ids = [DELETE_ID, *DATE_IDS]
    q = ",".join("?" * len(ids))
    refs = db.execute(f"SELECT id FROM contradictions WHERE claim_old_id IN ({q}) OR claim_new_id IN ({q})",
                      (*ids, *ids)).fetchall()
    if refs:
        sys.exit(f"STOP: pretrunas atsaucas uz labojamām rindām: {[r[0] for r in refs]}")

    changes = []
    for cid in DATE_IDS:
        r = db.execute(
            """SELECT c.id, c.stated_at, c.claim_type, d.platform, d.published_at
               FROM claims c JOIN documents d ON d.id = c.document_id WHERE c.id = ?""", (cid,)).fetchone()
        if r is None or r["platform"] != "twitter" or r["claim_type"] != "position" or not r["published_at"]:
            sys.exit(f"STOP: #{cid} nav X position ar published_at")
        new = lv_midnight(r["published_at"])
        lag = (datetime.fromisoformat(r["stated_at"][:10]) - datetime.fromisoformat(new[:10])).days
        if lag < 2:
            sys.exit(f"STOP: #{cid} nobīde {lag} d. (<2) — rinda neatbilst klasei")
        changes.append((cid, r["stated_at"], new, lag))
        print(f"#{cid}: {r['stated_at']} → {new} (−{lag} d.)")
    print(f"stated_at maiņas: {len(changes)}/{len(DATE_IDS)}")
    print(f"dzēst #{DELETE_ID}: {cl['stance'][:90]}…")

    cols = [r[1] for r in db.execute("PRAGMA table_info(claims)")
            if r[1] not in ("review_status", "review_status_at")]
    ROLLBACK.write_text("\n".join([
        "-- Rollback: scripts/fix_operator_decisions_2026-11-30.py (apply 2026-11-30).",
        f"-- Forward: DELETE claim #{DELETE_ID} (Liepnieks, ironija nenosakāma);",
        f"--   stated_at → tvīta LV diena {len(changes)} X pozīcijām (#11388 klase).",
        f"-- Pēc tam: .venv/Scripts/python.exe scripts/reembed_claims.py {DELETE_ID}",
        "BEGIN;",
        f"INSERT INTO claims ({', '.join(cols)}) VALUES ({', '.join(lit(cl[c]) for c in cols)});",
        *[f"UPDATE claims SET stated_at={lit(old)} WHERE id={cid};" for cid, old, _new, _lag in changes],
        "COMMIT;",
    ]) + "\n", encoding="utf-8")
    print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return

    with db:
        db.execute("DELETE FROM claim_vectors WHERE claim_id = ?", (DELETE_ID,))
        db.execute("DELETE FROM claims WHERE id = ?", (DELETE_ID,))
        for cid, _old, new, _lag in changes:
            db.execute("UPDATE claims SET stated_at = ? WHERE id = ?", (new, cid))
    left = db.execute("SELECT COUNT(*) FROM claims WHERE id=?", (DELETE_ID,)).fetchone()[0]
    done = db.execute(f"SELECT COUNT(*) FROM claims WHERE id IN ({','.join('?' * len(changes))}) "
                      "AND stated_at LIKE '% 00:00:00'", [c[0] for c in changes]).fetchone()[0]
    print(f"atlikušas rindas ar id {DELETE_ID}: {left}; stated_at nomainīti {done}/{len(changes)}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
