import sqlite3


def _create_test_db(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE tracked_politicians (id INTEGER PRIMARY KEY, name TEXT, party TEXT, role TEXT, relationship_type TEXT DEFAULT 'neutral', name_forms TEXT DEFAULT '[]')")
    # party_id + parties mirror src/schema.sql (Datu kontrakts #4a): the party
    # page frontmatter counts program_promise rows through claims.party_id.
    db.execute("CREATE TABLE claims (id INTEGER PRIMARY KEY, opponent_id INTEGER, document_id INTEGER, topic TEXT, stance TEXT, confidence REAL, salience REAL, source_url TEXT, stated_at TEXT, claim_type TEXT NOT NULL DEFAULT 'position', party_id INTEGER, created_at TEXT)")
    db.execute("CREATE TABLE parties (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, short_name TEXT NOT NULL UNIQUE, coalition_status TEXT DEFAULT 'opposition')")
    db.execute("CREATE TABLE contradictions (id INTEGER PRIMARY KEY, opponent_id INTEGER, claim_old_id INTEGER, claim_new_id INTEGER, topic TEXT, summary TEXT, severity TEXT, confirmed BOOLEAN DEFAULT 0, reviewed BOOLEAN DEFAULT 0, detected_at TEXT)")
    db.execute("CREATE TABLE saeima_individual_votes (id INTEGER PRIMARY KEY, vote_id INTEGER, deputy_name TEXT, faction TEXT, vote TEXT, politician_id INTEGER)")
    db.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY, content TEXT, source_url TEXT, source_domain TEXT, platform TEXT DEFAULT 'web', scraped_at TEXT, reviewed_at TEXT)")
    db.execute("""CREATE TABLE document_politicians (
        document_id INTEGER NOT NULL,
        politician_id INTEGER NOT NULL,
        role TEXT NOT NULL DEFAULT 'subject',
        PRIMARY KEY (document_id, politician_id, role)
    )""")
    # social_accounts is queried by the backlog counters via
    # src.scope.queue_politician_sql() (2026-08-02): a relay news account's
    # documents are not backlog, because no extractor is ever offered them.
    # Second time this hand-rolled fixture has fallen behind the writer it is
    # supposed to mirror (see political_tensions below) — the fixture is a
    # partial copy of src/schema.sql, so it drifts by construction.
    db.execute("""CREATE TABLE social_accounts (
        id INTEGER PRIMARY KEY,
        opponent_id INTEGER,
        platform TEXT,
        handle TEXT,
        feed_type TEXT DEFAULT 'first_party'
    )""")
    # political_tensions is queried by _gather_person_signal, which wiki_sync
    # now invokes per politician via _render_person_synthesis.
    db.execute("""CREATE TABLE political_tensions (
        id INTEGER PRIMARY KEY,
        source_pid INTEGER,
        target_pid INTEGER,
        topic TEXT,
        description TEXT,
        tension_type TEXT DEFAULT 'spriedze',
        source_url TEXT,
        created_at TEXT
    )""")
    # context_notes: wiki_sync exports daily/weekly brief rows to the vault
    # (2026-10-11). Third time this partial copy of src/schema.sql lagged.
    db.execute("CREATE TABLE context_notes (id INTEGER PRIMARY KEY, opponent_id INTEGER, topic TEXT, note_type TEXT, content TEXT NOT NULL, source TEXT, expires_at DATE, created_at TEXT)")
    db.execute("INSERT INTO tracked_politicians (id, name, party, role) VALUES (1, 'Testa Politiķe', 'TP', 'Deputāte')")
    db.execute("INSERT INTO tracked_politicians (id, name, party, role) VALUES (2, 'Otrs Tests', 'JV', 'Deputāts')")
    db.execute("INSERT INTO claims (opponent_id, topic, stance, confidence, salience, stated_at, created_at) VALUES (1, 'Budžets un finanses', 'Atbalsta nodokļu samazināšanu', 0.85, 0.7, '2026-04-01', datetime('now'))")
    db.commit()
    return db


# wiki_sync writes both per-person stubs AND a sub-index (persons/personas.md,
# a Latvian-named index file — see src.wiki_lint._INDEX_NAMES). Filtering only
# `stem != "index"` leaves personas.md in, and `glob()` order is unsorted and
# platform-dependent — so person_files[0] picked a real stub on Windows but the
# index on Linux/CI. Exclude the sub-index and sort for a deterministic pick.
def _person_stub_files(wiki_dir):
    return sorted(
        p
        for p in (wiki_dir / "persons").glob("*.md")
        if p.stem not in ("index", "personas")
    )


def test_wiki_sync_creates_index(tmp_path):
    from src.wiki import wiki_sync
    db_path = str(tmp_path / "test.db")
    _create_test_db(db_path)
    wiki_dir = tmp_path / "wiki"
    result = wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    assert (wiki_dir / "index.md").exists()
    assert result["persons"] >= 1


def test_wiki_sync_creates_person_stub(tmp_path):
    from src.wiki import wiki_sync
    db_path = str(tmp_path / "test.db")
    _create_test_db(db_path)
    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    person_files = _person_stub_files(wiki_dir)
    assert len(person_files) >= 1
    content = person_files[0].read_text(encoding="utf-8")
    assert "---" in content
    assert "name:" in content
    assert "party:" in content
    # Pēc 2026-04-25 sanācijas: position vs vote counts ir atsevišķi.
    # `claims:` lauks tika dropts, jo apvienoja position+saeima_vote un radīja parpratumu.
    assert "positions:" in content
    assert "votes:" in content


def test_wiki_sync_preserves_manual_content(tmp_path):
    from src.wiki import wiki_sync
    db_path = str(tmp_path / "test.db")
    _create_test_db(db_path)
    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    person_file = _person_stub_files(wiki_dir)[0]
    original = person_file.read_text(encoding="utf-8")
    person_file.write_text(original + "\n\n## Mans profils\n\nŠī ir manuāla piezīme.\n", encoding="utf-8")
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    updated = person_file.read_text(encoding="utf-8")
    assert "Mans profils" in updated
    assert "manuāla piezīme" in updated


def test_index_groups_by_party(tmp_path):
    from src.wiki import wiki_sync
    db_path = str(tmp_path / "test.db")
    _create_test_db(db_path)
    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    index = (wiki_dir / "index.md").read_text(encoding="utf-8")
    # Should link to sub-indexes (Latvian-named files for graph readability —
    # see project_wiki_index_naming memory).
    assert "[[persons/personas|" in index
    assert "[[parties/partijas|" in index
    # Sub-indexes should contain party names
    persons_index = (wiki_dir / "persons" / "personas.md").read_text(encoding="utf-8")
    assert "JV" in persons_index or "TP" in persons_index
    # Should NOT contain relationship_type groupings
    assert "Opozīcija" not in index


