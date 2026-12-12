"""Saeimas stenogrammas pa runātājiem — plānotājs (TIKAI LASA).

Plāns: docs/plans/2026-11-30-stenogrammas-pa-runatajiem.md. Rinda ir (pid, doc)
PĀRI ar `document_politicians.extracted_at IS NULL`, ne doka `reviewed_at`:
pirmais saglabātais runātājs zīmogo visu doku.

    plan_transcripts.py                 # paketes neizskatītajiem pāriem
    plan_transcripts.py --show DOC PID  # tā runātāja runas aģentam (+ konteksts)
    plan_transcripts.py --report        # A fāzes saucēji pa dokiem
    plan_transcripts.py --audit-stored  # glabātās pozīcijas pret runātāja runām
    plan_transcripts.py --link-missing  # runātāji bez junction rindas (tikai saraksts)
"""

from __future__ import annotations

import argparse
import collections
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.vestnesis import assign_turns, check_speaker_words, sitting_day  # noqa: E402

TRANSCRIPT_SQL = (
    "SELECT id, title, content, source_url FROM documents WHERE platform = 'vestnesis' "
    "AND (title LIKE 'Latvijas Republikas Saeimas%' OR title LIKE 'Latvijas Republikas 1_. Saeimas%') "
    "AND instr(content, 'Sēdes vadītāj') > 0"
)
PACK_SPEAKERS, PACK_WORDS = 8, 8000
# Rindas sākums: pirmā stenogramma, ko vecais ceļš neapstrādāja (141308, ielādēta
# 2026-10-23). Agrākās 30 apstrādāja pa dokiem; to pāri ir ārpus plāna tvēruma.
LANE_START = "2026-10-23"


def _connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _junction(con, doc_id: int) -> dict[int, bool]:
    """pid → vai pāris jau zīmogots (`extracted_at`)."""
    out: dict[int, bool] = {}
    for r in con.execute("SELECT politician_id, extracted_at FROM document_politicians WHERE document_id = ?",
                         (doc_id,)):
        out[r[0]] = out.get(r[0], False) or r[1] is not None
    return out


def _has_index(con) -> bool:
    """`saeima_debate_speeches` rada `ingest_saeima_activity.py`, ne `init_db()`."""
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                       "AND name='saeima_debate_speeches'").fetchone() is not None


def _words(turns) -> int:
    return sum(len(p.split()) for t in turns for p in t.passages)


def _index_check(con, day: str | None, by_pid) -> dict | None:
    """Neatkarīga pārbaude: `saeima_debate_speeches` (14. Saeima līdz 22.10.) runu
    skaits uz pid pret runām ar etiķeti. Kopa nepietiek — divreiz runājošs vārti
    ar kopu iziet arī tad, ja otrā runa pazūd."""
    if not day or not _has_index(con):
        return None
    idx = collections.Counter(r[0] for r in con.execute(
        "SELECT politician_id FROM saeima_debate_speeches WHERE session_date = ? AND politician_id IS NOT NULL",
        (day,)))
    if not idx:
        return None
    inactive = {r[0] for r in con.execute("SELECT id FROM tracked_politicians WHERE relationship_type = 'inactive'")}
    ours = {pid: sum(1 for t in turns if t.form == "label") for pid, turns in by_pid.items()}
    scope = {pid: n for pid, n in idx.items() if pid not in inactive}
    # Mazāk runu ar etiķeti nekā indeksā = pazudusi runa (robeža vai identitāte).
    # Vairāk ir normāli: ziņotāja un atbildes runas indeksā neskaitās.
    missing = {pid: {"index": n, "labelled_turns": ours.get(pid, 0)}
               for pid, n in scope.items() if ours.get(pid, 0) < n}
    return {"pids": len(scope), "ok": len(scope) - len(missing), "missing": missing,
            "inactive_skipped": len(idx) - len(scope)}


