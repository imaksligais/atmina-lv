"""Korektūras mehāniskās pārbaudes (`@quality-reviewer` § A–H). Tikai lasa.

    .venv/Scripts/python.exe scripts/quality_checks.py [--day YYYY-MM-DD] [--note ID]

Katra rinda: «pārbaudīti N, atrasti M». N = 0 → «nav pārbaudīts», nekad OK.
Izejas kods 1, ja ir FAIL vai BLOCKED. Gala verdiktu dod aģents (§ H lasījums).
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import src.db  # noqa: E402
from src.briefs import brief_subject_date, current_routine_day, generate_weekly_brief, routine_day_window  # noqa: E402
from src.db import REVIEW_QUEUE_AGE_DAYS, get_db, open_review_queue  # noqa: E402
from src.ingest_log import read_ingest_log  # noqa: E402
from src.lv_style import lint_lv_style_report  # noqa: E402
from src.render.weekly_brief import weekly_object_problems  # noqa: E402
from src.weekly_page import PEOPLE, VISUAL, parse_weekly_page  # noqa: E402
from src.routine import _daily_briefs_for, check_stance_coverage  # noqa: E402
from src.tools import _validate_brief_structure  # noqa: E402
from src.wiki_lint import lint_wiki_with_db  # noqa: E402

NOT_CHECKED = "nav pārbaudīts"

_CAMPAIGN = (r"MMN perspektīva|uzbrukuma leņķ|kampaņas ieteikum|"
             r"party_ideology|campaign_voice|pretuzbrukum")
CAMPAIGN_PATTERNS = re.compile(_CAMPAIGN + r"|ievainojamīb", re.IGNORECASE)
# Pamatojumos kails «ievainojamīb» bija tikai tehnisks (PHP, elektrotīkls): 12 no 12
# trāpījumiem visā DB (2026-12-22). Kampaņas nozīmē tā pieder politiķim vai partijai.
REASONING_PATTERNS = re.compile(
    _CAMPAIGN + r"|\b(?:politisk|pretiniek|oponent|kandidāt|partij|kampaņ|deputāt|ministr)\w*\s+(?:\w+\s+)?ievainojamīb",
    re.IGNORECASE,
)
# Sākums, ne robeža — aģents meklē arī citus laika apgalvojumus (§ C2).
TIME_PHRASES = ("vienā dienā", "tajā pašā dienā", "tās pašas dienas", "diennakts laikā",
                "nākamajā dienā", "dažu stundu laikā", "vienlaikus", "tajā pašā rakstā",
                "nedēļas laikā", "pēc nedēļas", "dažu dienu laikā")

# Rutīnas dienas logs [diena 05:00, diena+1 05:00) LV — nekad SQLite date('now')
# vai kalendāra date(col) = ?. Trīs iemesli, visi jau bijuši dzīvas kļūdas:
#
# 1. TIMEZONE. claims.created_at, contradictions.detected_at and
#    context_notes.created_at are WRITTEN with now_lv() (LV); date('now') is UTC.
#    Between 00:00 and 02:59 in Riga — exactly when the evening routine finishes —
#    the rows already carry tomorrow's LV date. political_tensions.created_at is the
#    opposite: UTC, so it is compared via datetime(created_at, 'localtime').
#    CLAUDE.md § Schema invariants: the repair belongs on the READER side, and no
#    fixed '+N hours' — Riga leaves summer time on 2026-10-25.
# 2. THE ROUTINE DAY IS NOT THE CALENDAR DAY. A routine that finishes after midnight
#    covers YESTERDAY (2026-08-15: 26 of 130 stored briefs have a subject day that
#    differs from their created_at day).
# 3. A CALENDAR-DAY FILTER DROPS THE ROUTINE'S OWN LATE ROWS (2026-09-25: 46/349
#    context notes, 41/366 tensions, 3/35 contradictions).
#    tests/test_prompt_routine_day.py bans the form here and in every prompt.
_DAY = "created_at >= ? AND created_at < ?"  # LV kolonna, BEZ localtime


class Report:
    def __init__(self):
        self.rows: list[tuple] = []

    def add(self, name: str, checked: int, found: int, bad: str = "LASI", detail: str = "",
            items=(), fail_on_empty: str = "") -> None:
        """`bad` = statuss, ja found > 0. `fail_on_empty` = iemesls, kāpēc 0 pārbaudītu ir FAIL."""
        if checked:
            status = bad if found else "OK"
        else:
            status = "FAIL" if fail_on_empty else NOT_CHECKED
            detail = fail_on_empty or detail
        self.rows.append((name, status, checked, found, detail, list(items)))


def _count(db, sql: str, params=()) -> int:
    return db.execute(sql, params).fetchone()[0]


def _short(text, n: int = 110) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def check_claims(db, rep: Report, day: str, w: tuple[str, str], weekly: bool) -> None:
    today = _count(db, f"SELECT COUNT(*) FROM claims WHERE claim_type = 'position' AND {_DAY}", w)

    # A late position may have entered during the hunt, so 2d is re-read here.
    cov = check_stance_coverage(db, day)
    m = re.search(r"(\d+)/(\d+)", cov["details"])
    unchecked = int(m[2]) - int(m[1]) if m else today
    bad = cov["status"] in ("missing", "partial")
    rep.add("A 2d pozīciju pārbaude", today, unchecked or int(bad), "LASI" if weekly else "BLOCKED",
            f"{cov['status']}: {cov['details']}")

    # CRITICAL — claims without source_url are invisible on the site.
    no_source = db.execute("""
        SELECT c.id, p.name, c.topic, c.stance FROM claims c
        JOIN tracked_politicians p ON c.opponent_id = p.id
        WHERE c.source_url IS NULL OR c.source_url = ''
        ORDER BY c.stated_at DESC LIMIT 20
    """).fetchall()
    rep.add("A source_url", _count(db, "SELECT COUNT(*) FROM claims"), len(no_source), "FAIL",
            "visa DB, visi claim_type; saraksts līdz 20",
            [f"#{r['id']} {r['name']} · {r['topic']}" for r in no_source])

    # Duplicate claims (same politician + topic + identical stance + same stated day).
    # Scope: the routine day's NEW positions (c2 in the window) against ALL positions.
    # Both sides filter claim_type='position' (Data Contract #4). 2026-09-26: the
    # unfiltered, unwindowed form returned 1 246 289 "duplicates" in >2 min — almost
    # all saeima_vote rows, where several votes on one bill on one day legitimately
    # share the motif text. Historic position duplicates are /audit-integrity
    # check 11's job, not this gate's.
    dupes = db.execute("""
        SELECT c1.id AS old_id, c2.id AS new_id, p.name, c1.topic
        FROM claims c2
        JOIN claims c1 ON c1.opponent_id = c2.opponent_id
            AND c1.topic = c2.topic AND c1.id < c2.id
            AND date(c1.stated_at) = date(c2.stated_at)
            AND c1.stance = c2.stance
            AND c1.claim_type = 'position'
        JOIN tracked_politicians p ON c1.opponent_id = p.id
        WHERE c2.claim_type = 'position'
          AND c2.created_at >= ? AND c2.created_at < ?          -- LV kolonna, BEZ localtime
        LIMIT 20
    """, w).fetchall()
    rep.add("A dublikāti", today, len(dupes), "FAIL", "rutīnas dienas pozīcijas",
            [f"#{r['new_id']} = #{r['old_id']} {r['name']} · {r['topic']}" for r in dupes])

    # Positions only — saeima_vote rows carry confidence 1.0 by construction and
    # would fill the whole list.
    high = db.execute(f"""
        SELECT c.id, p.name, c.topic, c.stance, c.confidence
        FROM claims c JOIN tracked_politicians p ON c.opponent_id = p.id
        WHERE c.claim_type = 'position' AND c.confidence > 0.9
          AND {_DAY.replace('created_at', 'c.created_at')}
        ORDER BY c.stated_at DESC
    """, w).fetchall()
    rep.add("A confidence > 0.9", today, len(high), "LASI", "rutīnas dienas pozīcijas",
            [f"#{r['id']} {r['name']} ({r['confidence']}): {_short(r['stance'])}" for r in high])

    # Vienīgā vārtu forma ir src.db.open_review_queue(): lasa KOLONNU review_status
    # (trigeri kopš 2026-08-03), ne `reasoning` prozu, un vecumu mēra no MARĶIERA
    # (review_status_at), ne no claim — 2026-08-22 vecā forma ražoja 19 viltus
    # pārkāpumus par iepriekšējā dienā marķētām rindām. Rindu te nefiltrē pēc dienas:
    # logs reiz paslēpa vecākās rindas, un tā sakrājās 119.
    queue = open_review_queue()
    aging = [r for r in queue if r["age_days"] > REVIEW_QUEUE_AGE_DAYS]
    rep.add("A NEEDS_REVIEW", len(queue), len(aging), "FAIL",
            f"{len(queue)} atvērtas, {len(aging)} vecākas par {REVIEW_QUEUE_AGE_DAYS} dienām",
            [f"#{r['id']} {r['name']} · {r['age_days']} d" for r in aging])

    # Desperation indicators measure the EXTRACTOR, so they count positions only:
    # saeima_vote rows have document_id NULL (all collapse into one "document") and
    # confidence 1.0 — on 2026-09-26 they made 145 of 174 rows and a false WARNING.
    density = db.execute(f"""
        SELECT document_id, COUNT(*) AS cnt, GROUP_CONCAT(DISTINCT p.name) AS politicians
        FROM claims c JOIN tracked_politicians p ON c.opponent_id = p.id
        WHERE c.claim_type = 'position' AND {_DAY.replace('created_at', 'c.created_at')}
        GROUP BY document_id HAVING cnt > 5
    """, w).fetchall()
    rep.add("A >5 pozīcijas no dokumenta", today, len(density), "LASI", "",
            [f"doc {r['document_id']}: {r['cnt']} · {r['politicians']}" for r in density])
    sure = _count(db, "SELECT COUNT(*) FROM claims WHERE claim_type = 'position' "
                      f"AND {_DAY} AND confidence >= 0.8", w)
    inflated = today > 5 and sure / today > 0.8
    rep.add("A confidence inflācija", today, sure if inflated else 0, "WARNING",
            f"confidence >= 0.8: {sure}/{today} (robeža > 80 %)")


def check_contradictions(db, rep: Report, w: tuple[str, str], period: str) -> None:
    unreviewed = db.execute("""
        SELECT c.id, p.name, c.topic, c.summary, c.severity
        FROM contradictions c JOIN tracked_politicians p ON c.opponent_id = p.id
        WHERE c.reviewed = 0
    """).fetchall()
    rep.add("B nepārskatītas (visas)", _count(db, "SELECT COUNT(*) FROM contradictions"), len(unreviewed),
            "LASI", "", [f"#{r['id']} {r['name']} · {r['topic']}" for r in unreviewed])

    # Atsauktai pretrunai (withdraw_contradiction, confirmed=-1) vecā puse var būt
    # apzināti dzēsta (#27, 2026-09-30) — tā nav publiska un nav bārenis.
    live = "COALESCE(c.confirmed, 1) != -1"
    broken = db.execute(f"""
        SELECT c.id, c.claim_old_id, c.claim_new_id
        FROM contradictions c
        LEFT JOIN claims c1 ON c.claim_old_id = c1.id
        LEFT JOIN claims c2 ON c.claim_new_id = c2.id
        WHERE (c1.id IS NULL OR c2.id IS NULL
            OR c1.source_url IS NULL OR c2.source_url IS NULL)
          AND {live}
    """).fetchall()
    rep.add("B atsauces", _count(db, f"SELECT COUNT(*) FROM contradictions c WHERE {live}"), len(broken),
            "FAIL", "", [f"#{r['id']}: {r['claim_old_id']} → {r['claim_new_id']}" for r in broken])

    # Operatora lēmums 2026-10-11: bloķē arī VIENA nepārskatīta rutīnas dienas rinda
    # (agrāk tikai tad, ja nebija pārskatīta neviena).
    day = "detected_at >= ? AND detected_at < ?"  # LV kolonna, BEZ localtime
    total = _count(db, f"SELECT COUNT(*) FROM contradictions WHERE {day}", w)
    done = _count(db, f"SELECT COUNT(*) FROM contradictions WHERE {day} AND reviewed = 1", w)
    rep.add("B @devils-advocate", total, total - done, "BLOCKED", f"{period} pretrunas ar reviewed=0")


def check_tensions(db, rep: Report, w: tuple[str, str], period: str) -> None:
    total = _count(db, "SELECT COUNT(*) FROM political_tensions")
    no_source = db.execute("""
        SELECT id, topic, description FROM political_tensions
        WHERE source_url IS NULL OR source_url = ''
    """).fetchall()
    rep.add("C source_url", total, len(no_source), "FAIL", "", [f"#{r['id']} {r['topic']}" for r in no_source])

    # store_tension now raises ValueError on hallucinated URLs, but historical rows
    # predate the guard. Audit both columns.
    orphans = db.execute("""
        SELECT pt.id, pt.topic, pt.source_url, pt.target_url
        FROM political_tensions pt
        WHERE (pt.source_url IS NOT NULL AND pt.source_url != ''
               AND NOT EXISTS (SELECT 1 FROM documents d WHERE d.source_url = pt.source_url))
           OR (pt.target_url IS NOT NULL AND pt.target_url != ''
               AND NOT EXISTS (SELECT 1 FROM documents d WHERE d.source_url = pt.target_url))
    """).fetchall()
    rep.add("C URL nav documents", total, len(orphans), "FAIL", "",
            [f"#{r['id']} {r['source_url']} → {r['target_url']}" for r in orphans])

    tension_rows = db.execute("""
        SELECT id, description AS text FROM political_tensions
        WHERE datetime(created_at, 'localtime') >= ?
          AND datetime(created_at, 'localtime') < ?      -- UTC kolonna, sk. CLAUDE.md
    """, w).fetchall()
    note_rows = db.execute(
        f"SELECT id, content AS text FROM context_notes WHERE note_type = 'context' AND {_DAY}", w).fetchall()
    flagged = [f"{kind} #{r['id']} «{p}»: …{_short(r['text'][max(0, r['text'].index(p) - 60):])}"
               for kind, rows in (("spriedze", tension_rows), ("piezīme", note_rows))
               for r in rows for p in TIME_PHRASES if p in (r["text"] or "")]
    rep.add("C2 laika apgalvojumi", len(tension_rows) + len(note_rows), len(flagged), "LASI",
            f"{period} spriedzes: {len(tension_rows)} · piezīmes: {len(note_rows)}", flagged)


def check_brief(db, rep: Report, brief, note_type: str, day: str, w: tuple[str, str]) -> None:
    # Fail CLOSED: trūkstošs pārskats ir neizdevusies pārbaude, nekad kluss PASS.
    # Vecā forma (`if today and …`) klusēja tieši tad, kad nebija apskatījusi neko.
    missing = "" if brief else f"{day} pārskats nav atrasts"
    content = brief["content"] if brief else ""
    problems = []
    if brief:
        # Tie paši noteikumi, ko glabājot piemēro store_context_note(), pēc note_type.
        try:
            _validate_brief_structure(content, note_type)
        except ValueError as e:
            problems = [ln[2:] for ln in str(e).splitlines() if ln.startswith("- ")]
        if note_type == "daily_brief" and not re.search(r"^## Galvenais\b", content, re.M):
            problems.append("Trūkst sekcija: ## Galvenais")
        if note_type == "weekly_brief":
            problems = list(dict.fromkeys(problems + weekly_object_problems(db, content)))
    rep.add("D pārskats", int(bool(brief)), len(problems), "FAIL",
            f"#{brief['id']} {note_type} · {brief['topic']}" if brief else "", problems, missing)

    if note_type == "weekly_brief" and (page := parse_weekly_page(content)) and page.start:
        # Skaitļi pret DB tagad: pārrakstīšanās vai pozīcijas, kas ienākušas pēc skeleta.
        def people(md: str) -> str:
            return re.split(rf"^## {PEOPLE}\s*$|^## {VISUAL}\s*$", md, flags=re.M)[1].strip()

        same = people(content) == people(generate_weekly_brief(week_start=page.start)) if page.people else False
        rep.add("D «Visvairāk runāja»", 1, int(not same), "LASI",
                "sakrīt ar skeletu" if same else "atšķiras no skeleta, ko tagad dod generate_weekly_brief()")

    hits = [m[0] for m in CAMPAIGN_PATTERNS.finditer(content)]
    rep.add("E pārskats", int(bool(brief)), len(hits), "FAIL", "kampaņas valoda",
            [f"«{h}»" for h in hits], missing and f"{missing} — neitralitātes pārbaude NAV izpildīta")
    recent = db.execute(f"SELECT id, reasoning FROM claims WHERE {_DAY} AND reasoning IS NOT NULL", w).fetchall()
    bad = [r["id"] for r in recent if REASONING_PATTERNS.search(r["reasoning"] or "")]
    rep.add("E pamatojumi", len(recent), len(bad), "FAIL", "kampaņas valoda claims.reasoning",
            [f"#{i}" for i in bad])


def check_wiki(rep: Report, day: str, w: tuple[str, str]) -> None:
    # Autoritatīvais svaiguma signāls ir lint STALE: frontmatter pozīciju skaits ≠ DB.
    r = lint_wiki_with_db()
    pages = r["stats"]["pages_scanned"]
    stale = [i for i in r["issues"] if i["type"] == "stale_frontmatter"]
    other = [i for i in r["issues"] if i["type"] != "stale_frontmatter"]
    rep.add("F wiki stale", pages, len(stale), "FAIL", "ja ir — palaid src.wiki.wiki_sync()",
            [f"{i['path']}: {i['detail']}" for i in stale])
    rep.add("G wiki lint", pages, len(other), "FAIL",
            " · ".join(f"{k} {r['stats'][k]}" for k in ("orphans", "broken_links", "isolated", "corrupt")),
            [f"{i['type']} {i['path']}: {i['detail']}" for i in other])

    # Žurnāls rotē pa mēnešiem; `wiki/log-ingest.md` ir tikai indekss, un līdz
    # 2026-09-26 te lasīja tā pēdējo rindu — prozu, kas nekad nevarēja nokrist.
    entries = read_ingest_log(last_n=100_000)
    stamps = [m[1] for e in entries
              if (m := re.match(r"- `(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})`", e))]
    in_day = [s for s in stamps if w[0] <= s < w[1]]
    rep.add("F ievākšanas žurnāls", len(stamps), int(not in_day), "FAIL",
            f"rutīnas dienā {len(in_day)} ieraksti, pēdējais {max(in_day)}" if in_day
            else f"rutīnas dienā {day} nav ierakstu (jaunākais {max(stamps, default='—')})",
            fail_on_empty="žurnālā 0 ierakstu ar laika zīmogu")


def check_style(rep: Report, brief) -> None:
    if not brief:
        rep.add("H lint_lv_style", 0, 0)
        return
    r = lint_lv_style_report(brief["content"])
    rep.add("H lint_lv_style", r["rules_run"], len(r["issues"]), "LASI",
            f"likumi {r['rules_run']}/{r['rules_total']} · skenēti {r['coverage_pct']} % teksta",
            [f"{i['rule']}: {_short(i['context'])}" for i in r["issues"]])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--day", type=date.fromisoformat, help="Rutīnas diena (noklusējums: current_routine_day())")
    parser.add_argument("--note", type=int, help="Pārskata context_notes id; nedēļas pārskatam obligāts")
    args = parser.parse_args(argv)
    if not Path(src.db.DB_PATH).exists():
        parser.error(f"Nav datubāzes: {src.db.DB_PATH}")
    db = get_db()
    db.execute("PRAGMA query_only = ON")
    try:
        brief, note_type = None, "daily_brief"
        span, period = None, "rutīnas dienas"
        day = args.day.isoformat() if args.day else None
        if args.note is not None:
            brief = db.execute("SELECT id, topic, content, created_at, note_type FROM context_notes WHERE id = ? "
                               "AND note_type IN ('daily_brief', 'weekly_brief')", (args.note,)).fetchone()
            if not brief:
                parser.error(f"#{args.note} nav dienas vai nedēļas pārskats.")
            note_type = brief["note_type"]
            if note_type == "daily_brief":
                subject = brief_subject_date(brief["topic"], brief["content"], brief["created_at"])
                if day and day != subject:
                    parser.error(f"#{args.note} ir par {subject}, ne {day}.")
                day = subject
            else:
                # Pārskats sedz visu nedēļu; dienas rindām noklusējums ir tās svētdiena, ne
                # pirmdienas rīts, kad pārskatu raksta un kurā vēl nav ne pozīciju, ne ielādes.
                monday = brief_subject_date(brief["topic"], brief["content"], brief["created_at"])
                sunday = (date.fromisoformat(monday) + timedelta(days=6)).isoformat()
                span, period = (routine_day_window(monday)[0], routine_day_window(sunday)[1]), "nedēļas"
                day = day or sunday
        day = day or current_routine_day()
        if args.note is None:
            # Kanoniskais lasītājs: pārskata identitāte ir tā TEMATA diena, nekad
            # created_at (2026-07-29 viltus zaļš) — ceturto vaicājumu te neraksti.
            brief = next(iter(_daily_briefs_for(db, day)), None)
        w = routine_day_window(day)
        rep = Report()
        check_claims(db, rep, day, w, note_type == "weekly_brief")
        check_contradictions(db, rep, span or w, period)
        check_tensions(db, rep, span or w, period)
        check_brief(db, rep, brief, note_type, day, w)
        check_wiki(rep, day, w)
        check_style(rep, brief)
    finally:
        db.close()

    print(f"Rutīnas diena {day}: logs [{w[0]}, {w[1]}) · pārskats "
          + (f"#{brief['id']} ({note_type})" if brief else "NAV ATRASTS") + "\n")
    print("| Pārbaude | Statuss | Skaits | Piezīme |\n|---|---|---|---|")
    for name, status, checked, found, detail, _ in rep.rows:
        print(f"| {name} | {status} | pārbaudīti {checked}, atrasti {found} | {detail} |")
    for name, status, _, found, _, items in rep.rows:
        if items:
            print(f"\n{name} ({status}):")
            for item in items:
                print(f"  - {item}")
    tally = {s: sum(r[1] == s for r in rep.rows) for s in ("BLOCKED", "FAIL", "WARNING", "LASI", NOT_CHECKED, "OK")}
    print("\nKopā: " + " · ".join(f"{k} {v}" for k, v in tally.items()))
    return int(bool(tally["BLOCKED"] or tally["FAIL"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