def test_index_party_count_excludes_null_party(tmp_path):
    """Index 'Struktūra' party count must exclude active entities with no party
    (journalists, news outlets, organizations) and match the partijas.md
    headline.

    Regression: _build_index grouped by tp.party WITHOUT the
    `AND tp.party IS NOT NULL` filter that its sibling _build_parties_index
    applies, so a NULL-party GROUP BY bucket leaked in and inflated
    len(party_rows) by one (prod showed 16 in index.md vs 15 in partijas.md).
    """
    import re
    from src.wiki import wiki_sync
    db_path = str(tmp_path / "test.db")
    db = _create_test_db(db_path)  # politicians 1 (TP) + 2 (JV), both active
    # An active tracked entity with no party — e.g. a relayed news outlet.
    db.execute(
        "INSERT INTO tracked_politicians (id, name, party, role, relationship_type) "
        "VALUES (3, 'LTV Ziņas', NULL, 'Medijs', 'journalist')"
    )
    db.commit()
    db.close()

    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))

    index = (wiki_dir / "index.md").read_text(encoding="utf-8")
    parties_index = (wiki_dir / "parties" / "partijas.md").read_text(encoding="utf-8")

    index_count = int(re.search(r"Partijas\]\] — (\d+) partijas", index).group(1))
    parties_count = int(re.search(r"\*\*(\d+)\*\* partijas", parties_index).group(1))

    # Only TP and JV are real parties; the NULL-party outlet must not count.
    assert parties_count == 2
    assert index_count == 2, f"NULL-party bucket leaked: index says {index_count} partijas"
    assert index_count == parties_count


from pathlib import Path

from src.wiki import _update_page_with_sync_block


def test_sync_block_inserted_into_new_page(tmp_path):
    """New page gets frontmatter + sync block, nothing else."""
    page = tmp_path / "test.md"
    fm = {"name": "Test", "claims": 3}
    block = "- **Top tēmas:** [[A]] (50%), [[B]] (30%)\n"

    _update_page_with_sync_block(page, fm, block)

    text = page.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "<!-- SYNC-AUTO -->" in text
    assert "<!-- /SYNC-AUTO -->" in text
    assert "**Top tēmas:**" in text


def test_sync_block_empty_no_markers_written(tmp_path):
    """Empty block means no markers in output — body stays clean."""
    page = tmp_path / "test.md"
    fm = {"name": "Test", "claims": 0}

    _update_page_with_sync_block(page, fm, "")

    text = page.read_text(encoding="utf-8")
    assert "<!-- SYNC-AUTO -->" not in text
    assert "<!-- /SYNC-AUTO -->" not in text


def test_sync_block_replaces_existing(tmp_path):
    """Existing sync block is replaced with new content; manual text preserved."""
    page = tmp_path / "test.md"
    page.write_text(
        "---\nname: Test\n---\n\n"
        "Manuālais konteksts paliek.\n\n"
        "<!-- SYNC-AUTO -->\n"
        "- **vecs:** dati\n"
        "<!-- /SYNC-AUTO -->\n\n"
        "Vairāk manuāla teksta.\n",
        encoding="utf-8",
    )

    _update_page_with_sync_block(
        page,
        {"name": "Test"},
        "- **Top tēmas:** [[A]] (50%)\n",
    )

    text = page.read_text(encoding="utf-8")
    assert "Manuālais konteksts paliek." in text
    assert "Vairāk manuāla teksta." in text
    assert "vecs:" not in text
    assert "**Top tēmas:**" in text
    assert text.count("<!-- SYNC-AUTO -->") == 1
    assert text.count("<!-- /SYNC-AUTO -->") == 1


def test_sync_block_removed_when_empty(tmp_path):
    """If block becomes empty, existing markers + content are removed; manual preserved."""
    page = tmp_path / "test.md"
    page.write_text(
        "---\nname: Test\n---\n\n"
        "Manuālais konteksts.\n\n"
        "<!-- SYNC-AUTO -->\n"
        "- **vecs:** dati\n"
        "<!-- /SYNC-AUTO -->\n",
        encoding="utf-8",
    )

    _update_page_with_sync_block(page, {"name": "Test"}, "")

    text = page.read_text(encoding="utf-8")
    assert "Manuālais konteksts." in text
    assert "<!-- SYNC-AUTO -->" not in text
    assert "vecs:" not in text


def test_sync_block_appended_to_existing_body_without_markers(tmp_path):
    """Existing page with manual body but no markers: block is appended after body."""
    page = tmp_path / "test.md"
    page.write_text(
        "---\nname: Test\n---\n\nManuāls saturs.\n",
        encoding="utf-8",
    )

    _update_page_with_sync_block(
        page,
        {"name": "Test"},
        "- **Top tēmas:** [[A]] (50%)\n",
    )

    text = page.read_text(encoding="utf-8")
    manual_idx = text.index("Manuāls saturs.")
    marker_idx = text.index("<!-- SYNC-AUTO -->")
    assert manual_idx < marker_idx
    assert "**Top tēmas:**" in text


import sqlite3

import pytest

import src.db as db_mod
import src.wiki as wiki_mod
from src.wiki import _gather_person_signal


@pytest.fixture
def wiki_tmp_db(tmp_path, monkeypatch):
    """Fresh DB with schema, used for wiki signal tests."""
    db_path = str(tmp_path / "wiki_test.db")
    db_mod.init_db(db_path)
    # init_db does not create Saeima tables (they live in src/saeima.py).
    # wiki_sync() queries saeima_individual_votes, so we must create them.
    from src.saeima import init_saeima_tables
    init_saeima_tables(db_path)

    orig_get_db = db_mod.get_db

    def _redirected(db_path_arg: str = db_path) -> sqlite3.Connection:
        return orig_get_db(db_path)

    monkeypatch.setattr(db_mod, "get_db", _redirected)
    monkeypatch.setattr(wiki_mod, "get_db", _redirected, raising=False)

    conn = orig_get_db(db_path)
    yield conn
    conn.close()


def test_signal_empty_for_politician_with_no_data(wiki_tmp_db):
    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms) VALUES (1, 'Empty', '[]')"
    )
    wiki_tmp_db.commit()

    signal = _gather_person_signal(wiki_tmp_db, 1)
    assert signal["top_topics"] == []
    assert signal["activity_30d"] is None
    assert signal["tensions"] == []
    assert signal["contradictions"] is None


def test_signal_top_topics_requires_3_topics_with_2_claims_each(wiki_tmp_db):
    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms) VALUES (1, 'P', '[]')"
    )
    for topic in ("Budžets", "Imigrācija"):
        for i in range(3):
            wiki_tmp_db.execute(
                """INSERT INTO claims (opponent_id, topic, stance, confidence, salience,
                                       source_url, stated_at, claim_type)
                   VALUES (1, ?, ?, 0.8, 0.5, ?, '2026-04-15', 'position')""",
                (topic, f"stance-{i}", f"https://x.com/p/status/{topic}_{i}"),
            )
    wiki_tmp_db.commit()

    signal = _gather_person_signal(wiki_tmp_db, 1)
    assert signal["top_topics"] == []


def test_signal_top_topics_populated_when_3_topics_have_2_claims(wiki_tmp_db):
    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms) VALUES (1, 'P', '[]')"
    )
    counts = {"Budžets": 5, "Imigrācija": 3, "Aizsardzība": 2, "Vēlēšanas": 2}
    for topic, n in counts.items():
        for i in range(n):
            wiki_tmp_db.execute(
                """INSERT INTO claims (opponent_id, topic, stance, confidence, salience,
                                       source_url, stated_at, claim_type)
                   VALUES (1, ?, ?, 0.8, 0.5, ?, '2026-04-15', 'position')""",
                (topic, f"s-{i}", f"https://x.com/p/status/{topic}_{i}"),
            )
    wiki_tmp_db.commit()

    signal = _gather_person_signal(wiki_tmp_db, 1)
    assert len(signal["top_topics"]) == 3
    assert signal["top_topics"][0]["topic"] == "Budžets"
    assert signal["top_topics"][0]["count"] == 5
    assert signal["top_topics"][0]["pct"] == 42


