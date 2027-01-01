"""Orchestrator for the public site — owns ``generate_public_site``.

Phase F3g (refactor-plan-2026-04-29 § Fāze 3) carve-out from
``src/generate.py``. This module is the canonical home of the site
entry-point: orchestrator pre-fetches all DB-backed data once and
threads it through to each ``render_*`` sub-page module from
``src/render/*.py``.

``src/render/__init__.py`` re-exports ``generate_public_site``,
``_generate_sitemap`` and ``_generate_og_image`` so the public
contract is ``from src.render import generate_public_site``.
Sub-page private helpers (``_fetch_x_data``, …) are imported from
their own module (``src.render.x``, …) — the historical
``src/generate.py`` shim was retired 2026-09-05 (plāna 5.10).

Cycle safety: imports run depth-first from ``__init__.py`` →
``_orchestrator.py`` → ``_common.py`` (leaf) + sub-pages (leaves
relative to peers). No sibling sub-page imports.
"""

from __future__ import annotations

import logging
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader

from src.briefs import brief_day_politician_ids, is_brief_published, published_brief_keys
from src.coalition import party_color_map
from src.db import get_db, now_lv, today_lv
from src.image_variants import variant_filename as _brief_image_variant
from src.outlets import load_outlets
from src.render._common.dates import _initials_from_name, iso_datetime_lv, lv_date_accusative
from src.scope import NOT_ATTENDANCE_SQL
from src.render._common import (
    lv_after_gap,
    lv_long_gap,
    lv_date,
    lv_date_short,
    lv_dates_in_text,
    ASSETS_DIR,
    BASE_URL,
    DEFAULT_DB_PATH,
    DEFAULT_OUTPUT_DIR,
    ELECTION_DATE,
    TEMPLATES_DIR,
    _autolink_bills_filter,
    _download_annotation_plugin,
    _download_chart_js,
    _download_d3,
    _lv_money,
    _lv_number,
    _lv_plural,
    _salience_label,
    _party_page_slug,
    _party_short_name,
    _render_page,
    _resolve_assets_version,
    _safe_json_filter,
    _safe_url_filter,
    _slugify,
)
from src.render._common import og_render
from src.render._common.text import word_truncate
from src.render.article_cover import keep_units
from src.render.analyses import _draft_analysis_image_stems, _load_analyses, render_analyses
from src.render.bills import _fetch_bills, render_bills, render_bills_index
from src.render.blog import _fetch_blog_posts, _fetch_context_notes, render_blog
from src.render.daily_brief import brief_vote_pictures, contradictions_by_day, headline_clauses
from src.render.weekly_brief import all_weekly_days, all_weekly_objects
from src.render.feed import write_feed
from src.render.contradictions import (
    _fetch_contradictions,
    _fetch_withdrawn_contradictions,
    render_contradictions,
)
from src.render.dashboard import (
    _fetch_stats,
    _fetch_trends_data,
    render_dashboard,
)
from src.render.rankings import fetch_rankings
from src.render.topics import _fetch_topics, render_topics
from src.render.laws import render_laws
from src.render.links import render_links
from src.render.news import render_news
from src.render.mediji import render_mediji
from src.render.parties import _fetch_parties_page, render_parties
from src.render.personas import render_personas
from src.render.politicians import _fetch_politicians, render_politicians
from src.render.positions import _fetch_claims, render_positions
from src.render.saeima import render_saeima
from src.render.search_index import render_search_index
from src.render.statistika import render_statistika
from src.render.finanses import render_finanses
from src.render.syntheses import _load_syntheses, _map_syntheses_to_politicians, render_syntheses
from src.render.tensions import _fetch_tensions, render_tensions
from src.render.gads import GADS_PUBLISHED, render_gads, year_link
from src.render.valdiba import VALDIBA_PUBLISHED, render_valdiba
from src.render.tafeles import nonbreaking_numbers, render_tafeles
from src.render.votes import _fetch_votes, render_votes
from src.render.x import render_x
from src.topic_map import get_all_group_names

# Asset/chrome plumbing — carved out to src/render/_assets.py (phase 5.7).
# Re-imported here so the historical import path
# `from src.render._orchestrator import _copy_brief_images` and the
# `monkeypatch.setattr(src.render._orchestrator, ...)` patch points in
# tests/test_orchestrator_gating.py, tests/test_brief_variants_selfheal.py and
# tests/test_synthesis_image_variants.py keep resolving. `generate_public_site`
# below calls these through THIS module's globals, so patching them on
# `src.render._orchestrator` still takes effect.
from src.render._assets import (  # noqa: F401  re-exported: historical import path
    DEPLOYABLE_BRIEF_SUFFIXES,
    _base_chrome_blocks,
    _copy_brief_images,
    _copy_curated,
    _copy_images,
    _ensure_image_variants,
    _heavy_fetch_plan,
    _is_variant_of,
    _rejected_brief_stems,
    _rendered_chrome,
    _unpublished_brief_stems,
    _sync_curated_chrome,
)

logger = logging.getLogger(__name__)


