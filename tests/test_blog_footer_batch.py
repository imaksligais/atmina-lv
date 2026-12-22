"""P1 build-perf: batched daily-brief footer stats (replaces the N+1).

`_fetch_blog_posts` previously ran a 7-subquery footer block per daily brief
(blog.py:197-211), each subquery wrapping date(scraped_at)/date(stated_at)/
date(detected_at) so SQLite could not use an index — 54 briefs over the 33k-row
documents + 514k-row claims tables cost ~12.6s. `_compute_brief_footers(db)`
computes the same counts ONCE via four GROUP BY date(...) scans, keyed by
subject date. This locks per-date keying (a batching bug would cross-contaminate
counts between dates) and the journalist/saeima exclusions.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile


def _two_date_fixture() -> str:
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = sqlite3.connect(path)
    db.executescript(
        """
        CREATE TABLE documents (id INTEGER PRIMARY KEY, scraped_at TEXT, platform TEXT, source_domain TEXT, title TEXT, content TEXT);
        CREATE TABLE tracked_politicians (id INTEGER PRIMARY KEY, name TEXT, party TEXT, relationship_type TEXT);
        CREATE TABLE claims (id INTEGER PRIMARY KEY, opponent_id INTEGER, document_id INTEGER, topic TEXT, stance TEXT,
                             source_url TEXT, stated_at TEXT, claim_type TEXT NOT NULL DEFAULT 'position');
        CREATE TABLE contradictions (id INTEGER PRIMARY KEY, opponent_id INTEGER, detected_at TEXT, confirmed INTEGER);
        CREATE TABLE saeima_votes (id INTEGER PRIMARY KEY, vote_date TEXT, motif TEXT);

        -- A tracked politician (counts) + a journalist (must be excluded from positions).
        INSERT INTO tracked_politicians VALUES (1, 'Tracked', 'JV', 'tracked');
        INSERT INTO tracked_politicians VALUES (2, 'Journo', NULL, 'journalist');

        -- Date A = 2026-05-01: 2 web + 1 twitter + 1 x_mention (+ 1 'saeima' excluded),
        --   3 tracked positions (+ 1 journalist position excluded), 2 votes, 1 contradiction.
        INSERT INTO documents (id, scraped_at, platform) VALUES (10, '2026-05-01', 'web');
        INSERT INTO documents (id, scraped_at, platform) VALUES (11, '2026-05-01', 'web');
        INSERT INTO documents (id, scraped_at, platform) VALUES (12, '2026-05-01', 'twitter');
        INSERT INTO documents (id, scraped_at, platform) VALUES (13, '2026-05-01', 'x_mention');
        INSERT INTO documents (id, scraped_at, platform) VALUES (14, '2026-05-01', 'saeima');
        INSERT INTO claims (opponent_id, stated_at, claim_type) VALUES (1, '2026-05-01', 'position');
        INSERT INTO claims (opponent_id, stated_at, claim_type) VALUES (1, '2026-05-01', 'position');
        INSERT INTO claims (opponent_id, stated_at, claim_type) VALUES (1, '2026-05-01', 'position');
        INSERT INTO claims (opponent_id, stated_at, claim_type) VALUES (2, '2026-05-01', 'position');
        INSERT INTO saeima_votes (vote_date) VALUES ('2026-05-01'), ('2026-05-01');
        -- Klātbūtne nav balsojums (Data Contract 4b): kājenē neskaitās.
        INSERT INTO saeima_votes (vote_date, motif) VALUES
            ('2026-05-01', 'Deputātu klātbūtnes reģistrācija'), ('2026-05-01', 'Kvoruma pārbaude');
        INSERT INTO contradictions (opponent_id, detected_at) VALUES (1, '2026-05-01 09:00:00');

        -- Date B = 2026-05-02: 1 web + 2 x_mention, 1 position, 5 votes, 0 contradictions.
        INSERT INTO documents (id, scraped_at, platform) VALUES (20, '2026-05-02', 'web');
        INSERT INTO documents (id, scraped_at, platform) VALUES (21, '2026-05-02', 'x_mention');
        INSERT INTO documents (id, scraped_at, platform) VALUES (22, '2026-05-02', 'x_mention');
        INSERT INTO claims (opponent_id, stated_at, claim_type) VALUES (1, '2026-05-02', 'position');
        INSERT INTO saeima_votes (vote_date) VALUES
            ('2026-05-02'), ('2026-05-02'), ('2026-05-02'), ('2026-05-02'), ('2026-05-02');
        """
    )
    db.commit()
    db.close()
    return path


def test_compute_brief_footers_keys_counts_per_date():
    from src.render.blog import _compute_brief_footers

    path = _two_date_fixture()
    try:
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        footers = _compute_brief_footers(db)
        db.close()
    finally:
        os.unlink(path)

    a = footers["2026-05-01"]
    assert a["web"] == 2
    assert a["twitter"] == 1
    assert a["mentions"] == 1
    assert a["doc_count"] == 4, "doc_count = web+twitter+mentions, excludes 'saeima'"
    assert a["positions"] == 3, "journalist position must be excluded"
    assert a["votes"] == 2, "klātbūtnes reģistrācija un kvoruma pārbaude nav balsojumi"
    assert a["contradictions"] == 1

    b = footers["2026-05-02"]
    assert b["web"] == 1
    assert b["twitter"] == 0
    assert b["mentions"] == 2
    assert b["doc_count"] == 3
    assert b["positions"] == 1
    assert b["votes"] == 5
    assert b["contradictions"] == 0


def test_compute_brief_footers_unknown_date_absent():
    """A date with no activity is simply absent from the map (caller .get → 0)."""
    from src.render.blog import _compute_brief_footers

    path = _two_date_fixture()
    try:
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        footers = _compute_brief_footers(db)
        db.close()
    finally:
        os.unlink(path)
    assert "2026-04-30" not in footers


def _footers_with_contradictions(*detected_at: str):
    from src.render.blog import _compute_brief_footers

    path = _two_date_fixture()
    try:
        db = sqlite3.connect(path)
        for ts in detected_at:
            db.execute("INSERT INTO contradictions (opponent_id, detected_at) VALUES (1, ?)", (ts,))
        db.commit()
        footers = _compute_brief_footers(db)
        db.close()
    finally:
        os.unlink(path)
    return footers


def test_post_cutover_contradiction_counts_in_the_routine_day_footer():
    """Pēc pārejas (FOOTER_ROUTINE_DAY_FROM) pretruna 00:30 LV dienā D+1 ir dienas
    D rutīnas darbs: pārskats D to skaita (routine_day_contradiction_count), tāpēc
    arī D kājenei tā jāskaita, nevis D+1 kājenei. 06:00 LV rinda paliek savā
    kalendāra dienā."""
    footers = _footers_with_contradictions("2026-10-02 00:30:00", "2026-10-02 06:00:00")
    assert footers["2026-10-01"]["contradictions"] == 1
    assert footers["2026-10-02"]["contradictions"] == 1


def test_pre_cutover_footer_keeps_the_calendar_day_count():
    """Publicētās kājenes (pirms FOOTER_ROUTINE_DAY_FROM) nedrīkst mainīties: tur
    00:30 LV pretruna paliek savā kalendāra dienā, kā tā tika publicēta
    (#24, #33, #39 — minētas nākamās dienas pārskata tekstā)."""
    footers = _footers_with_contradictions("2026-05-02 00:30:00", "2026-05-02 06:00:00")
    assert footers["2026-05-01"]["contradictions"] == 1  # fiksturas 09:00 rinda
    assert footers["2026-05-02"]["contradictions"] == 2


def test_cutover_day_loses_no_contradiction():
    """Pārejas dienas 00:00–05:00 rinda pieder rutīnas dienai pirms pārejas, kas
    grupē pa kalendāru — tā jāskaita pārejas dienas kājenē, nevis jāpazaudē."""
    from src.render.blog import FOOTER_ROUTINE_DAY_FROM

    footers = _footers_with_contradictions(f"{FOOTER_ROUTINE_DAY_FROM} 00:30:00")
    assert footers[FOOTER_ROUTINE_DAY_FROM]["contradictions"] == 1