def doc_report(con, row) -> dict:
    by_pid, unassigned = assign_turns(con, row["content"], sitting_day(row["title"]))
    junction = _junction(con, row["id"])
    turns_all = [t for ts in by_pid.values() for t in ts] + [t for t, _ in unassigned]
    labelled_keys = {(t.initial, t.surname) for t in turns_all if t.form == "label"}
    stray_inline = sorted({f"{t.initial}. {t.surname}" for t, why in unassigned
                           if t.form == "inline" and why == "nav izsekots"
                           and (t.initial, t.surname) not in labelled_keys})
    day = sitting_day(row["title"])
    return {
        "title": row["title"],
        "sitting_day": day,
        "headers": dict(collections.Counter(t.form for t in turns_all)),
        "assigned_turns": sum(len(ts) for ts in by_pid.values()),
        "speakers": len(by_pid),
        "unassigned": dict(collections.Counter(why for _, why in unassigned)),
        "missing_junction": sorted(p for p in by_pid if p not in junction),
        "pending": sorted(p for p in by_pid if p in junction and not junction[p]),
        "committee_voice_turns": sum(1 for ts in by_pid.values() for t in ts if t.committee_voice),
        "words_by_pid": {p: _words(ts) for p, ts in by_pid.items()},
        "inline_never_labelled_untracked": stray_inline,
        "index_check": _index_check(con, day, by_pid),
    }


def packets(reports: dict, max_speakers: int = PACK_SPEAKERS, max_words: int = PACK_WORDS) -> list[dict]:
    out = []
    for doc_id, rep in reports.items():
        cur, words = [], 0
        for pid in rep["pending"]:
            w = rep["words_by_pid"][pid]
            if cur and (len(cur) >= max_speakers or words + w > max_words):
                out.append({"document_id": doc_id, "pids": cur, "words": words})
                cur, words = [], 0
            cur.append(pid)
            words += w
        if cur:
            out.append({"document_id": doc_id, "pids": cur, "words": words})
    return out


def show(con, doc_id: int, pid: int) -> dict:
    row = con.execute("SELECT id, title, content, source_url FROM documents WHERE id = ?", (doc_id,)).fetchone()
    by_pid, _ = assign_turns(con, row["content"], sitting_day(row["title"]))
    day = sitting_day(row["title"])
    index = [dict(r) for r in con.execute(
        "SELECT document_nr, item_title, opinion FROM saeima_debate_speeches "
        "WHERE session_date = ? AND politician_id = ? ORDER BY dkp_seq, speaker_order",
        (day, pid))] if _has_index(con) else []
    return {"document_id": doc_id, "pid": pid, "source_url": row["source_url"], "sitting_day": day,
            "turns": [{"form": t.form, "label": t.label, "committee_voice": t.committee_voice,
                       "context": t.context, "passages": t.passages} for t in by_pid.get(pid, [])],
            "debate_index": index}


def audit_stored(con) -> dict:
    """Glabātās stenogrammu pozīcijas pret «vienā šī runātāja fragmentā»."""
    misses, n = [], 0
    for row in con.execute(TRANSCRIPT_SQL).fetchall():
        claims = con.execute("SELECT id, opponent_id, quote FROM claims WHERE document_id = ? "
                             "AND claim_type = 'position'", (row["id"],)).fetchall()
        if not claims:
            continue
        by_pid, _ = assign_turns(con, row["content"], sitting_day(row["title"]))
        for c in claims:
            n += 1
            passages = [p for t in by_pid.get(c["opponent_id"], []) for p in t.passages]
            if not passages:
                misses.append({"claim_id": c["id"], "doc": row["id"], "why": "nav piesaistītas runas"})
                continue
            if c["quote"] and c["quote"].strip():
                fail, detail = check_speaker_words(passages, c["quote"][:200], c["quote"])
                if fail:
                    misses.append({"claim_id": c["id"], "doc": row["id"], "why": detail[:160]})
    return {"checked": n, "ok": n - len(misses), "misses": misses}


