"""Tests for src/social.py — focused on _store_tweets role assignment.

2026-04-23 fix: _store_tweets previously hardcoded role='subject' for every
tweet it stored. twikit surfaces retweets, quote-tweets, and reply-thread
context via a politician's timeline endpoint — those tweets are authored by
OTHER handles, so tagging them 'subject' polluted the extractor queue with
non-speaker documents. See wiki/CHANGELOG 2026-04-23 for incident context.

Pattern note: we use _redirected_get_db (mirrors tests/test_audit_junction_roles.py)
so that insert_document's frozen db_path=DB_PATH default is transparently
redirected at call time. Monkeypatching DB_PATH alone doesn't work because
default parameter values are bound at function-definition time.
"""

import sqlite3

import pytest

import src.db as db_mod
# Imported here, not inside the fixture: a module first imported AFTER
# src.db.get_db is patched binds the stub for the rest of the run
# (tests/conftest.py § 5).
import src.matcher as matcher_mod
import src.social as social_mod


@pytest.fixture
def tmp_social_db(tmp_path, monkeypatch):
    """Isolated DB per test. Redirects get_db in src.db so
    insert_document (frozen DB_PATH default) routes to the tmp file."""
    db_path = str(tmp_path / "atmina_test.db")
    db_mod.init_db(db_path)

    orig_get_db = db_mod.get_db

    def _redirected_get_db(db_path_arg: str = db_path) -> sqlite3.Connection:
        return orig_get_db(db_path)

    monkeypatch.setattr(db_mod, "get_db", _redirected_get_db)
    monkeypatch.setattr(db_mod, "DB_PATH", db_path)

    # src.matcher also imports get_db by name — the first-party mention scan
    # (2026-08-18) calls match_politicians(), which loads name forms from the DB.
    monkeypatch.setattr(matcher_mod, "get_db", _redirected_get_db)
    matcher_mod._clear_politician_cache()

    # Seed tracked politicians with registered twitter handles.
    #   id=1 Testa Politiķis — first_party fetch account (the classic case).
    #   id=2 Otrs Politiķis — first_party; author of tweets that surface via
    #        id=1's feed (cross-feed author subject junction, 2026-07-24 fix).
    #   id=3 LTV Ziņas — relay organization account; its own handle must never
    #        get a 'subject' junction (relay defers to text-scan mentions).
    conn = orig_get_db(db_path)
    conn.execute(
        "INSERT INTO tracked_politicians (id, name, relationship_type) "
        "VALUES (1, 'Testa Politiķis', 'tracked')"
    )
    conn.execute(
        "INSERT INTO tracked_politicians (id, name, relationship_type) "
        "VALUES (2, 'Otrs Politiķis', 'tracked')"
    )
    conn.execute(
        "INSERT INTO tracked_politicians (id, name, relationship_type) "
        "VALUES (3, 'LTV Ziņas', 'organization')"
    )
    conn.execute(
        "INSERT INTO social_accounts (opponent_id, platform, handle, active, feed_type) "
        "VALUES (1, 'twitter', 'TestaPolitikis', 1, 'first_party')"
    )
    conn.execute(
        "INSERT INTO social_accounts (opponent_id, platform, handle, active, feed_type) "
        "VALUES (2, 'twitter', 'OtrsPolitikis', 1, 'first_party')"
    )
    conn.execute(
        "INSERT INTO social_accounts (opponent_id, platform, handle, active, feed_type) "
        "VALUES (3, 'twitter', 'LTVZinas', 1, 'relay')"
    )
    #   id=4 Andris Ozoliņš — tracked politician with EXPLICIT name_forms. He
    #        owns no social_accounts row: he exists only to be named in someone
    #        else's tweet text, which is exactly the first-party mention case.
    conn.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms, relationship_type) "
        "VALUES (4, 'Andris Ozoliņš', ?, 'tracked')",
        ('["Andris Ozoliņš", "Ozoliņš", "Ozoliņu", "Ozoliņam"]',),
    )
    conn.commit()
    matcher_mod._clear_politician_cache()
    yield conn
    matcher_mod._clear_politician_cache()
    conn.close()


def _junctions(conn, doc_id: int) -> set[tuple[int, str]]:
    """Return {(politician_id, role)} for a document."""
    rows = conn.execute(
        "SELECT politician_id, role FROM document_politicians WHERE document_id = ?",
        (doc_id,),
    ).fetchall()
    return {(r[0], r[1]) for r in rows}


