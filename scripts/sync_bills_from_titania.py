"""Visu dokumentu (Lp, Lm, P) lēmumi bez balsojuma, komisija, referents un termiņi no titania lapām;
likumprojektiem (Lp) arī iesniedzēji, apraksti un tēmas.

    .venv/Scripts/python.exe scripts/scrape_titania_bill_stages.py --all --workers 3 --out .scratch/x.csv  # lapas, ~20 min
    .venv/Scripts/python.exe scripts/sync_bills_from_titania.py --rollback data/rollback_<x>.sql  # plāns un atgriešana
    .venv/Scripts/python.exe scripts/sync_bills_from_titania.py --rollback data/rollback_<x>.sql --apply

Kārtējā sēdē to pašu dara `ingest_saeima_session.py`; šis ir reizi mēnesī un pēc pārtraukuma.
Esošu iesniedzēju nemaina, tikai nosauc atšķirību; `--fix-submitter 1105/Lp14` to aizstāj ar
lapā rakstīto. Trūkstošu aprakstu ņem no `--texts` faila ({"64/Lp15": {"summary": "…", "topic": "…"}}),
citādi no satura balsojuma; tēmu no dokumenta lēmuma, citādi no tā paša faila.
Komisiju vai termiņu, kas lapā pazudis, DB nedzēš, tikai nosauc; ja lapa apskatīta un tā tiešām vairs nav:
`--accept-removed 46/Lp15`. Pirmais `--apply` pieliek kolonnas un tabulas (`init_saeima_bills`); tās noņem
`data/rollback/2026-12/rollback_komisijas_shema_2026-12-29.sql` pēc šī skripta atgriešanas faila.
`--apply` prasa, lai atgriešanas fails jau ir un sakrīt ar plānu. Pārtrauktu `--apply` turpina ar jaunu
plānu un JAUNU atgriešanas failu; atgriež abus, jaunāko vispirms. Izejas kods 1 = kaut kas jāskatās.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.db import PRODUCTION_DB_PATH, get_db  # noqa: E402
from src.saeima.bill_sync import (  # noqa: E402
    describe_bill, file_time, missing_decisions, missing_submitter, new_facts, page_submitter, stored_facts,
    text_from_votes, write_facts, write_missing,
)
from src.saeima.schema import init_saeima_bills  # noqa: E402
from src.saeima.topics import current_decision, record_decision  # noqa: E402
from src.saeima.votes import _build_name_index  # noqa: E402

HTML_DIR = ROOT / ".scratch" / "titania_html"


MANUAL = "sync_bills --texts"  # tēmas lēmuma pazīme atgriešanai


def q(v) -> str:
    return "NULL" if v is None else "'" + str(v).replace("'", "''") + "'"


def build_plan(db: sqlite3.Connection, index, html: Path, fix: set[str], texts: dict,
               removed: set[str]) -> tuple[list[dict], list[str]]:
    plan, problems, n, read_at = [], [], Counter(), []
    for b in db.execute("SELECT * FROM saeima_bills ORDER BY id").fetchall():
        is_lp = b["bill_type"].startswith("Lp")
        nr, path = b["document_nr"], html / f"{b['document_nr'].replace('/', '_')}_doc.html"
        if not path.exists():
            problems.append(f"{nr}: lapa nav nolasīta")
            continue
        page = path.read_bytes().decode("utf-8", errors="replace")
        read_at.append(path.stat().st_mtime)
        old = [tuple(r) for r in db.execute("SELECT id, politician_id, created_at FROM saeima_bill_politicians "
                                            "WHERE bill_id = ? AND role = 'submitter' ORDER BY id", (b["id"],))]
        decisions, bad, total = missing_decisions(db, nr, page)
        institution, people, bad2 = missing_submitter(db, nr, page, index) if is_lp else (None, [], [])
        facts, changes, bad3 = new_facts(db, nr, page, index, file_time(path), nr in removed)
        old_facts = stored_facts(db, nr)
        replace = nr in fix and bool(bad2)
        if replace:
            institution, people, bad2 = page_submitter(page, index)
            if bad2:  # nepilnu sarakstu neraksta, veco nedzēš
                replace, bad2 = False, [*bad2, "iesniedzējs NAV aizstāts"]
        problems += [f"{nr}: {x}" for x in bad + bad2 + bad3]
        given = texts.get(nr, {})
        text = None if b["summary"] or not is_lp else given.get("summary") or text_from_votes(db, nr)
        decided = current_decision(db, nr)
        topic = None if b["topic"] or not is_lp else decided["topic"] if decided and decided["review_status"] != "pending" \
            else given.get("topic")
        problems += [f"{nr}: nav {what}" for what, ok in (("apraksta", b["summary"] or text), ("tēmas", b["topic"] or topic))
                     if is_lp and not ok]
        roles = {role for role, _ in facts["committees"]}
        n += Counter({"lapas": 1, "lēmumi lapās": total, "trūkst lēmumu": len(decisions),
                      "pieliek iestādi": bool(institution), "pieliek deputātus": bool(people),
                      "pieliek aprakstu": bool(text), "pieliek tēmu": bool(topic),
                      "ar atbildīgo komisiju": "atbildīgā" in roles, "ar referentu": bool(facts["referent"]),
                      "termiņi": len(facts["deadlines"]), "mainīti lauki": bool(changes)})
        if old_facts["read_at"]:  # pirmajā reizē jauns ir viss
            for x in changes:
                print(f"  {nr} {x}")
        if decisions or text or topic or ((institution or people) and not bad2) or facts != old_facts:
            plan.append({"bill": dict(b), "decisions": decisions, "old": old, "replace": replace, "text": text,
                         "topic": topic, "decide": bool(topic and not decided),
                         "facts": facts, "old_facts": old_facts,
                         "institution": None if bad2 else institution, "people": [] if bad2 else people})
    print("; ".join(f"{k} {v}" for k, v in n.items()))
    if read_at:
        print(f"vecākā lapa nolasīta {datetime.fromtimestamp(min(read_at)):%d.%m.%Y. %H:%M}")
    return plan, problems


def rollback_sql(plan: list[dict], index) -> str:
    out = ["-- Atgriež scripts/sync_bills_from_titania.py: Saeimas lēmumi bez balsojuma un iesniedzēji no titania.", "BEGIN;"]
    for p in plan:
        b = p["bill"]
        out.append(f"-- {b['document_nr']}")
        out += [f"DELETE FROM saeima_bill_stages WHERE bill_id={b['id']} AND stage_kind='decision' AND "
                f"stage_name={q(s)} AND stage_result={q(r)} AND stage_date={q(d)};" for s, r, d in p["decisions"]]
        if p["people"] or p["replace"]:
            out.append(f"DELETE FROM saeima_bill_politicians WHERE bill_id={b['id']} AND role='submitter';")
            out += [f"INSERT INTO saeima_bill_politicians (id, bill_id, politician_id, role, created_at) "
                    f"VALUES ({i}, {b['id']}, {who}, 'submitter', {q(at)});" for i, who, at in p["old"]]
        if p["decide"]:
            out.append(f"DELETE FROM saeima_document_topics WHERE document_key={q(b['document_nr'])} AND input_hash={q(MANUAL)};")
        if p["decisions"] or p["institution"] or p["replace"] or p["text"] or p["topic"]:
            out.append("UPDATE saeima_bills SET " + ", ".join(f"{f}={q(b[f])}" for f in (
                "institutional_submitter", "current_stage", "current_status", "summary", "topic")) + f" WHERE id={b['id']};")
        old = p["old_facts"]
        who = b.get("referent_id")
        out.append(f"UPDATE saeima_bills SET submitted_on={q(old['submitted_on'])}, referent={q(old['referent'])}, "
                   f"referent_id={'NULL' if who is None else who}, page_read_at={q(old['read_at'])} WHERE id={b['id']};")
        for table, columns, rows in (("saeima_bill_committees", "role, name", sorted(old["committees"])),
                                     ("saeima_bill_deadlines", "stage_name, due", sorted(old["deadlines"].items()))):
            out.append(f"DELETE FROM {table} WHERE bill_id={b['id']};")
            out += [f"INSERT INTO {table} (bill_id, {columns}) VALUES ({b['id']}, {q(x)}, {q(y)});" for x, y in rows]
    return "\n".join([*out, "COMMIT;", ""])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", default=PRODUCTION_DB_PATH)
    ap.add_argument("--html", type=Path, default=HTML_DIR)
    ap.add_argument("--rollback", type=Path, required=True)
    ap.add_argument("--fix-submitter", nargs="*", default=[])
    ap.add_argument("--accept-removed", nargs="*", default=[])
    ap.add_argument("--texts", type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    index = _build_name_index(a.db)
    db = get_db(a.db)
    texts = json.loads(a.texts.read_text(encoding="utf-8")) if a.texts else {}
    plan, problems = build_plan(db, index, a.html, set(a.fix_submitter), texts, set(a.accept_removed))
    db.close()
    for x in problems:
        print("  JĀSKATĀS", x)
    sql = rollback_sql(plan, index)
    ready = a.rollback.read_text(encoding="utf-8").replace("\r\n", "\n") if a.rollback.exists() else None
    if not a.apply:
        if ready not in (None, sql):
            print(f"STOP: {a.rollback} jau ir ar citu plānu; tas var būt vienīgais ceļš atpakaļ. Dod citu nosaukumu.", file=sys.stderr)
            return 2
        a.rollback.write_text(sql, encoding="utf-8", newline="\n")
        print(f"plāns: {len(plan)} dokumenti; DB nav rakstīts nekas. Atgriešana: {a.rollback}")
        return int(bool(problems))
    if ready != sql:
        print("STOP: atgriešanas faila nav vai tas neatbilst plānam (pārtrauktu turpina ar jaunu failu)", file=sys.stderr)
        return 2
    init_saeima_bills(a.db)
    for p in plan:
        b = p["bill"]
        if p["replace"]:
            db = get_db(a.db)
            db.execute("DELETE FROM saeima_bill_politicians WHERE bill_id = ? AND role = 'submitter'", (b["id"],))
            db.execute("UPDATE saeima_bills SET institutional_submitter = NULL WHERE id = ?", (b["id"],))
            db.commit()
            db.close()
        write_missing(a.db, b["document_nr"], p["decisions"], p["institution"], p["people"])
        write_facts(a.db, b["document_nr"], p["facts"], index)
        if p["decide"]:
            db = get_db(a.db)
            record_decision(db, b["document_nr"], p["topic"], method="human", model=None, confidence=1.0,
                            input_hash=MANUAL, review_status="confirmed")
            db.close()
        if p["text"] or p["topic"]:
            describe_bill(a.db, b["document_nr"], p["text"])
    db = get_db(a.db)
    left, _ = build_plan(db, index, a.html, set(a.fix_submitter), texts, set(a.accept_removed))
    changed = [(p["bill"]["document_nr"], p["bill"]["current_stage"], p["bill"]["current_status"], *r) for p in plan
               if tuple(r := db.execute("SELECT current_stage, current_status FROM saeima_bills WHERE id = ?",
                                        (p["bill"]["id"],)).fetchone())
               != (p["bill"]["current_stage"], p["bill"]["current_status"])]
    db.close()
    print(f"piemērots {len(plan)}; atlikuši {len(left)}; mainīts posms vai statuss: {changed or 'nevienam'}")
    return int(bool(left or problems))


if __name__ == "__main__":
    raise SystemExit(main())
