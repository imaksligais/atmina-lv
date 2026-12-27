"""Nedēļas pārskats no gala līdz galam: skelets ar kandidātiem → aizpildīts
teksts → saglabāšanas vārti → īstais orķestrators → lapa.

Kļūmes, ko ķer: (1) teksts, avots vai objekts pazūd starp glabāšanu un lapu;
(2) objekts nonāk pie cita stāsta (otrajā rindā puslokis, pirmajā nav); (3)
bultas ved uz dienu, ne nedēļu; (4) vecās formas pārskats pāriet jaunajā
veidnē; (5) objekts, ko lapa nevar parādīt, tiek saglabāts vai apstiprināts."""
import json
import re

import pytest
from bs4 import BeautifulSoup

from tests.test_weekly_story_candidates import WEEK, _claim, _vote_db

TOPIC = "nedēļas analīze 2026-05-25 līdz 2026-05-31"
URL = "https://e.lv/avots"


def _fill(skeleton: str, *, lead="<!-- PRETRUNA: 1 | Apvienošanu atbalstīja abas reizes. -->",
          second="<!-- BALSOJUMS: 1 | 27. maijā Saeima pieņēma grozījumus. -->") -> str:
    """Aģenta darbs: norādes aizvāktas, teksts ielikts."""
    md = re.sub(r"<!-- STORY_CANDIDATES.*?\n-->\n", "", skeleton, flags=re.S)
    md = re.sub(r"<!-- AGENT:.*?-->\n", "", md, flags=re.S)
    for heading, text in (
        ("Galvenais stāsts", f"Ievada pirmais teikums. Otrais teikums ([e.lv]({URL})).\n\n{lead}\n\n"
                             f"Stāsta rindkopa ([e.lv]({URL}2))."),
        ("Vēl šonedēļ", f"### Stāsts bez objekta\n\nPirmās rindas teksts ([e.lv]({URL}3)).\n\n"
                        f"### Saeima pieņem likumu\n\n{second}\n\nOtrās rindas teksts, 5 % ([e.lv]({URL}4))."),
        ("Īsumā", f"- Īsa ziņa ([e.lv]({URL}5)) un [visa pretruna](/pretrunas/1.html)."),
        ("Ko gaidīt", f"- 05.01.2027: Vēlākais notikums ([e.lv]({URL}6)).\n- 02.06.2026: Agrākais notikums."),
        ("Vizuālais brief", "- **Tēma:** Saeima\n- **Galvenā tēze:** Saeima pieņem likumu, strīds turpinās\n"
                            "- **Metaforas hint:** zāle\n- **Paneļi:** 2 20/80; galvenais"),
    ):
        assert md.count(f"## {heading}\n") == 1
        md = md.replace(f"## {heading}\n", f"## {heading}\n\n{text}\n", 1)
    return md


