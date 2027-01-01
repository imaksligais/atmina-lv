"""Daily routine enforcer for atmina.lv.

Queries DB state to report which steps of the daily routine are complete,
partial, or missing for a given date.
"""

import json
import os
import re
from datetime import datetime
from pathlib import Path

from src.db import get_db, now_lv_dt, today_lv, utc_to_lv
from src.scope import queue_politician_sql

_WIKI_INDEX_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wiki", "index.md")
_OUTPUT_INDEX_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "atmina", "index.html")

# Steps that operator deliberately defers to afternoon. Before 15:00 LV the
# routine reporter must surface 'waiting' (operator UX) rather than 'missing'
# (false-alarm backlog). See `project_daily_routine_timing` memory for the
# rationale.
_AFTERNOON_ONLY_STEPS = ("analysis", "transcripts", "daily_brief")
_MORNING_WINDOW_HOUR = 15  # local LV hour; before this, deferred steps wait

# Solis «backlog»: cik vecu (pid, doc) `subject` pāru drīkst palikt neizskatītiem,
# pirms rutīna vairs nav pabeigta. Bāzlīnija 0 izmērīta 2026-10-05 pēc vēsturiskā
# sweep (docs/audits/2026-10-05-backlog-sweep/); 20 ≈ divu dienu 12-doku limita
# atlikums. Lasa izsaukuma brīdī (moduļa globālais mainīgais), lai testi to var pārrakstīt.
STALE_PAIRS_MAX = 20
# Solis «transcripts»: cik dienu atpakaļ statuss meklē neizlasītu stenogrammu. Bez loga
# katra paneļa ielāde pārlasītu visas sēdes (~0,06 s katra); plānotājam loga nav.
TRANSCRIPT_WINDOW_DAYS = 60
STANCE_CHECK_DIR = Path(__file__).resolve().parents[1] / ".scratch" / "stance-check"


WEEKLY_TASKS = {
    "deep_check": "Padziļināta pretrunu pārbaude",
    "integrity_audit": "Datu integritātes audits",
    "saeima_vote_audit": "Saeimas balsojumu audits",
    "weekly_checks": "Pilnā testu kopa ar lēnajiem testiem",
    "db_backup": "Rezerves kopija",
    "scratch_cleanup": "Darba mapes .scratch tīrīšana",
}
STATE_LABELS = {"done": "Pabeigts", "waiting": "Gaida", "blocked": "Bloķēts", "n/a": "Nav darba"}


def weekly_status(db, now: datetime) -> dict:
    """Only recorded runs count. Weekly reminders never block today's work."""
    weekly = {}
    for key, label in WEEKLY_TASKS.items():
        row = db.execute(
            """SELECT timestamp, status, details FROM logs WHERE action=?
               AND (action!='integrity_audit' OR CASE WHEN json_valid(details)
                    THEN json_extract(details, '$.scope')='all' ELSE 0 END)
               ORDER BY id DESC LIMIT 1""", (key,),
        ).fetchone()
        last = row["timestamp"] if row else None
        due = not row or row["status"] != "success" or (now.date() - datetime.fromisoformat(last).date()).days >= 7
        details = "Izpilde nav reģistrēta"
        if row:
            details = last[:10] + (" · izpildīts" if row["status"] == "success" else " · kļūme")
            try:
                meta = json.loads(row["details"] or "{}")
                if "checked" in meta and "findings" in meta:
                    details += f" · pārbaudīts {meta['checked']}, atradumi {meta['findings']}"
                if key == "integrity_audit" and meta.get("exit"):
                    if meta["exit"] == 1:
                        details += " · ir atradumi"
                    else:
                        details = last[:10] + " · nav derīga pārbaudes rezultāta"
                        due = True
            except (TypeError, ValueError, AttributeError):
                details += " · nederīga atskaite"
                due = True
        weekly[key] = {"label": label, "last": last, "details": details, "due": due}
    return weekly


def _editorial_steps(db, day: str) -> tuple[dict, dict]:
    from src.briefs import approval_change, publish_approval_hash, publish_content_hash

    digest = publish_content_hash(db, day)
    if not digest:
        return ({"status": "n/a", "details": "Nav melnraksta"}, {"status": "n/a", "details": "Nav pārskata"})
    approval = db.execute("SELECT content_sha256 FROM publish_approvals WHERE subject_key=?", (day,)).fetchone()
    approved = bool(approval and approval[0]
                    and approval_change(approval[0], publish_approval_hash(db, day)) is None)
    decision = {"status": "done" if approved else "waiting",
                "details": "Pārskats apstiprināts" if approved else "Vajadzīga operatora atļauja šai versijai"}
    row = db.execute(
        """SELECT status, details FROM logs WHERE action='routine_review'
           AND CASE WHEN json_valid(details) THEN json_extract(details, '$.day') END=? ORDER BY id DESC LIMIT 1""", (day,),
    ).fetchone()
    if row:
        meta = json.loads(row["details"])
        if meta["sha256"] != digest:
            quality = {"status": "stale", "details": "Pārskats mainīts pēc korektūras"}
        else:
            passed = row["status"] == "success"
            quality = {"status": "done" if passed else "partial",
                       "details": f"{'PASS' if passed else 'BLOCKED'} · atradumi {meta['rounds']} · "
                                  f"izturēti testi {meta['tests_passed']}"}
    elif approved and day < "2026-12-13":
        quality = {"status": "n/a", "details": "Apstiprināts pirms korektūras žurnāla ieviešanas"}
    else:
        quality = {"status": "missing", "details": "Jāreģistrē korektūras un testu rezultāti"}
    quality["sha256"] = digest
    return quality, decision


def check_routine(
    target_date: str,
    db_path: str | None = None,
    now: datetime | None = None,
) -> dict:
    """Check completion status of all daily routine steps for target_date.

    Args:
        target_date: ISO date string (YYYY-MM-DD) to check.
        db_path: Optional DB path override (for testing).
        now: Optional LV-time datetime override. Defaults to ``now_lv_dt()``.
            Used to surface a 'waiting' status on analysis + daily_brief
            steps in the morning, when their absence is expected.

    Returns:
        Dict with 'date', 'all_complete', and 'steps' keys.
        Each step has 'status' ('done', 'n/a', 'partial', 'missing', 'stale',
        'waiting') and 'details'. 'n/a' means the step had nothing to do —
        complete, but deliberately not the same claim as 'done'.
    """
    db = get_db(db_path) if db_path else get_db()

    steps = {}
    steps["ingest"] = _check_ingest(db, target_date)
    steps["analysis"] = _check_analysis(db, target_date)
    steps["backlog"] = _check_stale_backlog(db, target_date)
    steps["transcripts"] = _check_transcripts(db, target_date)
    steps["stance"] = check_stance_coverage(db, target_date)
    steps["contradictions"] = _check_contradictions(db, target_date)
    steps["devils_advocate"] = _check_devils_advocate(db, target_date)
    steps["tensions"] = _check_tensions(db, target_date)
    steps["tendences"] = _check_tendences(db, target_date)
    steps["daily_brief"] = _check_daily_brief(db, target_date)
    steps["wiki_sync"] = _check_wiki_sync(db, target_date)
    steps["quality"], approval = _editorial_steps(db, target_date)
    steps["featured_image"] = _check_featured_image(db, target_date)
    steps["approval"] = approval
    steps["generate"] = _check_generate(db, target_date)
    steps["deploy"] = _check_deploy(db, target_date)

    current = now if now is not None else now_lv_dt()
    weekly = weekly_status(db, current)
    db.close()

    # Morning-window post-process. Only flip steps that are 'missing' for
    # today's date — never downgrade 'done'/'partial', never alter past-day
    # audits (operator might run check_routine on a backfill date long after).
    is_today = target_date == current.date().isoformat()
    if is_today and current.hour < _MORNING_WINDOW_HOUR:
        for key in _AFTERNOON_ONLY_STEPS:
            if steps[key]["status"] == "missing":
                steps[key] = {
                    "status": "waiting",
                    "details": f"Gaida pēcpusdienu (≥{_MORNING_WINDOW_HOUR}:00 LV)",
                }

    # `n/a` = "there was nothing for this step to do". It counts as complete —
    # a day with no new contradictions is not an unfinished day — but it must
    # NOT render as ✓, because the two are different facts and the difference
    # is exactly what hides a bad day. When ingest fails, steps 2-5 each find
    # nothing and each used to report ✓, so a dead day produced a wall of green
    # and "10/10" (cf. 2026-07-29 outage, and 08-02 where the morning chain
    # never ran). See CLAUDE.md § "A gate that cannot fail is not evidence".
    for step in steps.values():
        status = step["status"]
        step["state"] = status if status in STATE_LABELS else "blocked"
    next_step = next((k for k, s in steps.items() if s["state"] in ("blocked", "waiting")), None)
    state = steps[next_step]["state"] if next_step else "done"
    return {
        "date": target_date,
        "state": state,
        "state_label": STATE_LABELS[state],
        "next_step": next_step,
        "weekly": weekly,
        "all_complete": next_step is None,
        "steps": steps,
    }


