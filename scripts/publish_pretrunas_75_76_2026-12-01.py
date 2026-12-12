"""Pretrunas #75 (Pleškāne, airBaltic) un #76 (Kiršteins, Mičudas pilsonība) — publicēšana 2026-12-01.

Operators 01.12.: «75 un 76 pretrunas var publicēt, bet priekš 75 vajag izskatīt Pleškānes runu».
#75: 20.08. runa izskatīta un glabāta kā pozīcija 758634, bet pāris ar to (r2) @devils-advocate 01.12. atzina par
VĀJU — novembra likums (5.¹ panta 4. p.) prasa atsevišķu Saeimas piekrišanu, ko viņa augustā prasīja. Paliek
aprīļa enkurs (10387), labots: «1 atturoties», «16. aprīlī» frakcijas statusam, konteksts ar 5.¹(4) un augusta
runu. Teksts — `.scratch/hunt-2026-11-30/draft_75_r3.json` (check_contradiction --draft: 0 kļūdu, 1 pārbaudāms —
novembra «Par» ir cits likumprojekts). `detected_at` NEmaina, lai abas pretrunas paliek 30.11. rutīnas dienā. #76 teksts nemainās (draft da_96_1.json = DB, 0 kļūdu).

    .venv/Scripts/python.exe scripts/publish_pretrunas_75_76_2026-12-01.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/publish_pretrunas_75_76_2026-12-01.py --apply   # pēc rollback commita

Rollback: data/rollback_pretrunas_75_76_2026-12-01.sql (ja lapa jau izplatīta — withdraw_contradiction()).
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402
from src.models import Contradiction  # noqa: E402

ROLLBACK = ROOT / "data/rollback_pretrunas_75_76_2026-12-01.sql"
DRAFT_75 = ROOT / ".scratch/hunt-2026-11-30/draft_75_r3.json"


def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    d = json.loads(DRAFT_75.read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in db.execute(
        "SELECT id, opponent_id, claim_old_id, claim_new_id, topic, salience, summary, headline, severity, confirmed, withdrawn_at "
        "FROM contradictions WHERE id IN (75, 76)")}
    for cid in (75, 76):
        r = rows.get(cid)
        if r is None or r["confirmed"] != 0 or r["withdrawn_at"]:
            sys.exit(f"STOP: #{cid} nav nepublicēts kandidāts")
    r75 = rows[75]
    if (d["opponent_id"], d["claim_new_id"], d["severity"]) != (r75["opponent_id"], r75["claim_new_id"], r75["severity"]):
        sys.exit("STOP: melnraksts neatbilst #75 (pid / jaunā puse / smagums)")
    Contradiction(opponent_id=d["opponent_id"], claim_old_id=d["claim_old_id"], claim_new_id=d["claim_new_id"],
                  topic=r75["topic"], summary=d["summary"], severity=d["severity"],
                  salience=r75["salience"], headline=d["headline"])  # tās pašas pārbaudes kā store_contradiction()
    old_side = db.execute("SELECT opponent_id, stated_at FROM claims WHERE id=?", (d["claim_old_id"],)).fetchone()
    new_side = db.execute("SELECT stated_at FROM claims WHERE id=?", (d["claim_new_id"],)).fetchone()
    if old_side["opponent_id"] != d["opponent_id"] or not old_side["stated_at"] < new_side["stated_at"]:
        sys.exit("STOP: vecā puse nav šī politiķa vai nav vecāka")

    rb = ["-- Rollback: scripts/publish_pretrunas_75_76_2026-12-01.py (apply 2026-12-01, operatora atļauja).",
          "-- Forward: #75 summary no draft_75_r3.json (claim_old_id un headline nemainās); #75 un #76 confirmed 0 -> 1.",
          "-- Ja lapas jau ir izplatītas, atsauc ar src.db.withdraw_contradiction(), nevis šo failu.",
          "BEGIN;",
          f"UPDATE contradictions SET claim_old_id = {r75['claim_old_id']}, summary = {lit(r75['summary'])}, "
          f"headline = {lit(r75['headline'])}, confirmed = 0 WHERE id = 75;",
          "UPDATE contradictions SET confirmed = 0 WHERE id = 76;",
          "COMMIT;"]
    print(f"#75: claim_old_id {r75['claim_old_id']} -> {d['claim_old_id']}; headline -> {d['headline']}")
    print(f"#75 summary vārdi: {len(d['summary'].split())}")
    if not ROLLBACK.exists():
        ROLLBACK.write_text("\n".join(rb) + "\n", encoding="utf-8")
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip():
        sys.exit(f"STOP: {rel} nav commitā")
    with db:
        n1 = db.execute("UPDATE contradictions SET claim_old_id=?, summary=?, headline=?, confirmed=1 "
                        "WHERE id=75 AND confirmed=0", (d["claim_old_id"], d["summary"], d["headline"])).rowcount
        n2 = db.execute("UPDATE contradictions SET confirmed=1 WHERE id=76 AND confirmed=0").rowcount
        if (n1, n2) != (1, 1):
            raise SystemExit(f"STOP: skartas rindas {n1}, {n2} (atritināts)")
    print("ierakstīts: #75 un #76 confirmed=1")


if __name__ == "__main__":
    main("--apply" in sys.argv)