KNOWN_DOMAINS = frozenset({
    "dashboard",    # index.html + analizes.html (combined hero)
    "pretrunas",    # pretrunas/* + OG cards
    "pozicijas",    # pozicijas.html + JSON
    "temas",        # temas.html + temas/<slug>.html (topic destination pages)
    "likumi",       # likumi.html
    "bills",        # likumi/<slug>.html per-bill
    "balsojumi",    # balsojumi.html + matrix JSON
    "partijas",     # partijas.html + partijas/<slug>.html
    "mediji",       # mediji.html + mediji/<slug>.html (media outlets)
    "personas",     # personas.html
    "saeima",       # saeima.html (15. Saeimas pusloks)
    "zinas",        # zinas.html
    "x",            # X/Twitter timeline
    "spriedzes",    # spriedzes.html (political tensions)
    "valdiba",      # valdiba.html (Ministru kabinets + pozīcijas nozarē)
    "gads",         # 2026.html (gada atskats)
    "finanses",     # finanses.html (KNAB dati)
    "saites",       # saites.html (force-graph)
    "statistika",   # statistika.html + statistika/<tabula>.html (arī ar pozicijas)
    "blog",         # blog.html + blog/<slug>.html (daily + weekly briefs)
    "analizes",     # analizes/<slug>.html (thematic)
    "sintezes",     # sintezes/<slug>.html
    "politiki",     # politiki/<slug>.html (176 profiles)
    "static",       # about, kontakti, 404, host config, robots, sitemap, og
})




def _copy_host_config(atmina_dir: Path) -> list[str]:
    """Hostinga konfigurācija no assets/ uz koka sakni. output/ ir gitignorēts,
    tāpēc avots ir izsekotie faili assets/.

    _headers   — Cloudflare Workers Static Assets galvenes (CSP u.c.).
    _redirects — Cloudflare pārrakstīšanas kārtulas (sakne → index.html).
    .assetsignore — ko wrangler NEaugšupielādē (šie paši konfigurācijas faili,
                 kas citādi būtu publiski lasāmi kā /_headers u.c.).
    """
    pairs = (
        ("_headers", "_headers"),
        ("_redirects", "_redirects"),
        (".assetsignore", ".assetsignore"),
    )
    copied: list[str] = []
    for src_name, dest_name in pairs:
        src = ASSETS_DIR / src_name
        if src.exists():
            # newline LF: Windows write_text citādi dod CRLF; Cloudflare
            # `_headers` parseris gaida LF.
            text = src.read_text(encoding="utf-8")
            (atmina_dir / dest_name).write_text(text, encoding="utf-8", newline="\n")
            copied.append(dest_name)
    return copied


# RFC 9116 neļauj bezgalīgu termiņu un iesaka ne ilgāku par gadu; 180 dienas
# nozīmē, ka fails paliek derīgs arī tad, ja renderis kādu laiku nav skriets.
SECURITY_TXT_VALID_DAYS = 180


def security_txt(now: datetime) -> str:
    """`/.well-known/security.txt` saturs (RFC 9116).

    `Expires` ir renderēšanas brīdis plus `SECURITY_TXT_VALID_DAYS`, RFC 3339
    formātā UTC laikā ar `Z` beigās — tāpēc šeit NAV `now_lv()`: RFC prasa
    nepārprotamu nobīdi, un `Z` ir vienīgā forma, ko atpazīst visi lasītāji.
    Sekundes noapaļotas uz 00, lai divi viena renderēšanas skrējiena izsaukumi
    nedotu atšķirīgu tekstu.

    Naivs `datetime` tiek lasīts kā UTC — tests to fiksē, lai nejaušs naivs
    laiks neradītu nobīdi klusējot.
    """
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    expires = (now.astimezone(timezone.utc) + timedelta(days=SECURITY_TXT_VALID_DAYS)).replace(
        second=0, microsecond=0
    )
    return (
        "Contact: mailto:redakcija@atmina.lv\n"
        f"Expires: {expires.strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
        "Preferred-Languages: lv, en\n"
        f"Canonical: {BASE_URL}/.well-known/security.txt\n"
        f"Policy: {BASE_URL}/kontakti.html\n"
    )


def _write_security_txt(atmina_dir: Path, now: datetime | None = None) -> Path:
    """Uzraksta `security.txt` koka `.well-known/` apakškatalogā (LF, UTF-8)."""
    dest = atmina_dir / ".well-known" / "security.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        security_txt(now or datetime.now(timezone.utc)), encoding="utf-8", newline="\n"
    )
    return dest


def _make_env() -> Environment:
    """Shared template environment for site and isolated previews."""
    env = Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        autoescape=True,
    )
    env.filters["lv_date"] = lv_date
    env.filters["lv_date_short"] = lv_date_short
    env.filters["lv_dates_in_text"] = lv_dates_in_text
    env.filters["iso_datetime_lv"] = iso_datetime_lv
    env.filters["tf_numbers"] = nonbreaking_numbers
    env.filters["safe_json"] = _safe_json_filter
    env.filters["safe_url"] = _safe_url_filter
    env.filters["autolink_bills"] = _autolink_bills_filter
    env.filters["image_variant"] = _brief_image_variant
    env.filters["lv_plural"] = _lv_plural
    env.filters["lv_money"] = _lv_money
    env.filters["lv_number"] = _lv_number
    env.filters["keep_units"] = keep_units
    env.filters["headline_clauses"] = headline_clauses
    env.filters["salience_label"] = _salience_label
    env.filters["lv_after_gap"] = lv_after_gap
    env.filters["lv_long_gap"] = lv_long_gap
    # Griež pie vārda robežas, viens «…», bez «,…» (Jinja `truncate` ar
    # killwords vai «...» noklusējumu to nedara).
    env.filters["word_trunc"] = lambda s, n: word_truncate(str(s or ""), int(n))
    env.globals["_party_short_name"] = _party_short_name
    env.filters["party_page_slug"] = _party_page_slug

    # Cache-bust the stylesheet (env override via ATMINA_ASSETS_VERSION
    # for deterministic char fixtures — sk. _resolve_assets_version).
    env.globals["assets_version"] = _resolve_assets_version()

    return env


