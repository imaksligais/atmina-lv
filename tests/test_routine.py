"""Tests for src/routine.py — daily routine status checker."""

import json
import os
import tempfile
from datetime import datetime

import pytest

from src.db import get_db, init_db
from src.routine import (
    _check_analysis,
    _check_contradictions,
    _check_daily_brief,
    _check_devils_advocate,
    _check_featured_image,
    _check_ingest,
    _check_tendences,
    _check_tensions,
    check_routine,
    hunt_scope,
    log_hunt_trace,
)


def _safe_unlink(path):
    try:
        os.unlink(path)
    except PermissionError:
        pass


@pytest.fixture
def routine_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
    db = get_db(path)
    # Add a politician
    db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'Test Politiķis', 'TP')")
    # Add document for today
    db.execute("""INSERT INTO documents (content, content_hash, platform, scraped_at)
                  VALUES ('test content', 'hash1', 'web', '2026-04-07 10:00:00')""")
    # Link document to politician via junction table
    db.execute("INSERT INTO document_politicians (document_id, politician_id, role) VALUES (1, 1, 'subject')")
    # Add a claim
    db.execute("""INSERT INTO claims (opponent_id, document_id, topic, stance, stated_at, created_at)
                  VALUES (1, 1, 'NATO', 'Atbalsta', '2026-04-07', '2026-04-07 12:00:00')""")
    # Add analysis
    db.execute("""INSERT INTO analyses (opponent_id, period_start, period_end, sentiment_score,
                  key_topics, notable_quotes, brief_markdown, confidence, created_at)
                  VALUES (1, '2026-04-07', '2026-04-07', 0.0, '["NATO"]', '["q"]', 'brief', 0.9, '2026-04-07 12:00:00')""")
    # Add daily brief
    db.execute("""INSERT INTO context_notes (note_type, content, created_at)
                  VALUES ('daily_brief', 'Dienas pārskats', '2026-04-07 18:00:00')""")
    # Add context note
    db.execute("""INSERT INTO context_notes (note_type, content, topic, created_at)
                  VALUES ('context', 'Tendence', 'NATO', '2026-04-07 14:00:00')""")
    db.commit()
    db.close()
    yield path
    _safe_unlink(path)


@pytest.fixture
def empty_routine_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
    yield path
    _safe_unlink(path)


def _log(db, action, ts, status="success", details=None):
    db.execute(
        "INSERT INTO logs (timestamp, action, status, details) VALUES (?, ?, ?, ?)",
        (ts, action, status, json.dumps(details) if details else None),
    )
    db.commit()


class TestCheckIngest:
    """Step 1 must answer 'did the ingest RUN', not 'did any row land today'.

    Those are different questions and the difference is not academic. On
    2026-08-02 a single ad-hoc ingest_url.py document made this step report
    green while the morning chain had never been started — a normal day lands
    600-900 documents, that day had 10. The same shape hid the 07-29 outage.
    """

    def test_documents_alone_are_not_evidence_the_ingest_ran(self, routine_db):
        """The 2026-08-02 case: a document exists, the chain never ran."""
        db = get_db(routine_db)
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "missing", result
        assert "nav palaista" in result["details"]
        db.close()

    def test_missing_no_documents(self, empty_routine_db):
        db = get_db(empty_routine_db)
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "missing"
        db.close()

    def test_summary_row_success_is_done(self, routine_db):
        db = get_db(routine_db)
        _log(db, "morning_ingest", "2026-04-07 08:10:00",
             details={"steps_total": 5, "steps_ok": 5, "failed": []})
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "done", result
        assert "5/5" in result["details"]
        assert "jauno dokumentu skaits — 1" in result["details"]
        db.close()

    def test_summary_row_failure_names_the_failed_step(self, routine_db):
        db = get_db(routine_db)
        _log(db, "morning_ingest", "2026-04-07 08:10:00", status="error",
             details={"steps_total": 5, "steps_ok": 4,
                      "failed": ["fetch_all_mentions"]})
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "partial", result
        assert "fetch_all_mentions" in result["details"]
        db.close()

    def test_mentions_failure_survives_manual_path_and_old_green_summary(self, routine_db):
        db = get_db(routine_db)
        for action in ("ingest", "social_fetch_all"):
            _log(db, action, "2026-04-07 20:00:00")
        _log(db, "mentions_fetch", "2026-04-07 20:04:00", "failure")
        assert _check_ingest(db, "2026-04-07")["status"] == "partial"
        _log(db, "morning_ingest", "2026-04-07 20:05:00")
        assert _check_ingest(db, "2026-04-07")["status"] == "partial"
        _log(db, "morning_ingest", "2026-04-07 20:05:30", "error", {"failed": ["fetch_all_mentions"]})
        _log(db, "mentions_fetch", "2026-04-07 20:06:00")
        assert _check_ingest(db, "2026-04-07")["status"] == "done"
        db.close()

    def test_manual_path_partway_through_is_partial(self, routine_db):
        """Stopping after step 2 left NO trace at all before 2026-08-02.

        No success row, no failure row — so the day read as 'there were no
        mentions today' rather than 'step 3 never ran' (07-22, 07-28, 07-31).
        """
        db = get_db(routine_db)
        _log(db, "ingest", "2026-04-07 08:00:00")
        _log(db, "social_fetch_all", "2026-04-07 08:05:00")
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "partial", result
        assert "X pieminējumi" in result["details"]
        db.close()

    def test_manual_path_complete_is_done(self, routine_db):
        db = get_db(routine_db)
        for action in ("ingest", "social_fetch_all", "mentions_fetch"):
            _log(db, action, "2026-04-07 08:00:00")
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "done", result
        db.close()

    def test_run_ending_after_midnight_counts_for_the_routine_day(self, routine_db):
        """2026-10-25: `social_fetch_all` 00:11 un `mentions_fetch` 00:12 (abi
        success), bet 1. solis rādīja «nav palaists: X profili, X pieminējumi».
        Rutīnas diena beidzas 05:00 LV, ne pusnaktī."""
        db = get_db(routine_db)
        _log(db, "ingest", "2026-04-07 23:50:00")
        _log(db, "social_fetch_all", "2026-04-08 00:11:00")
        _log(db, "mentions_fetch", "2026-04-08 00:12:00")
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "done", result
        db.close()

    def test_summary_row_after_midnight_counts_for_the_routine_day(self, routine_db):
        db = get_db(routine_db)
        _log(db, "morning_ingest", "2026-04-08 00:13:00",
             details={"steps_total": 5, "steps_ok": 5, "failed": []})
        assert _check_ingest(db, "2026-04-07")["status"] == "done"
        # …un tas pats ieraksts nav jaunās dienas ielāde.
        assert _check_ingest(db, "2026-04-08")["status"] == "missing"
        db.close()

    def test_yesterdays_run_does_not_count_for_today(self, routine_db):
        db = get_db(routine_db)
        _log(db, "morning_ingest", "2026-04-06 08:10:00",
             details={"steps_total": 5, "steps_ok": 5, "failed": []})
        result = _check_ingest(db, "2026-04-07")
        assert result["status"] == "missing", result
        db.close()


class TestCheckAnalysis:
    def test_done_when_analyzed(self, routine_db):
        # routine_db: doc scraped 10:00 LV, analyses created_at 12:00 UTC = 15:00 LV.
        # 10:00 < 15:00 → doc arrived BEFORE the analysis → deliberately-left
        # below-cap residual, stays done (signal (a)).
        db = get_db(routine_db)
        result = _check_analysis(db, "2026-04-07")
        assert result["status"] == "done"
        db.close()

    def test_no_docs_is_na_not_done(self, empty_routine_db):
        """Nothing to analyse is not the same claim as 'analysed'."""
        db = get_db(empty_routine_db)
        result = _check_analysis(db, "2026-04-07")
        assert result["status"] == "n/a"
        assert "Nav politiķu" in result["details"]
        db.close()

    @staticmethod
    def _seed(db, *, analyses_created_at, doc_scraped_at, name="Backfill Politiķis"):
        """Seed one politician with a today-dated analyses row and one unreviewed
        subject doc. Timestamps: analyses.created_at is UTC (DEFAULT
        CURRENT_TIMESTAMP semantics), documents.scraped_at is LV (now_lv())."""
        db.execute(
            "INSERT INTO tracked_politicians (id, name, party) VALUES (1, ?, 'TP')",
            (name,),
        )
        db.execute(
            "INSERT INTO documents (content, content_hash, platform, scraped_at) "
            "VALUES ('c', 'h1', 'web', ?)",
            (doc_scraped_at,),
        )
        db.execute(
            "INSERT INTO document_politicians (document_id, politician_id, role) "
            "VALUES (1, 1, 'subject')"
        )
        db.execute(
            """INSERT INTO analyses (opponent_id, period_start, period_end, sentiment_score,
               key_topics, notable_quotes, brief_markdown, confidence, created_at)
               VALUES (1, '2026-04-07', '2026-04-07', 0.0, '[]', '[]', 'b', 0.9, ?)""",
            (analyses_created_at,),
        )
        db.commit()

    @pytest.mark.parametrize("scraped, expected", [
        ("2026-04-07 04:59:59", "n/a"), ("2026-04-07 05:00:00", "done"),
        ("2026-04-08 00:01:00", "done"), ("2026-04-08 04:59:59", "missing"),
        ("2026-04-08 05:00:00", "n/a"),
    ])
    def test_routine_window_includes_overnight_analysis(self, empty_routine_db, scraped, expected):
        db = get_db(empty_routine_db)
        # 01:00 UTC = 04:00 Riga on the following calendar day.
        self._seed(db, analyses_created_at="2026-04-08 01:00:00", doc_scraped_at=scraped)
        assert _check_analysis(db, "2026-04-07")["status"] == expected
        db.close()

    def test_doc_scraped_after_analysis_is_pending(self, empty_routine_db):
        # analyses 08:00 UTC = 11:00 LV; doc scraped 13:00 LV (after 11:00 LV).
        # Later arrival reopens the politician as pending despite signal (a).
        db = get_db(empty_routine_db)
        self._seed(
            db,
            analyses_created_at="2026-04-07 08:00:00",
            doc_scraped_at="2026-04-07 13:00:00",
        )
        result = _check_analysis(db, "2026-04-07")
        db.close()
        assert result["status"] in ("partial", "missing")
        assert "Backfill Politiķis" in result["details"]

    def test_doc_scraped_before_analysis_is_done(self, empty_routine_db):
        # analyses 08:00 UTC = 11:00 LV; doc scraped 09:00 LV (before 11:00 LV).
        # Residual class — the analysis session already saw it → stays done.
        db = get_db(empty_routine_db)
        self._seed(
            db,
            analyses_created_at="2026-04-07 08:00:00",
            doc_scraped_at="2026-04-07 09:00:00",
        )
        result = _check_analysis(db, "2026-04-07")
        db.close()
        assert result["status"] == "done"

    def test_tz_shift_mandatory_regression(self, empty_routine_db):
        # analyses 05:00 UTC = 08:00 LV; doc scraped 07:00 LV.
        # In LV time: doc 07:00 < analysis 08:00 → BEFORE → done (correct).
        # Raw UTC compare (no UTC→LV shift): doc 07:00 > analysis 05:00 → would
        # wrongly flag pending. Asserting done makes this FAIL if the shift is
        # dropped.
        db = get_db(empty_routine_db)
        self._seed(
            db,
            analyses_created_at="2026-04-07 05:00:00",
            doc_scraped_at="2026-04-07 07:00:00",
        )
        result = _check_analysis(db, "2026-04-07")
        db.close()
        assert result["status"] == "done"

    def test_multiple_analyses_rows_max_covers(self, empty_routine_db):
        # Two analyses rows today: 05:00 UTC (=08:00 LV) and 10:00 UTC (=13:00 LV).
        # Doc scraped 09:00 LV — after the earlier (08:00 LV) but before MAX
        # (13:00 LV). MAX row covers it → done.
        db = get_db(empty_routine_db)
        self._seed(
            db,
            analyses_created_at="2026-04-07 05:00:00",
            doc_scraped_at="2026-04-07 09:00:00",
        )
        db.execute(
            """INSERT INTO analyses (opponent_id, period_start, period_end, sentiment_score,
               key_topics, notable_quotes, brief_markdown, confidence, created_at)
               VALUES (1, '2026-04-07', '2026-04-07', 0.0, '[]', '[]', 'b', 0.9,
                       '2026-04-07 10:00:00')"""
        )
        db.commit()
        result = _check_analysis(db, "2026-04-07")
        db.close()
        assert result["status"] == "done"


