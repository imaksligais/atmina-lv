"""Phase 1B-i — _fetch_bills, _fetch_bill_detail, _generate_bill_pages."""

import os
import re
import sqlite3
import tempfile
from pathlib import Path

import pytest

from src.db import init_db, get_db
from src.saeima import init_saeima_bills, init_saeima_tables, upsert_bill, append_bill_stage
from src.render._orchestrator import _make_env


def _safe_unlink(path):
    try:
        os.unlink(path)
    except PermissionError:
        pass


@pytest.fixture
def db_with_bills(tmp_path):
    """SQLite ar 2 Lp14 + 1 Lm14 + 1 P14 fixture bills, kuriem ir stages."""
    fd, path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    # Bill 1: Lp14, full lifecycle (4 stages)
    bid1 = upsert_bill(path, "1315/Lp14", "Grozījumi Aizsardzības likumā", "Lp14",
                       institutional_submitter="Ministru kabinets", topic="Aizsardzība un drošība")
    append_bill_stage(path, bid1, "iesniegts", None, "2026-02-10")
    append_bill_stage(path, bid1, "1.lasījums", "pieņemts", "2026-03-05")
    append_bill_stage(path, bid1, "2.lasījums", "pieņemts", "2026-04-01")
    append_bill_stage(path, bid1, "3.lasījums", "pieņemts", "2026-04-23")
    # Bill 2: Lp14, only 2 stages (jaunāks)
    bid2 = upsert_bill(path, "1098/Lp14", "Iepirkumu vienkāršošana", "Lp14",
                       topic="Valsts pārvalde")
    append_bill_stage(path, bid2, "iesniegts", None, "2026-04-15")
    append_bill_stage(path, bid2, "1.lasījums", "noraidīts", "2026-04-25")
    # Bill 3: Lm14
    bid3 = upsert_bill(path, "952/Lm14", "Tiesneša iecelšana — Anna Bērziņa", "Lm14")
    append_bill_stage(path, bid3, "tiesneša_amats", "pieņemts", "2026-04-20")
    # Bill 4: P14 — paziņojums
    bid4 = upsert_bill(path, "127/P14", "Paziņojums par dronu uzbrukumiem", "P14")
    append_bill_stage(path, bid4, "iesniegts", None, "2026-04-22")
    append_bill_stage(path, bid4, "paziņojuma_balsojums", "pieņemts", "2026-04-25")
    yield path
    _safe_unlink(path)


def test_fetch_bills_shape(db_with_bills):
    from src.render.bills import _fetch_bills
    db = get_db(db_with_bills)
    bills = _fetch_bills(db)
    db.close()
    assert len(bills) == 4
    b1 = next(b for b in bills if b["document_nr"] == "1315/Lp14")
    assert b1["slug"] == "1315-lp14"
    assert b1["bill_type"] == "Lp14"
    assert b1["title"] == "Grozījumi Aizsardzības likumā"
    assert b1["topic"] == "Aizsardzība un drošība"
    assert b1["current_stage"] == "3.lasījums"
    assert b1["current_status"] == "pieņemts"
    assert b1["stage_count"] == 4
    assert b1["institutional_submitter"] == "Ministru kabinets"
    assert b1["submitter_count"] == 0  # nekāda junction rinda fixture'ā


def test_fetch_bills_sort_by_last_updated_desc(db_with_bills):
    from src.render.bills import _fetch_bills
    db = get_db(db_with_bills)
    bills = _fetch_bills(db)
    db.close()
    timestamps = [b["last_updated_at"] for b in bills]
    assert timestamps == sorted(timestamps, reverse=True), \
        f"Bills must be ordered newest-first; got {timestamps}"


def test_fetch_bill_detail_full_lp14(db_with_bills):
    from src.render.bills import _fetch_bill_detail, _fetch_bills
    db = get_db(db_with_bills)
    bills = _fetch_bills(db)
    bid = next(b["id"] for b in bills if b["document_nr"] == "1315/Lp14")
    detail = _fetch_bill_detail(db, bid)
    db.close()
    assert detail["document_nr"] == "1315/Lp14"
    assert detail["slug"] == "1315-lp14"
    assert len(detail["stages"]) == 4
    assert detail["stages"][0]["stage_name"] == "Nodošana komisijām"
    assert detail["stages"][-1]["stage_name"] == "3. lasījums"
    assert detail["stages"][-1]["stage_result"] == "pieņemts"
    assert detail["submitters_individual"] == []  # fixture'ā nav junction
    assert detail["amendment_authors"] == []
    # Saite no document_nr, ne no balsojuma (2026-10-20: 87 lapām tās nebija,
    # 1056/Lm14 rādīja kopīgā balsojuma Lp dokumentu).
    assert detail["external_document_url"] == (
        "https://titania.saeima.lv/LIVS14/saeimalivs14.nsf/webSasaiste"
        "?OpenView&restricttocategory=1315/Lp14")


