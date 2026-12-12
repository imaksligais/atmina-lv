"""Apine (pid 252): `negative_patterns` «Apines klīnik» / «Apines klinik» — operators «piekrītu» 2026-12-02.

Otrā instance (doc 173001 01.12., doc 173774 02.12. — abi TV24 «Dr. Apinis», «Apines klīnikas» vadītāja),
tātad BACKLOG § Ne-darīt verdikta 7 «jauns fakts». Visā korpusā frāze 3 dokos, Liene Apine nevienā no tiem
(paterns veto visu doku — tāpēc pārbaude: neviens īsts Apines doks nepazūd).
Vītols (pid 64) apzināti NĒ — viena instance.

    .venv/Scripts/python.exe scripts/fix_matcher_apine_2026-12-02.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_matcher_apine_2026-12-02.py --apply   # pēc rollback commita
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import matcher  # noqa: E402
from src.db import get_db  # noqa: E402

PID = 252
ADD = ["Apines klīnik", "Apines klinik"]
BAD = [173001, 173774]
ROLLBACK = ROOT / "data/rollback_matcher_apine_patterns_2026-12-02.sql"
LIENE = ("Liene Apine", "Lienes Apines", "Lienei Apinei", "Lieni Apini")


def lit(v):
    return "NULL" if v is None else "'" + str(v).replace("'", "''") + "'"


def hits(db, doc_id: int) -> bool:
    text = db.execute("SELECT content FROM documents WHERE id=?", (doc_id,)).fetchone()[0]
    return any(p == PID for p, _ in matcher.match_politicians(text))


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    rows = db.execute("SELECT id, content FROM documents WHERE content LIKE '%Apines klīnik%' "
                      "OR content LIKE '%Apines klinik%'").fetchall()
    real = [r[0] for r in rows if any(n in (r[1] or "") for n in LIENE)]
    # Īstie Apines doki: tie, kas viņu nosauc vārdā; neviens nedrīkst saturēt paternu.
    good = [r[0] for r in db.execute(
        "SELECT d.id FROM documents d JOIN document_politicians dp ON dp.document_id=d.id AND dp.politician_id=? "
        "WHERE d.content LIKE '%Liene Apine%' OR d.content LIKE '%Lienes Apines%'", (PID,))]
    print(f"doki ar paternu: {len(rows)}; no tiem nosauc Lieni Apini: {len(real)}; īstie saistītie Apines doki: {len(good)}")
    if real:
        sys.exit(f"STOP: paterns noņemtu īstus dokus {real}")
    matcher._clear_politician_cache()
    before = ([hits(db, d) for d in BAD], sum(hits(db, d) for d in good))
    print(f"PIRMS: kļūdainie trāpa {before[0]}; īstie trāpa {before[1]} no {len(good)}")
    old = db.execute("SELECT negative_patterns FROM tracked_politicians WHERE id=?", (PID,)).fetchone()[0]
    if not ROLLBACK.exists():
        ROLLBACK.write_text(
            "-- Rollback: scripts/fix_matcher_apine_2026-12-02.py (apply 2026-12-02).\n"
            f"-- Forward: tracked_politicians.negative_patterns pid {PID} += {ADD}.\n"
            "BEGIN;\n"
            f"UPDATE tracked_politicians SET negative_patterns = {lit(old)} WHERE id = {PID};\n"
            "COMMIT;\n", encoding="utf-8")
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip():
        sys.exit(f"STOP: {rel} nav commitā")
    cur = json.loads(old or "[]")
    cur += [p for p in ADD if p not in cur]
    with db:
        db.execute("UPDATE tracked_politicians SET negative_patterns=? WHERE id=?",
                   (json.dumps(cur, ensure_ascii=False), PID))
    matcher._clear_politician_cache()
    after = ([hits(db, d) for d in BAD], sum(hits(db, d) for d in good))
    ok = not any(after[0]) and after[1] == before[1]
    print(f"PĒC: kļūdainie trāpa {after[0]}; īstie trāpa {after[1]} no {len(good)} — vārti {'OK' if ok else 'KĻŪDA'}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
