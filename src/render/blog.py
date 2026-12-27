"""Render blog.html (index) + blog/<slug>.html (per-post pages).

Phase F3f.4 carve-out from ``src/generate.py``. Blog posts are
daily + weekly briefs (``context_notes.note_type IN ('daily_brief',
'weekly_brief')``); the index page lists them all and per-post pages
get rendered via the shared ``blog-post.html.j2`` template alongside
analyses + syntheses (F3f.5).

``_fetch_blog_posts`` derives slugs from the brief's *subject date*
(topic field → title H1 → created_at[:10] last-resort) — see commit
history of the prior ``src/generate.py:_fetch_blog_posts`` for the
date-resolution bug fix that drove this. Slug stability matters
because the orphan cleanup at the end of ``render_blog`` deletes any
``blog/<stale>.html`` whose slug isn't in the current ``blog_posts``
list.

``_fetch_context_notes`` lives here too even though ``context_notes``
is consumed only by the orchestrator-owned ``analizes.html`` index
render — it fetches from the same ``context_notes`` table, so
co-locating with ``_fetch_blog_posts`` keeps both queries in one
place. The orchestrator still calls ``_fetch_context_notes`` directly
via the re-export shim.

Sub-page boundary: imports only from ``src.render._common``,
``src.briefs``, and stdlib + extern (markdown, jinja2).
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from typing import Any

import markdown
from jinja2 import Environment

from src.briefs import (
    ROUTINE_DAY_START_HOUR,
    add_bloc_table_explainer,
    brief_subject_date,
    count_brief_position_rows,
    format_context_note,
    parse_visual_brief,
    strip_visual_brief_block,
)
from src.image_variants import make_panels, variant_filename
from src.render._common import (
    BASE_URL,
    _clean_context_note,
    _label_table_cells,
    _render_page,
    _wrap_tables,
    escape_year_list_markers,
    lv_date,
)
from src.render._common.politician_links import link_politicians
from src.render._common.text import word_truncate
from src.render.daily_brief import (
    FOOTER_ROUTINE_DAY_FROM,
    build_daily_html,
    collapse_repeated_sources,
)
from src.render.weekly_brief import build_weekly_html, week_label
from src.render.votes_matrix import presence_motif_exclusion_sql
from src.saeima.vote_url_map import rewrite_parentid_vote_urls
from src.weekly_page import parse_weekly_page

_WEEKLY_STATS_RE = re.compile(
    r"<!--\s*WEEKLY_STATS:\s*positions=(?P<positions>\d+)\s+votes=(?P<votes>\d+)\s+"
    r"contradictions=(?P<contradictions>\d+)\s+top_topic=(?P<top_topic>.+?)\s+"
    r"top_party=(?P<top_party>.+?)\s*-->"
)

# Skeleta iekšējie komentāri (DIENAS STATS, NARATĪVA MATERIĀLS u.c.) ir
# aģentam, ne publikai — markdown tos laiž cauri kā raw HTML, tāpēc bez šī
# strippa tie nonāk dzīvajā lapā (BACKLOG 2026-08-04 kvalitātes pārbaude).
# Jāizpilda PĒC _WEEKLY_STATS_RE aizstāšanas, kas pati dzīvo komentārā.
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_DAILY_POSITION_COUNT_RE = re.compile(
    r"<!--\s*DIENAS STATS\b[^>]*?·\s*(\d+)\s+pozīcij(?:a|as)\b",
    re.DOTALL,
)

# Kailā konteksta kastes forma, ko emitē `src/briefs.py`. Render-laikā tai
# pieliekam `markdown="1"` — sk. `_brief_markdown_to_html`.
_CONTEXT_BOX_OPEN = '<div class="context-box">'
_CONTEXT_BOX_OPEN_MD = '<div class="context-box" markdown="1">'
# Kastes ķermenis: atverošais div + etiķete (1. grupa), saturs (2.), aizverošais
# div (3.). Nealkatīgs `.*?` apstājas pie pirmā `\n</div>`, kas ir kastes beigas.
_CONTEXT_BOX_BODY_RE = re.compile(
    r'(<div class="context-box" markdown="1">\n<div class="context-label">'
    r'[^<]*</div>\n\n?)(.*?)(\n</div>)',
    re.S,
)


def _brief_markdown_to_html(content: str) -> str:
    """Pārskata markdown -> HTML ar konteksta kastēm, kurās markdown STRĀDĀ.

    `md_in_html` paplašinājums un `markdown="1"` atribūts ir jāiet KOPĀ:
    paplašinājums bez atribūta neko nedara, atribūts bez paplašinājuma paliek
    redzams izvadē. Bez abiem Python-Markdown visu ``<div class="context-box">``
    bloku uzskata par raw HTML — iekšpuse netiek ne rindkopota, ne saites
    konvertētas, tāpēc ``[x.com](https://…)`` publicējas kā burtisks teksts.
    Mērījums 2026-08-15: 14 tādas saites 5 pārskatos no 136 ar kastēm.

    Atribūtu pieliek ŠEIT, ne tikai `src/briefs.py` skeletā, jo kailās kastes jau
    ir ierakstītas 107 glabātos pārskatos — render-laika injekcija salabo arī
    tos. Aizstāšana ir šaura (tikai kailā forma), tāpēc skeleta jaunā redakcija,
    kas atribūtu emitē pati, netiek dublēta. `md_in_html` atribūtu apēd, tāpēc
    publiskajā HTML tas neparādās.
    """
    content = content.replace(_CONTEXT_BOX_OPEN, _CONTEXT_BOX_OPEN_MD)
    # Tas pats princips kastes SATURAM (2026-09-05): glabātie pārskati nes
    # piezīmes tekstu tādu, kādu skelets to ielīmēja — bez tukšām rindām ap
    # `- ` sarakstu un ar «Tendence (…):» prefiksu, tāpēc kastīte publicējās
    # kā viens blīvs bloks (mērījums: 91 pārskats ar kastēm no 171, 50 ar
    # prefiksu, 9 ar sarakstu). `format_context_note` ir idempotents, tāpēc
    # jaunie skeleti, kas to jau izsauc, netiek formatēti divreiz.
    content = _CONTEXT_BOX_BODY_RE.sub(
        lambda m: m.group(1) + format_context_note(m.group(2)) + m.group(3),
        content,
    )
    # Tas pats princips bloku tabulai (2026-09-05): glabātie pārskati bez
    # paskaidrojošās rindas to iegūst render-laikā; idempotents.
    content = add_bloc_table_explainer(content)
    html = markdown.Markdown(
        extensions=["tables", "fenced_code", "md_in_html"]
    ).convert(escape_year_list_markers(content))
    return _label_table_cells(html)


def _parse_daily_position_count(content: str) -> int | None:
    """Return the brief's position count from its hidden DIENAS STATS marker.

    Fallback only: the footer prefers ``count_brief_position_rows`` (the rows
    the page shows). The marker is the skeleton-time count and goes stale when
    the brief-writer removes rows by hand (#682: marker 79, tables 72). It is
    still wider than the generic ``stated_at``-day footer query, so old briefs
    without topic-table rows keep using it.
    """
    match = _DAILY_POSITION_COUNT_RE.search(content or "")
    return int(match.group(1)) if match else None



def _parse_weekly_stats(content: str) -> dict[str, str] | None:
    """Extract the deterministic WEEKLY_STATS marker into a dict, or None."""
    m = _WEEKLY_STATS_RE.search(content)
    return m.groupdict() if m else None


_WEEKLY_BLOC_RE = re.compile(r'<!--\s*WEEKLY_BLOC coalition=(\d+) opposition=(\d+)\s*-->')
_MOVERS_SECTION_RE = re.compile(r'(^## Kas kustējās[^\S\n]*\n)(.*?)(?=^##? |\Z)', re.M | re.S)
_MOVER_ROW_RE = re.compile(r'^- \*\*(.+?)\*\* \((.+?)\) — (\d+) \((↑\d+|↓\d+|jauns|—)\)\s*$')
_MOVERS_DEFAULT_CAPTION = ('Skaitlis = pozīciju skaits nedēļā · +/− = izmaiņa pret iepriekšējo '
                           'nedēļu · «jauns» = iepriekšējā nedēļā nebija.')
_MOVER_IMAGE_RE = re.compile(r'^!\[Kas kustējās\]\(\.\./images/briefs/(\d{4}-\d{2}-\d{2}-nedelas-movers\.svg)\)$')


def _weekly_bloc_html(content: str, filename: str) -> str:
    """Use published counts or frozen SVG geometry, never current DB figures."""
    import xml.etree.ElementTree as ET

    marker = _WEEKLY_BLOC_RE.search(content)
    labels = ['Koalīcija', 'Opozīcija']
    if marker:
        coal, opp = (int(n) for n in marker.groups())
        labels = [f'Koalīcija {coal}', f'Opozīcija {opp}']
    else:
        root = Path(__file__).resolve().parents[2] / 'output'
        for directory in (root / 'atmina/images/briefs', root / 'images/briefs'):
            try:
                svg = ET.fromstring((directory / filename).read_bytes())
                strips = [el for el in svg.iter() if el.tag.rsplit('}', 1)[-1] == 'rect'
                          and el.get('height') == '18']
                coal = next(float(el.attrib['width']) for el in strips if el.get('fill') == '#1f2d4d')
                opp = next(float(el.attrib['width']) for el in strips if el.get('fill') == '#b9402f')
                if coal < 0 or opp < 0 or abs(coal + opp - 420) > 0.01:
                    continue
                break
            except (OSError, ET.ParseError, ValueError, KeyError, StopIteration):
                continue
        else:
            return ''
    if coal + opp <= 0:
        return ''
    pct = f'{100 * coal / (coal + opp):.4f}'.rstrip('0').rstrip('.')
    return (
        '<div class="weekly-bloc">'
        f'<div class="weekly-bloc-bar" aria-hidden="true" style="--pct:{pct}%">'
        '<span class="weekly-bloc-coalition"></span><span class="weekly-bloc-opposition"></span></div>'
        f'<div class="weekly-bloc-legend"><span>{labels[0]}</span><span>{labels[1]}</span></div></div>'
    )


def _weekly_movers_for_render(content: str) -> str:
    """Merge only a complete, recognized chart/legend/list; fail closed otherwise."""
    from src.coalition import lookup_party_short_name

    def replace(match: re.Match[str]) -> str:
        section = match.group(2)
        # Marker may sit beside the image, but must be read before comment stripping.
        raw_lines = _WEEKLY_BLOC_RE.sub('', section).splitlines()
        stripped = [line.strip() for line in raw_lines]
        images = [i for i, line in enumerate(stripped) if _MOVER_IMAGE_RE.fullmatch(line)]
        bullets = [i for i, line in enumerate(stripped) if line.startswith('- ')]
        # Exactly one chart image and one contiguous, fully parsed list — else fail closed.
        if len(images) != 1 or not bullets or bullets != list(range(bullets[0], bullets[-1] + 1)):
            return match.group(0)
        rows = [_MOVER_ROW_RE.fullmatch(stripped[i]) for i in bullets]
        if not all(rows):
            return match.group(0)
        image = _MOVER_IMAGE_RE.fullmatch(stripped[images[0]])
        legends = [i for i, line in enumerate(stripped)
                   if line.startswith('*Skaitlis = ') and line.endswith('*')]
        caption = stripped[legends[0]][1:-1] if legends else _MOVERS_DEFAULT_CAPTION
        maximum = max(int(row[3]) for row in rows)
        items = []
        for row in rows:
            name, party, count, delta = row.groups()
            kind = 'up' if delta.startswith('↑') else 'down' if delta.startswith('↓') else 'new' if delta == 'jauns' else 'flat'
            label = delta.replace('↑', '+').replace('↓', '−')
            pct = f'{100 * int(count) / maximum if maximum else 0:.4f}'.rstrip('0').rstrip('.')
            short = party if party == '—' else (lookup_party_short_name(party) or party)
            items.append(
                '<li class="weekly-mover">'
                f'<span class="weekly-mover-person">{escape(name)}'
                f'<small class="weekly-mover-party">{escape(short)}</small></span>'
                f'<span class="weekly-mover-bar" aria-hidden="true" style="--pct:{pct}%"></span>'
                f'<span class="weekly-mover-numbers"><b>{count}</b> '
                f'<span class="weekly-mover-delta weekly-mover-delta--{kind}">{label}</span></span></li>'
            )
        component = (
            '<div class="weekly-movers"><ol class="weekly-movers-list" role="list">'
            + ''.join(items) + '</ol>' + _weekly_bloc_html(content, image[1])
            + f'<p class="weekly-movers-caption">{escape(caption)}</p></div>'
        )
        # Editorial prose anywhere in the section stays, in its original order,
        # below the component; only the image, legend and list lines are consumed.
        consumed = set(images) | set(legends[:1]) | set(bullets)
        rest = '\n'.join(line for i, line in enumerate(raw_lines) if i not in consumed)
        rest = re.sub(r'\n{3,}', '\n\n', rest).strip('\n')
        return match.group(1) + '\n' + component + '\n\n' + (rest + '\n\n' if rest else '')

    return _MOVERS_SECTION_RE.sub(replace, content)


def _weekly_content_for_render(raw: str, *, is_weekly: bool) -> str:
    """Prepare a brief's stored markdown for public render.

    **Order is load-bearing, and getting it wrong fails silently.** The
    ``<!-- WEEKLY_STATS ... -->`` and ``<!-- WEEKLY_BLOC ... -->`` markers must
    be read and substituted BEFORE any
    HTML-comment stripping, because ``strip_visual_brief_block()`` removes HTML
    comments internally — running it first eats the marker, ``_parse_weekly_stats``
    then returns None, and ``## Nedēļa skaitļos`` publishes as a bare heading with
    nothing under it. That is exactly what shipped: 19 of 19 weekly pages carried
    an empty section (measured 2026-08-24), and no gate caught it for three months.

    This lives in a named function so a test can exercise the REAL sequence.
    The two earlier guards could not: one compared the source positions of two
    string literals (``strip_visual_brief_block`` does not appear there, so it was
    invisible to the check), and the other built its input synthetically and never
    called ``strip_visual_brief_block`` at all.
    """
    content = raw
    # 1. Weekly components FIRST — while their markers still exist.
    if is_weekly:
        stats = _parse_weekly_stats(content)
        if stats:
            cards = _weekly_stats_html(stats)
            content = _WEEKLY_STATS_RE.sub(lambda _m, c=cards: c, content)
        content = _weekly_movers_for_render(content)
    # 2. Now the internal scaffolding may go (Vizuālais brief block + comments).
    content = strip_visual_brief_block(content)
    # 3. Strip first heading — the template already shows it as <h1>.
    lines = content.split("\n")
    if lines and lines[0].startswith("# "):
        content = "\n".join(lines[1:]).lstrip()
    # 4. Belt-and-braces for any comment the block strip did not reach.
    return _HTML_COMMENT_RE.sub("", content)


def _weekly_stats_html(stats: dict[str, str]) -> str:
    """Render the stat strip as a raw-HTML block (passes through markdown).

    Inlined where the WEEKLY_STATS marker sits, under the "Nedēļa skaitļos"
    heading — so the heading is never left orphaned."""
    from src.render._common import _lv_plural

    # Count cards decline with the number: a week with one contradiction read
    # "1 pretrunas" while the labels were hardcoded plural. The other two cards
    # carry names, not counts, so they stay fixed.
    cards = [
        (stats["positions"], _lv_plural(stats["positions"], "pozīcija", "pozīcijas")),
        (stats["votes"], _lv_plural(stats["votes"], "balsojums", "balsojumi")),
        (stats["contradictions"],
         _lv_plural(stats["contradictions"], "pretruna", "pretrunas")),
        (stats["top_topic"], "top tēma"),
        (stats["top_party"], "aktīvākā partija"),
    ]
    items = "".join(
        f'<div class="weekly-stat-card"><b>{escape(str(v))}</b>'
        f'<span>{escape(label)}</span></div>'
        for v, label in cards
    )
    return f'<section class="weekly-stats">{items}</section>'


_SHORTENER_CANONICAL: dict[str, str] = {
    "pmo.ee": "tvnet.lv",
}

_MD_LINK_RE = re.compile(r"\[([^\]\n]+)\]\((https?://([^/)\s]+)[^)\s]*)\)")


def _rewrite_shortener_link_labels(md_text: str) -> str:
    """Replace `[shortener](url)` markdown links with `[canonical](url)`.

    Daily briefs emitted by @brief-writer sometimes label a link with the
    raw URL host (e.g. `[pmo.ee](https://pmo.ee/...)`) even though the
    shortener expands to a known publisher (tvnet.lv). Rewrite at render
    time so both historical and future briefs show the destination.
    """
    if not md_text:
        return md_text

    def _sub(match: re.Match[str]) -> str:
        label, url, host = match.group(1), match.group(2), match.group(3).lower()
        host = host.removeprefix("www.")
        canonical = _SHORTENER_CANONICAL.get(host)
        if canonical and label.strip().lower().removeprefix("www.") == host:
            return f"[{canonical}]({url})"
        return match.group(0)

    return _MD_LINK_RE.sub(_sub, md_text)


def _fetch_context_notes(db: sqlite3.Connection) -> list[dict[str, Any]]:
    # Only first-party context tendences. 'polling' is foreign to this surface;
    # JSON audit rows (note_type='asset', or legacy '{...}' content written
    # before the asset backfill) must never leak into the public UI. Filtering
    # in SQL before LIMIT means up to 20 *real* notes show — the old query
    # limited first, so JSON rows could push real notes out of the top 20.
    rows = db.execute("""
        SELECT * FROM context_notes
        WHERE note_type = 'context'
          AND TRIM(content) NOT LIKE '{%'
        ORDER BY created_at DESC LIMIT 20
    """).fetchall()
    notes = []
    for r in rows:
        note = dict(r)
        note["content_html"] = _clean_context_note(note.get("content"))
        notes.append(note)
    return notes


# Footer count fields, defaulted to 0 for a brief whose subject date has no
# activity rows (so the template always sees a complete dict).
_EMPTY_FOOTER_COUNTS = {
    "doc_count": 0, "web": 0, "twitter": 0, "mentions": 0,
    "positions": 0, "votes": 0, "contradictions": 0,
}

# relationship_type values excluded from the daily-brief "pozīcijas" count —
# audience/non-first-party roles. Mirrors the prior per-brief subquery filter.
_FOOTER_POSITION_EXCLUDED_ROLES = (
    "journalist", "influencer", "neutral", "inactive", "commentator", "organization",
)


# Kājenes pretrunu skaits pa rutīnas dienu tikai tām pretrunu RINDĀM, kuru
# rutīnas diena ir FOOTER_ROUTINE_DAY_FROM vai vēlāka (pāreja iet pa katru
# rindu, ne pa pārskata datumu — sk. `contras` vaicājumu zemāk); agrākās rindas
# paliek savā kalendāra dienā. Agrākās kājenes jau ir publicētas ar kalendāra dienas grupēšanu, un
# trīs 00:00–05:00 atrastās pretrunas (#24, #33, #39) tika minētas nākamās dienas
# pārskata tekstā; ja tās pārgrupētu, sešas publicētas kājenes vairs nesakristu
# ar pārskatu tekstu. 2026-09-25 ir pirmais pārskats, ko veido ar rutīnas dienas
# skaitiem (pēdējais saglabātais bija 09-24; pretrunu ar detected_at >= 09-25 nav).
# (Vērtība: src/render/daily_brief.py — to lieto arī pretrunu kartītes.)


def _compute_brief_footers(db: sqlite3.Connection) -> dict[str, dict[str, int]]:
    """Per-subject-date daily-brief footer counts, computed in one pass each.

    Replaces the previous 7-subquery-per-brief N+1 (each subquery wrapped
    ``date(...)`` so SQLite could not use an index; 54 briefs over the 33k-row
    documents + 514k-row claims tables cost ~12.6s). Here each metric is a
    single ``GROUP BY date(...)`` scan, then briefs dict-lookup their date.
    Returns ``{subject_date: {doc_count, web, twitter, mentions, positions,
    votes, contradictions}}``; a date with no activity is simply absent
    (callers ``.get(date, _EMPTY_FOOTER_COUNTS)``). Output is count-equivalent
    to the old per-brief block — locked by tests/test_blog_footer_batch.py and
    the existing TestBlogPostFooter suite.
    """
    docs: dict[tuple[str, str], int] = {}
    for d_, platform, cnt in db.execute(
        "SELECT date(scraped_at), platform, COUNT(*) FROM documents "
        "WHERE platform IN ('web','twitter','x_mention') GROUP BY date(scraped_at), platform"
    ).fetchall():
        docs[(d_, platform)] = cnt

    placeholders = ",".join("?" * len(_FOOTER_POSITION_EXCLUDED_ROLES))
    positions = {
        d_: cnt for d_, cnt in db.execute(
            "SELECT date(c.stated_at), COUNT(*) FROM claims c "
            "JOIN tracked_politicians p ON c.opponent_id = p.id "
            f"WHERE c.claim_type = 'position' AND p.relationship_type NOT IN ({placeholders}) "
            "GROUP BY date(c.stated_at)",
            _FOOTER_POSITION_EXCLUDED_ROLES,
        ).fetchall()
    }
    votes = {
        d_: cnt for d_, cnt in db.execute(
            # Klātbūtne nav balsojums (Data Contract 4b; operatora lēmums 2026-11-03).
            "SELECT vote_date, COUNT(*) FROM saeima_votes "
            "WHERE " + presence_motif_exclusion_sql("COALESCE(motif, '')") + " GROUP BY vote_date"
        ).fetchall()
    }
    # Same gate as the brief body (briefs.py `COALESCE(confirmed, 1) = 1`) —
    # the footer must not count a candidate the brief itself did not report.
    # Tas pats arī dienai: pārskats skaita pretrunas pa RUTĪNAS dienu
    # (routine_day_contradiction_count), tāpēc 00:30 LV pretruna pieder dienai D.
    # detected_at ir LV, tāpēc nobīde ir tikai robežas stundu atskaitīšana, nevis
    # laika joslas maiņa; to atvasina no ROUTINE_DAY_START_HOUR.
    # Pāreja (FOOTER_ROUTINE_DAY_FROM): rinda, kuras rutīnas diena ir pirms
    # pārejas, paliek savā kalendāra dienā — tā publicētās kājenes nemainās;
    # no pārejas dienas rinda iet savā rutīnas dienā. Kartējums ir pilns: katra
    # rinda nonāk tieši vienā kājenē, arī 00:00–05:00 rinda pašā pārejas dienā.
    routine_shift = f"-{ROUTINE_DAY_START_HOUR} hours"
    contras = {
        d_: cnt for d_, cnt in db.execute(
            "SELECT CASE WHEN date(detected_at, ?) >= ? THEN date(detected_at, ?) "
            "ELSE date(detected_at) END AS d, COUNT(*) FROM contradictions "
            "WHERE COALESCE(confirmed, 1) = 1 GROUP BY d",
            (routine_shift, FOOTER_ROUTINE_DAY_FROM, routine_shift),
        ).fetchall()
    }

    dates = set(positions) | set(votes) | set(contras) | {d for d, _ in docs}
    out: dict[str, dict[str, int]] = {}
    for ds in dates:
        web = docs.get((ds, "web"), 0)
        twitter = docs.get((ds, "twitter"), 0)
        mentions = docs.get((ds, "x_mention"), 0)
        out[ds] = {
            "doc_count": web + twitter + mentions,
            "web": web,
            "twitter": twitter,
            "mentions": mentions,
            "positions": positions.get(ds, 0),
            "votes": votes.get(ds, 0),
            "contradictions": contras.get(ds, 0),
        }
    return out


# `([Braže X](https://x.com/…))` — avota saišu grupa teikuma beigās; priekšskatā
# (sākumlapas «Jaunākais», blog.html kartīte, analizes.html) tā parādījās kā
# neapstrādāts markdown (nedēļas pārskats #653, 2026-09-28).
_PREVIEW_LINK_GROUP_RE = re.compile(r"\s*\(\[[^\]]+\]\([^)]+\)\)")
_PREVIEW_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")


def _preview_clean(text: str) -> str:
    """Priekšskata teksts bez markdown: **bold**, saišu grupas, [label](url)."""
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = _PREVIEW_LINK_GROUP_RE.sub("", text)
    text = _PREVIEW_LINK_RE.sub(r"\1", text)
    return re.sub(r'\n+', ' ', text).strip()


_NON_STORY_HEADINGS = ("Nedēļa skaitļos", "Kas kustējās", "Vizuālais brief", "Īsumā", "Ko gaidīt")


def _brief_preview(body: str) -> str:
    """Pārskata priekšskats (≤300 zīmes, garāks — pie vārda robežas + «…») no satura bez H1 rindas.

    Smart lead extraction: find the first narrative paragraph in
    ## Galvenais (daily) / ## Nedēļas stāsts (old weekly) — the story paragraph
    the brief writers put there — skipping bullet lists, tables, HTML
    comments, and headings. «Nedēļas stāsti» (weekly since 2026-11-01) has no
    such heading: there the first story — the first ``## `` section that is
    not one of the fixed sections — is read instead.
    """
    preview = ""
    first_bullet = ""
    galvenais_match = re.search(r'## (?:Galvenais|Nedēļas stāsts)\s*\n', body)
    if not galvenais_match:
        galvenais_match = next(
            (m for m in re.finditer(r"(?m)^## (.+)\n", body)
             if m.group(1).strip() not in _NON_STORY_HEADINGS),
            None)
    if galvenais_match:
        after = body[galvenais_match.end():]
        # Stop at next ## section so we don't bleed into other content
        next_section = re.search(r'\n##\s', after)
        if next_section:
            after = after[:next_section.start()]
        for para in re.split(r'\n{2,}', after):
            para = para.strip()
            if not para or para.startswith(('|', '#', '<', '!')):
                continue
            # Capture first bullet as fallback (bullets-only briefs)
            if para.startswith(('-', '*')) and not first_bullet:
                first_bullet = _preview_clean(re.sub(r'^[-*]\s*', '', para))
                continue
            if para.startswith(('-', '*')):
                continue
            # Found a narrative paragraph — clean and use it
            clean = _preview_clean(para)
            preview = word_truncate(clean, 300)
            break
        if not preview and first_bullet:
            preview = word_truncate(first_bullet, 300)

    # Fallback: strip markdown and take first 300 chars
    if not preview:
        clean_body = re.sub(r'<!--.*?-->', '', body, flags=re.DOTALL)
        clean_body = re.sub(r'^#+\s*', '', clean_body, flags=re.MULTILINE)
        clean_body = _preview_clean(clean_body)
        preview = word_truncate(clean_body, 300)
    return preview


def _fetch_blog_posts(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch daily/weekly briefs as blog posts."""
    rows = db.execute("""
        SELECT * FROM context_notes
        WHERE note_type IN ('daily_brief', 'weekly_brief')
        ORDER BY created_at DESC
    """).fetchall()

    posts = []
    _DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
    # Footer stats for ALL subject dates in one batch (replaces a per-brief
    # 7-subquery N+1 — see _compute_brief_footers). Daily briefs dict-look-up
    # their date below.
    _footers = _compute_brief_footers(db)
    for r in rows:
        d = dict(r)
        created = d.get("created_at") or ""
        type_label = "Dienas pārskats" if d.get("note_type") == "daily_brief" else "Nedēļas pārskats"
        # Use first line as title, rest as content
        content = rewrite_parentid_vote_urls(_rewrite_shortener_link_labels(d.get("content") or ""))
        lines = content.strip().split("\n", 1)
        title = lines[0].lstrip("#").strip() if lines else "Pārskats"
        body = lines[1].strip() if len(lines) > 1 else ""

        # Slug derivation: prefer subject date (from topic or H1 title), NOT
        # creation timestamp. `created_at` shifts when a brief is regenerated
        # on a later day; the blog URL must stay at the brief's subject date.
        # Priority (topic → H1 → created_at) lives in one place, shared with
        # src/routine.py's step 7/8 checks — the two read the same identity, so
        # they cannot drift apart. Behaviour here is unchanged; the byte-identity
        # tests in tests/test_render_chars.py hold the slugs still.
        date_str = brief_subject_date(d.get("topic"), title, created) or "unknown"

        page = parse_weekly_page(content) if d.get("note_type") == "weekly_brief" else None
        preview = word_truncate(_preview_clean(page.intro), 300) if page else _brief_preview(body)

        # Featured image + visual brief headline (None if not yet generated)
        image_row = db.execute(
            "SELECT image_path FROM brief_images "
            "WHERE note_id = ? AND approved = 1 ORDER BY id DESC LIMIT 1",
            (d["id"],),
        ).fetchone()
        image_path = image_row["image_path"] if image_row else None
        image_filename = image_path.rsplit("/", 1)[-1] if image_path else None
        # Virsraksts nāk no PAŠREIZĒJĀ satura, ne no denormalizētās kolonnas.
        # `visual_brief_json` aizpildās TIKAI rakstīšanas brīdī (src/tools.py →
        # parse_visual_brief), tāpēc vēlāks `## Vizuālais brief` bloka labojums
        # tajā nekad neparādās un noglabātais virsraksts uzvarēja og:title,
        # twitter:title, H1 un abus `alt` tekstus (pārskats #505, 2026-08-26).
        # Precedence: saturs → noglabātais JSON → no virsraksta atvasinātais
        # fallback. Tukšs virsraksts jebkurā līmenī krīt uz nākamo, tāpēc
        # 13 no 184 pārskatiem, kuru bloks nesaparsējas, renderējas kā līdz šim.
        headline = None
        vb_from_content = parse_visual_brief(d.get("content") or "")
        if vb_from_content:
            headline = (vb_from_content.get("headline") or "").strip() or None
        if not headline:
            vb_json = d.get("visual_brief_json")
            if vb_json:
                try:
                    vb = json.loads(vb_json)
                    stored_headline = vb.get("headline")
                    if isinstance(stored_headline, str):
                        stored_headline = stored_headline.strip() or None
                    if stored_headline:
                        headline = stored_headline
                except (ValueError, TypeError):
                    pass

        # Bez virsraksta — tips («Dienas pārskats»), nevis noglabātā H1 vecais
        # vārds «Dienas analīze» (handoff 2026-11-25 § Vietne 3).
        display_title = headline or type_label
        weekday_lv = ""
        try:
            from datetime import date as _date
            _days_lv = ("Pirmdiena", "Otrdiena", "Trešdiena", "Ceturtdiena",
                        "Piektdiena", "Sestdiena", "Svētdiena")
            weekday_lv = _days_lv[_date.fromisoformat(date_str).weekday()]
        except (ValueError, TypeError):
            pass

        # Footer metadata — render-time aprēķins no DB. Tikai dienas pārskatiem
        # (nedēļas pārskati aptver 7 dienas; day-scoped stats nav piemēroti).
        footer = None
        if d.get("note_type") == "daily_brief":
            # Formatē created_at uz "DD.MM.YYYY HH:MM"
            updated_display = ""
            if created:
                try:
                    ts = created.replace("T", " ")[:16]  # "2026-04-16 23:34"
                    dt = datetime.strptime(ts, "%Y-%m-%d %H:%M")
                    updated_display = dt.strftime("%d.%m.%Y %H:%M")
                except (ValueError, TypeError):
                    updated_display = created[:16] if created else ""

            footer_counts = dict(_footers.get(date_str, _EMPTY_FOOTER_COUNTS))
            # A deliberately backfilled daily brief may be written the morning
            # after its subject date, with that ingest's documents stamped on
            # the creation date.  When the subject day has no document rows,
            # borrow ONLY document metrics from the immediately following day;
            # positions/votes/contradictions remain keyed to the subject day.
            try:
                subject_day = datetime.strptime(date_str, "%Y-%m-%d").date()
                created_day = datetime.strptime(created[:10], "%Y-%m-%d").date()
            except (ValueError, TypeError):
                subject_day = created_day = None
            if (
                footer_counts["doc_count"] == 0
                and subject_day is not None
                and created_day == subject_day + timedelta(days=1)
            ):
                next_day_counts = _footers.get(created_day.isoformat())
                if next_day_counts:
                    for key in ("doc_count", "web", "twitter", "mentions"):
                        footer_counts[key] = next_day_counts[key]
            # Kājene skaita to, ko lapa RĀDA: tēmu tabulu rindas ar avotu.
            # Marķieris tikai vecajiem pārskatiem bez «Galvenās tēmas» rindām —
            # tas ir skeleta brīža skaitlis un pēc rindu izņemšanas melo (#682).
            position_count = (
                count_brief_position_rows(content)
                or _parse_daily_position_count(content)
            )
            if position_count is not None:
                footer_counts["positions"] = position_count
            footer = {
                **footer_counts,
                "updated": updated_display,
            }

        # Weekly briefs prefix their slug to avoid collision with a daily
        # brief for the same subject date — both derive date_str from
        # topic/title and would otherwise clobber each other under the
        # dedup pass.
        slug = (f"nedela-{date_str}"
                if d.get("note_type") == "weekly_brief"
                else date_str)

        # Weekly briefs display a "start — end" range on cards/headers
        # (derived from the H1 title "Nedēļas analīze — START līdz END").
        # Daily briefs just use the single date_str.
        display_date = date_str
        if d.get("note_type") == "weekly_brief":
            dates_in_title = _DATE_RE.findall(title)
            if len(dates_in_title) >= 2:
                display_date = f"{dates_in_title[0]} — {dates_in_title[-1]}"

        # Lapas <title>: noglabātais H1 («Dienas analīze — 2026-11-24») ir
        # apstiprinātā satura daļa (publish hash), tāpēc to NEmaina — virsrakstu
        # saliek tikai renderī: «‹virsraksts› — Dienas pārskats, 24.11.2026».
        if d.get("note_type") == "weekly_brief":
            dates_in_title = _DATE_RE.findall(title)
            period = (f"{lv_date(dates_in_title[0])}–{lv_date(dates_in_title[-1])}"
                      if len(dates_in_title) >= 2 else lv_date(date_str))
        else:
            period = lv_date(date_str)
        if date_str == "unknown":
            page_title = headline or title
        else:
            page_title = f"{type_label}, {period}"
            if headline:
                page_title = f"{headline} — {page_title}"

        posts.append({
            "id": d["id"],
            "slug": slug,
            "date": display_date,
            "date_slug": date_str,
            "created_at": created,
            "weekday": weekday_lv,
            "title": title,
            "page_title": page_title,
            "display_title": display_title,
            "type_label": type_label,
            "note_type": d.get("note_type"),
            "preview": preview,
            "content": content,
            "image_path": image_path,
            "image_filename": image_filename,
            "headline": headline,
            "footer": footer,
        })
    # Deduplicate by slug — keep the newest (by created_at). Two briefs for
    # the same day (e.g. initial "pārskats" + next-day expanded "analīze")
    # both resolve to the same date_str slug; without dedup the render loop
    # writes both sequentially to the same file and the older version wins.
    # Posts are already ordered DESC by created_at, so first occurrence wins.
    seen_slugs: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for p in posts:
        if p["slug"] in seen_slugs:
            continue
        seen_slugs.add(p["slug"])
        deduped.append(p)
    # Listing order follows the brief's CONTENT date, not created_at — the
    # same identity the slug uses. created_at moves whenever a published brief
    # is corrected through the store_context_note() UPSERT, and on 2026-09-14
    # two corrected old dailies (09-08, 09-10) jumped above the 09-13 daily and
    # pushed the just-published weekly to the homepage's third slot. A weekly
    # sorts by its week END and wins the tie against that day's daily (it is
    # published after it and covers it); created_at only breaks remaining ties.
    def _order_key(p: dict[str, Any]) -> tuple[str, int, str]:
        sort_date = p["date_slug"]
        if p["note_type"] == "weekly_brief":
            range_dates = _DATE_RE.findall(p["date"])
            if range_dates:
                sort_date = range_dates[-1]
        return (sort_date, 1 if p["note_type"] == "weekly_brief" else 0, p["created_at"])

    deduped.sort(key=_order_key, reverse=True)
    return deduped


_H2_RE = re.compile(r"<h2[^>]*>(.*?)</h2>", re.DOTALL)


def _place_support_line(content_html: str, line_html: str, opening_line_html: str) -> tuple[str, bool]:
    """Ieliek atbalsta rindu pārskatā aiz ievada; ``False`` = vietas nav, rinda paliek beigās.

    Dienas pārskats un vecie nedēļas formāti sākas ar ievada sadaļu («Galvenais»,
    «Nedēļas stāsts») — rinda stāv aiz tās. «Nedēļas stāstos» ievada nav: tur aiz
    stāstiem, pirms «Īsumā».
    """
    headings = list(_H2_RE.finditer(content_html))
    titles = [h.group(1).strip() for h in headings]
    if len(titles) > 1 and titles[0] in ("Galvenais", "Nedēļas stāsts"):
        at, line = headings[1].start(), opening_line_html
    elif "Īsumā" in titles[1:]:
        at, line = headings[titles.index("Īsumā")].start(), line_html
    else:
        return content_html, False
    return f"{content_html[:at]}{line.strip()}\n{content_html[at:]}", True


def _hero_image_html(post: dict[str, Any]) -> str:
    """Pārskata attēls blakus galvenajai ziņai (dienas pārskatā — ja nav balsojuma attēla)."""
    if not post.get("image_filename"):
        return ""
    src = f"../images/briefs/{variant_filename(post['image_filename'], 'hero')}"
    return (f'<img class="brief-cover" src="{escape(src)}" alt="" width="1280" height="720" '
            'loading="eager" fetchpriority="high">')


def _panel_pictures(post: dict[str, Any], count: int, src_dir: Path | None, atmina_dir: Path) -> list[str]:
    """Nedēļas vāka paneļi kokā un to adreses; tukšs = lapa rāda veselu vāku."""
    png = src_dir / post["image_filename"] if src_dir and post.get("image_filename") else None
    if not count or png is None or not png.is_file():
        return []
    dest = atmina_dir / "images" / "briefs"
    dest.mkdir(parents=True, exist_ok=True)
    return [f"../images/briefs/{shutil.copy2(p, dest / p.name).name}" for p in make_panels(png, count)]


def render_blog(
    env: Environment,
    atmina_dir: Path,
    blog_posts: list[dict[str, Any]],
    latest_analysis: dict[str, Any] | None = None,
    pol_summaries: dict[str, Any] | None = None,
    day_politician_ids: dict[str, set[int]] | None = None,
    vote_pictures: dict[str, str] | None = None,
    day_contradictions: dict[str, list[dict[str, Any]]] | None = None,
    topic_pages: frozenset[str] = frozenset(),
    weekly_objects: dict[str, list[str]] | None = None,
    weekly_days: dict[str, list[dict[str, Any]]] | None = None,
    briefs_src: Path | None = None,
) -> None:
    """Emit ``atmina_dir/blog.html`` (index) + ``atmina_dir/blog/<slug>.html``
    per post.

    ``pol_summaries`` ({as_of, people}) + ``day_politician_ids`` (diena →
    politiķi, `brief_day_politician_ids`) ieslēdz politiķu saites ar lodziņu
    DIENAS pārskatos; nedēļas pārskati un rādītājs tās nesaņem.
    ``vote_pictures`` ({slug: HTML}), ``day_contradictions`` ({diena: kartītes})
    un ``topic_pages`` (esošo tēmu lapu slugi) arī attiecas tikai uz dienas
    pārskatiem (``src/render/daily_brief.py``). ``weekly_objects`` ({slug: HTML
    katram stāstam}) un ``weekly_days`` ({slug: dienu skaitļi}) ir jaunās formas nedēļas
    pārskatiem (``src/render/weekly_brief.py``); to vāka paneļus izgriež no PNG mapē ``briefs_src``.

    Mirrors the inline blocks previously at ``src/generate.py`` lines
    794-829: blog index render + per-post loop with prev/next navigation
    + orphan cleanup. Orphan cleanup deletes any
    ``blog/<stale>.html`` whose slug is not in the current
    ``blog_posts`` list (catches stale files from earlier runs where a
    brief's date_str resolved differently).
    """
    blog_dir = atmina_dir / "blog"
    blog_dir.mkdir(parents=True, exist_ok=True)

    # Blog index (keep for backwards compat — old URLs still work)
    _render_page(env, "blog.html.j2", atmina_dir / "blog.html", {
        "posts": blog_posts,
    })

    people_by_id = {p["id"]: p for p in (pol_summaries or {}).get("people", [])}
    # listed / resolved / linked + pārskati, kuros kāds vārds tekstā nav atrasts
    # (locījumā, ne pamatformā — T1: uzvārdu un locījumus nemeklējam).
    pol_link_pages = pol_listed = pol_resolved = pol_linked = pol_with_missing = 0
    support_tpl = env.get_template("_support_line.html.j2")
    support_at_end: list[str] = []

    headlines = {p["slug"]: p["display_title"] for p in blog_posts if p.get("note_type") == "daily_brief"}
    whole_covers: list[str] = []
    weekly_pages = 0

    weeklies = [p for p in blog_posts if p.get("note_type") == "weekly_brief"]
    dailies = [p for p in blog_posts if p.get("note_type") == "daily_brief"]

    # Individual blog posts (with prev/next navigation)
    for i, post in enumerate(blog_posts):
        is_weekly = post.get("note_type") == "weekly_brief"
        page = parse_weekly_page(post["content"]) if is_weekly else None
        if page:
            # Pirms `_weekly_content_for_render`: tas izdzēš komentārus, arī objektu marķierus.
            at = weeklies.index(post)
            weekly_pages += 1
            pictures = _panel_pictures(post, len(page.panels), briefs_src, atmina_dir)
            if post.get("image_filename") and not pictures:
                whole_covers.append(post["slug"])
            html = build_weekly_html(
                page,
                (weekly_objects or {}).get(post["slug"]) or [""] * len(page.all_stories),
                lambda text: collapse_repeated_sources(_brief_markdown_to_html(text)),
                people=list(people_by_id.values()),
                support_html=support_tpl.render(
                    support_noun="pārskats", assets_prefix="../", support_early=True).strip(),
                cover_html=_hero_image_html(post),
                pictures=pictures,
                days=(weekly_days or {}).get(post["slug"]),
                headlines=headlines,
            )
            _render_page(env, "_weekly_page.html.j2", blog_dir / f"{post['slug']}.html", {
                "post": post,
                "content_html": html,
                "week": week_label(page.start, page.end),
                "prev_post": weeklies[at + 1] if at + 1 < len(weeklies) else None,
                "next_post": weeklies[at - 1] if at else None,
                "pol_asof": pol_summaries["as_of"] if pol_summaries and 'class="pol-link"' in html else None,
                "BASE_URL": BASE_URL,
            })
            continue
        content = _weekly_content_for_render(post["content"], is_weekly=is_weekly)
        content_html = _brief_markdown_to_html(content)
        content_html = collapse_repeated_sources(content_html)
        line, opening_line = (
            support_tpl.render(support_noun="pārskats", assets_prefix="../", support_early=early)
            for early in (False, True))
        has_pol_links = False
        listed = sorted((day_politician_ids or {}).get(post["date_slug"], ()))
        people = [people_by_id[pid] for pid in listed if pid in people_by_id]
        if is_weekly:
            content_html = _wrap_tables(content_html)
            content_html, support_placed = _place_support_line(content_html, line, opening_line)
        else:
            content_html = build_daily_html(
                content_html,
                people=people,
                visual_html=(vote_pictures or {}).get(post["slug"]) or _hero_image_html(post),
                support_html=opening_line.strip(),
                contradictions=(day_contradictions or {}).get(post["date_slug"]),
                topic_pages=topic_pages,
            )
            support_placed = True
        if not is_weekly and day_politician_ids is not None:
            content_html, report = link_politicians(content_html, people)
            # Pozīciju grupās vārdu saista build_daily_html, prozā — link_politicians.
            in_page = [p for p in people if f'href="../politiki/{p["slug"]}.html"' in content_html]
            has_pol_links = bool(in_page)
            pol_link_pages += 1
            pol_listed += len(listed)
            pol_resolved += report["resolved"]
            pol_linked += len(in_page)
            pol_with_missing += len(in_page) < len(people)
        if not support_placed:
            support_at_end.append(post["slug"])
        # Dienas pārskatam blakus ir diena, ne nedēļas pārskats starp tām.
        row = blog_posts if is_weekly else dailies
        at = i if is_weekly else dailies.index(post)
        prev_post = row[at + 1] if at + 1 < len(row) else None
        next_post = row[at - 1] if at else None
        template_name = "_weekly_body.html.j2" if is_weekly else "_daily_body.html.j2"
        _render_page(env, template_name, blog_dir / f"{post['slug']}.html", {
            "post": post,
            "content_html": content_html,
            # NB: no `weekly_stats` key — the stat cards reach the page inside
            # `content_html` (marker → HTML substitution in
            # `_weekly_content_for_render`), never through the template context.
            # It was passed here unused; verified 2026-08-24 that no template
            # references it.
            "prev_post": prev_post,
            "next_post": next_post,
            "back_href": "../analizes.html",
            "support_noun": None if support_placed else "pārskats",
            "latest_analysis": latest_analysis,
            # Lodziņš + polpop.js tikai lapās, kurās ir politiķu saites.
            "pol_asof": pol_summaries["as_of"] if has_pol_links else None,
            "BASE_URL": BASE_URL,
        })
    print(f"[blog] nedēļas vāki bez paneļiem: {len(whole_covers)} no {weekly_pages} jaunās formas pārskatiem"
          f"{': ' + ', '.join(whole_covers) if whole_covers else ''}", file=sys.stderr)
    print(
        f"[blog] atbalsta rinda aiz ievada: {len(blog_posts) - len(support_at_end)} no "
        f"{len(blog_posts)}; lapas beigās: {', '.join(support_at_end) or '0'}",
        file=sys.stderr,
    )
    if day_politician_ids is not None:
        print(
            f"[blog] politiķu saites dienas pārskatos ({pol_link_pages}): "
            f"{pol_listed} / {pol_resolved} / {pol_linked} (listed / resolved / linked); "
            f"pārskati ar neatrastu vārdu: {pol_with_missing}",
            file=sys.stderr,
        )

    # Clean up orphan blog HTML files (slugs no longer produced by
    # _fetch_blog_posts — e.g. leftover from earlier runs where a brief's
    # date_str resolved differently). Without this, stale files keep getting
    # deployed.
    current_slugs = {p["slug"] for p in blog_posts}
    for stale in blog_dir.glob("*.html"):
        if stale.stem not in current_slugs:
            stale.unlink()