def _check_wiki_sync(db, target_date: str) -> dict:
    """Check whether the wiki was synced AFTER the day's last stored position.

    Date granularity alone cannot fail on the case this step exists to catch.
    The morning ingest block stamps `wiki/index.md`, so a date-only comparison
    reports `done` for the rest of the day — including after the afternoon
    extraction has stored positions the sync never saw. Measured 2026-08-25
    (`@quality-reviewer`): `check_routine('2026-08-25')` said `wiki_sync: done`
    while **29 of 197 person pages were stale**, and the stale set was exactly
    that day's 29 speakers — every page's `db_count − wiki_count` equal to that
    politician's position count for the day, 0 mismatches. Sync file mtime 09:36,
    positions stored ~22:48.

    `src/wiki.py` has always written the full `_Atjaunots: YYYY-MM-DD HH:MM:SS_`
    stamp; only this reader threw the time away. Public surfaces are unaffected
    (`_load_wiki_profile()` strips the SYNC-AUTO block, so stale counts never
    reach atmina.lv) — the cost was that the routine status lied.
    """
    if not os.path.exists(_WIKI_INDEX_PATH):
        return {"status": "missing", "details": "wiki/index.md nav atrasts"}
    try:
        with open(_WIKI_INDEX_PATH, "r", encoding="utf-8") as f:
            content = f.read(500)
        import re
        match = re.search(
            r"Atjaunots: (\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}(?::\d{2})?))?", content
        )
        if not match:
            return {"status": "missing", "details": "Nav sync datuma wiki/index.md"}
        sync_date, sync_time = match.group(1), match.group(2)
    except (OSError, UnicodeDecodeError) as e:
        return {"status": "missing", "details": f"Nevar nolasīt wiki/index.md: {e}"}

    # ROUTINE day, not calendar day (CLAUDE.md § "A ROUTINE day is not a
    # calendar day"): the evening routine regularly syncs after midnight, and a
    # 00:53 sync on day+1 is the LAST step of day's work, not a stale one. So
    # the sync counts if it happened at or after the routine day's start
    # (05:00 LV) — a later stamp only ever covers MORE of the day's positions.
    # Measured 2026-09-03: sync 00:53 after the day's last position, step still ◐.
    from src.briefs import routine_day_window
    win_start, win_end = routine_day_window(target_date)
    if sync_date < win_start[:10]:
        return {"status": "stale", "details": f"Pēdējais sync: {sync_date}, šodien: {target_date}"}
    if sync_date == win_start[:10] and sync_time and f"{sync_date} {sync_time}" < win_start:
        # Same calendar date but before 05:00 — that is the PREVIOUS routine day's night.
        return {"status": "stale", "details": f"Pēdējais sync: {sync_date} {sync_time} (pirms rutīnas dienas sākuma), šodien: {target_date}"}

    # claims.created_at is LV (now_lv()) — no 'localtime' modifier here, and the
    # sync stamp is LV too, so the two compare directly as strings. Positions
    # stored after midnight belong to the routine day, hence the window.
    newest = db.execute(
        "SELECT MAX(created_at) AS ts FROM claims "
        "WHERE created_at >= ? AND created_at < ? AND claim_type = 'position'",
        (win_start, win_end),
    ).fetchone()
    newest_claim = newest["ts"] if newest else None

    if not newest_claim:
        return {"status": "done", "details": f"Wiki synced {sync_date} (0 dienas pozīciju)"}
    if not sync_time:
        # Pre-2026 stamps carried the date only; the moment is unrecoverable, so
        # say so instead of certifying a comparison that was never made.
        return {
            "status": "partial",
            "details": f"Wiki synced {sync_date}, bet bez laika — nevar pierādīt, ka sedz dienas pozīcijas",
        }

    sync_stamp = f"{sync_date} {sync_time if len(sync_time) == 8 else sync_time + ':00'}"
    if sync_stamp >= newest_claim:
        return {"status": "done", "details": f"Wiki synced {sync_stamp} (pēc dienas pēdējās pozīcijas)"}
    return {
        "status": "stale",
        "details": (
            f"Wiki synced {sync_stamp}, bet dienas pēdējā pozīcija {newest_claim} "
            "— sync pirms ekstrakcijas, lapas novecojušas"
        ),
    }


def _stale_data_page(db) -> str | None:
    """Brīdinājums, ja pozīciju datu lapa ir vecāka par jaunāko pozīciju.

    Šaurs renders (`--only=dashboard,blog,static,politiki`) atjauno index.html,
    bet ne pozicijas/spriedzes/temas/saites/x/zinas — 06. un 07.12.2026. tā live
    nonāca koks bez divu dienu pozīcijām, un šis solis rādīja ✓. `claims.created_at`
    ir LV laiks, tāpat kā faila mtime šajā datorā.
    """
    path = os.path.join(os.path.dirname(_OUTPUT_INDEX_PATH), "pozicijas-data.json")
    if not os.path.exists(path):
        return None
    row = db.execute("SELECT MAX(created_at) FROM claims WHERE claim_type = 'position'").fetchone()
    if not row or not row[0]:
        return None
    built = datetime.fromtimestamp(os.path.getmtime(path))
    if built >= datetime.fromisoformat(row[0]):
        return None
    return (
        f"pozicijas-data.json būvēts {built.strftime('%d.%m. %H:%M')}, jaunākā pozīcija "
        f"{row[0][:16]} — renderē arī pozicijas,temas,spriedzes,saites,x,zinas"
    )


def _check_generate(db, target_date: str) -> dict:
    """Check if static site was generated today (output/atmina/index.html exists and is fresh)."""
    if not os.path.exists(_OUTPUT_INDEX_PATH):
        return {"status": "missing", "details": "output/atmina/index.html nav atrasts"}

    mtime = datetime.fromtimestamp(os.path.getmtime(_OUTPUT_INDEX_PATH))
    from src.briefs import routine_day_window
    start, _ = routine_day_window(target_date)
    if mtime < datetime.fromisoformat(start):
        return {"status": "stale", "details": f"Vietne ģenerēta {mtime:%d.%m. %H:%M}, pirms rutīnas dienas"}

    stale_data = _stale_data_page(db)
    if stale_data:
        return {"status": "stale", "details": stale_data}

    latest_row = db.execute(
        """SELECT MAX(ts) as latest FROM (
               SELECT MAX(datetime(a.created_at, 'localtime')) as ts FROM analyses a
               UNION ALL
               SELECT MAX(created_at) as ts FROM context_notes
               UNION ALL
               SELECT MAX(created_at) as ts FROM claims
           )""",
    ).fetchone()

    if not latest_row or not latest_row["latest"]:
        return {"status": "done", "details": f"Vietne ģenerēta {mtime:%d.%m. %H:%M}"}

    latest_data = datetime.fromisoformat(latest_row["latest"])
    if mtime >= latest_data:
        return {"status": "done", "details": "Statiskā vietne ir aktuāla"}

    diff = latest_data - mtime
    hours = diff.total_seconds() / 3600
    return {
        "status": "stale",
        "details": f"Statiskā vietne novecojusi par {hours:.1f}h",
    }


def _deploy_details(row) -> dict:
    try:
        d = json.loads(row["details"] or "{}")
    except (ValueError, TypeError):
        return {}
    return d if isinstance(d, dict) else {}


def _describe_deploy(row) -> str:
    if row is None:
        return "pēdējais deploy: nav reģistrēts"
    version = _deploy_details(row).get("version_id")
    return f"pēdējais deploy {row['timestamp']}, versija {version or '—'}"


def _check_deploy(db, target_date: str) -> dict:
    """Solis 11: dienas pārskats (`_check_brief_deploy`) un pārējās apstiprinātās lapas.

    Nedēļas pārskats (`nedela-…`) un «Atradums» (`analizes/<slug>`) ir vietnē,
    ja jaunākā veiksmīgā deploy `approved_slugs` satur tā atslēgu un atļauja nav
    jaunāka par šo deploy (labojums prasa jaunu atļauju). Skaitās atļaujas līdz
    rutīnas dienas beigām. Ieraksts bez `approved_slugs` par tām neko nepierāda,
    tāpēc tad soli nosaka tikai dienas pārskats.
    """
    from src.briefs import routine_day_window

    step = _check_brief_deploy(db, target_date)
    latest = db.execute(
        "SELECT timestamp, details FROM logs WHERE action = 'deploy' AND status = 'success' "
        "ORDER BY timestamp DESC LIMIT 1"
    ).fetchone()
    live = _deploy_details(latest).get("approved_slugs") if latest else None
    if live is None:
        return step
    approvals = db.execute(
        "SELECT subject_key, approved_at FROM publish_approvals "
        "WHERE subject_key != ? AND approved_at < ? ORDER BY approved_at DESC, subject_key",
        (target_date, routine_day_window(target_date)[1]),
    ).fetchall()
    pending = [r["subject_key"] for r in approvals
               if r["subject_key"] not in live or r["approved_at"] > latest["timestamp"]]
    if not pending:
        return step
    more = f" un vēl {len(pending) - 3}" if len(pending) > 3 else ""
    names = f"{', '.join(pending[:3])}{more}"
    if step["status"] in ("missing", "stale"):
        return {**step, "details": f"{step['details']}; apstiprināts, bet nav izvietots: {names}"}
    return {"status": "stale", "details": f"Apstiprināts, bet nav izvietots: {names}; {_describe_deploy(latest)}"}