class TestCheckContradictions:
    def test_done_with_claims(self, routine_db):
        """Legacy trace: stored contradictions prove the hunt ran, no log needed."""
        db = get_db(routine_db)
        db.execute("""INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id,
                      topic, summary, severity, reviewed, detected_at)
                      VALUES (1, 1, 1, 'NATO', 'test', 'reversal', 0, '2026-04-07 15:00:00')""")
        db.commit()
        result = _check_contradictions(db, "2026-04-07")
        assert result["status"] == "done"
        db.close()

    def test_done_zero_findings_with_hunt_log(self, routine_db):
        """Honest zero: hunt ran, found nothing — provable via the logs trace
        that routine step 3 writes even when nothing was stored (2026-08-19,
        gate candidate #4)."""
        db = get_db(routine_db)
        _log(db, "contradiction_hunt", "2026-04-07 15:30:00",
             details={"date": "2026-04-07", "claims_checked": 1, "found": 0})
        result = _check_contradictions(db, "2026-04-07")
        assert result["status"] == "done"
        assert "logs" in result["details"]
        db.close()

    def test_missing_claims_but_no_trace(self, routine_db):
        """Claims exist but neither stored contradictions nor a hunt log — the
        hunt is not provable, so the step must report missing, not done."""
        db = get_db(routine_db)
        result = _check_contradictions(db, "2026-04-07")
        assert result["status"] == "missing"
        db.close()

    def test_done_when_no_claims(self, empty_routine_db):
        db = get_db(empty_routine_db)
        result = _check_contradictions(db, "2026-04-07")
        assert result["status"] == "n/a"
        db.close()


class TestCheckDailyBrief:
    def test_done_with_brief(self, routine_db):
        db = get_db(routine_db)
        result = _check_daily_brief(db, "2026-04-07")
        assert result["status"] == "done"
        db.close()

    def test_missing_without_brief(self, empty_routine_db):
        db = get_db(empty_routine_db)
        result = _check_daily_brief(db, "2026-04-07")
        assert result["status"] == "missing"
        db.close()


class TestCheckTendences:
    def test_done_with_notes(self, routine_db):
        db = get_db(routine_db)
        result = _check_tendences(db, "2026-04-07")
        assert result["status"] == "done"
        db.close()

    def test_missing_without_notes(self, empty_routine_db):
        db = get_db(empty_routine_db)
        result = _check_tendences(db, "2026-04-07")
        assert result["status"] == "missing"
        db.close()


class TestMorningWindow:
    """`check_routine` should flag analysis + daily_brief as 'waiting' before
    15:00 LV, not 'missing'. Per feedback_no_morning_brief and
    project_daily_routine_timing: morning extraction is intentional, not a
    backlog warning."""

    def test_daily_brief_waiting_before_15h(self, empty_routine_db):
        # 10:00 LV — operator hasn't started afternoon brief yet.
        # daily_brief always returns 'missing' when no brief exists, so the
        # morning-window post-process is what we're testing here.
        result = check_routine(
            "2026-04-07",
            db_path=empty_routine_db,
            now=datetime(2026, 4, 7, 10, 0),
        )
        assert result["steps"]["daily_brief"]["status"] == "waiting", (
            "morning daily_brief must show 'waiting' (operator UX), not 'missing'"
        )
        assert "Gaida pēcpusdienu" in result["steps"]["daily_brief"]["details"]

    def test_analysis_waiting_when_docs_exist_but_unanalyzed(self, empty_routine_db):
        # Insert docs without analyses → _check_analysis returns 'missing'.
        # In the morning that must flip to 'waiting'.
        from src.db import get_db

        db = get_db(empty_routine_db)
        db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'X', 'P')")
        db.execute(
            "INSERT INTO documents (content, content_hash, platform, scraped_at) "
            "VALUES ('c', 'h', 'web', '2026-04-07 09:00:00')"
        )
        db.execute(
            "INSERT INTO document_politicians (document_id, politician_id, role) "
            "VALUES (1, 1, 'subject')"
        )
        db.commit()
        db.close()

        result = check_routine(
            "2026-04-07",
            db_path=empty_routine_db,
            now=datetime(2026, 4, 7, 10, 0),
        )
        assert result["steps"]["analysis"]["status"] == "waiting"

    def test_daily_brief_missing_after_15h(self, empty_routine_db):
        # 16:30 LV — afternoon, missing daily_brief is a real backlog warning
        result = check_routine(
            "2026-04-07",
            db_path=empty_routine_db,
            now=datetime(2026, 4, 7, 16, 30),
        )
        assert result["steps"]["daily_brief"]["status"] == "missing"

    def test_completed_step_not_downgraded_to_waiting(self, routine_db):
        # 09:00 LV — but analysis is already done. Must stay 'done'.
        result = check_routine(
            "2026-04-07",
            db_path=routine_db,
            now=datetime(2026, 4, 7, 9, 0),
        )
        assert result["steps"]["analysis"]["status"] == "done"
        assert result["steps"]["daily_brief"]["status"] == "done"

    def test_now_defaults_to_real_clock(self, empty_routine_db):
        """When `now` is omitted, behavior is driven by real wall clock — but
        the shape of the output is unchanged. Smoke that the call works."""
        result = check_routine("2026-04-07", db_path=empty_routine_db)
        assert "steps" in result
        assert "analysis" in result["steps"]


class TestEveningBoundaryTimezone:
    """Regression: ``scraped_at``/``claims.created_at``/``contradictions.detected_at``/
    ``context_notes.created_at`` are stored in LV local time via ``now_lv()``.
    The routine checks must NOT re-apply a ``DATE(..., 'localtime')`` modifier
    to them — on a UTC+N machine that double-shifts an evening (21:00–23:59 LV)
    timestamp into the next calendar day, so the prior night's late scrape gets
    miscounted as "today". A document scraped at 22:30 LV on the target date
    must count for that date. ``analyses``/``political_tensions`` stay UTC
    (DEFAULT CURRENT_TIMESTAMP) and intentionally keep their 'localtime'.
    """

    def _evening_db(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        init_db(path)
        db = get_db(path)
        db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'T', 'TP')")
        # Evening LV scrape — 22:30 + 3h would spill to 2026-04-08 under the bug.
        db.execute("""INSERT INTO documents (content, content_hash, platform, scraped_at)
                      VALUES ('c', 'h', 'web', '2026-04-07 22:30:00')""")
        db.execute("INSERT INTO document_politicians (document_id, politician_id, role) VALUES (1, 1, 'subject')")
        # `logs.timestamp` is written with now_lv(), so it carries the same
        # hazard as `documents.scraped_at`: an evening LV row must count for its
        # own LV date, and a 'localtime' modifier here would push 22:30 into
        # 2026-04-08 and report the ingest as never run.
        db.execute("""INSERT INTO logs (timestamp, action, status, details)
                      VALUES ('2026-04-07 22:30:00', 'morning_ingest', 'success',
                              '{"steps_total": 5, "steps_ok": 5, "failed": []}')""")
        db.execute("""INSERT INTO context_notes (note_type, content, created_at)
                      VALUES ('daily_brief', 'B', '2026-04-07 22:45:00')""")
        db.commit()
        db.close()
        return path

    def test_evening_document_counts_for_its_lv_date(self):
        path = self._evening_db()
        try:
            res = check_routine("2026-04-07", db_path=path, now=datetime(2026, 4, 7, 23, 0))
            assert res["steps"]["ingest"]["status"] == "done"
            assert "1" in res["steps"]["ingest"]["details"]
        finally:
            _safe_unlink(path)

    def test_evening_brief_counts_for_its_lv_date(self):
        path = self._evening_db()
        try:
            res = check_routine("2026-04-07", db_path=path, now=datetime(2026, 4, 7, 23, 0))
            assert res["steps"]["daily_brief"]["status"] == "done"
        finally:
            _safe_unlink(path)


class TestCheckDevilsAdvocate:
    def test_done_no_contradictions(self, empty_routine_db):
        db = get_db(empty_routine_db)
        result = _check_devils_advocate(db, "2026-04-07")
        assert result["status"] == "n/a"
        db.close()

    def test_missing_unreviewed(self, routine_db):
        db = get_db(routine_db)
        db.execute("""INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id,
                      topic, summary, severity, reviewed, detected_at)
                      VALUES (1, 1, 1, 'NATO', 'test', 'reversal', 0, '2026-04-07 15:00:00')""")
        db.commit()
        result = _check_devils_advocate(db, "2026-04-07")
        assert result["status"] == "missing"
        db.close()

    def test_done_all_reviewed(self, routine_db):
        db = get_db(routine_db)
        db.execute("""INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id,
                      topic, summary, severity, reviewed, detected_at)
                      VALUES (1, 1, 1, 'NATO', 'test', 'reversal', 1, '2026-04-07 15:00:00')""")
        db.commit()
        result = _check_devils_advocate(db, "2026-04-07")
        assert result["status"] == "done"
        db.close()


