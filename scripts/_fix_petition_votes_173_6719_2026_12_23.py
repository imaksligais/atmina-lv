"""Balsojumu 173 (972/Lm14) un 6719 (973/Lm14, darba kārtība) kopsavilkumi; 2609 un 6686 likumprojekta numurs.

173: teksts apgalvoja, ka «Saeima oficiāli pieņēma pilsoņu prasību»; lēmumprojekts (titania
972_Lm14.docx) saka «nodot … Sociālo un darba lietu komisijai turpmākai izvērtēšanai» (T21).
6719: teksts nesa CITA balsojuma (218, 21.05.) iznākumu «noraidīta (30:15)», bet šis balsojums
14.05. bija par iekļaušanu darba kārtībā un to pieņēma (60:29). Labo summary + `saeima_vote`
stance (vektoru tiem nav). 2609 → 698/Lp14 (nosaukts paša kopsavilkumā), 6686 → 1095/Lp14
(Zemessardzes likums; 55 s pirms tā 3. lasījuma). `bill_id` neaiztiek (inv. #12).
Rollback: data/rollback_petition_votes_2026-12-23.sql. --write-rollback | --apply
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from src.db import get_db  # noqa: E402
from src.saeima.votes import record_petition_decision  # noqa: E402

NEW = {
    173: ("Komisijas priekšlikums nodot 12 240 pilsoņu kolektīvo iesniegumu pret piemaksu samazināšanu par "
          "virsstundām un darbu svētku dienās Sociālo un darba lietu komisijai turpmākai izvērtēšanai."),
    6719: ("Priekšlikums iekļaut nākamās sēdes darba kārtībā lēmumprojektu par 11 391 pilsoņa kolektīvo iesniegumu, "
           "kas prasa ļaut brīvprātīgi izņemt 2. pensiju līmenī uzkrāto kapitālu. Šis balsojums neizšķīra pašu iesniegumu."),
}
DOC = {2609: ("698/Lp14", 2611), 6686: ("1095/Lp14", 147)}  # balsojums → (numurs, tā paša likumprojekta balsojums)
ROLLBACK = ROOT / "data/rollback_petition_votes_2026-12-23.sql"


def low(s):
    return s[0].lower() + s[1:]


def q(s):
    return "NULL" if s is None else "'" + s.replace("'", "''") + "'"


db = get_db()
plan, undo = [], []
for vid, new in NEW.items():
    old, url = db.execute("SELECT summary, url FROM saeima_votes WHERE id=?", (vid,)).fetchone()
    assert old != new, (vid, "jau labots")
    undo.append(f"UPDATE saeima_votes SET summary={q(old)} WHERE id={vid};")
    plan.append(("UPDATE saeima_votes SET summary=? WHERE id=?", (new, vid)))
    rows = db.execute("SELECT id, stance FROM claims WHERE claim_type='saeima_vote' AND source_url=?", (url,)).fetchall()
    for cid, st in rows:
        assert st.count(low(old)) == 1, (vid, cid, st[:80])
        undo.append(f"UPDATE claims SET stance={q(st)} WHERE id={cid};")
        plan.append(("UPDATE claims SET stance=? WHERE id=?", (st.replace(low(old), low(new)), cid)))
    print(vid, len(rows), "pozīcijas |", rows[0][1].replace(low(old), low(new))[:120])
for vid, (nr, sibling) in DOC.items():
    old_nr, old_url = db.execute("SELECT document_nr, document_url FROM saeima_votes WHERE id=?", (vid,)).fetchone()
    sib_nr, sib_url = db.execute("SELECT document_nr, document_url FROM saeima_votes WHERE id=?", (sibling,)).fetchone()
    assert old_nr is None and sib_nr == nr, (vid, old_nr, sib_nr)
    undo.append(f"UPDATE saeima_votes SET document_nr=NULL, document_url={q(old_url)} WHERE id={vid};")
    plan.append(("UPDATE saeima_votes SET document_nr=?, document_url=? WHERE id=?", (nr, sib_url, vid)))

if "--write-rollback" in sys.argv:
    head = ["-- Forward (apply 2026-12-23): scripts/_fix_petition_votes_173_6719_2026_12_23.py", "BEGIN;"]
    ROLLBACK.write_text("\n".join([*head, *undo, "COMMIT;"]) + "\n", encoding="utf-8", newline="\n")
    print("rollback rindas:", len(undo))
elif "--apply" in sys.argv:
    assert ROLLBACK.exists()
    with db:
        done = sum(db.execute(sql, args).rowcount for sql, args in plan)
    assert done == len(plan), (done, len(plan))
    motif = db.execute("SELECT motif FROM saeima_votes WHERE id=173").fetchone()[0]
    print("mainītas rindas:", done, "| polaritāte 173:", record_petition_decision(173, motif, NEW[173], "nodot"))