@pytest.fixture
def week(tmp_path, monkeypatch):
    import src.tools as tools_mod
    from src.briefs import generate_weekly_brief
    from src.db import get_db
    from src.saeima.schema import init_saeima_bills

    db = _vote_db(tmp_path, [("JV", "Par", 10), ("JV", "Pret", 2), ("ZZS", "Par", 8)])
    path = db.execute("PRAGMA database_list").fetchone()[2]
    init_saeima_bills(path)
    old = _claim(db, 1, "Korupcija un KNAB", "2026-04-27")
    new = [_claim(db, 1, "Korupcija un KNAB", "2026-05-27") for _ in range(8)][0]
    db.execute("INSERT INTO contradictions (id, opponent_id, claim_old_id, claim_new_id, topic, headline, summary,"
               " severity, confirmed, detected_at) VALUES (1, 1, ?, ?, 'Korupcija un KNAB', 'Pretrunas virsraksts',"
               " 'Kopsavilkums.', 'minor_shift', 1, '2026-05-27 15:00:00')", (old, new))
    for start, end, body in (("2026-05-18", "2026-05-24", "## Vecs stāsts\n\nVecais teksts.\n"),
                             ("2026-06-01", "2026-06-07", "## Vēl vecs stāsts\n\nTeksts.\n")):
        db.execute("INSERT INTO context_notes (topic, note_type, content, created_at) VALUES (?, 'weekly_brief', ?, ?)",
                   (f"nedēļas analīze {start} līdz {end}", f"# Nedēļas stāsti — {start} līdz {end}\n\n{body}",
                    f"{end} 22:00:00"))
    for day in ("2026-05-25", "2026-05-31"):
        db.execute("INSERT INTO context_notes (topic, note_type, content, created_at) VALUES (?, 'daily_brief', ?, ?)",
                   (f"dienas analīze {day}", f"# Dienas analīze — {day}\n\nTeksts.\n", f"{day} 22:00:00"))
        db.execute("INSERT INTO publish_approvals (subject_key, approved_at) VALUES (?, 'x')", (day,))
    db.commit()
    monkeypatch.setattr(tools_mod, "get_db", lambda p=None: get_db(path))

    def store(md):
        return json.loads(tools_mod.store_context_note(topic=TOPIC, note_type="weekly_brief", content=md))

    return db, path, generate_weekly_brief(path, week_start=WEEK), store


def test_weekly_brief_end_to_end(week, tmp_path, monkeypatch, capsys):
    from scripts import quality_checks
    import src.render._orchestrator as orch

    db, path, skeleton, store = week
    start = skeleton.index("<!-- STORY_CANDIDATES (")
    comment = skeleton[start:skeleton.index("\n-->", start)]
    assert "- [vote_split] 123/Lp14" in comment
    assert "- [topic_surge] Korupcija un KNAB: 8 pozīcijas" in comment
    assert store(skeleton)["status"] == "error"

    md = _fill(skeleton)
    assert store(md).get("status") == "success"
    assert db.execute("SELECT content FROM context_notes WHERE topic = ?", (TOPIC,)).fetchone()[0] == md
    note_id = db.execute("SELECT id FROM context_notes WHERE topic = ?", (TOPIC,)).fetchone()[0]
    monkeypatch.setattr("src.db.DB_PATH", path)
    for wrong, status in (("| 8 | 0 |", "OK"), ("| 88 | 0 |", "LASI")):
        db.execute("UPDATE context_notes SET content = ? WHERE id = ?", (md.replace("| 8 | 0 |", wrong), note_id))
        db.commit()
        quality_checks.main(["--note", str(note_id)])
        assert f"| D «Visvairāk runāja» | {status} |" in capsys.readouterr().out
    db.execute("UPDATE context_notes SET content = ? WHERE id = ?", (md, note_id))
    db.commit()

    with pytest.MonkeyPatch.context() as mp:
        for name in ("_download_chart_js", "_download_annotation_plugin", "_download_d3"):
            mp.setattr(orch, name, lambda *a, **k: None)
        orch.generate_public_site(db_path=path, output_dir=str(tmp_path / "o"), only={"blog"}, include_drafts=True)
    blog = tmp_path / "o/atmina/blog"
    html = (blog / f"nedela-{WEEK}.html").read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    page = soup.select_one("article.brief-weekly")

    assert page.h1.get_text() == "Saeima pieņem likumu, strīds turpinās"
    assert page.select_one(".bd-meta > span").get_text() == "Nedēļas pārskats, 25.–31.05.2026"
    assert [a["href"] for a in page.select(".bd-days a")] == ["nedela-2026-05-18.html", "nedela-2026-06-01.html"]
    assert page.select_one(".brief-standfirst").get_text() == "Ievada pirmais teikums. Otrais teikums (e.lv)."
    assert soup.select_one('meta[property="og:description"]')["content"].startswith("Ievada pirmais teikums.")

    lead = page.select_one(".brief-lead.has-visual")
    assert "Stāsta rindkopa" in lead.get_text() and not lead.select(".brief-row, .vote-pic")
    card = lead.select_one(".brief-visual .bc").get_text(" ")
    assert "Pretrunas virsraksts" in card and "Apvienošanu atbalstīja abas reizes." in card and "Visa pretruna" in card
    first, second = page.select(".brief-row")
    assert "Pirmās rindas teksts" in first.get_text() and not first.select(".vote-pic")
    assert "Otrās rindas teksts" in second.get_text()
    assert second.select_one(".vote-pic figcaption").get_text() == "27. maijā Saeima pieņēma grozījumus."

    assert [(d.dt.get_text(" "), d.dd.get_text()) for d in page.select(".wk-next > div")] == [
        ("02.06. otrdien", "Agrākais notikums."), ("05.01. otrdien", "Vēlākais notikums (e.lv).")]
    person = page.select_one(".wk-people > li")
    assert "Aļģis Bērziņš" in person.get_text() and person.select_one(".wk-n").get_text() == "8"
    assert person.select_one(".wk-party").get_text() == "JV" and "nedēļu iepriekš 0" in person.get_text()
    # Dienas ir visas septiņas, saite tikai publicētajām; punktu ir tik, cik pozīciju.
    assert len(page.select(".wk-days > li")) == 7
    assert [a["href"] for a in page.select(".wk-days a")] == ["2026-05-25.html", "2026-05-31.html"]
    wednesday = page.select(".wk-days > li")[2]
    assert wednesday.select_one(".wk-day-n").get_text() == "8 pozīcijas" and "2 balsojumi Saeimā" in wednesday.get_text()
    assert wednesday.select_one("path.wk-hot")["d"].count("M") == 8 and "8 no 8" in page.select_one(".wk-key").get_text()
    assert {a["href"] for a in page.select('a[href^="https://e.lv/avots"]')} == {URL} | {f"{URL}{i}" for i in range(2, 7)}
    assert "WEEKLY_STATS" not in html and "weekly-stat" not in html and not page.select(".weekly-hero")

    assert "weekly-post" in (blog / "nedela-2026-05-18.html").read_text(encoding="utf-8")