def test_store_tweets_assigns_subject_when_author_matches(tmp_social_db):
    """Tweet whose source_url author is the politician's registered handle → role='subject'."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Šodien parlamentā runāju par budžeta grozījumiem — atbalsta veselības sektoram. " * 2,
        "source_url": "https://x.com/TestaPolitikis/status/1234567890",
        "created_at": "2026-04-23T10:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)

    role = tmp_social_db.execute(
        "SELECT role FROM document_politicians WHERE politician_id = 1"
    ).fetchone()
    assert role is not None, "expected a document_politicians row to be created"
    assert role[0] == "subject"


def test_store_tweets_non_author_tweet_links_owner_only_when_named(tmp_social_db):
    """A tweet by another handle that X surfaced in the owner's timeline
    (reply / context) links the fetch owner ONLY if the text names him — by
    @handle or a name form — and then as 'mentioned', never 'subject'
    (2026-04-23 fix). Without a name the owner gets no link (audit D5,
    operator decision 2026-10-14: ~288 such docs inflated one profile's
    «pieminēts» counter). The owner-authored case is
    test_store_tweets_assigns_subject_when_author_matches."""
    from src.social import _store_tweets
    _store_tweets([
        {"text": "Rīgas domes priekšsēdētājs ziņo par jauno iepirkumu — pilsētas budžets palielinās.",
         "source_url": "https://x.com/OtherAuthor/status/9999999999",
         "created_at": "2026-04-23T11:00:00+00:00", "lang": "lv"},
        {"text": "@testapolitikis Rīgas domes iepirkums nav caurskatāms — kāpēc komisija klusē?",
         "source_url": "https://x.com/OtherAuthor/status/9999999998",
         "created_at": "2026-04-23T11:05:00+00:00", "lang": "lv"},
    ], opponent_id=1)

    by_url = dict(tmp_social_db.execute("SELECT source_url, id FROM documents").fetchall())
    assert _junctions(tmp_social_db, by_url["https://x.com/OtherAuthor/status/9999999999"]) == set()
    assert _junctions(tmp_social_db, by_url["https://x.com/OtherAuthor/status/9999999998"]) == {
        (1, "mentioned"),
    }

    # Same rule on the duplicate path: the doc already exists (stored
    # junction-free via the relay feed), so no text scan runs — the owner's
    # link can only arrive through the merge of politician_links.
    dup = {"text": "@TestaPolitikis kāpēc Saeimas komisija neizskata nodokļu reformas grozījumus?",
           "source_url": "https://x.com/OtherAuthor/status/9999999997",
           "created_at": "2026-04-23T11:10:00+00:00", "lang": "lv"}
    _store_tweets([dup], opponent_id=3)
    _store_tweets([dup], opponent_id=1)
    dup_id = tmp_social_db.execute(
        "SELECT id FROM documents WHERE source_url = ?", (dup["source_url"],)).fetchone()[0]
    assert _junctions(tmp_social_db, dup_id) == {(1, "mentioned")}


def test_store_tweets_assigns_mentioned_when_source_url_missing(tmp_social_db):
    """Defensive: missing or malformed source_url falls back to 'mentioned'.
    Safer than 'subject' because we cannot verify authorship.
    """
    from src.social import _store_tweets
    tweets = [{
        "text": "Kaut kāda saruna par politiku — pietiekami gara, lai nepaliktu zem 50 rakstzīmju sliekšņa.",
        "source_url": None,
        "created_at": "2026-04-23T12:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)

    role = tmp_social_db.execute(
        "SELECT role FROM document_politicians WHERE politician_id = 1"
    ).fetchone()
    # Missing source_url means we cannot prove authorship — default to 'mentioned'.
    # The doc may alternatively be skipped entirely if insert_document rejects
    # NULL source_url — either is acceptable; the critical invariant is
    # "NOT tagged subject without author proof".
    if role is not None:
        assert role[0] == "mentioned"


# --- 2026-07-24: cross-feed author resolution + dedup junction merge ---


def test_store_tweets_cross_feed_author_gets_subject(tmp_social_db):
    """A tweet authored by OtrsPolitikis (id=2) surfaced via TestaPolitikis's
    (id=1) first_party feed → the real author gets a 'subject' junction
    (resolved against ALL twitter accounts). The text does not name the fetch
    owner, so he gets no link (audit D5, 2026-10-14)."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Es aicinu valdību pārskatīt nodokļu politiku — mazie uzņēmumi cieš no birokrātijas.",
        "source_url": "https://x.com/OtrsPolitikis/status/1111111111",
        "created_at": "2026-07-24T10:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    assert _junctions(tmp_social_db, doc_id) == {(2, "subject")}