def _politician_summaries(db: Any, politicians: list[dict[str, Any]]) -> dict[str, Any]:
    """Politiķa lodziņa dati raksta saitēm (render_analyses, render_blog: `pol_summaries`).

    Skaitļi tie paši, kas profila čipos: pozīcijas un apstiprinātās pretrunas
    no `_fetch_politicians`, balsojumi — viss vēsturiskais bez klātbūtnes
    (politicians.py votes_total), viens grupēts vaicājums.
    """
    votes = dict(db.execute(
        "SELECT siv.politician_id, COUNT(*) FROM saeima_individual_votes siv "
        f"WHERE {NOT_ATTENDANCE_SQL} GROUP BY siv.politician_id"
    ).fetchall())
    colors = party_color_map(db)
    photos_dir = ASSETS_DIR / "photos"
    people = []
    for p in politicians:
        counts = [
            (p.get("claims_count") or 0, "pozīcija", "pozīcijas"),
            (p.get("contradictions_count") or 0, "pretruna", "pretrunas"),
        ]
        n_votes = votes.get(p["id"], 0)
        if n_votes:
            counts.append((n_votes, "balsojums", "balsojumi"))
        data = {
            "party": p.get("party") or "",
            "color": colors.get(p.get("party") or "", ""),
            "role": p.get("role_label") or "",
            "stats": " · ".join(f"{_lv_number(n)} {_lv_plural(n, one, many)}" for n, one, many in counts),
            "initials": _initials_from_name(p["name"]),
        }
        if (photos_dir / f"{p['slug']}.jpg").exists():
            data["photo"] = f"../assets/photos/{p['slug']}.jpg"
        people.append({"id": p["id"], "name": p["name"], "slug": p["slug"], "data": data,
                       "organization": p.get("relationship_type") == "organization"})
    return {"as_of": lv_date_accusative(now_lv()), "people": people}


def generate_public_site(
    db_path: Optional[str] = None,
    output_dir: Optional[str] = None,
    only: Optional[set[str]] = None,
    include_drafts: bool = False,
) -> str:
    """Generate the full public site, or a subset.

    ``only`` — if provided, only the listed render domains run; everything
    else is skipped. Valid names are exposed via ``KNOWN_DOMAINS``. Data
    pre-fetch still happens (cheap DB queries); only the heavy ``render_X``
    calls are gated. Use ``python -m src.render --only=blog,partijas`` for
    quick narrow re-renders (~10-30s) instead of the full ~12 min path.

    ``include_drafts`` — also emit briefs WITHOUT a publish approval (see
    ``src.briefs.is_brief_published``). For proofreading only, into a
    ``.scratch/`` output dir: such a tree must never be deployed. Default
    False, because a draft in the tree blocks every deploy (2026-10-26).

    Returns the output directory path.

    ``db_path`` also becomes ``src.db.DB_PATH`` for the duration, so helpers
    that open the DB themselves (party short names and colours in
    ``src.coalition``) read the same copy, not the live DB (2026-11-10).
    """
    import src.db as dbmod

    db_path = db_path or DEFAULT_DB_PATH
    previous = dbmod.DB_PATH
    dbmod.DB_PATH = db_path
    try:
        return _generate_public_site(db_path, output_dir, only, include_drafts)
    finally:
        dbmod.DB_PATH = previous


