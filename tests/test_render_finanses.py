"""Partiju finanses: lapa no knab_* tabulām īstajā renderētājā un pārlūkā.

Sargā tieši to, kur vecā, ar roku rakstītā lapa maldināja (audits 2026-12-25):
atmaksātais skaitījās kā ziedots, trūkstoši dati izskatījās pēc 0 €, un labots
pārskats nenonāca lapā. Pārlūka daļa: telefonā rindas bez izvēlētā skaitļa ir
salocītas, un izvēlne maina gan skaitli, gan secību.
"""
import functools
import json
import re
import shutil
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from src.db import get_db, init_db
from src.render._common import og_render
from src.render._orchestrator import _make_env
from src.render.finanses import render_finanses
from src.render.parties import _fetch_parties_page, render_parties
from src.saeima.schema import init_saeima_tables
from tests.test_multiselect_dropdown import _QuietHandler

REPO = Path(__file__).resolve().parent.parent
LPV, JV, AJ = "LATVIJA PIRMAJĀ VIETĀ", "Jaunā VIENOTĪBA", "APVIENĪBA JAUNLATVIEŠI"


def _declaration(db, pid, party, kind, year, date, **fields):
    raw = fields.pop("raw")
    cols = {"knab_id": pid, "party": party, "declaration_type": kind, "year": year, "date": date,
            "detail_url": f"https://info.knab.gov.lv/{pid}", "raw_data": json.dumps(raw), **fields}
    db.execute(f"INSERT INTO knab_declarations ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
               list(cols.values()))


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("finanses")
    path = str(out / "t.db")
    init_db(path)
    db = get_db(path)
    db.execute("DELETE FROM parties")
    db.executemany("INSERT INTO parties (name, short_name, coalition_status) VALUES (?, ?, ?)", [
        ("Latvija Pirmajā Vietā", "LPV", "opposition"), ("Jaunā Vienotība", "JV", "opposition")])
    donations = [
        (LPV, "Biedrība", "40001", 340000, "2026-05-07"), (LPV, "Biedrība", "40001", -340000, "2026-07-18"),
        (LPV, "Dace Parauga", "010160*****", 900, "2026-01-02"),
        (JV, "DACE PARAUGA", "010160*****", 100, "2025-01-02"),
        (JV, "Tikai Atmaksa", "030380*****", -10, "2025-02-02"),
        (AJ, "Juris Paraugs", "020270*****", 50, "2026-02-02"),
        ("Jauna partija bez ieraksta", "Juris Paraugs", "020270*****", 7, "2026-02-02"),
    ]
    db.executemany(
        "INSERT INTO knab_donations (knab_id, party, donation_type, amount_eur, donor_name,"
        " donor_pid_masked, date, scraped_at) VALUES (?, ?, 'Nauda', ?, ?, ?, ?, '2026-12-25 16:00:00')",
        [(f"d{i}", p, a, n, c, d) for i, (p, n, c, a, d) in enumerate(donations)])
    campaign = {"IEŅĒMUMI KOPĀ (1 + 2 + 3)": 10, "d) komerciālajā radio": 30,
                "h) telpās un publiskās vietās (piemēram)": 40, "IZDEVUMI KOPĀ (1 + 2)": 500}
    _declaration(db, "k1", LPV, "Vēlēšanu deklarācija", 2026, "2026-10-16", raw=campaign)
    # Labots pārskats: vecākais iesniegums ievietots pēdējais, uzvar jaunākais datums.
    for pid, date, income in (("g2", "2026-08-04", 2000), ("g1", "2026-03-31", 1000)):
        _declaration(db, pid, JV, "Gada pārskats", 2025, date, income_total=income,
                     income_state_budget=1700, income_donations=200, income_membership=100,
                     expenses_total=1500, raw={"XX. Naudas atlikums pārskata gada beigās.": 760})
    db.commit()
    shutil.copytree(REPO / "assets", out / "assets", ignore=shutil.ignore_patterns("*.png", "*.jpg", "photos"))
    render_finanses(_make_env(), db, out)
    db.close()
    return out