def test_signal_tensions_returns_top_3_by_count(wiki_tmp_db):
    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms) VALUES (1, 'A', '[]')"
    )
    for tpid, tname in ((10, "B"), (20, "C"), (30, "D"), (40, "E")):
        wiki_tmp_db.execute(
            "INSERT INTO tracked_politicians (id, name, name_forms) VALUES (?, ?, '[]')",
            (tpid, tname),
        )
    counts = {10: 3, 20: 2, 30: 1, 40: 1}
    for tpid, n in counts.items():
        for i in range(n):
            wiki_tmp_db.execute(
                """INSERT INTO political_tensions
                   (source_pid, target_pid, topic, description, tension_type, source_url)
                   VALUES (1, ?, 'T', 'd', 'uzbrukums', ?)""",
                (tpid, f"https://x.com/a/status/{tpid}_{i}"),
            )
    wiki_tmp_db.commit()

    signal = _gather_person_signal(wiki_tmp_db, 1)
    assert len(signal["tensions"]) == 3
    assert signal["tensions"][0]["target_pid"] == 10
    assert signal["tensions"][0]["target_name"] == "B"
    assert signal["tensions"][0]["count"] == 3


def test_signal_contradictions_only_confirmed(wiki_tmp_db):
    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms) VALUES (1, 'P', '[]')"
    )
    for i in (1, 2, 3, 4):
        wiki_tmp_db.execute(
            """INSERT INTO claims (id, opponent_id, topic, stance, confidence, salience,
                                   source_url, stated_at, claim_type)
               VALUES (?, 1, 'T', ?, 0.8, 0.5, ?, '2026-04-15', ?)""",
            (i, f"s-{i}", f"https://x.com/p/{i}", "position" if i < 3 else "saeima_vote"),
        )
    wiki_tmp_db.execute(
        """INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id, topic,
           summary, severity, confirmed, reviewed, detected_at)
           VALUES (1, 1, 2, 'Budžets', 'shift', 'reversal', 1, 1, '2026-04-10')"""
    )
    wiki_tmp_db.execute(
        """INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id, topic,
           summary, severity, confirmed, reviewed, detected_at)
           VALUES (1, 1, 3, 'Aizsardzība', 'vote-gap', 'direct_contradiction', 0, 0, '2026-04-11')"""
    )
    wiki_tmp_db.execute(
        """INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id, topic,
           summary, severity, confirmed, reviewed, detected_at)
           VALUES (1, 2, 4, 'Budžets', 'vote-gap', 'direct_contradiction', 1, 1, '2026-04-12')"""
    )
    wiki_tmp_db.commit()

    signal = _gather_person_signal(wiki_tmp_db, 1)
    assert signal["contradictions"] is not None
    assert signal["contradictions"]["total"] == 2
    assert signal["contradictions"]["rhetoric_action"] == 1
    assert signal["contradictions"]["position_shift"] == 1
    assert signal["contradictions"]["last_topic"] == "Budžets"
    assert signal["contradictions"]["last_date"].startswith("2026-04-12")


def test_signal_activity_30d_with_and_without_baseline(wiki_tmp_db):
    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms) VALUES (1, 'P', '[]')"
    )
    for i in range(4):
        wiki_tmp_db.execute(
            """INSERT INTO claims (opponent_id, topic, stance, confidence, salience,
                                   source_url, stated_at, claim_type)
               VALUES (1, 'T', ?, 0.8, 0.5, ?, date('now', '-5 days'), 'position')""",
            (f"r{i}", f"https://x.com/p/r{i}"),
        )
    for i in range(4):
        wiki_tmp_db.execute(
            """INSERT INTO claims (opponent_id, topic, stance, confidence, salience,
                                   source_url, stated_at, claim_type)
               VALUES (1, 'T', ?, 0.8, 0.5, ?, date('now', '-45 days'), 'position')""",
            (f"o{i}", f"https://x.com/p/o{i}"),
        )
    wiki_tmp_db.commit()

    signal = _gather_person_signal(wiki_tmp_db, 1)
    assert signal["activity_30d"] is not None
    assert signal["activity_30d"]["count"] == 4
    assert signal["activity_30d"]["ratio"] is None


from src.wiki import _render_person_synthesis, WikiSynthesisOverflow


def test_render_empty_signal_returns_empty_string():
    signal = {
        "top_topics": [],
        "activity_30d": None,
        "tensions": [],
        "contradictions": None,
    }
    assert _render_person_synthesis(signal) == ""


def test_render_only_top_topics():
    signal = {
        "top_topics": [
            {"topic": "Budžets", "count": 5, "pct": 42},
            {"topic": "Imigrācija", "count": 3, "pct": 25},
            {"topic": "Aizsardzība", "count": 2, "pct": 17},
        ],
        "activity_30d": None,
        "tensions": [],
        "contradictions": None,
    }
    out = _render_person_synthesis(signal)
    assert "**Top tēmas:**" in out
    assert "[[topics/budzets|Budžets]]" in out
    assert "(42%)" in out
    assert out.count("- **") == 1


def test_render_activity_with_ratio():
    signal = {
        "top_topics": [],
        "activity_30d": {"count": 8, "ratio": 1.3},
        "tensions": [],
        "contradictions": None,
    }
    out = _render_person_synthesis(signal)
    assert "**30d:** 8 claims, 1.3× bāzes līnija" in out


def test_render_activity_without_ratio():
    signal = {
        "top_topics": [],
        "activity_30d": {"count": 3, "ratio": None},
        "tensions": [],
        "contradictions": None,
    }
    out = _render_person_synthesis(signal)
    assert "**30d:** 3 claims" in out
    assert "bāzes līnija" not in out


def test_render_tensions_format():
    signal = {
        "top_topics": [],
        "activity_30d": None,
        "tensions": [
            {"target_pid": 10, "target_name": "Andris Kulbergs", "count": 3, "tension_type": "uzbrukums"},
            {"target_pid": 20, "target_name": "Edmunds Cepurītis", "count": 2, "tension_type": "spriedze"},
        ],
        "contradictions": None,
    }
    out = _render_person_synthesis(signal)
    assert "**Spriedzes:**" in out
    assert "[[persons/andris-kulbergs|Andris Kulbergs]] (3 uzbrukumi)" in out
    assert "[[persons/edmunds-cepuritis|Edmunds Cepurītis]] (2 spriedzes)" in out


def test_render_tensions_inactive_target_has_no_link():
    # `inactive` politiķim persons/ lapa netiek ģenerēta (wiki.py filtrē
    # relationship_type != 'inactive'), tāpēc saite būtu salauzta
    # (2026-10-07: inese-vaidere → aleksejs-roslikovs).
    signal = {
        "top_topics": [],
        "activity_30d": None,
        "tensions": [
            {"target_pid": 211, "target_name": "Aleksejs Rosļikovs", "count": 1,
             "tension_type": "uzbrukums", "target_inactive": True},
        ],
        "contradictions": None,
    }
    out = _render_person_synthesis(signal)
    assert "Aleksejs Rosļikovs (1 uzbrukums)" in out
    assert "[[persons/aleksejs-roslikovs" not in out