def _generate_public_site(
    db_path: str,
    output_dir: Optional[str],
    only: Optional[set[str]],
    include_drafts: bool,
) -> str:
    if only is not None:
        unknown = set(only) - KNOWN_DOMAINS
        if unknown:
            raise ValueError(
                f"Unknown render domains: {sorted(unknown)}. "
                f"Valid: {sorted(KNOWN_DOMAINS)}"
            )

    def _want(domain: str) -> bool:
        return only is None or domain in only

    output_dir = output_dir or DEFAULT_OUTPUT_DIR

    output = Path(output_dir)
    atmina_dir = output / "atmina"
    politiki_dir = atmina_dir / "politiki"

    # Ensure output directories. analizes/ + sintezes/ are created by
    # render_analyses() / render_syntheses() (F3f.5); blog/ by render_blog()
    # (F3f.4).
    for d in [atmina_dir, politiki_dir, atmina_dir / "assets"]:
        d.mkdir(parents=True, exist_ok=True)

    # Copy assets
    if ASSETS_DIR.exists():
        for asset in ASSETS_DIR.iterdir():
            if asset.is_file():
                shutil.copy2(asset, atmina_dir / "assets" / asset.name)
            elif asset.is_dir():
                dest = atmina_dir / "assets" / asset.name
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(asset, dest)
    logger.info("Assets copied to %s", atmina_dir / "assets")

    # Copy featured-image PNGs into atmina_dir/images/briefs/ so they are
    # served at atmina.lv/images/briefs/<file>.png. Source lives outside the
    # deploy root at output/images/briefs/; missing dir is fine (no images
    # yet on a fresh clone).
    briefs_src = output / "images" / "briefs"
    briefs_dest = atmina_dir / "images" / "briefs"
    briefs_dest.mkdir(parents=True, exist_ok=True)
    # Self-healing FIRST, then copy: `_copy_brief_images` deliberately skips raw
    # PNG masters, so without this the deploy tree gets nothing at all for a
    # brief whose variants were never generated — and the page still references
    # <slug>-hero.webp / <slug>-og.jpg, which then 404 on the live site. That
    # exact failure shipped twice (2026-08-02 audit) and recurred 2026-08-08.
    # `analizes` and `synthesis` already self-heal below; briefs did not.
    #
    # Noraidīto kopu lieto ABOS soļos. Tikai ģenerēšanas izlaišana ir kosmētiska:
    # rinda, kas kļūst noraidīta pēc variantu uzģenerēšanas, paliek avota mapē un
    # tiktu nokopēta un aizsūtīta (2026-08-16 mērījums — sk. _rejected_brief_stems).
    _rejected_stems = _rejected_brief_stems(db_path)
    _ensure_image_variants(briefs_src, skip_stems=_rejected_stems)
    # Melnraksta lapa kokā nav (is_brief_published), tāpēc arī tā attēli ne (2026-10-26).
    _copy_skip = _rejected_stems if include_drafts else _rejected_stems | _unpublished_brief_stems(db_path)
    copied = _copy_brief_images(briefs_src, briefs_dest, skip_stems=_copy_skip)
    logger.info(
        "Copied %d brief images to %s (%d noraidīti stem izlaisti)",
        copied,
        briefs_dest,
        len(_rejected_stems),
    )

    # Thematic-analysis images: source from output/images/analizes/, served
    # at atmina.lv/images/analizes/<file>. Referenced via image: frontmatter
    # field on content/analizes/*.md.
    analizes_img_src = output / "images" / "analizes"
    analizes_img_dest = atmina_dir / "images" / "analizes"
    analizes_img_dest.mkdir(parents=True, exist_ok=True)
    _ensure_image_variants(analizes_img_src)
    copied = _copy_analysis_images(analizes_img_src, analizes_img_dest,
                                   include_drafts=include_drafts)
    logger.info("Copied %d analysis images to %s", copied, analizes_img_dest)

    # Synthesis featured images: source from output/images/synthesis/, served
    # at atmina.lv/images/synthesis/<file>. Persisting them in a SOURCE dir
    # (not the throwaway deploy tree) keeps a clean rebuild self-contained —
    # generate_synthesis_image.py writes here. NB synthesis pages reference the
    # raw .png directly (render/syntheses.py: has_image keys off <slug>.png), so
    # png is copied alongside the webp/jpg variants. This block must run BEFORE
    # _load_syntheses() below so has_image resolves against the populated dir.
    #
    # Bāzes PNG patiesības avots kopš 2026-09-10 ir wiki/synthesis/images/ —
    # VERSIONĒTS koks, ne output/. Līdz tam masteri dzīvoja tikai output/, kas ir
    # pilnībā gitignored, tāpēc svaigs klons renderēja sintēzes BEZ hero attēliem
    # un `git clean -xdf` tos iznīcināja neatgriezeniski (ģenerēti par naudu,
    # nanobanana to pašu attēlu neatdod). Mērīts tajā dienā: 4 no 20 masteriem
    # bija tikai deploy kokā, jo attēlu skripti rakstīja tieši tur, apejot avotu.
    # Kopējam ar `overwrite=False`: ja avota mapē jau ir tā paša vārda fails,
    # versionētais NEPĀRRAKSTA to — vietējs pārģenerējums paliek spēkā līdz
    # brīdim, kad to apzināti iekopē wiki/synthesis/images/.
    _synth_src = output / "images" / "synthesis"
    _synth_src.mkdir(parents=True, exist_ok=True)
    _synth_masters = ASSETS_DIR.parent / "wiki" / "synthesis" / "images"
    if _synth_masters.exists():
        restored = 0
        for master in sorted(_synth_masters.glob("*.png")):
            target = _synth_src / master.name
            if not target.exists():
                shutil.copy2(master, target)
                restored += 1
        if restored:
            logger.info(
                "Restored %d synthesis image masters from %s", restored, _synth_masters
            )
    _ensure_image_variants(output / "images" / "synthesis")
    synthesis_copied = _copy_images(
        output / "images" / "synthesis",
        atmina_dir / "images" / "synthesis",
        (".png", ".jpg", ".jpeg", ".webp"),
    )
    logger.info("Copied %d synthesis images", synthesis_copied)

    # Curated one-off pages (analizes/*, laime) — frozen CONTENT, NOT
    # regenerated, copied from the git-tracked curated/atmina/ overlay so a
    # clean rebuild + rsync --delete deploy preserves them. Their <nav> chrome
    # is re-synced from base.html.j2 at copy time (see _copy_curated) so the
    # menu never drifts. ASSETS_DIR.parent is the project root.
    curated_copied = _copy_curated(ASSETS_DIR.parent / "curated" / "atmina", atmina_dir)
    logger.info("Copied %d curated pages", curated_copied)

    # Download chart.min.js if not present
    chart_js = atmina_dir / "assets" / "chart.min.js"
    if not chart_js.exists():
        _download_chart_js(chart_js)

    # Download annotation plugin if not present
    annotation_js = atmina_dir / "assets" / "chartjs-plugin-annotation.min.js"
    if not annotation_js.exists():
        _download_annotation_plugin(annotation_js)

    # Download D3 if not present (saites.html force graph)
    d3_js = atmina_dir / "assets" / "d3.v7.min.js"
    if not d3_js.exists():
        _download_d3(d3_js)

    env = _make_env()

    # Open DB
    db = get_db(db_path)

    # Fetch all data. The three measured-expensive prefetches (votes,
    # trends_data, blog_posts) are gated to the domains that consume them so
    # narrow ``--only`` builds skip the ~20s floor — see _heavy_fetch_plan.
    # When ``only is None`` (full build) every flag is True, so output is
    # byte-identical and the char-baseline fixtures are unaffected.
    heavy = _heavy_fetch_plan(only)
    stats = _fetch_stats(db)
    contradictions = _fetch_contradictions(db)
    claims = _fetch_claims(db)
    votes = _fetch_votes(db) if heavy["votes"] else []
    politicians = _fetch_politicians(db)
    trends_data = _fetch_trends_data(db) if heavy["trends_data"] else {}
    context_notes = _fetch_context_notes(db)
    blog_posts = _fetch_blog_posts(db) if heavy["blog_posts"] else []
    # Vienīgā vieta, kur pārskatu saraksts top: neapstiprināts melnraksts
    # nenonāk NEVIENĀ virsmā (lapa, prev/next, blog.html, index, sitemap).
    if not include_drafts:
        _approved = published_brief_keys(db)
        blog_posts = [
            p for p in blog_posts
            if is_brief_published(p["note_type"], p["date_slug"], _approved)
        ]
    tensions = _fetch_tensions(db)
    analyses = _load_analyses()
    syntheses = _load_syntheses(atmina_dir)
    pid_to_syntheses = _map_syntheses_to_politicians(syntheses, politicians)
    pid_to_atradumi = _map_syntheses_to_politicians(
        [a for a in analyses if a["kind"] == "atradums"], politicians
    )
    bills = _fetch_bills(db)
    parties = _fetch_parties_page(db)
    outlets = load_outlets()
    bill_slugs = {b["slug"] for b in bills}
    env.globals["bill_slugs"] = bill_slugs

    # Days until election
    today = today_lv()
    days_until = (ELECTION_DATE - today).days

    # Unique parties for filters (used by render_contradictions); topics
    # are now derived inside render_positions itself.
    all_parties = sorted(set(c["party"] for c in claims if c.get("party")))

    source_count = db.execute("SELECT COUNT(*) FROM sources WHERE active = 1").fetchone()[0]
    topic_count = len(set(c["topic"] for c in claims if c.get("topic")))

    # ── Render pages ──
    # Each block is gated by ``_want(domain)`` so ``only={...}`` callers
    # can skip heavy steps. ``politician_count`` is needed for the final
    # summary print; it stays 0 when politiki render is skipped.
    politician_count = 0

    # 1. Index (hero) + Analīzes combined index — both rendered by
    # render_dashboard since they share orchestrator-fetched data
    # (stats, contradictions, votes, blog_posts, syntheses, analyses,
    # trends_data, context_notes, days_until). analizes.html sits at
    # block #6 because it lists data produced by blocks 2-5; it is
    # kept here for sub-page locality.
    if _want("dashboard"):
        # limit=5: līderu + 4 rindas — landing kartītes paliek kompaktas un
        # savstarpēji līdzsvarotas (8 rindas statija "Sakritība" kartīti
        # tālu zem kaimiņiem); pilnie saraksti dzīvo apakšlapās.
        rankings = fetch_rankings(db, contradictions, limit=5)
        render_dashboard(
            env, db, atmina_dir,
            stats, contradictions, votes, blog_posts,
            syntheses, analyses, trends_data, context_notes,
            days_until, rankings, tensions=tensions,
            year_link=year_link(db, today_lv()) if GADS_PUBLISHED or include_drafts else None,
        )

    # 2. Pretrunas — index, per-detail pages, and OG card PNGs.
    if _want("pretrunas"):
        render_contradictions(env, atmina_dir, contradictions, all_parties,
                              withdrawn=_fetch_withdrawn_contradictions(db))

    # 3. Pozīcijas V2 — index page + embedded JSON.
    if _want("pozicijas"):
        render_positions(env, db, atmina_dir)

    # 3a. Meklēšanas ieteikumu indekss (data/sg-index.json) — homepage
    # typeahead sidecar. Gated on BOTH daily-routine narrow domains so the
    # counts never go stale: dashboard (homepage owns the search box) and
    # pozicijas (claims changed). Sub-second emit; no _heavy_fetch_plan use.
    if _want("dashboard") or _want("pozicijas"):
        render_search_index(db, atmina_dir)

    # 3aa. Statistika — arī ar `pozicijas`: rādītāju lapās ir bloks «Ko saka
    # politiķi», un rutīnas šaurais renders citādi to atstātu vecu.
    if _want("statistika") or _want("pozicijas"):
        render_statistika(env, atmina_dir, claims)

    # 3b. Tēmas — topic destination pages (directory + per-topic detail).
    # syntheses pre-loaded above feeds the per-topic "Saistītās sintēzes" block.
    if _want("temas"):
        topic_pages = render_topics(env, db, atmina_dir, syntheses)
        logger.info("Generated %d topic pages", topic_pages)

    # 4. Likumi/Likumprojekti/Balsojumi.
    if _want("likumi"):
        render_laws(env, db, atmina_dir)
    if _want("bills"):
        bill_count = render_bills(env, db, atmina_dir)
        render_bills_index(env, bills, atmina_dir)
        logger.info("Generated %d bill pages + likumprojekti.html", bill_count)
    if _want("balsojumi"):
        render_votes(env, db, atmina_dir, votes)

    # Partijas (index + per-party detail pages). parties pre-fetched
    # for sitemap consumption — render_parties is self-contained
    # post-F3g.2 and no longer returns a list.
    if _want("partijas"):
        render_parties(env, db, atmina_dir, parties)
        logger.info("Generated %d party pages", len(parties))

    # Mediji (media-outlet profiles + descriptive coverage). Outlets are
    # config-driven (sources.yaml via load_outlets); coverage is computed
    # from existing documents at render time. render_mediji is self-contained.
    if _want("mediji"):
        render_mediji(env, db, atmina_dir, outlets)
        logger.info("Generated %d media outlet pages", len(outlets))

    # Personas (all tracked people — unified search). claims_count is
    # position-only so the "pozīcijas" label in the personas grid is
    # honest — it counts rhetoric, not vote attendance.
    if _want("personas"):
        render_personas(env, db, atmina_dir)

    # Saeima — 15. Saeimas pusloks (sastāvs no CVK faila; krīt pie nepilna).
    if _want("saeima"):
        render_saeima(env, db, atmina_dir, bills=bills)

    # Ziņas
    if _want("zinas"):
        render_news(env, db, atmina_dir)

    # X / Twitter
    if _want("x"):
        render_x(env, db, atmina_dir)

    # 5. Tendences — merged into Analīzes as third tab (standalone page removed)

    # Spriedzes
    if _want("spriedzes"):
        render_tensions(env, db, atmina_dir, tensions)

    # Valdība (ministri + pozīcijas viņu nozarē). Kamēr operators nav apstiprinājis
    # publicēšanu (VALDIBA_PUBLISHED), renderē TIKAI ar skaidru --only=valdiba
    # (priekšskatījumam atsevišķā --output) — pilns build to kokā neliek (T15).
    if VALDIBA_PUBLISHED and _want("valdiba") or (only is not None and "valdiba" in only):
        render_valdiba(env, db, atmina_dir)

    # Gada atskats. Kamēr nav GADS_PUBLISHED, lapa rodas tikai ar --drafts.
    if _want("gads"):
        if GADS_PUBLISHED or include_drafts:
            render_gads(env, db, atmina_dir, contradictions)
        elif only is not None:
            print("[gads] 2026.html izlaista: nav publicēta (priekšskatījumam --drafts)", file=sys.stderr)

    # Kopīgās vietas (Saites v2, 2. posms): aprēķina VIENREIZ un uzbūvē
    # vietas/<slug>.html katrā renderā, kas skar Saites lapu vai profilus — tā
    # neviens profils nesaitē uz vietu, kuras lapas kokā nav.
    places = None
    if _want("saites") or _want("politiki"):
        from src.render.vietas import build_places, render_places
        places = build_places(db)
        logger.info("Generated %d vietas pages", render_places(
            env, places, atmina_dir, prune=_want("saites") and _want("politiki")))

    # Saites (force-graph + per-politician detail panel)
    if _want("saites"):
        render_links(env, db, atmina_dir, tensions, places=places)

    if _want("finanses"):
        render_finanses(env, db, atmina_dir)

    # 6. Analīzes combined index — already rendered by render_dashboard
    # (block #1 above) since it shares context with index.html hero.

    # 7-9. Blog: index (blog.html) + per-post (blog/<slug>.html) +
    # orphan cleanup. Render order matches prior inline blocks 7/8/9.
    pol_summaries = (
        _politician_summaries(db, politicians) if _want("blog") or _want("analizes") else None
    )
    if _want("blog"):
        vote_pictures, vote_problems = brief_vote_pictures(db, blog_posts)
        print(f"[blog] balsojuma attēli: {len(vote_pictures)}; nederīgi marķieri: "
              f"{'; '.join(vote_problems) or '0'}", file=sys.stderr)
        weekly_objects, weekly_problems = all_weekly_objects(db, blog_posts, contradictions)
        print(f"[blog] nedēļas pārskati jaunajā formā: {len(weekly_objects)}; kļūdas: "
              f"{'; '.join(weekly_problems) or '0'}", file=sys.stderr)
        render_blog(env, atmina_dir, blog_posts,
                    latest_analysis=analyses[0] if analyses else None,
                    pol_summaries=pol_summaries,
                    day_politician_ids=brief_day_politician_ids(db),
                    vote_pictures=vote_pictures,
                    day_contradictions=contradictions_by_day(contradictions),
                    topic_pages=frozenset(map(_slugify, get_all_group_names())),
                    weekly_objects=weekly_objects,
                    weekly_days=all_weekly_days(db, blog_posts),
                    briefs_src=briefs_src)

    # 9b. feed.xml — visos domēnos, kuros blog_posts ir ielādēts (_heavy_fetch_plan).
    # Arī `analizes`: jauns Atradums citādi plūsmā neparādās līdz pilnam renderim.
    if _want("blog") or _want("dashboard") or _want("static") or _want("analizes"):
        write_feed(atmina_dir, blog_posts, analyses)

    # 10. Individual analysis pages (analizes/<slug>.html)
    if _want("analizes"):
        render_analyses(env, atmina_dir, analyses, pol_summaries=pol_summaries)
        render_tafeles(env, atmina_dir)

    # 10b. Individual synthesis pages (sintezes/<slug>.html)
    if _want("sintezes"):
        render_syntheses(env, atmina_dir, syntheses)

    # 11. Politician pages
    if _want("politiki"):
        politician_count = render_politicians(
            env, db, atmina_dir, politicians, pid_to_syntheses, pid_to_atradumi,
            places=places,
        )

    if _want("static"):
        # 12. About page
        _render_page(env, "about.html.j2", atmina_dir / "about.html", {
            "stats": stats,
            "source_count": source_count,
            "topic_count": topic_count,
        })

        # 12b. Contacts page
        _render_page(env, "kontakti.html.j2", atmina_dir / "kontakti.html", {
            "canonical_url": f"{BASE_URL}/kontakti.html",
        })

        # 12c. Atbalsta lapa ar savu OG kartīti (summu kartītē nav).
        _render_page(env, "atbalsts.html.j2", atmina_dir / "atbalsts.html", {})
        card = og_render.section_card(
            "Atbalsts", "Bez maksas un bez reklāmām",
            "Palīdzi uzturēt politiķu izteikumu un balsojumu arhīvu.",
            [og_render.og_stat(stats["claims"], "pozīcija ar avotu", "pozīcijas ar avotu"),
             og_render.og_stat(stats["votes"], "Saeimas balsojums", "Saeimas balsojumi")],
            "atmina.lv/atbalsts")
        og_render.render_og_images(
            [(atmina_dir / "assets" / "og" / "atbalsts.png",
              env.get_template("og-section.html.j2").render(card=card))], atmina_dir)

        # 13. 404 page (served by host for any unknown URL)
        _render_page(env, "404.html.j2", atmina_dir / "404.html", {
            "canonical_url": f"{BASE_URL}/404.html",
        })

        # 14a. Hostinga konfigurācija (_headers + _redirects + .assetsignore).
        logger.info("Host config copied: %s", _copy_host_config(atmina_dir))

        # 14. robots.txt
        (atmina_dir / "robots.txt").write_text(
            "User-agent: *\n"
            "Allow: /\n"
            "\n"
            f"Sitemap: {BASE_URL}/sitemap.xml\n",
            encoding="utf-8",
        )

        # 14b. /.well-known/security.txt (RFC 9116)
        logger.info("security.txt written: %s", _write_security_txt(atmina_dir))

        # 15. sitemap.xml
        topic_slugs = [t["slug"] for t in _fetch_topics(db)]
        # Same source of truth as src/render/laws.py::_fetch_law_pages —
        # LAWS_DIR/*.md stems, minus the likumi.md index file.
        from src.render import laws as _laws
        law_slugs = sorted(
            p.stem for p in _laws.LAWS_DIR.glob("*.md") if p.name != "likumi.md"
        )
        _generate_sitemap(atmina_dir, politicians, parties, blog_posts, analyses, contradictions, syntheses, bills, topic_slugs, law_slugs)

        # 16. OG image (generate once if missing — cached across builds)
        og_image_path = atmina_dir / "assets" / "og-image.png"
        if not og_image_path.exists():
            _generate_og_image(og_image_path)

        # 16b. Vietnes noklusējuma OG kartīte (sepija, dzīvi skaitļi). Jauns
        # faila vārds (ne og-image.png) — X/FB kešo pēc URL.
        landing_card = env.get_template("og-landing.html.j2").render(card={
            "brand": False,
            "tag": "Bez vērtējuma — tikai datums, pozīcija, avots",
            "url": "atmina.lv",
            "stats": [
                og_render.og_stat(stats["claims"], "pozīcija ar avotu", "pozīcijas ar avotu"),
                og_render.og_stat(stats["votes"], "Saeimas balsojums", "Saeimas balsojumi"),
                og_render.og_stat(stats["contradictions"], "pārbaudīta pretruna", "pārbaudītas pretrunas"),
            ],
        })
        og_render.render_og_images([(atmina_dir / "assets" / "og-atmina.png", landing_card)], atmina_dir)

    db.close()

    logger.info(
        "Site generated: %d root pages, %d politician pages",
        9, politician_count,
    )
    print(f"Generated site in {output}")
    print("  atmina/: index, pozicijas, pretrunas, personas, partijas, zinas, X, analizes, finanses, spriedzes, saites, statistika")
    print(f"  politiki/: {politician_count} politician profile pages")
    print("  partijas/: party index + individual party pages")
    print(f"  mediji/: {len(outlets)} media outlet pages")
    print(f"  blog/: {len(blog_posts)} blog posts")
    print(f"  analizes/: {len(analyses)} analysis pages")
    print(f"  sintezes/: {len(syntheses)} synthesis pages")
    print("  SEO: robots.txt, sitemap.xml, 404.html, assets/og-atmina.png, "
          ".well-known/security.txt")

    return str(output)