def test_fetch_bill_detail_handles_missing_summary(db_with_bills):
    from src.render.bills import _fetch_bill_detail, _fetch_bills
    db = get_db(db_with_bills)
    bills = _fetch_bills(db)
    bid = next(b["id"] for b in bills if b["document_nr"] == "1098/Lp14")
    detail = _fetch_bill_detail(db, bid)
    db.close()
    assert detail["summary"] is None
    assert len(detail["stages"]) == 2


def test_fetch_bill_detail_returns_none_for_missing_id(db_with_bills):
    from src.render.bills import _fetch_bill_detail
    db = get_db(db_with_bills)
    detail = _fetch_bill_detail(db, 99999)
    db.close()
    assert detail is None


def test_fetch_bill_with_individual_submitter(db_with_bills):
    from src.render._common import _slugify
    from src.render.bills import _fetch_bill_detail, _fetch_bills
    db = get_db(db_with_bills)
    # Add politician
    db.execute("""
        INSERT INTO tracked_politicians (name, party)
        VALUES (?, ?)
    """, ("Maija Armaņeva", "Progresīvie"))
    pid = db.execute("SELECT id FROM tracked_politicians WHERE name=?",
                     ("Maija Armaņeva",)).fetchone()["id"]
    # Find bill 1315/Lp14
    bid = db.execute("SELECT id FROM saeima_bills WHERE document_nr='1315/Lp14'").fetchone()["id"]
    # Link via junction
    db.execute("""
        INSERT INTO saeima_bill_politicians (bill_id, politician_id, role)
        VALUES (?, ?, ?)
    """, (bid, pid, "submitter"))
    db.commit()

    # Verify count surfaces
    bills = _fetch_bills(db)
    target = next(b for b in bills if b["id"] == bid)
    assert target["submitter_count"] == 1

    # Verify detail shape
    detail = _fetch_bill_detail(db, bid)
    db.close()
    assert len(detail["submitters_individual"]) == 1
    s = detail["submitters_individual"][0]
    assert s["name"] == "Maija Armaņeva"
    assert s["party"] == "Progresīvie"
    assert s["slug"] == _slugify("Maija Armaņeva")


def test_likumprojekts_template_renders_lp14(db_with_bills):
    from src.render.bills import _fetch_bill_detail, _fetch_bills

    db = get_db(db_with_bills)
    bid = next(b["id"] for b in _fetch_bills(db) if b["document_nr"] == "1315/Lp14")
    bill = _fetch_bill_detail(db, bid)
    db.close()

    env = _make_env()
    env.filters["lv_date"] = lambda s: s  # naive pass-through testam
    template = env.get_template("likumprojekts.html.j2")
    html = template.render(bill=bill)

    assert "1315/Lp14" in html
    assert "Grozījumi Aizsardzības likumā" in html
    assert "14. Saeima · Likumprojekts" in html  # pagehead-kicker conditional
    assert "1. lasījums" in html
    assert "3. lasījums" in html
    assert "Ministru kabinets" in html
    assert 'class="bill-detail-timeline"' in html

    # Saeimas iznākums glabājas ar lielo burtu («Pieņemts», «Likums») — 2026-10-20
    # visas atzīmes bija pelēkas, jo veidne salīdzināja ar 'pieņemts'.
    bill["stages"][-1]["stage_result"] = "Likums"
    bill["stages"][0]["stage_result"] = "Noraidīts"
    html = template.render(bill=bill)
    assert 'class="badge badge-green">Likums<' in html
    assert 'class="badge badge-red">Noraidīts<' in html


def test_likumprojekts_template_renders_lm14(db_with_bills):
    from src.render.bills import _fetch_bill_detail, _fetch_bills

    db = get_db(db_with_bills)
    bid = next(b["id"] for b in _fetch_bills(db) if b["document_nr"] == "952/Lm14")
    bill = _fetch_bill_detail(db, bid)
    db.close()

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("likumprojekts.html.j2")
    html = template.render(bill=bill)

    assert "14. Saeima · Lēmuma projekts" in html
    assert "lēmums par tiesneša amatu" in html and "tiesneša_amats" not in html
    assert "1. lasījums" not in html  # Lm14 doesn't use lasījumi