def _check_brief_deploy(db, target_date: str) -> dict:
    """Vai rutīnas dienas darbs tiešām aizgāja uz atmina.lv.

    Līdz 2026-09-24 rutīna beidzās ar «10. ģenerēšana», tāpēc diena ar
    apstiprinātu, bet nekad neaizsūtītu pārskatu rādījās zaļa. Pēdu raksta
    `scripts/deploy.sh` pēc īsta wrangler deploy (`logs.action='deploy'`,
    `timestamp` = LV `now_lv()`; `--dry-run` nelogo).

    Logs = RUTĪNAS diena (`routine_day_window`, 05:00 LV robeža): deploy 00:40
    nākamajā kalendārajā dienā ir iepriekšējās dienas pēdējais solis. Visas
    salīdzinātās kolonnas ir LV (`logs.timestamp`, `publish_approvals.approved_at`,
    `claims`/`context_notes.created_at`), tāpēc tās salīdzina tieši, bez laika joslas pārveides.

    Pārskata atļaujas atslēga ir blog slugs = pārskata subjekta datums
    (`brief_subject_date`), t.i. pati `target_date`.

    Dienai AR apstiprinātu pārskatu `done` prasa deploy, kas notika pēc
    atļaujas (jebkad vēlāk — arī nākamajā rītā, ne tikai rutīnas dienas logā)
    UN kura `details.approved_slugs` satur šo slugu: deploy.sh ieraksta slugu
    tikai tad, ja `blog/<slug>.html` bija aizsūtītajā kokā. Deploy bez sluga
    (lapa nebija renderēta, vai vecs ieraksts bez `approved_slugs`) nepierāda,
    ka pārskats ir dzīvs → `stale`. Dienai BEZ atļaujas paliek logs.

    Skaitās tikai `status='success'`: panelis raksta arī `failed`/`timeout`
    rindas, un neizdevies deploy neko nepublicēja.
    """
    from src.briefs import routine_day_window
    win_start, win_end = routine_day_window(target_date)

    def _newer_data(deployed_at: str):
        # claim_type='position' — tikai pozīcijas renderējas publiski (Datu kontrakts #4);
        # balsojumu claims pēc deploy vietni nepadara novecojušu.
        row = db.execute(
            "SELECT MAX(ts) AS ts FROM ("
            "  SELECT MAX(created_at) AS ts FROM claims"
            "  WHERE claim_type = 'position' AND created_at > ? AND created_at < ?"
            "  UNION ALL"
            "  SELECT MAX(created_at) AS ts FROM context_notes WHERE created_at > ? AND created_at < ?"
            ")",
            (deployed_at, win_end, deployed_at, win_end),
        ).fetchone()
        return row["ts"] if row else None

    def _settle(deploy) -> dict:
        newer = _newer_data(deploy["timestamp"])
        if newer:
            return {
                "status": "stale",
                "details": f"Pēc deploy ir jaunāki dati ({newer}); {_describe_deploy(deploy)}",
            }
        return {"status": "done", "details": _describe_deploy(deploy).capitalize()}

    in_window = db.execute(
        "SELECT timestamp, details FROM logs WHERE action = 'deploy' AND status = 'success' "
        "AND timestamp >= ? AND timestamp < ? ORDER BY timestamp DESC LIMIT 1",
        (win_start, win_end),
    ).fetchone()
    approval = db.execute(
        "SELECT approved_at FROM publish_approvals WHERE subject_key = ?",
        (target_date,),
    ).fetchone()
    approved_at = approval["approved_at"] if approval else None

    if not approved_at:
        if in_window is None:
            last_any = db.execute(
                "SELECT timestamp, details FROM logs WHERE action = 'deploy' AND status = 'success' "
                "ORDER BY timestamp DESC LIMIT 1"
            ).fetchone()
            return {
                "status": "n/a",
                "details": f"Nav apstiprināta pārskata un nav deploy; {_describe_deploy(last_any)}",
            }
        return _settle(in_window)

    after = db.execute(
        "SELECT timestamp, details FROM logs WHERE action = 'deploy' AND status = 'success' "
        "AND timestamp >= ? ORDER BY timestamp DESC",
        (approved_at,),
    ).fetchall()
    carrying = [r for r in after if target_date in (_deploy_details(r).get("approved_slugs") or [])]
    if carrying:
        # deploy.sh augšupielādē pilnu koku: live ir tas, ko nesa JAUNĀKAIS deploy.
        # Ja tas lapu vairs nenesa, lapa no atmina.lv ir pazudusi.
        if carrying[0] is not after[0]:
            return {
                "status": "stale",
                "details": (
                    f"Jaunākais deploy nesatur {target_date} — vēlākais deploy "
                    f"{after[0]['timestamp']} pārskata lapu vairs nenesa; {_describe_deploy(after[0])}"
                ),
            }
        return _settle(carrying[0])
    if after:
        return {
            "status": "stale",
            "details": (
                f"Pārskats apstiprināts {approved_at}; pēc tam deploy skaits: {len(after)}, bet "
                f"pārskata lapa {target_date} nebija nevienā izvietotajā kokā; {_describe_deploy(after[0])}"
            ),
        }
    if in_window is not None:
        return {
            "status": "stale",
            "details": f"Pārskats apstiprināts {approved_at} — pēc deploy; {_describe_deploy(in_window)}",
        }
    last_any = db.execute(
        "SELECT timestamp, details FROM logs WHERE action = 'deploy' AND status = 'success' "
        "ORDER BY timestamp DESC LIMIT 1"
    ).fetchone()
    return {
        "status": "missing",
        "details": f"Pārskats apstiprināts {approved_at}, bet pēc tam nav deploy; {_describe_deploy(last_any)}",
    }


def print_routine(target_date: str | None = None) -> dict:
    """Print a human-readable routine status report. Returns the check result."""
    # Windows default cp1252 stdout cannot encode the ✓/✗/◐/⚠/⏳ status icons
    # or Latvian diacritics in step labels. Reconfigure stdout to utf-8 for
    # this CLI entry only — module import must not mutate global stream state.
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    if target_date is None:
        # Rutīnas diena (sākas 05:00 LV), ne kalendāra: vakara rutīna 00:40
        # joprojām strādā pie vakardienas (src.briefs.routine_day_window).
        from src.briefs import current_routine_day
        target_date = current_routine_day()

    result = check_routine(target_date)

    status_icons = {
        "done": "\u2713",
        "n/a": "\u25cb",
        "partial": "\u25d0",
        "missing": "\u2717",
        "stale": "\u25d0",
        "waiting": "\u23f3",
    }
    step_labels = {
        "ingest": "1. Iel\u0101de (ingest)",
        "analysis": "2. Poz\u012bciju anal\u012bze",
        "backlog": "2b. Veci neizskat\u012bti p\u0101ri",
        "transcripts": "2e. Saeimas stenogrammas",
        "stance": "2d. Pozīciju neatkarīgā pārbaude",
        "contradictions": "3. Pretrunu p\u0101rbaude",
        "devils_advocate": "4. Devils-advocate p\u0101rskats",
        "tensions": "5. Spriedžu re\u0123istr\u0113\u0161ana",
        "tendences": "6. Konteksta piezīmes",
        "daily_brief": "7. Dienas p\u0101rskats",
        "featured_image": "8. Featured image \u0123ener\u0113\u0161ana",
        "wiki_sync": "9. Wiki sync",
        "generate": "10. Statisk\u0101s vietnes \u0123ener\u0113\u0161ana",
        "deploy": "11. Deploy",
        "quality": "Korektūra un testi",
        "approval": "Publicēšanas atļauja",
    }

    # Count 'n/a' separately in the header. "10/10 zaļi" has been reported
    # on days where several of those steps simply had nothing to do, which
    # reads as a fuller day than it was — and on a day the ingest silently
    # fails, EVERY downstream step has nothing to do.
    na = [k for k, v in result["steps"].items() if v["status"] == "n/a"]
    na_tail = f", soļi bez darba — {len(na)}" if na else ""
    if result["all_complete"]:
        print(f"✓ RUTĪNA PABEIGTA — {target_date}{na_tail}")
    else:
        missing = [
            k for k, v in result["steps"].items() if v["status"] not in ("done", "n/a")
        ]
        print(
            f"⚠ RUTĪNA NEPILNĪGA — nepabeigto soļu skaits {len(missing)} "
            f"({target_date}{na_tail}):"
        )

    if result.get("next_step"):
        print(f"  {result['state_label']} — turpināt ar soli «{step_labels[result['next_step']]}»")
    for key, step in result["steps"].items():
        icon = status_icons.get(step["status"], "?")
        label = step_labels.get(key, key)
        print(f"  {icon} {label} \u2014 {step['details']}")

    if result.get("weekly"):
        print("\nNedēļas darbi")
        for key, task in result["weekly"].items():
            if key == "db_backup":
                continue  # Below, with age and the exact backup command.
            print(f"  {'⚠' if task['due'] else '✓'} {task['label']} — {task['details']}")

    # needs_review poz\u012bcijas dienas log\u0101 \u2014 skelets t\u0101s izlai\u017e (src.briefs).
    try:
        from src.briefs import needs_review_day_claims
        _ndb = get_db()
        try:
            n_review = len(needs_review_day_claims(_ndb, target_date))
        finally:
            _ndb.close()
        print(f"  \u2192 J\u0101p\u0101rbauda \u0161odien: {n_review} (needs_review poz\u012bcijas, "
              "skelets t\u0101s izlai\u017e)")
    except Exception as e:
        print(f"  \u2192 J\u0101p\u0101rbauda \u0161odien: K\u013b\u016aDA \u2014 {type(e).__name__}: {e}")

    try:
        _bdb = get_db()
        try:
            print(f"  {db_backup_line(_bdb)}")
        finally:
            _bdb.close()
    except Exception as e:
        print(f"  \u26a0 \u0100r\u0113j\u0101 DB kopija: K\u013b\u016aDA \u2014 {type(e).__name__}: {e}")

    # Tikai šeit, ne check_routine(): tas iet tīklā (~1 s), un operatora panelis
    # check_routine() sauc katrā lapas ielādē. Statusu tas nemaina.
    try:
        from src.csp.freshness import freshness_line
        print(f"  {freshness_line()}")
    except Exception as e:
        print(f"  ⚠ Statistikas lapa: CSP pārbaude neizdevās — {type(e).__name__}: {e}")

    from src.saeima.law_pages import expired_line
    print(f"  {expired_line(Path(__file__).resolve().parents[1] / 'wiki' / 'laws', today_lv())}")

    # Ekstrakcijas sadal\u012bjuma pl\u0101ns (src/extraction_plan.py) \u2014 tikai p\u0113cpusdien\u0101
    # un tikai tad, ja anal\u012bzes solis nav pabeigts; pabeigta diena paliek klusa.
    analysis = result["steps"].get("analysis", {}).get("status")
    afternoon = target_date != today_lv().isoformat() or now_lv_dt().hour >= 15
    if analysis not in ("done", "n/a") and afternoon:
        try:
            from src.extraction_plan import format_plan_line, plan_extraction_batches
            plan = plan_extraction_batches(days=2)
            print(f"  \u2192 {format_plan_line(plan['summary'])} "
                  "\u2014 scripts/plan_extraction.py --days 2")
        except Exception as e:
            print(f"  \u2192 PL\u0100NS: K\u013b\u016aDA \u2014 {type(e).__name__}: {e} "
                  "(palaid scripts/plan_extraction.py)")

    # Junction-atgūšanas apsekojums (src/quoted_speaker.py::recovery_survey) —
    # arī pēcpusdienā, bet NE tikai atvērtai analīzei: atgūšana ir solis PĒC
    # galvenā fan-out, tātad tieši tad, kad analīze jau rādās pabeigta.
    if afternoon:
        try:
            import src.quoted_speaker as qs
            _rdb = get_db()
            try:
                survey = qs.recovery_survey(_rdb, days=2)
            finally:
                _rdb.close()
            print(f"  → {qs.format_recovery_line(survey)}, "
                  f"pārbaudīti {survey['checked']} "
                  f"{qs.lv_pairs(survey['checked'])} "
                  "— scripts/recovery_survey.py --days 2")
        except Exception as e:
            # Vārts, kas kļūdā pazūd, nav atšķirams no «nav pēcpusdiena».
            print(f"  → ATGŪŠANA: KĻŪDA — {type(e).__name__}: {e} "
                  "(palaid scripts/recovery_survey.py)")

    from src.confidence_drift import check_confidence_drift, format_drift_line
    drift_alerts = check_confidence_drift(days=7)
    if drift_alerts:
        print(f"\n\u26a0 CONFIDENCE DRIFT ({len(drift_alerts)} t\u0113mas):")
        for a in drift_alerts:
            # Rinda nes n ab\u0101s pus\u0113s \u2014 br\u012bdin\u0101jums bez sauc\u0113ja nav p\u0101rbaud\u0101ms
            # (verdikts 2026-09-07; 08-24 trauksme bija divi n<=3 paraugi).
            print(f"  {format_drift_line(a)}")

    diacritic_warning = _check_diacritic_health(target_date)
    if diacritic_warning:
        print(f"\n\u26a0 GARUMZĪMJU REGRESIJA ({target_date}): {diacritic_warning}")
        # (Here stood "Palaid: python scripts/scan_diacritics.py --list". That
        # script was deleted 2026-04-19 (94552450), and the line also handed out
        # bare `python`, which CLAUDE.md forbids — it resolves to a foreign venv
        # and the failure mode is a PARTIAL WRITE. It printed at exactly the T4
        # STOP moment, i.e. the worst time to be given a dead command.)

    # Vēstneša saturiskie akti — informatīva rinda, ne solis (sk.
    # `vestnesis_acts_for` docstring: Vēstnesis paliek ārpus rindas, bet akts
    # nedrīkst palikt neredzams). Saucējs rādās vienmēr, arī ar tukšu sarakstu.
    try:
        db = get_db()
        try:
            vest = vestnesis_acts_for(db, target_date)
        finally:
            db.close()
        if vest["total"]:
            print(
                f"\n\U0001f4dc VĒSTNEŠA AKTI ({target_date}): "
                f"{len(vest['acts'])} no {vest['total']} Vēstneša dokiem dienā"
            )
            for a in vest["acts"]:
                print(f"  • {a['id']} — {a['title']}")
        else:
            print(
                f"\n\U0001f4dc VĒSTNEŠA AKTI ({target_date}): "
                f"0 no 0 Vēstneša dokiem dienā (ielāde nav devusi nevienu)"
            )
    except Exception as e:
        print(f"\n\U0001f4dc VĒSTNEŠA AKTI ({target_date}): KĻŪDA — {type(e).__name__}: {e}")

    # Veci neizskatīti (pid, doc) `subject` pāri — saraksts pie soļa «backlog»
    # (sk. `stale_extraction_pairs`): dienas rinda tos vairs nepiedāvās.
    try:
        db = get_db()
        try:
            stale = stale_extraction_pairs(db, target_date)
        finally:
            db.close()
        if stale["main"]:
            print(
                f"\n🗂 VECI NEIZSKATĪTI PĀRI (scraped_at < {stale['cutoff']}): "
                f"{len(stale['main'])} — scripts/plan_stale_sweep.py"
            )
            for d in stale["main"][:15]:
                print(f"  • {d['doc_id']} — {d['name']} (pid {d['pid']}, {d['scraped_at']})")
            if len(stale["main"]) > 15:
                print(f"  … un vēl {len(stale['main']) - 15}")
    except Exception as e:
        print(f"\n🗂 VECI NEIZSKATĪTI PĀRI: KĻŪDA — {type(e).__name__}: {e}")

    try:
        from src.x_pool import COOKIES_DIR
        # Only numeric-name slot files (1.json, 2.json, ...) \u2014 skip
        # manifest.json and any other helper json placed in the dir.
        cookie_files = sorted(
            p for p in COOKIES_DIR.glob("*.json") if p.stem.isdigit()
        )
        legacy = COOKIES_DIR.parent / "x_cookies.json"
        if not cookie_files and legacy.exists():
            cookie_files = [legacy]
        print(f"\n\U0001f511 X/Twitter pool: {len(cookie_files)} cookie file(s)")
        for f in cookie_files:
            print(f"  \u2022 {f.name}")
    except Exception as e:
        print(f"\n\U0001f511 X/Twitter pool: KĻŪDA — {type(e).__name__}: {e}")

    # Coverage summary \u2014 informational, NOT a routine step (dark-zone deputies
    # are a standing P4 backlog, never a daily done/missing signal). Wrapped in
    # try/except like the X-pool block so a coverage error never breaks the
    # status print. Uses the same default DB as check_routine.
    try:
        from src.coverage import compute_coverage, format_coverage_summary
        print("\n" + format_coverage_summary(compute_coverage()))
    except Exception as e:
        print(f"\nPĀRKLĀJUMS: KĻŪDA — {type(e).__name__}: {e}")

    return result


