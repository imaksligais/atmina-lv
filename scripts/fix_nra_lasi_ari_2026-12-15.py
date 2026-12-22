"""nra.lv «Lasi arī:» astes glabātajos rakstos un to radītās politiķu saites (T1), 2026-12-15.

Raksta beigās nra.lv liek citu rakstu virsrakstus; matcher pēc tiem piesaistīja politiķus, par
kuriem raksts nav. Ielādi labo `src/ingest.py::_READ_ALSO_TAIL`; šis skripts to pašu griezumu
uzliek jau glabātajiem dokiem, lai nākamā ielāde tos neuzskata par rediģētiem (tas dzēstu
`reviewed_at`), un noņem saites, ko balstīja TIKAI aste (matcher ar asti trāpa, bez tās — ne).
Saiti ar pozīciju neaiztiek. `reviewed_at` un `scraped_at` nemainās.

    .venv/Scripts/python.exe scripts/fix_nra_lasi_ari_2026-12-15.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_nra_lasi_ari_2026-12-15.py --apply   # pēc rollback commita
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import _compute_content_hash, _compute_simhash, get_db  # noqa: E402
from src.ingest import _READ_ALSO_TAIL  # noqa: E402
from src.matcher import match_politicians  # noqa: E402

ROLLBACK = ROOT / "data/rollback_nra_lasi_ari_2026-12-15.sql"


def lit(v):
    if v is None:
        return "NULL"
    # char(10): git ar autocrlf jaunu rindu literālī pārvērstu par CRLF, un hešs vairs nesakristu.
    return str(v) if isinstance(v, int) else "'" + str(v).replace("'", "''").replace("\n", "' || char(10) || '") + "'"


def pids(title, text):
    return {p for p, _ in match_politicians(f"{title or ''}\n{text}")}


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    docs = db.execute("SELECT id, title, content, content_hash, simhash, word_count FROM documents "
                      "WHERE platform='web' AND source_domain='nra.lv' AND content LIKE '%Lasi arī%'").fetchall()
    updates, links, kept, same = [], [], [], []
    for d in docs:
        head = _READ_ALSO_TAIL.sub("", d["content"]).strip()
        if head == d["content"]:
            continue
        if not d["content"].startswith(head) or len(head) < 100:
            sys.exit(f"STOP: doks {d['id']} — griezums nav tīra aste")
        # LETA ziņa, kas bez astes burtiski sakrīt ar tvnet kopiju: content_hash ir UNIQUE, tekstu atstāj.
        if db.execute("SELECT 1 FROM documents WHERE content_hash=?", (_compute_content_hash(head),)).fetchone():
            same.append(d["id"])
        else:
            updates.append((d, head, d["content"][len(head):]))
        only_tail = pids(d["title"], d["content"]) - pids(d["title"], head)
        for l in db.execute("SELECT * FROM document_politicians WHERE document_id=?", (d["id"],)).fetchall():
            if l["politician_id"] in only_tail:
                has_claim = db.execute("SELECT 1 FROM claims WHERE document_id=? AND opponent_id=?",
                                       (d["id"], l["politician_id"])).fetchone()
                (kept if has_claim else links).append(dict(l))
    print(f"doki ar «Lasi arī»: {len(docs)}, griežami: {len(updates)}, izlaisti (dublē citu doku): {same}; saites tikai no astes: {len(links)}; "
          f"paturētas, jo ir pozīcija: {len(kept)}")
    if not updates:
        return
    if not ROLLBACK.exists():
        cols = list(links[0]) if links else []
        ROLLBACK.write_bytes("\n".join(
            ["-- Rollback: scripts/fix_nra_lasi_ari_2026-12-15.py (apply 2026-12-15).",
             f"-- Forward: {len(updates)} nra.lv dokiem nogriezta «Lasi arī:» aste (content, content_hash, simhash,",
             f"-- word_count); dzēstas {len(links)} document_politicians rindas, ko balstīja tikai aste.",
             "-- INSERT atceļ arī document_politician_suppressions ierakstu (trigeris dp_lift_ai).", "BEGIN;"]
            + [f"UPDATE documents SET content = content || {lit(tail)}, content_hash = {lit(d['content_hash'])}, "
               f"simhash = {lit(d['simhash'])}, word_count = {lit(d['word_count'])} WHERE id = {d['id']};"
               for d, _, tail in updates]
            + [f"INSERT INTO document_politicians ({', '.join(cols)}) VALUES ({', '.join(lit(l[c]) for c in cols)});"
               for l in links]
            + ["COMMIT;", ""]).encode("utf-8"))
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    if subprocess.run(["git", "ls-files", "--error-unmatch", str(ROLLBACK)], cwd=ROOT, capture_output=True).returncode \
            or subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(ROLLBACK)], cwd=ROOT).returncode:
        sys.exit("STOP: rollback nav commitēts")
    for d, head, _ in updates:
        db.execute("UPDATE documents SET content=?, content_hash=?, simhash=?, word_count=? WHERE id=?",
                   (head, _compute_content_hash(head), _compute_simhash(head), len(head.split()), d["id"]))
    n = sum(db.execute("DELETE FROM document_politicians WHERE document_id=? AND politician_id=? AND role=?",
                       (l["document_id"], l["politician_id"], l["role"])).rowcount for l in links)
    if n != len(links):
        db.rollback()
        sys.exit(f"STOP: dzēstas {n}, gaidītas {len(links)}")
    db.commit()
    print(f"piemērots: doki {len(updates)}, saites {n}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
