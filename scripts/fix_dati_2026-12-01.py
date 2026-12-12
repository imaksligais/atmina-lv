"""Sīkie datu labojumi no HANDOFF-2026-11-30 § Gaida operatoru — operators 2026-12-01: «piekrītu tavām
rekomendācijām, un vari izlemt»; «par novecojošajiem datiem arī izskati».

1. Anete Biķe (pid 262) `role`: «Saeimas deputāte» → + «Ārlietu ministrijas parlamentārā sekretāre»
   (LSM 20.11. doc 163255, la.lv 30.11. doc 172032 — T6). Purgailis paliek «Bezpartejisks»: LSM 17.11.
   (doc 161203) «Finanšu ministrs Kārlis Purgailis (bezpartejisks)»; LETA «(Apvienotais saraksts)» = saraksts.
2. #758609 (Lindberga, Višvanatas vēstule) `topic` «Imigrācija» → «Sociālā politika»: tā tēma ir 62 no 73
   Višvanatas pozīcijām. Sadursme (opponent_id, source_url, topic) pārbaudīta: 0.
3. #758008 (Zeltīts) `stance`: pēdiņās bija locīti vārdi («pasaciņām», «galu lauksaimniecībai»,
   «olimpisko medaļu cienīgu akrobātiku»), un «Andra «…» Kulberga» lasījās kā bojāts teikums.
4. «Meistara» → «Meistera» (ģenerālprokurors Armīns Meisters) MŪSU stance tekstā: #20400, #548569, #689653.
   `quote` netiek aiztikts (burtisks).
5. doc 172314 (TV24 «Ārsts atbild», «Skrides Sirds klīnikas … fizioterapeite») — matcher saite uz
   Andri Skridi (pid 270, `mentioned`) izņemta (T1); pozīciju no doka nav. DELETE ieraksta supresiju.

Pēc --apply: `scripts/reembed_claims.py 758609 758008 20400 548569 689653`.

    .venv/Scripts/python.exe scripts/fix_dati_2026-12-01.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_dati_2026-12-01.py --apply   # pēc rollback commita
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

ROLLBACK = ROOT / "data/rollback_dati_2026-12-01.sql"

BIKE_PID = 262
BIKE_ROLE = "Saeimas deputāte, Ārlietu ministrijas parlamentārā sekretāre"
TOPIC_FIX = (758609, "Imigrācija", "Sociālā politika")
ZELTITS_ID = 758008
ZELTITS_STANCE = (
    "Ironizē par Kulberga valdības ministru argumentiem pret Krievijas graudu tranzīta apturēšanu "
    "(«Katru dienu jaunas pasaciņas»): solīti arvien lielāki zaudējumi, nu jau gals lauksaimniecībai; "
    "premjera un viņa ministru rīcību sauc par olimpisko medaļu cienīgu akrobātiku un premjeru dēvē "
    "par Andri «graudu tranzīts jau ir skandāls» Kulbergu."
)
ZELTITS_NOTE = " Stance labots 2026-12-01: pēdiņās tikai burtiski vārdi."
MEISTERS_IDS = (20400, 548569, 689653)
UNLINK = (172314, 270)


def lit(v):
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    rb = ["-- Rollback: scripts/fix_dati_2026-12-01.py (apply 2026-12-01).",
          "-- Forward: Biķe role; #758609 topic; #758008 stance+reasoning; «Meistara»→«Meistera» 3 stance;",
          "--   doc 172314 ↔ pid 270 saite izņemta. Pēc rollback: reembed_claims.py 758609 758008 20400 548569 689653.",
          "BEGIN;"]
    plan = []

    role = db.execute("SELECT role FROM tracked_politicians WHERE id=?", (BIKE_PID,)).fetchone()[0]
    if role != "Saeimas deputāte":
        sys.exit(f"STOP: Biķes role jau ir {role!r}")
    rb.append(f"UPDATE tracked_politicians SET role = {lit(role)} WHERE id = {BIKE_PID};")
    plan.append(("UPDATE tracked_politicians SET role=? WHERE id=?", (BIKE_ROLE, BIKE_PID)))

    cid, old_t, new_t = TOPIC_FIX
    row = db.execute("SELECT opponent_id, source_url, topic FROM claims WHERE id=?", (cid,)).fetchone()
    if row["topic"] != old_t:
        sys.exit(f"STOP: #{cid} topic ir {row['topic']!r}")
    clash = db.execute("SELECT id FROM claims WHERE opponent_id=? AND source_url=? AND topic=?",
                       (row["opponent_id"], row["source_url"], new_t)).fetchall()
    if clash:
        sys.exit(f"STOP: sadursme {[r[0] for r in clash]}")
    rb.append(f"UPDATE claims SET topic = {lit(old_t)} WHERE id = {cid};")
    plan.append(("UPDATE claims SET topic=? WHERE id=?", (new_t, cid)))

    z = db.execute("SELECT stance, reasoning FROM claims WHERE id=?", (ZELTITS_ID,)).fetchone()
    if "Andra «graudu" not in z["stance"]:
        sys.exit("STOP: #758008 stance jau mainīts")
    rb.append(f"UPDATE claims SET stance = {lit(z['stance'])}, reasoning = {lit(z['reasoning'])} WHERE id = {ZELTITS_ID};")
    plan.append(("UPDATE claims SET stance=?, reasoning=? WHERE id=?",
                 (ZELTITS_STANCE, z["reasoning"] + ZELTITS_NOTE, ZELTITS_ID)))

    for mid in MEISTERS_IDS:
        s = db.execute("SELECT stance FROM claims WHERE id=?", (mid,)).fetchone()[0]
        if s.count("Meistara") != 1:
            sys.exit(f"STOP: #{mid} «Meistara» skaits {s.count('Meistara')}")
        rb.append(f"UPDATE claims SET stance = {lit(s)} WHERE id = {mid};")
        plan.append(("UPDATE claims SET stance=? WHERE id=?", (s.replace("Meistara", "Meistera"), mid)))

    doc, pid = UNLINK
    link = db.execute("SELECT * FROM document_politicians WHERE document_id=? AND politician_id=?",
                      (doc, pid)).fetchone()
    if link is None:
        sys.exit("STOP: saite 172314↔270 jau nav")
    if db.execute("SELECT COUNT(*) FROM claims WHERE document_id=? AND opponent_id=?", (doc, pid)).fetchone()[0]:
        sys.exit("STOP: no doka ir pozīcija — saiti neņem")
    cols = list(link.keys())
    rb.append("-- Atjauno saiti (tiešs INSERT atceļ supresiju):")
    rb.append(f"INSERT INTO document_politicians ({', '.join(cols)}) VALUES ({', '.join(lit(link[c]) for c in cols)});")
    plan.append(("DELETE FROM document_politicians WHERE document_id=? AND politician_id=?", (doc, pid)))
    rb.append("COMMIT;")

    for sql, args in plan:
        print(sql, args)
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
        for sql, args in plan:
            n = db.execute(sql, args).rowcount
            if n != 1:
                raise SystemExit(f"STOP: {sql} skāra {n} rindas, ne 1 (atritināts)")
    print(f"ierakstīts: {len(plan)} izmaiņas")


if __name__ == "__main__":
    main("--apply" in sys.argv)