def _generate_sitemap(
    atmina_dir: Path,
    politicians: list[dict[str, Any]],
    parties: list[dict[str, Any]],
    blog_posts: list[dict[str, Any]],
    analyses: list[dict[str, Any]],
    contradictions: list[dict[str, Any]] | None = None,
    syntheses: list[dict[str, Any]] | None = None,
    bills: list[dict[str, Any]] | None = None,
    topic_slugs: list[str] | None = None,
    law_slugs: list[str] | None = None,
) -> None:
    """Write sitemap.xml listing all public URLs.

    ``law_slugs`` came late (2026-08-01): the ``likumi`` vertical shipped without
    ever being added here, so ``likumi.html`` + 33 per-law pages were emitted and
    then left out of the sitemap entirely — an entire content vertical invisible
    to crawlers except through internal links. Found by ``scripts/check_output.py``,
    which diffs the emitted ``.html`` set against the ``<loc>`` set precisely so a
    whole missing vertical cannot hide again.

    Bez ``<lastmod>``: īstu izmaiņu datumu nezinām, un vienādu «šodien» katrai
    lapai Google ignorē (lēmums 2026-11-25).
    """
    urls: list[str] = []

    root_pages = [
        "",  # canonical homepage
        "pozicijas.html", "pretrunas.html", "balsojumi.html",
        "partijas.html", "mediji.html", "personas.html", "zinas.html", "x.html",
        "saites.html", "finanses.html", "analizes.html", "temas.html",
        "spriedzes.html", "about.html", "kontakti.html", "blog.html", "likumi.html",
        "likumprojekti.html",
        "statistika.html", "saeima.html", "atbalsts.html", "laime.html",
    ]
    if VALDIBA_PUBLISHED:
        root_pages.append("valdiba.html")
    if GADS_PUBLISHED:
        root_pages.append("2026.html")
    for p in root_pages:
        urls.append(f"{BASE_URL}/{p}")

    for slug in topic_slugs or []:
        urls.append(f"{BASE_URL}/temas/{slug}.html")

    for slug in law_slugs or []:
        urls.append(f"{BASE_URL}/likumi/{slug}.html")

    for p in politicians:
        urls.append(f"{BASE_URL}/politiki/{p['slug']}.html")

    # Kopīgās vietas: no koka, jo render_places tās raksta (un vecās dzēš)
    # katrā saites/politiki renderā.
    for page in sorted((atmina_dir / "vietas").glob("*.html")):
        urls.append(f"{BASE_URL}/vietas/{page.name}")

    for party in parties:
        sn = party.get("short_name") or ""
        if sn:
            urls.append(f"{BASE_URL}/partijas/{_party_page_slug(sn)}.html")

    for outlet in load_outlets():
        urls.append(f"{BASE_URL}/mediji/{outlet['slug']}.html")

    for post in blog_posts:
        slug = post.get("slug")
        if slug:
            urls.append(f"{BASE_URL}/blog/{slug}.html")

    for a in analyses:
        slug = a.get("slug")
        if slug:
            urls.append(f"{BASE_URL}/analizes/{slug}.html")

    for s in syntheses or []:
        slug = s.get("slug")
        if slug:
            urls.append(f"{BASE_URL}/sintezes/{slug}.html")

    for c in contradictions or []:
        urls.append(f"{BASE_URL}/pretrunas/{c['id']}.html")

    # Bills (Phase 1B-i)
    for b in bills or []:
        urls.append(f"{BASE_URL}/likumprojekti/{b['slug']}.html")

    # CSP statistika detail pages
    for tid in ["NVA011m", "PCI021m", "DSV010m", "IRS010m", "IKP010",
                "VFV050", "NNI030", "KRE020m", "IBE010", "ISP010c"]:
        urls.append(f"{BASE_URL}/statistika/{tid}.html")

    lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')
    for url in urls:
        lines.append(
            f"  <url><loc>{url}</loc></url>"
        )
    lines.append("</urlset>")
    lines.append("")
    (atmina_dir / "sitemap.xml").write_text("\n".join(lines), encoding="utf-8")
    logger.info("Generated sitemap.xml with %d URLs", len(urls))