def test_likumprojekts_template_renders_p14(db_with_bills):
    from src.render.bills import _fetch_bill_detail, _fetch_bills

    db = get_db(db_with_bills)
    bid = next(b["id"] for b in _fetch_bills(db) if b["document_nr"] == "127/P14")
    bill = _fetch_bill_detail(db, bid)
    db.close()

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("likumprojekts.html.j2")
    html = template.render(bill=bill)

    assert "14. Saeima · Pieprasījums" in html
    # autoescape kā īstajā lapā: & atribūtā ir &amp;
    assert "saeimalivs_lmp.nsf/webSasaiste?OpenView&amp;restricttocategory=127/P14" in html
    assert "Nodošana komisijām" in html
    assert "balsojums par pieprasījumu" in html
    assert "1. lasījums" not in html


def test_likumprojekts_template_empty_submitters_state(db_with_bills):
    """Iesniedzējs trūkst mūsu datos (209 no 529, 2026-12-28), ne Saeimā — tā arī jāsaka."""
    from src.render.bills import _fetch_bill_detail, _fetch_bills

    db = get_db(db_with_bills)
    # Bill 1098/Lp14 fixture has no institutional_submitter and no individual submitters
    bid = next(b["id"] for b in _fetch_bills(db) if b["document_nr"] == "1098/Lp14")
    bill = _fetch_bill_detail(db, bid)
    db.close()

    # Sanity check fixture state
    assert bill["institutional_submitter"] is None
    assert bill["submitters_individual"] == []

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("likumprojekts.html.j2")
    html = template.render(bill=bill)

    assert "Mūsu datos iesniedzēja nav" in html


def test_likumprojekts_template_empty_stages_state(db_with_bills):
    """Bill bez stadijām renders 'Stadijas nav reģistrētas' empty state."""
    from src.render.bills import _fetch_bill_detail
    from src.saeima import upsert_bill

    # Add a brand-new bill with NO stages to the fixture
    db = get_db(db_with_bills)
    upsert_bill(db_with_bills, "999/Lp14", "Tests bez stadijām", "Lp14")
    bid = db.execute("SELECT id FROM saeima_bills WHERE document_nr=?", ("999/Lp14",)).fetchone()["id"]
    bill = _fetch_bill_detail(db, bid)
    db.close()

    # Sanity check fixture state
    assert bill["stages"] == []

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("likumprojekts.html.j2")
    html = template.render(bill=bill)

    assert "Stadijas nav reģistrētas" in html


def test_fetch_votes_includes_bill_slug_when_linked(db_with_bills, tmp_path):
    """_fetch_votes patch — votes ar bill_id iegūst bill_slug; bez bill_id → None."""
    from src.render.bills import _fetch_bills
    from src.render.votes import _fetch_votes
    db = get_db(db_with_bills)
    bills = _fetch_bills(db)
    bid = next(b["id"] for b in bills if b["document_nr"] == "1315/Lp14")
    db.execute("""
        INSERT INTO saeima_votes (motif, vote_date, result, document_nr, bill_id)
        VALUES (?, ?, ?, ?, ?)
    """, ("Test motif (1315/Lp14)", "2026-03-05", "Pieņemts", "1315/Lp14", bid))
    db.execute("""
        INSERT INTO saeima_votes (motif, vote_date, result, document_nr)
        VALUES (?, ?, ?, ?)
    """, ("Procedurāls", "2026-04-01", "Pieņemts", None))
    db.commit()
    db.close()

    db = get_db(db_with_bills)
    votes = _fetch_votes(db)
    db.close()
    linked = next(v for v in votes if v["motif"] == "Test motif (1315/Lp14)")
    proc = next(v for v in votes if v["motif"] == "Procedurāls")
    assert linked["bill_slug"] == "1315-lp14"
    assert proc["bill_slug"] is None


def test_bill_card_macro_renders_required_elements(db_with_bills):
    from src.render.bills import _fetch_bills

    db = get_db(db_with_bills)
    bills = _fetch_bills(db)
    db.close()
    bill = next(b for b in bills if b["document_nr"] == "1315/Lp14")

    env = _make_env()
    template_str = """
    {% from "_bill_card.html.j2" import bill_card %}
    {{ bill_card(bill) }}
    """
    html = env.from_string(template_str).render(bill=bill)
    assert "1315/Lp14" in html
    assert "Grozījumi Aizsardzības likumā" in html
    assert 'class="bill-card"' in html
    assert 'href="likumprojekti/1315-lp14.html"' in html
    assert 'data-topic="Aizsardzība un drošība"' in html
    assert 'data-bill-type="Lp14"' in html
    assert 'data-status="pieņemts"' in html


