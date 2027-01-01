"""Phase 1B-ii — base_law_slug backfill, wiki/laws auto-render, profile section."""

import os
import re
import tempfile

import pytest

from src.db import init_db, get_db
from src.saeima import init_saeima_bills, init_saeima_tables, upsert_bill
from src.render._orchestrator import _make_env


def _safe_unlink(path):
    try:
        os.unlink(path)
    except PermissionError:
        pass


@pytest.fixture
def db_with_bills_for_backfill(tmp_path):
    """SQLite ar 3 bills, kuriem visiem base_law_slug=NULL."""
    fd, path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    # Bill 1: title satur "Imigrācijas likumā" — vajadzētu match
    upsert_bill(path, "1315/Lp14", "Grozījumi Imigrācijas likumā", "Lp14")
    # Bill 2: title satur "Farmācijas likumā"
    upsert_bill(path, "1098/Lp14", "Grozījumi Farmācijas likumā", "Lp14")
    # Bill 3: nav atbilstoša wiki/laws — paliks NULL
    upsert_bill(path, "127/P14", "Paziņojums par dronu uzbrukumiem", "P14")
    # Ensure all base_law_slug values are NULL (upsert_bill passes None → no auto-resolve)
    db = get_db(path)
    db.execute("UPDATE saeima_bills SET base_law_slug = NULL")
    db.commit()
    db.close()
    yield path
    _safe_unlink(path)


@pytest.fixture
def wiki_with_laws(tmp_path):
    """Synthetic wiki/laws/ with 2 laws — Imigrācijas + Farmācijas."""
    wiki_dir = tmp_path / "wiki"
    laws_dir = wiki_dir / "laws"
    laws_dir.mkdir(parents=True)
    (laws_dir / "imigracijas-likums.md").write_text(
        "# Imigrācijas likums\n\nApraksts.\n", encoding="utf-8"
    )
    (laws_dir / "farmacijas-likums.md").write_text(
        "# Farmācijas likums\n\nApraksts.\n", encoding="utf-8"
    )
    # likumi.md indekss should also exist (gets skipped)
    (laws_dir / "likumi.md").write_text("# Indekss\n", encoding="utf-8")
    yield wiki_dir


def test_backfill_base_law_slug_matches_known_law(db_with_bills_for_backfill, wiki_with_laws):
    from scripts.backfill_base_law_slug import backfill_base_law_slug

    db = get_db(db_with_bills_for_backfill)
    null_count = db.execute("SELECT COUNT(*) FROM saeima_bills WHERE base_law_slug IS NULL").fetchone()[0]
    db.close()
    assert null_count == 3

    result = backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=wiki_with_laws)

    db = get_db(db_with_bills_for_backfill)
    rows = {r["document_nr"]: r["base_law_slug"] for r in db.execute("SELECT document_nr, base_law_slug FROM saeima_bills").fetchall()}
    db.close()

    assert rows["1315/Lp14"] == "imigracijas-likums"
    assert rows["1098/Lp14"] == "farmacijas-likums"
    assert rows["127/P14"] is None
    assert result["matched"] == 2
    assert result["unmatched"] == 1
    # 2 of 3 bills got base_law_slug populated → 66.7%
    assert result["coverage_pct"] > 60.0


def test_backfill_base_law_slug_idempotent(db_with_bills_for_backfill, wiki_with_laws):
    from scripts.backfill_base_law_slug import backfill_base_law_slug

    result1 = backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=wiki_with_laws)
    result2 = backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=wiki_with_laws)

    assert result1["matched"] == 2
    assert result2["matched"] == 0  # nekas vairs nav NULL match-able
    assert result2["unmatched"] == 1  # 127/P14 paliek NULL
    assert result1["coverage_pct"] == result2["coverage_pct"]  # global stable


def test_upsert_bill_resolves_base_law_slug_for_new_bill(tmp_path, wiki_with_laws):
    """upsert_bill auto-populates base_law_slug when title matches a known law."""
    fd, db_path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    from src.db import init_db
    init_db(db_path)
    init_saeima_tables(db_path)
    init_saeima_bills(db_path)

    bid = upsert_bill(db_path, "9999/Lp14", "Grozījumi Imigrācijas likumā (Saeimas kārtības ruļļa 39.p. kārtībā)", "Lp14",
                      wiki_dir=wiki_with_laws)

    db = get_db(db_path)
    slug = db.execute("SELECT base_law_slug FROM saeima_bills WHERE id=?", (bid,)).fetchone()[0]
    db.close()
    _safe_unlink(db_path)

    assert slug == "imigracijas-likums"


