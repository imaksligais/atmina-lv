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
