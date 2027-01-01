"""Render sintezes/<slug>.html — cross-cutting synthesis pages from
``wiki/synthesis/*.md``.

Phase F3f.5 carve-out from ``src/generate.py``. Companion to
``src/render/analyses.py`` — split semantically because syntheses
have a 1:N politician mapping (``_map_syntheses_to_politicians``)
consumed by ``render_politicians`` (F3b), while analyses do not.

``_load_syntheses(atmina_dir=...)`` was made worktree-portable in
F3g-pre (PR #11); see ``tests/test_load_syntheses.py``.

Sub-page boundary: imports only from ``src.render._common``, the leaf
constant modules (``src.image_variants``, ``src.topic_map``) and stdlib.
"""

from __future__ import annotations

import html as _html
import logging
import re
import sys
from pathlib import Path
from typing import Any

import markdown
from jinja2 import Environment

from src.render.article_cover import cover_context, parse_cover
from src.render.finding_page import (
    build_finding_page, is_finding_page, parse_updates, render_updates, updates_label,
)
from src.render._common import (
    BASE_URL,
    WIKI_DIR,
    _label_table_cells,
    _parse_frontmatter,
    _render_page,
    _slugify,
    _wrap_tables,
    escape_year_list_markers,
)
from src.topic_map import TOPIC_GROUPS

logger = logging.getLogger(__name__)

# Reverse map slug → canonical topic-group name. Frontmatter ``topics``
# historically carried slugs (``koalicija-un-partijas``), but the topic
# destination pages match on the canonical NAME
# (``src/render/topics.py::_fetch_topic_detail``: ``name in s["topics"]``),
# so 8 of 9 syntheses attached nowhere. Normalize once at load time.
_TOPIC_SLUG_TO_NAME: dict[str, str] = {_slugify(n): n for n in TOPIC_GROUPS}

# A widget marker is a paragraph whose entire content is ``[vidžets:NAME]``.
# `markdown` wraps a standalone line in ``<p>...</p>``; `bleach` does NOT
# touch the square brackets or the LV letter ``ž`` (they are text, not markup),
# so the sanitized form is literally ``<p>[vidžets:NAME]</p>``. NAME is
# ``[a-z0-9-]+``. Matched against the real rendered form (not the raw markdown),
# per the bleach-may-rewrite caution in the 2026-07-09 redesign plan.
_WIDGET_MARKER_RE = re.compile(r"<p>\s*\[vidžets:([a-z0-9-]+)\]\s*</p>")

# ``<td>—</td>`` incl. an optional ``align`` attribute (markdown `tables` emits
# ``align="center"`` etc.). Only a bare em-dash cell is treated as "empty".
_EMPTY_TD_RE = re.compile(r"<td( align=\"[a-z]+\")?>—</td>")

# ``<h2>text</h2>`` — capture inner HTML for the id slug + TOC title.
_H2_RE = re.compile(r"<h2>(.*?)</h2>", re.DOTALL)