def test_bill_card_badge_class_is_kind_not_convocation(db_with_bills):
    """Failure caught: a `1/Lp15` card gets `bill-pill-lp15`, which no CSS rule
    styles — the badge silently loses its colour once the 15th Saeima convenes.
    The class must come from the bill KIND (lp/lm/p), and style.css must style it."""
    from src.render.bills import _fetch_bills

    upsert_bill(db_with_bills, "1/Lp15", "Grozījumi Saeimas kārtības rullī", "Lp15")
    db = get_db(db_with_bills)
    bills = {b["document_nr"]: b for b in _fetch_bills(db)}
    db.close()

    env = _make_env()
    tmpl = env.from_string('{% from "_bill_card.html.j2" import bill_card %}{{ bill_card(bill) }}')
    for nr, kind in (("1/Lp15", "lp"), ("1315/Lp14", "lp"), ("952/Lm14", "lm"), ("127/P14", "p")):
        html = tmpl.render(bill=bills[nr])
        assert f'class="badge bill-pill-{kind}"' in html, nr

    css = Path("assets/style.css").read_text(encoding="utf-8")
    for kind in ("lp", "lm", "p"):
        assert f".bill-pill-{kind} " in css, kind


def test_vote_card_bill_link_rendered_client_side():
    """The vote row → likumprojekti/<slug>.html internal link.

    Option-2 (2026-07-17) deleted the SSR vote cards; the vote list is now
    rendered entirely client-side by assets/bmv1.js::linksHtml, which
    emits the bill link from the compact matrix JSON's `bsl` (bill slug) field.
    The template no longer carries this link, so coverage moves to bmv1.js.
    """
    from pathlib import Path

    js = Path("assets/bmv1.js").read_text(encoding="utf-8")
    # linksHtml builds the internal bill link when a vote carries a slug.
    assert '"likumprojekti/' in js or "'likumprojekti/" in js


def test_generate_bill_pages_emits_correct_count(db_with_bills, tmp_path):
    from src.render.bills import _generate_bill_pages

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    output_dir = tmp_path / "out"
    output_dir.mkdir()

    db = get_db(db_with_bills)
    _generate_bill_pages(db, env, output_dir)
    db.close()

    bills_dir = output_dir / "likumprojekti"
    files = sorted(p.name for p in bills_dir.iterdir())
    # Fixture: 4 bills (1315/Lp14, 1098/Lp14, 952/Lm14, 127/P14)
    assert files == ["1098-lp14.html", "127-p14.html", "1315-lp14.html", "952-lm14.html"]


def test_generate_bill_pages_uses_slug_filename(db_with_bills, tmp_path):
    from src.render.bills import _generate_bill_pages

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    output_dir = tmp_path / "out"
    output_dir.mkdir()

    db = get_db(db_with_bills)
    _generate_bill_pages(db, env, output_dir)
    db.close()

    target = output_dir / "likumprojekti" / "1315-lp14.html"
    assert target.exists()
    content = target.read_text(encoding="utf-8")
    assert "1315/Lp14" in content
    assert "Grozījumi Aizsardzības likumā" in content


def test_sitemap_includes_bills_urls(db_with_bills, tmp_path):
    from src.render import _generate_sitemap
    from src.render.bills import _fetch_bills

    db = get_db(db_with_bills)
    bills = _fetch_bills(db)
    db.close()

    output_dir = tmp_path / "out"
    output_dir.mkdir()

    _generate_sitemap(
        atmina_dir=output_dir,
        politicians=[],
        parties=[],
        blog_posts=[],
        analyses=[],
        bills=bills,
    )

    sitemap = (output_dir / "sitemap.xml").read_text(encoding="utf-8")
    assert "likumprojekti/1315-lp14.html" in sitemap
    assert "likumprojekti/952-lm14.html" in sitemap
    assert "likumprojekti/127-p14.html" in sitemap