BACKUP_WARN_DAYS = 7  # = scripts/backup_db.py CAP_DAYS: brīdina tajā dienā, kad kopija atkal atļauta


def db_backup_line(db) -> str:
    """Rinda par pēdējo ārējo DB kopiju (scripts/backup_db.py, reizi nedēļā).

    Brīdina, ja kopijas nav nekad vai tai ir vismaz 7 dienas: tukšs žurnāls
    ir sliktākais gadījums, ne «nav ko rādīt». `logs.timestamp` ir LV laiks.
    """
    row = db.execute(
        "SELECT MAX(timestamp) FROM logs WHERE action = 'db_backup' AND status = 'success'"
    ).fetchone()
    hint = "palaid scripts/backup_db.py"
    if not row or not row[0]:
        return f"⚠ Ārējā DB kopija: NAV NEVIENAS — {hint}"
    last = row[0][:10]
    age = (today_lv() - datetime.strptime(last, "%Y-%m-%d").date()).days
    if age >= BACKUP_WARN_DAYS:
        return f"⚠ Ārējā DB kopija: {age} d (pēdējā {last}) — {hint}"
    return f"Ārējā DB kopija: {age} d (pēdējā {last})"


def _check_diacritic_health(target_date: str) -> str | None:
    """Return a one-line warning if today's writes show diacritic stripping.

    Informational only — not a routine step. The validator at write time
    already prevents NEW corruption, so this just surfaces lingering
    pre-guardrail records or any that slipped through validation.
    """
    from src.briefs import routine_day_window
    from src.quality import validate_lv_diacritics
    # Rutīnas diena (05:00 LV robeža), ne kalendāra: 02:00 glabāta pozīcija
    # pieder vakardienas rutīnai. `claims.created_at` ir LV — bez modifikatora.
    start, end = routine_day_window(target_date)
    db = get_db()
    try:
        rows = db.execute(
            """SELECT stance, quote FROM claims
               WHERE created_at >= ? AND created_at < ?
                 AND claim_type != 'saeima_vote'""",
            (start, end),
        ).fetchall()
    finally:
        db.close()
    if not rows:
        return None
    bad = sum(
        1 for r in rows
        if not validate_lv_diacritics(r["stance"])[0]
        or not validate_lv_diacritics(r["quote"])[0]
    )
    if not bad:
        return None
    return f"{bad}/{len(rows)} šodienas pozīcijām nav garumzīmju"


# The morning steps that write a log action of their own, in run order.
# Vestnesis and the junction backstop write none, so they are observable only
# through the `morning_ingest` summary row.
_INGEST_LOG_ACTIONS = {
    "ingest": "RSS",
    "social_fetch_all": "X profili",
    "mentions_fetch": "X pieminējumi",
}


def _check_ingest(db, target_date: str) -> dict:
    """Vai ielāde ŠODIEN NOTIKA — nevis vai šodien kaut kas ir ierakstīts.

    Sākotnējā pārbaude skaitīja `documents` rindas ar šodienas `scraped_at`, un
    tas ir cits jautājums. 2026-08-02 viens ad-hoc `ingest_url.py` dokuments
    padarīja šo soli zaļu, kamēr rīta ķēde nebija palaista vispār: parasta diena
    dod 600–900 dokumentu, tā diena bija devusi 10. Tā pati forma slēpa 07-29
    outage. Autoritāte tagad ir žurnāls; dokumentu skaits ir tikai dekorācija
    virsū, jo tas neatbild uz uzdoto jautājumu.

    `logs.timestamp` un `documents.scraped_at` raksta `now_lv()`, tātad tās ir LV
    laika kolonnas, un logs iet BEZ laikjoslas modifikatora — sk. CLAUDE.md
    § Timestamp columns un `tests/test_timestamp_timezone_gate.py`. Logs ir
    RUTĪNAS diena (05:00 LV robeža): ielāde, kas beidzas 00:11, pieder
    vakardienai (2026-10-25 kalendāra filtrs to rādīja kā «nav palaists»).
    """
    from src.briefs import routine_day_window
    window = routine_day_window(target_date)
    row = db.execute(
        "SELECT COUNT(*) as cnt FROM documents WHERE scraped_at >= ? AND scraped_at < ?",
        window,
    ).fetchone()
    count = row["cnt"] if row else 0
    docs = f"jauno dokumentu skaits — {count}"

    # A legacy 5/5 could coexist with a failed mentions fetch (11.12.2026).
    mentions = db.execute(
        "SELECT id, status, CASE WHEN json_valid(details) THEN json_extract(details, '$.strategy') END "
        "AS strategy FROM logs WHERE action = 'mentions_fetch' AND timestamp >= ? AND timestamp < ? "
        "ORDER BY id DESC LIMIT 1", window,
    ).fetchone()
    if mentions and mentions["strategy"] == "timeline":
        docs += ". Pārbaudīti tikai sekoto X kontu ieraksti"

    summary = db.execute(
        "SELECT id, status, details FROM logs "
        "WHERE action = 'morning_ingest' AND timestamp >= ? AND timestamp < ? "
        "ORDER BY id DESC LIMIT 1",
        window,
    ).fetchone()
    if mentions and mentions["status"] != "success":
        state = {"partial": "daļēji iegūti", "skipped": "izlaisti"}.get(mentions["status"], "nav iegūti")
        docs += f". X pieminējumi {state}"
    from src.db import latest_profile_report
    profiles = latest_profile_report(db, window)
    if profiles:
        try:
            meta = json.loads(profiles["details"] or "{}")
            total = meta.get("total")
            if total and "failed_handles" in meta:
                missed = meta["failed_handles"]
                docs += f". X profili pārbaudīti: {total - len(missed)}/{total}"
                if missed:
                    docs += ". Jāpārbauda atkārtoti: " + ", ".join(missed)
            elif profiles["status"] != "success":
                docs += ". X profilu ielāde nepilnīga"
        except (ValueError, TypeError, AttributeError):
            return {"status": "partial", "details": f"Nederīga X profilu atskaite, {docs}"}
    social = {"fetch_all_twitter": profiles, "fetch_all_mentions": mentions}
    if any(row and row["status"] != "success" for row in social.values()):
        return {"status": "partial", "details": f"Ielāde nepilnīga, {docs}"}
    if summary is not None:
        if summary["status"] == "success":
            return {"status": "done", "details": f"rīta ķēde 5/5, {docs}"}
        detail = ""
        try:
            failed = (json.loads(summary["details"] or "{}") or {}).get("failed") or []
            if failed and all(social.get(k) and social[k]["id"] > summary["id"] for k in failed):
                return {"status": "done", "details": f"X dati ielādēti atkārtoti, {docs}"}
            if failed:
                detail = " — krita: " + ", ".join(failed)
        except (ValueError, TypeError, AttributeError):
            detail = " — nederīga atskaite"
        return {
            "status": "partial",
            "details": f"rīta ķēde NEPILNĪGA{detail}; {docs}",
        }

    ran = {
        r["action"]
        for r in db.execute(
            "SELECT DISTINCT action FROM logs WHERE timestamp >= ? AND timestamp < ? "
            f"AND action IN ({','.join('?' * len(_INGEST_LOG_ACTIONS))})",
            (*window, *_INGEST_LOG_ACTIONS),
        )
    }
    if not ran:
        return {
            "status": "missing",
            "details": f"ielāde šodien nav palaista ({docs})",
        }
    missing = [lbl for act, lbl in _INGEST_LOG_ACTIONS.items() if act not in ran]
    if missing:
        # The traceless case: stopping partway through the three manual calls
        # leaves no failure row anywhere, so the day looked like "no mentions
        # today" rather than "step 3 never ran" (2026-07-22, 07-28, 07-31).
        return {
            "status": "partial",
            "details": f"nav palaists: {', '.join(missing)}; {docs}",
        }
    if mentions and mentions["status"] != "success":
        return {"status": "partial", "details": docs}
    return {"status": "done", "details": f"{docs} (manuālais ceļš, bez kopsavilkuma)"}


