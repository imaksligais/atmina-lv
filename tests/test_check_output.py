"""`scripts/check_output.py` pati ir vārti, tāpēc tai jābūt pierādāmi krītošai.

Šī rīka visa jēga ir noķert atsauces uz failiem, kuru nav. Rīks, kas klusi
iziet cauri visam, ir tieši tā „klusās veiksmes" klase, kuras dēļ tas tika
uzrakstīts (2026-08-01 audits: `wiki/index.md` rādīja „0 broken links", kamēr
`wiki_sync` pats rakstīja 338 salauztus; `/audit-integrity` 7. pārbaude skenēja
nepareizo virzienu un mūžīgi ziņoja tīru). Tāpēc katrs tests šeit apgalvo, ka
konkrēta lauzta forma TIEK noķerta, nevis tikai to, ka tīrs koks iet cauri.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_output", REPO / "scripts" / "check_output.py"
)
check_output = importlib.util.module_from_spec(_spec)
sys.modules["check_output"] = check_output
_spec.loader.exec_module(check_output)


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """Minimāls uzbūvēta koka modelis ar vienu lapu un vienu īstu assetu."""
    root = tmp_path / "atmina"
    (root / "assets").mkdir(parents=True)
    (root / "assets" / "style.css").write_text("body{}", encoding="utf-8")
    (root / "politiki").mkdir()
    (root / "politiki" / "kads.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(check_output, "ROOT", root)
    return root


def _write(root: Path, name: str, body: str) -> None:
    (root / name).write_text(f"<html><body>{body}</body></html>", encoding="utf-8")


def test_missing_local_asset_is_caught(tree):
    _write(tree, "index.html", '<img src="assets/nav-taada.png">')
    problems = check_output.check_refs([])
    assert any("nav-taada.png" in p for p in problems), problems


def test_existing_local_asset_passes(tree):
    _write(tree, "index.html", '<link href="assets/style.css">')
    assert check_output.check_refs([]) == []


def test_relative_parent_path_resolves(tree):
    """`../politiki/kads.html` no apakšmapes — biežākā forma blog ierakstos."""
    (tree / "blog").mkdir()
    (tree / "blog" / "p.html").write_text(
        '<a href="../politiki/kads.html">x</a><a href="../politiki/nav.html">y</a>',
        encoding="utf-8",
    )
    problems = check_output.check_refs([])
    assert len(problems) == 1
    assert "nav.html" in problems[0]


def test_absolute_site_url_maps_back_into_tree(tree):
    """og:image ir absolūts https://atmina.lv/... — tieši šī forma slēpa 404 hero."""
    _write(
        tree,
        "index.html",
        '<meta property="og:image" content="https://atmina.lv/images/nav.jpg">',
    )
    problems = check_output.check_refs([])
    assert any("og:image" in p and "nav.jpg" in p for p in problems), problems


def test_external_and_non_http_refs_are_skipped(tree):
    _write(
        tree,
        "index.html",
        '<a href="https://lsm.lv/raksts">a</a>'
        '<a href="mailto:info@atmina.lv">b</a>'
        '<a href="#sadala">c</a>'
        '<a href="tel:+37100000000">d</a>'
        '<img src="data:image/gif;base64,R0lGOD">',
    )
    assert check_output.check_refs([]) == []


def test_query_string_is_stripped_before_resolving(tree):
    """Assetiem ir `?v=<hash>` cache-busting — tas nedrīkst skaitīties par robu."""
    _write(tree, "index.html", '<link href="assets/style.css?v=abc123">')
    assert check_output.check_refs([]) == []


def test_allowlist_suppresses_a_known_gap(tree):
    _write(tree, "index.html", '<img src="assets/zudis-original.png">')
    assert check_output.check_refs([]) != []
    assert check_output.check_refs(["zudis-original"]) == []


