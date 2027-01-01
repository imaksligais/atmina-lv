"""Raksta galva: virsraksts un ievads PIRMS vāka, un datu vākam lapā nav sava virsraksta.

Kļūme, ko tas ķer: 720 px augsts vāks bīdīja virsrakstu zem pirmā ekrāna, un
datu vāks lapā atkārtoja virsrakstu (operators 2026-12-26).
"""
from __future__ import annotations

import pytest
from PIL import Image

from src.render import _orchestrator as orch
from src.render._orchestrator import _make_env
from src.render.analyses import render_analyses
from src.render.article_cover import parse_cover


def _env():
    env = _make_env()
    for name in ("lv_date", "lv_date_short", "lv_dates_in_text"):
        env.filters[name] = getattr(orch, name)
    env.globals["assets_version"] = "test"
    return env


def _analysis(slug: str, fm: dict) -> dict:
    return {
        "slug": slug, "title": "Virsraksts", "date": "2026-10-24", "description": "Apraksts",
        "kind": "tematiska", "image_filename": f"{slug}-vaks.png", "content_html": "<p>x</p>",
        "cover": parse_cover(slug, fm),
    }


def test_data_cover_is_cropped_and_follows_title_and_lead(tmp_path):
    img = tmp_path / "images" / "analizes"
    img.mkdir(parents=True)
    # Sarkanā josla = vāka paša virsraksts, zilais = dati.
    for name, size, head in (("a-vaks.png", (1600, 900), 200), ("a-vaks-mob.png", (1080, 2000), 400)):
        cover = Image.new("RGB", size, "blue")
        cover.paste("red", (0, 0, size[0], head))
        cover.save(img / name)
    render_analyses(_env(), tmp_path, [_analysis("a", {
        "lead": "Ievads par 5,04 milj. €.",
        "cover": {"layout": "wide", "crop": [0, 220, 1600, 900], "crop_mob": [0, 420, 1080, 2000],
                  "note": "Atruna."},
    })])
    page = (tmp_path / "analizes" / "a.html").read_text(encoding="utf-8")
    order = [page.index(s) for s in (
        '<h1 class="art-title">Virsraksts', "Ievads par 5,04\u00a0milj.\u00a0€.",
        'media="(max-width: 700px)" srcset="../images/analizes/a-vaks-lapa-mob.webp"',
        'src="../images/analizes/a-vaks-lapa.webp"', "Atruna.",
    )]
    assert order == sorted(order)
    for name, size in (("a-vaks-lapa.webp", (1600, 680)), ("a-vaks-lapa-mob.webp", (1080, 1580))):
        with Image.open(img / name) as out:
            assert out.size == size
            r, _g, b = out.convert("RGB").getpixel((size[0] // 2, 2))
            assert b > 200 and r < 60


@pytest.mark.parametrize("fm", [
    {"cover": {"layout": "wide"}},                    # datu vāks bez izgriezuma = divi virsraksti
    {"cover": {"layout": "plats", "crop": [0, 0, 1, 1]}},
    {"cover": {"crop": [10, 0, 5, 5]}},
    {"cover": {"krop": [0, 0, 1, 1]}},
    {"lead": "x" * 201},
])
def test_bad_cover_frontmatter_stops(fm):
    with pytest.raises(ValueError):
        parse_cover("x.md", fm)


def test_theme_switch_does_not_move_the_article_head(tmp_path):
    """Tumšās tēmas mala ap datu vāku kādreiz bija padding: lapa zem attēla nolēca par 19 px."""
    sync_api = pytest.importorskip("playwright.sync_api")
    css = (orch.ASSETS_DIR / "style.css").read_text(encoding="utf-8")
    svg = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1456' height='604'/%3E"
    with sync_api.sync_playwright() as pw:
        browser = pw.chromium.launch()
        one = f'<img src="{svg}" width="1456" height="604">'
        pair = "".join(f'<img class="theme-img-{t}" src="{svg}" width="{w}" height="{h}">'
                       for t, w, h in (("dark", 1300, 720), ("light", 1376, 768)))
        for layout, pics in (("fill", one), ("fill", pair), ("side", one), ("wide", one)):
            for width in (390, 1280):
                page = browser.new_page(viewport={"width": width, "height": 800})
                page.set_content(f"""<html data-theme="light"><style>{css}</style><header class="art-head art-head--{layout}">
                  <h1 class="art-title">T</h1><p class="art-lead">L</p><figure class="art-fig"><div class="art-pic">
                  {pics}</div><figcaption class="art-cap">C</figcaption></figure></header>""")
                rects = """t => { document.documentElement.dataset.theme = t;
                  return [...document.querySelectorAll('.art-head, .art-pic img, .art-cap')]
                    .filter(e => e.getClientRects().length).map(e => {
                    const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }); }"""
                light, dark = page.evaluate(rects, "light"), page.evaluate(rects, "dark")
                assert light[1][2] > 100, "attēls nav uzzīmēts"
                assert light == dark, (layout, width, light, dark)
                page.close()
        browser.close()