def _check_analysis(db, target_date: str) -> dict:
    # Denominator: politicians who had an *analyzable* subject document today.
    # platform='vestnesis' is excluded to mirror get_pending_politicians /
    # get_politician_documents — Saeimas stenogrammas list dozens of MPs as
    # 'subject' and signed legal acts list signatories, none of which carry a
    # first-party position to extract. Without this filter they perpetually
    # flagged politicians as "unanalyzed" every session day (2026-06-05 incident:
    # Briškens/Kalējs phantom-flagged off vestnesis subject docs).
    # The politician-side scope is `src/scope.py`, NOT a local literal. This
    # denominator and `get_pending_politicians()` must answer the same question
    # — on 2026-08-02 they did not: the relay exclusion landed in the queue and
    # not here, and since a relay entity has a subject document on 26 of any 30
    # days, step 2 could essentially never report green again. A status that
    # can never be green is as useless as a gate that can never fail.
    from src.briefs import routine_day_window

    window = routine_day_window(target_date)
    politicians_with_docs = db.execute(
        f"""SELECT DISTINCT dp.politician_id AS opponent_id, tp.name
           FROM documents d
           JOIN document_politicians dp ON dp.document_id = d.id AND dp.role = 'subject'
           JOIN tracked_politicians tp ON tp.id = dp.politician_id
           WHERE d.scraped_at >= ? AND d.scraped_at < ?
             AND d.platform != 'vestnesis'
             AND {queue_politician_sql()}""",
        window,
    ).fetchall()

    if not politicians_with_docs:
        return {"status": "n/a", "details": "Nav politiķu ar jauniem dokumentiem"}

    # A politician counts as analyzed if EITHER signal is present:
    #   (a) a today-dated analyses row that COVERS every unreviewed analyzable
    #       subject doc — i.e. no such doc was scraped AFTER the politician's
    #       latest today-dated analyses row, OR
    #   (b) no remaining unreviewed analyzable subject doc (reviewed_at IS NULL).
    # Both are computed against the passed `db` — never get_pending_politicians,
    # which opens the default DB and would ignore the db_path the routine was
    # invoked with (test isolation / non-default-DB runs).
    #
    # The pre-2026-06-05 check used (a) alone, which produced phantom "trūkst"
    # flags: a doc reviewed via empty_doc_ids during a DB-lock retry whose
    # analyses row rolled back left the politician with reviewed docs but no
    # analyses row (Rajevskis). Signal (b) clears those. Combined with the
    # vestnesis exclusion in the denominator (Saeimas stenogrammas list dozens
    # of MPs as 'subject'), this keeps the status in step with the actual
    # claim-extractor backlog without going noisy on below-cap residuals
    # (e.g. bare-RT leftovers from the 12-doc cap stay "done" via signal (a)).
    #
    # (a) is NOT absolute (2026-07-16 fix): an analyses row only vouches for docs
    # the extraction session actually saw — those scraped BEFORE it. A morning
    # backfill writes today-dated analyses rows; docs that arrive LATER the same
    # day are not covered and must reopen the politician as pending. Otherwise a
    # 12-pending status masked 20 real (Kulbergs/Rinkēvičs/Rajevskis unreviewed
    # docs hidden behind their morning rows). "Later" = documents.scraped_at
    # after MAX(analyses.created_at); below-cap residuals stay done because their
    # docs predate the row.
    pending_names = []
    analyzed_count = 0
    for p in politicians_with_docs:
        pid = p["opponent_id"]
        analysis_row = db.execute(
            "SELECT MAX(created_at) AS max_ca FROM analyses "
            "WHERE opponent_id = ? AND datetime(created_at, 'localtime') >= ? "
            "AND datetime(created_at, 'localtime') < ?",
            (pid, *window),
        ).fetchone()
        max_ca = analysis_row["max_ca"] if analysis_row else None
        if max_ca:
            # Mixed-tz compare (this repo's trap family): documents.scraped_at is
            # LV (now_lv()), analyses.created_at is UTC. Convert the analyses bound
            # UTC→LV in Python via utc_to_lv() (Europe/Riga, DST-correct and
            # independent of the host's timezone — SQLite 'localtime' is not)
            # before comparing; without it the compare lies in the 00:00–03:00 LV
            # window when overnight/morning backfills run. A doc scraped after the shifted bound arrived AFTER the
            # analysis and reopens the politician.
            max_ca_lv = utc_to_lv(datetime.fromisoformat(max_ca)).strftime("%Y-%m-%d %H:%M:%S")
            has_late_doc = db.execute(
                """SELECT 1 FROM documents d
                   JOIN document_politicians dp ON dp.document_id = d.id AND dp.role = 'subject'
                   WHERE dp.politician_id = ?
                     AND d.scraped_at >= ? AND d.scraped_at < ?
                     AND d.platform != 'vestnesis'
                     AND d.reviewed_at IS NULL
                     AND d.scraped_at > ?
                   LIMIT 1""",
                (pid, *window, max_ca_lv),
            ).fetchone()
            if has_late_doc:
                pending_names.append(p["name"])
            else:
                analyzed_count += 1
            continue
        has_unreviewed = db.execute(
            """SELECT 1 FROM documents d
               JOIN document_politicians dp ON dp.document_id = d.id AND dp.role = 'subject'
               WHERE dp.politician_id = ?
                 AND d.scraped_at >= ? AND d.scraped_at < ?
                 AND d.platform != 'vestnesis'
                 AND d.reviewed_at IS NULL
               LIMIT 1""",
            (pid, *window),
        ).fetchone()
        if has_unreviewed:
            pending_names.append(p["name"])
        else:
            analyzed_count += 1

    total = len(politicians_with_docs)

    if not pending_names:
        return {"status": "done", "details": f"{total}/{total} politiķi analizēti"}
    if analyzed_count == 0:
        return {"status": "missing", "details": f"0/{total} analizēti, trūkst: {', '.join(pending_names)}"}
    return {"status": "partial", "details": f"{analyzed_count}/{total} analizēti, trūkst: {', '.join(pending_names)}"}


def check_stance_coverage(db, day: str) -> dict:
    """Compare final position IDs with 2d reports, including late/backdated additions."""
    from src.briefs import routine_day_window

    expected = {r[0] for r in db.execute(
        "SELECT id FROM claims WHERE claim_type='position' AND created_at >= ? AND created_at < ?",
        routine_day_window(day),
    )}
    if not expected:
        return {"status": "n/a", "details": "Nav jaunu pozīciju"}

    checked = set()
    invalid = []
    grades = {"A_WITHDRAW", "B_REWRITE", "C_LANGUAGE", "D_OK", "U_UNVERIFIABLE"}
    for path in sorted(STANCE_CHECK_DIR.glob(f"{day}*.json")):
        if path.stem != day and not path.stem.startswith(f"{day}-"):
            continue
        if path.stem.startswith(f"{day}-fixes"):
            continue  # Correction lists share the date prefix but are not reviews.
        try:
            rows = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            invalid.append(path.name)
            continue
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) and type(row.get("id")) is int
            and isinstance(row.get("grade"), str) and row["grade"] in grades
            and isinstance(row.get("why"), str) and row["why"].strip()
            for row in rows
        ):
            invalid.append(path.name)
            continue
        checked.update(row["id"] for row in rows)

    missing = expected - checked
    count = len(expected) - len(missing)
    details = f"Pārbaudīto pozīciju skaits — {count}/{len(expected)}"
    if missing:
        details += "; trūkst ID " + ", ".join(map(str, sorted(missing)))
    if invalid:
        details += "; nederīgas atskaites: " + ", ".join(invalid)
    status = "done" if not (missing or invalid) else ("partial" if count else "missing")
    return {"status": status, "details": details}


# Vēstneša akti, kas nav sludinājumu klase. Prefikss, nevis satura meklējums:
# vestnesis.lv virsraksts ir akta veids, un šie trīs sākumi atdala valdības,
# parlamenta un prezidenta aktus no izsolēm, mantojumiem, UR ziņām un tiesu
# uzaicinājumiem. Mērīts 2026-09-06: 24 doki no 2 149 sākas ar «Ministru
# kabineta», 0 ar pārējiem diviem — tātad vārts uzrāda 0–1 doku dienā, nevis
# pusi laidiena.
_VESTNESIS_ACT_TITLE_PREFIXES = ("Ministru kabineta", "Saeimas", "Valsts prezidenta")