def test_sitemap_catches_both_directions(tree):
    """Emitēta lapa bez <loc> UN <loc> uz neesošu lapu — abi ir robi."""
    _write(tree, "index.html", "x")
    (tree / "sitemap.xml").write_text(
        "<urlset><url><loc>https://atmina.lv/index.html</loc></url>"
        "<url><loc>https://atmina.lv/nav-taadas.html</loc></url></urlset>",
        encoding="utf-8",
    )
    problems = check_output.check_sitemap([])
    # politiki/kads.html eksistē, bet nav sitemap; nav-taadas.html ir otrādi.
    assert any("nav-taadas.html" in p and "neesošu" in p for p in problems), problems
    assert any("politiki/kads.html" in p for p in problems), problems


def test_clean_line_states_what_was_read_not_allowlist_size(tree, monkeypatch, capsys):
    """Zaļā rinda ir publicēšanas pierādījums — tāpēc tai jānes saucēji.

    Līdz 2026-08-09 tā bija `check_output: tīrs (N allowlist paterni)`, t.i.
    vienīgais skaitlis bija tas, ko rīks IGNORĒJA. Saucēji stāvēja aiz
    `--verbose`, ko ne `check.sh`, ne `deploy.sh` nepadeva.
    """
    _write(tree, "index.html", '<link href="assets/style.css">')
    (tree / "politiki" / "kads.html").unlink()
    monkeypatch.setattr(sys, "argv", ["check_output.py", "--refs-only"])
    assert check_output.main() == 0
    out = capsys.readouterr().out
    assert "pārbaudītas 1 lapas" in out
    assert "iekšējās atsauces" in out
    assert "tīrs —" in out


def test_dead_allowlist_pattern_is_named(tree, monkeypatch, capsys):
    """Paterns, kas neapslāpē neko, ir jānosauc — citādi tas dzīvo ilgāk par
    savu cēloni un klusi apklusina to pašu klasi, kad tā atgriežas."""
    _write(tree, "index.html", '<link href="assets/style.css">')
    monkeypatch.setattr(check_output, "load_allowlist", lambda: ["nekad-netrapa"])
    monkeypatch.setattr(sys, "argv", ["check_output.py", "--refs-only"])
    assert check_output.main() == 0
    assert "BEZ TRĀPĪJUMA: nekad-netrapa" in capsys.readouterr().out


def test_empty_tree_is_a_failure_not_clean(tree, monkeypatch):
    """Saucējs 0 nav tīrs rezultāts — tie ir salauzti vārti."""
    for p in tree.rglob("*.html"):
        p.unlink()
    monkeypatch.setattr(sys, "argv", ["check_output.py", "--refs-only"])
    assert check_output.main() == 1


def test_404_page_is_not_required_in_sitemap(tree):
    _write(tree, "index.html", "x")
    _write(tree, "404.html", "x")
    (tree / "politiki" / "kads.html").unlink()
    (tree / "sitemap.xml").write_text(
        "<urlset><url><loc>https://atmina.lv/index.html</loc></url></urlset>",
        encoding="utf-8",
    )
    assert check_output.check_sitemap([]) == []


# --- publish-gate (T15, 2026-08-09) ---
#
# Gatei jābūt pierādāmi KRĪTOŠAI: melnraksta brief lapa kokā = bloķēts deploy;
# orfāna lapa bez DB brief = bloķēts; DB nepieejama = bloķēts (neklusā izlaišana).

import os
import sqlite3
import tempfile

from src.db import init_db


@pytest.fixture
def publish_setup(tree, monkeypatch, tmp_path):
    """Koks ar blog/ + temp DB ar vienu daily_brief (subjekta datums 2026-08-09)."""
    (tree / "blog").mkdir(exist_ok=True)
    fd, db_file = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(db_file)
    db = sqlite3.connect(db_file)
    db.execute(
        "INSERT INTO context_notes (id, topic, note_type, content, created_at)"
        " VALUES (1, 'dienas analīze 2026-08-09', 'daily_brief', '# T', '2026-08-09 22:00')"
    )
    db.commit()
    db.close()
    monkeypatch.setattr(check_output, "DB_PATH", Path(db_file))
    # Analīžu avots (content/analizes/<slug>.md) — nekad īstais repo content/.
    monkeypatch.setattr(check_output, "CONTENT_DIR", tmp_path / "content")
    # `_approve_image` ieraksta images/briefs/x.png — failam jābūt, citādi atļauja neder.
    monkeypatch.setattr("src.briefs.BRIEF_IMAGE_ROOT", tmp_path)
    (tmp_path / "images" / "briefs").mkdir(parents=True)
    (tmp_path / "images" / "briefs" / "x.png").write_bytes(b"attels")
    yield db_file
    try:
        os.unlink(db_file)
    except PermissionError:
        pass


