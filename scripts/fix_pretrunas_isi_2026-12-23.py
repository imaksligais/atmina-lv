"""Desmit garāko publicēto pretrunu kopsavilkumi īsi (griesti: quality-bars.md § Pretruna, operators 2026-12-10).

  python scripts/fix_pretrunas_isi_2026-12-23.py            # uzraksta rollback, neko nemaina
  python scripts/fix_pretrunas_isi_2026-12-23.py --apply    # prasa commitētu rollback

Teksti: .scratch/pretrunas-isi-2026-12-23/draft_<id>.json; labojumi pēc orķestratora lasījuma — EDITS.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.contradiction_check import extra_sources_for, problems_for  # noqa: E402
from src.db import get_db  # noqa: E402
from src.models import Contradiction  # noqa: E402

DRAFTS = ROOT / ".scratch/pretrunas-isi-2026-12-23"
ROLLBACK = ROOT / "data/rollback_pretrunas_isi_2026-12-23.sql"
IDS = [33, 37, 54, 56, 59, 60, 63, 64, 65, 70]
EDITS = {
    37: [("Saeimas Tautsaimniecības komisija 2026. gada martā skatīja priekšlikumu likumā noteikt",
          "Saeimas izmeklēšanas komisija rosināja likumā noteikt"),
         ("18. martā opozīcijas", "2026. gada 18. martā opozīcijas"),
         ("gan lēmumu pieņemšanā. [", "gan lēmumu pieņemšanā kā JV. [")],
    56: [("ne galīgo redakciju.", "ne galīgo redakciju. 29. oktobrī viņa balsoja «Par» arī galīgajā lasījumā.")],
    65: [(", nevis mazāku summu", "")],
}


def lit(s):
    return "'" + s.replace("'", "''") + "'"


def main(apply):
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db()
    plan = []
    for cid in IDS:
        new = json.loads((DRAFTS / f"draft_{cid}.json").read_text(encoding="utf-8"))["summary"]
        for a, b in EDITS.get(cid, []):
            assert new.count(a) == 1, (cid, a)
            new = new.replace(a, b)
        r = db.execute("SELECT * FROM contradictions WHERE id=?", (cid,)).fetchone()
        assert r["confirmed"] == 1
        Contradiction(opponent_id=r["opponent_id"], claim_old_id=r["claim_old_id"], claim_new_id=r["claim_new_id"],
                      topic=r["topic"], summary=new, severity=r["severity"], salience=r["salience"], headline=r["headline"])
        errors = [str(p) for p in problems_for(db, r["opponent_id"], r["claim_old_id"], r["claim_new_id"], new,
                                               r["headline"], extra_sources_for(db, cid)) if str(p).startswith("KĻŪDA")]
        assert not errors, (cid, errors)
        main_text, _, ctx = new.partition("[Konteksts:")
        print(cid, "kopsavilkums", len(main_text.split()), "| konteksts", len(ctx.split()))
        plan.append((cid, r["summary"], new))
    text = "\n".join(["-- ROLLBACK: scripts/fix_pretrunas_isi_2026-12-23.py (10 publicēto pretrunu kopsavilkumi īsi)", "BEGIN;",
                      *[f"UPDATE contradictions SET summary = {lit(old)} WHERE id = {cid};" for cid, old, _ in plan], "COMMIT;", ""])
    if not apply:
        ROLLBACK.write_text(text, encoding="utf-8", newline="\n")
        print("rollback uzrakstīts:", len(plan))
        return
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT, capture_output=True,
                          text=True).stdout.strip() or ROLLBACK.read_text(encoding="utf-8") != text:
        sys.exit(f"STOP: {rel} nav commitā vai neatbilst DB")
    with db:
        n = sum(db.execute("UPDATE contradictions SET summary=? WHERE id=? AND summary=?", (new, cid, old)).rowcount
                for cid, old, new in plan)
    print(f"mainītas rindas: {n} no {len(plan)}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
