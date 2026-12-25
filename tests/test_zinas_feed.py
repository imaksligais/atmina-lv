"""Ziņu plūsma: HTML failā ir tikai jaunākā porcija, pārējo zīmē znv1.js.

2026-12-24: visas 8 688 kartītes HTML failā bija 16 MB un 115 659 DOM mezgli.
Risks, ko sargā šis fails: filtrs klusi meklē tikai pirmajā porcijā, skaitītājs
sola vairāk vai mazāk, nekā redzams, un JS kartīte atšķiras no servera kartītes.
"""
import functools
import re
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from src.db import get_db, init_db
from src.render import news as news_mod
from src.saeima.schema import init_saeima_tables
from tests.test_balsojumi_client_render import _env

sync_api = pytest.importorskip("playwright.sync_api")

PAGE = 3
N = 8            # Nr. 8 jaunākais; Bruno Bērziņš tikai Nr. 1 un 2 (ārpus porcijas)


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def _seed(path):
    init_db(path)
    init_saeima_tables(path)
    db = get_db(path)
    db.executescript("""
        INSERT INTO tracked_politicians (id, name, party, relationship_type) VALUES
          (1, 'Anna Ābele', 'Jaunā Vienotība', 'tracked'),
          (2, 'Bruno Bērziņš', 'Nacionālā apvienība', 'tracked'),
          (3, 'Juris Žurnālists', NULL, 'journalist');
    """)
    # Jaunākajā rakstā 6 papildu personas: «+N vēl», komentētājs, tēmas, ekranēšana.
    for pid in range(11, 17):
        db.execute("INSERT INTO tracked_politicians (id, name, party, relationship_type)"
                   " VALUES (?, ?, 'Jaunā Vienotība', 'tracked')", (pid, f"Persona Nr{pid}"))
    for i in range(1, N + 1):
        title = 'Ziņa <b>"A" & B</b>' if i == N else f"Ziņa Nr. {i}"
        db.execute("INSERT INTO documents (id, content, content_hash, platform, source_domain,"
                   " source_url, scraped_at, published_at, title, word_count, language)"
                   " VALUES (?, 's', ?, 'web', 'lsm.lv', ?, ?, ?, ?, 100, 'lv')",
                   (i, f"h{i}", f"https://lsm.lv/{i}?a=1&b=2", f"2026-10-{i:02d}",
                    f"2026-10-{i:02d}", title))
        db.execute("INSERT INTO document_politicians (document_id, politician_id, role)"
                   " VALUES (?, ?, 'subject')", (i, 2 if i <= 2 else 1))
    for pid in (3, *range(11, 17)):
        db.execute("INSERT INTO document_politicians (document_id, politician_id, role)"
                   " VALUES (?, ?, 'mentioned')", (N, pid))
    db.execute("INSERT INTO claims (opponent_id, document_id, topic, stance, source_url,"
               " stated_at, claim_type) VALUES (1, ?, 'Izglītība', 'Pozīcija.',"
               " 'https://lsm.lv/8', '2026-10-08', 'position')", (N,))
    db.commit()
    return db


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    root = tmp_path_factory.mktemp("zinas_feed")
    out = root / "site"
    out.mkdir()
    db = _seed(str(root / "z.db"))
    try:
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(news_mod, "FIRST_PAGE", PAGE)
            news_mod.render_news(_env(), db, out)
    finally:
        db.close()
    shutil.copytree("assets", out / "assets", dirs_exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(out)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/zinas.html"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch(channel="chrome")
        except Exception as exc:  # pragma: no cover — nav instalēta pārlūka
            pytest.skip(f"Chrome nav pieejams: {exc}")
        yield b
        b.close()


def _state(page):
    return page.evaluate("""() => ({
      count: document.getElementById('news-count').textContent.replace(/\\u00a0/g, ' '),
      titles: [...document.querySelectorAll('#news-list:not([hidden]) .news-title')]
                .map(e => e.firstChild.textContent),
      more: !document.getElementById('news-more').hidden})""")


def _wait_count(page, text):
    page.wait_for_function(
        "t => document.getElementById('news-count').textContent === t", arg=text, timeout=8000)


def _pick(page, root, value):
    page.click(f"#{root} .multi-select-trigger")
    page.click(f'#{root} .multi-select-option[data-value="{value}"]')
    page.keyboard.press("Escape")


def test_filter_reaches_articles_outside_first_page(base, browser):
    """Persona, kuras raksti nav pirmajā porcijā, ir atrodama; notīrot filtru,
    pirmā JS kartīte ir tieši tāda pati kā servera kartīte."""
    page = browser.new_page()
    page.goto(base)
    s = _state(page)
    assert s["count"] == f"Rāda {PAGE} no {N} publikācijām."
    assert len(s["titles"]) == PAGE and s["more"], s
    card = "() => document.querySelector('.news-card').outerHTML"
    server_card = page.evaluate(card)

    _pick(page, "mentioned-person-select", "Bruno Bērziņš")
    _wait_count(page, "Rāda 2 no 2 atrastajām publikācijām.")
    s = _state(page)
    assert s["titles"] == ["Ziņa Nr. 2", "Ziņa Nr. 1"] and not s["more"], s

    _pick(page, "mentioned-person-select", "Bruno Bērziņš")
    _wait_count(page, f"Rāda {PAGE} no {N} publikācijām.")
    squash = functools.partial(re.sub, r">\s+|\s+<", lambda m: m[0].strip())
    client_card = page.evaluate(card)
    page.close()
    assert "vēl" in server_card and "Komentētājs" in server_card and "topic-tag" in server_card
    assert squash(server_card) == squash(client_card)


def test_more_button_walks_whole_feed(base, browser):
    """«Rādīt vairāk» izrāda visus rakstus pa reizei, bez dublikātiem, un pazūd."""
    page = browser.new_page()
    page.goto(base)
    for shown in (6, 8):
        page.click("#news-more")
        _wait_count(page, f"Rāda {shown} no {N} publikācijām.")
    s = _state(page)
    page.close()
    assert s["titles"][1:] == [f"Ziņa Nr. {i}" for i in range(N - 1, 0, -1)]
    assert not s["more"]


def test_failed_load_says_so_and_retries(base, browser):
    """Ja dati neielādējas, zem filtra nepaliek nefiltrētas kartītes, un lasītājs
    var mēģināt vēlreiz."""
    page = browser.new_page()
    page.route("**/data/zinas.json*", lambda r: r.abort())
    page.goto(base + "?persona=Bruno%20B%C4%93rzi%C5%86%C5%A1")
    _wait_count(page, "Nevar ielādēt publikācijas.")
    assert _state(page)["titles"] == []
    page.unroute("**/data/zinas.json*")
    page.get_by_role("button", name="Mēģināt vēlreiz").click()
    _wait_count(page, "Rāda 2 no 2 atrastajām publikācijām.")
    page.close()