def _generate_og_image(dest: Path) -> None:
    """Generate a 1200x630 Open Graph image for social sharing.

    Uses the site's dark theme colors. Skips silently if Pillow is missing.
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        logger.warning("Pillow not available — skipping og-image.png generation")
        return

    W, H = 1200, 630
    bg = (13, 16, 20)           # --bg
    text_color = (226, 228, 233)  # --text
    muted = (144, 164, 174)      # --accent (blue-grey)
    tagline_color = (139, 143, 163)
    accent_bar = (183, 28, 28)   # --accent-highlight

    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([(0, H - 14), (W, H)], fill=accent_bar)

    try:
        title_font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 120)
        sub_font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 48)
        small_font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 30)
    except OSError:
        title_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    def _centered(text: str, y: int, font, fill) -> None:
        bb = draw.textbbox((0, 0), text, font=font)
        w = bb[2] - bb[0]
        draw.text(((W - w) // 2, y), text, font=font, fill=fill)

    _centered("atmina.lv", 190, title_font, text_color)
    _centered("Politiskā atmiņa", 340, sub_font, muted)
    _centered(
        "Latvijas politiķu pozīcijas, pretrunas un balsojumi",
        430, small_font, tagline_color,
    )

    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "PNG", optimize=True)
    logger.info("Generated og-image.png")


def _copy_analysis_images(src_dir: Path, dest_dir: Path, *,
                          articles_dir: Path | None = None,
                          include_drafts: bool = False) -> int:
    skip = frozenset() if include_drafts else _draft_analysis_image_stems(articles_dir)
    return _copy_images(
        src_dir, dest_dir, (".png", ".jpg", ".jpeg", ".webp"), skip_stems=skip
    )