def test_render_contradictions_with_both_types():
    signal = {
        "top_topics": [],
        "activity_30d": None,
        "tensions": [],
        "contradictions": {
            "total": 2,
            "rhetoric_action": 1,
            "position_shift": 1,
            "last_topic": "airBaltic",
            "last_date": "2026-04-14 00:00:00",
        },
    }
    out = _render_person_synthesis(signal)
    assert "**Pretrunas:**" in out
    assert "2 apstiprinātas" in out
    assert "1 retorika↔balsojums" in out
    assert "1 pozīciju maiņa" in out
    assert "[[topics/airbaltic|airBaltic]]" in out
    assert "2026-04-14" in out


def test_render_contradictions_only_position_shift():
    signal = {
        "top_topics": [],
        "activity_30d": None,
        "tensions": [],
        "contradictions": {
            "total": 1,
            "rhetoric_action": 0,
            "position_shift": 1,
            "last_topic": "Budžets",
            "last_date": "2026-04-10 00:00:00",
        },
    }
    out = _render_person_synthesis(signal)
    assert "1 apstiprināta" in out
    assert "retorika" not in out
    assert "pozīciju maiņa" not in out


def test_render_full_signal_all_four_bullets():
    signal = {
        "top_topics": [
            {"topic": "airBaltic", "count": 18, "pct": 23},
            {"topic": "Koalīcija", "count": 12, "pct": 16},
            {"topic": "Degviela", "count": 9, "pct": 12},
        ],
        "activity_30d": {"count": 8, "ratio": 1.3},
        "tensions": [
            {"target_pid": 10, "target_name": "A. Kulbergs", "count": 3, "tension_type": "uzbrukums"},
        ],
        "contradictions": {
            "total": 2,
            "rhetoric_action": 1,
            "position_shift": 1,
            "last_topic": "airBaltic",
            "last_date": "2026-04-14 00:00:00",
        },
    }
    out = _render_person_synthesis(signal)
    assert out.count("- **") == 4
    assert "Top tēmas" in out
    assert "30d" in out
    assert "Spriedzes" in out
    assert "Pretrunas" in out


def test_render_overflow_raises():
    huge_topic = "X" * 2000
    signal = {
        "top_topics": [
            {"topic": huge_topic, "count": 5, "pct": 50},
            {"topic": "B", "count": 3, "pct": 30},
            {"topic": "C", "count": 2, "pct": 20},
        ],
        "activity_30d": None,
        "tensions": [],
        "contradictions": None,
    }
    with pytest.raises(WikiSynthesisOverflow):
        _render_person_synthesis(signal)


def test_wiki_sync_writes_synthesis_block_when_signal_present(wiki_tmp_db, tmp_path, monkeypatch):
    """End-to-end: politician with signal gets sync block in their page."""
    from src.wiki import wiki_sync

    wiki_dir = tmp_path / "wiki"
    wiki_dir.mkdir()
    monkeypatch.setattr("src.wiki.WIKI_DIR", wiki_dir, raising=False)

    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms, relationship_type) VALUES (1, 'Testa Politis', '[]', 'tracked')"
    )
    topics = {"Budžets": 5, "Imigrācija": 3, "Aizsardzība": 2}
    for topic, n in topics.items():
        for i in range(n):
            wiki_tmp_db.execute(
                """INSERT INTO claims (opponent_id, topic, stance, confidence, salience,
                                       source_url, stated_at, claim_type)
                   VALUES (1, ?, ?, 0.8, 0.5, ?, date('now', '-5 days'), 'position')""",
                (topic, f"s-{i}", f"https://x.com/p/{topic}_{i}"),
            )
    wiki_tmp_db.commit()

    wiki_sync(wiki_dir=str(wiki_dir))

    page = wiki_dir / "persons" / "testa-politis.md"
    assert page.exists()
    text = page.read_text(encoding="utf-8")
    assert "<!-- SYNC-AUTO -->" in text
    assert "**Top tēmas:**" in text
    assert "[[topics/budzets|Budžets]]" in text

    # The form is not the point — resolvability is. wiki_sync wrote bare
    # `[[Budžets]]` links until 2026-08-02, which resolve to no file (pages
    # live at topics/<slug>.md), so it was the single largest producer of
    # broken links in the vault: 338 across 82 person pages, while wiki_lint
    # reported "0 broken links" because it only walks the four index files.
    import re

    for target in re.findall(r"\[\[([^\]|#]+)", text):
        assert (wiki_dir / f"{target}.md").exists(), (
            f"synthesis block links to {target!r}, which resolves to no page"
        )


def test_wiki_sync_empty_body_when_no_signal(wiki_tmp_db, tmp_path, monkeypatch):
    """Politician with no claims → page has frontmatter only, no markers."""
    from src.wiki import wiki_sync

    wiki_dir = tmp_path / "wiki"
    wiki_dir.mkdir()
    monkeypatch.setattr("src.wiki.WIKI_DIR", wiki_dir, raising=False)

    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms, relationship_type) VALUES (2, 'Silent Politis', '[]', 'tracked')"
    )
    wiki_tmp_db.commit()

    wiki_sync(wiki_dir=str(wiki_dir))

    page = wiki_dir / "persons" / "silent-politis.md"
    assert page.exists()
    text = page.read_text(encoding="utf-8")
    assert "<!-- SYNC-AUTO -->" not in text


def test_wiki_sync_preserves_manual_content_when_updating(wiki_tmp_db, tmp_path, monkeypatch):
    """Existing page with manual notes keeps them after sync."""
    from src.wiki import wiki_sync

    wiki_dir = tmp_path / "wiki"
    persons_dir = wiki_dir / "persons"
    persons_dir.mkdir(parents=True)
    monkeypatch.setattr("src.wiki.WIKI_DIR", wiki_dir, raising=False)

    page = persons_dir / "testa-politis.md"
    page.write_text(
        "---\nname: Testa Politis\n---\n\n"
        "**Manuāls konteksts:** bijušais teātra režisors.\n",
        encoding="utf-8",
    )

    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms, relationship_type) VALUES (1, 'Testa Politis', '[]', 'tracked')"
    )
    for topic in ("A", "B", "C"):
        for i in range(2):
            wiki_tmp_db.execute(
                """INSERT INTO claims (opponent_id, topic, stance, confidence, salience,
                                       source_url, stated_at, claim_type)
                   VALUES (1, ?, ?, 0.8, 0.5, ?, date('now', '-5 days'), 'position')""",
                (topic, f"s-{i}", f"https://x.com/p/{topic}_{i}"),
            )
    wiki_tmp_db.commit()

    wiki_sync(wiki_dir=str(wiki_dir))

    text = page.read_text(encoding="utf-8")
    assert "bijušais teātra režisors" in text
    assert "<!-- SYNC-AUTO -->" in text


# ------------------------------------------------- NUL-corruption self-healing
#
# 2026-08-01 audit: 22 tracked wiki pages (20 topics + 2 parties) carried a
# contiguous NUL run in place of their body, committed to the PUBLIC repo since
# 2026-05-31. A truncated write leaves the frontmatter intact and the tail
# unflushed, so the filesystem serves zeros. NUL decodes fine as UTF-8, so
# _parse_frontmatter handed it back as an ordinary body and _update_page's
# preserve-the-body contract rewrote it every sync — the damage could not
# self-heal, which is why it survived two months of daily syncs.