def test_upsert_bill_preserves_existing_base_law_slug_on_re_call(tmp_path, wiki_with_laws):
    """Re-calling upsert_bill with different title should NOT overwrite existing base_law_slug."""
    fd, db_path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    from src.db import init_db
    init_db(db_path)
    init_saeima_tables(db_path)
    init_saeima_bills(db_path)

    bid1 = upsert_bill(db_path, "9999/Lp14", "Grozījumi Imigrācijas likumā", "Lp14", wiki_dir=wiki_with_laws)
    db = get_db(db_path)
    slug_after_first = db.execute("SELECT base_law_slug FROM saeima_bills WHERE id=?", (bid1,)).fetchone()[0]
    db.close()
    assert slug_after_first == "imigracijas-likums"

    # Re-call with title that would resolve differently
    bid2 = upsert_bill(db_path, "9999/Lp14", "Grozījumi Farmācijas likumā", "Lp14", wiki_dir=wiki_with_laws)
    assert bid2 == bid1

    db = get_db(db_path)
    slug_after_second = db.execute("SELECT base_law_slug FROM saeima_bills WHERE id=?", (bid1,)).fetchone()[0]
    db.close()
    _safe_unlink(db_path)

    # Should still be the first match
    assert slug_after_second == "imigracijas-likums"


def test_render_law_bills_block_with_bills(tmp_path, db_with_bills_for_backfill, wiki_with_laws):
    """Likumam ar bills atbilstošu base_law_slug → marker bloks ar tabulas rindām."""
    from src.wiki import _render_law_bills_block
    from scripts.backfill_base_law_slug import backfill_base_law_slug

    # Otrs likumprojekts tam pašam likumam — «Datums» vārtiem saucējs > 1.
    upsert_bill(db_with_bills_for_backfill, "1402/Lp14", "Grozījums Imigrācijas likumā", "Lp14")
    upsert_bill(db_with_bills_for_backfill, "13/Lp15", "Grozījumi Imigrācijas likumā", "Lp15")
    # Backfill so bills get base_law_slug populated
    backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=wiki_with_laws)
    db = get_db(db_with_bills_for_backfill)
    for nr, day in (("1315/Lp14", "2026-05-07"), ("1402/Lp14", "2026-06-11"), ("13/Lp15", "2026-12-10")):
        db.execute("INSERT INTO saeima_bill_stages (bill_id, stage_name, stage_result, stage_date) "
                   "SELECT id, '1.lasījums', 'Pieņemts', ? FROM saeima_bills WHERE document_nr=?", (day, nr))
        db.execute("UPDATE saeima_bills SET current_stage='1.lasījums' WHERE document_nr=?", (nr,))
    db.execute("UPDATE saeima_bills SET continues_nr='1402/Lp14' WHERE document_nr='13/Lp15'")
    # Tikko iesniegtam projektam posma vēl nav: tas ir jaunākais, tātad pirmais.
    db.execute("INSERT INTO saeima_bills (document_nr, bill_type, title, current_status, base_law_slug) "
               "VALUES ('99/Lp15', 'Lp15', 'Grozījumi Imigrācijas likumā', 'procesā', 'imigracijas-likums')")
    db.commit()
    db.close()

    md_path = wiki_with_laws / "laws" / "imigracijas-likums.md"
    # Pre-condition: file already exists from fixture, has H1 and content but no BILLS-SYNC marker
    initial_content = md_path.read_text(encoding="utf-8")
    assert "<!-- BILLS-SYNC-AUTO -->" not in initial_content

    db = get_db(db_with_bills_for_backfill)
    changed = _render_law_bills_block(slug="imigracijas-likums", db=db, md_path=md_path)
    db.close()

    assert changed is True
    content = md_path.read_text(encoding="utf-8")
    assert "<!-- BILLS-SYNC-AUTO -->" in content
    assert "<!-- /BILLS-SYNC-AUTO -->" in content
    assert "## Likumprojekti\n" in content
    assert "1315/Lp14" in content
    assert "Grozījumi Imigrācijas likumā" in content
    assert "| Nr. | Nosaukums | Stadija | Datums |" in content  # ne angliski «Bill nr»
    # «Datums» kolonna latviski (D1 «visur»): 94 ISO šūnas līdz 2026-10-21.
    dates = [ln.split("|")[-2].strip()
             for ln in content.splitlines() if ln.startswith("| [")]
    iso = [d for d in dates if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
    print(f"\n«Datums» šūnas: {len(dates)}, ISO: {len(iso)}")
    assert dates == ["", "10.12.2026", "11.06.2026", "07.05.2026"]  # diena Saeimā, ne ielādes diena
    assert "| 1. lasījums · procesā |" in content
    assert content.count("| palika 14. Saeimā · 1. lasījums |") == 1
    assert content.count("| jauns numurs 13/Lp15 |") == 1


def test_render_law_bills_block_empty_state(tmp_path, db_with_bills_for_backfill, wiki_with_laws):
    """Likumam bez likumprojektiem → marķiera bloks ar teikumu, ne tukša tabula."""
    from src.wiki import _render_law_bills_block

    # Don't run backfill — bills have no base_law_slug, so query returns 0 rows for any slug
    md_path = wiki_with_laws / "laws" / "farmacijas-likums.md"

    db = get_db(db_with_bills_for_backfill)
    changed = _render_law_bills_block(slug="farmacijas-likums", db=db, md_path=md_path)
    db.close()

    assert changed is True
    content = md_path.read_text(encoding="utf-8")
    assert "Saeima šī likuma grozījumus nav skatījusi" in content
    assert "<!-- BILLS-SYNC-AUTO -->" in content


def test_render_law_bills_block_idempotent(tmp_path, db_with_bills_for_backfill, wiki_with_laws):
    """Re-call ar tādu pašu state nemaina failu (returns False)."""
    from src.wiki import _render_law_bills_block
    from scripts.backfill_base_law_slug import backfill_base_law_slug

    backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=wiki_with_laws)
    md_path = wiki_with_laws / "laws" / "imigracijas-likums.md"

    db = get_db(db_with_bills_for_backfill)
    changed_first = _render_law_bills_block("imigracijas-likums", db, md_path)
    content_after_first = md_path.read_text(encoding="utf-8")
    changed_second = _render_law_bills_block("imigracijas-likums", db, md_path)
    content_after_second = md_path.read_text(encoding="utf-8")
    db.close()

    assert changed_first is True
    assert changed_second is False
    assert content_after_first == content_after_second


