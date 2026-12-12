"""Ritināmas joslas malas izbalē TIKAI, ja ir kur ritināt (good-css 5. kārta, C / I2–I3;
2026-10-21).

Kļūmes, ko tests ķer:
- Analīžu apakšcilnes telefonā (390 px) — 2 cilnes aiz malas, «SINTĒZ» nogriezts
  bez norādes, ka josla ritinās.
Paņēmiens — profila `.pp-tabs` (`animation-timeline: scroll(self inline)` +
`mask-image`): ja josla neritinās, laika līnija neaktīva → `--fade-*` = 0px.
Firefox bez scroll timeline — josla ritinās bez izbalēšanas.
"""
from __future__ import annotations

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

PROBE = """(sel) => {
  const el = document.querySelector(sel);
  const s = getComputedStyle(el);
  return {scrolls: el.scrollWidth > el.clientWidth + 1,
          start: s.getPropertyValue('--fade-start').trim(),
          end: s.getPropertyValue('--fade-end').trim(),
          mask: s.maskImage || s.webkitMaskImage,
          pageOverflow: document.documentElement.scrollWidth > window.innerWidth};
}"""

CASES = [("analizes.html", ".pagehead-tabs")]


def _probe(site, page_name, sel, width):
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # pragma: no cover — nav instalēta pārlūka
            pytest.skip(f"Chromium nav pieejams: {exc}")
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto((site / page_name).as_uri())
        page.wait_for_selector(sel)
        g = page.evaluate(PROBE, sel)
        browser.close()
    return g


@pytest.mark.parametrize(("page_name", "sel"), CASES)
def test_phone_row_scrolls_and_fades_only_the_far_edge(rendered_site, page_name, sel):
    g = _probe(rendered_site, page_name, sel, 390)
    assert g["scrolls"], f"{page_name} {sel} neritinās 390 px — gadījums tukšs: {g}"
    assert g["start"] == "0px" and g["end"] == "32px", f"izbalēšana nepareiza: {g}"
    assert "gradient" in g["mask"], g
    assert not g["pageOverflow"], f"lapa izplūst pāri ekrānam: {g}"


@pytest.mark.parametrize(("page_name", "sel"), CASES)
def test_desktop_row_without_overflow_has_no_fade(rendered_site, page_name, sel):
    g = _probe(rendered_site, page_name, sel, 1280)
    assert not g["scrolls"], g
    assert g["start"] == "0px" and g["end"] == "0px", f"izbalē arī neritināmu joslu: {g}"