def _page(tree, name="2026-08-09.html"):
    (tree / "blog" / name).write_text("<html></html>", encoding="utf-8")


def test_publish_gate_blocks_unapproved_brief(tree, publish_setup, capsys):
    """T15 incidents: melnraksts bez approved=1 attēla nedrīkst aizbraukt deploy."""
    _page(tree)
    problems = check_output.check_publish_gate([])
    assert any("2026-08-09.html" in p for p in problems), problems
    out = capsys.readouterr().out
    assert "1 pārskata lapas" in out, "saucējs obligāts — cik lapas pārbaudītas"


def test_publish_gate_counts_both_gates_independently(tree, publish_setup, capsys):
    """2026-08-23: `elif` ķēde drukāja „0 bez publicēšanas apstiprinājuma",
    kaut `publish_approvals` rindas nebija — attēla vārti nostrādāja pirmie un
    lapa nekad nesasniedza apstiprinājuma zaru. Skaitlis, kas nevar būt
    ne-nulle, nav saucējs (CLAUDE.md § Working Conventions).
    """
    _page(tree)  # ne approved=1 attēla, ne publish_approvals rindas
    problems = check_output.check_publish_gate([])
    assert problems, "lapai bez abiem apstiprinājumiem jābūt bloķētai"
    out = capsys.readouterr().out
    assert "1 bez publicēšanas apstiprinājuma" in out, out
    assert "1 bez approved=1 attēla" in out, out


def test_publish_gate_orphan_reports_image_gate_as_unchecked(tree, publish_setup, capsys):
    """Orfānam attēla vārti NAV izvērtējami (nav note_id) — tas ir
    „nepārbaudīts", ne „izturēja". Apstiprinājuma vārti orfānam TOMĒR ir
    izvērtējami, jo to atslēga ir lapas slugs.
    """
    _page(tree, name="2026-01-01.html")  # DB nav brief ar šo subjekta datumu
    check_output.check_publish_gate([])
    out = capsys.readouterr().out
    assert "1 attēla vārti nepārbaudīti (orfāni)" in out, out
    assert "0 bez approved=1 attēla" in out, out
    assert "1 bez publicēšanas apstiprinājuma" in out, out


def _approve_image(db_file, note_id=1):
    db = sqlite3.connect(db_file)
    db.execute(
        "INSERT INTO brief_images (note_id, image_path, prompt, model, width, height, generated_at, approved)"
        f" VALUES ({note_id}, 'images/briefs/x.png', 'p', 'm', 1, 1, '2026-08-09 10:00', 1)"
    )
    db.commit()
    db.close()


def _approve_publish(db_file, key="2026-08-09"):
    """Apstiprinājums ar PAŠREIZĒJĀ satura hešu (kā approve_publish.py), lai
    testi, kas pārbauda citu vārtu zaru, nekristu heša zarā (audits A1)."""
    from src.briefs import publish_content_hash

    db = sqlite3.connect(db_file)
    digest = publish_content_hash(db, key, content_dir=check_output.CONTENT_DIR)
    db.execute(
        "INSERT OR REPLACE INTO publish_approvals (subject_key, approved_at, content_sha256)"
        " VALUES (?, '2026-08-09 21:00:00', ?)", (key, digest)
    )
    db.commit()
    db.close()


def test_publish_gate_passes_approved_brief(tree, publish_setup):
    _page(tree)
    _approve_image(publish_setup)
    _approve_publish(publish_setup)
    assert check_output.check_publish_gate([]) == []


