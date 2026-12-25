"""Regression tests for compact, neutral daily/weekly brief presentation."""

from jinja2 import Environment

from src.render import blog
from src.render._orchestrator import _make_env


def _template_env() -> Environment:
    env = _make_env()
    env.globals["assets_version"] = "test"
    return env


def _daily_post(**overrides):
    post = {
        "title": "Dienas analīze — 2026-08-14",
        "display_title": "Dienas analīze",
        "headline": None,
        "type_label": "Dienas pārskats",
        "date": "2026-08-14",
        "date_slug": "2026-08-14",
        "created_at": "2026-08-14 23:00:00",
        "image_filename": None,
        "preview": "",
        "footer": {
            "doc_count": 3,
            "web": 1,
            "twitter": 1,
            "mentions": 1,
            "positions": 2,
            "votes": 0,
            "contradictions": 0,
            "updated": "14.08.2026 23:00",
        },
    }
    post.update(overrides)
    return post


def test_daily_stats_marker_is_canonical_position_count():
    plural = (
        "# Dienas analīze — 2026-08-14\n\n"
        "<!-- DIENAS STATS: 840 dokumenti · 40 pozīcijas "
        "(33 politiķu + 7 auditorijas) · 0 pretrunas -->\n\n"
        "## Galvenās tēmas\n"
    )
    singular = "<!-- DIENAS STATS: 3 dokumenti · 1 pozīcija · 0 pretrunas -->"
    singular_with_later_plural = singular + "\n<p>Citur · 5 pozīcijas.</p>"

    assert blog._parse_daily_position_count(plural) == 40
    assert blog._parse_daily_position_count(singular) == 1
    assert blog._parse_daily_position_count(singular_with_later_plural) == 1
    assert blog._parse_daily_position_count("# Vecs pārskats bez marķiera") is None


def test_daily_footer_labels_canonical_visible_position_count():
    """Footer states that the count covers the positions shown in the brief."""
    html = _template_env().get_template("blog-post.html.j2").render(
        post=_daily_post(),
        content_html="<p>Saturs.</p>",
        toc=None,
        prev_post=None,
        next_post=None,
        latest_analysis=None,
        BASE_URL="https://atmina.lv",
    )

    assert "Pārskatā iekļautās pozīcijas:</strong> 2" in html
    assert "2 pārskatā iekļautās pozīcijas" not in html
    assert "2 jaunas pozīcijas" not in html
    assert "2 politiķu pozīcijas" not in html
