"""Dienas pārskata lapas uzbūve (src/render/daily_brief.py).

Kļūmes, ko ķer: (1) pārkārtojot lapu, pazūd teikums vai avota saite; (2) avota
saite izlaista, kaut nākamais teikums ir no cita raksta; (3) balsojuma attēls
rāda nepareizu skaitu, piešķir frakciju nezināmam vai izvēlas balsojumu no
ķēdes pats (T14); (4) neapstiprināta pretruna nonāk pārskatā.

Pirmais tests iet caur īsto orķestratoru ar pagaidu DB.
"""

from __future__ import annotations

import re

import pytest
from bs4 import BeautifulSoup

from src.db import get_db, init_db
from src.render.daily_brief import (
    _short_names,
    brief_vote_pictures,
    brief_vote_seats,
    build_daily_html,
    collapse_repeated_sources,
    headline_clauses,
)
from src.saeima.schema import init_saeima_bills, init_saeima_tables

DAY = "2031-10-24"
VOTE = "https://titania.saeima.lv/v/1"
URGENCY = "https://titania.saeima.lv/v/2"
A, B = "https://a.lv/1", "https://b.lv/2"

BRIEF = f"""# Dienas pārskats — {DAY}

## Galvenais

- **Saeima pieņem likumu** ([a.lv]({A})). Pirmais teikums ([a.lv]({A})). Otrais teikums ([b.lv]({B})).
- **Otra ziņa** ([b.lv]({B})). Otras ziņas teksts ([a.lv]({A})).

## Aktīvākie politiķi

| Politiķis | Partija | Pozīcijas | Galvenās tēmas |
|---|---|---|---|
| Anna Bērziņa | Partija | 2 | Izglītība |

## Galvenās tēmas

### Izglītība (3 pozīcijas)

Tēmas proza.

| Politiķis | Partija | Pozīcija | Avots |
|---|---|---|---|
| Anna Bērziņa | Partija | Pirmā pozīcija. | [a.lv]({A}) |
| Kārlis Ozols | Partija | Ozola pozīcija. | [b.lv]({B}) |
| Anna Bērziņa | Partija | Otrā pozīcija. | [b.lv]({B}) |

## Koalīcija vs Opozīcija

Bloku proza.

## Neparasta sadaļa

Paliek redzama.
"""


def _add_vote(db, vote_id, url, motif, ballots):
    db.execute(
        "INSERT INTO saeima_votes (id, motif, vote_date, vote_time, total_par, total_pret,"
        " total_atturas, total_nebalso, url) VALUES (?, ?, ?, '10:00', ?, ?, ?, 0, ?)",
        (vote_id, motif, DAY, *(sum(b == k for _, _, b in ballots) for k in ("Par", "Pret", "Atturas")), url))
    db.executemany(
        "INSERT INTO saeima_individual_votes (vote_id, deputy_name, faction, vote) VALUES (?, ?, ?, ?)",
        [(vote_id, *b) for b in ballots])


def _hall():
    """100 deputāti: 55 AA par, 40 BB pret, 5 BB tikai reģistrējušies."""
    aa = [(f"A{i:02}", "AA", "Par") for i in range(55)]
    bb = [(f"B{i:02}", "BB", "Pret") for i in range(40)]
    return aa + bb, [(f"C{i}", "BB", "Reģistrējies") for i in range(5)]


@pytest.fixture
def db_path(tmp_path):
    path = str(tmp_path / "t.db")
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    db = get_db(path)
    for pid, name in ((1, "Anna Bērziņa"), (2, "Kārlis Ozols")):
        db.execute("INSERT INTO tracked_politicians (id, name, party, relationship_type)"
                   " VALUES (?, ?, 'Partija', 'coalition')", (pid, name))
        db.execute("INSERT INTO claims (opponent_id, topic, stance, quote, source_url, claim_type, stated_at,"
                   " created_at) VALUES (?, 'Izglītība', 's', 'q', ?, 'position', ?, ?)",
                   (pid, f"https://e.lv/{pid}", f"{DAY} 10:00:00", f"{DAY} 12:00:00"))
    for headline, confirmed in (("Publiska pretruna", 1), ("Kandidāts", 0)):
        db.execute("INSERT INTO contradictions (opponent_id, claim_old_id, claim_new_id, topic, headline, summary,"
                   " severity, confirmed, detected_at) VALUES (1, 1, 1, 'Izglītība', ?, 'p', 'minor_shift', ?, ?)",
                   (headline, confirmed, f"{DAY} 15:00:00"))
    cast, present = _hall()
    _add_vote(db, 1, VOTE, "Likums (1/Lp15), 1.lasījums", cast)
    _add_vote(db, 2, URGENCY, "Par likumprojekta atzīšanu par steidzamu. Likums (1/Lp15)", cast + present)
    db.execute("INSERT INTO context_notes (topic, note_type, content, created_at) VALUES (?, 'daily_brief', ?, ?)",
               (f"dienas analīze {DAY}",
                BRIEF.replace("## Galvenais\n", "## Galvenais\n\n<!-- BALSOJUMS: 1 | Saeima likumu pieņēma. -->\n"),
                f"{DAY} 21:00:00"))
    db.commit()
    db.close()
    return path