def test_publish_gate_rejected_image_does_not_satisfy(tree, publish_setup):
    """approved=2 (rejected) NAV apstiprinājums — tipisks slazds (435. briefam
    3 rejected + 1 approved rindas)."""
    _page(tree)
    db = sqlite3.connect(publish_setup)
    db.execute(
        "INSERT INTO brief_images (note_id, image_path, prompt, model, width, height, generated_at, approved)"
        " VALUES (1, 'images/briefs/x.png', 'p', 'm', 1, 1, '2026-08-09 10:00', 2)"
    )
    db.commit()
    db.close()
    assert check_output.check_publish_gate([]) != []


def test_publish_gate_blocks_orphan_page(tree, publish_setup):
    """Lapa bez DB brief ar to datumu = orfāns; additīvais deploy to publicētu
    uz mūžu (T15 mehānisma otra puse)."""
    _page(tree, "2026-01-01.html")
    problems = check_output.check_publish_gate([])
    assert any("orfāns" in p for p in problems), problems


def test_publish_gate_missing_db_hard_fails(tree, monkeypatch):
    (tree / "blog").mkdir(exist_ok=True)
    _page(tree)
    monkeypatch.setattr(check_output, "DB_PATH", Path("E:/nav-sadas-dbs.db"))
    problems = check_output.check_publish_gate([])
    assert any("nevar pārbaudīt" in p for p in problems), problems


# --- eksplicītais publish karogs (2026-08-18, T15 atlikums) ---
#
# Attēla apstiprinājums pierāda TIKAI to, ka attēls ir izvēlēts. Korektūra,
# quality-reviewer un operatora atļauja tur nav — melnraksts ar apstiprinātu
# attēlu izietu v1 vārtus. `publish_approvals` ir tas trūkstošais fakts.


def test_publish_gate_blocks_when_only_image_approved(tree, publish_setup, capsys):
    """Robs, ko šis solis aizver: attēls apstiprināts, atļaujas nav."""
    _page(tree)
    _approve_image(publish_setup)
    problems = check_output.check_publish_gate([])
    assert any("apstiprinājuma" in p for p in problems), problems
    assert any("approve_publish.py" in p for p in problems), problems
    out = capsys.readouterr().out
    assert "1 pārskata lapas" in out
    assert "1 bez publicēšanas apstiprinājuma" in out, "saucējs obligāts"


def test_publish_gate_approval_survives_brief_upsert(tree, publish_setup):
    """Atslēga ir SUBJEKTA datums, ne note id: tās pašas dienas brief
    pārģenerēšana (UPSERT vai delete+insert ar jaunu id) nedrīkst atsaukt
    operatora atļauju. Saturs paliek tas pats — satura maiņu atļauja
    nepārdzīvo (audits A1, `test_brief_edited_after_approval_blocks_...`)."""
    _page(tree)
    _approve_image(publish_setup)
    _approve_publish(publish_setup)
    db = sqlite3.connect(publish_setup)
    db.execute("DELETE FROM brief_images WHERE note_id = 1")
    db.execute("DELETE FROM context_notes WHERE id = 1")
    db.execute(
        "INSERT INTO context_notes (id, topic, note_type, content, created_at)"
        " VALUES (77, 'dienas analīze 2026-08-09', 'daily_brief', '# T',"
        " '2026-08-10 01:00')"
    )
    db.commit()
    db.close()
    _approve_image(publish_setup, note_id=77)
    assert check_output.check_publish_gate([]) == []


def test_publish_gate_revoked_approval_blocks_again(tree, publish_setup):
    _page(tree)
    _approve_image(publish_setup)
    _approve_publish(publish_setup)
    assert check_output.check_publish_gate([]) == []
    db = sqlite3.connect(publish_setup)
    db.execute("DELETE FROM publish_approvals WHERE subject_key = '2026-08-09'")
    db.commit()
    db.close()
    assert check_output.check_publish_gate([]) != []