def test_likumprojekts_template_renders_lp15_kicker(tmp_path):
    from src.render.bills import _fetch_bill_detail

    fd, path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    bid = upsert_bill(path, "1/Lp15", "Grozījumi Pievienotās vērtības nodokļa likumā", "Lp15")
    append_bill_stage(path, bid, "iesniegts", None, "2026-11-20")

    db = get_db(path)
    bill = _fetch_bill_detail(db, bid)
    db.close()
    _safe_unlink(path)

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    html = env.get_template("likumprojekts.html.j2").render(bill=bill)

    assert "15. Saeima · Likumprojekts" in html
    assert "14. Saeima" not in html


def test_unfinished_bill_of_the_previous_saeima_is_not_in_progress(db_with_bills):
    """Kļūme (28.12.2026.): 1558/Lp14 lapā bija «Statuss: procesā» divus mēnešus pēc
    14. Saeimas beigām. Kārtības ruļļa 39. pants: jaunā Saeima turpina tikai ar lēmumu."""
    from src.render.bills import _fetch_bill_detail, _fetch_bills

    old = upsert_bill(db_with_bills, "1558/Lp14", "Grozījums Latvijas Republikas Satversmē", "Lp14")
    append_bill_stage(db_with_bills, old, "iesniegts", "Nod. kom.", "2026-10-01")
    new = upsert_bill(db_with_bills, "51/Lp15", "Grozījumi Latvijas Republikas Satversmē", "Lp15")
    append_bill_stage(db_with_bills, new, "iesniegts", "Nod. kom.", "2026-12-10")
    # Šo 15. Saeima turpina: vecā lapa ved uz jauno numuru un otrādi. 72/Lp15 priekšteča DB nav.
    for nr, bt in (("1455/Lp14", "Lp14"), ("47/Lp15", "Lp15"), ("72/Lp15", "Lp15"), ("1063/Lp14", "Lp14")):
        bid = upsert_bill(db_with_bills, nr, "Grozījumi Filmu likumā", bt)
        append_bill_stage(db_with_bills, bid, "1.lasījums", "Pieņemts", "2026-09-17")
    # Jauns numurs vēl nav turpinājums: 1063/Lp14 → 104/Lp15 «Nav izskatāms».
    for nr, bt, stage, result in (("104/Lp15", "Lp15", "1.lasījums", "Nav izskatāms"),
                                  ("1257/Lp14", "Lp14", "3.lasījums", "Iekļauts 1189/Lp14")):
        append_bill_stage(db_with_bills, upsert_bill(db_with_bills, nr, "Grozījumi Konkurences likumā", bt),
                          stage, result, "2026-12-21", stage_kind="decision")
    db = get_db(db_with_bills)
    db.executemany("UPDATE saeima_bills SET continues_nr=? WHERE document_nr=?", [
        ("1455/Lp14", "47/Lp15"), ("170/Lp14", "72/Lp15"), ("1063/Lp14", "104/Lp15")])
    pages = {r["document_nr"]: _fetch_bill_detail(db, r["id"])
             for r in db.execute("SELECT id, document_nr FROM saeima_bills").fetchall()}
    cards = {b["document_nr"]: (b["bucket"], b["card_status"]) for b in _fetch_bills(db)}
    db.close()
    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    html = {nr: env.get_template("likumprojekts.html.j2").render(bill=b) for nr, b in pages.items()}

    assert "procesā" not in html["1558/Lp14"]
    assert "palicis 14. Saeimā" in html["1558/Lp14"]
    assert "15. Saeima šo likumprojektu nav turpinājusi" in html["1558/Lp14"]
    assert "39. pants" in html["1558/Lp14"]
    assert "procesā" in html["51/Lp15"]
    assert "39. pants" not in html["51/Lp15"]
    assert "jauns numurs 47/Lp15" in html["1455/Lp14"]
    assert 'href="47-lp15.html"' in html["1455/Lp14"]
    assert "nav turpinājusi" not in html["1455/Lp14"]
    assert 'href="1455-lp14.html"' in html["47/Lp15"]
    assert "restricttocategory=170/Lp14" in html["72/Lp15"]
    for nr in ("1063/Lp14", "104/Lp15"):
        assert "15. Saeima šo likumprojektu nav turpinājusi" in html[nr] and "procesā" not in html[nr]
    assert "restricttocategory=1189/Lp14" in html["1257/Lp14"]
    assert "nav turpinājusi" not in html["1257/Lp14"]
    # Joslā katrs projekts vienreiz: turpinātais ar jauno numuru, neturpinātais ar veco.
    assert cards["1455/Lp14"] == ("", "jauns numurs 47/Lp15")
    assert cards["47/Lp15"][0] == "pec1"
    assert cards["1063/Lp14"] == ("palika", "palika 14. Saeimā · 1. lasījums")
    assert cards["104/Lp15"][0] == "" and cards["1257/Lp14"][0] == ""