def test_daily_page_through_the_real_renderer(db_path, tmp_path):
    import src.render._orchestrator as orch

    with pytest.MonkeyPatch.context() as mp:
        for name in ("_download_chart_js", "_download_annotation_plugin", "_download_d3"):
            mp.setattr(orch, name, lambda *a, **k: None)
        orch.generate_public_site(db_path=db_path, output_dir=str(tmp_path / "o"), only={"blog"},
                                  include_drafts=True)
    html = (tmp_path / "o/atmina/blog" / f"{DAY}.html").read_text(encoding="utf-8")
    page = BeautifulSoup(html, "html.parser").select_one("article.brief-daily")

    assert page.select_one(".brief-standfirst").get_text() == "Saeima pieņem likumu."
    lead = page.select_one(".brief-lead-text").get_text(" ")
    assert "Pirmais teikums" in lead and "Otrais teikums" in lead
    rows = [s.get_text(" ", strip=True) for s in page.select(".brief-row > summary")]
    # Aizvērta tēmas rinda jau pasaka, kas runāja; koalīcija un opozīcija ir tā paša saraksta beigās.
    assert rows == ["Otra ziņa", "Izglītība AB Bērziņa KO Ozols +1 3", "Koalīcija un opozīcija"]
    assert not page.select(".brief-row[open]")

    # Balsojums: 100 vietas, tukšās pieder BB, jo dienas saraksts ir pilns.
    assert len(page.select(".vote-pic circle")) == 100
    # Paraksts ir pirms skaitļa: «62 par» zem virsraksta lasītos kā balsojums par pašu ziņu.
    assert page.select_one(".vote-pic > :first-child").get_text() == "Saeima likumu pieņēma."
    table = {tr.th.get_text(): [td.get_text() for td in tr.select("td")]
             for tr in page.select(".vp-table :is(tbody, tfoot) tr")}
    assert table == {"AA": ["55", "–", "–"], "BB": ["–", "40", "5"], "Kopā": ["55", "40", "5"]}
    assert "BALSOJUMS:" not in html

    # Viena galva cilvēkam, abas viņa pozīcijas zem tās; vārds ved uz profilu.
    anna = page.select(".brief-topics .bp-person")[0]
    assert [li.get_text(" ", strip=True) for li in anna.select(".bp-said li")] == [
        "Pirmā pozīcija. a.lv", "Otrā pozīcija. b.lv"]
    assert anna.select_one(".bp-name a")["href"] == "../politiki/anna-berzina.html"
    assert len(page.select(".brief-topics .bp-person")) == 2

    contra = page.select_one(".brief-contra").get_text(" ")
    assert "Publiska pretruna" in contra and "Kandidāts" not in contra
    assert [h.get_text() for h in page.select(".post-content > section > h2, .ba-title > h2")][:2] == [
        "Pretruna", "Visvairāk runāja"]
    assert "Paliek redzama." in page.get_text(" ")


