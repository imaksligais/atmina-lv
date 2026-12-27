"""Atbalsta ceļš: lapa, izvēlne, kājene un teikums pārskatos.

Caur ĪSTO orķestratoru uz komitētās render fikstūras DB. Kļūmes, ko tas ķer:
- kāda virsma ved pa taisno uz Patreon, nevis uz mūsu lapu (arī iesaldētās curated/ lapas);
- teikums ielīst sintēzēs vai tematiskajās analīzēs (kopīgs blog-post.html.j2);
- teikums pārskatā atgriežas lapas beigās (tur līdz 2026-12-11 tas bija 96 % dziļumā)
  vai parādās divreiz; nedēļas formātam bez «Galvenais» tas pazūd;
- atbalsta poga ved uz Patreon sākumlapu, kur 3 € nav redzami.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from src.db import get_db

PATREON = 'href="https://atbalsts.atmina.lv"'
PATREON_JOIN = 'href="https://atbalsts.atmina.lv/membership"'
LINE = 'class="support-line"'
# Jaunais nedēļas formāts: ievada sadaļas nav, stāsti uzreiz.
WEEKLY = ("# Nedēļas analīze — 2026-05-25 līdz 2026-05-31\n\n## Pirmais stāsts\n\nTeksts.\n\n"
          "## Otrais stāsts\n\nTeksts.\n\n## Īsumā\n\n- Punkts.\n\n## Ko gaidīt\n\n- Punkts.\n")


@pytest.fixture(scope="module")
def site(tmp_path_factory, render_fixture_db):
    import src.render._orchestrator as orch
    from src.render._common import og_render

    def _fake_shoot(todo):
        for out_path, _html in todo:
            Path(out_path).write_bytes(b"png")
            yield out_path

    out = tmp_path_factory.mktemp("atbalsts")
    db_path = str(tmp_path_factory.mktemp("atbalsts_db") / "fixture.db")
    shutil.copy2(render_fixture_db, db_path)
    db = get_db(db_path)
    # Fikstūrā nedēļas pārskata nav; subjekta datums pirms 2026-08-18 = publicēts.
    db.execute(
        "INSERT INTO context_notes (topic, note_type, content, created_at) VALUES "
        "('nedēļas analīze 2026-05-25 līdz 2026-05-31', 'weekly_brief',"
        " ?, '2026-05-31 20:00:00')", (WEEKLY,))
    db.commit()
    db.close()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(og_render, "_shoot", _fake_shoot)
        for name in ("_download_chart_js", "_download_annotation_plugin", "_download_d3"):
            mp.setattr(orch, name, lambda *a, **k: None)
        orch.generate_public_site(
            db_path=db_path, output_dir=str(out),
            only={"static", "blog", "analizes", "sintezes", "statistika", "finanses"},
        )
    return out / "atmina"


def test_support_link_and_line_on_every_surface(site):
    def read(rel: str) -> str:
        return (site / rel).read_text(encoding="utf-8")

    assert "https://atmina.lv/atbalsts.html<" in read("sitemap.xml")

    # Kājene un izvēlne «Vairāk»: saknes lapas un iesaldētās curated/ lapas reizē.
    for rel in ("about.html", "kontakti.html", "404.html", "finanses.html", "statistika/IBE010.html"):
        page = read(rel)
        assert PATREON not in page, rel
        assert 'class="nav-more-aside"' in page, rel
        assert 'atbalsts.html">Atbalstīt</a>' in page.split("<footer")[1], rel

    def has_line(sub: str) -> dict[str, bool]:
        return {p.stem: LINE in p.read_text(encoding="utf-8")
                for p in sorted((site / sub).glob("*.html"))}

    blog = has_line("blog")
    assert any(s.startswith("nedela-") for s in blog) and any(not s.startswith("nedela-") for s in blog)
    for stem in blog:
        page = read(f"blog/{stem}.html")
        assert page.count(LINE) == 1, stem
        # Aiz ievada, pirms pārējā satura: dienas pārskatā aiz dienas ziņām, pirms tēmām,
        # nedēļas stāstos tieši pirms «Īsumā».
        before, after = page.split(LINE)
        if stem.startswith("nedela-"):
            assert "Otrais stāsts</h2>" in before and "Īsumā</h2>" in after, stem
        else:
            assert "brief-lead" in before and "brief-topics" not in before, stem
            assert "brief-topics" in after, stem

    analyses = has_line("analizes")
    from src.render.analyses import _load_analyses
    atradumi = {a["slug"] for a in _load_analyses() if a["kind"] == "atradums"} & set(analyses)
    assert atradumi and set(analyses) - atradumi  # saucējs: abi veidi kokā ir
    assert {s for s, on in analyses.items() if on} == atradumi

    synt = has_line("sintezes")
    assert synt and not any(synt.values())


def test_support_page_names_the_month_and_links_to_patreon(site):
    # Īsā adrese postiem: bez šīs rindas Cloudflare atdod 404.
    redirects = (site / "_redirects").read_text(encoding="utf-8")
    assert "/ /index.html 200" in redirects and "/atbalsts /atbalsts.html 301" in redirects
    html = (site / "atbalsts.html").read_text(encoding="utf-8")
    assert PATREON_JOIN in html and PATREON not in html
    about = (site / "about.html").read_text(encoding="utf-8")
    for month, amount in (("oktobrī", "10,10&nbsp;€"), ("novembrī", "10,45&nbsp;€")):
        assert f"2026. gada {month}" in html and amount in html
        assert f"<span>{month.capitalize()} saņēmām no atbalstītājiem</span><b>{amount}</b>" in about
    assert "ap 200&nbsp;€" in html and "ap 200&nbsp;€" in about
    assert '<meta property="og:image" content="https://atmina.lv/assets/og/atbalsts.png">' in html
    assert (site / "assets/og/atbalsts.png").exists()