class TestCheckFeaturedImage:
    def test_done_when_no_brief_today(self, empty_routine_db):
        db = get_db(empty_routine_db)
        result = _check_featured_image(db, "2026-04-07")
        assert result["status"] == "n/a"
        assert "nav" in result["details"].lower() or "pārbaudei" in result["details"].lower()
        db.close()

    def test_partial_when_brief_without_visual_brief(self, routine_db):
        db = get_db(routine_db)
        # routine_db fixture inserts a daily_brief with NULL visual_brief_json
        result = _check_featured_image(db, "2026-04-07")
        assert result["status"] == "partial"
        assert "vizuāl" in result["details"].lower()
        db.close()

    def test_missing_when_visual_brief_but_no_approved_image(self, routine_db):
        db = get_db(routine_db)
        db.execute(
            "UPDATE context_notes SET visual_brief_json = ? "
            "WHERE note_type='daily_brief' AND DATE(created_at)=?",
            ('{"topic":"NATO","headline":"Test","stat":null,"metaphor_hint":"x"}', "2026-04-07"),
        )
        db.commit()
        result = _check_featured_image(db, "2026-04-07")
        assert result["status"] == "missing"
        assert "graphics-designer" in result["details"] or "featured" in result["details"].lower()
        db.close()

    def test_missing_when_only_rejected_attempts(self, routine_db):
        db = get_db(routine_db)
        db.execute(
            "UPDATE context_notes SET visual_brief_json = ? "
            "WHERE note_type='daily_brief' AND DATE(created_at)=?",
            ('{"topic":"NATO","headline":"Test","stat":null,"metaphor_hint":"x"}', "2026-04-07"),
        )
        brief_id = db.execute(
            "SELECT id FROM context_notes WHERE note_type='daily_brief' "
            "AND DATE(created_at)='2026-04-07'"
        ).fetchone()[0]
        db.execute(
            """INSERT INTO brief_images (note_id, image_path, prompt, model, approved,
               generated_at, cost_usd) VALUES (?, '', 'p', 'm', 2, '2026-04-07 19:00:00', 0.0)""",
            (brief_id,),
        )
        db.commit()
        result = _check_featured_image(db, "2026-04-07")
        assert result["status"] == "missing"
        db.close()

    def test_done_when_approved_image_exists(self, routine_db):
        db = get_db(routine_db)
        db.execute(
            "UPDATE context_notes SET visual_brief_json = ? "
            "WHERE note_type='daily_brief' AND DATE(created_at)=?",
            ('{"topic":"NATO","headline":"Test","stat":null,"metaphor_hint":"x"}', "2026-04-07"),
        )
        brief_id = db.execute(
            "SELECT id FROM context_notes WHERE note_type='daily_brief' "
            "AND DATE(created_at)='2026-04-07'"
        ).fetchone()[0]
        db.execute(
            """INSERT INTO brief_images (note_id, image_path, prompt, model, approved,
               generated_at, cost_usd) VALUES (?, 'output/images/briefs/x.png', 'p', 'm', 1,
               '2026-04-07 19:00:00', 0.039)""",
            (brief_id,),
        )
        db.commit()
        result = _check_featured_image(db, "2026-04-07")
        assert result["status"] == "done"
        db.close()


class TestBriefIdentityIsSubjectDate:
    """Regression (2026-07-30): steps 7 and 8 keyed off ``created_at``, so a
    brief stored just after midnight satisfied the NEXT day's checks.

    Live consequence on 2026-07-29: brief #383 covers 07-28 but was stored at
    00:04 on 07-29, so the 07-29 status read "✓ Dienas pārskats sarakstīts" and
    "✓ Featured image apstiprināts (brief 383)" while no 07-29 brief existed at
    all. Those two green ticks were the only thing hiding a routine that an API
    outage had killed mid-step. The mirror case is a false red: a brief written
    after midnight for the day it covers looked missing.

    Identity now comes from ``src.briefs.brief_subject_date`` (topic → H1 →
    created_at), shared with src/render/blog.py's slug derivation.
    """

    VB = '{"topic":"NATO","headline":"Test","stat":null,"metaphor_hint":"x"}'

    @staticmethod
    def _add_brief(db, subject_date, created_at, visual_brief=None):
        db.execute(
            """INSERT INTO context_notes (note_type, topic, content, created_at,
                                          visual_brief_json)
               VALUES ('daily_brief', ?, ?, ?, ?)""",
            (
                f"dienas analīze {subject_date}",
                f"# Dienas analīze — {subject_date}\n\n## Galvenais\n\n- Punkts.",
                created_at,
                visual_brief,
            ),
        )
        db.commit()
        return db.execute("SELECT MAX(id) FROM context_notes").fetchone()[0]

    def test_yesterdays_brief_stored_after_midnight_is_not_todays(self, empty_routine_db):
        """The false green that masked the outage."""
        db = get_db(empty_routine_db)
        self._add_brief(db, "2026-04-06", "2026-04-07 00:04:27")
        result = _check_daily_brief(db, "2026-04-07")
        assert result["status"] == "missing", (
            "a brief whose topic names 2026-04-06 must never mark 04-07 done"
        )
        db.close()

    def test_todays_brief_stored_after_midnight_still_counts(self, empty_routine_db):
        """The mirror false red: written 00:12, covers the day before."""
        db = get_db(empty_routine_db)
        self._add_brief(db, "2026-04-07", "2026-04-08 00:12:00")
        assert _check_daily_brief(db, "2026-04-07")["status"] == "done"
        db.close()

    def test_featured_image_checks_this_days_brief_not_a_neighbours(self, empty_routine_db):
        """Reproduces "apstiprināts (brief 383)": the approved image belongs to
        the previous day's brief, and 04-07 has its own brief with none."""
        db = get_db(empty_routine_db)
        # The exact live shape: the ONLY row created on the target date is the
        # PREVIOUS day's brief (stored 00:04), and it has an approved image.
        # This day's own brief lands after midnight, so a created_at-keyed query
        # cannot see it at all — which is how step 8 came to report a green tick
        # naming someone else's brief.
        prev_id = self._add_brief(db, "2026-04-06", "2026-04-07 00:04:27", self.VB)
        db.execute(
            """INSERT INTO brief_images (note_id, image_path, prompt, model, approved,
               generated_at, cost_usd)
               VALUES (?, 'x.png', 'p', 'm', 1, '2026-04-07 00:10:00', 0.039)""",
            (prev_id,),
        )
        today_id = self._add_brief(db, "2026-04-07", "2026-04-08 00:30:00", self.VB)
        db.commit()

        result = _check_featured_image(db, "2026-04-07")
        assert result["status"] == "missing", (
            "the previous day's approved image must not satisfy this day's step 8"
        )
        assert str(today_id) in result["details"], (
            f"step 8 must name the 04-07 brief ({today_id}), got: {result['details']}"
        )
        assert str(prev_id) not in result["details"]
        db.close()

    def test_legacy_row_without_topic_or_h1_falls_back_to_created_at(self, empty_routine_db):
        """Rows predating the topic convention must keep working."""
        db = get_db(empty_routine_db)
        db.execute(
            """INSERT INTO context_notes (note_type, content, created_at)
               VALUES ('daily_brief', 'Dienas pārskats', '2026-04-07 18:00:00')"""
        )
        db.commit()
        assert _check_daily_brief(db, "2026-04-07")["status"] == "done"
        db.close()


class TestCheckRoutine:
    def test_stance_coverage_detects_late_position_by_id(self, routine_db, tmp_path, monkeypatch):
        monkeypatch.setattr("src.routine.STANCE_CHECK_DIR", tmp_path)
        day = "2026-04-07"

        def status():
            return check_routine(day, db_path=routine_db)["steps"]["stance"]

        assert status()["status"] == "missing"
        row = {"id": 1, "grade": "D_OK", "why": "Avots sakrīt."}
        (tmp_path / f"{day}-a.json").write_text(json.dumps([row, row]), encoding="utf-8")
        assert status()["status"] == "done"
        db = get_db(routine_db)
        db.execute("INSERT INTO claims (id, opponent_id, topic, stance, stated_at, created_at) "
                   "VALUES (22, 1, 'NATO', 'Atbalsta', '2026-02-12', '2026-04-08 00:12:00')")
        db.commit()
        db.close()
        (tmp_path / f"{day}-fixes.json").write_text('[{"id":22}]', encoding="utf-8")
        step = status()
        assert step["status"] == "partial" and "1/2" in step["details"] and "22" in step["details"]
        (tmp_path / f"{day}-b.json").write_text(json.dumps([dict(row, id=22)]), encoding="utf-8")
        assert status()["status"] == "done"
        (tmp_path / f"{day}-c.json").write_text("[", encoding="utf-8")
        step = status()
        assert step["status"] == "partial" and "-c.json" in step["details"]

    def test_review_and_weekly_evidence_survive_restart(self, routine_db, monkeypatch, capsys):
        from scripts import routine_status
        from src.briefs import publish_content_hash

        monkeypatch.setattr("src.db.DB_PATH", routine_db)
        day = "2026-04-07"
        db = get_db(routine_db)
        digest = publish_content_hash(db, day)
        args = ["--day", day, "--review", "PASS", "--sha256", digest, "--rounds", "2,0", "--tests-passed", "42"]
        assert routine_status.main(args) == 0
        from src.db import log_action
        log_action("integrity_audit", details={"scope": "all", "exit": 2})
        assert routine_status.main(["--weekly", "deep_check", "--checked", "12", "--findings", "1"]) == 0
        capsys.readouterr()
        assert routine_status.main(["--day", day, "--json"]) == 1  # still missing ingest
        report = json.loads(capsys.readouterr().out)
        assert report["steps"]["quality"]["status"] == "done"
        assert report["steps"]["approval"]["status"] == "waiting"
        assert report["weekly"]["integrity_audit"]["due"], "audit with an invalid denominator cannot count"
        assert not report["weekly"]["deep_check"]["due"]
        assert "12" in report["weekly"]["deep_check"]["details"]
        db.execute("UPDATE context_notes SET content='Dienas pārskats mainīts' WHERE note_type='daily_brief'")
        db.commit()
        db.close()
        assert routine_status.main(args) == 1, "stale report cannot be applied to a different draft"
        assert check_routine(day)["steps"]["quality"]["status"] == "stale"

    def test_returns_all_steps(self, routine_db):
        result = check_routine("2026-04-07", db_path=routine_db)
        assert "steps" in result
        assert "date" in result
        expected_steps = ["ingest", "analysis", "backlog", "transcripts", "stance", "contradictions", "devils_advocate",
                          "tensions", "tendences", "daily_brief", "featured_image",
                          "wiki_sync", "generate", "deploy"]
        for step in expected_steps:
            assert step in result["steps"], f"Missing step: {step}"

    def test_empty_db_has_missing_steps(self, empty_routine_db):
        result = check_routine("2026-04-07", db_path=empty_routine_db)
        assert not result["all_complete"] and result["next_step"] == "ingest"


class TestNothingToDoIsNotDone:
    """'nothing to do' must not render as ✓.

    A day whose ingest silently failed produces no new documents, so analysis,
    contradictions, devils-advocate and tensions each find nothing — and each
    used to return status 'done'. A dead day therefore rendered as a wall of
    green ✓ and counted as a complete routine. The two facts are different and
    the summary must keep them apart. See CLAUDE.md § "A gate that cannot fail
    is not evidence".
    """

    def test_empty_day_reports_na_not_done(self, empty_routine_db):
        db = get_db(empty_routine_db)
        assert _check_analysis(db, "2026-04-07")["status"] == "n/a"
        assert _check_contradictions(db, "2026-04-07")["status"] == "n/a"
        assert _check_devils_advocate(db, "2026-04-07")["status"] == "n/a"
        assert _check_tensions(db, "2026-04-07")["status"] == "n/a"
        db.close()

    def test_na_still_counts_as_complete(self, empty_routine_db):
        """A quiet day is not an unfinished day — n/a must not block completion."""
        from src.routine import check_routine

        db = get_db(empty_routine_db)
        db.execute(
            "INSERT INTO logs (timestamp, action, status, details) "
            "VALUES ('2026-04-07 08:00:00', 'morning_ingest', 'success', "
            "'{\"steps_total\": 5, \"steps_ok\": 5, \"failed\": []}')"
        )
        db.commit()
        db.close()

        res = check_routine("2026-04-07", db_path=empty_routine_db,
                            now=datetime(2026, 4, 7, 23, 0))
        na_steps = [k for k, v in res["steps"].items() if v["status"] == "n/a"]
        assert na_steps, res["steps"]
        for key in na_steps:
            assert res["steps"][key]["status"] != "done"

    def test_dead_day_does_not_look_like_a_full_one(self, empty_routine_db):
        """The load-bearing case: no ingest at all must not yield ten ticks."""
        from src.routine import check_routine

        res = check_routine("2026-04-07", db_path=empty_routine_db,
                            now=datetime(2026, 4, 7, 23, 0))
        done = [k for k, v in res["steps"].items() if v["status"] == "done"]
        assert "ingest" not in done
        assert "analysis" not in done, "an empty day must not report analysis as done"
        assert res["steps"]["ingest"]["status"] == "missing"


