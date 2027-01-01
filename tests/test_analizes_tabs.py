"""Lapa «Analīzes»: saraksti pa grupām un cilne «Tendences» (operators 2026-12-27).

Kļūmes, ko šie testi ķer: telefonā aktīvā cilne paliek ārpus ekrāna; «Atpakaļ» no
raksta atver citu cilni; bez JavaScript saturs nav redzams; raksts bez grupas
pazūd no saraksta; Saeimas stenogramma vai nepilna diena maina tendenci.
"""
from __future__ import annotations

import functools
import threading
from datetime import date, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from src.db import get_db, init_db
from src.render.dashboard import _list_groups
from src.render.trends import fetch_trends

TODAY = date(2026, 12, 27)


def _db(tmp_path):
    path = str(tmp_path / "t.db")
    init_db(path)
    db = get_db(path)
    db.execute("INSERT INTO tracked_politicians (id,name,party,role,relationship_type) VALUES (1,'Anna Ozola','Jaunā Vienotība','ministre','tracked')")
    db.execute("INSERT INTO tracked_politicians (id,name,party,role,relationship_type) VALUES (2,'Jānis Bērzs',NULL,'aktīvists','neutral')")
    db.execute("INSERT INTO documents (id,content,platform,title,content_hash) VALUES (1,'Sēdes vadītāja. Runā.','vestnesis','Latvijas Republikas Saeimas sēde','a')")
    db.execute("INSERT INTO documents (id,content,platform,title,content_hash) VALUES (2,'Ziņa','web','Ziņa','b')")
    return db


def _claims(db, topic, n, day, who=1, doc=2):
    for i in range(n):
        db.execute("INSERT INTO claims (opponent_id,document_id,topic,stance,source_url,stated_at,claim_type) "
                   "VALUES (?,?,?,'x',?,?,'position')", (who, doc, topic, f"https://e.lv/{topic}/{day}/{doc}/{i}", f"{day} 23:30:00"))


def test_trends_compare_full_periods_without_transcripts(tmp_path):
    db = _db(tmp_path)
    first_now, last_before = TODAY - timedelta(days=14), TODAY - timedelta(days=15)
    _claims(db, "Droni", 10, last_before)
    _claims(db, "Vide", 40, last_before)
    _claims(db, "Droni", 25, first_now)
    _claims(db, "Droni", 5, TODAY - timedelta(days=1), who=2)
    _claims(db, "Vide", 20, first_now)
    _claims(db, "Vide", 90, last_before, doc=1)      # stenogramma
    _claims(db, "Vide", 70, TODAY)                   # šodiena vēl nav pilna
    _claims(db, "Vide", 70, TODAY - timedelta(days=29))
    t = fetch_trends(db, TODAY)
    assert (t["now"], t["before"], t["totals"]) == ("13.–26. decembris", "29. novembris–12. decembris", [50, 50])
    assert [(r["topic"], r["count"], r["speakers"], round(r["delta"])) for r in t["up"]] == [("Droni", [10, 30], [1, 2], 40)]
    assert [(r["topic"], round(r["delta"])) for r in t["down"]] == [("Vide", -40)]
    assert [(p["name"], p["count"], p["who"]) for p in t["people"]] == [
        ("Anna Ozola", 45, "Jaunā Vienotība"), ("Jānis Bērzs", 5, "aktīvists")]


def test_article_without_known_group_stays_in_the_list(capsys):
    got = _list_groups([{"slug": "a", "title": "A", "group": "Kļūda", "created": "2026-01-01"},
                        {"slug": "b", "title": "B", "group": "airBaltic", "created": "2026-01-02"}], ("airBaltic",), "synthesis")
    assert [(g["name"], [i["title"] for i in g["items"]]) for g in got] == [("airBaltic", ["B"]), ("Pārējie", ["A"])]
    assert "a: grupa 'Kļūda'" in capsys.readouterr().err


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


VISIBLE = """() => { const b = document.querySelector('.anal-tabs'), a = b.querySelector('.active');
  const r = a.getBoundingClientRect(), s = b.getBoundingClientRect();
  return [a.id, r.left >= s.left - 1 && r.right <= s.right + 1,
          [...document.querySelectorAll('.anal-panel')].filter(p => getComputedStyle(p).display !== 'none').map(p => p.id),
          scrollY]; }"""


def test_tabs_on_phone_deep_links_back_and_without_js(rendered_site):
    sync_api = pytest.importorskip("playwright.sync_api")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(rendered_site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/analizes.html"
    try:
        with sync_api.sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844})
            tabs = ["daily", "sintezes", "tematic", "trends"]
            for tab in tabs:
                page.goto("about:blank")
                page.goto(f"{url}#{tab}")
                assert page.evaluate(VISIBLE) == [f"tab-{tab}", True, [f"anal-{tab}"], 0], tab
            page.goto("about:blank")
            page.goto(url)
            page.click("#tab-sintezes")
            page.goto(url.replace("analizes.html", "about.html"))
            page.go_back()
            assert page.evaluate(VISIBLE)[0] == "tab-sintezes"

            nojs = browser.new_context(java_script_enabled=False).new_page()
            nojs.goto(url)
            for tab in tabs:
                assert nojs.locator(f"#anal-{tab} .anal-h").is_visible(), tab
            assert not nojs.locator(".anal-tabs").is_visible()
            browser.close()
    finally:
        server.shutdown()
