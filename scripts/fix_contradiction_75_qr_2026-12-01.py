"""Pretrunas #75 kopsavilkuma § H labojumi (@quality-reviewer 2026-12-01, 3 FIX): garais «Pret» teikums
sadalīts (Stepaņenko Nr. 1 un Nr. 4 atsevišķi), konteksta kastīte sākas ar lielo burtu un bez «tas»,
frakcijas teikums sadalīts. Fakti nemainās; pirmie 50 vārdi (pārskata izvilkums) nemainās.
Teksts: `.scratch/qr-2026-11-30-r5/draft_75_qr5.json` (check_contradiction --draft: 0 kļūdu).

    .venv/Scripts/python.exe scripts/fix_contradiction_75_qr_2026-12-01.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_contradiction_75_qr_2026-12-01.py --apply   # pēc rollback commita
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402
from src.models import Contradiction  # noqa: E402

CID = 75
DRAFT = ROOT / ".scratch/qr-2026-11-30-r5/draft_75_qr5.json"
ROLLBACK = ROOT / "data/rollback_contradiction_75_qr_2026-12-01.sql"


def lit(v: str) -> str:
    return "'" + v.replace("'", "''") + "'"


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    d = json.loads(DRAFT.read_text(encoding="utf-8"))
    r = db.execute("SELECT * FROM contradictions WHERE id=?", (CID,)).fetchone()
    if (d["claim_old_id"], d["claim_new_id"], d["headline"]) != (r["claim_old_id"], r["claim_new_id"], r["headline"]):
        sys.exit("STOP: melnraksts maina ne tikai kopsavilkumu")
    if d["summary"].split()[:50] != r["summary"].split()[:50]:
        sys.exit("STOP: mainās pārskata izvilkums (pirmie 50 vārdi)")
    Contradiction(opponent_id=r["opponent_id"], claim_old_id=r["claim_old_id"], claim_new_id=r["claim_new_id"],
                  topic=r["topic"], summary=d["summary"], severity=r["severity"], salience=r["salience"],
                  headline=r["headline"])
    if not ROLLBACK.exists():
        ROLLBACK.write_text(
            "-- Rollback: scripts/fix_contradiction_75_qr_2026-12-01.py (apply 2026-12-01).\n"
            "-- Forward: UPDATE contradictions SET summary (#75, QR § H 3 labojumi).\n"
            f"BEGIN;\nUPDATE contradictions SET summary = {lit(r['summary'])} WHERE id = {CID};\nCOMMIT;\n",
            encoding="utf-8")
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip():
        sys.exit(f"STOP: {rel} nav commitā")
    with db:
        db.execute("UPDATE contradictions SET summary=? WHERE id=?", (d["summary"], CID))
    print("ierakstīts:", db.execute("SELECT summary FROM contradictions WHERE id=?", (CID,)).fetchone()[0] == d["summary"])


if __name__ == "__main__":
    main("--apply" in sys.argv)
