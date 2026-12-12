"""Ielāde nedrīkst klusi pazaudēt rakstu: ne atmetot, ne pārrakstot ar ievadu.

2026-12-10 atrasts: vārds «konfidenciāli» jebkurā teikumā izmeta visu rakstu
(0 no 25 245 tīmekļa rakstiem DB to satur), un neviens atmetums netika skaitīts.
Otrs: ja raksta lapa brīdi neatveras, RSS ievads pārrakstīja jau glabāto pilno tekstu.
"""
import asyncio

import src.db as db_mod
import src.ingest as ing

URL = "https://www.lsm.lv/raksts/zinas/latvija/budzets.a1/"
FULL = ("Saeimas Budžeta komisija trešdien vienojās par grozījumiem. Sarunas ar partneriem "
        "notika konfidenciāli, un to rezultātus ministrs nosauca pēc sēdes. ") * 6
STAMPED = "KONFIDENCIĀLI. " + "Iekšējs dokuments par sarunām ar ārvalstu partneriem un to gaitu. " * 5


def _run(monkeypatch, tmp_path, items):
    path = str(tmp_path / "t.db")
    db_mod.init_db(path)
    real_get_db, real_insert = db_mod.get_db, db_mod.insert_document
    logged = []

    async def scrape(url, tier, mode):  # noqa: ARG001
        return [dict(i) for i in items]

    monkeypatch.setattr(ing, "get_db", lambda *a: real_get_db(path))
    monkeypatch.setattr(ing, "insert_document", lambda *a, **k: real_insert(*a, **{**k, "db_path": path}))
    monkeypatch.setattr(ing, "scrape_source", scrape)
    monkeypatch.setattr(ing, "match_politicians", lambda t: [])
    monkeypatch.setattr(ing, "_passes_keyword_filter", lambda t: True)
    monkeypatch.setattr(ing, "_detect_language", lambda t: ("lv", 1.0))
    monkeypatch.setattr(ing, "_reset_failures", lambda sid: None)
    monkeypatch.setattr(ing, "log_action", lambda action, **kw: logged.append(kw))
    result = asyncio.run(ing._ingest_source(
        {"url": "https://example.lv/rss", "name": "Testa avots", "tier": 1, "rate_limit_seconds": 0},
        None, False, {}))
    assert result["status"] == "success", result
    con = real_get_db(path)
    docs = {r["source_url"]: r["content"] for r in con.execute("SELECT source_url, content FROM documents")}
    con.close()
    return docs, result, logged[0]["details"]


def test_word_confidential_keeps_article_and_every_rejection_is_counted(monkeypatch, tmp_path):
    docs, result, details = _run(monkeypatch, tmp_path, [
        {"text": FULL, "url": URL},
        {"text": STAMPED, "url": "https://example.lv/zimogs"},
        {"text": "Par īsu.", "url": "https://example.lv/iss"},
    ])
    assert set(docs) == {URL}
    assert result["rejected"] == details["rejected"] == {"Non-public": 1, "Length": 1}
    assert details["rejected_urls"] == ["Non-public: https://example.lv/zimogs"]


def test_failed_article_fetch_does_not_replace_stored_text_with_lede(monkeypatch, tmp_path):
    lede = ("Budžeta komisija vienojās par grozījumiem — īss ievads no RSS, kas pienāk, kad raksta "
            "lapa neatveras, un kam ir vairāk nekā simts zīmju.")
    docs, _, _ = _run(monkeypatch, tmp_path, [
        {"text": FULL, "url": URL},
        {"text": lede, "url": URL, "truncated": True},
        {"text": lede + " Cits raksts.", "url": "https://example.lv/jauns", "truncated": True},
    ])
    assert docs[URL] == FULL, "pilnais teksts pārrakstīts ar ievadu"
    assert "https://example.lv/jauns" in docs, "jauns raksts ar ievadu joprojām jāglabā"


def test_deactivated_source_is_reported_as_failure_not_skipped(monkeypatch, tmp_path, capsys):
    """Trīs neveiksmes izslēdz avotu uz visiem laikiem; agrāk to rādīja viena
    print rinda, un rutīna ziņoja «5/5»."""
    path = str(tmp_path / "t.db")
    db_mod.init_db(path)
    real_get_db = db_mod.get_db
    sources = [{"url": f"https://{n}.lv/rss", "name": n, "tier": 1, "rate_limit_seconds": 0}
               for n in ("dzivs", "izslegts")]
    summaries = []

    async def scrape(url, tier, mode):  # noqa: ARG001
        return []

    monkeypatch.setattr("src.preflight.preflight_check", lambda *a, **k: (True, []))
    monkeypatch.setattr(ing, "init_db", lambda: None)
    monkeypatch.setattr(ing, "get_db", lambda *a: real_get_db(path))
    monkeypatch.setattr(ing, "_load_sources", lambda: sources)
    monkeypatch.setattr(ing, "scrape_source", scrape)
    monkeypatch.setattr(ing, "log_action", lambda *a, **k: None)
    monkeypatch.setattr(ing, "append_ingest_batch_summary", summaries.append)
    con = real_get_db(path)
    con.execute("INSERT INTO sources (url, name, tier, active, consecutive_failures) "
                "VALUES ('https://izslegts.lv/rss', 'izslegts', 1, 0, 3)")
    con.commit()
    con.close()

    results = ing.ingest_all()

    assert {r["source"]: r["status"] for r in results} == {"dzivs": "success", "izslegts": "failure"}
    assert summaries == [results]
    assert "1 failed" in capsys.readouterr().out