def test_render_law_bills_block_appends_when_marker_missing(tmp_path):
    """Fails bez BILLS-SYNC-AUTO marķiera → bloks pievieno faila beigās."""
    from src.wiki import _render_law_bills_block

    md_path = tmp_path / "test-likums.md"
    md_path.write_text("# Test likums\n\nDaži apraksti.\n", encoding="utf-8")

    fd, db_path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    init_db(db_path)
    init_saeima_tables(db_path)
    init_saeima_bills(db_path)
    db = get_db(db_path)

    _render_law_bills_block("test-likums", db, md_path)
    db.close()
    _safe_unlink(db_path)

    content = md_path.read_text(encoding="utf-8")
    assert "Daži apraksti." in content
    assert "<!-- BILLS-SYNC-AUTO -->" in content
    assert content.index("Daži apraksti.") < content.index("<!-- BILLS-SYNC-AUTO -->")


# ---------------------------------------------------------------------------
# Task 4: _fetch_law_pages, likums.html.j2, _generate_law_pages
# ---------------------------------------------------------------------------

def test_fetch_law_pages_shape(tmp_path):
    """Likuma lapa daļās: ievads, rindas ar pantu saitēm; neviens vārds un neviena saite nepazūd."""
    from src.render.laws import _fetch_law_pages

    laws_dir = tmp_path / "wiki" / "laws"
    laws_dir.mkdir(parents=True)
    (laws_dir / "test-likums.md").write_text(
        '# Likums "Par testu"\n\n'
        "**Pieņemts:** 01.02.2020. (spēkā no 01.03.2020.)\n"
        "**Likumi.lv:** https://likumi.lv/ta/id/12345-test-likums\n\n"
        "## Par ko ir šis likums\nTestēšanas <b> mērķim ([2. pants](https://likumi.lv/x#p2)). <!-- p2: citāts -->\n\n"
        "## Galvenās normas\n"
        "- **Atļauja.** Vajag (rakstisku) atļauju ([1.](https://likumi.lv/x#p1), [3.¹](https://likumi.lv/x#p3_1) un "
        "pārejas noteikumu [7.](https://likumi.lv/x#pn7) un [8. punkts](https://likumi.lv/x#pn8)). <!-- p1: atļauja — c -->\n"
        "- **Pielikums.** Cits (sk. [5. pants](https://likumi.lv/x#p5)) ([pielikuma 11.² punkts](https://likumi.lv/x#p11_2)).\n"
        "Rinda bez zīmes.\n\n"
        "## Kas mainīsies\n- **No jūlija.** Ar [5/Lp15](/likumprojekti/5-lp15.html).\n\n"
        "<!-- BILLS-SYNC-AUTO -->\n## Likumprojekti\n| Nr. |\n",
        encoding="utf-8"
    )

    fd, db_path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    init_db(db_path)
    init_saeima_tables(db_path)
    init_saeima_bills(db_path)
    db = get_db(db_path)

    pages = _fetch_law_pages(db, laws_dir=laws_dir)
    db.close()
    _safe_unlink(db_path)

    assert len(pages) == 1
    p = pages[0]
    assert p["slug"] == "test-likums"
    assert p["title"] == "Likums «Par testu»"
    assert p["adopted"] == "01.02.2020."
    assert p["likumi_lv_url"] == "https://likumi.lv/ta/id/12345-test-likums"
    # Ievads paliek ar saiti teikumā; svešs HTML ir teksts; pierādījumu komentāri neparādās.
    assert [str(x) for x in p["lead"]] == [
        'Testēšanas &lt;b&gt; mērķim (<a href="https://likumi.lv/x#p2" target="_blank" rel="noopener">2. pants</a>).']
    (sec,) = p["sections"]
    assert sec["title"] == "Ko likums nosaka"
    rows = [(x["name"], str(x["text"]).strip(), [(q["number"], q["text"], q["href"][-4:]) for q in x["refs"]]) for x in sec["rows"]]
    assert rows == [
        # 1. pants ir terminu skaidrojums, tāpēc lielais cipars ir 3.¹; «(rakstisku)» paliek tekstā.
        ("Atļauja", "Vajag (rakstisku) atļauju.", [
            ("3.¹", "3.¹ pants", "p3_1"), ("", "1. pants", "x#p1"),
            ("", "pārejas noteikumu 7. punkts", "#pn7"), ("", "8. punkts", "#pn8")]),
        # Iekavas ar vārdu «sk.» neizņem, citādi vārds pazustu; pielikuma punkts nav pants.
        ("Pielikums", 'Cits (sk. <a href="https://likumi.lv/x#p5" target="_blank" rel="noopener">5. pants</a>).',
         [("", "pielikuma 11.² punkts", "11_2")]),
        ("", "Rinda bez zīmes.", []),
    ]
    assert [(x["name"], str(x["text"])) for x in p["changes"]] == [
        ("No jūlija", 'Ar <a href="../likumprojekti/5-lp15.html">5/Lp15</a>.')]
    assert p["bills"] == []