def test_publish_gate_weekly_needs_its_own_approval(tree, publish_setup):
    """Nedēļas pārskata lapa ar TO PAŠU subjekta datumu nav segta ar dienas
    pārskata atļauju — atslēga ir lapas slugs (`nedela-` prefikss)."""
    db = sqlite3.connect(publish_setup)
    db.execute(
        "INSERT INTO context_notes (id, topic, note_type, content, created_at)"
        " VALUES (2, 'nedēļas analīze 2026-08-09 līdz 2026-08-15', 'weekly_brief',"
        " '# N', '2026-08-16 20:00')"
    )
    db.commit()
    db.close()
    _page(tree, "nedela-2026-08-09.html")
    _approve_image(publish_setup, note_id=2)
    _approve_publish(publish_setup, key="2026-08-09")  # dienas atļauja
    problems = check_output.check_publish_gate([])
    assert any("nedela-2026-08-09.html" in p for p in problems), problems
    _approve_publish(publish_setup, key="nedela-2026-08-09")
    assert check_output.check_publish_gate([]) == []


def test_publish_gate_missing_approvals_table_hard_fails(tree, publish_setup):
    """Vecs DB bez tabulas nedrīkst nozīmēt „nav ko pārbaudīt"."""
    _page(tree)
    _approve_image(publish_setup)
    db = sqlite3.connect(publish_setup)
    db.execute("DROP TABLE publish_approvals")
    db.commit()
    db.close()
    problems = check_output.check_publish_gate([])
    assert any("nevar pārbaudīt" in p for p in problems), problems