def _facts(html):
    """Redzamie vārdi (bez galvenēm, ko lapa nosauc citādi) un ārējās saites."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("h2, thead"):
        tag.decompose()
    return set(re.findall(r"\w+", soup.get_text(" "))), {a["href"] for a in soup.select('a[href^="http"]')}


def test_rearranging_never_loses_text_or_sources():
    """Proza katrā netipiskā vietā, virsraksts ar savu avotu, tabula bez partijas."""
    def table(heads, *rows):
        return ("<table><thead><tr>" + "".join(f"<th>{h}</th>" for h in heads) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>")

    source = (
        "<p>Pirmsievads.</p><h2>Galvenais</h2><ul>"
        f'<li><strong>Vadošā:</strong> (<a href="{A}">a.lv</a>). Teksts &lt;b&gt; (<a href="{B}">b.lv</a>). '
        f'Beigas (<a href="{A}">a.lv</a>).</li>'
        f'<li><strong>Vai otrā?</strong> Otrais (<a href="{A}#2">a.lv</a>).</li></ul>'
        "<h2>Aktīvākie politiķi</h2><p>Aktīvoproza.</p>"
        + table(["Politiķis", "Pozīcijas"], ["Anna Bērziņa", "2"])
        + "<h2>Galvenās tēmas</h2><p>Tēmuievads.</p><h3>Izglītība (1 pozīcija)</h3><p>Tēmasproza.</p>"
        + table(["Politiķis", "Pozīcija", "Avots"], ["Kārlis Ozols", "Saka.", f'<a href="{B}#3">b.lv</a>'])
        + "<h2>Pretrunas</h2>" + table(["Politiķis", "Tēma"], ["Kāds Cits", "Nodokļi"])
        + "<h2>Spriedzes</h2><p>Spriedžuproza.</p><h2>Neparasta</h2><p>Neparastaproza.</p>")
    html = build_daily_html(source, support_html="", contradictions=[{
        "id": 1, "politician_name": "Anna Bērziņa", "topic": "Nodokļi", "slug": "x", "has_photo": False,
        "badge_label": "b", "old_label": "o", "new_label": "n", "old_date_lv": "", "new_date_lv": "",
        "old_excerpt": "", "new_excerpt": "", "old_is_quote": False, "new_is_quote": False}])

    (words, links), (new_words, new_links) = _facts(source), _facts(html)
    lost = words - new_words - {"pozīcija"}
    assert not lost and links <= new_links, sorted(lost)
    assert "<b>" not in html
    # Virsraksta avots nav tas pats, kas pirmā nākamā saite, tāpēc tas ir nosaukts.
    assert f'Virsraksta avots: <a href="{A}">' in html
    soup = BeautifulSoup(html, "html.parser")
    assert soup.select_one(".brief-standfirst").get_text() == "Vadošā."
    assert soup.select_one(".brief-stories h3").get_text() == "Vai otrā?"


def test_row_text_after_a_removed_colon_starts_with_a_capital():
    """Kols pazūd kopā ar virsrakstu, tāpēc teksts rindā ir savs teikums (206 vecas rindas, 2026-12-24)."""
    html = build_daily_html(
        "<h2>Galvenais</h2><ul><li><strong>Strīds</strong>: ārlietu ministre iebilst.</li>"
        "<li><strong>Lidosta</strong> — airBaltic lido.</li></ul>")
    soup = BeautifulSoup(html, "html.parser")
    assert soup.select_one(".brief-standfirst + p").get_text() == "Ārlietu ministre iebilst."
    assert soup.select_one(".brief-stories .br-body").get_text() == "airBaltic lido."


@pytest.mark.parametrize("quoted", [True, False])
def test_contradiction_summary_is_shown_unless_it_repeats_both_quotes(quoted):
    old, new = "Mēs to nekad neatbalstīsim, un tas ir skaidri pateikts visiem.", "Mēs to tagad atbalstām, jo apstākļi ir mainījušies pavisam."
    card = {"id": 1, "politician_name": "A B", "topic": "T", "slug": "x", "has_photo": False, "badge_label": "b",
            "summary": f"Viņš teica: «{old}» Vēlāk: «{new}»" if quoted else "Viņš nostāju mainīja.",
            "context_note": "Apstākļi.", **{f"{s}_{k}": v for s, q in (("old", old), ("new", new)) for k, v in
                {"label": s, "date_lv": "", "is_quote": True, "excerpt": q + " Vēl viens teikums.",
                 "source": A, "source_domain": "a.lv"}.items()}}
    html = build_daily_html("<h2>Galvenais</h2><ul><li><strong>Z.</strong> T.</li></ul>", contradictions=[card])
    assert html.count(old[:-1]) == 1
    assert ("Viņš nostāju mainīja." in html) is not quoted
    assert "Apstākļi." in html and html.count(f'<a href="{A}">') == 2


def test_repeated_source_is_dropped_only_before_the_same_article():
    a, b = (f'(<a href="{u}">x.lv</a>)' for u in (A, B))
    html = collapse_repeated_sources(f"<p>Viens {a}. Divi {a}. Trīs {b}. Četri {a}.</p><p>Pieci {a}.</p>")
    assert html == f"<p>Viens. Divi {a}. Trīs {b}. Četri {a}.</p><p>Pieci {a}.</p>"


@pytest.mark.parametrize("galvenais", [
    "<p>Ievada rindkopa.</p><ul><li><strong>Ziņa</strong>. Teksts.</li></ul>",
    "<ul><li>Punkts bez trekna ievada.</li><li><strong>Ziņa</strong>. Teksts.</li></ul>",
])
def test_unknown_lead_format_is_left_as_written(galvenais):
    html = build_daily_html(f"<h2>Galvenais</h2>{galvenais}", visual_html="<img alt='x'>")
    assert galvenais in html
    assert "<details" not in html


def _pictures(db_path, content):
    db = get_db(db_path)
    try:
        return brief_vote_pictures(db, [{"note_type": "daily_brief", "slug": DAY, "content": content}])
    finally:
        db.close()


def _cited(*urls):
    links = " ".join(f"([titania.saeima.lv]({u}))" for u in urls)
    return f"# D\n\n## Galvenais\n\n- **Ziņa.** Teksts {links}.\n- **Cita.** Teksts.\n\n## Tālāk\n"


def test_vote_is_chosen_only_when_the_lead_leaves_no_doubt(db_path):
    # Steidzamība ir procedūra, tāpēc paliek viens saturisks balsojums.
    pictures, problems = _pictures(db_path, _cited(URGENCY, VOTE))
    assert "Likums (1/Lp15), 1.lasījums" in pictures[DAY] and not problems

    db = get_db(db_path)
    _add_vote(db, 3, "https://titania.saeima.lv/v/3", "Likums (1/Lp15), 2.lasījums", _hall()[0])
    db.commit()
    db.close()
    assert _pictures(db_path, _cited(VOTE, "https://titania.saeima.lv/v/3")) == ({}, [])
    assert _pictures(db_path, _cited(URGENCY)) == ({}, [])

    db = get_db(db_path)
    _add_vote(db, 4, "https://titania.saeima.lv/v/4", "Par priekšlikumu Nr.23. Likums (2/Lp15)", _hall()[0])
    db.commit()
    db.close()
    assert _pictures(db_path, _cited("https://titania.saeima.lv/v/4")) == ({}, [])


def test_bad_marker_is_reported_and_unknown_seats_get_no_faction(db_path):
    pictures, problems = _pictures(db_path, _cited() + "<!-- BALSOJUMS: 999 | x -->")
    assert not pictures and "999" in problems[0]
    pictures, problems = _pictures(db_path, "<!-- BALSOJUMS #1 | x -->")
    assert not pictures and len(problems) == 1

    db = get_db(db_path)
    db.execute("DELETE FROM saeima_individual_votes WHERE vote_id = 2 AND deputy_name = 'C0'")
    db.commit()
    db.close()
    html = _pictures(db_path, _cited(VOTE))[0][DAY]
    assert re.search(r'<th scope="row">BB</th><td class="is-zero">–</td><td>40</td><td class="is-zero">–</td>', html)
    assert re.search(r'<th scope="row">Bez ieraksta</th>.*?<td>5</td></tr>', html)


def test_homepage_seats_never_appear_without_saying_what_was_voted(db_path):
    """«55 par» blakus virsrakstam bez paraksta lasītos kā balsojums par pašu ziņu."""
    db = get_db(db_path)
    post = {"note_type": "daily_brief", "slug": DAY, "content": "<!-- BALSOJUMS: 1 | Saeima likumu pieņēma. -->"}
    html = brief_vote_seats(db, post)
    db.close()
    assert html.count("<circle") == 100
    assert html.endswith("<p>Saeima likumu pieņēma.</p>")
    assert "<title>" not in html and "<a " not in html  # kartīte pati ir saite


def test_background_and_tensions_move_into_their_topics():
    """Fons un spriedzes bija aizvērtās rindās bez satura nosaukuma, un spriedze atkārtoja pozīciju.

    Kļūmes: pazūd pozīcija, ko pārnes no «Pārējās tēmas»; spriedze piesaistās cita cilvēka
    pozīcijai no tā paša raksta; spriedze bez savas pozīcijas pazūd kopā ar sadaļu.
    """
    def table(heads, *rows):
        return ("<table><thead><tr>" + "".join(f"<th>{h}</th>" for h in heads) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>")

    a, b = f'<a href="{A}">a.lv</a>', f'<a href="{B}">b.lv</a>'
    heads = ["Tips", "Avots", "Mērķis", "Tēma", "Apraksts", "Saite"]
    html = build_daily_html(
        "<h2>Galvenās tēmas</h2><h3>Droni (1 pozīcija)</h3>"
        + table(["Politiķis", "Partija", "Pozīcija", "Avots"], ["Jānis Ozols", "AS", "Par droniem.", a])
        + "<h3>Pārējās tēmas (3 pozīcijas)</h3>"
        + table(["Politiķis", "Partija", "Tēma", "Pozīcija", "Avots"],
                ["Anna Ozola", "JV", "Vide", "Par mežu.", a], ["Anna Ozola", "JV", "Vide", "Par upi.", b],
                ["Jānis Ozols", "AS", "Sports", "Par sportu.", b])
        + '<h2>Papildu konteksts</h2><div class="context-box"><div class="context-label">Vide</div>'
          "<p><strong>Mežu plāns</strong></p></div>"
        + '<div class="context-box"><div class="context-label">Tieslietas</div><p><strong>Tiesnešu algas</strong></p></div>'
        + "<h2>Spriedzes</h2>" + table(
            heads, ["spriedze", "Anna Ozola (Jaunā Vienotība)", "Jānis Ozols (AS)", "Vide", "Atstāsts.", a],
            ["uzbrukums", "Kāds Cits (PRO)", "Anna Ozola (JV)", "Droni", "Paliek aprakstā.", b]))
    page = BeautifulSoup(html, "html.parser")
    rows = {r.select_one(".br-t").get_text(): r for r in page.select(".brief-topics .brief-row")}
    assert list(rows) == ["Vide", "Droni", "Tieslietas", "Pārējās tēmas"]
    assert [r.select_one(".br-n").get_text() if r.select_one(".br-n") else "" for r in rows.values()] == ["2", "1", "", "1"]
    vide = [li.get_text(" ", strip=True) for li in rows["Vide"].select(".bp-said li")]
    assert vide == ["→ Vērsts pret: Jānis Ozols Par mežu. a.lv", "Par upi. b.lv"]
    assert [n.get_text() for n in rows["Pārējās tēmas"].select(".bp-name")] == ["Jānis Ozols"]
    assert "Mežu plāns" in rows["Vide"].select_one(".context-box").get_text()
    assert rows["Tieslietas"].select_one("summary .br-note").get_text() == "Tiesnešu algas"
    assert not rows["Droni"].select(".bp-to") and "Paliek aprakstā." in rows["Droni"].select_one(".br-tension").get_text()
    assert "Atstāsts." not in html and "Plašāk" not in html


def test_same_surnames_and_organizations_stay_distinguishable():
    names = ["Jānis Ozols", "Pēteris Ozols", "Anna Liepa", "Latvijas Banka", "Darba devēju konfederācija"]
    assert _short_names(names, {"Latvijas Banka": {"organization": True}}) == [
        "J. Ozols", "P. Ozols", "Liepa", "Latvijas Banka", "Darba devēju konfederācija"]


def test_brief_list_opens_whole_months_until_enough_are_visible():
    from src.render.dashboard import _post_months

    posts = ([{"date": f"2027-01-{d:02d}"} for d in range(3, 0, -1)]
             + [{"date": "2026-12-28 — 2027-01-03"}]
             + [{"date": f"2026-12-{d:02d}"} for d in range(31, 0, -1)] + [{"date": "2026-11-30"}])
    months = _post_months(posts)
    assert [(m["name"], len(m["posts"]), m["open"]) for m in months] == [
        ("2027. gada janvāris", 4, True), ("2026. gada decembris", 31, True), ("2026. gada novembris", 1, False)]


@pytest.mark.parametrize(("title", "parts"), [
    ("Minimumu tomēr neiesaldēs, atvieglojumu plāno celt",
     ["Minimumu tomēr neiesaldēs,", "atvieglojumu plāno celt"]),
    ("Rinkēvičs, Sprūds, Siliņa saskaņo līniju", []),  # uzskaitījums
    ("Siliņa demisionē, jauns kodols apspriešanā", []),  # īsa pirmā daļa
    ("Valdība <b>nolemj</b> tagad, Saeima balso vēlāk", ["Valdība <b>nolemj</b> tagad,", "Saeima balso vēlāk"]),
])
def test_two_part_headline_breaks_at_the_comma(title, parts):
    h1 = BeautifulSoup(f"<h1>{headline_clauses(title)}</h1>", "html.parser").h1
    assert h1.get_text() == title
    assert [s.get_text() for s in h1.select("span")] == parts