def test_first_article_is_last_only_when_it_defines_terms():
    """Kļūme (29.12.2026.): Satversmes «Valsts iekārta» rādīja lielu «2.», 1. pantu zem tā."""
    from src.render.laws import _parse_law

    row = "## Valsts pamati\n- **X.** Y ([1.](https://likumi.lv/x#p1) un [2. pants](https://likumi.lv/x#p2)). <!-- p1: {} --> <!-- p2: a — b -->\n"
    first = [_parse_law(row.format(q))["sections"][0]["rows"][0]["refs"][0]["number"]
             for q in ("Latvija ir neatkarīga demokrātiska republika", "bonitāte — mežaudzes ražīgums")]
    assert first == ["1.", "2."]


def test_likums_template_renders(tmp_path, db_with_bills_for_backfill):
    from src.render._common import lv_date
    from src.render.laws import _fetch_law_pages
    from scripts.backfill_base_law_slug import backfill_base_law_slug

    laws_dir = tmp_path / "wiki" / "laws"
    laws_dir.mkdir(parents=True)
    (laws_dir / "imigracijas-likums.md").write_text(
        "# Imigrācijas likums\n\n"
        "**Likumi.lv:** https://likumi.lv/ta/id/68522\n\n"
        "## Mērķis\n\nLikuma apraksts.\n",
        encoding="utf-8"
    )
    backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=tmp_path / "wiki")

    db = get_db(db_with_bills_for_backfill)
    pages = _fetch_law_pages(db, laws_dir=laws_dir)
    db.close()
    law = pages[0]

    env = _make_env()
    env.filters["lv_date"] = lv_date  # _macros.html.j2 (prv2_card) to lieto
    template = env.get_template("likums.html.j2")
    html = template.render(law=law)

    assert "Imigrācijas likums" in html
    assert "likumi.lv" in html
    assert 'href="https://likumi.lv/ta/id/68522"' in html
    assert "Likuma apraksts" in html
    assert "Grozījumi Imigrācijas likumā" in html  # likumprojekta rinda