def test_publish_gate_blocks_unapproved_analysis_until_approved(
        tree, publish_setup, monkeypatch, capsys):
    """Kļūme (2026-10-19): «Atradumu» lapa `analizes/<slug>.html` aizgāja live ar
    jebkuru deploy — vārti skatījās tikai blog/. Tagad tieši deploy.sh preflight
    komanda (`--publish-gate-only`) atsaka jaunai analīzei un laiž to cauri tikai
    pēc `approve_publish.py analizes/<slug>`."""
    _page(tree)  # apstiprināts pārskats — lai bloķē TIKAI analīze
    _approve_image(publish_setup)
    _approve_publish(publish_setup)
    (tree / "analizes").mkdir()
    (tree / "analizes" / "jauna-izpete.html").write_text("<html></html>", encoding="utf-8")
    (check_output.CONTENT_DIR / "analizes").mkdir(parents=True)
    (check_output.CONTENT_DIR / "analizes" / "jauna-izpete.md").write_text(
        "# Jauna izpēte\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["check_output.py", "--publish-gate-only"])

    assert check_output.main() == 1
    err = capsys.readouterr().err
    assert "analizes/jauna-izpete.html" in err
    assert "approve_publish.py analizes/jauna-izpete" in err

    spec = importlib.util.spec_from_file_location(
        "approve_publish", REPO / "scripts" / "approve_publish.py")
    approve_publish = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(approve_publish)
    assert approve_publish.approve("analizes/jauna-izpete", db_path=publish_setup,
                                   content_dir=check_output.CONTENT_DIR) == 0

    assert check_output.main() == 0
    assert "1 analīžu lapas, 1 apstiprinātas" in capsys.readouterr().out



# --- satura hešs (audits A1, 2026-11-03) ---
#
# Operatora lēmums: jebkurš satura labojums pēc apstiprināšanas prasa atkārtotu
# apstiprinājumu. Vārtiem jākrīt, ja saturs mainīts, ja hešs ir NULL un ja DB
# nav migrēta — nekad „iziet", jo nav ar ko salīdzināt.


def _load_approve_publish():
    spec = importlib.util.spec_from_file_location(
        "approve_publish", REPO / "scripts" / "approve_publish.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_brief_edited_after_approval_blocks_with_reapprove_command(
        tree, publish_setup, capsys):
    _page(tree)
    _approve_image(publish_setup)
    assert _load_approve_publish().approve("2026-08-09", db_path=publish_setup) == 0
    db = sqlite3.connect(publish_setup)
    db.execute("UPDATE context_notes SET content = '# T labots' WHERE id = 1")
    db.commit()
    db.close()
    problems = check_output.check_publish_gate([])
    assert any("blog/2026-08-09.html" in p and "saturs mainījies" in p
               and "approve_publish.py 2026-08-09" in p for p in problems), problems
    assert "1 saturs mainījies" in capsys.readouterr().out, "saucējs obligāts"


def test_brief_unchanged_after_approval_passes(tree, publish_setup):
    _page(tree)
    _approve_image(publish_setup)
    assert _load_approve_publish().approve("2026-08-09", db_path=publish_setup) == 0
    assert check_output.check_publish_gate([]) == []


def test_analysis_edited_after_approval_blocks(tree, publish_setup, capsys):
    (tree / "analizes").mkdir()
    (tree / "analizes" / "a.html").write_text("<html></html>", encoding="utf-8")
    md = check_output.CONTENT_DIR / "analizes" / "a.md"
    md.parent.mkdir(parents=True)
    md.write_text("# A\n", encoding="utf-8")
    assert _load_approve_publish().approve(
        "analizes/a", db_path=publish_setup, content_dir=check_output.CONTENT_DIR) == 0
    assert check_output._check_analysis_gate([]) == []
    md.write_text("# A labots\n", encoding="utf-8")
    problems = check_output._check_analysis_gate([])
    assert any("analizes/a.html" in p and "saturs mainījies" in p
               and "approve_publish.py analizes/a" in p for p in problems), problems
    assert "1 saturs mainījies" in capsys.readouterr().out


def test_image_swapped_after_approval_blocks(tree, publish_setup, tmp_path):
    """Līdz 2026-12-28 vārti redzēja tikai teksta maiņu: pēc operatora «jā» nomainīts
    vai pārrakstīts pārskata attēls aizgāja uz vietni bez jaunas atļaujas."""
    picture = tmp_path / "images" / "briefs" / "x.png"
    _page(tree)
    _approve_image(publish_setup)
    approve = _load_approve_publish().approve
    assert approve("2026-08-09", db_path=publish_setup) == 0
    assert check_output.check_publish_gate([]) == []

    picture.write_bytes(b"cits")                       # tas pats ceļš, cits attēls
    problems = check_output.check_publish_gate([])
    assert any("attēls mainījies" in p for p in problems), problems

    assert approve("2026-08-09", db_path=publish_setup) == 0
    db = sqlite3.connect(publish_setup)                # jaunāks apstiprināts attēls
    db.execute("INSERT INTO brief_images (note_id, image_path, prompt, model, width, height,"
               " generated_at, approved) VALUES (1, 'images/briefs/y.png', 'p', 'm', 1, 1, 'x', 1)")
    db.commit()
    db.close()
    assert any("attēls mainījies" in p for p in check_output.check_publish_gate([]))
    # y.png faila diskā nav: atkārtota atļauja to nedrīkst «apstiprināt».
    assert approve("2026-08-09", db_path=publish_setup) == 0
    assert any("attēls mainījies" in p for p in check_output.check_publish_gate([]))


def test_null_hash_blocks(tree, publish_setup):
    """Rinda bez heša (pirms A1 vai ar roku) nav atļauja konkrētam saturam."""
    _page(tree)
    _approve_image(publish_setup)
    db = sqlite3.connect(publish_setup)
    db.execute(
        "INSERT INTO publish_approvals (subject_key, approved_at, content_sha256)"
        " VALUES ('2026-08-09', '2026-08-09 21:00:00', NULL)"
    )
    db.commit()
    db.close()
    problems = check_output.check_publish_gate([])
    assert any("nav satura heša" in p and "approve_publish.py 2026-08-09" in p
               for p in problems), problems


def test_gate_without_hash_column_fails_loudly(tree, publish_setup):
    """Nemigrēta DB (tabula bez `content_sha256`) nedrīkst nozīmēt „iziet"."""
    _page(tree)
    _approve_image(publish_setup)
    (tree / "analizes").mkdir()
    (tree / "analizes" / "a.html").write_text("<html></html>", encoding="utf-8")
    db = sqlite3.connect(publish_setup)
    db.execute("DROP TABLE publish_approvals")
    db.execute("CREATE TABLE publish_approvals (subject_key TEXT PRIMARY KEY,"
               " approved_at TEXT NOT NULL)")
    db.execute("INSERT INTO publish_approvals VALUES ('2026-08-09', 'x')")
    db.execute("INSERT INTO publish_approvals VALUES ('analizes/a', 'x')")
    db.commit()
    db.close()
    problems = check_output.check_publish_gate([])
    assert sum("DB kļūda" in p for p in problems) == 2, problems


@pytest.mark.parametrize("leak", [
    '<span class="badge">None · procesā</span>',          # _bill_card, current_stage NULL
    '<span class="party-tag">None</span>',                 # spriedzes/saites, bezpartejisks
    '<div style="border-left: 4px solid None;">',          # partijas.html, SV-AJ color NULL
    '<div style="--party-color: None;">',                  # partija/politician profile
    '<tr data-target-party="None">',                       # saites filtra atribūts
])
def test_python_none_in_html_is_caught(tree, leak):
    """Failure: a NULL DB field reaches `{{ x }}` without `{% if %}`, and the
    page prints the literal Python `None` (2026-09-28: 99× «None · procesā» on
    32 bill pages, «None» party tags, SV-AJ `solid None`). No other gate reads
    rendered text, so it stayed live for weeks."""
    _write(tree, "index.html", leak)
    problems = check_output.check_none_leaks([])
    assert any(p.startswith("index.html:") for p in problems), problems


def test_none_as_ordinary_word_passes(tree):
    """The gate must not fire on prose — «None» only as a whole-node / CSS value."""
    _write(tree, "index.html", "<p>None of the above · Nonexistent</p>")
    assert check_output.check_none_leaks([]) == []


def test_bare_internal_id_in_brief_prose_is_reported(tree, capsys):
    """Failure: published briefs leaked «claim #14391 dzēsts kā #11253
    dublikāts», «piezīme #260», «confirmed=0» into reader text (2026-10-14).
    The same IDs inside a link or an HTML comment are fine."""
    (tree / "blog").mkdir()
    (tree / "blog" / "2026-08-10.html").write_text(
        "<p>Pretruna atsaukta (confirmed=0), claim #14391 dzēsts kā #11253"
        " (spriedze #108).</p>",
        encoding="utf-8",
    )
    (tree / "blog" / "2026-08-11.html").write_text(
        '<p>Skat. <a href="/pretrunas/25.html">pretruna #25 (#11253)</a>.</p>'
        "<!-- claim #14391 confirmed=0 --><p style=\"color:#333333\">&#1234; teksts</p>",
        encoding="utf-8",
    )
    findings = check_output.check_bare_ids([])
    assert {f.split(":", 1)[0] for f in findings} == {"blog/2026-08-10.html"}, findings
    assert len(findings) == 4, findings
    assert "pārbaudītas 2 blog lapas" in capsys.readouterr().out


_NOINDEX_PAGE ='<html><head><meta name="robots" content="noindex"></head><body>x</body></html>'


def test_noindex_page_is_not_required_in_sitemap(tree):
    """Atsauktas pretrunas labojuma lapa (2026-09-30) ir kokā, lai publicētu
    pārskatu saites izšķirtos, bet ir noindex — sitemap to NEdrīkst prasīt,
    citādi katrs atsaukums nogāž deploy."""
    _write(tree, "index.html", "x")
    (tree / "politiki" / "kads.html").unlink()
    (tree / "pretrunas").mkdir()
    (tree / "pretrunas" / "27.html").write_text(_NOINDEX_PAGE, encoding="utf-8")
    (tree / "sitemap.xml").write_text(
        "<urlset><url><loc>https://atmina.lv/index.html</loc></url></urlset>",
        encoding="utf-8",
    )
    assert check_output.check_sitemap([]) == []


def test_noindex_page_listed_in_sitemap_is_caught(tree):
    """Otrs virziens: noindex lapa sitemapā ir pretruna pašai sev."""
    _write(tree, "index.html", "x")
    (tree / "politiki" / "kads.html").unlink()
    (tree / "pretrunas").mkdir()
    (tree / "pretrunas" / "27.html").write_text(_NOINDEX_PAGE, encoding="utf-8")
    (tree / "sitemap.xml").write_text(
        "<urlset><url><loc>https://atmina.lv/index.html</loc></url>"
        "<url><loc>https://atmina.lv/pretrunas/27.html</loc></url></urlset>",
        encoding="utf-8",
    )
    problems = check_output.check_sitemap([])
    assert problems == ["sitemap.xml: noindex lapa sitemapā -> pretrunas/27.html"], problems