def test_store_tweets_dedup_merges_missing_subject_junction(tmp_social_db):
    """Store the author's own tweet first via opponent 2 (→ (2,'subject')),
    then the SAME text+url arrives via opponent 1's feed. content_hash dedup
    must not create a second row. Since audit D5 (2026-10-14) the second feed
    adds nothing — the text does not name opponent 1 — so the junction MERGE
    itself is proven by test_second_retweeter_of_same_tweet_joins_as_mentioned."""
    from src.social import _store_tweets
    text = "Es aicinu valdību pārskatīt nodokļu politiku — mazie uzņēmumi cieš no birokrātijas."
    url = "https://x.com/OtrsPolitikis/status/2222222222"

    # First: author's own timeline (opponent 2).
    _store_tweets([{
        "text": text, "source_url": url,
        "created_at": "2026-07-24T10:00:00+00:00", "lang": "lv",
    }], opponent_id=2)

    doc_ids = [r[0] for r in tmp_social_db.execute("SELECT id FROM documents").fetchall()]
    assert len(doc_ids) == 1
    assert _junctions(tmp_social_db, doc_ids[0]) == {(2, "subject")}

    # Second: same tweet surfaced via opponent 1's feed (reply context).
    _store_tweets([{
        "text": text, "source_url": url,
        "created_at": "2026-07-24T10:00:00+00:00", "lang": "lv",
    }], opponent_id=1)

    doc_ids2 = [r[0] for r in tmp_social_db.execute("SELECT id FROM documents").fetchall()]
    assert len(doc_ids2) == 1, "content_hash dedup must not create a second row"
    assert _junctions(tmp_social_db, doc_ids2[0]) == {(2, "subject")}


def test_store_tweets_dedup_different_url_does_not_merge(tmp_social_db):
    """Copypasta gate: identical text under a DIFFERENT source_url must NOT
    merge junctions onto the first doc. Since 2026-11-10 the second tweet is
    its own document (URL-salted content_hash) — it used to be silently
    dropped — and the first doc's junctions stay untouched."""
    from src.social import _store_tweets
    text = "Kopēts identisks teksts par politiku, kas ir pietiekami garš, lai to saglabātu kā dokumentu."

    _store_tweets([{
        "text": text, "source_url": "https://x.com/OtrsPolitikis/status/3333333333",
        "created_at": "2026-07-24T10:00:00+00:00", "lang": "lv",
    }], opponent_id=2)

    doc_ids = [r[0] for r in tmp_social_db.execute("SELECT id FROM documents").fetchall()]
    assert len(doc_ids) == 1
    before = _junctions(tmp_social_db, doc_ids[0])
    assert before == {(2, "subject")}

    # Same text, DIFFERENT url, via opponent 1's feed.
    _store_tweets([{
        "text": text, "source_url": "https://x.com/TestaPolitikis/status/4444444444",
        "created_at": "2026-07-24T10:00:00+00:00", "lang": "lv",
    }], opponent_id=1)

    doc_ids2 = [r[0] for r in tmp_social_db.execute("SELECT id FROM documents ORDER BY id").fetchall()]
    assert len(doc_ids2) == 2, "a different tweet is a separate document"
    assert _junctions(tmp_social_db, doc_ids2[0]) == before, "different-url must not merge"
    assert _junctions(tmp_social_db, doc_ids2[1]) == {(1, "subject")}


def test_store_tweets_renamed_account_same_status_stays_one_document(tmp_social_db):
    """Fails if a tweet re-read after its author renamed the account becomes a
    second document — 28.11. @GirtsJaunzems13 → @GirtsJaunzemsLV: status
    2124251957049078180 was stored again as doc 170875 (= 164776), because the
    copypasta gate saw a different author. Same status ID = same post; the
    stored URL stays, because claims key on it (Data Contract #3)."""
    from src.social import _store_tweets
    text = "Cerams, ka šis pavērs vēl plašākas iespējas Latvijas eksportam un uzņēmējiem."
    tweet = {"text": text, "source_url": "https://x.com/OtrsPolitikis/status/7777777777",
             "created_at": "2026-11-21T21:21:47+00:00", "lang": "lv"}
    _store_tweets([tweet], opponent_id=2)
    tmp_social_db.execute("UPDATE social_accounts SET handle = 'OtrsPolitikisLV' WHERE opponent_id = 2")
    tmp_social_db.commit()
    _store_tweets([{**tweet, "source_url": "https://x.com/OtrsPolitikisLV/status/7777777777"}],
                  opponent_id=2)

    rows = tmp_social_db.execute("SELECT id, source_url FROM documents").fetchall()
    assert len(rows) == 1, "same status ID under a renamed handle is the same post"
    assert rows[0][1] == "https://x.com/OtrsPolitikis/status/7777777777"
    assert _junctions(tmp_social_db, rows[0][0]) == {(2, "subject")}