def vestnesis_acts_for(db, target_date: str) -> dict:
    """Vēstneša saturiskie akti dienā — ``{"total": M, "acts": [{id, title}]}``.

    Informatīvs vārts, NEVIS rutīnas solis: te nav ko «pabeigt», un solis, kas
    vienmēr ir zaļš, ir vārts, kas nevar krist (CLAUDE.md § Working
    Conventions). Uzdevums ir cits — Vēstnesis paliek ārpus ekstrakcijas rindas
    (`src/analyze.py`), tāpēc bez šī saraksta saturisks akts nesasniedz nevienu
    virsmu. Mērīts 2026-09-06: 2 149 `platform='vestnesis'` doki (30.04.–04.09.),
    11 claims kopā. 2026-08-26 cena bija doc 95670 «Ministru kabineta krīzes
    vadības sēdes protokols» ar septiņiem valdības uzliktiem termiņiem —
    tās dienas pārskata galvenā tēma, `reviewed_at IS NULL`, neizlasīts.

    Šis informatīvais Vēstneša saraksts paliek pie ielādes kalendāra dienas.
    Rutīnas 1. un 2. solis izmanto plkst. 05.00 robežu. Vēstneša dokumenti
    2. soļa analīzes rindā neietilpst.

    Saucējs (`total`) atgriežas vienmēr, arī tad, kad `acts` ir tukšs: bez tā
    «nav aktu» un «nebija neviena Vēstneša doka» izskatītos vienādi.
    """
    rows = db.execute(
        """SELECT id, title FROM documents
           WHERE platform = 'vestnesis' AND DATE(scraped_at) = ?
           ORDER BY id""",
        (target_date,),
    ).fetchall()
    acts = [
        {"id": r["id"], "title": r["title"]}
        for r in rows
        if (r["title"] or "").startswith(_VESTNESIS_ACT_TITLE_PREFIXES)
    ]
    return {"total": len(rows), "acts": acts}


def stale_extraction_pairs(db, target_date: str) -> dict:
    """Veci neizskatīti (pid, doc) `subject` pāri — ``{"main", "vestnesis", "cutoff"}``.

    Dienas rinda (`get_pending_politicians`, `plan_extraction.py --days 2`)
    skatās tikai `scraped_at` logu: doks, ko logā neapstrādā, izkrīt uz visiem
    laikiem. 2026-10-05 vēsturiskais sweep tā atrada 2 178 pārus. Šis ir pāru
    līmenis (`document_politicians.extracted_at`), ne dokumenta `reviewed_at`:
    dokumenta zīmogs sedz visus tajā nosauktos, tāpēc jauna politiķa pāris dokā,
    ko jau izskatīja cits politiķis, citādi būtu neredzams (15. Saeimas jaunie
    deputāti — 0 pozīciju līdz 10-05).

    Robeža = `routine_day_window(target_date)` sākums mīnus viena rutīnas diena:
    rinda ņem `--days 2`, tāpēc vakardienas doki vēl ir tās tvērumā.
    `documents.scraped_at` ir LV laika kolonna, salīdzina tieši.

    Tvērums = rindas politiķu tvērums (`queue_politician_sql`). Pāris, kam jau
    ir jebkura claim no šī doka, neskaitās. Vēstnesis ir apzināti ārpus rindas,
    tāpēc atgriežas atsevišķi un soli neietekmē.
    """
    from datetime import date, timedelta

    from src.briefs import routine_day_window

    prev = (date.fromisoformat(target_date) - timedelta(days=1)).isoformat()
    cutoff = routine_day_window(prev)[0]
    rows = db.execute(
        f"""SELECT dp.politician_id AS pid, tp.name, d.id AS doc_id,
                  d.platform, d.scraped_at
           FROM document_politicians dp
           JOIN documents d ON d.id = dp.document_id
           JOIN tracked_politicians tp ON tp.id = dp.politician_id
           WHERE dp.role = 'subject'
             AND dp.extracted_at IS NULL
             AND NOT EXISTS (SELECT 1 FROM claims c
                             WHERE c.opponent_id = dp.politician_id
                               AND c.document_id = dp.document_id)
             AND {queue_politician_sql()}
             AND d.scraped_at < ?
           ORDER BY d.scraped_at, d.id, dp.politician_id""",
        (cutoff,),
    ).fetchall()
    main, vest = [], []
    for r in rows:
        item = {
            "pid": r["pid"], "name": r["name"], "doc_id": r["doc_id"],
            "platform": r["platform"], "scraped_at": r["scraped_at"],
        }
        (vest if r["platform"] == "vestnesis" else main).append(item)
    return {"main": main, "vestnesis": vest, "cutoff": cutoff}


def _check_stale_backlog(db, target_date: str) -> dict:
    """Solis «backlog»: veci neizskatīti pāri virs `STALE_PAIRS_MAX` → 'partial'.

    Abi saucēji redzami vienmēr; Vēstnesis ir tikai informācijai.
    """
    stale = stale_extraction_pairs(db, target_date)
    n, m = len(stale["main"]), len(stale["vestnesis"])
    # Skaitlis aiz kola — bez locījuma saskaņošanas; etiķete jau saka «veci neizskatīti pāri».
    details = (
        f"galvenās platformas: {n} (slieksnis {STALE_PAIRS_MAX}); "
        f"Vēstnesis: {m} (tikai informācijai)"
    )
    if n <= STALE_PAIRS_MAX:
        return {"status": "done", "details": details}
    return {"status": "partial", "details": f"{details} — scripts/plan_stale_sweep.py"}


def _check_transcripts(db, target_date: str) -> dict:
    """Solis «transcripts»: ielādēta Saeimas stenogramma, kuras runātāji nav izlasīti."""
    from datetime import date, timedelta

    from src.vestnesis import pending_transcripts

    since = (date.fromisoformat(target_date) - timedelta(days=TRANSCRIPT_WINDOW_DAYS)).isoformat()
    docs = pending_transcripts(db, since)
    if not docs:
        return {"status": "n/a", "details": f"Nav neizlasītu stenogrammu ({TRANSCRIPT_WINDOW_DAYS} dienu logs)"}
    parts = [f"{d['sitting_day']} (dok. {d['document_id']}): gaida {len(d['pending'])}"
             + (f", bez saites {len(d['missing'])}" if d["missing"] else "") for d in docs]
    return {"status": "partial" if any(d["done"] for d in docs) else "missing",
            "details": "; ".join(parts) + " — scripts/plan_transcripts.py"}


def _log_details_date(details: str | None) -> str | None:
    """The ROUTINE day a `logs.details` blob names, or None when it names none.

    Every `contradiction_hunt` row written since the trace was introduced carries
    `{"date": "YYYY-MM-DD", ...}` — the day the hunt covered, not the moment it
    finished. Legacy or hand-written rows may carry neither valid JSON nor the
    key; those return None so the caller can fall back to the timestamp.
    """
    if not details:
        return None
    try:
        parsed = json.loads(details)
    except (TypeError, ValueError):
        return None
    if not isinstance(parsed, dict):
        return None
    value = parsed.get("date")
    return value if isinstance(value, str) and len(value) >= 10 else None


def _hunt_logged_for(db, target_date: str) -> bool:
    """True when a `contradiction_hunt` log row proves the hunt ran FOR *target_date*.

    Keyed on the day the hunt COVERED (`details.date`), not on `DATE(timestamp)`.
    The evening routine routinely finishes after midnight — 4 of the 9 hunt rows
    on record carry an LV timestamp in the 00:00–01:59 band — and row #654702 is
    both halves of the defect in one row: `details.date` 2026-08-24, timestamp
    2026-08-25 00:36. Reading the timestamp reported step 3 as unproven for the
    day it actually covered AND as proven for a day it never touched. The step
    exists precisely so an honest zero is distinguishable from "never ran"
    (CLAUDE.md § a gate that cannot fail is not evidence), so a false green here
    is the worse half.

    The ±1 day timestamp window only narrows the scan; `details.date` decides.
    """
    return bool(_hunt_rows_for(db, target_date))


def _hunt_rows_for(db, target_date: str) -> list[dict]:
    """Parsētas `contradiction_hunt` rindas, kas pieder *target_date* (sk. `_hunt_logged_for`).

    Vecā rinda bez JSON vai bez `date` (piesaistīta pēc timestamp) → `{}`.
    """
    rows = db.execute(
        "SELECT timestamp, details FROM logs WHERE action = 'contradiction_hunt' "
        "AND (DATE(timestamp) BETWEEN DATE(?, '-1 day') AND DATE(?, '+1 day') "
        "     OR (json_valid(details) AND substr(json_extract(details, '$.date'), 1, 10) = ?))",
        (target_date, target_date, target_date),
    ).fetchall()
    # Otrā OR daļa: pēda, kas ierakstīta vēlāk par ±1 dienu (log_hunt_trace(day=…)),
    # joprojām pieder dienai, ko tā nosauc — `details.date` izšķir, ne timestamp.
    found = []
    for row in rows:
        logged = _log_details_date(row["details"])
        if logged is not None:
            if logged[:10] == target_date:
                found.append(json.loads(row["details"]))
            continue
        # No self-declared day: fall back to the write moment (legacy rows).
        if (row["timestamp"] or "")[:10] == target_date:
            found.append({})
    return found


