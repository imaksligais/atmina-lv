"""NEEDS_REVIEW triāža 27.11. (operators: «izskati šaubīgās pozīcijas»).

- Dzēš #758073 (Stendzenieks): sarkasms par nenosauktu privātpersonu bez nosaukta politikas
  viedokļa — `.claude/agents/claim-extractor.md` § 1 «retorisks jautājums vai sarkasms bez nosaukta
  viedokļa» = nav pozīcija. Tvīts (doc 169586) paliek viņa X cilnē.
- Dzēš #758139 (LVM slots): runā valdes priekšsēdētājs Jansons ekspertu diskusijā par valsts
  kapitālsabiedrībām kopumā (LETA: «secināja eksperti») — `sloti.md` § Iestāde pret amatpersonu:
  eksperta balss iestādes slotā = tukšs. Precedents 729998 (Jansons par paša LVM) paliek.
- #758104 (Ceriņš) confidence 0.45 → 0.55: konteksts tagad pierādīts (pavediens ar @IngussT par
  protestiem pie Brīvības pieminekļa, tvīts 2126227815117000839); 0.5–0.6 josla «no konteksta».

    .venv/Scripts/python.exe scripts/fix_nr_triage_2026-11-27.py           # dry-run + rollback fails
    .venv/Scripts/python.exe scripts/fix_nr_triage_2026-11-27.py --apply

Rollback: data/rollback_nr_triage_2026-11-27.sql (pēc tam re-embed: scripts/reembed_claims.py 758073 758139).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

DELETE = {758073: 60, 758139: 225}
CONF = (758104, 203, 0.45, 0.55)
ROLLBACK = ROOT / "data/rollback_nr_triage_2026-11-27.sql"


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
    lines = ["-- Rollback: scripts/fix_nr_triage_2026-11-27.py (apply 2026-11-27).",
             "-- Forward: DELETE claims #758073, #758139; #758104 confidence 0.45 → 0.55.",
             "-- Pēc tam: .venv/Scripts/python.exe scripts/reembed_claims.py 758073 758139",
             "BEGIN;"]
    for cid, pid in DELETE.items():
        cl = db.execute("SELECT * FROM claims WHERE id=?", (cid,)).fetchone()
        if cl is None or cl["opponent_id"] != pid:
            sys.exit(f"STOP: #{cid} nav atrasts vai cits opponent_id")
        refs = db.execute("SELECT id FROM contradictions WHERE claim_old_id=? OR claim_new_id=?",
                          (cid, cid)).fetchall()
        if refs:
            sys.exit(f"STOP: uz #{cid} atsaucas pretrunas {[r[0] for r in refs]}")
        print(f"claim #{cid} dzēst: {cl['stance'][:80]}…")
        lines.append(f"INSERT INTO claims ({', '.join(cols)}) VALUES ({', '.join(lit(cl[c]) for c in cols)});")
    cid, pid, old, new = CONF
    row = db.execute("SELECT opponent_id, confidence FROM claims WHERE id=?", (cid,)).fetchone()
    if row is None or row["opponent_id"] != pid or abs(row["confidence"] - old) > 1e-9:
        sys.exit(f"STOP: #{cid} stāvoklis nav gaidītais: {tuple(row) if row else None}")
    print(f"claim #{cid} confidence {old} → {new}")
    lines.append(f"UPDATE claims SET confidence = {old} WHERE id = {cid};")
    lines.append("COMMIT;")
    ROLLBACK.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    with db:
        for cid_d in DELETE:
            db.execute("DELETE FROM claim_vectors WHERE claim_id = ?", (cid_d,))
            db.execute("DELETE FROM claims WHERE id = ?", (cid_d,))
        db.execute("UPDATE claims SET confidence = ? WHERE id = ?", (new, cid))
    left = db.execute("SELECT COUNT(*) FROM claims WHERE id IN (758073, 758139)").fetchone()[0]
    conf = db.execute("SELECT confidence FROM claims WHERE id = ?", (cid,)).fetchone()[0]
    print(f"atlikušas dzēšamās rindas: {left}; #{cid} confidence = {conf}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
