"""Astoņu publicēto pretrunu kopsavilkumi īsi + četru kartīšu labojumi (operatora «jā» 2026-12-10).

  python scripts/fix_pretrunas_isi_2026-12-10.py            # uzraksta rollback, neko nemaina
  python scripts/fix_pretrunas_isi_2026-12-10.py --apply    # prasa commitētu rollback

Teksti: .scratch/pretrunas-isi-2026-12-10/draft_<id>.json (izgājuši check_contradiction.py --draft).
Pēc --apply: scripts/reembed_claims.py 18136 (mainās stance).
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.contradiction_check import problems_for  # noqa: E402
from src.db import get_db  # noqa: E402
from src.models import Contradiction  # noqa: E402

DRAFTS = ROOT / ".scratch/pretrunas-isi-2026-12-10"
ROLLBACK = ROOT / "data/rollback_pretrunas_isi_2026-12-10.sql"
IDS = [34, 53, 66, 75, 76, 81, 82, 84]
SPORTS = ("Vienmēr esmu uzskatījis par lielu apkaunojumu aizņemties no svešām valstīm sportistus, piešķirot pilsonību "
          "un paziņojot, ka, lūk, viņi Latvijas godu nesīs tālāk.")
# (claim_id, lauks, vecais, jaunais); None = citāta nav, avotā ir tikai žurnālista atstāsts
CLAIMS = [
    (20837, "quote", "neviens cits neesot bijis vairāk klātesošs gan no finanšu viedokļa, gan lēmumu pieņemšanā kā JV",
     None),
    (527756, "quote", "Startējot vēlēšanās, Šlesers piedāvāšot pilnu Ministru kabineta sastāvu, nevis sākumā "
     "sagaidīšot ievēlēšanu un tikai tad meklēšot cilvēkus.", None),
    (758302, "quote", "Arī turpmāk mums jāskatās – ja cilvēks neprot valodu, nu nevar viņš būt Latvijas pilsonis.",
     SPORTS),
    (18136, "stance", "Apgalvo, ka premjere Evija Siliņa (JV) faktiski izmetusi miskastē koalīcijas līgumu",
     "Apgalvo, ka premjere Evika Siliņa (JV) faktiski izmetusi miskastē koalīcijas līgumu"),
]


def lit(s):
    return "NULL" if s is None else "'" + s.replace("'", "''") + "'"


def main(apply):
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db()
    plan = []
    for cid in IDS:
        d = json.loads((DRAFTS / f"draft_{cid}.json").read_text(encoding="utf-8"))
        r = db.execute("SELECT * FROM contradictions WHERE id=?", (cid,)).fetchone()
        assert r["confirmed"] == 1 and (d["claim_old_id"], d["claim_new_id"]) == (r["claim_old_id"], r["claim_new_id"])
        Contradiction(opponent_id=r["opponent_id"], claim_old_id=r["claim_old_id"], claim_new_id=r["claim_new_id"],
                      topic=r["topic"], summary=d["summary"], severity=r["severity"], salience=r["salience"],
                      headline=r["headline"])
        errors = [str(p) for p in problems_for(db, r["opponent_id"], r["claim_old_id"], r["claim_new_id"],
                                               d["summary"], r["headline"], d["extra_sources"])
                  if str(p).startswith("KĻŪDA")]
        assert not errors, (cid, errors)
        plan.append((cid, r["summary"], d["summary"]))
    for claim_id, field, old, _ in CLAIMS:
        now = db.execute(f"SELECT {field} FROM claims WHERE id=?", (claim_id,)).fetchone()[0]
        assert now == old, (claim_id, now)
    src = db.execute("SELECT d.content FROM documents d JOIN claims c ON c.document_id=d.id WHERE c.id=758302").fetchone()
    assert SPORTS in src[0], "sportistu citāts nav burtiski avotā"

    sql = ["-- ROLLBACK: scripts/fix_pretrunas_isi_2026-12-10.py (8 pretrunu kopsavilkumi īsi, 4 kartīšu labojumi; "
           "operatora «jā» 2026-12-10)",
           "-- Pēc atcelšanas: scripts/reembed_claims.py 18136", "BEGIN;"]
    sql += [f"UPDATE contradictions SET summary = {lit(old)} WHERE id = {cid};" for cid, old, _ in plan]
    sql += [f"UPDATE claims SET {f} = {lit(old)} WHERE id = {i};" for i, f, old, _ in CLAIMS]
    text = "\n".join(sql + ["COMMIT;", ""])
    if not apply:
        ROLLBACK.write_text(text, encoding="utf-8", newline="\n")
        print("rollback uzrakstīts; pārbaudītas", len(plan), "pretrunas un", len(CLAIMS), "pozīcijas")
        return
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT, capture_output=True,
                          text=True).stdout.strip() or ROLLBACK.read_text(encoding="utf-8") != text:
        sys.exit(f"STOP: {rel} nav commitā vai neatbilst DB")
    n = 0
    with db:
        for cid, old, new in plan:
            n += db.execute("UPDATE contradictions SET summary=? WHERE id=? AND summary=?", (new, cid, old)).rowcount
        for i, f, _, new in CLAIMS:
            n += db.execute(f"UPDATE claims SET {f}=? WHERE id=?", (new, i)).rowcount
    print(f"mainītas rindas: {n} no {len(plan) + len(CLAIMS)}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