def test_generate_law_pages_emits_files(tmp_path, db_with_bills_for_backfill):
    from src.render._common import lv_date
    from src.render.laws import _generate_law_pages

    laws_dir = tmp_path / "wiki" / "laws"
    laws_dir.mkdir(parents=True)
    (laws_dir / "test1.md").write_text("# Test 1\n\nA.\n", encoding="utf-8")
    (laws_dir / "test2.md").write_text("# Test 2\n\nB.\n", encoding="utf-8")
    (laws_dir / "likumi.md").write_text("# Indekss\n", encoding="utf-8")  # SKIP

    output_dir = tmp_path / "out"
    output_dir.mkdir()

    env = _make_env()
    env.filters["lv_date"] = lv_date  # _macros.html.j2 (prv2_card) to lieto

    db = get_db(db_with_bills_for_backfill)
    count = _generate_law_pages(db, env, output_dir, laws_dir=laws_dir)
    db.close()

    assert count == 2
    assert (output_dir / "likumi" / "test1.html").exists()
    assert (output_dir / "likumi" / "test2.html").exists()
    assert not (output_dir / "likumi" / "likumi.html").exists()


# ---------------------------------------------------------------------------
# Task 5: _fetch_bill_detail base_law fields + template render
# ---------------------------------------------------------------------------

def test_fetch_bill_detail_returns_base_law_fields(db_with_bills_for_backfill, wiki_with_laws):
    """_fetch_bill_detail iekļauj base_law_slug + base_law_title."""
    from src.render.bills import _fetch_bill_detail, _fetch_bills
    from scripts.backfill_base_law_slug import backfill_base_law_slug

    backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=wiki_with_laws)

    db = get_db(db_with_bills_for_backfill)
    bills = _fetch_bills(db)
    bid = next(b["id"] for b in bills if b["document_nr"] == "1315/Lp14")
    detail = _fetch_bill_detail(db, bid, wiki_dir=wiki_with_laws)
    db.close()

    assert detail["base_law_slug"] == "imigracijas-likums"
    assert detail["base_law_title"]


def test_likumprojekts_template_renders_base_law_section(db_with_bills_for_backfill, wiki_with_laws):
    from src.render.bills import _fetch_bill_detail, _fetch_bills
    from scripts.backfill_base_law_slug import backfill_base_law_slug

    backfill_base_law_slug(db_with_bills_for_backfill, wiki_dir=wiki_with_laws)

    db = get_db(db_with_bills_for_backfill)
    bid = next(b["id"] for b in _fetch_bills(db) if b["document_nr"] == "1315/Lp14")
    bill = _fetch_bill_detail(db, bid, wiki_dir=wiki_with_laws)
    db.close()

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("likumprojekts.html.j2")
    html = template.render(bill=bill)

    assert "Saistītais likums" in html
    assert 'href="../likumi/imigracijas-likums.html"' in html


def test_likumprojekts_template_no_base_law_when_null(db_with_bills_for_backfill):
    from src.render.bills import _fetch_bill_detail, _fetch_bills

    db = get_db(db_with_bills_for_backfill)
    # Bill 127/P14 has no base_law (paziņojums) — stays NULL
    bid = next(b["id"] for b in _fetch_bills(db) if b["document_nr"] == "127/P14")
    bill = _fetch_bill_detail(db, bid)
    db.close()

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("likumprojekts.html.j2")
    html = template.render(bill=bill)

    assert "Saistītais likums" not in html


# ---------------------------------------------------------------------------
# Task 6: politiķa profila "Likumprojekti" sekcija (conditional render)
# ---------------------------------------------------------------------------