class TestHuntProofIsKeyedOnTheDayItCovered:
    """Step 3's proof-of-execution must key on the ROUTINE day, not the write moment.

    `logs.details` has always carried `{"date": "YYYY-MM-DD"}` — the day the hunt
    covered. Reading `DATE(timestamp)` instead broke in both directions at once,
    and row #654732/#654702 on the live DB are each one half:

    * false RED — 2026-08-26's hunt was logged at 2026-08-27 00:29, so step 3
      reported "izpilde nav pierādāma" for the day it had just finished;
    * false GREEN — that same row certified 08-27, a day the hunt never touched.

    The false green is the worse half: the row exists precisely so an honest zero
    is distinguishable from "never ran" (CLAUDE.md § a gate that cannot fail is
    not evidence), and a timestamp read hands that certification to the wrong day.
    4 of the 9 hunt rows on record carry an after-midnight LV timestamp.
    """

    DAY = "2026-08-26"
    AFTER_MIDNIGHT = "2026-08-27 00:29:23"

    def _seed_day_with_positions(self, db, day):
        db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name, party) "
                   "VALUES (1, 'Test Politiķis', 'TP')")
        db.execute(
            "INSERT INTO claims (opponent_id, topic, stance, source_url, claim_type, created_at) "
            "VALUES (1, 'NATO', 'Atbalsta', 'https://example.lv/a', 'position', ?)",
            (f"{day} 22:48:00",),
        )
        db.commit()

    def test_after_midnight_hunt_still_proves_the_day_it_covered(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._seed_day_with_positions(db, self.DAY)
        _log(db, "contradiction_hunt", self.AFTER_MIDNIGHT,
             details={"date": self.DAY, "claims_checked": 49, "found": 0})
        result = _check_contradictions(db, self.DAY)
        db.close()
        assert result["status"] == "done", (
            "a hunt logged at 00:29 for the previous routine day must still prove "
            f"that day: {result}"
        )

    def test_that_same_row_does_not_certify_the_day_it_never_covered(self, empty_routine_db):
        """The false-green half — the one that teaches an operator to trust a lie."""
        db = get_db(empty_routine_db)
        next_day = "2026-08-27"
        self._seed_day_with_positions(db, next_day)
        _log(db, "contradiction_hunt", self.AFTER_MIDNIGHT,
             details={"date": self.DAY, "claims_checked": 49, "found": 0})
        result = _check_contradictions(db, next_day)
        db.close()
        assert result["status"] == "missing", (
            f"a hunt whose details.date is {self.DAY} must not certify {next_day}: {result}"
        )

    def test_legacy_row_without_a_self_declared_day_falls_back_to_its_timestamp(
        self, empty_routine_db
    ):
        """Rows predating the `date` key must keep working, not silently stop proving."""
        db = get_db(empty_routine_db)
        self._seed_day_with_positions(db, self.DAY)
        _log(db, "contradiction_hunt", f"{self.DAY} 21:00:00", details=None)
        result = _check_contradictions(db, self.DAY)
        db.close()
        assert result["status"] == "done", result

    def test_unparseable_details_do_not_raise(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._seed_day_with_positions(db, self.DAY)
        db.execute(
            "INSERT INTO logs (timestamp, action, status, details) VALUES (?, ?, ?, ?)",
            (f"{self.DAY} 21:00:00", "contradiction_hunt", "success", "not json {"),
        )
        db.commit()
        result = _check_contradictions(db, self.DAY)
        db.close()
        assert result["status"] == "done", result


class TestWikiSyncGateCanActuallyFail:
    """Step 9 must compare the sync MOMENT, not just its date.

    Date granularity made the step structurally unable to fail on the very case
    it exists for: the morning ingest block stamps `wiki/index.md`, so the step
    reported `done` for the rest of the day — including after the afternoon
    extraction stored positions the sync never saw. Measured 2026-08-25:
    `wiki_sync: done` while 29 of 197 person pages were stale, and the stale set
    was exactly that day's 29 speakers (sync 09:36, positions ~22:48).
    """

    DAY = "2026-08-25"

    def _index(self, tmp_path, stamp):
        path = tmp_path / "index.md"
        path.write_text(f"# atmina — Indekss\n\n_Atjaunots: {stamp}_\n", encoding="utf-8")
        return str(path)

    def _db_with_afternoon_position(self, db_path, at):
        db = get_db(db_path)
        db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name, party) "
                   "VALUES (1, 'Test Politiķis', 'TP')")
        db.execute(
            "INSERT INTO claims (opponent_id, topic, stance, source_url, claim_type, created_at) "
            "VALUES (1, 'NATO', 'Atbalsta', 'https://example.lv/a', 'position', ?)",
            (at,),
        )
        db.commit()
        return db

    def test_morning_sync_is_stale_once_the_afternoon_stored_positions(
        self, empty_routine_db, tmp_path, monkeypatch
    ):
        import src.routine as routine
        monkeypatch.setattr(
            routine, "_WIKI_INDEX_PATH", self._index(tmp_path, f"{self.DAY} 09:36:00")
        )
        db = self._db_with_afternoon_position(empty_routine_db, f"{self.DAY} 22:48:00")
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "stale", (
            "a 09:36 sync cannot cover positions stored at 22:48 — this is the "
            f"case the step exists to catch: {result}"
        )

    def test_evening_sync_after_the_last_position_is_done(
        self, empty_routine_db, tmp_path, monkeypatch
    ):
        import src.routine as routine
        monkeypatch.setattr(
            routine, "_WIKI_INDEX_PATH", self._index(tmp_path, f"{self.DAY} 23:10:00")
        )
        db = self._db_with_afternoon_position(empty_routine_db, f"{self.DAY} 22:48:00")
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "done", result

    def test_no_positions_that_day_keeps_the_sync_done(
        self, empty_routine_db, tmp_path, monkeypatch
    ):
        """An honest zero: nothing to cover, so a morning sync is complete."""
        import src.routine as routine
        monkeypatch.setattr(
            routine, "_WIKI_INDEX_PATH", self._index(tmp_path, f"{self.DAY} 09:36:00")
        )
        db = get_db(empty_routine_db)
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "done", result

    def test_date_only_stamp_cannot_certify_coverage(
        self, empty_routine_db, tmp_path, monkeypatch
    ):
        """A stamp without a time makes the comparison impossible — say so, don't pass."""
        import src.routine as routine
        monkeypatch.setattr(routine, "_WIKI_INDEX_PATH", self._index(tmp_path, self.DAY))
        db = self._db_with_afternoon_position(empty_routine_db, f"{self.DAY} 22:48:00")
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "partial", result

    def test_a_different_day_is_still_stale(self, empty_routine_db, tmp_path, monkeypatch):
        import src.routine as routine
        monkeypatch.setattr(
            routine, "_WIKI_INDEX_PATH", self._index(tmp_path, "2026-08-24 23:10:00")
        )
        db = get_db(empty_routine_db)
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "stale", result


