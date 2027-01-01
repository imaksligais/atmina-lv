"""Phase 1C — /likumi.html base-law index page."""
import os
import sqlite3
import tempfile
from pathlib import Path

import pytest

from src.db import init_db, get_db
from src.saeima import init_saeima_tables, init_saeima_bills, load_laws_index
from src.render import generate_public_site
from src.render.laws import _LAW_TOPICS, _fetch_law_index_page, _law_bills
from src.wiki_index import _build_laws_index


@pytest.fixture
def laws_dir() -> Path:
    """Use the real wiki/laws/ — index page reads it directly."""
    return Path("wiki/laws")


@pytest.fixture
def db_with_one_bill(laws_dir):
    """Fresh DB with saeima_bills + 1 row attached to a wiki/laws/ slug."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    db = get_db(path)
    db.execute("""
        INSERT INTO saeima_bills (document_nr, bill_type, title, topic, base_law_slug,
                                  current_stage, current_status, first_seen_at,
                                  last_updated_at)
        VALUES ('1288/Lp14', 'Lp14', 'Grozījums Saeimas vēlēšanu likumā',
                'Tieslietas', 'saeimas-velesanu-likums',
                '1.lasījums', 'procesā', '2026-04-01 10:00:00', '2026-04-15 14:00:00')
    """)
    db.commit()
    yield path
    db.close()
    try:
        os.unlink(path)
    except PermissionError:
        pass


def test_includes_all_wiki_laws(db_with_one_bill, laws_dir):
    db = get_db(db_with_one_bill)
    rows = _fetch_law_index_page(db, laws_dir=laws_dir)
    db.close()
    # load_laws_index expects wiki root (it appends /laws internally)
    assert len(rows) == len(load_laws_index(laws_dir.parent))
    assert all("slug" in r and "title" in r for r in rows)


def test_law_with_attached_bills_has_count(db_with_one_bill, laws_dir):
    db = get_db(db_with_one_bill)
    rows = _fetch_law_index_page(db, laws_dir=laws_dir)
    db.close()
    sv = next(r for r in rows if r["slug"] == "saeimas-velesanu-likums")
    assert sv["bill_count"] == 1
    # wiki saraksts skaita to pašu; agrāk tas lasīja likuma lapas galvenes iekšējo numuru.
    db = get_db(db_with_one_bill)
    assert "[[laws/saeimas-velesanu-likums\\|Saeimas vēlēšanu likums]] | 1 |" in _build_laws_index(laws_dir.parent, db)
    db.close()
    assert sv["topic"] == "Tieslietas"  # derived from saeima_bills.topic


def test_last_activity_is_the_day_in_the_saeima_not_our_record_date(db_with_one_bill, laws_dir):
    """Kļūme (28.12.2026.): 12 no 25 likumiem «pēdējās izmaiņas» bija mūsu ielādes diena."""
    db = get_db(db_with_one_bill)
    for day in ("2026-03-26", "2026-04-09"):  # divi posmi: likumprojekts joprojām ir viens
        db.execute("INSERT INTO saeima_bill_stages (bill_id, stage_name, stage_result, stage_date) "
                   "SELECT id, '1.lasījums', 'Pieņemts', ? FROM saeima_bills", (day,))
    db.commit()
    rows = _fetch_law_index_page(db, laws_dir=laws_dir)
    db.close()
    law = next(r for r in rows if r["bill_count"])
    assert (law["bill_count"], law["last_activity"]) == (1, "2026-04-09")


def test_law_topic_is_the_laws_own_not_the_most_frequent_bill_topic(tmp_path, db_with_one_bill):
    """Kļūme (28.12.2026.): Farmācijas likumam likumi.html rādīja «Lauksaimniecība»."""
    laws = tmp_path / "laws"
    laws.mkdir()
    (laws / "farmacijas-likums.md").write_text("# Farmācijas likums\n", encoding="utf-8")
    db = get_db(db_with_one_bill)
    db.execute("UPDATE saeima_bills SET base_law_slug='farmacijas-likums', topic='Lauksaimniecība'")
    rows = _fetch_law_index_page(db, laws_dir=laws)
    db.close()
    assert [r["topic"] for r in rows] == ["Veselības aprūpe"]


def test_law_without_bills_renders_zero_and_empty_topic(db_with_one_bill, laws_dir):
    db = get_db(db_with_one_bill)
    rows = _fetch_law_index_page(db, laws_dir=laws_dir)
    db.close()
    no_bills = [r for r in rows if r["bill_count"] == 0]
    assert len(no_bills) > 0  # most laws in wiki/laws/ have no attached bill in this fixture
    assert all(r["topic"] == _LAW_TOPICS.get(r["slug"], "") for r in no_bills)


def test_renumbered_bill_is_one_project(db_with_one_bill, laws_dir):
    """Kļūme (skice, 28.12.2026.): 1454/Lp14 un tā turpinājums 46/Lp15 bija divas rindas,
    un «iekļauts citā» rādījās kā «Nav turpināts»."""
    db = get_db(db_with_one_bill)
    db.execute("DELETE FROM saeima_bills")
    for nr, stage, status, old, day in (
            ("10/Lp14", "1.lasījums", "procesā", None, "2026-05-07"),          # turpina 1/Lp15
            ("1/Lp15", "1.lasījums", "procesā", "10/Lp14", "2026-12-03"),
            ("11/Lp14", "1.lasījums", "procesā", None, "2026-05-08"),          # atsākts, bet slēgts
            ("2/Lp15", "iesniegts", "nav izskatāms", "11/Lp14", "2026-12-04"),
            ("12/Lp14", "1.lasījums", "iekļauts", None, "2026-05-09"),
            ("13/Lp14", "iesniegts", "atsaukts", None, "2026-05-10"),
            ("14/Lp14", "iesniegts", "procesā", None, "2026-05-11")):         # palika 14. Saeimā
        cur = db.execute(
            "INSERT INTO saeima_bills (document_nr, bill_type, title, base_law_slug, current_stage, current_status,"
            " continues_nr, first_seen_at, last_updated_at) VALUES (?,?,'G','meza-likums',?,?,?,'2026-12-05','2026-12-05')",
            (nr, nr.split("/")[1], stage, status, old))
        db.execute("INSERT INTO saeima_bill_stages (bill_id, stage_name, stage_result, stage_date) VALUES (?,?,'x',?)",
                   (cur.lastrowid, stage, day))
    db.commit()
    rows = _law_bills(db)["meza-likums"]
    index = next(r for r in _fetch_law_index_page(db, laws_dir=laws_dir) if r["slug"] == "meza-likums")
    db.close()
    assert [(b["document_nr"], b["earlier_nr"], b["state"], b["last_day"]) for b in rows] == [
        ("2/Lp15", "11/Lp14", "palika", "2026-12-04"),
        ("1/Lp15", "10/Lp14", "pec1", "2026-12-03"),
        ("14/Lp14", None, "palika", "2026-05-11"),
        ("13/Lp14", None, "atsaukts", "2026-05-10"),
        ("12/Lp14", None, "ieklauts", "2026-05-09"),
    ]
    assert (index["bill_count"], index["last_activity"]) == (5, "2026-12-04")
    assert index["squares"]["states"] == ["pec1", "atsaukts", "palika", "palika", "ieklauts"]


def test_rows_sorted_alphabetically_by_title(db_with_one_bill, laws_dir):
    db = get_db(db_with_one_bill)
    rows = _fetch_law_index_page(db, laws_dir=laws_dir)
    db.close()
    titles = [r["title"] for r in rows]
    # Latviešu secībā: «Ķ» ir aiz «K», ne aiz «Z».
    assert titles.index("Ķīmisko vielu likums") < titles.index("Latvijas Bankas likums")
    assert titles[0][0] == "A" and titles[-1][0] in "ZŽ"


def test_likumi_index_html_generated_by_full_pipeline(db_with_one_bill, tmp_path, monkeypatch):
    """Smoke test: generate_public_site() emits /likumi.html with expected content.

    Renders the likumi + bills domains against the seeded one-bill fixture DB
    (not the live, gitignored data/atmina.db) into a temp output dir, so this runs
    in CI. chdir to repo root so wiki/laws/ (the base-law source) resolves; network
    asset downloads are stubbed.
    """
    import src.render._orchestrator as orch

    monkeypatch.chdir(Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(orch, "_download_chart_js", lambda *a, **k: None)
    monkeypatch.setattr(orch, "_download_annotation_plugin", lambda *a, **k: None)

    out = tmp_path / "out"
    generate_public_site(db_path=db_with_one_bill, output_dir=str(out), only={"likumi", "bills"})
    site = out / "atmina"
    assert (site / "likumi.html").exists(), "/likumi.html was not generated"
    content = (site / "likumi.html").read_text(encoding="utf-8")
    assert 'href="likumi/saeimas-velesanu-likums.html"' in content
    assert "<h1>Likumi</h1>" in content
    assert '<a href="likumprojekti.html">Likumprojekti</a>' in content
    # No likuma lapas var atgriezties sarakstā (operators 29.12.2026.: saites nebija).
    law_page = (site / "likumi" / "saeimas-velesanu-likums.html").read_text(encoding="utf-8")
    assert '<a href="../likumi.html" class="back-link">' in law_page
    bills_page = (site / "likumprojekti.html").read_text(encoding="utf-8")
    assert '<a href="likumi.html">Likumi</a>' in bills_page


def test_likumi_filters_in_browser(db_with_one_bill, tmp_path, monkeypatch):
    """Skaits «Rāda N no M» seko redzamajām rindām, meklējot un izvēloties tēmu."""
    sync_api = pytest.importorskip("playwright.sync_api")
    import functools
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    import src.render._orchestrator as orch

    monkeypatch.chdir(Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(orch, "_download_chart_js", lambda *a, **k: None)
    monkeypatch.setattr(orch, "_download_annotation_plugin", lambda *a, **k: None)
    out = tmp_path / "out"
    generate_public_site(db_path=db_with_one_bill, output_dir=str(out), only={"likumi", "bills", "static"})
    site = out / "atmina"
    total = len(load_laws_index(Path("wiki")))
    html = (site / "likumi.html").read_text(encoding="utf-8")
    assert f"Rāda {total} no {total}" in html
    assert '<b>1</b><span class="sr-only"> likumprojekts</span>' in html  # vienskaitlis

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_api.sync_playwright() as pw:
            try:
                browser = pw.chromium.launch()
            except Exception as exc:  # pragma: no cover
                pytest.skip(f"Chromium nav pieejams: {exc}")
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/likumi.html")
            # Likums ar likumprojektu ir pirmais, pārējie pēc alfabēta.
            assert page.inner_text("#laws-grid .lkv1-name >> nth=0") == "Saeimas vēlēšanu likums"
            page.fill("#law-search", "vēlēšanu")
            visible = page.evaluate("[...document.querySelectorAll('#laws-grid > li')].filter(c => c.offsetHeight > 0).length")
            assert page.inner_text("#laws-count") == f"Rāda {visible} no {total}"
            assert 0 < visible < total
            page.fill("#law-search", "zzz")
            assert page.is_visible("#laws-empty")
            page.fill("#law-search", "")

            # Tēmu filtrs tikai ar tastatūru (Enter atver, ↓ uz opciju, Enter
            # izvēlas, Esc aizver un atdod fokusu trigerim) — sargā pāreju no
            # lkv1 paša multi-select koda uz kopīgo assets/msv1.js.
            trigger = "#law-topic-trigger"
            first = "#law-topic-select .multi-select-option >> nth=0"
            topic = page.get_attribute(first, "data-value")
            in_topic = page.evaluate(
                "t => [...document.querySelectorAll('#laws-grid > li')]"
                ".filter(c => c.dataset.topic === t).length", topic)
            assert 0 < in_topic < total, f"tēmā «{topic}» {in_topic} no {total} — vārti nevar krist"
            page.focus(trigger)
            page.keyboard.press("Enter")
            assert page.get_attribute(trigger, "aria-expanded") == "true"
            page.wait_for_function("document.activeElement.classList.contains('multi-select-search')")
            page.keyboard.press("ArrowDown")
            page.keyboard.press("Enter")
            assert page.get_attribute(first, "aria-selected") == "true"
            assert page.inner_text(f"{trigger} span >> nth=0") == topic
            assert page.inner_text("#laws-count") == f"Rāda {in_topic} no {total}"
            page.keyboard.press("Escape")
            assert page.get_attribute(trigger, "aria-expanded") == "false"
            assert page.evaluate("document.activeElement.id") == "law-topic-trigger"
            browser.close()
    finally:
        server.shutdown()