def test_update_page_strips_nul_corruption_from_body(tmp_path):
    """A NUL-run body must not survive a sync."""
    from src.wiki import _update_page

    page = tmp_path / "klimats.md"
    page.write_text("---\ntopic: Klimats\n---\n\n" + "\x00" * 240, encoding="utf-8")

    _update_page(page, {"topic": "Klimats", "positions": 16})

    raw = page.read_bytes()
    assert b"\x00" not in raw, "NUL bytes survived the sync"
    assert "topic: Klimats" in page.read_text(encoding="utf-8")


def test_update_page_restores_default_body_when_body_was_destroyed(tmp_path):
    """A party page whose member list was lost to NULs gets it rebuilt."""
    from src.wiki import _update_page

    page = tmp_path / "partija.md"
    page.write_text("---\nparty: X\n---\n\n" + "\x00" * 900, encoding="utf-8")

    fresh_body = "\n## Biedri\n\n- [[persons/anna-berzina|Anna Bērziņa]]\n"
    _update_page(page, {"party": "X", "members": 1}, fresh_body)

    text = page.read_text(encoding="utf-8")
    assert "\x00" not in text
    assert "## Biedri" in text
    assert "Anna Bērziņa" in text


def test_update_page_still_preserves_real_manual_body(tmp_path):
    """The repair must not become an excuse to overwrite genuine content."""
    from src.wiki import _update_page

    page = tmp_path / "tema.md"
    page.write_text(
        "---\ntopic: Vide\n---\n\n## Manuālas piezīmes\n\nSvarīgs konteksts.\n",
        encoding="utf-8",
    )

    _update_page(page, {"topic": "Vide", "positions": 9}, "\n## Noklusējums\n")

    text = page.read_text(encoding="utf-8")
    assert "Svarīgs konteksts." in text
    assert "## Noklusējums" not in text


def test_sync_block_page_strips_nul_corruption(tmp_path):
    """Person pages go through the other writer — it needs the same guard."""
    from src.wiki import _update_page_with_sync_block

    page = tmp_path / "persona.md"
    page.write_text("---\nname: X\n---\n\n" + "\x00" * 120, encoding="utf-8")

    _update_page_with_sync_block(page, {"name": "X"}, "- **Top tēmas:** [[A]]\n")

    raw = page.read_bytes()
    assert b"\x00" not in raw
    assert "Top tēmas" in page.read_text(encoding="utf-8")


# Teksta formāti, ko šis vārts sargā. PNG un citi binārie NAV sarakstā:
# tie pēc formāta satur NUL baitus, tāpēc to skenēšana padara vārtu pastāvīgi
# sarkanu (2026-09-10: 20 `wiki/synthesis/images/*.png` pēc `5c488fa5`, kad
# sintēžu hero attēli kļuva versionēti). Pastāvīgi sarkans vārts ir tā paša
# defekta spogulis kā vārts, kas nevar nokrist — abus sāk ignorēt.
_WIKI_TEXT_SUFFIXES = {".md", ".base", ".html", ".json", ".yaml", ".yml"}

# Apakšējā robeža skenētajiem failiem: bez tās suffix filtrs var kļūt par
# vārtiem, kas neko neskatās (pārsauc paplašinājumu → 0 skenētu → zaļš).
# 2026-09-11 mērījums: 370 teksta faili no 390 izsekotajiem `wiki/`.
_WIKI_TEXT_FLOOR = 300


def test_no_tracked_wiki_page_contains_nul_bytes():
    """Repo-wide guard: the corrupted pages must stay repaired."""
    import subprocess

    root = Path(__file__).resolve().parents[1]
    listed = subprocess.run(
        ["git", "ls-files", "wiki"],
        cwd=root, capture_output=True, text=True, check=True,
    ).stdout.split("\n")

    bad = []
    scanned = 0
    for rel in listed:
        if not rel.strip():
            continue
        p = root / rel
        if p.suffix.lower() not in _WIKI_TEXT_SUFFIXES or not p.is_file():
            continue
        scanned += 1
        if b"\x00" in p.read_bytes():
            bad.append(rel)

    assert scanned >= _WIKI_TEXT_FLOOR, (
        f"vārts neko neskatījās: skenēti tikai {scanned} teksta faili "
        f"(gaidīts >= {_WIKI_TEXT_FLOOR}) — pārbaudi _WIKI_TEXT_SUFFIXES"
    )
    assert not bad, f"NUL bytes in tracked wiki pages ({scanned} skenēti): {bad}"


def test_party_biedri_list_stays_in_sync(tmp_path):
    """BACKLOG 2026-08-04: '## Biedri' bija write-once — 10 no 18 lapām
    novecoja (Šmits palika zem Stabilitātei! arī pēc DB labojuma 07-26).
    Saraksts tagad dzīvo SYNC blokā un seko DB katrā sync."""
    from src.wiki import wiki_sync

    db_path = str(tmp_path / "t.db")
    wiki_dir = tmp_path / "wiki"
    db = _create_test_db(db_path)
    db.execute(
        "INSERT INTO tracked_politicians (id, name, party, role)"
        " VALUES (3, 'Trešais Cilvēks', 'TP', 'Deputāts')"
    )
    db.commit()

    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    page = wiki_dir / "parties" / "tp.md"
    text = page.read_text(encoding="utf-8")
    assert "Testa Politiķe" in text
    assert "Trešais Cilvēks" in text

    db.execute("UPDATE tracked_politicians SET party='JV' WHERE id=3")
    db.commit()
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    text = page.read_text(encoding="utf-8")
    assert "Testa Politiķe" in text
    assert "Trešais Cilvēks" not in text, "izstājies biedrs palika write-once sarakstā"

    # Operatora lēmums 2026-12-12: partijas skaitļi (lapā UN indeksā) attiecas
    # uz tiem pašiem aktīvajiem profiliem, kurus rāda biedru saraksts. Neaktīvs
    # biedrs ar pozīciju, apstiprinātu pretrunu un balsi nedrīkst mainīt nevienu.
    import yaml

    db.execute(
        "INSERT INTO tracked_politicians (id, name, party, role, relationship_type)"
        " VALUES (4, 'Bijusī Biedre', 'TP', 'Deputāte', 'inactive')"
    )
    db.execute(
        "INSERT INTO claims (opponent_id, topic, stance, confidence, salience, stated_at, created_at)"
        " VALUES (4, 'Veselība', 'Iebilst', 0.8, 0.6, '2026-04-05', datetime('now'))"
    )
    db.execute(
        "INSERT INTO contradictions (opponent_id, topic, summary, severity, confirmed, detected_at)"
        " VALUES (4, 'Veselība', 's', 'minor_shift', 1, '2026-11-13')"
    )
    for pid in (1, 4, 4):
        db.execute(
            "INSERT INTO saeima_individual_votes (vote_id, deputy_name, vote, politician_id)"
            " VALUES (1, 'x', 'Par', ?)", (pid,)
        )
    db.commit()
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    text = page.read_text(encoding="utf-8")
    fm = yaml.safe_load(text.split("---")[1])
    assert "Bijusī Biedre" not in text, "neaktīvs biedrs parādās partijas lapā"
    for key, expected in (("members", 1), ("claims", 1), ("contradictions", 0), ("votes_par", 1)):
        assert fm[key] == expected, f"tp.md {key}: {fm[key]}, gaidīts {expected}"
    assert fm["top_topics"] == ["Budžets un finanses"], f"top_topics: {fm['top_topics']}"
    index = (wiki_dir / "parties" / "partijas.md").read_text(encoding="utf-8")
    rows = [ln for ln in index.splitlines() if ln.startswith("| [[parties/tp\\|")]
    assert len(rows) == 1, f"partijas.md: TP rinda atrasta {len(rows)} reizes"
    # | Partija | Biedri | Pozīcijas | Pretrunas | Par | Pret | Atturas |
    cells = [c.strip() for c in rows[0].split("|")[3:-1]]
    assert cells == ["1", "1", "0", "1", "0", "0"], f"partijas.md TP rinda: {cells}"