def test_store_tweets_relay_feed_cross_author_subject(tmp_social_db):
    """Relay fetch (opponent 3 = LTV Ziņas): a tweet authored by OtrsPolitikis
    surfaces via the relay feed. No link for the relay org itself, but the real
    first_party author still gets a 'subject' junction."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Es aicinu valdību pārskatīt nodokļu politiku — mazie uzņēmumi cieš no birokrātijas.",
        "source_url": "https://x.com/OtrsPolitikis/status/5555555555",
        "created_at": "2026-07-24T10:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=3)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    assert _junctions(tmp_social_db, doc_id) == {(2, "subject")}


def test_store_tweets_relay_owned_author_no_subject(tmp_social_db):
    """Author handle owned by a RELAY account (LTVZinas) surfaced via opponent
    1's first_party feed → the relay org never gets a 'subject' junction this
    way (relay convention defers to text scan); opponent 1 is not named, so no
    link at all (audit D5)."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Raidījumā šovakar diskutēsim par nodokļu reformu un tās ietekmi uz mājsaimniecībām.",
        "source_url": "https://x.com/LTVZinas/status/6666666666",
        "created_at": "2026-07-24T10:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    assert _junctions(tmp_social_db, doc_id) == set()


# --- 2026-08-18: first-party mention scan (BACKLOG § Matcher junction gap) ---
#
# Before this, a first_party tweet got its author junction inside _store_tweets
# and was then INVISIBLE to link_politicians_to_documents forever: that
# function's default branch selects only documents with NO junction rows at
# all (src/matcher.py, LEFT JOIN ... WHERE dp.document_id IS NULL). So another
# tracked politician named in the author's own text was never linked. Measured
# minimal pair: doc 80165 (Liepnieka own tweet) missed Rasima; doc 80150 (same
# text via the relay path) linked both.


def test_first_party_subject_doc_links_named_politician_as_mentioned(tmp_social_db):
    """The author keeps 'subject'; a DIFFERENT tracked politician named in the
    text gets 'mentioned' from the new scan."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Šodien komisijā runāju par budžetu, un Andris Ozoliņš atkal iebilda pret grozījumiem.",
        "source_url": "https://x.com/TestaPolitikis/status/7777777777",
        "created_at": "2026-08-18T10:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    assert _junctions(tmp_social_db, doc_id) == {(1, "subject"), (4, "mentioned")}


def test_first_party_mention_scan_never_assigns_subject(tmp_social_db):
    """Hard invariant: this path may only ever write role='mentioned'.

    The text names ONLY politician 4, so match_politicians() itself hands back
    role='subject' for him (first/highest-count match). The scan must discard
    that role, not pass it through — otherwise the extractor queue would treat
    a mentioned person as a speaker.
    """
    from src.matcher import match_politicians
    from src.social import _store_tweets
    text = "Ozoliņam vajadzētu paskaidrot, kāpēc viņš mainīja nostāju par nodokļu reformu."

    assert match_politicians(text) == [(4, "subject")], (
        "precondition: the matcher's own role for this text is 'subject'"
    )

    _store_tweets([{
        "text": text,
        "source_url": "https://x.com/TestaPolitikis/status/8888888888",
        "created_at": "2026-08-18T11:00:00+00:00",
        "lang": "lv",
    }], opponent_id=1)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    subjects = {pid for pid, role in _junctions(tmp_social_db, doc_id) if role == "subject"}
    assert subjects == {1}, f"only the author may be 'subject', got {subjects}"
    assert (4, "mentioned") in _junctions(tmp_social_db, doc_id)


def test_first_party_mention_scan_does_not_duplicate_author(tmp_social_db):
    """The author names HIMSELF in the text (third-person, quote of his own
    handle/name). document_politicians' PK is (document_id, politician_id,
    role), so a naive scan would add a SECOND row (1,'mentioned') beside
    (1,'subject') — the author must be excluded from the scan."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Testa Politiķis šodien iesniedza priekšlikumu par veselības budžeta palielināšanu.",
        "source_url": "https://x.com/TestaPolitikis/status/9999999991",
        "created_at": "2026-08-18T12:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    assert _junctions(tmp_social_db, doc_id) == {(1, "subject")}


