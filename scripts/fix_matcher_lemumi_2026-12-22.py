"""Matcher lēmumi 2026-12-22 (operators «vari darīt 1.–21.»): 5., 7., 8. un 9. punkts.

- pid 181 Bartaševičs: + «Bartaševics» (LETA un LSM rakstība) un locījumi.
- 11 no 12 VAD vajadzībām iesētajiem `negative_patterns` paterniem → `vad_negative_patterns`
  (pid 81 Jelgavas paterns paliek; `docs/audits/2026-11-10-merijumi/` § 2).
- pid 218 Lapiņš: viņa paša 12 tvīti, kas ielādēti pirms X konta pievienošanas 20.11. (loma `subject`).
- dok. 186551 ↔ 148 Brakovska: saite dzēsta («Brakovsku ģimene» — cita ģimene).

Saites nāk no `link_politicians_to_documents(doc_ids=…)` uz DB KOPIJAS; no starpības paliek tikai
mērķa politiķi, un tieši tie pāri ierakstīti rollback failā. `--apply` raksta tikai tos.

    .venv/Scripts/python.exe scripts/fix_matcher_lemumi_2026-12-22.py --copy <kopija.db>   # plāns + rollback
    .venv/Scripts/python.exe scripts/fix_matcher_lemumi_2026-12-22.py --apply              # pēc rollback commita
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import src.db as dbmod  # noqa: E402
from src import matcher  # noqa: E402

NEW_FORMS = {181: ["Aleksandrs Bartaševics", "Bartaševics", "Bartaševica", "Bartaševicam", "Bartaševicu"]}
MOVE = {
    101: ["Tiesu administrācija", "Latvijas Nacionālais arhīvs"],
    104: ["Finanšu ministrija", "Altum"],
    116: ["Valsts policija", "Ieslodzījuma vietu pārvalde"],
    132: ["Tieslietu ministrija", "Zvērināts notārs", "ZNB"],
    137: ["Valsts policija"],
    158: ["Neatliekamās medicīniskās palīdzības"],
}
OWN_TWEETS = (218, "https://x.com/lapinsgirts/status/%")
UNLINK = (186551, 148, "subject")
ROLLBACK = ROOT / "data/rollback_matcher_lemumi_2026-12-22.sql"
DELETE_RE = re.compile(r"DELETE FROM document_politicians WHERE document_id=(\d+) AND politician_id=(\d+) AND role='(\w+)';")


def lit(v):
    return "NULL" if v is None else "'" + str(v).replace("'", "''") + "'"


def write_names(db):
    for pid, add in NEW_FORMS.items():
        cur = json.loads(db.execute("SELECT name_forms FROM tracked_politicians WHERE id=?", (pid,)).fetchone()[0])
        cur += [f for f in add if f not in cur]
        db.execute("UPDATE tracked_politicians SET name_forms=? WHERE id=?", (json.dumps(cur, ensure_ascii=False), pid))
    for pid, moved in MOVE.items():
        neg, vad = db.execute("SELECT negative_patterns, vad_negative_patterns FROM tracked_politicians WHERE id=?",
                              (pid,)).fetchone()
        neg, vad = json.loads(neg or "[]"), json.loads(vad or "[]")
        missing = [p for p in moved if p not in neg]
        if missing:
            sys.exit(f"STOP: pid {pid} negative_patterns vairs nesatur {missing}")
        db.execute("UPDATE tracked_politicians SET negative_patterns=?, vad_negative_patterns=? WHERE id=?",
                   (json.dumps([p for p in neg if p not in moved], ensure_ascii=False),
                    json.dumps(vad + [p for p in moved if p not in vad], ensure_ascii=False), pid))


def scope(db):
    docs = {r[0] for r in db.execute("SELECT id FROM documents WHERE content LIKE '%Bartaševic%'")}
    for pid, moved in MOVE.items():
        stem = db.execute("SELECT name FROM tracked_politicians WHERE id=?", (pid,)).fetchone()[0].split()[-1][:-1]
        for p in moved:
            got = {r[0] for r in db.execute("SELECT id FROM documents WHERE content LIKE ? AND content LIKE ?",
                                            (f"%{p}%", f"%{stem[:-1]}%"))}
            print(f"pid {pid} «{p}»: doki ar paternu un uzvārda celmu: {len(got)}")
            docs |= got
    return sorted(docs)


def pairs(db):
    return {tuple(r) for r in db.execute("SELECT document_id, politician_id, role FROM document_politicians")}


def own_tweets(db):
    return [r[0] for r in db.execute(
        "SELECT id FROM documents d WHERE platform='twitter' AND lower(source_url) LIKE ? AND NOT EXISTS "
        "(SELECT 1 FROM document_politicians dp WHERE dp.document_id=d.id AND dp.politician_id=?) ORDER BY id",
        (OWN_TWEETS[1], OWN_TWEETS[0]))]


def plan(copy: str):
    live = dbmod.get_db()
    old = {pid: tuple(live.execute("SELECT name_forms, negative_patterns, vad_negative_patterns "
                                   "FROM tracked_politicians WHERE id=?", (pid,)).fetchone())
           for pid in (*NEW_FORMS, *MOVE)}
    gone = live.execute("SELECT created_at, extracted_at, suspect_at FROM document_politicians WHERE document_id=? "
                        "AND politician_id=? AND role=?", UNLINK).fetchone()
    live.close()
    if gone is None:
        sys.exit(f"STOP: saites {UNLINK} nav")
    dbmod.DB_PATH = copy
    db = dbmod.get_db()
    docs, before = scope(db), pairs(db)
    with db:
        write_names(db)
    db.close()
    matcher._clear_politician_cache()
    matcher.link_politicians_to_documents(doc_ids=docs)
    db = dbmod.get_db()
    new = sorted(pairs(db) - before)
    target = {*NEW_FORMS, *MOVE}
    add = [p for p in new if p[1] in target]
    print(f"doki pārskenēti: {len(docs)}; jaunas saites: {len(new)}, no tām mērķa politiķiem: {len(add)}")
    print("citu politiķu (netiek rakstītas):", [p for p in new if p[1] not in target])
    tw = own_tweets(db)
    print(f"Lapiņa paša tvīti bez saites: {len(tw)}")
    add += [(d, OWN_TWEETS[0], "subject") for d in tw]
    for d, pid, role in add:
        r = db.execute("SELECT platform, substr(published_at,1,10), source_url FROM documents WHERE id=?", (d,)).fetchone()
        print("  +", d, pid, role, *tuple(r))
    lines = ["-- Rollback: scripts/fix_matcher_lemumi_2026-12-22.py (apply 2026-12-22).",
             "-- Forward: name_forms pid 181, 11 paterni uz vad_negative_patterns, "
             f"{len(add)} saites pieliktas, 186551/148 dzēsta.",
             "BEGIN;"]
    for pid, (nf, neg, vad) in old.items():
        lines.append(f"UPDATE tracked_politicians SET name_forms={lit(nf)}, negative_patterns={lit(neg)}, "
                     f"vad_negative_patterns={lit(vad)} WHERE id={pid};")
    lines.append("UPDATE dp_suppression_mode SET mode='off';")
    lines += [f"DELETE FROM document_politicians WHERE document_id={d} AND politician_id={p} AND role='{r}';"
              for d, p, r in add]
    lines.append("UPDATE dp_suppression_mode SET mode='record';")
    lines.append("INSERT INTO document_politicians (document_id, politician_id, role, created_at, extracted_at, suspect_at) "
                 f"VALUES ({UNLINK[0]}, {UNLINK[1]}, '{UNLINK[2]}', {', '.join(lit(x) for x in gone)});")
    lines.append("COMMIT;")
    ROLLBACK.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("rollback:", ROLLBACK.name)


def apply():
    rel = ROLLBACK.relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip():
        sys.exit(f"STOP: {rel} nav commitā")
    add = [(int(d), int(p), r) for d, p, r in DELETE_RE.findall(ROLLBACK.read_text(encoding="utf-8"))]
    db = dbmod.get_db()
    before = pairs(db)
    with db:
        write_names(db)
        db.execute("DELETE FROM document_politicians WHERE document_id=? AND politician_id=? AND role=?", UNLINK)
        supp = sum(dbmod.link_document_politicians(db, d, [(p, r)], source="fix_matcher_lemumi_2026-12-22")
                   for d, p, r in add)
    after = pairs(db)
    ok = after - before == set(add) and before - after == {UNLINK}
    print(f"pieliktas {len(after - before)} no {len(add)}, apspiestas {supp}, noņemtas {sorted(before - after)} — "
          f"{'OK' if ok else 'KĻŪDA'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--copy")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if a.apply:
        apply()
    elif a.copy:
        plan(a.copy)
    else:
        ap.error("vajag --copy vai --apply")