class TestRoutineStatusUsesTheRoutineDay:
    """Steps 5 and 6 must agree with the skeleton, and both with the day worked.

    On 2026-08-26 they did not. Tensions #244/#245 were stored at 00:16 LV and
    context notes #503/#504 at 00:2x, so after a fully completed routine the
    status said `✗ 5. Spriedžu reģistrēšana — Nav spriedžu`. A false red is not
    as dangerous as a false green, but it is worse than noise: it teaches the
    operator to ignore the step, and the next time it is genuinely unmet the red
    will look the same. Window: `src.briefs.routine_day_window`.
    """

    DAY = "2026-08-26"

    def _two_speakers(self, db, day):
        db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name, party) "
                   "VALUES (1, 'Pirmais', 'TP')")
        db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name, party) "
                   "VALUES (2, 'Otrais', 'TP')")
        for pid in (1, 2):
            db.execute(
                "INSERT INTO claims (opponent_id, topic, stance, source_url, "
                "claim_type, created_at) VALUES (?, 'NATO', 'Atbalsta', "
                "'https://example.lv/a', 'position', ?)",
                (pid, f"{day} 22:48:00"),
            )
        db.commit()

    @staticmethod
    def _utc_for_lv(db, lv_moment):
        """UTC value whose 'localtime' rendering is `lv_moment` — asked of SQLite.

        political_tensions.created_at is UTC; a hard-coded stamp would assert
        the host TZ instead of the rule under test.
        """
        return db.execute("SELECT datetime(?, 'utc')", (lv_moment,)).fetchone()[0]

    @pytest.mark.parametrize("moment,expected", [
        (datetime(2026, 9, 26, 0, 40), "2026-09-25"),  # vakara rutīna pēc pusnakts
        (datetime(2026, 9, 26, 5, 0), "2026-09-26"),   # robeža 05:00 — jau jaunā diena
    ])
    def test_print_routine_without_date_reports_the_routine_day(
        self, empty_routine_db, monkeypatch, capsys, moment, expected
    ):
        """`print_routine()` bez datuma = rutīnas diena, ne kalendāra diena.

        Līdz 2026-10-09 tas ņēma `today_lv()`, tāpēc 00:40 vakara rutīna redzēja
        TUKŠU jauno dienu (visi soļi ✗/⏳) un operatoram datums bija jāpadod ar roku.
        """
        import src.db as dbmod
        import src.routine as routine

        monkeypatch.setattr(dbmod, "DB_PATH", empty_routine_db)
        monkeypatch.setattr(dbmod, "now_lv_dt", lambda: moment)
        monkeypatch.setattr(routine, "now_lv_dt", lambda: moment)
        monkeypatch.setattr(routine, "today_lv", lambda: moment.date())
        seen = []
        monkeypatch.setattr(routine, "check_routine", lambda d: seen.append(d) or {
            "all_complete": True, "steps": {}})
        # Tīkls testā nekad; rinda pati — tests/test_csp_entrypoint.py.
        monkeypatch.setattr("src.csp.freshness.freshness_line", lambda: "CSP-RINDA")

        routine.print_routine()

        assert seen == [expected]
        out = capsys.readouterr().out
        assert f"RUTĪNA PABEIGTA — {expected}" in out
        assert "CSP-RINDA" in out

    def test_after_midnight_tension_counts_for_the_day_it_was_worked(
        self, empty_routine_db
    ):
        db = get_db(empty_routine_db)
        self._two_speakers(db, self.DAY)
        db.execute(
            "INSERT INTO political_tensions (source_pid, target_pid, tension_type, "
            "topic, description, created_at) VALUES (1, 2, 'spriedze', 'NATO', 'D', ?)",
            (self._utc_for_lv(db, "2026-08-27 00:16:00"),),
        )
        db.commit()
        result = _check_tensions(db, self.DAY)
        db.close()
        assert result["status"] == "done", (
            f"a tension written at 00:16 LV belongs to {self.DAY}'s routine: {result}"
        )

    def test_that_tension_does_not_also_count_for_the_calendar_day(
        self, empty_routine_db
    ):
        """Overlapping windows would double-count — the window is half-open."""
        db = get_db(empty_routine_db)
        next_day = "2026-08-27"
        self._two_speakers(db, next_day)
        db.execute(
            "INSERT INTO political_tensions (source_pid, target_pid, tension_type, "
            "topic, description, created_at) VALUES (1, 2, 'spriedze', 'NATO', 'D', ?)",
            (self._utc_for_lv(db, "2026-08-27 00:16:00"),),
        )
        db.commit()
        result = _check_tensions(db, next_day)
        db.close()
        assert result["status"] == "missing", result

    def test_after_midnight_position_counts_toward_the_speaker_threshold(
        self, empty_routine_db
    ):
        """Solis 5 skaita politiķus ar jaunām pozīcijām pa rutīnas dienu.

        Ar `DATE(created_at) = ?` otrā politiķa 00:20 LV pozīcija pārgāja uz
        nākamo dienu, slieksnis (≥2) kļuva par 1, un solis teica «n/a» dienai,
        kurā spriedžu pārbaude bija vajadzīga.
        """
        db = get_db(empty_routine_db)
        db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name, party) "
                   "VALUES (1, 'Pirmais', 'TP')")
        db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name, party) "
                   "VALUES (2, 'Otrais', 'TP')")
        for pid, created in ((1, f"{self.DAY} 22:48:00"), (2, "2026-08-27 00:20:00")):
            db.execute(
                "INSERT INTO claims (opponent_id, topic, stance, source_url, "
                "claim_type, created_at) VALUES (?, 'NATO', 'Atbalsta', "
                "'https://example.lv/a', 'position', ?)",
                (pid, created),
            )
        db.commit()
        on_day = _check_tensions(db, self.DAY)
        next_day = _check_tensions(db, "2026-08-27")
        db.close()
        assert on_day == {
            "status": "missing",
            "details": "Nav spriedžu, bet 2 politiķiem ir jaunas pozīcijas",
        }
        assert next_day["status"] == "n/a", next_day

    def test_after_midnight_context_note_counts_for_the_day_it_was_worked(
        self, empty_routine_db
    ):
        db = get_db(empty_routine_db)
        db.execute(
            "INSERT INTO context_notes (note_type, topic, content, created_at) "
            "VALUES ('context', 'NATO', 'T', '2026-08-27 00:24:00')"
        )
        db.commit()
        result = _check_tendences(db, self.DAY)
        db.close()
        assert result["status"] == "done", result

    def test_morning_block_note_stays_on_its_own_day(self, empty_routine_db):
        """06:00 LV is the next day's ingest block, not the previous night."""
        db = get_db(empty_routine_db)
        db.execute(
            "INSERT INTO context_notes (note_type, topic, content, created_at) "
            "VALUES ('context', 'NATO', 'T', '2026-08-27 06:00:00')"
        )
        db.commit()
        assert _check_tendences(db, "2026-08-27")["status"] == "done"
        assert _check_tendences(db, self.DAY)["status"] == "missing"
        db.close()


def test_print_routine_names_a_failed_info_block(empty_routine_db, monkeypatch, capsys):
    """Informatīvs bloks, kas kļūdā pazūd, izskatās kā «nav ko ziņot»."""
    import src.db as dbmod
    import src.routine as routine

    def boom(*_a, **_k):
        raise RuntimeError("tīši")

    monkeypatch.setattr(dbmod, "DB_PATH", empty_routine_db)
    monkeypatch.setattr(routine, "check_routine",
                        lambda d: {"all_complete": True, "steps": {}})
    monkeypatch.setattr("src.csp.freshness.freshness_line", lambda: "CSP-RINDA")
    monkeypatch.setattr(routine, "vestnesis_acts_for", boom)
    monkeypatch.setattr("src.coverage.compute_coverage", boom)
    monkeypatch.setattr("src.x_pool.COOKIES_DIR", None)

    routine.print_routine("2026-09-23")

    out = capsys.readouterr().out
    for block in ("VĒSTNEŠA AKTI", "X/Twitter pool", "PĀRKLĀJUMS"):
        assert any(block in line and "KĻŪDA" in line for line in out.splitlines()), block


class TestWikiSyncStepUsesTheRoutineDay:
    """Step 9 compares against the ROUTINE day (05:00 LV cut), not the calendar day.

    Trigger 2026-09-03: routine finished 01:07 LV, `wiki_sync()` ran 00:53 —
    AFTER the day's last stored position — and `print_routine('2026-09-03')`
    still showed `◐ Pēdējais sync: 2026-09-04, šodien: 2026-09-03`. 26 of 130
    briefs finish after midnight, so a calendar-day comparison fires falsely on
    a systematic basis, and a gate that fires without cause stops being a gate.
    """

    DAY = "2026-09-03"

    def _index(self, tmp_path, stamp):
        path = tmp_path / "index.md"
        path.write_text(f"# atmina — Indekss\n\n_Atjaunots: {stamp}_\n", encoding="utf-8")
        return str(path)

    def _db_with_position(self, db_path, at):
        db = get_db(db_path)
        db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name, party) "
                   "VALUES (1, 'Test Politiķis', 'TP')")
        db.execute(
            "INSERT INTO claims (opponent_id, topic, stance, source_url, claim_type, created_at) "
            "VALUES (1, 'NATO', 'Atbalsta', 'https://example.lv/a', 'position', ?)",
            (at,),
        )
        db.commit()
        return db

    def test_after_midnight_sync_covering_the_evening_is_done(
        self, empty_routine_db, tmp_path, monkeypatch
    ):
        import src.routine as routine
        monkeypatch.setattr(routine, "_WIKI_INDEX_PATH", self._index(tmp_path, "2026-09-04 00:53:00"))
        db = self._db_with_position(empty_routine_db, f"{self.DAY} 22:48:00")
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "done", result

    def test_after_midnight_position_still_belongs_to_the_day(
        self, empty_routine_db, tmp_path, monkeypatch
    ):
        """A position stored 00:30 on day+1 is the day's work; a 23:10 sync missed it."""
        import src.routine as routine
        monkeypatch.setattr(routine, "_WIKI_INDEX_PATH", self._index(tmp_path, f"{self.DAY} 23:10:00"))
        db = self._db_with_position(empty_routine_db, "2026-09-04 00:30:00")
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "stale", result

    def test_sync_before_0500_is_the_previous_routine_day(
        self, empty_routine_db, tmp_path, monkeypatch
    ):
        """Same calendar date, but 04:00 is the night of the PREVIOUS routine day."""
        import src.routine as routine
        monkeypatch.setattr(routine, "_WIKI_INDEX_PATH", self._index(tmp_path, f"{self.DAY} 04:00:00"))
        db = get_db(empty_routine_db)
        result = routine._check_wiki_sync(db, self.DAY)
        db.close()
        assert result["status"] == "stale", result