def hunt_scope(db, day: str, votes_days: bool = True) -> dict:
    """Ko rutīnas 3. solim jāpārbauda dienā *day* (rutīnas diena, 05:00 robeža).

    claim_ids — visas dienas `position` pozīcijas (embedding pāreja katrai);
    voter_ids — no tām politiķi ar ≥1 nodotu balsi (Par/Pret/Atturas, Data
    Contract 4b) — viņiem obligāta hunter strukturālā pāreja (T9).
    votes_days — balsotājs → sēžu dienas, kurām jāpalaiž `vote_candidates.py
    --votes-day` (tikai dienas, kurās viņš pats nodevis balsi): (1) sēdes diena,
    kurā ir viņa šodien glabāta pozīcija ar `stated_at` tajā dienā (stenogramma
    iznāk nedēļu pēc sēdes — 04.12.2026. tādi bija 39 pāri, un nevienam
    `--votes-day` netika palaists); (2) diena, kuras balsojumi ielādēti pēc
    šī deputāta paša pēdējās agrākās pēdas (jauns ir balsojums, #56 klase). Ne
    «katra agrāka sēde». Abas kolonnas ir LV laikā (`saeima_votes.created_at`,
    `logs.timestamp`). `votes_days=False` to izlaiž (statusa ceļš: ~1,6 s uz īstās DB).
    """
    from src.briefs import routine_day_window
    window = routine_day_window(day)
    rows = db.execute(
        "SELECT id, opponent_id, substr(stated_at, 1, 10) FROM claims WHERE claim_type = 'position' "
        "AND created_at >= ? AND created_at < ? ORDER BY id",
        window,
    ).fetchall()
    pids = sorted({r[1] for r in rows})
    marks = ",".join("?" * len(pids))
    voters = sorted(
        r[0] for r in db.execute(
            "SELECT DISTINCT politician_id FROM saeima_individual_votes "
            f"WHERE vote IN ('Par','Pret','Atturas') AND politician_id IN ({marks})",
            pids,
        )
    ) if pids else []
    days_by_voter: dict[int, list[str]] = {}
    if voters and votes_days:
        # «Jauns balsojums» ir jauns ŠIM deputātam: ielādēts pēc viņa paša pēdējās agrākās rutīnas
        # dienas PIRMĀS pēdas (04.12.2026. Stepaņenko pēdējo reizi pārbaudīta 30.11., tāpēc 03.12.
        # balsojums 8691 viņai bija jauns, lai gan dienas kopējā pēda jau bija). Liekā diena ir tikai
        # lieka izdruka, iztrūkstošā — robs. Ārpus rutīnas pēdas (`date: '<darbs>-YYYY-MM-DD'`)
        # neskaitās. Deputātam bez pēdas — pēc pēdējās kopējās pēdas; ja nav nevienas, šīs dienas ielādētie.
        earlier: list[tuple[str, str, set]] = []
        for r in db.execute("SELECT timestamp, details FROM logs "
                            "WHERE action = 'contradiction_hunt' AND json_valid(details) ORDER BY timestamp"):
            d = json.loads(r["details"])
            traced_day = str(d.get("date") or "")[:10] if isinstance(d, dict) else ""
            if traced_day[:4].isdigit() and traced_day < day:
                listed = d.get("politician_ids")
                earlier.append((traced_day, r["timestamp"], set(listed) if isinstance(listed, list) else set()))

        def first_trace(own: list[tuple[str, str, set]]) -> str | None:
            last_day = max((d for d, _, _ in own), default=None)
            return min((ts for d, ts, _ in own if d == last_day), default=None)

        everyone = first_trace(earlier) or window[0]
        loaded_after = {pid: first_trace([t for t in earlier if pid in t[2]]) or everyone for pid in voters}
        stated = {(r[1], r[2]) for r in rows}
        for pid, vote_day, loaded in db.execute(
            "SELECT siv.politician_id, sv.vote_date, MAX(sv.created_at) "
            "FROM saeima_individual_votes siv JOIN saeima_votes sv ON sv.id = siv.vote_id "
            f"WHERE siv.vote IN ('Par','Pret','Atturas') AND siv.politician_id IN ({marks}) "
            "GROUP BY siv.politician_id, sv.vote_date ORDER BY sv.vote_date",
            pids,
        ):
            if (loaded or "") >= loaded_after[pid] or (pid, vote_day) in stated:
                days_by_voter.setdefault(pid, []).append(vote_day)
    return {"claim_ids": [r[0] for r in rows], "politician_ids": pids, "voter_ids": voters,
            "votes_days": days_by_voter}


HUNT_VERDICTS = ("VĀJŠ", "FALSE", "NESKAIDRS")
_FP_CLASS_RE = re.compile(r"FP[1-8]")


def load_rejected_candidates(rejected_dir, groups) -> list[dict]:
    """Sapludina mednieku pašu rakstītos `rejected-<grupa>.json` failus vienā sarakstā.

    Līdz 2026-12-04 orķestrators ~90 ierakstus katrā rutīnā pārrakstīja ar roku no
    aģentu atskaitēm. `groups` ir DISPATCHĒTO grupu vārdi un nāk no saucēja — mapes
    saturs vien nepierāda, ka visi mednieki failu uzrakstīja. Tukšs `[]` ir derīgs
    (mednieks izvērtēja un neko nenoraidīja). Krīt (ValueError), ja grupai nav faila,
    mapē ir fails bez dispatchētas grupas, vai ierakstam trūkst `claim_new`, `why`
    vai derīga `verdict`; `fp_class` drīkst būt tikai FP1–FP8 vai tukšs — spriedums
    («nav pretrunas», NESKAIDRS) iet `verdict` laukā, ne klasē.
    """
    folder = Path(rejected_dir)
    groups = [str(g) for g in groups]
    if not groups or len(groups) != len(set(groups)):
        raise ValueError(f"groups jābūt netukšam sarakstam bez atkārtojumiem: {groups}")
    problems: list[str] = []
    merged: list[dict] = []
    for group in groups:
        path = folder / f"rejected-{group}.json"
        if not path.exists():
            problems.append(f"grupai {group} nav faila {path.name}")
            continue
        try:
            entries = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            problems.append(f"{path.name}: nav derīgs JSON ({e})")
            continue
        if not isinstance(entries, list):
            problems.append(f"{path.name}: nav JSON saraksts")
            continue
        for i, entry in enumerate(entries):
            where = f"{path.name}[{i}]"
            if not isinstance(entry, dict):
                problems.append(f"{where}: nav objekts")
                continue
            for key in ("claim_new", "why"):
                if entry.get(key) in (None, ""):
                    problems.append(f"{where}: trūkst {key}")
            if entry.get("verdict") not in HUNT_VERDICTS:
                problems.append(f"{where}: verdict {entry.get('verdict')!r} nav no {HUNT_VERDICTS}")
            if entry.get("fp_class") and not _FP_CLASS_RE.fullmatch(str(entry["fp_class"])):
                problems.append(f"{where}: fp_class {entry['fp_class']!r} nav FP1–FP8 (spriedumu raksti verdict laukā)")
            merged.append({**entry, "group": group})
    stray = sorted(p.name for p in folder.glob("rejected-*.json")
                   if p.name not in {f"rejected-{g}.json" for g in groups})
    problems += [f"fails {name} nepieder nevienai dispatchētajai grupai" for name in stray]
    if problems:
        raise ValueError("noraidīto kandidātu faili nav pilnīgi:\n  " + "\n  ".join(problems))
    return merged


def log_hunt_trace(*, claim_ids, politician_ids, found: int, rejected_candidates: list | None = None,
                   rejected_dir=None, groups=None,
                   day: str | None = None, denominators: dict | None = None,
                   db_path: str | None = None, now=None, **extra) -> str:
    """Vienīgais rutīnas ceļš `contradiction_hunt` rindai (audits 2026-10-15).

    `date` pēc noklusējuma = current_routine_day(now): ar roku rakstīts datums
    01:20 naktī iezīmēja nākamo dienu kā izpildītu (logs #656431). Saraksti ir
    obligāti — `_check_contradictions` no tiem rēķina «pārbaudīti N no M».
    Noraidītie kandidāti: vai nu gatavs saraksts `rejected_candidates`, vai
    `rejected_dir` + `groups` (mednieku faili, `load_rejected_candidates`) — tieši viens.
    """
    from src.briefs import current_routine_day
    from src.db import log_action
    if "date" in extra:
        raise TypeError("date nāk no current_routine_day(); ārpus rutīnas dod day='<darbs>-YYYY-MM-DD'")
    if (rejected_candidates is None) == (rejected_dir is None):
        raise TypeError("dod tieši vienu: rejected_candidates=[…] vai rejected_dir=… ar groups=[…]")
    if rejected_dir is not None:
        if groups is None:
            raise TypeError("rejected_dir prasa groups=[…] — dispatchēto mednieku grupu vārdus")
        rejected_candidates = load_rejected_candidates(rejected_dir, groups)
        extra["rejected_groups"] = [str(g) for g in groups]
    elif groups is not None:
        raise TypeError("groups der tikai kopā ar rejected_dir")
    day = day or current_routine_day(now)
    details = {
        "date": day,
        "claim_ids": sorted(set(claim_ids)),
        "politician_ids": sorted(set(politician_ids)),
        "claims_checked": len(set(claim_ids)),
        "found": found,
        "rejected_candidates": rejected_candidates,
        **extra,
    }
    if denominators:
        details["denominators"] = denominators
    log_action("contradiction_hunt", details=details, db_path=db_path)
    return day