def test_party_page_legacy_biedri_replaced_manual_content_kept(tmp_path):
    """Migrācija: vēsturiskās lapas nes ar roku rakstītu '## Biedri' ĀRPUS
    sync markieriem. Sync to aizstāj ar ģenerēto bloku; cits manuāls saturs
    paliek neaiztikts."""
    from src.wiki import wiki_sync

    db_path = str(tmp_path / "t.db")
    wiki_dir = tmp_path / "wiki"
    _create_test_db(db_path)

    (wiki_dir / "parties").mkdir(parents=True)
    (wiki_dir / "parties" / "tp.md").write_text(
        "---\nparty: TP\n---\n\n"
        "## Biedri\n\n- [[persons/vecais-biedrs|Vecais Biedrs]]\n\n"
        "## Piezīmes\n\nManuāls saturs, kam jāpaliek.\n",
        encoding="utf-8",
    )

    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    text = (wiki_dir / "parties" / "tp.md").read_text(encoding="utf-8")
    assert "Vecais Biedrs" not in text, "vecais hand-saraksts nav aizstāts"
    assert "Testa Politiķe" in text
    assert "Manuāls saturs, kam jāpaliek." in text
    assert text.count("## Biedri") == 1


def test_party_page_reports_program_promises_separately(tmp_path):
    """BACKLOG [FIX] 2026-08-17: partijai ar TIKAI programmas solījumiem lapa
    rādīja `claims: 0` (pēc claim_type vārtiem — Datu kontrakts #4) un
    izskatījās, ka partija neko nedara. Operatora verdikts: atsevišķs
    `program_promises:` lauks BLAKUS `claims:`, nevis pārsaukšana.

    Tests lasa tieši to, ko rakstītājs raksta — ģenerētās lapas frontmatter —
    un pārbauda abus laukus (denominators: 2 partiju lapas, viena ar
    solījumiem, viena bez)."""
    from src.wiki import wiki_sync

    db_path = str(tmp_path / "t.db")
    wiki_dir = tmp_path / "wiki"
    db = _create_test_db(db_path)
    # Partija glabājas ar ĪSO vārdu tracked_politicians.party (kā MMN/JKP) —
    # sasaiste ar claims.party_id iet caur parties.short_name.
    db.execute("INSERT INTO parties (id, name, short_name) VALUES (9, 'Solījumu Partija', 'SP')")
    db.execute(
        "INSERT INTO tracked_politicians (id, name, party, role)"
        " VALUES (4, 'Solītāja Persona', 'SP', 'Saraksta līdere')"
    )
    for topic in ("Budžets un finanses", "Izglītība", "Veselība"):
        db.execute(
            "INSERT INTO claims (opponent_id, party_id, topic, stance, confidence,"
            " salience, claim_type, stated_at, created_at)"
            " VALUES (4, 9, ?, 'Sola vairāk', 0.8, 0.7, 'program_promise', '2026-07-02', datetime('now'))",
            (topic,),
        )
    db.commit()

    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))

    sp = (wiki_dir / "parties" / "sp.md").read_text(encoding="utf-8")
    assert "claims: 0" in sp, "programmas solījumi nedrīkst skaitīties kā pozīcijas"
    assert "program_promises: 3" in sp, sp

    # Godīga nulle: partijai bez programmas lauks tomēr ir klāt.
    tp = (wiki_dir / "parties" / "tp.md").read_text(encoding="utf-8")
    assert "program_promises: 0" in tp, tp


def test_wiki_sync_prunes_topic_page_when_claims_gone(tmp_path):
    """2026-08-23 defekts: dzēšot tēmas pēdējo claim, lapa palika kokā.

    `wiki_sync` pārrakstīja lapas, kurām dati IR, bet mapi nepārstaigāja, tāpēc
    `topics/uznemejdarbiba-un-valsts-iejauksanas.md` kļuva par `orphan_page` +
    `isolated_topic` (lints: orphans 0→1). Vārtiem jābūt simetriskiem ar
    izveidošanu — izmet tieši to, ko tas pats vaicājums vairs neizveidotu.
    """
    import sqlite3

    from src.wiki import wiki_sync

    db_path = str(tmp_path / "test.db")
    db = _create_test_db(db_path)
    db.execute(
        "INSERT INTO claims (opponent_id, topic, stance, confidence, salience,"
        " stated_at, created_at) VALUES"
        " (1, 'Uzņēmējdarbība un valsts iejaukšanās', 'Atbalsta', 0.8, 0.6,"
        " '2026-08-21', datetime('now')),"
        " (1, 'Veselība', 'Atbalsta', 0.8, 0.6, '2026-08-21', datetime('now'))"
    )
    db.commit()
    db.close()

    wiki_dir = tmp_path / "wiki"
    result = wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    page = wiki_dir / "topics" / "uznemejdarbiba-un-valsts-iejauksanas.md"
    assert page.exists(), "lapai jāeksistē, kamēr claim ir"
    assert result["topics_pruned"] == []

    # Otra tēma ar redaktora tekstu zem metadatiem (kā «Degviela un
    # enerģētika»): `_update_page` tekstu saglabā, tātad dzēšana to iznīcinātu.
    manual = wiki_dir / "topics" / "veseliba.md"
    manual.write_text(
        manual.read_text(encoding="utf-8") + "\nRedaktora piezīme par tēmu.\n",
        encoding="utf-8",
    )
    # Trešā lapa bez metadatiem — neskaidra struktūra, arī jāsaglabā.
    odd = wiki_dir / "topics" / "bez-metadatiem.md"
    odd.write_text("Tikai teksts.\n", encoding="utf-8")

    db = sqlite3.connect(db_path)
    db.execute(
        "DELETE FROM claims WHERE topic IN"
        " ('Uzņēmējdarbība un valsts iejaukšanās', 'Veselība')"
    )
    db.commit()
    db.close()

    result = wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    assert not page.exists(), "tukša ģenerēta lapa bez neviena claim jāizmet"
    assert result["topics_pruned"] == ["uznemejdarbiba-un-valsts-iejauksanas.md"]
    assert manual.exists(), "lapa ar manuālu tekstu nedrīkst tikt izdzēsta"
    manual_text = manual.read_text(encoding="utf-8")
    assert "Redaktora piezīme par tēmu." in manual_text
    # Saglabātās lapas skaitļi nedrīkst palikt pēdējās sinhronizācijas stāvoklī.
    assert "positions: 0\n" in manual_text, "saglabātā lapa rāda novecojušu pozīciju skaitu"
    assert "Testa Politiķe" not in manual_text, "saglabātā lapa rāda novecojušus līderus"
    assert odd.read_text(encoding="utf-8") == "Tikai teksts.\n", "neskaidra lapa mainīta"
    assert odd.exists(), "lapa ar neskaidru struktūru nedrīkst tikt izdzēsta"
    kept = result.get("topics_kept_manual")
    assert kept == ["bez-metadatiem.md", "veseliba.md"], f"saglabātās lapas: {kept}"

    # Dzīvā tēma NEDRĪKST aiziet līdzi, un apakšindekss paliek.
    assert (wiki_dir / "topics" / "budzets-un-finanses.md").exists()
    assert (wiki_dir / "topics" / "temas.md").exists()


