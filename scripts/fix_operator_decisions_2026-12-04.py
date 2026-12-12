"""Operatora lēmumi 2026-12-04 («vari labot datumu kļūdas un dzēst dublikātus»).

1. `stated_at` trim X pozīcijām → tvīta LV diena 00:00:00 (#11388 klase, atlikums (b);
   `docs/audits/2026-12-04-x-stated-at-agrak.md`): 14431, 11404, 14328. Tēma un stance
   nemainās — vektoru nepārrēķina.
2. Dzēš četrus vecus dublikātus (`docs/audits/2026-12-04-vienas-dienas-dublikati.md`):
   689409 (paliek 689406), 689425 (paliek 689424), 11171 (paliek 11170), 7199 (paliek 7181).
   Avota dokumenti paliek — tie ir īsti raksti. 7199 zaudējums: stance sākums «Aizstāv
   dienestu rīcību dronu incidentā»; pārējais sakrīt ar 7181.

    .venv/Scripts/python.exe scripts/fix_operator_decisions_2026-12-04.py           # dry-run + rollback fails
    .venv/Scripts/python.exe scripts/fix_operator_decisions_2026-12-04.py --apply

Rollback: data/rollback_operator_decisions_2026-12-04.sql (pēc tam re-embed:
scripts/reembed_claims.py 689409 689425 11171 7199).
"""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import get_db  # noqa: E402

DATES = {14431: "2026-04-29", 11404: "2026-04-25", 14328: "2026-04-26"}  # claim_id -> tvīta LV diena
DELETE = {689409: 689406, 689425: 689424, 11171: 11170, 7199: 7181}  # dzēst -> paliek
ROLLBACK = ROOT / "data/rollback_operator_decisions_2026-12-04.sql"
LV = ZoneInfo("Europe/Riga")


def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def main(apply: bool) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    import sqlite_vec
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)

    date_changes = []
    for cid, expected in DATES.items():
        r = db.execute(
            """SELECT c.stated_at, c.claim_type, d.platform, d.published_at FROM claims c
               JOIN documents d ON d.id = c.document_id WHERE c.id = ?""", (cid,)).fetchone()
        if r is None or r["claim_type"] != "position" or r["platform"] != "twitter":
            sys.exit(f"STOP: #{cid} nav X `position` pozīcija")
        tweet_day = datetime.fromisoformat(r["published_at"]).astimezone(LV).date().isoformat()
        if tweet_day != expected:
            sys.exit(f"STOP: #{cid} tvīta LV diena {tweet_day} != gaidītā {expected}")
        new = f"{expected} 00:00:00"
        if r["stated_at"] == new:
            sys.exit(f"STOP: #{cid} jau ir {new} — skripts jau piemērots?")
        date_changes.append((cid, r["stated_at"], new))
        print(f"#{cid}: stated_at {r['stated_at']} → {new}")

    cols = [r[1] for r in db.execute("PRAGMA table_info(claims)")
            if r[1] not in ("review_status", "review_status_at")]
    inserts = []
    for cid, keep in DELETE.items():
        cl = db.execute("SELECT * FROM claims WHERE id = ?", (cid,)).fetchone()
        kp = db.execute("SELECT * FROM claims WHERE id = ?", (keep,)).fetchone()
        if cl is None or kp is None:
            sys.exit(f"STOP: #{cid} vai paliekošā #{keep} nav atrasta")
        same = all(cl[k] == kp[k] for k in ("opponent_id", "topic", "claim_type")) and cl["stated_at"][:10] == kp["stated_at"][:10]
        if not same or cl["claim_type"] != "position" or cl["source_url"] == kp["source_url"]:
            sys.exit(f"STOP: #{cid} un #{keep} nav viena politiķa, tēmas un dienas pāris no dažādiem avotiem")
        refs = db.execute("SELECT id FROM contradictions WHERE claim_old_id = ? OR claim_new_id = ?", (cid, cid)).fetchall()
        if refs:
            sys.exit(f"STOP: uz #{cid} atsaucas pretrunas {[r[0] for r in refs]}")
        print(f"#{cid} dzēst (paliek #{keep}): {cl['stance'][:70]}…")
        inserts.append(f"INSERT INTO claims ({', '.join(cols)}) VALUES ({', '.join(lit(cl[c]) for c in cols)});")

    ROLLBACK.write_text("\n".join([
        "-- Rollback: scripts/fix_operator_decisions_2026-12-04.py (apply 2026-12-04).",
        "-- Forward: stated_at → tvīta LV diena 3 X pozīcijām (14431, 11404, 14328);",
        "--   DELETE 4 dublikātu pozīcijas (689409, 689425, 11171, 7199; paliek 689406, 689424, 11170, 7181).",
        "-- Pēc tam: .venv/Scripts/python.exe scripts/reembed_claims.py 689409 689425 11171 7199",
        "BEGIN;",
        *[f"UPDATE claims SET stated_at={lit(old)} WHERE id={cid};" for cid, old, _new in date_changes],
        *inserts,
        "COMMIT;",
    ]) + "\n", encoding="utf-8")
    print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        print("dry-run: DB nav mainīta")
        return
    with db:
        for cid, _old, new in date_changes:
            db.execute("UPDATE claims SET stated_at = ? WHERE id = ?", (new, cid))
        for cid in DELETE:
            db.execute("DELETE FROM claim_vectors WHERE claim_id = ?", (cid,))
            db.execute("DELETE FROM claims WHERE id = ?", (cid,))
    ids = ", ".join(map(str, DELETE))
    left = db.execute(f"SELECT COUNT(*) FROM claims WHERE id IN ({ids})").fetchone()[0]
    kept = db.execute(f"SELECT COUNT(*) FROM claims WHERE id IN ({', '.join(map(str, DELETE.values()))})").fetchone()[0]
    done = sum(db.execute("SELECT stated_at FROM claims WHERE id = ?", (cid,)).fetchone()[0] == new
               for cid, _old, new in date_changes)
    print(f"stated_at nomainīti {done}/{len(date_changes)}; dzēstas {len(DELETE) - left}/{len(DELETE)}; paliekošās pāra pozīcijas {kept}/{len(DELETE)}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
