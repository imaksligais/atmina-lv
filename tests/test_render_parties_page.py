"""Partijas lapa no īstā renderētāja: ko lasītājs redz un ko tā NEDRĪKST apgalvot.

Nosauktās kļūmes (2026-12-28, visas dzīvajā vietnē):
(1) «Pēdējā aktivitāte» rādīja svešu cilvēku tvītus blakus politiķa vārdam;
(2) partijas balsojumi tika skaitīti pēc ŠODIENAS biedriem — MMN 50 «balsojumi»
    bija viena cilvēka balsis no laika citā frakcijā;
(3) partiju saraksta filtrs meklēja veco `.filter-bar` un neko nefiltrēja;
(4) cilnes skaitlis bija saraksta LIMIT, ne kopskaits.
"""

from __future__ import annotations

import re

import pytest

from src.db import get_db, init_db
from src.render import parties as parties_mod
from src.saeima.schema import init_saeima_tables
from tests.test_render_parties_slug import _env

STRANGER = "Svešinieka apvainojums politiķim"


@pytest.fixture
def out(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    init_db(path)
    init_saeima_tables(path)
    db = get_db(path)
    db.executescript(f"""
        INSERT INTO parties (id,name,short_name,coalition_status) VALUES
          (1,'Pirmā partija','PP','coalition'), (2,'Otrā/Partija','OP-X','opposition'),
          (3,'Bez frakcijas','BF','not_in_saeima');
        INSERT INTO tracked_politicians (id,name,party,role,relationship_type) VALUES
          (1,'Anna Aktīvā','Pirmā partija','Saeimas deputāte, bijusī satiksmes ministre','tracked'),
          (2,'Zane Premjere','Pirmā partija','Ministru prezidente','tracked'),
          (3,'Juris Pārbēdzējs','BF','Bijušais Saeimas deputāts','tracked');
        INSERT INTO documents (id,platform,source_url,content,content_hash,scraped_at,published_at)
          VALUES (1,'x_mention','https://x.com/svess/1','{STRANGER}','h1','2026-12-27 10:00:00','2026-12-27T10:00:00+00:00'),
                 (2,'twitter','https://x.com/svess/2','{STRANGER}','h2','2026-12-27 10:00:00','2026-12-27T10:00:00+00:00');
        INSERT INTO document_politicians (document_id,politician_id,role)
          VALUES (1,1,'mention_target'), (2,1,'mentioned');
    """)
    # 53 balsojumi (virs saraksta griestiem) + viena klātbūtnes reģistrācija (id 99).
    for i in [*range(1, 54), 99]:
        db.execute("INSERT INTO saeima_votes (id,motif,summary,vote_date,vote_time,url,result) "
                   "VALUES (?,?,?,?,?,?,?)",
                   (i, "m", f"Jautājums {i}", "2026-12-17", f"10:{i % 60:02d}:00", f"https://e.lv/{i}", "Noraidīts"))
        for pid, name, faction, vote in (
            (1, "Anna Aktīvā", "PP", "Atturas"),
            (None, "Neizsekots Deputāts", "PP", "Nebalsoja"),
            (3, "Juris Pārbēdzējs", "OP/X", "Pret"),
        ):
            db.execute("INSERT INTO saeima_individual_votes (vote_id,politician_id,deputy_name,faction,vote) "
                       "VALUES (?,?,?,?,?)", (i, pid, name, faction, "Reģistrējies" if i == 99 else vote))
    for i in range(40):
        db.execute("INSERT INTO claims (opponent_id,topic,stance,source_url,stated_at,claim_type) "
                   "VALUES (1,?,?,?,?,'position')",
                   ("Izglītība", f"Nostāja {i}", f"https://e.lv/c{i}", f"2026-11-{i % 28 + 1:02d}"))
    db.commit()
    doc = {"source_url": "https://e.lv", "cvk_updated_at": "2026-10-16 14:11", "provisional": False,
           "precincts_counted": 1, "precincts_total": 1, "eligible_voters": 2, "voted": 1,
           "turnout_percent": 50.0, "seats_total": 100,
           "lists": [{"list_nr": 1, "cvk_name": "PP", "votes": 900, "percent": 35.0, "seats": 60, "party_id": 1},
                     {"list_nr": 2, "cvk_name": "OP", "votes": 500, "percent": 20.0, "seats": 40, "party_id": 2},
                     {"list_nr": 3, "cvk_name": "BF", "votes": 9, "percent": 1.0, "seats": 0, "party_id": 3}]}
    monkeypatch.setattr(parties_mod, "load_election_results", lambda *a, **k: doc)
    monkeypatch.setattr(parties_mod.og_render, "render_og_images", lambda *a, **k: 0)
    site = tmp_path / "out"
    site.mkdir()
    parties_mod.render_parties(_env(), db, site, parties_mod._fetch_parties_page(db))
    db.close()
    return site


def _read(out, slug):
    return (out / "partijas" / f"{slug}.html").read_text(encoding="utf-8")


def _tab_n(html, tab):
    m = re.search(rf'data-tab="{tab}">.*?profile-stat-value">([^<]+)<', html, re.S)
    return re.sub(r"\D", "", m.group(1)) if m else None


def test_strangers_posts_are_not_shown_as_party_activity(out):
    assert STRANGER not in _read(out, "pp")


def test_votes_belong_to_the_faction_at_vote_time(out):
    pp, op, bf = _read(out, "pp"), _read(out, "op-x"), _read(out, "bf")
    # Neizsekots frakcijas deputāts skaitās; klātbūtne — ne; skaitlis nav LIMIT.
    assert _tab_n(pp, "balsojumi") == "53"
    votes = pp.split('id="tab-balsojumi"')[1].split('id="tab-')[0]
    assert "#vote-99" not in votes
    row = votes.split('#vote-53"')[1].split("</tr>")[0]
    assert re.findall(r'class="pty-n[^"]*">(\d+)<', row) == ["0", "0", "1", "1"]
    # «OP-X» partijai pieder «OP/X» frakcijas balsis, arī ja balsotājs tagad ir citur.
    assert _tab_n(op, "balsojumi") == "53"
    # Bijušā biedra balsis citā frakcijā nav šīs partijas balsojumi.
    assert _tab_n(bf, "balsojumi") is None


@pytest.mark.parametrize("motif,result,expected", [
    # 8887/8888: viens un tas pats līgums, bet otrais ir tikai par termiņu.
    ("Par Konvenciju (466/Lp14), 1.lasījums", "Pieņemts", "1. lasījums · Pieņemts"),
    ("Par priekšlikumu iesniegšanas termiņu 17.01.2027. Par Konvenciju (466/Lp14), 1.lasījums",
     "Noraidīts", "Par priekšlikumu iesniegšanas termiņu 17.01.2027 · Noraidīts"),
    ("Par priekšlikumu Nr.2. Grozījumi likumā (1/Lp15), 2.lasījums, steidzams", "Noraidīts",
     "Par priekšlikumu Nr. 2 · Noraidīts"),
    ("Grozījumi likumā (1/Lp15), 2.lasījums, steidzams", "Likums", "2. lasījums · Pieņemts likums"),
    ("Par likumprojekta Grozījumi (2/Lp14), 1.lasījums iekļaušanu Saeimas sēdes darba kārtībā",
     "Pieņemts", "Par iekļaušanu sēdes darba kārtībā · Pieņemts"),
    ("Par ievēlēšanu komisijā (3/Lm15)", "Paziņojums", ""),
])
def test_vote_row_says_what_was_decided(motif, result, expected):
    assert parties_mod._vote_decision(motif, result) == expected


def test_position_count_is_total_and_rest_is_linked(out):
    pp = _read(out, "pp")
    assert _tab_n(pp, "pozicijas") == "40"
    shown = pp.count("Nostāja ")
    assert 0 < shown < 40
    assert "../pozicijas.html?partija=Pirm%C4%81%20partija" in pp


def test_leader_first_and_former_minister_is_not_government(out):
    pp = _read(out, "pp")
    assert pp.index("Zane Premjere") < pp.index("Anna Aktīvā")
    gov = pp.split("Valdībā")[1].split("</ul>")[0]
    assert "Zane Premjere" in gov and "Anna Aktīvā" not in gov


def test_seats_are_drawn_from_the_result(out):
    assert _read(out, "pp").count('class="pty-seat is-own"') == 60
    assert _read(out, "op-x").count('class="pty-seat is-own"') == 40
    bf = _read(out, "bf")
    assert "pty-seat" not in bf and "zem 5" in bf


def test_index_filter_hides_other_cards(out):
    import shutil

    from playwright.sync_api import sync_playwright

    from src.render._common import ASSETS_DIR

    (out / "assets").mkdir(exist_ok=True)
    for f in ("ptv1.js", "style.css"):
        shutil.copy(ASSETS_DIR / f, out / "assets" / f)
    html = (out / "partijas.html").read_text(encoding="utf-8")
    assert "līdz jaunās valdības apstiprināšanai" not in html
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto((out / "partijas.html").as_uri())
        seen = {}
        for f in ("coalition", "opposition", "not_in_saeima", "all"):
            page.click(f'button[data-filter="{f}"]')
            seen[f] = page.locator(".party-card:visible").count()
        browser.close()
    assert seen == {"coalition": 1, "opposition": 1, "not_in_saeima": 1, "all": 3}