def _cover(path, panels=((0, 300), (310, 630))):
    """Vāks kā īstais: tumši paneļi uz gaiša fona ar gaišu spraugu."""
    from PIL import Image

    img = Image.new("RGB", (640, 360), "#f7f3e8")
    for x1, x2 in panels:
        img.paste("#1f2d4d", (x1, 0, x2, 360))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def test_cover_panels_open_their_story_and_leave_no_hole(week, tmp_path):
    """Kļūmes: (1) panelis pie cita stāsta (panelis pa kreisi ir OTRAIS stāsts); (2) tukšums zem attēla vai
    teksta, kad stāsts ir garāks vai īsāks (operators 2026-12-27); (3) stāsts pazūd telefonā vai pēc klikšķa."""
    from playwright.sync_api import sync_playwright
    import src.render._orchestrator as orch

    db, path, skeleton, store = week
    md = (_fill(skeleton).replace("Stāsta rindkopa", "Stāsta rindkopa ar vārdiem. " * 30)
          .replace("Otrās rindas teksts", "Otrās rindas teksts ir īsāks. " * 14))
    assert store(md).get("status") == "success"
    note = db.execute("SELECT id FROM context_notes WHERE topic = ?", (TOPIC,)).fetchone()[0]
    db.execute("INSERT INTO brief_images (note_id, image_path, prompt, model, aspect, generated_at, approved)"
               " VALUES (?, 'output/images/briefs/vaks.png', 'p', 'm', '16:9', '2026-06-01', 1)", (note,))
    db.commit()
    _cover(tmp_path / "o/images/briefs/vaks.png")
    with pytest.MonkeyPatch.context() as mp:
        for name in ("_download_chart_js", "_download_annotation_plugin", "_download_d3"):
            mp.setattr(orch, name, lambda *a, **k: None)
        orch.generate_public_site(db_path=path, output_dir=str(tmp_path / "o"), only={"blog"}, include_drafts=True)
    page_path = tmp_path / f"o/atmina/blog/nedela-{WEEK}.html"

    gaps = """() => {
        const bottom = e => { const r = document.createRange(); r.selectNodeContents(e);
                              return Math.max(...[...r.getClientRects()].filter(q => q.width > 2).map(q => q.bottom)); };
        const text = bottom(document.querySelector('.wk-story:not([hidden]) > :last-child'));
        return [...document.querySelectorAll('.wk-panel')].map(p => {
            const open = p.getAttribute('aria-expanded') === 'true';
            const e = p.querySelector(open ? '.wk-pic' : '.wk-panel-t');
            return Math.abs((open ? e.getBoundingClientRect().bottom : bottom(e)) - text); }); }"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pg = browser.new_page(viewport={"width": 1280, "height": 900})
        pg.emulate_media(reduced_motion="reduce")
        pg.goto(page_path.as_uri())
        panels = pg.locator(".wk-panel")
        assert [i.get_attribute("src").rsplit("-", 1)[1] for i in panels.locator("img").all()] == ["p2.webp", "p1.webp"]
        assert "--focus:20% 80%" in panels.nth(1).locator(".wk-pic").get_attribute("style")
        heights = []
        for n in (0, 1):
            panels.nth(n).click()
            assert pg.locator(".wk-story:visible").count() == 1 and not pg.locator("dialog[open]").count()
            for width in (900, 1280, 1920):
                pg.set_viewport_size({"width": width, "height": 900})
                assert max(pg.evaluate(gaps)) <= 8, (n, width, pg.evaluate(gaps))
            heights.append(panels.nth(n).locator(".wk-pic").bounding_box()["height"])
        assert heights[0] > heights[1] + 40  # attēls tiešām seko tekstam
        assert pg.locator(".wk-story:visible h2").inner_text() == "Saeima pieņem likumu"
        assert pg.locator(".wk-object:visible .vote-pic").count() == 1

        pg.set_viewport_size({"width": 390, "height": 900})
        assert pg.locator(".wk-story:visible").count() == 2  # galvenais vienmēr redzams, otrais palika atvērts
        panels.nth(1).click()
        assert pg.locator(".wk-story:visible").count() == 1 and "Stāsta rindkopa" in pg.locator(".wk-story:visible").inner_text()
        assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
        plain = browser.new_context(java_script_enabled=False).new_page()
        plain.goto(page_path.as_uri())
        assert plain.locator(".wk-story:visible").count() == 2
        browser.close()


def test_cover_that_does_not_match_its_panels_stays_whole(tmp_path):
    """Sašķelts attēls ar nepareizu stāstu ir sliktāks par veselu vāku."""
    from src.image_variants import make_panels

    _cover(tmp_path / "a.png")
    assert make_panels(tmp_path / "a.png", 3) == [] and len(make_panels(tmp_path / "a.png", 2)) == 2


def test_object_the_page_cannot_show_is_not_stored_or_approved(week):
    from scripts import approve_publish

    db, path, skeleton, store = week
    vote = "<!-- BALSOJUMS: {} | Paraksts. -->"
    for bad in ({"lead": "<!-- PRETRUNA: 9 -->"}, {"second": vote.format(9)},
                {"second": vote.format(1).replace("Paraksts", "NEEDS_REVIEW")}):
        assert store(_fill(skeleton, **bad))["status"] == "error", bad
    assert store(_fill(skeleton).replace("2026-05-25 līdz 2026-05-31", "2026-05-18 līdz 2026-05-24"))[
        "status"] == "error"  # virsraksta nedēļa ≠ topic nedēļa
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(globals(), "TOPIC", f"2026-06-01: {TOPIC}")  # cits datums priekšā = cits lapas slugs
        assert store(_fill(skeleton))["status"] == "error"
    assert db.execute("SELECT COUNT(*) FROM context_notes WHERE topic = ?", (TOPIC,)).fetchone()[0] == 0

    assert store(_fill(skeleton)).get("status") == "success"
    assert approve_publish.approve(f"nedela-{WEEK}", db_path=path) == 0
    # Marķieris sabojāts, labojot tekstu DB tieši (apejot glabāšanas pārbaudi).
    good = db.execute("SELECT content FROM context_notes WHERE topic = ?", (TOPIC,)).fetchone()[0]
    for text, code in ((good.replace("PRETRUNA: 1", "PRETRUNA #1"), 1), (good, 0)):
        db.execute("UPDATE context_notes SET content = ? WHERE topic = ?", (text, TOPIC))
        db.commit()
        assert approve_publish.approve(f"nedela-{WEEK}", db_path=path) == code
    # Pretruna atsaukta vai balsojuma kopsumma vairs nesakrīt pēc glabāšanas.
    db.execute("UPDATE contradictions SET confirmed = -1")
    db.commit()
    assert approve_publish.approve(f"nedela-{WEEK}", db_path=path) == 1
    db.execute("UPDATE contradictions SET confirmed = 1")
    db.execute("UPDATE saeima_votes SET total_par = total_par + 1 WHERE id = 1")
    db.commit()
    assert approve_publish.approve(f"nedela-{WEEK}", db_path=path) == 1


GOOD = """# Nedēļas pārskats — 2026-12-14 līdz 2026-12-20