def test_politician_profile_no_likumprojekti_section_when_empty(tmp_path):
    """Junction empty for politiķa → sekcija + butons absent no DOM."""
    from src.render.politicians import _fetch_politician_detail

    fd, db_path = tempfile.mkstemp(suffix=".db", dir=str(tmp_path))
    os.close(fd)
    init_db(db_path)
    init_saeima_tables(db_path)
    init_saeima_bills(db_path)
    db = get_db(db_path)
    # x_handle column is live in production but predates init_db schema
    try:
        db.execute("ALTER TABLE tracked_politicians ADD COLUMN x_handle TEXT")
    except Exception:
        pass
    db.execute("INSERT INTO tracked_politicians (name, party) VALUES (?, ?)", ("Ieva Tests", "JV"))
    pid = db.execute("SELECT id FROM tracked_politicians WHERE name='Ieva Tests'").fetchone()["id"]
    db.commit()

    detail = _fetch_politician_detail(db, pid)
    db.close()
    _safe_unlink(db_path)
    assert detail["bills_involved"] == []

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("politician.html.j2")
    html = template.render(
        politician={"id": pid, "name": "Ieva Tests", "slug": "ieva-tests", "party": "JV", "x_handle": None, "role": None},
        tab_set=detail["tab_set"],
        saites_data=detail["saites_data"],
        bills_involved=detail["bills_involved"],
        timeline=[], positions=[], contradictions=[], votes=[], tensions=[],
        x_posts=[], news=[], commentary_about=[], external_profiles=[], syntheses=[],
        wiki_profile=None, has_photo=False, party_meta=None, claim_topics=[],
    )
    assert 'id="tab-likumprojekti"' not in html
    assert 'data-tab="likumprojekti"' not in html


def test_politician_profile_likumprojekti_section_when_data_present(tmp_path, db_with_bills_for_backfill):
    from src.render.politicians import _fetch_politician_detail

    db = get_db(db_with_bills_for_backfill)
    # x_handle column is live in production but predates init_db schema
    try:
        db.execute("ALTER TABLE tracked_politicians ADD COLUMN x_handle TEXT")
    except Exception:
        pass
    db.execute("INSERT INTO tracked_politicians (name, party) VALUES (?, ?)", ("Maija Armaņeva", "Progresīvie"))
    pid = db.execute("SELECT id FROM tracked_politicians WHERE name=?", ("Maija Armaņeva",)).fetchone()["id"]
    bid = db.execute("SELECT id FROM saeima_bills WHERE document_nr='1315/Lp14'").fetchone()["id"]
    db.execute("INSERT INTO saeima_bill_politicians (bill_id, politician_id, role) VALUES (?, ?, 'submitter')", (bid, pid))
    db.execute("UPDATE saeima_bills SET current_status='procesā', current_stage='1.lasījums' WHERE id=?", (bid,))
    db.execute("INSERT INTO saeima_bills (document_nr, bill_type, title, current_status, continues_nr) "
               "VALUES ('13/Lp15', 'Lp15', 'Grozījumi Imigrācijas likumā', 'procesā', '1315/Lp14')")
    db.commit()

    # Force profile_kind='deputy' so the new Saeimā tab (which now hosts
    # the Likumprojekti section after the role-aware tab refactor) is
    # included. The test fixture creates a synthetic politician with no
    # votes and no role, which would otherwise classify as 'politician'
    # and hide the saeima tab — but the assertion is about bill data
    # plumbing, not classification.
    detail = _fetch_politician_detail(db, pid, profile_kind="deputy")
    db.close()
    assert len(detail["bills_involved"]) == 1
    assert detail["bills_involved"][0]["document_nr"] == "1315/Lp14"
    assert detail["bills_involved"][0]["card_status"] == "jauns numurs 13/Lp15"

    env = _make_env()
    env.filters["lv_date"] = lambda s: s
    template = env.get_template("politician.html.j2")
    html = template.render(
        politician={"id": pid, "name": "Maija Armaņeva", "slug": "maija-armaneva", "party": "Progresīvie", "x_handle": None, "role": None, "profile_kind": "deputy"},
        bills_involved=detail["bills_involved"],
        tab_set=detail["tab_set"],
        saites_data=detail["saites_data"],
        commentary_by=detail["commentary_by"],
        timeline=[], positions=[], contradictions=[], votes=[], tensions=[],
        x_posts=[], news=[], commentary_about=[], external_profiles=[], syntheses=[],
        wiki_profile=None, has_photo=False, party_meta=None, claim_topics=[],
    )
    # Bills are now hosted inside tab-saeima after the role-aware refactor
    # (was tab-likumprojekti pre-2026-05-01). Assert the bill data still
    # reaches the page.
    assert 'id="tab-saeima"' in html
    assert 'data-tab="saeima"' in html
    assert "1315/Lp14" in html
    # Bill card hrefs on a profile (depth 1, assets_prefix="../") must be
    # prefixed so they resolve to ../likumprojekti/... not politiki/likumprojekti/...
    assert 'href="../likumprojekti/1315-lp14.html"' in html
    assert 'href="likumprojekti/1315-lp14.html"' not in html
    # "Balsojumu matrica" link must also carry the depth prefix
    assert 'href="politiki/balsojumi.html"' not in html