def test_party_page_shows_the_same_sum_as_finanses(site, monkeypatch):
    """KNAB raksta «LATVIJA PIRMAJĀ VIETĀ», mēs — «Latvija Pirmajā Vietā»: summa
    bija redzama 2 no 19 partiju lapām. Apvienībai nepieskaita dalībpartijas."""
    monkeypatch.setattr(og_render, "render_og_images", lambda jobs, out: 0)
    db = get_db(str(site / "t.db"))
    init_saeima_tables(str(site / "t.db"))
    render_parties(_make_env(), db, site, _fetch_parties_page(db))
    db.close()

    def finanses(slug):
        soup = BeautifulSoup((site / "partijas" / f"{slug}.html").read_text(encoding="utf-8"), "lxml")
        return " ".join(soup.select_one("#tab-finanses").get_text(" ").split())

    lpv = finanses("lpv")
    assert "2026. gadā 900 € Kopš 2026. gada 900 €" in lpv   # 340 000 € atmaksāti
    assert "Maksātāji kopš 2026. gada 2" in lpv and "Dalībpartiju" not in lpv
    jv = finanses("jv")
    assert "2026. gadā" not in jv and "Kopš 2025. gada 90 €" in jv
    assert "Maksātāji kopš 2025. gada 1" in jv                                       # atmaksa vien nav maksātājs
    assert "Dalībpartiju nauda te nav pieskaitīta: Partija «Vienotība»." in jv


def _row(soup, name):
    row = soup.select_one(f'.fnv1-row[data-name="{name}"]')
    return re.sub(r"\s+", " ", row.get_text(" ").replace("\xa0", " "))


def test_page_states_what_knab_states(site):
    soup = BeautifulSoup((site / "finanses.html").read_text(encoding="utf-8"), "lxml")

    lpv = _row(soup, "Latvija Pirmajā Vietā")
    assert "Kampaņas izdevumi 2026: 500 €" in lpv and "radio 30 €" in lpv
    assert "Ziedojumi un biedru nauda 2026: 900 €" in lpv
    assert "2026. gadā saņemts 340 900 €" in lpv and "2026. gadā atmaksāts 340 000 €" in lpv
    assert "Ieņēmumi 2025: nav datu" in lpv  # trūkst pārskata, nevis 0 €

    jv = _row(soup, "Jaunā Vienotība")
    assert "Ieņēmumi 2025: 2 000 €" in jv and "Valsts finansējuma daļa 2025: 85 %" in jv
    assert "Nauda 2025. gada beigās: 760 €" in jv and "Pārskats KNAB, 04.08.2026" in jv

    # Partija, ko PARTIES nepazīst, nepazūd; statuss nāk no parties.coalition_status.
    groups = {h.get_text(): [r["data-name"] for r in h.find_next_sibling("div").select(".fnv1-row")]
              for h in soup.select(".fnv1-group")}
    assert groups == {"15. Saeimā": ["Latvija Pirmajā Vietā", "Jaunā Vienotība"],
                      "Citas partijas un apvienības": ["Apvienība Jaunlatvieši", "Jauna partija bez ieraksta"]}

    donors = [re.sub(r"\s+", " ", li.get_text(" ")).strip().replace("\xa0", " ") for li in soup.select(".fnv1-donors li")]
    assert donors[0] == "Dace Parauga JV, LPV 1 000 €"  # divi pieraksti, viens cilvēks
    assert donors[-2] == "Biedrība LPV 0 €"  # viss atmaksāts


def test_phone_shows_chosen_number_and_folds_rows_without_it(site):
    sync_api = pytest.importorskip("playwright.sync_api")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    visible = "() => [...document.querySelectorAll('.fnv1-row')].filter(r => r.offsetHeight).map(r => r.dataset.name)"
    try:
        with sync_api.sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"http://127.0.0.1:{server.server_port}/finanses.html")
            assert page.evaluate(visible) == ["Latvija Pirmajā Vietā"]

            page.click("#fnv1-rest")
            assert len(page.evaluate(visible)) == 4

            page.click("#fnv1-sort-select .multi-select-trigger")
            page.click("#fnv1-sort-select [data-value='ziedojumi']")
            assert page.evaluate(visible) == [
                "Latvija Pirmajā Vietā", "Apvienība Jaunlatvieši", "Jauna partija bez ieraksta"]
            assert "900" in page.locator(".fnv1-row .fnv1-n:visible").first.inner_text()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