def test_wiki_sync_prune_does_not_touch_person_or_party_pages(tmp_path):
    """Tikai `topics/` — person/party lapām semantika ir cita."""
    import sqlite3

    from src.wiki import wiki_sync

    db_path = str(tmp_path / "test.db")
    _create_test_db(db_path).close()
    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    person_pages = {p.name for p in _person_stub_files(wiki_dir)}
    party_pages = {p.name for p in (wiki_dir / "parties").glob("*.md")}
    assert person_pages and party_pages

    db = sqlite3.connect(db_path)
    db.execute("DELETE FROM claims")
    db.commit()
    db.close()

    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    assert {p.name for p in _person_stub_files(wiki_dir)} == person_pages
    assert {p.name for p in (wiki_dir / "parties").glob("*.md")} == party_pages


def test_index_personas_label_counts_the_pages_actually_written(tmp_path):
    """`- [[persons/personas|Politiķi]] — N profili` must equal N persona pages.

    Regression for the 2026-09-05 docs-vs-code audit § 5: the label used
    `relationship_type='tracked'` (167 live) while both `_build_persons_index`
    and the `wiki_sync()` person loop write a page for every
    `relationship_type != 'inactive'` row (196 live). A link's count must be
    the count of the page it points at, so this asserts against the two
    independent witnesses — the returned `persons` counter AND the files on
    disk — rather than re-running the label's own query.

    The fixture leans on this on purpose: `_create_test_db` inserts both
    politicians with the schema default `relationship_type='neutral'`, so the
    old `tracked`-only denominator rendered `0 profili` next to two written
    pages.
    """
    import re

    from src.wiki import wiki_sync

    db_path = str(tmp_path / "test.db")
    _create_test_db(db_path).close()
    wiki_dir = tmp_path / "wiki"

    result = wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))

    index = (wiki_dir / "index.md").read_text(encoding="utf-8")
    match = re.search(r"\[\[persons/personas\|Politiķi\]\] — (\d+) profili", index)
    assert match, f"personas rinda nav atrasta indeksā:\n{index}"
    labelled = int(match.group(1))

    pages_written = len(_person_stub_files(wiki_dir))
    assert pages_written >= 2, f"saucējs sabrucis — uzrakstītas {pages_written} lapas"
    assert labelled == pages_written, (
        f"indekss sola {labelled} profilus, bet wiki_sync uzrakstīja "
        f"{pages_written} personu lapas"
    )
    assert labelled == result["persons"]


def test_index_footnote_states_the_query_behind_each_politician_count(tmp_path):
    """CLAUDE.md korolārijs (b): skaitlis bez vaicājuma nav pierādījums.

    Divi dažādi politiķu skaitļi vienā lapā ir likumīgi tikai tad, ja lapa
    pati pasaka, ar ko tie atšķiras.
    """
    from src.wiki import wiki_sync

    db_path = str(tmp_path / "test.db")
    _create_test_db(db_path).close()
    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))

    index = (wiki_dir / "index.md").read_text(encoding="utf-8")
    assert "**Saucēji.**" in index
    assert "relationship_type='tracked'" in index
    assert "relationship_type!='inactive'" in index


def test_wiki_sync_exports_briefs_and_dates_person_frontmatter(wiki_tmp_db, tmp_path, monkeypatch):
    """The vault copy of every brief comes from the DB, not from a prompt line.

    Failure this names (2026-10-11 review): `wiki/dailies/` was written by hand
    on a brief-writer prompt instruction and drifted — 170 files for 187
    daily_brief rows, 17 days missing; `wiki/weeklies/` held 5 files for 24
    rows. Also: person `last_active` was text with a time part, so Obsidian
    could not sort it as a date; there was no `relationship_type` to filter
    media/journalist pages out of Bases; and index.md carried a stale
    "Kas mainījās 2026-04-11" banner months later.
    """
    from src.wiki import wiki_sync

    wiki_dir = tmp_path / "wiki"
    wiki_dir.mkdir()
    daily = "# Dienas analīze — 2026-10-09\n\n## Galvenais\n\n- Tests.\n"
    weekly = "# Nedēļas analīze — 2026-09-21 līdz 2026-09-27\n\n## Nedēļas stāsts\n"
    # An older row for the same subject date: the latest id must win, and the
    # collision must be reported, not silently resolved.
    wiki_tmp_db.execute(
        "INSERT INTO context_notes (topic, note_type, content, created_at) "
        "VALUES ('dienas analīze 2026-10-09', 'daily_brief', 'veca versija', '2026-10-09 18:00:00')"
    )
    # created_at is the NEXT day on purpose: the file name must come from the
    # subject date (topic), never from when the row was written.
    wiki_tmp_db.execute(
        "INSERT INTO context_notes (topic, note_type, content, created_at) "
        "VALUES ('dienas analīze 2026-10-09', 'daily_brief', ?, '2026-10-10 00:30:00')",
        (daily,),
    )
    wiki_tmp_db.execute(
        "INSERT INTO context_notes (topic, note_type, content, created_at) "
        "VALUES ('nedēļas analīze 2026-09-21 līdz 2026-09-27', 'weekly_brief', ?, '2026-09-28 20:00:00')",
        (weekly,),
    )
    wiki_tmp_db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms, relationship_type) "
        "VALUES (7, 'Mediju Konts', '[]', 'media')"
    )
    wiki_tmp_db.execute(
        "INSERT INTO claims (opponent_id, topic, stance, confidence, salience, source_url, stated_at, claim_type) "
        "VALUES (7, 'Budžets', 's', 0.8, 0.5, 'https://x.lv/1', '2026-10-09 00:00:00', 'position')"
    )
    wiki_tmp_db.commit()

    result = wiki_sync(wiki_dir=str(wiki_dir))

    assert (wiki_dir / "dailies" / "2026-10-09.md").read_text(encoding="utf-8") == daily
    assert (wiki_dir / "weeklies" / "2026-09-21.md").read_text(encoding="utf-8") == weekly
    assert result["briefs"]["daily_brief"]["rows"] == 2
    assert list(result["briefs"]["daily_brief"]["duplicate_dates"]) == ["2026-10-09"]
    assert result["briefs"]["weekly_brief"]["written"] == 1

    person = (wiki_dir / "persons" / "mediju-konts.md").read_text(encoding="utf-8")
    assert "relationship_type: media\n" in person
    assert "last_active: 2026-10-09\n" in person  # unquoted date, no time part

    assert "Kas mainījās 2026-04-11" not in (wiki_dir / "index.md").read_text(encoding="utf-8")


