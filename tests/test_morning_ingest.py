"""`scripts/morning_ingest.py` izejas kods ir vienīgais signāls, kas eksistē.

Rīta ingests ir vienīgais rutīnas solis, kas iet bez uzraudzības — neviens
neskatās tā konsolē. Līdz 2026-08-01 `step()` noķēra katru izņēmumu un `main()`
neatgrieza neko, tāpēc pilna piecu soļu kļūme izgāja ar kodu 0 un izdrukāja
„ALL DONE": tieši tā „klusās veiksmes" klase, ko CLAUDE.md sauc par šī projekta
defektu #1. Zaudējums nav atgūstams — `get_pending_politicians(days=1)` nozīmē,
ka tajā dienā neievāktais nekad neatgriežas ekstrakcijas rindā.

Tāpēc katrs tests šeit apgalvo, ka konkrēta kļūmes forma TIEK padota tālāk kā
ne-nulles izejas kods, nevis tikai to, ka labs skrējiens iziet ar nulli.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from src.ingest import ingest_all as _REAL_INGEST_ALL
from src.matcher import LinkResult
from src.social import fetch_all_mentions as _REAL_MENTIONS
from src.social import fetch_all_twitter as _REAL_PROFILES
from src.db import log_action as _REAL_LOG

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "morning_ingest.py"

_spec = importlib.util.spec_from_file_location("morning_ingest", SCRIPT)
morning_ingest = importlib.util.module_from_spec(_spec)
sys.modules["morning_ingest"] = morning_ingest
_spec.loader.exec_module(morning_ingest)


def _boom(*_args, **_kwargs):
    raise RuntimeError("upstream nokrita")


class _FakeCompleted:
    def __init__(self, returncode: int):
        self.returncode = returncode
        self.stdout = "vestnesis izvade"
        self.stderr = ""


@pytest.fixture
def all_steps_ok(monkeypatch):
    """Visi pieci soļi izdodas; testi pēc tam salauž tieši vienu."""

    class _Calls(list):
        """list + a `logged` slot for the summary rows main() would have written."""
        logged: list

    calls = _Calls()

    def _rec(name, result=None):
        def _fn(*_a, **_kw):
            calls.append(name)
            return result
        return _fn

    monkeypatch.setattr("src.ingest.ingest_all", _rec("s1", [{"status": "success"}]), raising=True)
    monkeypatch.setattr("src.social.fetch_all_twitter", _rec("s2", {}), raising=True)
    monkeypatch.setattr("src.social.fetch_all_mentions", _rec("s3", {}), raising=True)
    monkeypatch.setattr(
        "src.matcher.link_politicians_to_documents", _rec("s5", LinkResult()), raising=True
    )

    def _fake_run(*_a, **_kw):
        calls.append("s4")
        return _FakeCompleted(0)

    monkeypatch.setattr(subprocess, "run", _fake_run)

    return calls



@pytest.fixture(autouse=True)
def summary_rows(monkeypatch):
    """main() writes one `morning_ingest` summary row — stub it, ALWAYS.

    `log_action()` takes no db_path here, so it hits the LIVE data/atmina.db.
    main() is a production entry point: a test that calls it for real performs
    every side effect it has. Leaving this unstubbed put 18 rows into the real
    `logs` table on 2026-08-02, and the routine reporter began reading that
    table the same afternoon, so it showed a failed ingest that never happened.

    Autouse rather than part of `all_steps_ok`, because two tests in this file
    drive main() without that fixture — which is exactly how the gap survived
    being noticed once. tests/conftest.py carries the general tripwire.
    """
    rows: list[dict] = []
    monkeypatch.setattr(
        "src.db.log_action",
        lambda action, **kw: rows.append({"action": action, **kw}),
        raising=True,
    )
    return rows


def test_profiles_partial_and_targeted_retry(all_steps_ok, monkeypatch, tmp_path):
    """10.12. Thirty failed timelines and replies looked like thirty quiet profiles."""
    from types import SimpleNamespace
    from src import db, social, x_scraper
    from src.briefs import current_routine_day
    from src.routine import _check_ingest

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "profiles.db"))
    monkeypatch.setattr(db, "log_action", _REAL_LOG)
    monkeypatch.setattr(social, "fetch_all_twitter", _REAL_PROFILES)
    monkeypatch.setattr(social, "append_ingest_entry", lambda **kw: None)
    db.init_db()
    conn = db.get_db()
    for pid, handle in enumerate(("quiet", "down"), 1):
        conn.execute("INSERT INTO tracked_politicians(id,name) VALUES (?,?)", (pid, handle))
        conn.execute("INSERT INTO social_accounts(opponent_id,platform,handle,active) "
                     "VALUES (?,'twitter',?,1)", (pid, handle))
    conn.commit()
    seen = []
    broken = True

    class Pool:
        slot_count = 1

        def get_next_slot(self):
            return 0

        def get_client(self, slot):
            return self

        async def get_user_by_screen_name(self, handle):
            seen.append(handle)
            if broken and handle == "down":
                raise RuntimeError("offline")
            return SimpleNamespace(id=handle, statuses_count=0)

    async def pool():
        return Pool()

    monkeypatch.setattr(x_scraper, "get_pool", pool)
    day = current_routine_day()
    try:
        assert morning_ingest.main([]) == 1, "failed profiles must prevent 5/5"
        result = _check_ingest(conn, day)
        assert result["status"] == "partial" and "1/2" in result["details"]
        seen.clear()
        conn.execute("UPDATE social_accounts SET handle='other' WHERE handle='quiet'")
        conn.commit()
        assert morning_ingest.main(["--retry-x-profiles"]) == 1 and not seen, "active roster changed"
        conn.execute("UPDATE social_accounts SET handle='quiet' WHERE handle='other'")
        conn.commit()
        broken = False
        assert morning_ingest.main(["--retry-x-profiles"]) == 0
        assert len(seen) == 1 and seen[0] == "down", "retry only missed accounts"
        assert all_steps_ok.count("s5") == 2, "relay posts need links after retry"
        assert _check_ingest(conn, day)["status"] == "done"
        assert morning_ingest.main(["--retry-x-profiles"]) == 1, "no pending list"
        assert len(seen) == 1 and all_steps_ok.count("s1") == 1

        # A failed replies call must not discard the timeline or advance past it.
        async def tweets(handle, **kwargs):
            if handle != "down" or kwargs.get("since_id"):
                return []
            return [dict(id="55", source_url="https://x.com/down/status/55",
                         text="Šī ir pietiekami gara ziņa par aktuāliem budžeta priekšlikumiem.")]

        async def replies(handle, **kwargs):
            if broken and handle == "down":
                raise RuntimeError("no replies")
            return []

        stored = []
        monkeypatch.setattr(social, "insert_document", lambda **kw: stored.append(kw))
        monkeypatch.setattr(x_scraper, "fetch_user_tweets", tweets)
        monkeypatch.setattr(x_scraper, "fetch_user_replies", replies)
        broken = True
        assert morning_ingest.main([]) == 1
        assert len(stored) == 1 and conn.execute(
            "SELECT last_post_id FROM social_accounts WHERE handle='down'").fetchone()[0] == "55"
        broken = False
        monkeypatch.setattr("src.matcher.link_politicians_to_documents", _boom)
        assert morning_ingest.main(["--retry-x-profiles"]) == 1
        assert _check_ingest(conn, day)["status"] == "partial"
        assert len(stored) == 1

        # A stale completion cannot erase a newer failed batch.
        first = conn.execute("SELECT MAX(id) FROM logs WHERE action='social_fetch_all'").fetchone()[0]
        monkeypatch.setattr(social, "_store_tweets", _boom)
        conn.execute("UPDATE social_accounts SET last_post_id=NULL")
        conn.commit()
        assert morning_ingest.main([]) == 1
        latest = conn.execute("SELECT id, status FROM logs WHERE action='social_fetch_all' "
                              "ORDER BY id DESC LIMIT 1").fetchone()
        assert latest["id"] > first and latest["status"] == "failure"
        db.log_action("social_fetch_all", details={"retry": True, "base_id": first, "failed_handles": []})
        assert _check_ingest(conn, day)["status"] == "partial"
    finally:
        conn.close()


def test_clean_run_exits_zero(all_steps_ok, capsys, summary_rows):
    assert morning_ingest.main() == 0
    assert all_steps_ok == ["s1", "s2", "s3", "s4", "s5"]
    assert "ALL DONE" in capsys.readouterr().out
    assert [r["action"] for r in summary_rows] == ["morning_ingest"]
    assert summary_rows[0]["status"] == "success"
    assert summary_rows[0]["details"]["failed"] == []


def test_single_failed_step_exits_nonzero(all_steps_ok, monkeypatch):
    """Regresija: līdz 2026-08-01 šis atgrieza None, un `sys.exit(None)` ir 0."""
    monkeypatch.setattr("src.social.fetch_all_twitter", _boom, raising=True)
    assert morning_ingest.main() == 1


def test_every_step_failed_exits_nonzero(monkeypatch):
    monkeypatch.setattr("src.ingest.ingest_all", _boom, raising=True)
    monkeypatch.setattr("src.social.fetch_all_twitter", _boom, raising=True)
    monkeypatch.setattr("src.social.fetch_all_mentions", _boom, raising=True)
    monkeypatch.setattr("src.matcher.link_politicians_to_documents", _boom, raising=True)
    monkeypatch.setattr(subprocess, "run", _boom)
    assert morning_ingest.main() == 1


def test_failed_step_does_not_abort_the_rest(all_steps_ok, monkeypatch):
    """Kļūme 1. solī nedrīkst apēst pārējos četrus — ingests ir daļēji atgūstams."""
    monkeypatch.setattr("src.ingest.ingest_all", _boom, raising=True)
    assert morning_ingest.main() == 1
    assert all_steps_ok == ["s2", "s3", "s4", "s5"]


def test_vestnesis_nonzero_returncode_is_a_failure(all_steps_ok, monkeypatch):
    """Apakšprocess nemet izņēmumu — kļūme atnāk TIKAI kā returncode."""
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: _FakeCompleted(2))
    assert morning_ingest.main() == 1


def test_rss_preflight_failure_is_a_failure(all_steps_ok, monkeypatch, capsys):
    """2026-11-21: embedding modelis nenoslodzējās (os error 1455), `ingest_all()`
    izdrukāja «Preflight check failed» un atgrieza [] — solis rādīja OK, 0 rakstu."""
    import src.ingest

    monkeypatch.setattr("src.ingest.ingest_all", _REAL_INGEST_ALL, raising=True)
    monkeypatch.setattr(
        "src.preflight.preflight_check",
        lambda *_a, **_kw: (False, ["CRITICAL: Embedding model failed to load"]),
        raising=True,
    )
    assert src.ingest.ingest_all is _REAL_INGEST_ALL
    assert morning_ingest.main() == 1
    assert "NEIZDEVĀS: ingest_all (RSS)" in capsys.readouterr().out


@pytest.mark.parametrize("found, errors, strategy, expected", [
    (0, 0, "search", "failure"), (0, 182, "timeline", "failure"),
    (1, 2, "search", "partial"), (1, 0, "timeline", "partial"),
    (1, 0, "search", "success"),
])
def test_mentions_status_reaches_summary_and_wiki(
    all_steps_ok, monkeypatch, summary_rows, tmp_path, found, errors, strategy, expected
):
    """11.12. X kļūme bez izņēmuma deva 5/5, un wiki nebija rindas."""
    from src import db, social

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "mentions.db"))
    db.init_db()
    conn = db.get_db()
    conn.execute("INSERT INTO tracked_politicians(id,name) VALUES (1,'Testa Autors')")
    conn.execute("INSERT INTO social_accounts(opponent_id,platform,handle,active) "
                 "VALUES (1,'twitter','autors',1)")
    conn.commit()
    conn.close()

    async def fetch(handles):
        return [{"text": "Testa ziņa ar pietiekami garu tekstu", "mention_target_ids": [1]}] * found, errors

    wiki = []
    monkeypatch.setattr(social, "fetch_all_mentions", _REAL_MENTIONS)
    monkeypatch.setattr(social, "reset_pool", lambda: None)
    monkeypatch.setattr(social, "fetch_mentions", fetch)
    monkeypatch.setenv("X_MENTIONS_STRATEGY", "search")
    monkeypatch.setattr(social.x_mentions, "last_run_strategy", strategy)
    monkeypatch.setattr(social, "insert_document", lambda **kw: 1)
    monkeypatch.setattr(social, "append_ingest_entry", lambda **kw: wiki.append(kw))
    rc = morning_ingest.main()
    ok = expected == "success"
    assert rc == (0 if ok else 1)
    assert summary_rows[-1]["details"]["steps_ok"] == (5 if ok else 4)
    assert len(wiki) == 1 and wiki[0]["status"] == expected
    assert wiki[0]["documents_added"] == found
    assert "s5" in all_steps_ok


def test_summary_names_the_failed_steps(all_steps_ok, monkeypatch, capsys):
    monkeypatch.setattr("src.social.fetch_all_mentions", _boom, raising=True)
    morning_ingest.main()
    out = capsys.readouterr().out
    assert "4/5" in out, "kopsavilkumam jānosauc, cik soļu izdevās"
    assert "fetch_all_mentions" in out, "kopsavilkumam jānosauc kritušo soli"
    assert "ALL DONE" not in out, "ALL DONE pēc kļūmes ir tieši tā viltus zaļā gaisma"


def test_failure_is_written_to_the_log_not_only_printed(all_steps_ok, monkeypatch,
                                                        summary_rows):
    """Apstāšanās pa vidu līdz šim neatstāja NEKĀDU pēdu — ne veiksmes, ne kļūmes
    rindu —, tāpēc diena lasījās kā „šodien pieminējumu nebija" (07-22, 07-28,
    07-31). Izejas kodu neviens nesaglabā; šī rinda ir vienīgais, kas paliek."""
    monkeypatch.setattr("src.social.fetch_all_mentions", _boom, raising=True)
    morning_ingest.main()
    assert len(summary_rows) == 1, summary_rows
    row = summary_rows[0]
    assert row["status"] == "error"
    assert row["details"]["failed"] == ["fetch_all_mentions"]
    assert row["details"]["steps_ok"] == 4


def test_entrypoint_propagates_the_exit_code():
    """`main()` atgriež kodu tikai tad, ja `__main__` to tiešām padod tālāk."""
    src = SCRIPT.read_text(encoding="utf-8")
    assert "sys.exit(main(sys.argv[1:]))" in src, (
        "bez sys.exit(main(...)) izejas kods paliek 0 neatkarīgi no tā, ko main() atgriež"
    )


@pytest.mark.parametrize("argv, code", [(["--help"], 0), (["--bogus"], 2)])
def test_arguments_are_parsed_before_any_step(all_steps_ok, summary_rows, argv, code):
    """22.10. un 31.10. `morning_ingest.py --help` palaida ĪSTU ielādi — skriptam
    nebija argparse, arguments tika ignorēts. Palīdzība un nezināms arguments
    nedrīkst sasniegt nevienu soli un neko neierakstīt žurnālā."""
    with pytest.raises(SystemExit) as exc:
        morning_ingest.main(argv)
    assert exc.value.code == code
    assert all_steps_ok == []
    assert summary_rows == []
