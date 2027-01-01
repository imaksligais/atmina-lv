"""Sākumlapas sākumpunkti un etiķetes (T2, 2026-09-05).

Pārbauda tikai to, ko maina T2:
  1. zem meklētāja ir divas parastas saites uz jau esošajām indeksa lapām;
  2. meklēšanas forma ar ``q`` un typeahead avotu paliek neskarta (jaunā
     navigācija NAV otrs meklētājs);
  3. hero kickers ir "No politiskās atmiņas", un "Uzmanības centrā"
     sākumlapā paliek tikai vienu reizi — kompozīta sekcijas H2;
  4. "Visvairāk pretrunu" kartītē ir konteksta atruna.

Renderē ``index.html.j2`` tieši ar minimālu kontekstu (Jinja ``Undefined``
klusē pārējos blokus) — šablona līgums, ne pilna vietnes ģenerēšana.
Atstarpēm un izkārtojumam virkņu testus nerakstām.
"""

from __future__ import annotations

import re
from pathlib import Path

from jinja2 import Environment

from src.render._orchestrator import _make_env

ENTRY_LINKS = [
    ("temas.html", "Izpēti tēmu"),
    ("personas.html", "Atrodi personu"),
]

DISCLAIMER = (
    "Skaits attiecas uz mūsu apkopotajiem avotiem un periodu; "
    "tas nav politiķu godīguma vērtējums."
)


def _env() -> Environment:
    env = _make_env()
    env.filters["lv_date"] = lambda s: s or ""
    env.filters["lv_plural"] = lambda n, *a, **k: ""
    env.filters["autolink_bills"] = lambda s, *a, **k: s
    env.filters["image_variant"] = lambda s, *a, **k: s
    env.globals["assets_version"] = "test"
    return env


def _render() -> str:
    """Minimāls konteksts: hero karuselis un pretrunu rangs ieslēgti, pārējais
    tukšs. Rangam vajag divas rindas, lai izrenderētos gan līderis, gan rinda."""
    rank_rows = [
        {"slug": "a-berzins", "name": "A Bērziņš", "count": 5,
         "party_color": "#112233", "has_photo": False},
        {"slug": "b-kalnina", "name": "B Kalniņa", "count": 3,
         "party_color": "#445566", "has_photo": False},
    ]
    return _env().get_template("index.html.j2").render(
        stats={},
        days_until_election=10,
        focus={},
        # Tukšs ``item``: karuseļa kartītes lauki nav šī testa priekšmets —
        # svarīgi tikai, ka hero bloks (un tā kickers) vispār renderējas.
        hero_items=[{"kind": "contradiction", "item": {}}],
        rankings={"most_contradictions": rank_rows},
        recent_votes=[],
        recent_briefs=[],
        trends_data={},
        BASE_URL="https://atmina.lv",
    )


def _entry_nav(html: str) -> str:
    m = re.search(r'<nav class="hero-entry".*?</nav>', html, re.S)
    assert m, "sākumpunktu saišu grupa nav izrenderēta"
    return m.group(0)


def test_entry_links_present_with_exact_hrefs():
    nav = _entry_nav(_render())
    for href, label in ENTRY_LINKS:
        assert f'href="{href}"' in nav, f"trūkst saites uz {href}"
        assert label in nav, f"trūkst etiķetes “{label}”"


def test_entry_links_work_without_js():
    """Parasti <a href> — bez inline handleriem un bez JS-atkarīgiem atribūtiem.

    CSP jau aizliedz inline JS visā šablonā (tests/test_no_inline_js.py); šeit
    svarīgs ir šaurākais fakts: šīs saites nav pogas, kam vajag skriptu.
    """
    nav = _entry_nav(_render())
    assert not re.search(r"""\son[a-z]+\s*=\s*["']""", nav, re.I)
    assert "<button" not in nav
    assert nav.count("<a ") == len(ENTRY_LINKS)


def test_search_form_survives_next_to_the_new_links():
    """Regresija: jaunā grupa nedrīkst aizstāt meklētāju vai ``q`` parametru."""
    html = _render()
    assert '<form class="hero-search" action="pozicijas.html" method="get"' in html
    assert 'name="q"' in html
    assert 'data-sg-index="data/sg-index.json"' in html  # typeahead avots


def test_hero_kicker_is_no_politiskas_atminas():
    html = _render()
    m = re.search(r'<div class="hero-feature-kicker">(.*?)</div>', html, re.S)
    assert m, "hero kickers nav izrenderēts"
    assert "No politiskās atmiņas" in m.group(1)


def test_uzmanibas_centra_paliek_tikai_kompozita_virsraksta():
    """Viena lieta = viens nosaukums (orķestratora lēmums 2026-09-05)."""
    html = _render()
    assert html.count("Uzmanības centrā") == 1
    assert '<h2 class="section-head-title">Uzmanības centrā</h2>' in html


def test_most_contradictions_card_carries_the_disclaimer():
    html = _render()
    start = html.index("Visvairāk pretrunu")
    end = html.find('<div class="rank-card">', start)
    card = html[start:] if end == -1 else html[start:end]
    assert DISCLAIMER in card, "atruna nav “Visvairāk pretrunu” kartītē"


def test_year_link_waits_for_publication_and_expires(render_fixture_db, tmp_path, monkeypatch):
    """Kļūme: sākumlapa ved uz gada lapu, kuras kokā vēl nav (404), vai saite paliek pēc janvāra vidus."""
    from freezegun import freeze_time

    import src.render._orchestrator as orch

    for name in ("_download_chart_js", "_download_annotation_plugin", "_download_d3"):
        monkeypatch.setattr(orch, name, lambda dest, *a, **k: Path(dest).write_text("", encoding="utf-8"))
    shown = {}
    for published, day in ((False, "2026-12-31"), (True, "2026-12-31"), (True, "2027-01-15"), (True, "2027-01-16")):
        monkeypatch.setattr(orch, "GADS_PUBLISHED", published)
        with freeze_time(f"{day} 09:00:00"):
            orch.generate_public_site(db_path=render_fixture_db, output_dir=str(tmp_path), only={"dashboard"})
        html = (tmp_path / "atmina" / "index.html").read_text(encoding="utf-8")
        shown[published, day] = 'class="hero-year" href="2026.html"' in html
    assert list(shown.values()) == [False, True, True, False], shown


def test_laime_link_shows_only_in_its_date_window(render_fixture_db, tmp_path, monkeypatch):
    """Svētku saite uz laime.html (operators 2026-12-23) ir līdz 6. janvārim
    ieskaitot. Kļūme: tā paliek sākumlapā pēc svētkiem vai pazūd par agru."""
    from freezegun import freeze_time

    import src.render._orchestrator as orch

    for name in ("_download_chart_js", "_download_annotation_plugin", "_download_d3"):
        monkeypatch.setattr(orch, name, lambda dest, *a, **k: Path(dest).write_text("", encoding="utf-8"))
    shown = {}
    for day in ("2026-12-22", "2026-12-23", "2027-01-06", "2027-01-07"):
        with freeze_time(f"{day} 09:00:00"):
            orch.generate_public_site(db_path=render_fixture_db, output_dir=str(tmp_path), only={"dashboard"})
        html = (tmp_path / "atmina" / "index.html").read_text(encoding="utf-8")
        shown[day] = 'class="hero-laime" href="laime.html"' in html
    assert shown == {"2026-12-22": False, "2026-12-23": True, "2027-01-06": True, "2027-01-07": False}
    assert (tmp_path / "atmina" / "laime.html").is_file()