def _enhance_synthesis_html(
    content_html: str, slug: str
) -> tuple[str, list[dict[str, str]]]:
    """Post-sanitize enrichment of a synthesis page's HTML.

    Runs AFTER ``_sanitize_html`` and applies, in order:

    a. **Empty-cell muting (authored markdown).** ``<td>—</td>`` (with an
       optional ``align`` attr) gains ``class="cell-empty"``. Runs FIRST:
       once (b) has added ``data-label`` to a ``<td>``, the bare
       ``<td>—</td>`` pattern no longer matches it.
    b. **Mobile column labels.** ``_label_table_cells`` adds each ``<td>``'s
       column header as ``data-label`` (the ≤768 px card layout reads it via
       ``td[data-label]::before``) and segments long prose cells. Runs BEFORE
       widget injection on purpose: ``syn-*`` widget tables are already cards
       with their own structure and must NOT get labels (backlog vietne-ui).
    c. **Widget injection.** A paragraph whose content is exactly
       ``[vidžets:NAME]`` (rendered by markdown+bleach as
       ``<p>[vidžets:NAME]</p>``; ``NAME`` = ``[a-z0-9-]+``) is replaced by the
       raw contents of ``wiki/synthesis/widgets/<slug>/<NAME>.html`` **without
       sanitization**. This is a deliberate SEC-01 carve-out: widget files are
       repo-authored and trusted exactly like Jinja templates, so they may use
       ``div``/``span``/``class`` that the bleach whitelist forbids in
       user-facing markdown. Missing file → the marker is dropped from the HTML
       and a ``logger.warning`` is emitted (render never crashes). Matching is
       done against the real rendered form, since bleach can rewrite the source.
    d. **Table scroll wrap.** Every ``<table>…</table>`` not already inside a
       ``div.table-scroll`` is wrapped in one (fixes mobile overflow). Widget
       tables are wrapped too unless the widget author already wrapped them.
    e. **Empty-cell muting (widget tables).** Same pass as (a), repeated
       because (a) predates injection — a widget ``<td>—</td>`` mutes too.
    f. **h2 anchors + TOC.** Each ``<h2>`` gets a unique ``id`` (via
       ``_slugify``, deduped with ``-2``/``-3`` suffixes). Returns a TOC list
       ``[{"id", "title"}]`` for the template.

    Returns ``(enhanced_html, toc)``.
    """
    def _mute_cell(m: re.Match) -> str:
        align = m.group(1) or ""
        return f'<td class="cell-empty"{align}>—</td>'

    # (a) Empty-cell muting — before labeling, whose data-label attr would
    #     break the bare `<td>—</td>` match.
    html = _EMPTY_TD_RE.sub(_mute_cell, content_html)

    # (b) td[data-label] — authored markdown tables only; widget tables are
    #     not in the HTML yet (injected at (c)), which is exactly the intent.
    html = _label_table_cells(html)

    # (c) Widget injection — before the table wrap so injected tables also wrap.
    widget_dir = WIKI_DIR / "synthesis" / "widgets" / slug

    def _inject(m: re.Match) -> str:
        name = m.group(1)
        widget_path = widget_dir / f"{name}.html"
        if not widget_path.exists():
            logger.warning(
                "Synthesis %s: widget %r not found (%s) — marker dropped",
                slug, name, widget_path,
            )
            return ""
        return widget_path.read_text(encoding="utf-8")

    html = _WIDGET_MARKER_RE.sub(_inject, html)

    # (d) Table scroll wrap — skip a table already wrapped by a widget author.
    html = _wrap_tables(html)

    # (e) Empty-cell muting, second pass — covers widget tables injected at (c).
    html = _EMPTY_TD_RE.sub(_mute_cell, html)

    # (f) h2 anchors + TOC.
    html, toc = _add_h2_anchors(html)
    return html, toc


def _add_h2_anchors(html: str) -> tuple[str, list[dict[str, str]]]:
    """Add a unique ``id`` to every ``<h2>`` and return the TOC list."""
    toc: list[dict[str, str]] = []
    seen: dict[str, int] = {}

    def _sub(m: re.Match) -> str:
        inner = m.group(1)
        # Strip any nested tags for the slug/title text.
        text = _html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        base = _slugify(text) or "sadala"
        n = seen.get(base, 0) + 1
        seen[base] = n
        anchor = base if n == 1 else f"{base}-{n}"
        toc.append({"id": anchor, "title": text})
        return f'<h2 id="{anchor}">{inner}</h2>'

    html = _H2_RE.sub(_sub, html)
    return html, toc


def _normalize_synthesis_topics(raw: Any, source: str) -> list[str]:
    """Map frontmatter ``topics`` values onto canonical ``TOPIC_GROUPS`` names.

    Accepts the canonical name verbatim (``airBaltic``) or its slug
    (``valsts-kapitalsabiedribas``). An unrecognized value is NOT dropped —
    it stays in the returned list (it simply matches no topic page) and is
    reported on stderr, one line per value, so a frontmatter typo surfaces
    instead of silently detaching a page (CLAUDE.md § "Silent success is a
    defect class").

    Order is preserved; duplicates that collapse onto the same canonical
    name (slug + name for the same group) are kept once.
    """
    out: list[str] = []
    for value in raw or []:
        text = str(value).strip()
        if not text:
            continue
        if text in TOPIC_GROUPS:
            resolved = text
        else:
            mapped = _TOPIC_SLUG_TO_NAME.get(_slugify(text))
            if mapped is not None:
                resolved = mapped
            else:
                print(
                    f"[syntheses] {source}: neatpazīta tēmas vērtība "
                    f"'{text}' — tā neatbilst nevienai no {len(TOPIC_GROUPS)} "
                    "kanoniskajām tēmu grupām un netiks piesaistīta "
                    "nevienai tēmas lapai",
                    file=sys.stderr,
                )
                resolved = text
        if resolved not in out:
            out.append(resolved)
    return out