class TestVestnesisActsAreSurfaced:
    """Vēstnesis stays OUT of the extraction queue but must not be invisible.

    `platform='vestnesis'` has been filtered out of `get_pending_politicians`
    since 2026-05-06 (SA-3: 24 of 33 docs were procedural ministerial
    signatures). That is right for the announcement class — auctions,
    inheritances, UR notices, court summons — but it also silenced the
    substantive acts. Measured 2026-09-06: 2 149 vestnesis documents, 11 claims
    ever. The 2026-08-26 cost was doc 95670 «Ministru kabineta krīzes vadības
    sēdes protokols», carrying seven government deadlines on the day whose
    brief lead was exactly that topic; `reviewed_at IS NULL`, nobody read it.

    This gate does not put them back in the queue — it lists them for the
    orchestrator with a denominator, so a day with an act cannot pass unseen.
    """

    DAY = "2026-08-26"

    def _doc(self, db, doc_id, title, platform="vestnesis", scraped=None):
        db.execute(
            """INSERT INTO documents (id, content, content_hash, platform, title, scraped_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (doc_id, "saturs", f"h{doc_id}", platform, title,
             scraped or f"{self.DAY} 23:38:00"),
        )
        db.commit()

    def test_substantive_act_is_listed_with_id_and_title(self, empty_routine_db):
        from src.routine import vestnesis_acts_for
        db = get_db(empty_routine_db)
        self._doc(db, 95670, "Ministru kabineta krīzes vadības sēdes protokols")
        self._doc(db, 95671, "Izsole")
        self._doc(db, 95672, "Mantojuma lietas")
        result = vestnesis_acts_for(db, self.DAY)
        db.close()
        assert result["total"] == 3, result
        assert [a["id"] for a in result["acts"]] == [95670], result
        assert result["acts"][0]["title"].startswith("Ministru kabineta")

    def test_all_three_prefixes_match(self, empty_routine_db):
        from src.routine import vestnesis_acts_for
        db = get_db(empty_routine_db)
        self._doc(db, 1, "Ministru kabineta rīkojums Nr. 1")
        self._doc(db, 2, "Saeimas paziņojums")
        self._doc(db, 3, "Valsts prezidenta rīkojums")
        result = vestnesis_acts_for(db, self.DAY)
        db.close()
        assert result["total"] == 3
        assert [a["id"] for a in result["acts"]] == [1, 2, 3], result

    def test_denominator_is_reported_even_when_nothing_matches(self, empty_routine_db):
        """A gate that reports only findings hides its own denominator."""
        from src.routine import vestnesis_acts_for
        db = get_db(empty_routine_db)
        self._doc(db, 1, "Izsole")
        self._doc(db, 2, "Uzaicinājums uz tiesu")
        result = vestnesis_acts_for(db, self.DAY)
        db.close()
        assert result["total"] == 2, result
        assert result["acts"] == []

    def test_other_platforms_never_enter_the_denominator(self, empty_routine_db):
        from src.routine import vestnesis_acts_for
        db = get_db(empty_routine_db)
        self._doc(db, 1, "Ministru kabineta sēdes protokols")
        self._doc(db, 2, "Ministru kabineta lēmums pārstāstā", platform="web")
        result = vestnesis_acts_for(db, self.DAY)
        db.close()
        assert result["total"] == 1, result
        assert [a["id"] for a in result["acts"]] == [1]

    def test_day_boundary_is_scraped_at_like_steps_1_and_2(self, empty_routine_db):
        """`documents` carries `scraped_at`, so the day is DATE(scraped_at).

        `routine_day_window()` (05:00 cut) is defined only for the two tables
        that carry nothing but `created_at` — CLAUDE.md § A ROUTINE day is not
        a calendar day names `political_tensions` and `context_notes`, and
        excludes rows with their own event timestamp. Steps 1 and 2 read
        `DATE(d.scraped_at)`; this gate must answer for the same day they do.
        """
        from src.routine import vestnesis_acts_for
        db = get_db(empty_routine_db)
        self._doc(db, 1, "Ministru kabineta sēdes protokols",
                  scraped=f"{self.DAY} 23:38:54")
        self._doc(db, 2, "Ministru kabineta sēdes protokols",
                  scraped="2026-08-27 02:00:00")
        result = vestnesis_acts_for(db, self.DAY)
        db.close()
        assert result["total"] == 1, result
        assert [a["id"] for a in result["acts"]] == [1]

    def test_null_title_does_not_raise(self, empty_routine_db):
        from src.routine import vestnesis_acts_for
        db = get_db(empty_routine_db)
        db.execute(
            """INSERT INTO documents (id, content, content_hash, platform, scraped_at)
               VALUES (9, 'saturs', 'h9', 'vestnesis', ?)""",
            (f"{self.DAY} 10:00:00",),
        )
        db.commit()
        result = vestnesis_acts_for(db, self.DAY)
        db.close()
        assert result["total"] == 1
        assert result["acts"] == []


class TestStaleExtractionPairs:
    """Step «backlog»: old (pid, doc) subject pairs the daily queue will never offer again.

    The queue (`get_pending_politicians`, `plan_extraction.py --days 2`) walks a
    scrape-time window; a pair left behind falls out for good. The 2026-10-05
    historic sweep found 2 178 such pairs. The count is per PAIR
    (`document_politicians.extracted_at`), not per document, so a new
    politician's pair in a doc someone else already reviewed still counts.
    Vēstnesis is reported separately and never affects the status.
    """

    DAY = "2026-10-05"
    OLD = "2026-10-01 10:00:00"  # before cutoff 2026-10-04 05:00:00

    def _setup(self, db):
        db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'A Politiķis', 'TP')")
        db.execute(
            "INSERT INTO tracked_politicians (id, name, party, relationship_type) "
            "VALUES (2, 'Neaktīvs', 'TP', 'inactive')"
        )
        db.execute(
            "INSERT INTO tracked_politicians (id, name, party, relationship_type) "
            "VALUES (3, 'Relejs', NULL, 'organization')"
        )
        db.execute(
            "INSERT INTO social_accounts (opponent_id, platform, handle, feed_type) "
            "VALUES (3, 'x', 'relejs', 'relay')"
        )
        db.commit()

    def _doc(self, db, doc_id, scraped, *, pid=1, role="subject", platform="web",
             reviewed=None, extracted=None):
        db.execute(
            """INSERT INTO documents (id, content, content_hash, platform, scraped_at, reviewed_at)
               VALUES (?, 'saturs', ?, ?, ?, ?)""",
            (doc_id, f"h{doc_id}", platform, scraped, reviewed),
        )
        db.execute(
            "INSERT INTO document_politicians (document_id, politician_id, role, extracted_at) "
            "VALUES (?, ?, ?, ?)",
            (doc_id, pid, role, extracted),
        )
        db.commit()

    def _step(self, db):
        from src.routine import _check_stale_backlog
        return _check_stale_backlog(db, self.DAY)

    def test_old_pair_above_threshold_is_partial(self, empty_routine_db, monkeypatch):
        import src.routine as routine
        from src.routine import stale_extraction_pairs
        monkeypatch.setattr(routine, "STALE_PAIRS_MAX", 0)
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, self.OLD)
        pairs = stale_extraction_pairs(db, self.DAY)
        step = self._step(db)
        db.close()
        assert pairs["cutoff"] == "2026-10-04 05:00:00"
        assert [(p["pid"], p["doc_id"]) for p in pairs["main"]] == [(1, 10)], pairs
        assert step["status"] == "partial", step
        assert "galvenās platformas: 1 (slieksnis 0)" in step["details"]
        assert "scripts/plan_stale_sweep.py" in step["details"]

    def test_old_pair_at_default_threshold_is_done(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, self.OLD)
        step = self._step(db)
        db.close()
        assert step["status"] == "done", step
        assert "galvenās platformas: 1 (slieksnis 20)" in step["details"]
        assert "Vēstnesis: 0" in step["details"]

    def test_extracted_pair_is_not_counted(self, empty_routine_db, monkeypatch):
        import src.routine as routine
        monkeypatch.setattr(routine, "STALE_PAIRS_MAX", 0)
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, self.OLD, extracted="2026-10-02 18:00:00")
        step = self._step(db)
        db.close()
        assert step["status"] == "done", step

    def test_pair_with_claim_is_not_counted(self, empty_routine_db, monkeypatch):
        import src.routine as routine
        monkeypatch.setattr(routine, "STALE_PAIRS_MAX", 0)
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, self.OLD)
        db.execute(
            """INSERT INTO claims (opponent_id, document_id, topic, stance, stated_at, created_at)
               VALUES (1, 10, 'NATO', 'Atbalsta', '2026-10-01', '2026-10-01 12:00:00')"""
        )
        db.commit()
        step = self._step(db)
        db.close()
        assert step["status"] == "done", step

    def test_reviewed_doc_still_counts_for_another_politicians_pair(self, empty_routine_db):
        """Document-level reviewed_at does not cover a pair that was never extracted."""
        from src.routine import stale_extraction_pairs
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, self.OLD, reviewed="2026-10-01 18:00:00")
        pairs = stale_extraction_pairs(db, self.DAY)
        db.close()
        assert [p["doc_id"] for p in pairs["main"]] == [10], pairs

    def test_vestnesis_pair_is_separate_and_does_not_gate(self, empty_routine_db, monkeypatch):
        import src.routine as routine
        from src.routine import stale_extraction_pairs
        monkeypatch.setattr(routine, "STALE_PAIRS_MAX", 0)
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, self.OLD, platform="vestnesis")
        pairs = stale_extraction_pairs(db, self.DAY)
        step = self._step(db)
        db.close()
        assert pairs["main"] == [], pairs
        assert [p["doc_id"] for p in pairs["vestnesis"]] == [10], pairs
        assert step["status"] == "done", step
        assert "Vēstnesis: 1" in step["details"]

    def test_pair_inside_queue_window_is_not_counted(self, empty_routine_db, monkeypatch):
        """Yesterday's routine-day docs are still within `--days 2` reach."""
        import src.routine as routine
        from src.routine import stale_extraction_pairs
        monkeypatch.setattr(routine, "STALE_PAIRS_MAX", 0)
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, "2026-10-04 05:00:00")
        self._doc(db, 11, "2026-10-05 09:00:00")
        self._doc(db, 12, "2026-10-04 04:59:59")
        pairs = stale_extraction_pairs(db, self.DAY)
        db.close()
        assert [p["doc_id"] for p in pairs["main"]] == [12], pairs

    def test_out_of_queue_scope_is_not_counted(self, empty_routine_db, monkeypatch):
        """Inactive, relay and non-subject pairs are never queue work."""
        import src.routine as routine
        from src.routine import stale_extraction_pairs
        monkeypatch.setattr(routine, "STALE_PAIRS_MAX", 0)
        db = get_db(empty_routine_db)
        self._setup(db)
        self._doc(db, 10, self.OLD, pid=2)
        self._doc(db, 11, self.OLD, pid=3)
        self._doc(db, 12, self.OLD, role="mentioned")
        pairs = stale_extraction_pairs(db, self.DAY)
        step = self._step(db)
        db.close()
        assert pairs["main"] == [] and pairs["vestnesis"] == [], pairs
        assert step["status"] == "done", step