def test_backfill_sentinel_summary_not_shown_on_bill_page(db_with_bills, tmp_path):
    """2026-10-09: 20 likumprojektu lapas rādīja iekšējo marķieri «Kopsavilkums
    nav pieejams — historic backfill 2026-05-26» kā kopsavilkumu."""
    from src.render.bills import _generate_bill_pages

    db = get_db(db_with_bills)
    db.execute("UPDATE saeima_bills SET summary=? WHERE document_nr='952/Lm14'",
               ("Kopsavilkums nav pieejams — historic backfill 2026-05-26",))
    db.commit()
    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    _generate_bill_pages(db, env, tmp_path)
    db.close()
    html = (tmp_path / "likumprojekti" / "952-lm14.html").read_text(encoding="utf-8")
    assert "historic backfill" not in html


def test_decision_stage_labelled_without_vote(db_with_bills):
    """2026-10-20: lēmums bez balsojuma (stage_kind='decision', titania) lapā
    nedrīkst izskatīties pēc balsojuma — «Lēmums (bez balsojuma)», bez saites."""
    from src.render.bills import _fetch_bill_detail

    bid = upsert_bill(db_with_bills, "1056/Lm14", "Par termiņa pagarināšanu", "Lm14")
    append_bill_stage(db_with_bills, bid, "Lm14 cits", "Pieņemts", "2026-06-11",
                      stage_kind="decision")
    db = get_db(db_with_bills)
    bill = _fetch_bill_detail(db, bid)
    db.close()
    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    html = env.get_template("likumprojekts.html.j2").render(bill=bill)
    assert "Lēmums (bez balsojuma)" in html
    assert "balsojums →" not in html


def test_procedural_votes_not_labelled_as_reading(db_with_bills):
    """2026-11-03: 1521/Lp14 lapa rādīja «1.lasījums Pieņemts» un tad divreiz
    «1.lasījums Noraidīts» — pirmais bija iekļaušana darba kārtībā, otrais
    steidzamība. Posms DB paliek lasījums (statusa noteikums 10-09); lapā
    nosaukums nāk no balsojuma motīva. Iekšējos kodus («Lm14 cits» 1455/Lp14 lapā,
    2026-12-28) lasītājs neredz."""
    from src.render.bills import _fetch_bill_detail

    motifs = [
        "Par likumprojekta Grozījumi Imigrācijas likumā (1521/Lp14), 1.lasījums "
        "iekļaušanu Saeimas sēdes darba kārtībā",
        "Par likumprojekta atzīšanu par steidzamu. Grozījumi Imigrācijas likumā "
        "(1521/Lp14), 1.lasījums",
        "Grozījumi Imigrācijas likumā (1521/Lp14), 1.lasījums",
        # 1558/Lp14 un 1455/Lp14 lapās (2026-12-28): «iesniegts · Pieņemts» un «Lm14 cits».
        "Par likumprojekta Grozījumi Imigrācijas likumā (1521/Lp14), nodošana komisijām "
        "iekļaušanu Saeimas sēdes darba kārtībā",
        "Par steidzamības atcelšanu likumprojektam “Grozījumi Imigrācijas likumā” (Nr.1521/Lp14)",
        # 1011/Lp14, 1186/Lp14 un 15/Lp15 (2026-12-28): lapā tie visi bija «2. lasījums».
        "Par likumprojekta Grozījumi Imigrācijas likumā (1521/Lp14), 2.lasījums izslēgšanu no "
        "Saeimas sēdes darba kārtības",
        "Par priekšlikumu termiņu 01.05.2026. Grozījumi Imigrācijas likumā (1521/Lp14), 2.lasījums",
        "Par nodošanu papildus komisijām . Grozījumi Imigrācijas likumā (1521/Lp14), 2.lasījums",
    ]
    bid = upsert_bill(db_with_bills, "1521/Lp14", "Grozījumi Imigrācijas likumā", "Lp14")
    db = sqlite3.connect(db_with_bills)
    vids = []
    for m in motifs:
        cur = db.execute("INSERT INTO saeima_votes (motif, vote_date, result, document_nr) "
                         "VALUES (?, '2026-10-29', 'Pieņemts', '1521/Lp14')", (m,))
        vids.append(cur.lastrowid)
    db.commit()
    db.close()
    *vids, agenda, urgency_off, excluded, deadline, committee = vids
    for vid in vids:
        append_bill_stage(db_with_bills, bid, "1.lasījums", "Pieņemts", "2026-10-29", vote_id=vid)
    append_bill_stage(db_with_bills, bid, "iesniegts", "Pieņemts", "2026-10-30", vote_id=agenda)
    append_bill_stage(db_with_bills, bid, "iesniegts", "Nod. kom.", "2026-10-30", stage_kind="decision")
    append_bill_stage(db_with_bills, bid, "Lm14 cits", "Pieņemts", "2026-10-31", vote_id=urgency_off)
    append_bill_stage(db_with_bills, bid, "nezināms", "Pieņemts", "2026-11-01")
    for day, vid in enumerate((excluded, deadline, committee), start=2):
        append_bill_stage(db_with_bills, bid, "2.lasījums", "Pieņemts", f"2026-11-0{day}", vote_id=vid)
    # 39. p. kārtībā nodots likumprojekts ir pieņemts 1. lasījumā (20/Lp15).
    append_bill_stage(db_with_bills, bid, "1.lasījums", "Nod. kom.", "2026-12-03")

    db = get_db(db_with_bills)
    bill = _fetch_bill_detail(db, bid)
    db.close()
    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    html = env.get_template("likumprojekts.html.j2").render(bill=bill)
    labels = [seg.split("</span>")[0] for seg in html.split('class="timeline-stage">')[1:]]
    assert labels == ["Iekļaušana darba kārtībā", "Atzīšana par steidzamu", "1. lasījums",
                      "Iekļaušana darba kārtībā", "Nodošana komisijām",
                      "Steidzamības atcelšana", "balsojums", "Izslēgšana no darba kārtības",
                      "Priekšlikumu termiņš", "Nodošana komisijām", "1. lasījums"]
    assert "Nod. kom." not in html
    assert (bill["stages"][-1]["stage_result"], bill["stages"][4]["stage_result"]) == ("Pieņemts", "Nodots")