def test_first_party_mention_scan_does_not_demote_cross_feed_author(tmp_social_db):
    """A tweet authored by politician 2 surfacing via politician 1's feed and
    naming politician 4: author 2 stays 'subject', 4 is added as 'mentioned'
    — no duplicate role rows; unnamed fetch owner 1 gets none (audit D5)."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Es aicinu valdību pārskatīt nodokļus, un Andris Ozoliņš to pašu prasīja komisijā.",
        "source_url": "https://x.com/OtrsPolitikis/status/9999999992",
        "created_at": "2026-08-18T13:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    assert _junctions(tmp_social_db, doc_id) == {(2, "subject"), (4, "mentioned")}


def test_relay_feed_still_defers_to_link_politicians(tmp_social_db):
    """Scope lock: the new scan runs for first_party fetches only. A relay
    fetch keeps its existing contract — no scan here, mentions are assigned
    later by link_politicians_to_documents (the RSS-shaped path)."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Raidījumā šovakar par nodokļu reformu diskutēs deputāts Andris Ozoliņš un eksperti.",
        "source_url": "https://x.com/LTVZinas/status/9999999993",
        "created_at": "2026-08-18T14:00:00+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=3)

    doc_id = tmp_social_db.execute("SELECT id FROM documents").fetchone()[0]
    assert _junctions(tmp_social_db, doc_id) == set(), (
        "relay path must leave the document unlinked for the later text scan"
    )


# 2026-09-19 — projekta paša konts (@AtminaLV) nav politiķa dokuments.
# Astoņi @AtminaLV tvīti (05-14…09-18) ienāca kā platform='twitter' caur
# izsekoto politiķu plūsmām (atbilde / citāts / pavediens, kas tago
# politiķus), teksta skenējums tiem uzlika 'mentioned' saites, un doc 110938
# (09-18 pavediena 1/6) nonāca junction-atgūšanas kandidātos — pašcitēšanas
# cilpa: projekta pārskats sāktu ražot «pozīcijas» par sevi (backlog/dati-db.md
# § 2026-09-18 (f)). Abi rakstīšanas ceļi to tagad izmet pēc URL autora.

