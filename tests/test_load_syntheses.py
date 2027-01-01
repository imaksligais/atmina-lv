"""Regression tests for `_load_syntheses` path resolution.

Locks down the F3g-pre invariant: synthesis-image existence check
resolves relative to the explicit `atmina_dir` arg, not CWD. Prevents
re-introduction of the pre-F3e fresh-worktree drift bug.
"""
from pathlib import Path

from bs4 import BeautifulSoup

from src.render.syntheses import (
    _enhance_synthesis_html,
    _load_syntheses,
    _map_syntheses_to_politicians,
)


def test_load_syntheses_uses_atmina_dir_for_image_lookup(tmp_path):
    """`has_image=True` only when the PNG exists under the *passed* atmina_dir."""
    atmina_dir = tmp_path / "atmina"
    img_dir = atmina_dir / "images" / "synthesis"
    img_dir.mkdir(parents=True)

    syn_dir = Path("wiki/synthesis")
    if not syn_dir.exists():
        # No synthesis markdowns to test against — assert empty list and stop.
        assert _load_syntheses(atmina_dir) == []
        return

    md_files = sorted(syn_dir.glob("*.md"))
    assert md_files, "wiki/synthesis must contain at least one .md fixture"
    target_slug = md_files[0].stem
    (img_dir / f"{target_slug}.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    syntheses = _load_syntheses(atmina_dir)
    by_slug = {s["slug"]: s for s in syntheses}
    assert by_slug[target_slug]["image_filename"] == f"{target_slug}.png"
    for slug, s in by_slug.items():
        if slug != target_slug:
            assert s["image_filename"] is None


def test_load_syntheses_empty_atmina_dir_yields_no_images(tmp_path):
    """Empty `atmina_dir` → every synthesis returns `image_filename=None`."""
    atmina_dir = tmp_path / "atmina"
    atmina_dir.mkdir()

    syntheses = _load_syntheses(atmina_dir)
    for s in syntheses:
        assert s["image_filename"] is None, (
            f"synthesis {s['slug']} unexpectedly has image_filename "
            f"despite empty atmina_dir"
        )


def test_load_syntheses_default_path_is_cwd_relative(monkeypatch, tmp_path):
    """Default arg `Path('output/atmina')` resolves CWD-relative — preserves
    pre-fix behavior for any future caller that omits the arg."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "wiki" / "synthesis").mkdir(parents=True)
    (tmp_path / "wiki" / "synthesis" / "test.md").write_text(
        "---\ntitle: Test\n---\n# Heading\n\nbody\n", encoding="utf-8"
    )
    (tmp_path / "output" / "atmina" / "images" / "synthesis").mkdir(parents=True)
    (tmp_path / "output" / "atmina" / "images" / "synthesis" / "test.png").write_bytes(
        b"\x89PNG\r\n\x1a\n"
    )

    syntheses = _load_syntheses()  # default arg path

    assert len(syntheses) == 1
    assert syntheses[0]["slug"] == "test"
    assert syntheses[0]["image_filename"] == "test.png"


def test_synthesis_in_rows_keeps_widget_anchor_and_corrections(monkeypatch, tmp_path):
    """Rindās pārbūvēta sintēze: vidžets un vecā sadaļas saite paliek rindā,
    labojums redzams lapā. Kļūme: pārbūvē kaut kas klusi pazūd."""
    monkeypatch.chdir(tmp_path)
    widgets = _widgets_root(tmp_path / "wiki", monkeypatch)
    (widgets / "raksts").mkdir(parents=True)
    (widgets / "raksts" / "karte.html").write_text('<div class="syn-w">Karte</div>', encoding="utf-8")
    (tmp_path / "wiki" / "synthesis" / "raksts.md").write_text("""\
---
title: Raksts
---
# Raksts

**Avoti:** reģistrs | **Dati uz:** 2026. gada 1. maijs

## Vienkāršiem vārdiem

Kopsavilkums.

## Kas notika

<!-- FAKTS: 5 | notikumi -->

Atbilde.

<span id="veca-sadala"></span>

[vidžets:karte]

## Ko mēs neapgalvojam

- Atruna.

## Labojumi un papildinājumi

- 2026-12-27 | labots | Izlabots gads.
""", encoding="utf-8")

    page = _load_syntheses(tmp_path)[0]
    soup = BeautifulSoup(page["content_html"], "html.parser")
    row = soup.select_one("details.fp-row")
    assert page["finding"] and page["toc"] == []
    assert row.select_one(".syn-w").get_text() == "Karte"
    assert row.select_one("#veca-sadala")
    assert "Izlabots gads." in soup.get_text() and "Atruna." in soup.get_text()


# ── _enhance_synthesis_html: post-sanitize enrichment ───────────────────

# The sanitized rendered form of a widget marker is literally
# ``<p>[vidžets:NAME]</p>`` — bleach leaves the square brackets and the LV
# ``ž`` untouched (verified 2026-07-09).
def _widgets_root(tmp_path, monkeypatch):
    """Point `_enhance_synthesis_html`'s widget lookup at a tmp WIKI_DIR."""
    import src.render.syntheses as syn_mod
    monkeypatch.setattr(syn_mod, "WIKI_DIR", tmp_path)
    return tmp_path / "synthesis" / "widgets"


def test_enhance_wraps_tables_in_scroll_div():
    html = (
        "<table>\n<thead><tr><th>A</th></tr></thead>"
        "<tbody><tr><td>x</td></tr></tbody>\n</table>"
    )
    out, toc = _enhance_synthesis_html(html, "some-slug")
    assert '<div class="table-scroll">' in out
    assert out.count("<table") == 1
    # Wrap opens before the table and closes after it.
    assert out.index('<div class="table-scroll">') < out.index("<table")
    assert out.strip().endswith("</div>")


def test_enhance_injects_existing_widget_unsanitized(tmp_path, monkeypatch):
    widgets = _widgets_root(tmp_path, monkeypatch)
    wdir = widgets / "my-slug"
    wdir.mkdir(parents=True)
    # Widget uses div+class that the bleach whitelist forbids — proves the
    # injected content is NOT re-sanitized.
    (wdir / "saraksti.html").write_text(
        '<div class="syn-w-saraksti"><span>JV</span></div>', encoding="utf-8"
    )
    html = "<p>intro</p>\n<p>[vidžets:saraksti]</p>\n<p>outro</p>"
    out, _toc = _enhance_synthesis_html(html, "my-slug")
    assert '<div class="syn-w-saraksti">' in out
    assert "[vidžets:saraksti]" not in out


def test_enhance_widget_content_is_not_sanitized(tmp_path, monkeypatch):
    """Widget div+class survives — the SEC-01 carve-out for trusted widgets."""
    widgets = _widgets_root(tmp_path, monkeypatch)
    wdir = widgets / "s"
    wdir.mkdir(parents=True)
    (wdir / "w.html").write_text(
        '<div class="syn-widget" id="w1">ok</div>', encoding="utf-8"
    )
    out, _toc = _enhance_synthesis_html("<p>[vidžets:w]</p>", "s")
    assert 'class="syn-widget"' in out
    assert 'id="w1"' in out


def test_enhance_missing_widget_drops_marker_without_crash(tmp_path, monkeypatch, caplog):
    _widgets_root(tmp_path, monkeypatch)  # empty — no widget files
    import logging
    html = "<p>before</p>\n<p>[vidžets:nope]</p>\n<p>after</p>"
    with caplog.at_level(logging.WARNING):
        out, _toc = _enhance_synthesis_html(html, "s")
    assert "[vidžets:nope]" not in out
    assert "<p>before</p>" in out and "<p>after</p>" in out
    assert any("nope" in r.message for r in caplog.records)


def test_enhance_h2_gets_id_and_toc_is_correct():
    html = "<h2>Konteksts</h2><p>a</p><h2>Karte</h2><p>b</p><h2>Klusēšana</h2>"
    out, toc = _enhance_synthesis_html(html, "s")
    assert '<h2 id="konteksts">Konteksts</h2>' in out
    assert '<h2 id="karte">Karte</h2>' in out
    assert toc == [
        {"id": "konteksts", "title": "Konteksts"},
        {"id": "karte", "title": "Karte"},
        {"id": "klusesana", "title": "Klusēšana"},
    ]


def test_enhance_h2_ids_are_unique():
    html = "<h2>Karte</h2><h2>Karte</h2><h2>Karte</h2>"
    out, toc = _enhance_synthesis_html(html, "s")
    assert [t["id"] for t in toc] == ["karte", "karte-2", "karte-3"]
    assert 'id="karte-2"' in out and 'id="karte-3"' in out


def test_enhance_empty_dash_cell_gets_cell_empty_class():
    html = "<table><tbody><tr><td>x</td><td>—</td></tr></tbody></table>"
    out, _toc = _enhance_synthesis_html(html, "s")
    assert '<td class="cell-empty">—</td>' in out
    # Non-empty cell untouched.
    assert "<td>x</td>" in out


def test_enhance_empty_dash_cell_with_align_attr():
    html = '<table><tbody><tr><td align="center">—</td></tr></tbody></table>'
    out, _toc = _enhance_synthesis_html(html, "s")
    # `_label_table_cells` re-serializes via bs4, which sorts attributes —
    # assert the muted td keeps BOTH attrs, not a fixed attribute order.
    assert 'class="cell-empty"' in out
    assert 'align="center"' in out
    assert ">—</td>" in out


def test_enhance_does_not_double_wrap_widget_table(tmp_path, monkeypatch):
    """A widget that wraps its own table isn't wrapped again."""
    widgets = _widgets_root(tmp_path, monkeypatch)
    wdir = widgets / "s"
    wdir.mkdir(parents=True)
    (wdir / "m.html").write_text(
        '<div class="table-scroll"><table><tr><td>a</td></tr></table></div>',
        encoding="utf-8",
    )
    out, _toc = _enhance_synthesis_html("<p>[vidžets:m]</p>", "s")
    assert out.count("table-scroll") == 1


# ── td[data-label]: mobilā kartīšu etiķetes ──────────────────────────
# Backlog «Sintēžu tabulas mobilajā ir kartītes BEZ kolonnu etiķetēm»:
# ≤768 px CSS pārvērš `.post-content table` rindas kartītēs un etiķete virs
# šūnas nāk no `td[data-label]::before`. Etiķetes pieliek `_label_table_cells`
# (`src.render._common`) — šeit tās jābūt uz sintēzes markdown tabulām,
# bet NE uz `syn-*` vidžetu tabulām (tās jau ir kartītes ar savu struktūru).


def test_enhance_adds_data_label_matching_header_text():
    html = (
        "<table><thead><tr><th>Tēma</th><th>Summa</th></tr></thead>"
        "<tbody><tr><td>Aizsardzība</td><td>5% no IKP</td></tr></tbody></table>"
    )
    out, _toc = _enhance_synthesis_html(html, "s")
    assert '<td data-label="Tēma">Aizsardzība</td>' in out
    assert '<td data-label="Summa">5% no IKP</td>' in out


def test_enhance_data_label_failsafe_on_cell_count_mismatch():
    """Rindas šūnu skaits ≠ galvenes kolonnu skaits → tabula neaiztikta."""
    html = (
        "<table><thead><tr><th>A</th><th>B</th></tr></thead>"
        "<tbody><tr><td>x</td></tr></tbody></table>"
    )
    out, _toc = _enhance_synthesis_html(html, "s")
    assert "data-label" not in out


def test_enhance_widget_table_gets_no_data_labels(tmp_path, monkeypatch):
    """Vidžetu tabulas etiķetes NEVAJAG — tās jau ir kartītes ar savu struktūru."""
    widgets = _widgets_root(tmp_path, monkeypatch)
    wdir = widgets / "s"
    wdir.mkdir(parents=True)
    (wdir / "m.html").write_text(
        "<table><thead><tr><th>H</th></tr></thead>"
        "<tbody><tr><td>v</td></tr></tbody></table>",
        encoding="utf-8",
    )
    out, _toc = _enhance_synthesis_html("<p>[vidžets:m]</p>", "s")
    assert "data-label" not in out


def test_enhance_empty_dash_cell_muted_before_labeling():
    """`<td>—</td>` saglabā `cell-empty` UN iegūst `data-label` — muting
    skrien pirms etiķetēšanas, citādi `data-label` atribūts salauztu
    `_EMPTY_TD_RE` matchi un tukšā šūna vairs neklusinātos."""
    html = (
        "<table><thead><tr><th>Tēma</th><th>Summa</th></tr></thead>"
        "<tbody><tr><td>x</td><td>—</td></tr></tbody></table>"
    )
    out, _toc = _enhance_synthesis_html(html, "s")
    assert 'class="cell-empty"' in out
    assert 'data-label="Summa"' in out


def test_map_politicians_ambiguous_surname_links_nobody_and_warns(capsys):
    """Failure (T1): a bare surname shared by two active politicians was linked
    to whoever came first in the list (old first-match `break`), so a synthesis
    about Ainārs Šlesers could land on Ričards's profile. Now: no link + stderr
    warning naming the page, the token and both candidates; a full slug still
    links exactly one politician."""
    pols = [
        {"id": 1, "slug": "ainars-slesers"},
        {"id": 2, "slug": "ricards-slesers"},
    ]
    ambiguous = {"slug": "lapa-a", "politicians": ["slesers"]}
    explicit = {"slug": "lapa-b", "politicians": ["ainars-slesers"]}

    result = _map_syntheses_to_politicians([ambiguous, explicit], pols)

    assert result == {1: [explicit]}
    err = capsys.readouterr().err
    assert "lapa-a" in err and "'slesers'" in err
    assert "ainars-slesers" in err and "ricards-slesers" in err