def test_topic_top_politicians_link_person_pages_inactive_stays_text(tmp_path):
    """Tēmas `top_politicians` → `[[persons/<slug>|Vārds]]` (saites redizains B2).

    Kļūme, ko tas noķer: saraksts bija kails teksts, tāpēc Obsidian grafā tēmas
    lapa nebija savienota ne ar vienu politiķi. `inactive` politiķim persons/
    lapas nav (wiki_sync to apzināti neģenerē) — saite būtu salauzta, tāpēc
    viņš paliek teksts.
    """
    import yaml

    from src.wiki import wiki_sync

    db_path = str(tmp_path / "test.db")
    db = _create_test_db(db_path)
    db.execute(
        "INSERT INTO tracked_politicians (id, name, party, role, relationship_type)"
        " VALUES (3, 'Bijušais Deputāts', 'JV', 'Deputāts', 'inactive')"
    )
    db.execute(
        "INSERT INTO claims (opponent_id, topic, stance, confidence, salience,"
        " stated_at, created_at) VALUES (3, 'Budžets un finanses', 'Iebilst',"
        " 0.8, 0.6, '2026-04-02', datetime('now'))"
    )
    db.commit()
    db.close()

    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))

    text = (wiki_dir / "topics" / "budzets-un-finanses.md").read_text(encoding="utf-8")
    fm = yaml.safe_load(text.split("---")[1])
    tops = fm["top_politicians"]
    assert "[[persons/testa-politike|Testa Politiķe]]" in tops, tops
    assert (wiki_dir / "persons" / "testa-politike.md").exists()
    assert "Bijušais Deputāts" in tops, tops
    assert not (wiki_dir / "persons" / "bijusais-deputats.md").exists()


def test_wiki_frontmatter_counts_only_published_contradictions(tmp_path):
    """wiki/ ir publiskajā spogulī: frontmatter skaits nedrīkst atklāt
    nepublicētus (confirmed=0) vai atsauktus (confirmed=-1) kandidātus."""
    import re
    from src.wiki import wiki_sync
    db_path = str(tmp_path / "test.db")
    db = _create_test_db(db_path)
    # Politiķe 1 (TP), «Budžets un finanses»: DIVAS apstiprinātas pretrunas,
    # viena neapstiprināta, viena atsaukta. Ar vienu apstiprinātu dubultā
    # skaitīšana tēmu indeksā pēc statusa filtra paslēptos (1 × N = N).
    for confirmed in (1, 1, 0, -1):
        db.execute(
            "INSERT INTO contradictions (opponent_id, topic, summary, severity, confirmed, detected_at) "
            "VALUES (1, 'Budžets un finanses', 's', 'minor_shift', ?, '2026-11-13')",
            (confirmed,),
        )
    # Balss līdzās esošajai pozīcijai tajā pašā tēmā: tēmu indeksā 1 + 1.
    db.execute(
        "INSERT INTO claims (opponent_id, topic, stance, confidence, salience, source_url,"
        " stated_at, claim_type, created_at) VALUES (1, 'Budžets un finanses', 'Par',"
        " 1.0, 0.5, 'https://example.invalid/v1', '2026-04-02', 'saeima_vote', datetime('now'))"
    )
    # Politiķis 2 (JV), otra tēma: pozīcija un TIKAI neapstiprināts kandidāts —
    # rindai jāpaliek redzamai ar 0 visos indeksos.
    db.execute(
        "INSERT INTO claims (opponent_id, topic, stance, confidence, salience, stated_at, created_at)"
        " VALUES (2, 'Veselība', 'Atbalsta', 0.8, 0.6, '2026-04-03', datetime('now'))"
    )
    db.execute(
        "INSERT INTO contradictions (opponent_id, topic, summary, severity, confirmed, detected_at) "
        "VALUES (2, 'Veselība', 's', 'minor_shift', 0, '2026-11-13')"
    )
    db.commit()
    db.close()
    wiki_dir = tmp_path / "wiki"
    wiki_sync(db_path=db_path, wiki_dir=str(wiki_dir))
    counts = {
        p.relative_to(wiki_dir).as_posix(): m.group(1)
        for p in wiki_dir.rglob("*.md")
        for m in [re.search(r"^contradictions: (\d+)$", p.read_text(encoding="utf-8"), re.M)]
        if m
    }
    nonzero = {k: v for k, v in counts.items() if v != "0"}
    assert nonzero, "neviena lapa nenes contradictions skaitu — tests neko nepārbauda"
    wrong = {k: v for k, v in nonzero.items() if v != "2"}
    assert not wrong, f"lapas skaita nepublicētas pretrunas: {wrong}"
    assert len(nonzero) == 3, f"gaidītas 3 lapas ar pretrunām, ir {len(nonzero)}"
    for page in ("persons/otrs-tests.md", "parties/jv.md", "topics/veseliba.md"):
        assert counts.get(page) == "0", f"{page}: contradictions={counts.get(page)}, gaidīts 0"

    # --- Četri indeksi: faktiskās tabulu rindas, ne tikai lapu metadati ---
    def row(index_rel, link):
        """Tabulas rindas šūnas pēc lapas saites; `\\|` saitē nav kolonnu robeža."""
        prefix = f"| [[{link}\\|"
        text = (wiki_dir / index_rel).read_text(encoding="utf-8")
        hits = [ln for ln in text.splitlines() if ln.startswith(prefix)]
        assert len(hits) == 1, f"{index_rel}: rinda {link} atrasta {len(hits)} reizes"
        return [c.strip() for c in re.split(r"(?<!\\)\|", hits[0])[1:-1]]

    def check(index_rel, link, col, expected, what):
        got = row(index_rel, link)[col]
        assert got == str(expected), f"{index_rel} {link} {what}: {got}, gaidīts {expected}"

    # personas.md: | Politiķis | Pozīcijas | Pretrunas | Balsojumi | ... |
    check("persons/personas.md", "persons/testa-politike", 2, 2, "pretrunas")
    check("persons/personas.md", "persons/otrs-tests", 2, 0, "pretrunas")
    # partijas.md: | Partija | Biedri | Pozīcijas | Pretrunas | ... |
    check("parties/partijas.md", "parties/tp", 3, 2, "pretrunas")
    check("parties/partijas.md", "parties/jv", 3, 0, "pretrunas")
    # temas.md: | Tēma | Pozīcijas | Balsojumi | Politiķi | Pretrunas | ... |
    check("topics/temas.md", "topics/budzets-un-finanses", 1, 1, "pozīcijas")
    check("topics/temas.md", "topics/budzets-un-finanses", 2, 1, "balsis")
    check("topics/temas.md", "topics/budzets-un-finanses", 4, 2, "pretrunas")
    check("topics/temas.md", "topics/veseliba", 1, 1, "pozīcijas")
    check("topics/temas.md", "topics/veseliba", 2, 0, "balsis")
    check("topics/temas.md", "topics/veseliba", 4, 0, "pretrunas")
    # index.md: kopējais pretrunu skaits «Stāvoklis» rindā
    m = re.search(r"\*\*(\d+)\*\* pretrunas", (wiki_dir / "index.md").read_text(encoding="utf-8"))
    assert m, "index.md: nav atrasts pretrunu skaits"
    assert m.group(1) == "2", f"index.md pretrunas: {m.group(1)}, gaidīts 2"