def test_same_day_stages_ordered_by_vote_time(db_with_bills):
    """2026-11-03: 1432/Lp14 lapa rādīja vienas dienas balsojumus ielādes secībā
    («1.lasījums, steidzamība, iekļaušana, iesniegts, 2.lasījums»), ne balsošanas
    secībā. Posmi ierakstīti apgrieztā secībā — lapā jābūt pēc `vote_time`."""
    from src.render.bills import _fetch_bill_detail

    bid = upsert_bill(db_with_bills, "1432/Lp14", "Grozījumi Imigrācijas likumā", "Lp14")
    db = sqlite3.connect(db_with_bills)
    votes = [("16:09:35", "2.lasījums"), ("16:09:09", "1.lasījums"), ("15:41:58", "iesniegts")]
    ids = []
    for t, _ in votes:
        cur = db.execute("INSERT INTO saeima_votes (motif, vote_date, vote_time, result, document_nr) "
                         "VALUES ('x', '2026-06-18', ?, 'Pieņemts', '1432/Lp14')", (t,))
        ids.append(cur.lastrowid)
    db.commit()
    db.close()
    for (_, stage), vid in zip(votes, ids, strict=True):
        append_bill_stage(db_with_bills, bid, stage, "Pieņemts", "2026-06-18", vote_id=vid)
    # Bez balsojuma nodots un tajā pašā dienā skatīts (67 projekti, 2026-12-28): nodošana pirmā.
    other = upsert_bill(db_with_bills, "1433/Lp14", "Grozījumi Meža likumā", "Lp14")
    append_bill_stage(db_with_bills, other, "1.lasījums", "Pieņemts", "2026-06-18", vote_id=ids[1])
    append_bill_stage(db_with_bills, other, "iesniegts", "Nod. kom.", "2026-06-18", stage_kind="decision")
    append_bill_stage(db_with_bills, other, "2.lasījums", "Nav izskatīts", "2026-06-18", stage_kind="decision")
    # Lēmums bez balsojuma stāv aiz sava posma balsojumiem par gaitu, arī ja ielādēts pirms tiem,
    # un pirms nākamā lasījuma (111/Lp15).
    urgent = upsert_bill(db_with_bills, "111/Lp15", "Grozījums Autoceļu lietošanas nodevas likumā", "Lp15")
    db = sqlite3.connect(db_with_bills)
    late = {motif: db.execute("INSERT INTO saeima_votes (motif, vote_date, vote_time, result, document_nr) "
                              "VALUES (?, '2026-12-17', ?, 'Pieņemts', '111/Lp15')", (motif, t)).lastrowid
            for motif, t in (("Par likumprojekta X iekļaušanu Saeimas sēdes darba kārtībā", "10:05:00"),
                             ("Par likumprojekta atzīšanu par steidzamu. X", "12:21:41"), ("Par priekšlikumu Nr.1. X", "23:57:45"))}
    db.commit()
    db.close()
    for stage in ("iesniegts", "1.lasījums"):
        append_bill_stage(db_with_bills, urgent, stage, "Pieņemts", "2026-12-17", stage_kind="decision")
    for stage, vid in zip(("iesniegts", "1.lasījums", "2.lasījums priekšlikums"), late.values(), strict=True):
        append_bill_stage(db_with_bills, urgent, stage, "Pieņemts", "2026-12-17", vote_id=vid)

    db = get_db(db_with_bills)
    orders = [[s["stage_name"] for s in _fetch_bill_detail(db, b)["stages"]] for b in (bid, other, urgent)]
    db.close()
    assert orders[:2] == [["Nodošana komisijām", "1. lasījums", "2. lasījums"]] * 2
    assert orders[2] == ["Iekļaušana darba kārtībā", "Nodošana komisijām", "Atzīšana par steidzamu", "1. lasījums",
                         "2. lasījuma priekšlikums"]


