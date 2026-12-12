"""Pretrunas #58 kopsavilkuma labojums (Butāns, Mičuda/Višvanata) — operatora «sakārto» 2026-11-30.

Kopsavilkums teica «22. oktobrī debatēs par Višvanatas pilsonības atcelšanu viņš … teica», bet
22.10. sēdes stenogrammā (doc 147027) šo vārdu nav: Butānam tur ir tikai viena runa (1531/Lp14).
Citāts ir īsts — LSM 22.10. (doc 139375, claim #747368) to citē kā «Butāns sacīja», bez «debatēs».
Pretruna paliek (balsojums «Par» 1586/Lp14 pret šo izteikumu); mainās tikai vieta. Otrs labojums:
«Tajā pašā sēdē … «Pret»» attiecas uz 15.10. (1587/Lp14), kā bija pirms QR labojuma 22.10.

    .venv/Scripts/python.exe scripts/fix_contradiction_58_summary_2026-11-30.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_contradiction_58_summary_2026-11-30.py --apply   # pēc rollback commita

Rollback: data/rollback_contradiction_58_summary_2026-11-30.sql.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

CID = 58
ROLLBACK = ROOT / "data/rollback_contradiction_58_summary_2026-11-30.sql"
EDITS = [
    ("22. oktobrī debatēs par Višvanatas pilsonības atcelšanu viņš Nacionālās apvienības vārdā teica:",
     "22. oktobrī, dienā, kad Saeima atcēla Višvanatas pilsonības likumu, viņš Nacionālās apvienības vārdā teica:"),
    ("[Konteksts: Tajā pašā sēdē par Višvanatas pilsonību",
     "[Konteksts: Tajā pašā 15. oktobra sēdē par Višvanatas pilsonību"),
]


def lit(v: str) -> str:
    return "'" + v.replace("'", "''") + "'"


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    row = db.execute("SELECT summary, confirmed, withdrawn_at FROM contradictions WHERE id=?", (CID,)).fetchone()
    if row is None or row["confirmed"] != 1 or row["withdrawn_at"]:
        sys.exit(f"STOP: #{CID} nav publicēta aktīva pretruna")
    old = row["summary"]
    new = old
    for a, b in EDITS:
        if new.count(a) != 1:
            sys.exit(f"STOP: fragments atrodams {new.count(a)} reizes, ne 1: {a[:60]}…")
        new = new.replace(a, b)
    print("JAUNAIS:", new)
    if not ROLLBACK.exists():
        ROLLBACK.write_text(
            "-- Rollback: scripts/fix_contradiction_58_summary_2026-11-30.py (apply 2026-11-30).\n"
            "-- Forward: UPDATE contradictions SET summary (#58: «debatēs» → «dienā, kad Saeima atcēla …»;\n"
            "--   «Tajā pašā sēdē» → «Tajā pašā 15. oktobra sēdē»).\n"
            f"BEGIN;\nUPDATE contradictions SET summary = {lit(old)} WHERE id = {CID};\nCOMMIT;\n",
            encoding="utf-8")
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip():
        sys.exit(f"STOP: {rel} nav commitā")
    with db:
        db.execute("UPDATE contradictions SET summary=? WHERE id=?", (new, CID))
    got = db.execute("SELECT summary FROM contradictions WHERE id=?", (CID,)).fetchone()[0]
    print("ierakstīts:", got == new)


if __name__ == "__main__":
    main("--apply" in sys.argv)