def _check_contradictions(db, target_date: str) -> dict:
    # claim_type='position': solis prasa pretrunu pārbaudi par jaunām POZĪCIJĀM,
    # un tā arī saka lietotājam. Bez filtra Saeimas ielādes diena to iesloga —
    # 2026-07-23 šis skaitīja 5361 claim, kur pozīcijas bija 72 (07-25: 1664/33).
    #
    # Rutīnas diena, ne kalendāra diena: claims.created_at un
    # contradictions.detected_at ir LV (now_lv()), un vakara rutīnas pēcpusnakts
    # rindas pieder iepriekšējai dienai (src.briefs.routine_day_window).
    from src.briefs import routine_day_window
    window = routine_day_window(target_date)
    claims_row = db.execute(
        "SELECT COUNT(*) as cnt FROM claims "
        "WHERE created_at >= ? AND created_at < ? AND claim_type = 'position'",
        window,
    ).fetchone()
    claims_today = claims_row["cnt"] if claims_row else 0

    if claims_today == 0:
        return {"status": "n/a", "details": "Nav jaunu pozīciju pārbaudei"}

    contra_row = db.execute(
        "SELECT COUNT(*) as cnt FROM contradictions "
        "WHERE detected_at >= ? AND detected_at < ?",
        window,
    ).fetchone()
    contra_today = contra_row["cnt"] if contra_row else 0

    # Jaunā formāta pēda (`log_hunt_trace`, kopš 2026-10-15): pārklājums no
    # sarakstiem — «pārbaudīti N no M» pozīcijām un balsotājiem. Vecā rinda
    # (tikai `claims_checked`) iet līdzšinējo ceļu zemāk.
    traced = [r for r in _hunt_rows_for(db, target_date)
              if "claim_ids" in r or "politician_ids" in r]
    if traced:
        scope = hunt_scope(db, target_date, votes_days=False)
        named_c = {c for r in traced for c in r.get("claim_ids") or [] if isinstance(c, int)}
        named_p = {p for r in traced for p in r.get("politician_ids") or [] if isinstance(p, int)}
        miss_c = [c for c in scope["claim_ids"] if c not in named_c]
        miss_v = [p for p in scope["voter_ids"] if p not in named_p]
        n_c, n_v = len(scope["claim_ids"]), len(scope["voter_ids"])
        details = (f"pozīcijas {n_c - len(miss_c)}/{n_c}, balsotāji {n_v - len(miss_v)}/{n_v}, "
                   f"{contra_today} pretrunas")
        if not miss_c and not miss_v:
            return {"status": "done", "details": details}
        if miss_v:
            names = [r[0] for r in db.execute(
                f"SELECT name FROM tracked_politicians WHERE id IN ({','.join('?' * len(miss_v))}) "
                "ORDER BY name", miss_v)]
            details += "; nepārbaudīti balsotāji: " + ", ".join(names[:5]) + (" …" if len(names) > 5 else "")
        return {"status": "partial", "details": details}

    # Medību izpildes pēda: `store_contradiction()` raksta tikai ATRADUMUS, tāpēc
    # 0 rindas nav atšķiramas no „medības netika palaistas" (2026-08-19 audits,
    # kandidāts #4). Trase ir `logs` rinda ar action='contradiction_hunt', ko
    # raksta rutīnas 3. solis pēc medību pabeigšanas — arī pie 0 atradumiem
    # (godīgā nulle ir iznākums, ne klusēšana; sk. dienas-rutina Step 3).
    if contra_today > 0:
        return {
            "status": "done",
            "details": f"{claims_today} pozīcijas pārbaudītas, {contra_today} pretrunas atrastas",
        }
    if _hunt_logged_for(db, target_date):
        return {
            "status": "done",
            "details": (
                f"{claims_today} pozīcijas pārbaudītas, 0 pretrunas atrastas "
                "(medību izpilde pierādīta ar logs ierakstu)"
            ),
        }
    return {
        "status": "missing",
        "details": (
            f"{claims_today} pozīcijas šodien, bet pretrunu medību izpilde nav "
            "pierādāma — nav ne pretrunu ierakstu, ne logs rindas 'contradiction_hunt'"
        ),
    }


def _check_devils_advocate(db, target_date: str) -> dict:
    """Check that all new contradictions today have been reviewed by @devils-advocate.

    "Today" is the ROUTINE day (src.briefs.routine_day_window): detected_at is
    LV, and a contradiction stored at 00:30 LV belongs to the previous day.
    """
    from src.briefs import routine_day_window
    window = routine_day_window(target_date)
    contra_row = db.execute(
        "SELECT COUNT(*) as cnt FROM contradictions "
        "WHERE detected_at >= ? AND detected_at < ?",
        window,
    ).fetchone()
    total_today = contra_row["cnt"] if contra_row else 0

    if total_today == 0:
        return {"status": "n/a", "details": "Nav jaunu pretrunu pārskatīšanai"}

    unreviewed_row = db.execute(
        "SELECT COUNT(*) as cnt FROM contradictions "
        "WHERE detected_at >= ? AND detected_at < ? AND reviewed = 0",
        window,
    ).fetchone()
    unreviewed = unreviewed_row["cnt"] if unreviewed_row else 0

    if unreviewed == 0:
        reviewed = total_today
        return {"status": "done", "details": f"{reviewed}/{total_today} pretrunas pārskatītas"}

    reviewed = total_today - unreviewed
    if reviewed == 0:
        return {
            "status": "missing",
            "details": f"0/{total_today} pretrunas pārskatītas — palaid @devils-advocate",
        }
    return {
        "status": "partial",
        "details": f"{reviewed}/{total_today} pārskatītas, {unreviewed} vēl gaida @devils-advocate",
    }


def _check_tensions(db, target_date: str) -> dict:
    """Check if political tensions were recorded today."""
    # political_tensions.created_at is UTC (DEFAULT CURRENT_TIMESTAMP) — keep
    # 'localtime'. The claims count below uses now_lv() (LV) — no 'localtime',
    # but the same routine-day window.
    #
    # ROUTINE day, not calendar day (`src.briefs.routine_day_window`): the step
    # must agree with the skeleton, and both must agree with the day the work
    # was done. On 2026-08-26 they did not — tensions #244/#245 were written at
    # 00:16 LV, so this reported "Nav spriedžu" for a day that had produced two.
    from src.briefs import routine_day_window
    window = routine_day_window(target_date)
    row = db.execute(
        "SELECT COUNT(*) as cnt FROM political_tensions "
        "WHERE datetime(created_at, 'localtime') >= ? "
        "  AND datetime(created_at, 'localtime') <  ?",
        window,
    ).fetchone()
    count = row["cnt"] if row else 0

    # claim_type='position' — sk. _check_contradictions. Ziņojums saka „politiķiem
    # ir jaunas pozīcijas", tāpēc balsojumu claims te nedrīkst skaitīt: 2026-07-23
    # bez filtra sanāca 115 politiķi, ar filtru 39 (07-25: 121 pret 23).
    # Tas pats rutīnas logs: claims.created_at ir LV, tāpēc bez 'localtime'.
    claims_by_pol = db.execute(
        """SELECT COUNT(DISTINCT opponent_id) as pols FROM claims
           WHERE created_at >= ? AND created_at < ? AND claim_type = 'position'""",
        window,
    ).fetchone()
    pol_count = claims_by_pol["pols"] if claims_by_pol else 0

    # TypeSafe Saites priekšlikumi (2026-09): tension_proposals.created_at ir
    # UTC tāpat kā political_tensions — tas pats 'localtime' + rutīnas logs.
    pending = db.execute(
        "SELECT COUNT(*) AS n FROM tension_proposals WHERE status = 'pending' "
        "AND datetime(created_at, 'localtime') >= ? AND datetime(created_at, 'localtime') < ?",
        window,
    ).fetchone()["n"]
    # Locījums: 1/21/31… priekšlikums, citādi priekšlikumi (11 → -i).
    noun = "priekšlikums" if pending % 10 == 1 and pending % 100 != 11 else "priekšlikumi"
    suffix = f"; {pending} TypeSafe {noun} gaida" if pending else ""

    if pol_count < 2:
        return {"status": "n/a", "details": f"Mazāk par 2 politiķiem ar jaunām pozīcijām{suffix}"}
    if count > 0:
        return {"status": "done", "details": f"{count} spriedzes reģistrētas{suffix}"}
    return {"status": "missing", "details": f"Nav spriedžu, bet {pol_count} politiķiem ir jaunas pozīcijas{suffix}"}


def _check_tendences(db, target_date: str) -> dict:
    # ROUTINE day window — same reason as _check_tensions. context_notes
    # .created_at is LV (now_lv()), so the raw value is compared: a 'localtime'
    # modifier here would be the defect, not the repair.
    from src.briefs import routine_day_window
    row = db.execute(
        "SELECT COUNT(*) as cnt FROM context_notes WHERE note_type = 'context' "
        "AND created_at >= ? AND created_at < ?",
        routine_day_window(target_date),
    ).fetchone()
    count = row["cnt"] if row else 0
    if count > 0:
        return {"status": "done", "details": f"{count} konteksta piezīmes pievienotas"}
    return {"status": "missing", "details": "Nav konteksta piezīmju šodien"}


def _daily_briefs_for(db, target_date: str) -> list:
    """``daily_brief`` rows whose SUBJECT day is *target_date*.

    Not "rows created on that date" — see ``src.briefs.brief_subject_date`` for
    why that distinction is load-bearing. The WHERE clause only narrows the
    candidate set (exact topic, same-day creation, or the date appearing
    anywhere in the text); ``brief_subject_date`` makes the actual decision, so
    a row whose topic names a different day can never count for this one.
    """
    from src.briefs import brief_subject_date, daily_brief_topic

    rows = db.execute(
        """SELECT id, topic, content, created_at, visual_brief_json
           FROM context_notes
           WHERE note_type = 'daily_brief'
             AND (topic = ? OR DATE(created_at) = ? OR content LIKE ?)
           ORDER BY id""",
        (daily_brief_topic(target_date), target_date, f"%{target_date}%"),
    ).fetchall()
    return [
        r for r in rows
        if brief_subject_date(r["topic"], r["content"], r["created_at"]) == target_date
    ]


def _check_daily_brief(db, target_date: str) -> dict:
    if _daily_briefs_for(db, target_date):
        return {"status": "done", "details": "Dienas pārskats sarakstīts"}
    return {"status": "missing", "details": f"Nav dienas pārskata par {target_date}"}


def _check_featured_image(db, target_date: str) -> dict:
    """Check whether today's daily_brief has an approved featured image.

    No draft means 'n/a'. A missing visual brief needs revision. Distinguish
    an image awaiting the operator from an absent or failed image, so that
    resuming a routine does not trigger redundant image generation.
    """
    briefs = _daily_briefs_for(db, target_date)
    if not briefs:
        return {"status": "n/a", "details": "Nav dienas pārskata pārbaudei"}
    # Newest row for THIS subject day. Selecting by created_at instead used to
    # pick a neighbouring day's brief and check its image — on 2026-07-29 this
    # step reported "apstiprināts (brief 383)" while 383 covers 07-28.
    brief = briefs[-1]

    brief_id = brief["id"]
    if not brief["visual_brief_json"]:
        return {
            "status": "partial",
            "details": f"Brief {brief_id} bez vizuālā brief bloka (brief-writer izlaidis)",
        }

    approved = db.execute(
        "SELECT id FROM brief_images WHERE note_id = ? AND approved = 1 LIMIT 1",
        (brief_id,),
    ).fetchone()
    if approved is not None:
        return {"status": "done", "details": f"Featured image apstiprināts (brief {brief_id})"}

    if db.execute("SELECT 1 FROM brief_images WHERE note_id=? AND approved=0 AND image_path != '' "
                  "AND COALESCE(error_message, '')='' LIMIT 1", (brief_id,)).fetchone():
        return {"status": "waiting", "details": "Attēls gaida operatora apstiprinājumu"}
    return {
        "status": "missing",
        "details": f"Pārskatam {brief_id} trūkst attēla — izsauc @graphics-designer",
    }