def test_bill_page_names_committee_referent_and_deadlines(db_with_bills, tmp_path):
    """Lasītājs lapā redz, kurā komisijā projekts ir un līdz kuram datumam gaida priekšlikumus. «Vēl nav noteikta»
    drīkst teikt tikai par nolasītu lapu un projektu, kas vēl gaida nodošanu."""
    from src.render.bills import _generate_bill_pages
    for nr in ("1/Lp15", "2/Lp15", "3/Lp15"):
        upsert_bill(db_with_bills, nr, "Grozījumi", "Lp15")
    db = get_db(db_with_bills)
    ids = {r["document_nr"]: r["id"] for r in db.execute("SELECT id, document_nr FROM saeima_bills")}
    db.executemany("INSERT INTO tracked_politicians (id, name, party, relationship_type) VALUES (?, ?, 'JV', ?)",
                   [(1, "Anna Liepa", "tracked"), (2, "Vita Kalna", "inactive")])
    db.execute("UPDATE saeima_bills SET referent='Anna Liepa', referent_id=1, submitted_on='2026-12-02' WHERE document_nr='1/Lp15'")
    db.execute("UPDATE saeima_bills SET referent='Vita Kalna', referent_id=2, page_read_at='2026-12-29' WHERE document_nr='2/Lp15'")
    committees = [("atbildīgā", "Juridiskā komisija"), *(("līdzatbildīgā", f"{x} komisija") for x in "ABCD")]
    db.executemany("INSERT INTO saeima_bill_committees (bill_id, role, name) VALUES (?, ?, ?)", [(ids["1/Lp15"], *c) for c in committees])
    db.executemany("INSERT INTO saeima_bill_deadlines (bill_id, stage_name, due) VALUES (?, ?, ?)", [
        (ids["1/Lp15"], "2.lasījums", "2026-12-17 14:02"), (ids["1/Lp15"], "otrreizēja caurlūkošana", "2027-02-20")])
    db.commit()
    _generate_bill_pages(db, _make_env(), tmp_path)
    db.close()

    def facts(slug):
        html = (tmp_path / "likumprojekti" / f"{slug}.html").read_text(encoding="utf-8")
        part = html.partition('<dl class="lkv1-facts">')[2].partition("</dl>")[0]
        return part, [" ".join(re.sub(r"<[^>]+>", " ", row).split()) for row in part.split("<div>")[1:]]

    html, rows = facts("1-lp15")
    assert rows == ["Atbildīgā komisija Juridiskā komisija", "Līdzatbildīgās komisijas 4 komisijas A komisija B komisija C komisija D komisija",
                    "Referents Anna Liepa", "Priekšlikumi 2. lasījumam līdz 17.12.2026 plkst. 14:02",
                    "Priekšlikumi otrreizējai caurlūkošanai līdz 20.02.2027", "Iesniegts Saeimā 02.12.2026"]
    assert 'href="../politiki/anna-liepa.html"' in html
    html, rows = facts("2-lp15")
    assert rows == ["Atbildīgā komisija Vēl nav noteikta", "Referents Vita Kalna"] and "<a " not in html  # nav profila lapas
    assert facts("3-lp15")[1] == []  # lapa nav nolasīta: neko neapgalvo
