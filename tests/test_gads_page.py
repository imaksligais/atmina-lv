"""Gada atskats 2026.html caur īsto orķestratoru ar pagaidu DB.

Kļūmes, ko ķer: (1) skaitļos iekļūst klātbūtnes reģistrācija, medija vai
`needs_review` pozīcija; (2) redzama neapstiprināta pretruna; (3) balsojums no
ķēdes vai ar lielu pārsvaru parādīts kā ciešs; (4) lapa rodas bez --drafts vai
nonāk sitemapā, kamēr nav publicēta; (5) mēneša ziņa atsaucas uz pārskatu, kas
nav publicēts, vai uz cita mēneša balsojumu; (6) teikums par balsojuma iznākumu
ir pretējs DB iznākumam.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from bs4 import BeautifulSoup

import src.render._orchestrator as orch
from src.db import get_db, init_db
from src.render import gads
from src.render._common import og_render
from src.saeima.schema import init_saeima_bills, init_saeima_tables

CONTENT = {
    "ievads": "Bija {pirms}, tagad {pec}.",
    "ievada_frakcija": "AA",
    "menesi": {"2026-05": [{"teksts": "Maija ziņa.", "parskats": "2026-05-14"},
                           {"teksts": "Balsojuma ziņa.", "balsojums": 1,
                            "talak": {"teksts": "Kas iznāca.", "balsojums": 2}}],
               "2026-01": [{"teksts": "Janvāra ziņa.", "saite": "https://a.lv/1", "avots": "Avots"}]},
    "valdibas": {1: {"nosaukums": "Pirmā valdība", "teksts": "Kopā {vietas} vietas."}},
    "balsojumi": {2: {"teksts": "Ciešais iznākums", "pienemts": False, "izskira": "Pietrūka divu."},
                  3: {"teksts": "Ķēdes iznākums", "pienemts": True}},
    "pretrunas": [{"id": 1, "frakcija": "AA", "atruna": "Būtiskā atruna."},
                  {"id": 2, "frakcija": "BB", "atruna": "Cita atruna."}],
}


def _vote(db, vid, day, motif, nr, ballots, convocation=14):
    n = [sum(b == k for _, _, b in ballots) for k in ("Par", "Pret", "Atturas")]
    db.execute(
        "INSERT INTO saeima_votes (id, motif, vote_date, vote_time, total_par, total_pret, total_atturas,"
        " total_nebalso, result, url, document_nr) VALUES (?, ?, ?, '10:00', ?, ?, ?, 0, ?, ?, ?)",
        (vid, motif, day, *n, "Pieņemts" if n[0] > n[1] + n[2] else "Noraidīts",
         f"https://titania.saeima.lv/LIVS{convocation}/v/{vid}", nr))
    db.executemany(
        "INSERT INTO saeima_individual_votes (vote_id, deputy_name, faction, vote) VALUES (?, ?, ?, ?)",
        [(vid, *b) for b in ballots])


def _hall(par, start=0):
    return [(f"Deputāts {i:03}", "AA" if i % 2 else "BB", "Par" if i - start < par else "Pret")
            for i in range(start, start + 100)]


@pytest.fixture
def site(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    db = get_db(path)
    for pid, name, kind in ((1, "Anna Bērziņa", "tracked"), (2, "Ziņu Portāls", "neutral")):
        db.execute("INSERT INTO tracked_politicians (id, name, party, relationship_type) VALUES (?, ?, 'P', ?)",
                   (pid, name, kind))

    def claim(pid, topic, day, quote, *, reasoning="", kind="position"):
        return db.execute(
            "INSERT INTO claims (opponent_id, topic, stance, quote, source_url, claim_type, stated_at, reasoning)"
            " VALUES (?, ?, 'nostāja', ?, ?, ?, ?, ?)",
            (pid, topic, quote, f"https://a.lv/{quote}", kind, day, reasoning)).lastrowid

    old, new = claim(1, "Izglītība", "2026-05-02", "Agrāk teica"), claim(1, "Izglītība", "2026-05-20", "Vēlāk teica")
    claim(1, "Pensijas", "2026-05-21", "Trešais")
    claim(1, "Pensijas", "2025-12-31", "Pērnais")
    claim(1, "Pensijas", "2026-05-22", "Šaubīgais", reasoning="NEEDS_REVIEW: šaubas")
    claim(1, "Pensijas", "2026-05-22", "Balss", kind="saeima_vote")
    claim(2, "Pensijas", "2026-05-22", "Medijs")
    for cid, confirmed, head in ((1, 1, "Publicētā pretruna"), (2, 0, "Neapstiprinātā pretruna")):
        db.execute("INSERT INTO contradictions (id, opponent_id, claim_old_id, claim_new_id, topic, summary,"
                   " severity, confirmed, detected_at, headline)"
                   " VALUES (?, 1, ?, ?, 'Izglītība', 'Kopsavilkums', 'reversal', ?, '2026-05-21 12:00:00', ?)",
                   (cid, old, new, confirmed, head))
    _vote(db, 1, "2026-05-28", "Uzticības izteikšana Ministru kabinetam", "1/Lm14", _hall(66))
    _vote(db, 2, "2026-06-04", "Ciešs balsojums", "2/Lm14", _hall(49))
    _vote(db, 3, "2026-06-04", "Ķēdes balsojums", "3/Lp14", _hall(51))
    _vote(db, 4, "2026-06-04", "Tās pašas ķēdes balsojums", "3/Lp14", _hall(90))
    _vote(db, 5, "2026-11-20", "Jaunās Saeimas balsojums", "1/Lp15", _hall(90, start=70), convocation=15)
    db.execute("INSERT INTO saeima_votes (id, motif, vote_date, vote_time, url)"
               " VALUES (6, 'Deputātu klātbūtnes reģistrācija', '2026-06-04', '09:00', 'https://t.lv/6')")
    db.execute("INSERT INTO coalition_periods (valid_from_date, factions, source_vote_id)"
               " VALUES ('2026-05-28', 'AA', 1)")
    db.execute("INSERT INTO context_notes (topic, note_type, content, created_at) VALUES"
               " ('dienas analīze 2026-05-14', 'daily_brief', '# Dienas pārskats', '2026-05-14 18:00:00')")
    db.commit()
    db.close()

    content = tmp_path / "gads.yaml"
    content.write_text(yaml.safe_dump(CONTENT, allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(gads, "CONTENT_PATH", content)

    def fake_shoot(todo):
        for out_path, _html in todo:
            Path(out_path).write_bytes(b"png")
            yield out_path

    monkeypatch.setattr(og_render, "_shoot", fake_shoot)
    for name in ("_download_chart_js", "_download_annotation_plugin", "_download_d3"):
        monkeypatch.setattr(orch, name, lambda *a, **k: None)

    def render(only, drafts):
        out = tmp_path / f"site-{drafts}"
        orch.generate_public_site(db_path=path, output_dir=str(out), only=only, include_drafts=drafts)
        return out / "atmina"

    return render, content


def test_year_page_numbers_match_db_and_stay_unpublished(site, monkeypatch):
    render, content = site
    monkeypatch.setattr(gads, "GADS_PUBLISHED", False)
    monkeypatch.setattr(orch, "GADS_PUBLISHED", False)

    public = render({"gads", "static"}, False)
    assert not (public / "2026.html").exists()
    assert "atmina.lv/2026.html" not in (public / "sitemap.xml").read_text(encoding="utf-8")

    page = BeautifulSoup((render({"gads"}, True) / "2026.html").read_text(encoding="utf-8"), "html.parser")
    article = page.select_one("article.gd")
    text = article.get_text(" ", strip=True)
    assert [n.get_text(strip=True) for n in article.select(".gd-sum b")] == ["3", "5", "1"]
    assert "Bija 50, tagad 50." in text
    january, may = article.select(".gd-months .gd-row")
    assert january.select_one('a[href="https://a.lv/1"]') and not january.select(".gd-topics")
    assert may.select_one(".gd-topics li").get_text(" ", strip=True).startswith("Izglītība 67")
    assert may.select_one('a[href="blog/2026-05-14.html"]') and may.select_one('a[href="balsojumi.html#vote-1"]')
    assert "Maija ziņa." in may.select_one("summary").get_text()
    # Iznākums drīkst būt no cita mēneša, bet ar savu avotu.
    assert may.select_one("summary .gd-after").get_text() == "Kas iznāca."
    assert may.select_one('a[href="balsojumi.html#vote-2"]')
    assert article.select_one('.gd-word a[href="pretrunas/1.html"]') and "„Vēlāk teica“" in text
    assert "Būtiskā atruna." in text and "Cita atruna." not in text
    votes = [v.get_text(" ", strip=True) for v in article.select(".gd-vote .gd-q")]
    assert len(votes) == 1 and votes[0].startswith("Ciešais iznākums") and votes[0].endswith("Pietrūka divu.")
    assert [b.get_text() for b in article.select(".gd-score b")] == ["49", "51", "0"]
    assert article.select_one('.vote-pic a[href="balsojumi.html#vote-2"]')
    # 100 deputāti katrā Saeimā, 30 abās (070–099).
    assert "Abos sastāvos ir 30 deputāti" in text
    # Viens punkts uz cilvēku: 100 katrā Saeimā, 30 kopīgie nav dubultoti.
    dots = article.select(".gd-hall .gd-dep")
    assert [len(dots), sum("in-14" in d["class"] for d in dots), sum("in-15" in d["class"] for d in dots)] == [170, 100, 100]
    assert {a["href"] for a in article.select(".gd-scale a")} >= {f"#{d['id']}" for d in article.select(".gd-months details")}
    assert [td.get_text() for td in article.select(".gd-table td")][:2] == ["bija 50", "tagad 50"]
    # Vecā Saeima strādā arī pēc vēlēšanām, tāpēc paraksts ir datums, ne «pirms vēlēšanām».
    assert [f.get_text(strip=True) for f in article.select(".gd-switch > p")] == ["4. jūnijā", "20. novembrī"]
    assert [i["id"] for i in article.select(".gd-switch input[checked]")] == ["gd-s15"]
    assert "Pirmā valdība" in text and "Kopā 50 vietas." in text

    month = "2026-05"
    for broken, error in (
        ({"menesi": {month: [{"teksts": "Z.", "parskats": "2026-05-15"}]}}, "nav publicēts pārskats"),
        ({"menesi": {month: [{"teksts": "Z.", "balsojums": 2}]}}, "nav šajā mēnesī"),
        ({"balsojumi": {2: {"teksts": "Pieņēma", "pienemts": True}}}, "neatbilst iznākumam"),
    ):
        content.write_text(yaml.safe_dump({**CONTENT, **broken}, allow_unicode=True), encoding="utf-8")
        with pytest.raises(ValueError, match=error):
            render({"gads"}, True)


def test_hall_answers_taps_on_deputy_faction_and_month(site):
    """Kļūme, ko ķer: punkts, frakcija vai mēnesis izskatās spiežams, bet neko neparāda."""
    sync_api = pytest.importorskip("playwright.sync_api")
    render, _ = site
    out = render({"gads", "static"}, True)
    with sync_api.sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto((out / "2026.html").as_uri())
        pick = page.locator(".gd-pick")
        visible = "[...document.querySelectorAll('.gd-dep')].filter(a => getComputedStyle(a).visibility === 'visible').length"
        assert page.evaluate(visible) == 100

        # Pieskāriens blakus punktam trāpa tuvākajam deputātam.
        box = page.locator(".gd-dep.in-15").first.bounding_box()
        page.mouse.click(box["x"] + box["width"] + 2, box["y"] + box["height"] / 2)
        assert "Deputāts" in pick.inner_text() and page.locator(".gd-dep.is-on").count() == 1

        page.locator(".gd-table tbody tr").first.click()
        assert "50 deputāti" in pick.inner_text() and page.locator(".gd-dep.is-lit").count() == 50
        page.locator("label:has(#gd-s14)").click()
        assert page.evaluate(visible) == 100 and "4.\u00a0jūnijā, no tiem" in pick.inner_text()

        page.locator('.gd-scale a[href="#menesis-5"]').click()
        assert page.evaluate("document.querySelector('#menesis-5').open")

        vote = page.locator(".gd-vote").first
        vote.locator(".gd-q").click()
        vote.locator(".vote-pic circle").first.click()
        assert "Deputāts" in vote.locator(".gd-ballot").inner_text()
        browser.close()