## Galvenais stāsts

Ievads.

<!-- PRETRUNA: 88 -->

Stāsts.

## Vēl šonedēļ

### Pirmais

<!-- BALSOJUMS: 8806 | Paraksts. -->

Teksts.

### Otrais

Teksts.

## Ko gaidīt

- 21.12.2026: Sēde.

## Visvairāk runāja

<!-- WEEKLY_STATS: positions=1 votes=0 contradictions=0 top_topic=A top_party=B -->

| Politiķis | Partija | Pozīcijas | Iepriekšējā nedēļā |
|---|---|---|---|
| Anna Bērziņa | AS | 5 | 0 |

**Dienu pārskati:** [P.](/blog/2026-12-14.html) · [O.](/blog/2026-12-15.html)

## Vizuālais brief

- **Tēma:** A
- **Galvenā tēze:** B
- **Paneļi:** galvenais; 1; 2 50/80
"""


@pytest.mark.parametrize("old,new,why", [
    ("# Nedēļas pārskats — 2026-12-14 līdz", "# Nedēļas pārskats 2026-12-14 līdz", "Jāsākas ar"),
    ("## Galvenais stāsts", "## Galvenais", "Trūkst sadaļa: ## Galvenais stāsts"),
    ("Ievads.\n\n", "", "vajag ievadu"),
    ("### Otrais\n\nTeksts.\n", "", "1 stāsti"),
    ("### Otrais\n\nTeksts.", "### Otrais\n", "nav teksta"),
    ("<!-- PRETRUNA: 88 -->", "<!-- PRETRUNA #88 -->", "neatpazīts marķieris"),
    ("<!-- PRETRUNA: 88 -->", "<!-- PRETRUNA: 88", "neatpazīts marķieris"),
    ("<!-- PRETRUNA: 88 -->", "<!-- PRETRUNA: 88 -->\n<!-- PRETRUNA: 90 -->", "2 objekti"),
    ("BALSOJUMS: 8806 | Paraksts.", "PRETRUNA: 88", "tikai BALSOJUMS"),
    ("BALSOJUMS: 8806 | Paraksts.", "BALSOJUMS: 8806", "vajag parakstu"),
    ("- 21.12.2026: Sēde.", "- Pirmdien, 21. decembrī, sēde.", "DD.MM.GGGG"),
    ("- 21.12.2026: Sēde.", "- 20.12.2026: Sēde.", "pēc pārskata nedēļas"),
    ("- 21.12.2026: Sēde.", "- 31.02.2027: Sēde.", "DD.MM.GGGG"),
    ("- 21.12.2026: Sēde.", "", "ir tukša"),
    ("## Ko gaidīt", "## Nedēļa skaitļos", "Neparedzēta"),
    ("2026-12-14 līdz 2026-12-20", "2026-12-13 līdz 2026-12-20", "septiņas dienas"),
    ("2026-12-14 līdz 2026-12-20", "2026-12-15 līdz 2026-12-21", "no pirmdienas"),
    ("/blog/2026-12-15.html", "/blog/2026-11-15.html", "ārpus nedēļas"),
    ("### Pirmais\n", "### Pirmais <!-- BALSOJUMS: 1 | x -->\n", "neatpazīts marķieris"),
    ("| Anna Bērziņa | AS | 5 | 0 |", "| Anna Bērziņa | AS | 5 |", "atšķiras no skeleta"),
    ("|---|---|---|---|", "|---|---|---|", "atšķiras no skeleta"),
    (" · [O.](/blog/2026-12-15.html)", " · O.", "atšķiras no skeleta"),
    ("<!-- WEEKLY_STATS: positions=1 votes=0 contradictions=0 top_topic=A top_party=B -->\n", "", "atšķiras no skeleta"),
    ("- **Galvenā tēze:** B\n", "", "Galvenā tēze"),
    ("Stāsts.\n", "Stāsts.\n\n<!-- AGENT: x -->\n", "skeleta komentārs"),
    ("- **Paneļi:** galvenais; 1; 2 50/80\n", "", "Paneļi"),
    ("galvenais; 1; 2 50/80", "galvenais; 1; 3", "esošu stāstu"),
    ("galvenais; 1; 2 50/80", "1; 2", "vajag «galvenais»"),
    ("galvenais; 1; 2 50/80", "galvenais; 1; 1", "katru vienreiz"),
    ("50/80", "50/180", "0–100"),
])
def test_validator_names_what_is_wrong(old, new, why):
    from src.tools import _validate_brief_structure

    _validate_brief_structure(GOOD, "weekly_brief")
    assert GOOD.count(old) == 1
    with pytest.raises(ValueError) as err:
        _validate_brief_structure(GOOD.replace(old, new), "weekly_brief")
    assert why in str(err.value)


FIGURE = ("<!-- SKAITĻI: No kurienes ņems naudu, miljoni eiro\n167,5 | vairāk ieņēmumu\n- Dividendes | 41,1\n"
          "- Meži | 25\n131,7 | mazāk izdevumu\n- Rezerve | 51,7\n- Preces | 12,8\nAvots: [e.lv](https://e.lv/s)\n-->")


def test_number_figure_shows_only_numbers_its_source_has(week, tmp_path):
    """Kļūmes: skaitlis, kura avotā nav (arī «25» no «25,4»), nonāk grafikā; linteris grafika tekstu neredz."""
    from src.lv_style import lint_lv_style
    from src.render.weekly_brief import build_weekly_html, weekly_object_problems, weekly_objects
    from src.weekly_page import parse_weekly_page

    db, _, skeleton, store = week
    source = "Ieņēmumi 167,5 miljoni, no tiem 41,1 un 25 miljoni. Izdevumi 131,7: 51,7 un 12,8."
    db.execute("INSERT INTO documents (content, content_hash, source_url) VALUES (?, 'h-fig', 'https://e.lv/s')", (source,))
    db.commit()
    md = _fill(skeleton, lead=FIGURE)
    assert store(md).get("status") == "success"
    page = parse_weekly_page(md)
    soup = BeautifulSoup(build_weekly_html(page, weekly_objects(db, page)[0], lambda t: f"<p>{t}</p>"), "html.parser")
    figure = soup.select_one(".brief-lead.has-visual .nf")
    assert [t.get_text() for t in figure.select(".nf-total strong")] == ["167,5", "131,7"]
    assert [li["style"] for li in figure.select("li")] == ["--pct:79.5%", "--pct:48.4%", "--pct:100.0%", "--pct:24.8%"]
    assert figure.select_one("a")["href"] == "https://e.lv/s"

    # Ar apstiprinātu attēlu tas stāv blakus stāstam un objekts zem tā; objekts nedrīkst pazust.
    soup = BeautifulSoup(build_weekly_html(page, weekly_objects(db, page)[0], lambda t: f"<p>{t}</p>",
                                           cover_html='<img class="brief-cover">'), "html.parser")
    assert soup.select(".brief-lead.has-visual .brief-visual > .brief-cover") and not soup.select(".brief-lead .nf")
    assert len(soup.select(".brief-lead + .wk-object > .nf")) == 1

    db.execute("UPDATE documents SET content = ? WHERE source_url = 'https://e.lv/s'", (source.replace("25 ", "25,4 "),))
    db.commit()
    assert "avotā nav skaitļa 25" in weekly_object_problems(db, md)[0]
    for old, new, why in (("- Meži | 25\n", "", "2–5 rindām"), ("| 41,1", "| 151,1", "pārsniedz 167,5"),
                          ("| 41,1", "| ap 41", "vajag «kopā"), ("Avots: [e.lv](https://e.lv/s)", "Avots: e.lv", "pēdējā rinda"),
                          ("-->", "-->\n<!-- PRETRUNA: 1 -->", "2 objekti")):
        assert why in " ".join(parse_weekly_page(_fill(skeleton, lead=FIGURE.replace(old, new))).problems), why
    assert "tikai galvenajā" in " ".join(parse_weekly_page(_fill(skeleton, second=FIGURE)).problems)
    assert [i["match"] for i in lint_lv_style(FIGURE.replace("miljoni eiro", "5% no budžeta"), surnames=set())] == ["5%"]


def test_length_command_names_lost_number_and_repeated_source(tmp_path, capsys):
    """Kļūmes, ko glabāšana nepasaka: «Skaitlis», kura tekstā nav, klusi pazūd; viens avots stāv
    divos stāstos. Stāsta avots pie «Ko gaidīt» datuma ir atļauts."""
    from scripts import weekly_brief_words

    draft = tmp_path / "d.md"
    link = " ([e.lv](https://e.lv/{}))."
    text = (GOOD.replace("Stāsts.", "Stāsts 21 %" + link.format("a"))
            .replace("### Otrais\n\nTeksts.", "### Otrais\n\nTeksts" + link.format("b"))
            .replace("Sēde.", "Sēde" + link.format("b")) + "- **Skaitlis:** {}\n")
    draft.write_text(text.format("21 %"), encoding="utf-8")
    weekly_brief_words.main(["--file", str(draft)])
    out = capsys.readouterr().out
    assert "Galvenais stāsts, vārdi" in out and "SKAITLIS" not in out and "DIVREIZ" not in out
    draft.write_text(text.format("") + "- **Metaforas hint:** svari\n", encoding="utf-8")
    weekly_brief_words.main(["--file", str(draft)])
    assert "SKAITLIS" not in capsys.readouterr().out  # tukšs lauks nav nākamā rinda
    draft.write_text(text.format("21 % (PVN)").replace("e.lv/b", "e.lv/a"), encoding="utf-8")
    weekly_brief_words.main(["--file", str(draft)])
    out = capsys.readouterr().out
    assert "SKAITLIS: «21 % (PVN)»" in out
    assert "AVOTS DIVREIZ: https://e.lv/a — Galvenais stāsts, Otrais, Ko gaidīt" in out


def test_captions_are_linted_as_public_text():
    from src.lv_style import lint_lv_style

    marker = "<!-- BALSOJUMS: 1 | 17. decembrī par balsoja {}. -->"
    assert lint_lv_style(marker.format("50 %"), surnames=set()) == []
    assert [i["match"] for i in lint_lv_style(marker.format("50%"), surnames=set())] == ["50%"]


def test_week_label_keeps_only_what_differs():
    from src.render.weekly_brief import week_label

    assert [week_label(*w) for w in (("2026-12-14", "2026-12-20"), ("2026-11-30", "2026-12-06"),
                                     ("2026-12-28", "2027-01-03"))] == [
        "14.–20.12.2026", "30.11.–06.12.2026", "28.12.2026–03.01.2027"]
