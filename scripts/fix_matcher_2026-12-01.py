"""Matcher kolīzijas 2026-12-01 (operators «jā» 01.12.): izslēgumi + divu kļūdainu saišu atsaiste.

- pid 64 Guntars Vītols ← doc 172708 (nekrologs, «Vītolu apbedīšanas dienests»): + «Vītolu apbedīšan», «Vitolu apbedisan».
- pid 252 Liene Apine ← doc 173001 (TV24, «Apines klīnikas» vadītāja): + «Apines klīnik», «Apines klinik».
  Apines saitēs 112, ar «Apines klīnik» 1, no tiem ar «Liene Apine» 0.
- Skride («Skrides Sirds klīnik») apzināti NĒ: izslēgums atmet visu dokumentu, un klīnikas dokos runā arī pats Skride.

Atsaiste iet noklusējuma `dp_suppression_mode` ('record'), lai `rescan` saites neatjauno.
Pierādījums: match_politicians() pirms/pēc uz kļūdainajiem dokiem (pēc: netrāpa) un uz viena īsta doka katram (trāpa).

    .venv/Scripts/python.exe scripts/fix_matcher_2026-12-01.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_matcher_2026-12-01.py --apply   # pēc rollback commita

IZPILDĪTS 2026-12-01; `negative_patterns` daļa ATSAUKTA tajā pašā naktī (`data/rollback_matcher_revert_2026-12-01.sql`,
BACKLOG § Ne-darīt verdikts 7). Atkārtoti nepalaist — tas izslēgumus pieliktu no jauna.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import matcher  # noqa: E402
from src.db import get_db  # noqa: E402

ADD = {64: ["Vītolu apbedīšan", "Vitolu apbedisan"], 252: ["Apines klīnik", "Apines klinik"]}
BAD = {64: 172708, 252: 173001}
GOOD = {64: 171098, 252: 163252}
ROLLBACK = ROOT / "data/rollback_matcher_2026-12-01.sql"


def lit(v):
    return "NULL" if v is None else "'" + str(v).replace("'", "''") + "'"


def hits(db, doc_id: int, pid: int) -> bool:
    text = db.execute("SELECT content FROM documents WHERE id=?", (doc_id,)).fetchone()[0]
    return any(p == pid for p, _ in matcher.match_politicians(text))


def report(db, label: str) -> dict:
    matcher._clear_politician_cache()
    out = {}
    for pid in ADD:
        out[pid] = (hits(db, BAD[pid], pid), hits(db, GOOD[pid], pid))
        print(f"{label} pid {pid}: kļūdainais doc {BAD[pid]} trāpa={out[pid][0]}, īstais doc {GOOD[pid]} trāpa={out[pid][1]}")
    return out


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    before = report(db, "PIRMS")
    if not ROLLBACK.exists():
        lines = ["-- Rollback: scripts/fix_matcher_2026-12-01.py (apply 2026-12-01).",
                 "-- Forward: negative_patterns pid 64, 252 papildināti; document_politicians (172708,64), (173001,252) dzēsti.",
                 "BEGIN;"]
        for pid in ADD:
            old = db.execute("SELECT negative_patterns FROM tracked_politicians WHERE id=?", (pid,)).fetchone()[0]
            lines.append(f"UPDATE tracked_politicians SET negative_patterns = {lit(old)} WHERE id = {pid};")
        for pid, doc in BAD.items():
            r = db.execute("SELECT * FROM document_politicians WHERE document_id=? AND politician_id=?", (doc, pid)).fetchone()
            if r is None:
                sys.exit(f"STOP: saites ({doc},{pid}) nav")
            cols = list(r.keys())
            lines.append("-- Tiešs INSERT atceļ supresiju:")
            lines.append(f"INSERT INTO document_politicians ({', '.join(cols)}) VALUES ({', '.join(lit(r[c]) for c in cols)});")
        lines.append("COMMIT;")
        ROLLBACK.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip():
        sys.exit(f"STOP: {rel} nav commitā")
    if not all(b[0] and b[1] for b in before.values()):
        sys.exit("STOP: sākumstāvoklis nav tāds, kā gaidīts (kļūdainajam un īstajam dokam jātrāpa)")
    with db:
        for pid, pats in ADD.items():
            cur = json.loads(db.execute("SELECT negative_patterns FROM tracked_politicians WHERE id=?", (pid,)).fetchone()[0] or "[]")
            cur += [p for p in pats if p not in cur]
            db.execute("UPDATE tracked_politicians SET negative_patterns=? WHERE id=?", (json.dumps(cur, ensure_ascii=False), pid))
        for pid, doc in BAD.items():
            db.execute("DELETE FROM document_politicians WHERE document_id=? AND politician_id=?", (doc, pid))
    after = report(db, "PĒC")
    ok = all((not a[0]) and a[1] for a in after.values())
    sup = db.execute("SELECT COUNT(*) FROM document_politician_suppressions WHERE (document_id, politician_id) IN ((172708,64),(173001,252))").fetchone()[0]
    print(f"vārti: {'OK' if ok else 'KĻŪDA'}; supresijas ierakstītas: {sup} no 2")


if __name__ == "__main__":
    main("--apply" in sys.argv)