def _load_syntheses(atmina_dir: Path = Path("output/atmina")) -> list[dict[str, Any]]:
    """Load cross-cutting syntheses from wiki/synthesis/*.md.

    Frontmatter fields: title, description, politicians (list of partial
    slugs), topics (list), created (date).

    `syn_img_dir` resolves relative to `atmina_dir` (typically
    `<output_dir>/atmina`) rather than CWD. Fresh worktrees previously
    drifted because `output/` was empty and `has_image` defaulted to
    `False`; an explicit path lets callers (incl. char tests) point at
    the canonical image location.
    """
    syn_dir = Path("wiki/synthesis")
    if not syn_dir.exists():
        return []
    syn_img_dir = atmina_dir / "images" / "synthesis"
    syntheses: list[dict[str, Any]] = []
    for md_file in sorted(syn_dir.glob("*.md"), reverse=True):
        text = md_file.read_text(encoding="utf-8")
        fm, body = _parse_frontmatter(text)
        if not fm.get("title"):
            fm["title"] = md_file.stem.replace("-", " ").capitalize()
        body_lines = body.split("\n")
        if body_lines and body_lines[0].startswith("# "):
            body = "\n".join(body_lines[1:]).lstrip()
        body = escape_year_list_markers(body)
        updates = parse_updates(md_file.name, body)
        finding = is_finding_page(body)
        # Bez bleach, tāpat kā content/analizes: lapas raksta šajā repo, un tas
        # izmestu FAKTS marķējumu, laika līniju, <details> un enkurus <span id>.
        content_html = markdown.markdown(body, extensions=["tables", "fenced_code", "md_in_html"])
        content_html = render_updates(content_html)
        # Post-sanitize enrichment: widget injection, table scroll wrap, empty-
        # cell muting, h2 anchors + TOC. See `_enhance_synthesis_html`.
        content_html, toc = _enhance_synthesis_html(content_html, md_file.stem)
        if finding:  # rindas pašas ir satura rādītājs
            content_html, toc = build_finding_page(md_file.name, content_html), []
        img_name = f"{md_file.stem}.png"
        has_image = (syn_img_dir / img_name).exists()
        # Neobligāts gaišās tēmas dvīnis <slug>-light.png (tas pats
        # eksistences kritērijs kā has_image; paterns kā analyses image_light).
        img_light_name = f"{md_file.stem}-light.png"
        has_light = (syn_img_dir / img_light_name).exists()
        syntheses.append({
            "slug": md_file.stem,
            "title": fm.get("title", ""),
            "description": fm.get("description", ""),
            "group": fm.get("group") or "",
            "list_line": fm.get("list_line") or "",
            "created": str(fm.get("created", "")),
            "politicians": fm.get("politicians", []) or [],
            "topics": _normalize_synthesis_topics(
                fm.get("topics", []) or [], md_file.name
            ),
            "content_html": content_html,
            "finding": finding,
            "as_of": str(fm.get("as_of") or ""),
            "updates": updates,
            # TOC only when there are ≥3 h2 headings (short pages don't warrant
            # a "Saturs" block); template gates on truthiness.
            "toc": toc if len(toc) >= 3 else [],
            "cover": parse_cover(md_file.name, fm),
            "image_filename": img_name if has_image else None,
            "image_light_filename": img_light_name if has_light else None,
            "og_image_version": fm.get("og_image_version"),
        })
    # Newest first by `created` (YYYY-MM-DD lexical sort == chronological).
    # The reverse-filename glob above only provides a stable tiebreak for
    # syntheses sharing the same created date; recency is what drives both
    # the analizes.html grid order and the homepage `latest_synthesis` pick
    # (src/render/dashboard.py), so sort on the date explicitly.
    syntheses.sort(key=lambda s: s.get("created") or "", reverse=True)
    return syntheses