class TestDeployStep:
    """Solis 11 «Deploy»: rutīna nedrīkst būt zaļa, ja nekas netika publicēts.

    `logs.action='deploy'` raksta `scripts/deploy.sh` pēc īsta wrangler deploy
    (`timestamp` = LV, `now_lv()`); pārskata atļauja ir `publish_approvals`
    (atslēga = slugs = subjekta datums, `approved_at` LV). Logs = rutīnas diena
    (`routine_day_window`), ne kalendārā diena.
    """

    DAY = "2026-04-07"

    @staticmethod
    def _approve(db, slug, ts):
        db.execute(
            "INSERT INTO publish_approvals (subject_key, approved_at) VALUES (?, ?)",
            (slug, ts),
        )
        db.commit()

    def _check(self, path):
        from src.routine import _check_deploy
        db = get_db(path)
        try:
            return _check_deploy(db, self.DAY)
        finally:
            db.close()

    def test_na_without_deploy_or_approval(self, empty_routine_db):
        res = self._check(empty_routine_db)
        assert res["status"] == "n/a", res
        assert "deploy" in res["details"].lower()

    def test_missing_when_brief_approved_but_never_deployed(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        # Iepriekšējās dienas deploy nesedz šodienas pārskatu.
        _log(db, "deploy", "2026-04-06 23:00:00", details={"version_id": "old-v"})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "missing", res
        assert "old-v" in res["details"]

    def test_done_when_deploy_after_approval(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        _log(db, "deploy", "2026-04-07 22:10:00",
             details={"version_id": "v-123", "approved_slugs": [self.DAY]})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "done", res
        assert "v-123" in res["details"] and "22:10" in res["details"]

    def test_deploy_after_approval_without_the_slug_is_not_done(self, empty_routine_db):
        """Deploy pēc atļaujas, bet kokā nebija pārskata lapas → pārskats NAV dzīvs."""
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        _log(db, "deploy", "2026-04-07 22:10:00",
             details={"version_id": "v-noslug", "approved_slugs": ["2026-04-06"]})
        # Vecs ieraksts bez approved_slugs arī nepierāda, ka lapa aizgāja.
        _log(db, "deploy", "2026-04-07 22:20:00", details={"version_id": "v-legacy"})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "stale", res
        assert "nebija nevienā izvietotajā kokā" in res["details"]

    def test_later_deploy_without_the_slug_is_stale(self, empty_routine_db):
        """Deploy nesa D, bet vēlāks deploy (pilns koks) vairs nenesa → lapa nav live."""
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        _log(db, "deploy", "2026-04-07 22:10:00",
             details={"version_id": "v-with", "approved_slugs": [self.DAY]})
        _log(db, "deploy", "2026-04-08 11:00:00",
             details={"version_id": "v-without", "approved_slugs": ["2026-04-06"]})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "stale", res
        assert f"nesatur {self.DAY}" in res["details"]
        assert "v-without" in res["details"]

    def test_next_day_deploy_carrying_the_slug_is_done(self, empty_routine_db):
        """Apstiprināts D, izdeployots D+1 dienā (ārpus loga) ar slugu → D ir done."""
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        _log(db, "deploy", "2026-04-08 10:00:00",
             details={"version_id": "v-next", "approved_slugs": ["2026-04-06", self.DAY]})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "done", res
        assert "v-next" in res["details"]

    def test_stale_when_approval_newer_than_deploy(self, empty_routine_db):
        db = get_db(empty_routine_db)
        _log(db, "deploy", "2026-04-07 16:00:00", details={"version_id": "v-early"})
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "stale", res
        assert "v-early" in res["details"]

    def test_stale_when_data_written_after_deploy(self, empty_routine_db):
        db = get_db(empty_routine_db)
        _log(db, "deploy", "2026-04-07 16:00:00", details={"version_id": "v-early"})
        db.execute(
            "INSERT INTO context_notes (note_type, content, topic, created_at) "
            "VALUES ('context', 'Tendence', 'NATO', '2026-04-07 21:00:00')"
        )
        db.commit()
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "stale", res

    def test_position_after_deploy_is_stale_vote_claim_is_not(self, empty_routine_db):
        db = get_db(empty_routine_db)
        _log(db, "deploy", "2026-04-07 16:00:00", details={"version_id": "v"})
        db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'P', 'TP')")
        db.execute(
            "INSERT INTO claims (opponent_id, topic, stance, stated_at, created_at, claim_type) "
            "VALUES (1, 'NATO', 'Balsoja', '2026-04-07', '2026-04-07 20:00:00', 'saeima_vote')"
        )
        db.commit()
        assert self._check(empty_routine_db)["status"] == "done"
        db.execute(
            "INSERT INTO claims (opponent_id, topic, stance, stated_at, created_at, claim_type) "
            "VALUES (1, 'NATO', 'Atbalsta', '2026-04-07', '2026-04-07 21:00:00', 'position')"
        )
        db.commit()
        db.close()
        assert self._check(empty_routine_db)["status"] == "stale"

    def test_next_days_data_does_not_stale_this_day(self, empty_routine_db):
        db = get_db(empty_routine_db)
        _log(db, "deploy", "2026-04-07 23:00:00", details={"version_id": "v"})
        db.execute(
            "INSERT INTO context_notes (note_type, content, topic, created_at) "
            "VALUES ('context', 'Tendence', 'NATO', '2026-04-08 14:00:00')"
        )
        db.commit()
        db.close()
        assert self._check(empty_routine_db)["status"] == "done"

    def test_after_midnight_deploy_counts_for_previous_routine_day(self, empty_routine_db):
        """Deploy 00:40 LV nākamajā kalendārajā dienā = iepriekšējās rutīnas dienas darbs."""
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-08 00:20:00")
        _log(db, "deploy", "2026-04-08 00:40:00",
             details={"version_id": "v-night", "approved_slugs": [self.DAY]})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "done", res
        from src.routine import _check_deploy
        db = get_db(empty_routine_db)
        try:
            # ...un nākamajai rutīnas dienai tas NEskaitās.
            assert _check_deploy(db, "2026-04-08")["status"] == "n/a"
        finally:
            db.close()

    def test_missing_deploy_blocks_completion_na_does_not(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        db.close()
        res = check_routine(self.DAY, db_path=empty_routine_db,
                            now=datetime(2026, 4, 7, 23, 0))
        assert res["steps"]["deploy"]["status"] == "missing"
        assert res["all_complete"] is False

    def test_failed_deploy_without_approval_is_not_done(self, empty_routine_db):
        """Paneļa deploy, kas neizdevās (`status='failed'`), neko nepublicēja."""
        db = get_db(empty_routine_db)
        _log(db, "deploy", "2026-04-07 22:10:00", status="failed",
             details={"exit_code": 1})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "n/a", res

    def test_other_approved_pages_missing_from_site_are_stale(self, empty_routine_db):
        """Apstiprināta nedēļa vai «Atradums», kā vietnē nav, nedrīkst dot zaļu soli."""
        week = "nedela-2026-03-30"
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        self._approve(db, week, "2026-04-07 22:01:00")
        # Nākamās rutīnas dienas atļauja uz šo dienu neattiecas.
        self._approve(db, "analizes/rit", "2026-04-08 05:00:00")
        _log(db, "deploy", "2026-04-07 22:10:00",
             details={"version_id": "v1", "approved_slugs": [self.DAY]})
        res = self._check(empty_routine_db)
        assert res["status"] == "stale", res
        assert week in res["details"] and "v1" in res["details"]
        assert "analizes/rit" not in res["details"]

        _log(db, "deploy", "2026-04-07 22:20:00",
             details={"version_id": "v2", "approved_slugs": [self.DAY, week]})
        assert self._check(empty_routine_db)["status"] == "done"

        # Labojums, kas apstiprināts pēc deploy: atslēga sarakstā ir, saturs vietnē vecs.
        self._approve(db, "analizes/a1", "2026-04-07 22:30:00")
        _log(db, "deploy", "2026-04-07 22:25:00",
             details={"version_id": "v3", "approved_slugs": [self.DAY, week, "analizes/a1"]})
        res = self._check(empty_routine_db)
        assert res["status"] == "stale" and "analizes/a1" in res["details"], res

        for n in range(2, 6):
            self._approve(db, f"analizes/a{n}", "2026-04-07 22:40:00")
        db.close()
        details = self._check(empty_routine_db)["details"]
        assert details.count("analizes/a") == 3 and "un vēl 2" in details, details

    def test_other_pages_do_not_hide_missing_brief_and_old_log_is_silent(self, empty_routine_db):
        """Dienas pārskata `missing` paliek pirmais; ieraksts bez `approved_slugs` neko nepierāda."""
        week = "nedela-2026-03-30"
        db = get_db(empty_routine_db)
        self._approve(db, week, "2026-04-06 22:00:00")
        _log(db, "deploy", "2026-04-07 16:00:00", details={"version_id": "v-legacy"})
        res = self._check(empty_routine_db)
        assert res["status"] == "done" and week not in res["details"], res

        db.execute("DELETE FROM logs")
        _log(db, "deploy", "2026-04-06 23:00:00",
             details={"version_id": "v-old", "approved_slugs": []})
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "missing", res
        assert res["details"].startswith("Pārskats apstiprināts") and week in res["details"], res

    def test_failed_deploy_after_carrying_deploy_stays_done(self, empty_routine_db):
        """Neizdevies vēlāks deploy neko nenomainīja — live joprojām nes pārskatu."""
        db = get_db(empty_routine_db)
        self._approve(db, self.DAY, "2026-04-07 22:00:00")
        _log(db, "deploy", "2026-04-07 22:10:00",
             details={"version_id": "v-ok", "approved_slugs": [self.DAY]})
        _log(db, "deploy", "2026-04-07 22:30:00", status="timeout",
             details={"timeout_seconds": 300})
        db.close()
        res = self._check(empty_routine_db)
        assert res["status"] == "done", res
        assert "v-ok" in res["details"]


class TestContradictionStepsUseRoutineDay:
    """Soļi 3–4 skaita pretrunas un pozīcijas pa RUTĪNAS dienu, ne kalendāra dienu.

    `contradictions.detected_at` un `claims.created_at` ir LV (now_lv()). Vakara
    rutīna beidzas pēc pusnakts: pretruna, kas atrasta 00:30 LV, ir iepriekšējās
    dienas darbs (2026-09-25 mērījumā 3 no 35 pretrunām). Ar `DATE(...) = ?`
    solis 3 teica «missing», bet solis 4 — «n/a» par dienu, kurā pretruna BIJA.
    Logs: `src.briefs.routine_day_window`.
    """

    DAY = "2026-09-25"

    def _seed(self, db, claim_created, contra_detected, reviewed=0):
        db.execute("INSERT INTO tracked_politicians (id, name, party) "
                   "VALUES (1, 'Pusnakts Politiķis', 'TP')")
        db.execute(
            "INSERT INTO claims (id, opponent_id, topic, stance, source_url, "
            "claim_type, stated_at, created_at) VALUES (1, 1, 'Veselības aprūpe', "
            "'Pret slimnīcu slēgšanu', 'https://x.lv/v1', 'position', ?, ?)",
            (self.DAY, claim_created),
        )
        db.execute(
            "INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id, "
            "topic, summary, severity, reviewed, confirmed, detected_at) VALUES "
            "(1, 1, 1, 'Veselības aprūpe', 'P', 'reversal', ?, 1, ?)",
            (reviewed, contra_detected),
        )
        db.commit()

    def test_post_midnight_contradiction_proves_the_hunt(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._seed(db, "2026-09-25 21:00:00", "2026-09-26 00:30:00")
        result = _check_contradictions(db, self.DAY)
        db.close()
        assert result == {
            "status": "done",
            "details": "1 pozīcijas pārbaudītas, 1 pretrunas atrastas",
        }

    def test_post_midnight_position_counts_for_the_day_it_was_worked(
        self, empty_routine_db
    ):
        db = get_db(empty_routine_db)
        self._seed(db, "2026-09-26 00:20:00", "2026-09-25 22:00:00")
        result = _check_contradictions(db, self.DAY)
        db.close()
        assert result == {
            "status": "done",
            "details": "1 pozīcijas pārbaudītas, 1 pretrunas atrastas",
        }

    def test_post_midnight_rows_do_not_also_count_for_the_calendar_day(
        self, empty_routine_db
    ):
        db = get_db(empty_routine_db)
        self._seed(db, "2026-09-26 00:20:00", "2026-09-26 00:30:00")
        assert _check_contradictions(db, "2026-09-26") == {
            "status": "n/a", "details": "Nav jaunu pozīciju pārbaudei",
        }
        assert _check_devils_advocate(db, "2026-09-26") == {
            "status": "n/a", "details": "Nav jaunu pretrunu pārskatīšanai",
        }
        db.close()

    def test_devils_advocate_sees_post_midnight_unreviewed(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._seed(db, "2026-09-25 21:00:00", "2026-09-26 00:30:00", reviewed=0)
        result = _check_devils_advocate(db, self.DAY)
        db.close()
        assert result == {
            "status": "missing",
            "details": "0/1 pretrunas pārskatītas — palaid @devils-advocate",
        }

    def test_devils_advocate_counts_post_midnight_reviewed(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._seed(db, "2026-09-25 21:00:00", "2026-09-26 00:30:00", reviewed=1)
        result = _check_devils_advocate(db, self.DAY)
        db.close()
        assert result == {"status": "done", "details": "1/1 pretrunas pārskatītas"}


class TestHuntTrace:
    """Pretrunu soļa tvērums un pēda (audits 2026-10-15, plāns
    docs/superpowers/plans/archive/2026-10-15-pretrunu-pedas-parklajums.md)."""

    DAY = "2026-04-07"

    def _seed(self, db, path):
        from src.saeima.schema import init_saeima_tables
        init_saeima_tables(path)
        db.execute("INSERT INTO tracked_politicians (id, name, party) "
                   "VALUES (1, 'Balsotājs', 'A'), (2, 'Nebalsotājs', 'B')")
        for pid, ts in ((1, f"{self.DAY} 15:00:00"), (2, f"{self.DAY} 16:00:00"),
                        (1, "2026-04-08 06:00:00")):
            db.execute(
                "INSERT INTO claims (opponent_id, topic, stance, source_url, claim_type, created_at) "
                "VALUES (?, 'NATO', 'x', ?, 'position', ?)", (pid, f"https://e.lv/{pid}/{ts}", ts))
        db.execute("INSERT INTO saeima_votes (id, motif, vote_date) VALUES (1, 'm', '2026-04-01')")
        db.execute("INSERT INTO saeima_individual_votes (vote_id, deputy_name, vote, politician_id) "
                   "VALUES (1, 'B', 'Par', 1), (1, 'N', 'Nebalsoja', 2)")
        db.commit()

    def test_scope_is_the_routine_day_and_voters_need_a_cast_ballot(self, empty_routine_db):
        db = get_db(empty_routine_db)
        self._seed(db, empty_routine_db)
        s = hunt_scope(db, self.DAY)
        db.close()
        assert len(s["claim_ids"]) == 2          # 04-08 06:00 pieder nākamajai dienai
        assert s["politician_ids"] == [1, 2]
        assert s["voter_ids"] == [1]             # 'Nebalsoja' nav balss (Data Contract 4b)

    def test_votes_days_are_sittings_the_new_positions_speak_at_and_newly_loaded_votes(self, empty_routine_db):
        """Kļūme: stenogrammas pozīcija ar `stated_at` sēdes dienā tiek glabāta nedēļu vēlāk,
        un tās dienas balsojumus pret deputāta pozīcijām neviens nenoliek (04.12.2026.: 39 pāri)."""
        db = get_db(empty_routine_db)
        self._seed(db, empty_routine_db)
        db.execute("UPDATE saeima_votes SET created_at = '2026-04-01 20:00:00' WHERE id = 1")
        db.execute("INSERT INTO saeima_votes (id, motif, vote_date, created_at) VALUES "
                   "(2, 'm', '2026-04-02', '2026-04-02 20:00:00'), (3, 'm', '2026-04-06', '2026-04-06 20:00:00')")
        db.execute("INSERT INTO saeima_individual_votes (vote_id, deputy_name, vote, politician_id) "
                   "VALUES (2, 'B', 'Par', 1), (3, 'B', 'Pret', 1), (3, 'N', 'Nebalsoja', 2)")
        db.execute("UPDATE claims SET stated_at = '2026-04-02 00:00:00' WHERE opponent_id = 1 AND created_at LIKE ?",
                   (f"{self.DAY}%",))
        db.commit()
        # Deputāts 1 pēdējo reizi pārbaudīts 04-05; 04-06 dienas pēdā ir tikai deputāts 2.
        for traced_day, pid in (("2026-04-05", 1), ("2026-04-06", 2)):
            log_hunt_trace(claim_ids=[1], politician_ids=[pid], found=0, rejected_candidates=[],
                           day=traced_day, db_path=empty_routine_db)
            db.execute("UPDATE logs SET timestamp = ? WHERE action = 'contradiction_hunt' "
                       "AND json_extract(details, '$.date') = ?", (f"{traced_day} 23:00:00", traced_day))
            db.commit()
        s = hunt_scope(db, self.DAY)
        db.close()
        # 04-02: pozīcijas diena. 04-06: balsojums ielādēts 20:00 — pirms tās dienas kopējās pēdas,
        # bet pēc deputāta 1 PAŠA pēdējās pēdas, tātad viņam jauns. 04-01: ne viens, ne otrs.
        assert s["votes_days"] == {1: ["2026-04-02", "2026-04-06"]}

    def test_trace_takes_the_hunters_own_files_and_refuses_an_incomplete_set(self, empty_routine_db, tmp_path):
        """Kļūme: mednieka izvērtēti un noraidīti kandidāti pazūd, jo viena grupa failu
        neuzrakstīja vai ieraksts ir bez pamatojuma — un pēda tāpat izskatās pilna."""
        import json as _json

        from src.dashboard.views import candidates

        def entry(**over):
            return {"claim_new": 2, "politician_id": 1, "kind": "rhetoric_vs_vote",
                    "verdict": "NESKAIDRS", "fp_class": "", "why": "Izšķirs stenogramma.", **over}

        (tmp_path / "rejected-G1.json").write_text(_json.dumps([entry()], ensure_ascii=False), encoding="utf-8")
        (tmp_path / "rejected-G2.json").write_text("[]", encoding="utf-8")  # izvērtēja, neko nenoraidīja

        def trace(groups):
            return log_hunt_trace(claim_ids=[1], politician_ids=[1], found=0, rejected_dir=tmp_path,
                                  groups=groups, day=self.DAY, db_path=empty_routine_db)

        with pytest.raises(ValueError, match="grupai G3 nav faila"):
            trace(["G1", "G2", "G3"])
        with pytest.raises(ValueError, match="rejected-G2.json nepieder"):
            trace(["G1"])
        (tmp_path / "rejected-G3.json").write_text(
            _json.dumps([entry(why=""), entry(verdict="nav pretrunas"), entry(fp_class="NESKAIDRS")], ensure_ascii=False),
            encoding="utf-8")
        with pytest.raises(ValueError) as bad:
            trace(["G1", "G2", "G3"])
        assert all(s in str(bad.value) for s in ("[0]: trūkst why", "[1]: verdict", "[2]: fp_class"))
        db = get_db(empty_routine_db)
        assert db.execute("SELECT COUNT(*) FROM logs WHERE action = 'contradiction_hunt'").fetchone()[0] == 0
        db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'Balsotājs', 'A')")
        db.commit()
        db.close()

        (tmp_path / "rejected-G3.json").unlink()
        trace(["G1", "G2"])
        candidates._CACHE.update({"key": None, "ts": None, "result": None})
        ctx = candidates.get_candidates_context(db_path=empty_routine_db, days=100000)
        row, = ctx["candidates"]  # panelis lasa to, ko pēda uzrakstīja; vārds no politician_id
        assert (row["politician"], row["verdict"], row["claim_new"]) == ("Balsotājs", "NESKAIDRS", 2)

    def test_trace_after_midnight_belongs_to_previous_day(self, empty_routine_db):
        day = log_hunt_trace(claim_ids=[1], politician_ids=[1], found=0, rejected_candidates=[],
                             db_path=empty_routine_db, now=datetime(2026, 4, 8, 0, 30))
        assert day == "2026-04-07"
        with pytest.raises(TypeError):   # vecais ieradums — date ar roku (#656431)
            log_hunt_trace(claim_ids=[1], politician_ids=[1], found=0, rejected_candidates=[],
                           db_path=empty_routine_db, date="2026-04-08")


class TestHuntCoverage:
    """`_check_contradictions` rēķina «pārbaudīti N no M» no pēdas sarakstiem;
    rindas raksta `log_hunt_trace` — tests lasa to, ko raksta rakstītājs."""

    DAY = TestHuntTrace.DAY

    def _setup(self, path):
        db = get_db(path)
        TestHuntTrace()._seed(db, path)
        return db, hunt_scope(db, self.DAY)

    def _trace(self, path, claim_ids, politician_ids):
        log_hunt_trace(claim_ids=claim_ids, politician_ids=politician_ids, found=0,
                       rejected_candidates=[], day=self.DAY, db_path=path)

    def test_done_when_all_claims_and_voters_are_named(self, empty_routine_db):
        db, s = self._setup(empty_routine_db)
        self._trace(empty_routine_db, s["claim_ids"], s["voter_ids"])
        r = _check_contradictions(db, self.DAY)
        db.close()
        assert r["status"] == "done" and "balsotāji 1/1" in r["details"], r

    def test_partial_when_a_voter_is_missing(self, empty_routine_db):
        db, s = self._setup(empty_routine_db)
        self._trace(empty_routine_db, s["claim_ids"], [])
        r = _check_contradictions(db, self.DAY)
        db.close()
        assert r["status"] == "partial" and "Balsotājs" in r["details"], r

    def test_partial_when_a_claim_is_missing(self, empty_routine_db):
        db, s = self._setup(empty_routine_db)
        self._trace(empty_routine_db, s["claim_ids"][:1], s["voter_ids"])
        r = _check_contradictions(db, self.DAY)
        db.close()
        assert r["status"] == "partial" and "pozīcijas 1/2" in r["details"], r

    def test_union_of_two_rows_is_done(self, empty_routine_db):
        db, s = self._setup(empty_routine_db)
        self._trace(empty_routine_db, s["claim_ids"][:1], [])
        self._trace(empty_routine_db, s["claim_ids"][1:], s["voter_ids"])
        r = _check_contradictions(db, self.DAY)
        db.close()
        assert r["status"] == "done", r


class TestDiacriticHealthRoutineDay:
    """Garumzīmju pārbaude skaita RUTĪNAS dienu, ne kalendāra dienu.

    Vakara rutīna beidzas ap 00:40 LV, tāpēc 02:00 glabāta pozīcija pieder
    iepriekšējai rutīnas dienai (`src.briefs.routine_day_window`, 05:00 LV).
    Ar `DATE(created_at) = ?` tā pazuda no savas dienas un uzradās nākamajā.
    """

    STRIPPED = ("Atbalsta to, ka valdibai ir jaieklauj budzeta lidzekli "
                "aizsardzibai un ari izglitibai, jo tas ir loti svarigi valstij")

    def test_claim_at_0200_belongs_to_previous_routine_day(self, empty_routine_db, monkeypatch):
        import src.db
        from src.routine import _check_diacritic_health
        monkeypatch.setattr(src.db, "DB_PATH", empty_routine_db)
        db = get_db(empty_routine_db)
        db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'Test Politiķis', 'TP')")
        db.execute(
            "INSERT INTO claims (opponent_id, topic, stance, claim_type, created_at) "
            "VALUES (1, 'NATO', ?, 'position', '2026-10-19 02:00:00')",
            (self.STRIPPED,),
        )
        db.commit()
        db.close()
        assert _check_diacritic_health("2026-10-18") is not None
        assert _check_diacritic_health("2026-10-19") is None


def test_generate_step_is_stale_when_positions_page_is_older_than_newest_position(
        routine_db, tmp_path, monkeypatch):
    """Šaurs renders atjauno index.html, bet ne pozīciju lapu — solis nedrīkst rādīt ✓.

    06. un 07.12.2026. tā live nonāca koks bez divu dienu pozīcijām.
    """
    import src.routine as routine
    index = tmp_path / "index.html"
    data = tmp_path / "pozicijas-data.json"
    index.write_text("x", encoding="utf-8")
    data.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(routine, "_OUTPUT_INDEX_PATH", str(index))
    old = datetime(2026, 4, 6, 8, 0).timestamp()  # pirms fixture pozīcijas 2026-04-07 12:00
    os.utime(data, (old, old))
    db = get_db(routine_db)
    try:
        stale = routine._check_generate(db, "2026-04-07")
        overnight = datetime(2026, 4, 8, 3, 17).timestamp()
        os.utime(index, (overnight, overnight))
        os.utime(data, (overnight, overnight))
        assert routine._check_generate(db, "2026-04-08")["status"] == "stale"
        assert routine._check_generate(db, "2026-04-07")["status"] == "done"
        # 01:17 UTC is later than the 03:17 LV render, still before 05:00.
        db.execute("UPDATE analyses SET created_at='2026-04-08 01:17:00'")
        assert routine._check_generate(db, "2026-04-07")["status"] == "stale"
        os.utime(index, None)
        os.utime(data, None)  # pozīciju lapa pārbūvēta tagad
        fresh = routine._check_generate(db, "2026-04-07")
        monkeypatch.setattr(routine, "_stale_data_page", lambda db: None)  # mutants
        os.utime(data, (old, old))
        mutant = routine._check_generate(db, "2026-04-07")
    finally:
        db.close()
    assert stale["status"] == "stale" and "pozicijas" in stale["details"], stale
    assert fresh["status"] == "done", fresh
    assert mutant["status"] == "done", mutant  # bez pārbaudes vecā lapa izskatās kārtībā
