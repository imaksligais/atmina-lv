"""Spriedzes filtri dzīvo URL; partija atbilst autoram VAI adresātam (2026-10-18).

Kļūme 1: `data-party` glabāja tikai autora partiju → «AS» filtrs slēpa spriedzes,
kur AS deputāts ir adresāts. Kļūme 2: filtri bija tikai lapas atmiņā → nosūtīta
saite atvēra visu sarakstu. Kļūme 3: nezināma vērtība adresē nedrīkst dot 0 ierakstu.
Kļūme 5 (2026-12-28): lapa rādīja dienu, kad izteikumu ierakstījām, ne kad tas teikts.
Kļūme 4 (2026-10-21): 0 rezultātu rādīja tukšu lapu bez ziņas un skaitītāja.
Kļūme 6 (2027-01-01): partiju tabulas šūna rāda vienu skaitli, bet atver citus ierakstus —
mazā partija pazūd no «Citas», atbalsts ieskaitīts, aizvērtā mēneša rindas paliek neredzamas.
"""
import functools
import re
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

import pytest

from src.db import get_db, init_db
from src.render.tensions import _fetch_tensions, render_tensions
from tests.test_balsojumi_client_render import _env

sync_api = pytest.importorskip("playwright.sync_api")

_SQL = """
INSERT INTO tracked_politicians (id, name, party, role, relationship_type) VALUES
  (1, 'Anna Ābele', 'JV', 'deputāte', 'tracked'),
  (2, 'Bruno Bērziņš', 'AS', 'deputāts', 'tracked'),
  (3, 'Cilda Cīrule', 'ZZS', 'deputāte', 'tracked'),
  (4, 'Dace Dūma', NULL, 'žurnāliste', 'tracked'),
  (5, 'Egils Egle', 'Bezpartejisks', 'ministrs', 'tracked');
INSERT INTO political_tensions (id, source_pid, target_pid, topic, description, tension_type, source_url, created_at) VALUES
  (1, 1, 2, 'Imigrācija', 'Ābele kritizē Bērziņu.', 'uzbrukums', 'https://ex.lv/1', '2026-10-01 10:00:00'),
  (2, 3, 1, 'Budžets un finanses', 'Cīrule atbalsta Ābeli.', 'atbalsts', 'https://ex.lv/2', '2026-10-02 10:00:00'),
  (3, 4, 1, 'Mediji', 'Dūma iebilst Ābelei.', 'spriedze', 'https://ex.lv/3', '2026-08-03 10:00:00'),
  (4, 5, 1, 'Budžets un finanses', 'Egle iebilst Ābelei.', 'spriedze', 'https://ex.lv/4', '2026-08-02 10:00:00');
-- 2. izteikums teikts 28.09. (X laiks ir UTC: 22:30 = 01:30 Latvijā), ierakstīts 02.10.
INSERT INTO documents (id, content, content_hash, platform, source_url, scraped_at, published_at) VALUES
  (1, 'tvīts', 'h1', 'twitter', 'https://ex.lv/2', '2026-10-02 09:00:00', '2026-09-27T22:30:00+00:00');
"""


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def _site(tmp_path):
    out = tmp_path / "site"
    out.mkdir()
    path = str(tmp_path / "t.db")
    init_db(path)
    db = get_db(path)
    db.executescript(_SQL)
    db.commit()
    try:
        render_tensions(_env(), db, out, _fetch_tensions(db))   # īstā render funkcija
    finally:
        db.close()
    shutil.copytree("assets", out / "assets", dirs_exist_ok=True)
    return out


def _visible(page):
    return page.evaluate(
        "[...document.querySelectorAll('.spv-row')].filter(e => e.checkVisibility()).map(e => +e.dataset.id)")


def _serve(out):
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(out)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/spriedzes.html"


def test_spriedzes_filters_round_trip_and_match_either_party(tmp_path):
    out = _site(tmp_path)
    html = (out / "spriedzes.html").read_text(encoding="utf-8")
    # Bez JS skaitītājs nav tukšs: serveris ieraksta sākuma tekstu.
    assert 'id="tensions-count" role="status">4 ieraksti</p>' in html
    assert re.findall(r'<time datetime="([^"]+)"', html) == [
        "2026-10-01", "2026-09-28", "2026-08-03", "2026-08-02"]
    server, base = _serve(out)
    try:
        with sync_api.sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion="reduce")
            page.goto(base + "?party=AS")              # AS ir TIKAI adresāts
            assert _visible(page) == [1]
            page.goto(base + "?party=JV")              # JV ir autors (1) un adresāts (2, 3, 4)
            assert _visible(page) == [1, 2, 3, 4]
            page.goto(base + "?party=" + quote("Partija nav norādīta"))
            assert _visible(page) == [3]
            page.goto(base + "?party=Neesoša&cell=XX>YY")   # nezināma vērtība → ignorē
            assert page.inner_text("#tensions-count") == "4 ieraksti"
            assert _visible(page) == [1]               # atvērts tikai jaunākais mēnesis
            page.goto(base)
            page.click("#type-select .multi-select-trigger")
            page.click("#type-select .multi-select-option[data-value='atbalsts']")
            assert parse_qs(urlparse(page.url).query) == {"type": ["atbalsts"]}
            assert _visible(page) == [2]
            assert page.inner_text("#tensions-count") == "1 no 4"
            # Kļūme 4 (good-css 5. kārta A9): 0 rezultātu → ziņa, ne tukša lapa.
            assert page.is_hidden("#tensions-empty")
            page.goto(base + "?type=atbalsts&person=" + quote("Bruno Bērziņš"))
            assert _visible(page) == []
            assert page.inner_text("#tensions-count") == "0 no 4"
            assert page.is_visible("#tensions-empty")
            browser.close()
    finally:
        server.shutdown()


def test_spriedzes_matrix_cell_opens_exactly_its_records(tmp_path, monkeypatch):
    monkeypatch.setattr("src.render.tensions._AXIS_PARTIES", 1)   # JV paliek, AS nonāk «Citas»
    out = _site(tmp_path)
    server, base = _serve(out)
    try:
        with sync_api.sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion="reduce")
            page.goto(base + "?type=uzbrukums")
            cells = page.locator(".spv-matrix button")
            opened = {}
            for i in range(cells.count()):
                cells.nth(i).click()                   # arī notīra izvēlnes
                opened[cells.nth(i).get_attribute("data-cell")] = _visible(page)
                assert cells.nth(i).inner_text() == str(len(_visible(page)))
            # 2 ir atbalsts: tabulā nav, summā nav.
            assert opened == {"JV>Citas": [1], "Bezp.>JV": [4], "Nav>JV": [3]}
            assert page.inner_text(".spv-matrix tfoot td:last-child") == "3"
            assert parse_qs(urlparse(page.url).query) == {"cell": ["Nav>JV"]}
            page.reload()                              # saite uz šūnu atver to pašu
            assert _visible(page) == [3]
            page.click("#spv-clear")
            assert _visible(page) == [1]
            assert urlparse(page.url).query == ""
            browser.close()
    finally:
        server.shutdown()