def _map_syntheses_to_politicians(
    syntheses: list[dict[str, Any]], politicians: list[dict[str, Any]]
) -> dict[int, list[dict[str, Any]]]:
    """Match synthesis frontmatter politician tokens to politician IDs.

    Tokens are partial slugs (e.g. 'silina', 'valainis'). We match against
    each politician's full slug by exact equality or suffix (after '-'),
    because full LV names typically end with the surname.

    ``politicians`` is the render's active list (``_fetch_politicians``
    already drops ``inactive``). A token that matches more than one of them
    (a shared surname, e.g. 'slesers') links NOBODY and is reported on
    stderr — CLAUDE.md escalation 1: never guess-link. Fix it in the page's
    frontmatter with the full slug ('ainars-slesers').
    """
    result: dict[int, list[dict[str, Any]]] = {}
    for syn in syntheses:
        for raw_token in syn.get("politicians", []):
            p = _resolve_politician_token(raw_token, politicians, f"[syntheses] {syn.get('slug')}")
            if p is not None:
                result.setdefault(p["id"], []).append(syn)
    return result


def _resolve_politician_token(
    raw_token: Any, politicians: list[dict[str, Any]], label: str
) -> dict[str, Any] | None:
    """Frontmatter vērtība → viens politiķis (precīzs slugs vai `-sufikss`).

    Divdomīgs vai neatrasts → None + stderr ar ``label`` (lapa) — nekad
    neminēt (escalation 1). Kopīgs sintēzēm, atradumiem un raksta saitēm.
    """
    tok = _slugify(str(raw_token))
    if not tok:
        return None
    matches = [
        p for p in politicians
        if (p.get("slug") or "") == tok
        or (p.get("slug") or "").endswith(f"-{tok}")
    ]
    if len(matches) > 1:
        candidates = ", ".join(p["slug"] for p in matches)
        print(
            f"{label}: politiķu vērtība "
            f"'{raw_token}' atbilst {len(matches)} politiķiem "
            f"({candidates}) — netiek piesaistīta nevienam profilam; "
            "frontmatter laukā norādi pilno slugu",
            file=sys.stderr,
        )
        return None
    if not matches:
        print(
            f"{label}: politiķu vērtība "
            f"'{raw_token}' neatbilst nevienam aktīvam politiķim — "
            "netiek piesaistīta nevienam profilam; pārbaudi slugu",
            file=sys.stderr,
        )
        return None
    return matches[0]


def render_syntheses(
    env: Environment,
    atmina_dir: Path,
    syntheses: list[dict[str, Any]],
) -> None:
    """Emit ``atmina_dir/sintezes/<slug>.html`` per synthesis page.

    Mirrors the inline block previously at ``src/generate.py`` lines
    973-991.
    """
    sintezes_out = atmina_dir / "sintezes"
    sintezes_out.mkdir(parents=True, exist_ok=True)
    for syn in syntheses:
        out_path = sintezes_out / f"{syn['slug']}.html"
        post_ctx: dict[str, Any] = {
            "title": syn["title"],
            "date": syn["created"],
            "as_of": syn.get("as_of") or "",
            "type_label": "Sintēze",
            "updates_label": updates_label(syn.get("updates") or []),
            "modified": max((u["date"] for u in syn.get("updates") or []), default=""),
            "lead": (syn.get("cover") or {}).get("lead") or syn.get("description", ""),
        }
        if syn.get("description"):
            post_ctx["description"] = syn["description"]
            post_ctx["preview"] = syn["description"]
        if syn.get("image_filename"):
            post_ctx["image_filename"] = syn["image_filename"]
            post_ctx["image_dir"] = "synthesis"  # og bloks ņem -og.jpg no šī kataloga
            post_ctx["cover"] = cover_context(
                syn.get("cover"), syn["image_filename"], syn.get("image_light_filename"),
                atmina_dir / "images" / "synthesis", "../images/synthesis",
            )
            # Optional cache-bust query param on og:image URL — set via
            # frontmatter `og_image_version: "2"` when social platforms
            # (Twitter, Facebook) have a stale "no image" cache entry
            # from earlier failed fetches that page-URL ?v= doesn't bust
            # because they cache image URLs independently from page URLs.
            if syn.get("og_image_version"):
                post_ctx["image_cache_bust"] = syn["og_image_version"]
        _render_page(env, "blog-post.html.j2", out_path, {
            "post": post_ctx,
            "content_html": syn["content_html"],
            "toc": syn.get("toc") or [],
            "finding": syn.get("finding", False),
            "back_href": "../analizes.html#sintezes",
            "BASE_URL": BASE_URL,
        })
