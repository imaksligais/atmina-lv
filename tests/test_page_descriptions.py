"""Katrai galvenajai lapai ir savs apraksts meklētājam un kopīgotajai saitei.

Kļūme (dzīvajā līdz 2026-12-23): 13 lapas, arī «Pretrunas» un «Balsojumi», mantoja
sākumlapas `meta description`, tāpēc Google un X rādīja vienu tekstu visām.
"""
import re
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
BLOCK = re.compile(r"\{% block description -?%\}(.+?)\{%-? endblock", re.S)


def test_every_page_but_the_homepage_has_its_own_description():
    pages = {p.name: p.read_text(encoding="utf-8") for p in TEMPLATES.glob("*.html.j2")}
    pages = {n: s for n, s in pages.items() if '{% extends "base.html.j2" %}' in s and n != "index.html.j2"}
    assert len(pages) >= 25  # saucējs: tukšs glob nedrīkst iziet
    texts = {n: BLOCK.search(s) for n, s in pages.items()}
    missing = sorted(n for n, m in texts.items() if not m)
    assert not missing, f"bez sava apraksta: {missing}"
    static = [m[1] for m in texts.values() if "{" not in m[1]]
    assert len(static) == len(set(static)) and not [s for s in static if len(s) > 160]