def test_store_tweets_drops_project_account_tweets(tmp_social_db):
    """A tweet whose URL author is the project's own X account is never stored
    as a document, whatever feed surfaced it and whoever it names."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Dienas pārskats — 17. jūnijs. Andris Ozoliņš un Testa Politiķis Saeimā balso par nodokļiem.",
        "source_url": "https://x.com/AtminaLV/status/2067470323700605194",
        "created_at": "2026-06-18T04:51:51+00:00",
        "lang": "lv",
    }]
    stored = _store_tweets(tweets, opponent_id=1)

    assert stored == []
    assert tmp_social_db.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0
    assert tmp_social_db.execute("SELECT COUNT(*) FROM document_politicians").fetchone()[0] == 0


def test_store_tweets_project_handle_match_is_case_insensitive(tmp_social_db):
    """X URLs carry the handle in whatever case the author typed; the guard
    compares lowercase (extract_twitter_author_handle already lowercases)."""
    from src.social import _store_tweets
    tweets = [{
        "text": "Sestdien, 5. septembrī, airBaltic strīds nonāk koalīcijas galdā — Andris Ozoliņš iebilst.",
        "source_url": "https://x.com/atminalv/status/2096472559403290633",
        "created_at": "2026-09-06T05:36:23+00:00",
        "lang": "lv",
    }]
    _store_tweets(tweets, opponent_id=1)
    assert tmp_social_db.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0


def test_link_politicians_skips_project_account_documents(tmp_social_db):
    """The later text scan (link_politicians_to_documents) is the second write
    path: an unlinked project-authored tweet in the window must stay unlinked,
    or the junction deletion of the eight historical rows is undone tomorrow."""
    from src.matcher import link_politicians_to_documents

    doc_id = db_mod.insert_document(
        content="Ceturtdien Saeima Dzelzceļa likuma grozījumus pieņem; Andris Ozoliņš balso par.",
        source_id=None,
        platform="twitter",
        source_url="https://x.com/AtminaLV/status/2100821276159881413",
    )
    assert doc_id is not None
    linked = link_politicians_to_documents(days=2)

    assert doc_id not in linked
    assert _junctions(tmp_social_db, doc_id) == set()


def test_link_politicians_skips_project_account_on_every_platform(tmp_social_db):
    """2026-10-01 dry run: the guard above checked platform='twitter' only, so
    @AtminaLV threads stored as platform='x_mention' (fetch_all_mentions, 09-25
    cleanup deleted their junctions) would be re-linked by a full rescan —
    11 such pairs reappeared. The URL author decides, not the platform."""
    from src.matcher import link_politicians_to_documents

    doc_id = db_mod.insert_document(
        content="Dienas pārskats: Andris Ozoliņš Saeimā balso par nodokļiem.",
        source_id=None,
        platform="x_mention",
        source_url="https://x.com/AtminaLV/status/2103300000000000001",
    )
    assert doc_id is not None
    linked = link_politicians_to_documents(days=2, doc_ids=[doc_id])

    assert doc_id not in linked
    assert _junctions(tmp_social_db, doc_id) == set()


# 2026-10-14 (verdikti C4) — viens tvīts, divi sekoti retvītotāji. RT teksts
# retvītotāju nenes, tāpēc otrais trāpa content_hash dublikātā un līdz šim
# pazuda bez saites. Tagad viņš pievienojas esošajam RT dokam kā 'mentioned'.

def test_second_retweeter_of_same_tweet_joins_as_mentioned(tmp_social_db):
    from src.social import _store_tweets
    text = "RT @kads_cits: Pietiekami garš retvīta teksts par budžetu un nodokļiem, lai to saglabātu."
    _store_tweets([{"text": text, "source_url": "https://x.com/TestaPolitikis/status/5555555555",
                    "created_at": "2026-07-31T06:22:33+00:00", "lang": "lv"}], opponent_id=1)
    _store_tweets([{"text": text, "source_url": "https://x.com/OtrsPolitikis/status/6666666666",
                    "created_at": "2026-07-31T07:00:00+00:00", "lang": "lv"}], opponent_id=2)

    doc_ids = [r[0] for r in tmp_social_db.execute("SELECT id FROM documents").fetchall()]
    assert len(doc_ids) == 1
    assert _junctions(tmp_social_db, doc_ids[0]) == {(1, "subject"), (2, "mentioned")}


def test_fetch_all_twitter_ingest_log_counts_stored_not_fetched(tmp_social_db, monkeypatch):
    """`documents_added` = saglabātie; dublikāts un īss tvīts = `documents_skipped`."""
    long_text = "Pietiekami garš oriģināls tvīts par budžetu, nodokļiem un Saeimas darbu šonedēļ."
    tweets = [
        {"id": "3", "text": long_text, "source_url": "https://x.com/TestaPolitikis/status/3",
         "created_at": "2026-10-14T06:00:00+00:00", "lang": "lv"},
        {"id": "2", "text": long_text, "source_url": "https://x.com/TestaPolitikis/status/2",
         "created_at": "2026-10-14T05:00:00+00:00", "lang": "lv"},
        {"id": "1", "text": "Īss.", "source_url": "https://x.com/TestaPolitikis/status/1",
         "created_at": "2026-10-14T04:00:00+00:00", "lang": "lv"},
    ]

    async def _fake_fetch_all(accounts):
        batch = social_mod._x_scraper.ProfileBatch()
        batch[1] = tweets
        return batch

    entries = []
    monkeypatch.setattr(social_mod, "fetch_all_x_accounts", _fake_fetch_all)
    monkeypatch.setattr(social_mod, "reset_replies_flag", lambda: None)
    monkeypatch.setattr(social_mod, "log_action", lambda *a, **k: None)
    monkeypatch.setattr(social_mod, "append_ingest_entry", lambda **kw: entries.append(kw))

    social_mod.fetch_all_twitter()

    assert entries[0]["documents_added"] == 1
    assert entries[0]["documents_skipped"] == 2


# 2026-10-14 (verdikti C8) — politiķa retvīts no @AtminaLV glabājas zem
# POLITIĶA URL, tāpēc URL sargs to neredz; teksta prefikss «RT @AtminaLV:» gan.

_PROJECT_RT = ("RT @AtminaLV: Dienas pārskats — Andris Ozoliņš un Testa Politiķis Saeimā "
               "balso par nodokļiem.")


def test_store_tweets_drops_politicians_retweet_of_project_account(tmp_social_db):
    from src.social import _store_tweets
    stored = _store_tweets([{
        "text": _PROJECT_RT.replace("RT @AtminaLV", "RT @atminalv"),
        "source_url": "https://x.com/TestaPolitikis/status/2095017389591015538",
        "created_at": "2026-09-02T23:41:30+00:00", "lang": "lv",
    }], opponent_id=1)
    assert stored == []
    assert tmp_social_db.execute("SELECT COUNT(*) FROM document_politicians").fetchone()[0] == 0


def test_link_politicians_skips_retweet_of_project_account(tmp_social_db):
    from src.matcher import link_politicians_to_documents
    doc_id = db_mod.insert_document(
        content=_PROJECT_RT, source_id=None, platform="twitter",
        source_url="https://x.com/TestaPolitikis/status/2096829211084300434",
    )
    assert doc_id is not None
    linked = link_politicians_to_documents(days=2, doc_ids=[doc_id])
    assert doc_id not in linked
    assert _junctions(tmp_social_db, doc_id) == set()


def test_project_retweet_prefix_needs_exact_handle():
    from src.matcher import is_project_account_retweet
    assert is_project_account_retweet("  rt @ATMINALV: teksts")
    assert not is_project_account_retweet("RT @AtminaLVfan: teksts")
    assert not is_project_account_retweet("Komentārs. RT @AtminaLV: teksts")


# 2026-10-14 (verdikti C7) — CVK programmas lapā institūcija ir tēma, ne
# runātājs: «Celsim Nacionālo bruņoto spēku (NBS) spējas» piešķīra pid=204
# 'subject' 5 SV2026 programmām. Organizācija CVK domēnā netiek saistīta;
# cilvēki tajā pašā lapā — tiek.

_CVK_URL = "https://dati.cvk.lv/SV2026/kandidatu-saraksti/progresivie"
_CVK_TEXT = ("Aizsardzība. Celsim Nacionālo bruņoto spēku (NBS) spējas. "
             "Saraksta līderis Andris Ozoliņš.")


def _seed_nbs(conn):
    conn.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms, relationship_type) "
        "VALUES (204, 'Latvijas armija (NBS)', ?, 'organization')",
        ('["NBS", "Nacionālo bruņoto spēku"]',),
    )
    conn.commit()
    matcher_mod._clear_politician_cache()


def test_cvk_page_never_links_organization_on_ingest(tmp_social_db):
    _seed_nbs(tmp_social_db)
    links = matcher_mod.match_politicians(_CVK_TEXT)
    assert 204 in {pid for pid, _ in links}  # the matcher still sees it
    doc_id = db_mod.insert_document(content=_CVK_TEXT, source_id=None, platform="web",
                                    source_url=_CVK_URL, politician_links=links)
    assert {pid for pid, _ in _junctions(tmp_social_db, doc_id)} == {4}


def test_cvk_page_never_links_organization_on_text_scan(tmp_social_db):
    from src.matcher import link_politicians_to_documents
    _seed_nbs(tmp_social_db)
    doc_id = db_mod.insert_document(content=_CVK_TEXT, source_id=None, platform="web",
                                    source_url=_CVK_URL)
    link_politicians_to_documents(days=2, doc_ids=[doc_id])
    assert {pid for pid, _ in _junctions(tmp_social_db, doc_id)} == {4}
    # Same text off the CVK domain keeps the organization.
    other = db_mod.insert_document(content=_CVK_TEXT + " LSM.", source_id=None, platform="web",
                                   source_url="https://lsm.lv/raksts/nbs")
    link_politicians_to_documents(days=2, doc_ids=[other])
    assert 204 in {pid for pid, _ in _junctions(tmp_social_db, other)}


# 2026-10-19 — backlog/avoti.md § «fetch_twitter() vairākiem kontiem vienā
# procesā». twikit Client tur httpx.AsyncClient, kura keep-alive savienojums
# piesaistās PIRMAJAM event loop; asyncio.run to aizver, un nākamā loop
# pieprasījums krīt ar «Event loop is closed». x_scraper šo kļūdu norij
# (`return []`), tāpēc tests mēra datus, ne izņēmumu. Īsts httpx + lokāls
# serveris: httpx.MockTransport nav ligzdas, tātad nav arī piesaistes loop.

def test_fetch_twitter_twice_in_one_process_keeps_fetching(tmp_social_db, tmp_path, monkeypatch):
    import threading
    from datetime import datetime, timezone
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from types import SimpleNamespace

    import httpx

    import src.x_pool as x_pool

    class _Ok(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # keep-alive: savienojums paliek pūlā

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *args):
            pass

    # Daudzpavedienu: mirušās loop keep-alive savienojums paliek atvērts un
    # vienpavediena serveri bloķētu uz visiem laikiem.
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Ok)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/"

    lookups: list[str] = []

    class _FakeTwikitClient:
        """twikit.Client forma: viens httpx.AsyncClient uz klienta mūžu."""

        def __init__(self, language):
            self.http = httpx.AsyncClient()

        def load_cookies(self, path):
            pass

        async def get_user_by_screen_name(self, handle):
            lookups.append(handle)
            await self.http.get(url)
            return SimpleNamespace(id=handle, statuses_count=1)

        async def get_user_tweets(self, user_id, tweet_type, count):
            await self.http.get(url)
            kind = "atbilde" if tweet_type == "Replies" else "tvīts"
            # X ID vienmēr ir skaitlis; konta garums dara to katram kontam savu.
            tid = f"{len(user_id)}{1 if tweet_type == 'Replies' else 2}"
            return [SimpleNamespace(
                id=tid,
                full_text=f"{user_id} {kind}: pietiekami garš teksts par budžetu un Saeimas darbu šonedēļ.",
                text=None,
                retweeted_tweet=None,
                user=SimpleNamespace(screen_name=user_id),
                # After the replies-path floor (x_scraper.REPLIES_DATE_FLOOR).
                created_at_datetime=datetime(2026, 11, 10, tzinfo=timezone.utc),
                lang="lv",
            )]

    (tmp_path / "1.json").write_text("{}")
    monkeypatch.setattr(x_pool, "COOKIES_DIR", tmp_path)
    monkeypatch.setattr(x_pool, "Client", _FakeTwikitClient)
    monkeypatch.setattr(social_mod, "log_action", lambda *a, **k: None)
    x_pool.reset_pool()
    try:
        ids = dict(tmp_social_db.execute(
            "SELECT handle, id FROM social_accounts WHERE platform = 'twitter'"
        ).fetchall())
        first = social_mod.fetch_twitter(ids["TestaPolitikis"])
        second = social_mod.fetch_twitter(ids["OtrsPolitikis"])
    finally:
        x_pool.reset_pool()
        server.shutdown()

    # Katram kontam: savs tvīts + sava atbilde. Bez labojuma pirmajam pazūd
    # atbilde (otrais asyncio.run), otrajam — viss.
    assert len(first) == 2, first
    assert len(second) == 2, second
    # Tvītiem un atbildēm pietiek ar vienu konta uzmeklēšanu.
    assert lookups == ["TestaPolitikis", "OtrsPolitikis"]


def test_mention_fetch_of_stored_retweet_adds_no_second_document(tmp_social_db, monkeypatch):
    """09.12.2026: the mention path re-stored a politician's retweet as a new row.

    X cuts a retweet's own ``full_text`` at 140 chars. The timeline path
    rebuilds the full text (``x_scraper._tweet_text``), the mention path kept
    the cut one, so ``content_hash`` never matched: 76 copies on 09.12., 151 on
    13.11., each back in the extraction queue. Now both paths store one row, and
    a second retweeter whose own timeline was not loaded joins it as
    'mentioned', as on the timeline path (test above)."""
    from types import SimpleNamespace as NS

    from src import x_mentions, x_scraper

    full = ("Ministrs šodien skaidroja budžeta grozījumus un to, kāpēc pašvaldību "
            "aizņēmumu griesti nākamgad paliks iepriekšējā līmenī, lai gan opozīcija "
            "to vērtē kā nepietiekamu atbalstu reģioniem.")
    original = NS(id="9", full_text=full, text=full,
                  user=NS(screen_name="kads_zurnalists", name="Žurnālists"))

    def _rt(tid, handle):
        return NS(id=tid, full_text=f"RT @kads_zurnalists: {full[:117]}…", text=None,
                  retweeted_tweet=original, created_at_datetime=None, lang="lv",
                  user=NS(screen_name=handle, name=handle),
                  reply_count=0, retweet_count=0, favorite_count=0)

    rt1, rt2 = _rt("555", "TestaPolitikis"), _rt("556", "OtrsPolitikis")
    social_mod._store_tweets([x_scraper._normalize_tweet(rt1)], opponent_id=1)

    async def _fetch(handle_to_pid, *a, **k):
        return [x_mentions._normalize_mention(t, handle_to_pid) for t in (rt1, rt2)], 0

    monkeypatch.setattr(social_mod, "fetch_mentions", _fetch)
    monkeypatch.setattr(social_mod, "reset_pool", lambda *a, **k: None)
    monkeypatch.setattr(social_mod, "append_ingest_entry", lambda **kw: None)
    social_mod.fetch_all_mentions()

    rows = tmp_social_db.execute("SELECT id, platform FROM documents").fetchall()
    assert len(rows) == 1, f"viens tvīts, {len(rows)} dokumenti: {[tuple(r) for r in rows]}"
    assert _junctions(tmp_social_db, rows[0][0]) == {(1, "subject"), (2, "mentioned")}