def link_missing(db_path: str, pairs: list[tuple[int, int]], rollback: Path, apply: bool) -> dict:
    """Runātāji bez junction rindas → `subject` caur `link_document_politicians()`
    (T5: bez rindas pāris neatzīmējas). Rollback raksta pirms; `--apply` strādā
    tikai, ja rollback fails jau ir commitā (CLAUDE.md eskalācija 8). Rollback
    atceļ NEPAREIZU pievienošanu → `dp_suppression_mode` 'off' … 'record'."""
    import subprocess

    from src.db import get_db, link_document_politicians, now_lv

    if not rollback.exists():
        cond = " OR\n  ".join(f"(document_id={d} AND politician_id={p})" for d, p in pairs) or "0"
        rollback.write_text(
            f"-- ROLLBACK for: {len(pairs)} stenogrammu runātāju saites (role='subject'),\n"
            f"--   ko pielika scripts/plan_transcripts.py --link-missing ({now_lv()[:10]}).\n"
            "-- Atceļ pievienošanu → suppression ieraksts jāizslēdz (CLAUDE.md § Schema invariants).\n"
            "BEGIN;\nUPDATE dp_suppression_mode SET mode='off';\n"
            f"DELETE FROM document_politicians WHERE role='subject' AND (\n  {cond});\n"
            "UPDATE dp_suppression_mode SET mode='record';\nCOMMIT;\n", encoding="utf-8")
    if not apply:
        return {"rollback": str(rollback), "applied": 0}
    rel = rollback.resolve().relative_to(ROOT).as_posix()
    if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip():
        sys.exit(f"STOP: {rel} nav commitā — commitē rollback pirms --apply")
    db = get_db(db_path)
    try:
        skipped = 0
        with db:
            for d, p in pairs:
                skipped += link_document_politicians(db, d, [(p, "subject")], source="plan_transcripts")
        n = db.execute(
            "SELECT COUNT(*) FROM document_politicians WHERE role='subject' AND ("
            + " OR ".join("(document_id=? AND politician_id=?)" for _ in pairs) + ")",
            [x for pair in pairs for x in pair]).fetchone()[0] if pairs else 0
    finally:
        db.close()
    return {"rollback": str(rollback), "applied": n, "intended": len(pairs), "suppressed": skipped}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--show", nargs=2, type=int, metavar=("DOC", "PID"))
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--audit-stored", action="store_true")
    ap.add_argument("--link-missing", action="store_true")
    ap.add_argument("--docs", type=int, nargs="*")
    ap.add_argument("--since", default=LANE_START, help="rindai: documents.scraped_at >= (LV)")
    ap.add_argument("--max-speakers", type=int, default=PACK_SPEAKERS)
    ap.add_argument("--max-words", type=int, default=PACK_WORDS)
    ap.add_argument("--rollback", help="--link-missing: rollback SQL ceļš (raksta; --apply prasa commitētu)")
    ap.add_argument("--apply", action="store_true", help="--link-missing: pieliek saites (prasa --rollback commitā)")
    a = ap.parse_args(argv)
    if a.db is None:
        from src.db import PRODUCTION_DB_PATH
        a.db = str(PRODUCTION_DB_PATH)
    con = _connect(a.db)

    if a.show:
        out = show(con, *a.show)
    elif a.audit_stored:
        out = audit_stored(con)
    else:
        rows = [r for r in con.execute(TRANSCRIPT_SQL).fetchall() if not a.docs or r["id"] in a.docs]
        reports = {str(r["id"]): doc_report(con, r) for r in rows}
        if a.link_missing:
            fresh = {str(r[0]) for r in con.execute(
                "SELECT id FROM documents WHERE platform = 'vestnesis' AND scraped_at >= ?", (a.since,))}
            pairs = [(int(d), p) for d, rep in reports.items() if a.docs or d in fresh
                     for p in rep["missing_junction"]]
            out = {"missing_pairs": pairs}
            if a.rollback:
                out.update(link_missing(a.db, pairs, Path(a.rollback), a.apply))
        elif a.report:
            tot = collections.Counter()
            for rep in reports.values():
                tot.update({f"headers_{k}": v for k, v in rep["headers"].items()})
                tot.update({f"unassigned_{k}": v for k, v in rep["unassigned"].items()})
                tot["assigned_turns"] += rep["assigned_turns"]
                tot["pending_pairs"] += len(rep["pending"])
                tot["missing_junction"] += len(rep["missing_junction"])
            out = {"transcripts": len(reports), "totals": dict(tot), "docs": reports}
        else:
            fresh = {str(r[0]) for r in con.execute(
                "SELECT id FROM documents WHERE platform = 'vestnesis' AND scraped_at >= ?", (a.since,))}
            pend = {d: rep for d, rep in reports.items() if rep["pending"] and (a.docs or d in fresh)}
            out = {"pending_docs": len(pend), "pending_pairs": sum(len(r["pending"]) for r in pend.values()),
                   "packets": packets(pend, a.max_speakers, a.max_words)}

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print(json.dumps(out, ensure_ascii=False, indent=1)[:20000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
