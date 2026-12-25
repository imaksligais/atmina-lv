"""Render index.html (homepage hero) + analizes.html (combined index).

Phase F3f.1 carve-out from ``src/generate.py``. The homepage `index.html`
shows the hero with stats + sparklines + trends; the
combined `analizes.html` index lists analyses + syntheses + blog posts
+ trends + context_notes side-by-side.

Both pages share orchestrator-fetched data (``stats``, ``contradictions``,
``votes``, ``blog_posts``, ``syntheses``, ``analyses``, ``trends_data``,
``context_notes``) — pre-fetching once and threading through avoids
duplicate DB work. ``render_dashboard`` takes the data via 9
positional args (matching peer F3 sub-page pass-through pattern); the
list is long but each value is meaningful at the call site.

Sub-page boundary: imports only from ``src.render._common``,
``src.db`` (``today_lv``, ``CLEAN_START_DATE``), and stdlib + extern
(``markupsafe.Markup``, ``jinja2.Environment``).
"""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment
from markupsafe import Markup

from src.db import CLEAN_START_DATE, today_lv
from src.render._common import (
    PUBLIC_OPPONENT_WHERE,
    lv_date,
    BASE_URL,
    ELECTION_DATE,
    LAIME_LINK_DATES,
    FALLBACK_COLOR,
    TOPIC_COLORS,
    _render_page,
    _slugify,
    hero_excerpt,
    party_color_map,
    trailing_days_cutoff,
)
from src.render.daily_brief import brief_vote_seats, vote_seats_svg
from src.render.focus import (
    _Shown,
    _hero_contradictions,
    _hot_topic,
    _quote_of_day,
    _slot_b_contradiction,
    assemble_focus,
    hero_feed,
)
from src.vestnesis import transcript_doc_sql
from src.render.politicians_tabs import _LV_MONTHS
from src.render.tensions import _fetch_tensions
from src.render.votes_matrix import presence_motif_exclusion_sql

def _fetch_stats(db: sqlite3.Connection) -> dict[str, int]:
    """Dashboard stats. ``claims`` is now restricted to position-type rows
    (media/X first-person stances). The old definition counted Saeima
    voting records too, which made the headline metric misleading — 88%
    of "claims" were legislative votes, not rhetorical positions.

    There is deliberately no ``saeima_vote`` claim count here. One existed
    until 2026-08-02 as ``saeima_claims``: computed on every dashboard
    render, passed into the template context, and read by no template —
    a ``COUNT(*)`` over 568k rows whose result never reached a page. The
    vote-side numbers that ARE published live elsewhere: ``wiki/index.md``
    via ``src/wiki.py`` and the per-politician node counts in
    ``src/render/links.py``. ``votes`` below counts the ledger
    (``saeima_votes``), which is the right source for a headline anyway.
    """
    cutoff_7d = trailing_days_cutoff(7)  # today-6 … today, not 8 days
    is_vote = presence_motif_exclusion_sql("motif")
    return {
        # Real politicians only. The template renders this as "N politiķi"
        # (about.html.j2), and the old `NOT IN ('inactive','commentator')` form
        # counted LETA, LTV Panorāma, De Facto, Latvijas Banka and 23 other
        # audience slots among them — 194 where the truthful figure is 167
        # (operator decision 2026-08-15). A POSITIVE predicate is deliberate:
        # an exclusion list has to be extended every time the taxonomy grows,
        # and `'commentator'` in the old list was already dead (0 rows, inv #11
        # deprecated it). Audience accounts are not lost — they keep their
        # profiles, positions and topic rows; they are simply not "politiķi".
        "politicians": db.execute(
            "SELECT COUNT(*) FROM tracked_politicians "
            "WHERE relationship_type = 'tracked'"
        ).fetchone()[0],
        "parties": db.execute("SELECT COUNT(*) FROM parties").fetchone()[0],
        # Landing "aktīvi politiķi" — the same positive `'tracked'` predicate
        # as "politicians" above: a journalist's, a neutral outlet's or an
        # organization's position claim does not make it an active politician.
        "politicians_active": db.execute(
            "SELECT COUNT(DISTINCT c.opponent_id) FROM claims c "
            "JOIN tracked_politicians p ON p.id = c.opponent_id "
            "WHERE c.claim_type = 'position' AND p.relationship_type = 'tracked'"
        ).fetchone()[0],
        "claims": db.execute(
            f"SELECT COUNT(*) FROM claims WHERE claim_type = 'position' AND {PUBLIC_OPPONENT_WHERE}"
        ).fetchone()[0],
        # Published pretrunas only — `confirmed=0` rows are @devils-advocate
        # survivors / withdrawn rows awaiting the operator (escalation rule 3).
        # Same gate as src/render/contradictions.py; locked by
        # tests/test_confirmed_gate_all_surfaces.py (2026-09-20).
        "contradictions": db.execute(
            "SELECT COUNT(*) FROM contradictions WHERE COALESCE(confirmed, 1) = 1"
        ).fetchone()[0],
        # Klātbūtnes reģistrācija nav balsojums — tas pats filtrs kā balsojumi.html,
        # lai abās lapās ir viens skaits.
        "votes": db.execute(f"SELECT COUNT(*) FROM saeima_votes WHERE {is_vote}").fetchone()[0],
        "claims_7d": db.execute(
            f"SELECT COUNT(*) FROM claims WHERE stated_at >= ? AND claim_type = 'position' AND {PUBLIC_OPPONENT_WHERE}",
            (cutoff_7d,),
        ).fetchone()[0],
        "votes_7d": db.execute(
            f"SELECT COUNT(*) FROM saeima_votes WHERE vote_date >= ? AND {is_vote}", (cutoff_7d,)
        ).fetchone()[0],
        "tensions": db.execute("SELECT COUNT(*) FROM political_tensions").fetchone()[0],
        "documents": db.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
    }


def week_fact(count: int, last_date: str | None, label: str) -> dict[str, str] | None:
    """0-vērtības vietā cilvēcīgs fakts ("Saeima brīvlaikā" sajūtas novēršana).

    ``label`` ir pilna etiķetes frāze ar dzimtei atbilstošu locījumu
    (``"pēdējie balsojumi"`` / ``"pēdējās pretrunas"``) — tā saskan ar
    lietvārda dzimti, ko fiksēts prefikss nespētu.

    Atgriež ``{"label", "date"}``, lai strip stat saglabātu to pašu
    divu-līniju anatomiju kā skaitliskie stati (vērtība + etiķete), nevis
    vienu pelēku vidēja-izmēra rindu. ``None``, ja skaitītājs > 0 (tad
    rāda parasto ciparu) vai nav datuma.
    """
    if count or not last_date:
        return None
    return {"label": label, "date": lv_date(last_date)}


def _sparkline_svg(series: list[int], width: int = 140, height: int = 28, color: str = "#90A4AE") -> Markup:
    if not series or len(series) < 2:
        return Markup("")
    mx = max(series) or 1
    step = width / (len(series) - 1)
    pts = [(i * step, height - (v / mx) * (height - 3) - 1.5) for i, v in enumerate(series)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = "M 0," + f"{height}" + " L " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f" L {width},{height} Z"
    last_x, last_y = pts[-1]
    svg = (
        f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none" aria-hidden="true">'
        f'<path d="{area}" fill="{color}" fill-opacity="0.14"/>'
        f'<polyline fill="none" stroke="{color}" stroke-width="1.4" stroke-linecap="round" '
        f'stroke-linejoin="round" points="{line}"/>'
        f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="2.2" fill="{color}"/>'
        f"</svg>"
    )
    return Markup(svg)


def _fetch_hero_v2_data(db: sqlite3.Connection) -> dict[str, Any]:
    """28-day sparklines + 7-day contradiction count for the hero v2 layout."""
    from datetime import timedelta
    today = today_lv()
    days = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(27, -1, -1)]
    start = days[0]

    def series(sql: str, params: tuple = ()) -> list[int]:
        rows = db.execute(sql, params).fetchall()
        by_day = {r["d"]: r["n"] for r in rows}
        return [by_day.get(d, 0) for d in days]

    # Stenogramma nāk 5–12 dienas pēc sēdes un vienā reizē dod 30–115 pozīcijas:
    # pēc `created_at` apstrādes diena izskatītos pēc aktivitātes lēciena.
    day = (
        "date(CASE WHEN EXISTS (SELECT 1 FROM documents _dt WHERE _dt.id = c.document_id "
        f"AND {transcript_doc_sql('_dt')}) THEN c.stated_at ELSE c.created_at END)"
    )
    positions = series(
        f"SELECT {day} d, COUNT(*) n FROM claims c "
        f"WHERE claim_type = 'position' AND {PUBLIC_OPPONENT_WHERE} AND date(c.created_at) >= ? GROUP BY d",
        (start,),
    )
    # `COALESCE(confirmed, 1) = 1`: an unconfirmed candidate must not show up
    # as "1 jauna pretruna" in the Šonedēļ strip (it did, 2026-09-20, #49).
    contradictions = series(
        "SELECT date(detected_at) d, COUNT(*) n FROM contradictions "
        "WHERE date(detected_at) >= ? AND COALESCE(confirmed, 1) = 1 GROUP BY d",
        (start,),
    )
    # Same `'tracked'`-only predicate as stats["politicians_active"].
    active = series(
        f"SELECT {day} d, COUNT(DISTINCT c.opponent_id) n FROM claims c "
        "JOIN tracked_politicians p ON p.id = c.opponent_id "
        "WHERE c.claim_type='position' AND p.relationship_type = 'tracked' "
        "AND date(c.created_at) >= ? GROUP BY d",
        (start,),
    )

    contradictions_7d = sum(contradictions[-7:])

    accent = "#90A4AE"
    return {
        "spark_positions": _sparkline_svg(positions, color=accent),
        "spark_contradictions": _sparkline_svg(contradictions, color=accent),
        "spark_active": _sparkline_svg(active, color=accent),
        "contradictions_7d": contradictions_7d,
        # `hero_ticker` removed 2026-08-15: it queried the 6 newest claims and
        # formatted relative times on every homepage render, and no template,
        # stylesheet or script ever read it — a repo-wide grep for
        # hero_ticker / heroTicker / hero-ticker returned exactly one hit, the
        # producer itself. Work computed and thrown away.
    }


def _fetch_trends_data(db: sqlite3.Connection) -> dict[str, Any]:
    """Chart data: topics, politicians, timeline for last 14 days.

    All queries are restricted to claim_type='position' so the trend
    visualization reflects rhetorical activity rather than the spiky
    pattern of weekly Saeima vote batches.

    Window narrowed from 30d → 14d and additionally clamped to CLEAN_START_DATE
    so test-era (pre-2026-04-05) MMN-biased ingestion is excluded from the
    public trend charts.
    """
    window_cutoff = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%d")
    cutoff = max(window_cutoff, CLEAN_START_DATE)

    # Topics by position claims
    topic_rows = db.execute(f"""
        SELECT topic, COUNT(*) AS cnt
        FROM claims WHERE stated_at >= ? AND topic IS NOT NULL
          AND claim_type = 'position' AND {PUBLIC_OPPONENT_WHERE}
        GROUP BY topic ORDER BY cnt DESC LIMIT 15
    """, (cutoff,)).fetchall()

    # Most active politicians (positions only)
    pol_rows = db.execute("""
        SELECT tp.name, tp.party, COUNT(*) AS cnt
        FROM claims c JOIN tracked_politicians tp ON c.opponent_id = tp.id
        WHERE c.stated_at >= ? AND c.claim_type = 'position'
          AND tp.relationship_type NOT IN ('inactive', 'commentator')
        GROUP BY c.opponent_id ORDER BY cnt DESC LIMIT 15
    """, (cutoff,)).fetchall()

    # Timeline: daily position counts
    timeline_claims = db.execute(f"""
        SELECT DATE(stated_at) AS day, COUNT(*) AS cnt
        FROM claims WHERE stated_at >= ? AND claim_type = 'position' AND {PUBLIC_OPPONENT_WHERE}
        GROUP BY day ORDER BY day
    """, (cutoff,)).fetchall()

    timeline_docs = db.execute("""
        SELECT DATE(scraped_at) AS day, COUNT(*) AS cnt
        FROM documents WHERE scraped_at >= ?
        GROUP BY day ORDER BY day
    """, (cutoff,)).fetchall()

    # Merge timelines into aligned arrays
    all_days = sorted(set(
        [r["day"] for r in timeline_claims if r["day"]] +
        [r["day"] for r in timeline_docs if r["day"]]
    ))
    claims_by_day = {r["day"]: r["cnt"] for r in timeline_claims if r["day"]}
    docs_by_day = {r["day"]: r["cnt"] for r in timeline_docs if r["day"]}
    party_colors = party_color_map(db)

    return {
        "topics": {
            "labels": [r["topic"] for r in topic_rows],
            "values": [r["cnt"] for r in topic_rows],
            # Stabiņu krāsas no kanoniskās tēmu paletes; nezināmas tēmas →
            # neitrālais fallback. Krāsu masīvs paralēls ``labels``.
            "colors": [
                TOPIC_COLORS.get(r["topic"], FALLBACK_COLOR)
                for r in topic_rows
            ],
        },
        "politicians": {
            "labels": [r["name"] for r in pol_rows],
            "values": [r["cnt"] for r in pol_rows],
            "slugs": [_slugify(r["name"]) for r in pol_rows],
            # Katra politiķa stabiņš savas partijas krāsā (``parties.color``);
            # ``tp.party`` var būt pilnā vai īsā formā — karte nes abas atslēgas.
            "colors": [
                party_colors.get(r["party"] or "", FALLBACK_COLOR)
                for r in pol_rows
            ],
        },
        "timeline": {
            "labels": all_days,
            "claims": [claims_by_day.get(d, 0) for d in all_days],
            "documents": [docs_by_day.get(d, 0) for d in all_days],
        },
    }


_ANALYSIS_NEW_DAYS = 7     # „Jauns" marķieris joslā „Jaunākais" un „Vairāk analīžu"

def analysis_items(
    analyses: list[dict[str, Any]],
    syntheses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Analyses ∪ syntheses kā viena kopa, kārtota PĒC DATUMA dilstoši
    (2026-08-12: ne pa vienam no katra tipa — mēneša veca sintēze stāvēja
    blakus svaigai analīzei). Pirmais elements iet joslā „Jaunākais",
    nākamie divi — sadaļā „Vairāk analīžu" (spec 2026-09-20)."""
    items: list[dict[str, Any]] = []
    for a in analyses[:3]:
        atr = a.get("kind") == "atradums"
        items.append({
            "kind": "analysis",
            "kicker": "Atradums" if atr else "Tematiskā analīze",
            "kicker_href": "analizes.html#atradumi" if atr else "analizes.html#tematic",
            "url": a["url"], "img_dir": "images/analizes",
            "title": a["title"], "description": a.get("description", ""),
            "date": str(a.get("date", ""))[:10],
            "image_filename": a.get("image_filename"),
            "image_light_filename": a.get("image_light_filename"),
            "cta": "Lasīt atradumu" if atr else "Lasīt analīzi",
            "approved_at": a.get("approved_at") or "",
        })
    for s in syntheses[:3]:
        items.append({
            "kind": "synthesis", "kicker": "Sintēze",
            "kicker_href": "analizes.html#sintezes",
            "url": f"sintezes/{s['slug']}.html", "img_dir": "images/synthesis",
            "title": s["title"], "description": s.get("description", ""),
            "date": str(s.get("created", ""))[:10],
            "image_filename": s.get("image_filename"),
            "image_light_filename": s.get("image_light_filename"),
            "cta": "Lasīt sintēzi",
        })
    # Vienā dienā vairāki atradumi → vēlāk publicētais pirmais (approved_at, LV laiks).
    items.sort(key=lambda it: (it["date"], it.get("approved_at", "")), reverse=True)
    return items


def _age_days(date_str: str, today_iso: str) -> int | None:
    try:
        d = datetime.strptime(str(date_str)[:10], "%Y-%m-%d").date()
        t = datetime.strptime(today_iso, "%Y-%m-%d").date()
    except ValueError:
        return None
    return (t - d).days


_OPEN_POSTS_MIN = 14


def _post_months(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pārskati pa mēnešiem, jaunākais pirmais. Atvērti ir jaunākie mēneši, līdz
    redzami vismaz ``_OPEN_POSTS_MIN`` pārskati (mēneša sākumā arī iepriekšējais).
    Nedēļas pārskats pieder mēnesim, kurā nedēļa beidzas — tāpat kā secībā."""
    months: list[dict[str, Any]] = []
    shown = 0
    for post in posts:
        dates = re.findall(r"(\d{4})-(\d{2})-\d{2}", post["date"])
        key = dates[-1] if dates else None
        if not months or (key and key != months[-1]["key"]):
            name = f"{key[0]}. gada {_LV_MONTHS[int(key[1]) - 1]}" if key else "Bez datuma"
            months.append({"key": key, "name": name, "posts": [], "open": shown < _OPEN_POSTS_MIN})
        months[-1]["posts"].append(post)
        shown += 1
    return months


def latest_strip(
    blog_posts: list[dict[str, Any]],
    items: list[dict[str, Any]],
    today_iso: str,
) -> dict[str, Any] | None:
    """Josla „Jaunākais" zem meklētāja (spec 2026-09-20): jaunākais pārskats
    (`blog_posts[0]`, jau kārtoti pēc subjekta datuma) + jaunākā analīze/
    sintēze (`items[0]`). `is_new` = vecums ≤ _ANALYSIS_NEW_DAYS. Bez
    pārskata — tikai analīze; bez nekā — None (josla nerenderējas).
    Ievades netiek mutētas — `blog_posts` koplieto arī blog un analizes lapas."""
    brief = dict(blog_posts[0]) if blog_posts else None
    analysis = dict(items[0]) if items else None
    if brief is None and analysis is None:
        return None
    for it in (brief, analysis):
        if it is not None:
            age = _age_days(it.get("date", ""), today_iso)
            it["is_new"] = age is not None and 0 <= age <= _ANALYSIS_NEW_DAYS
    if brief is not None and not brief.get("headline"):
        brief["headline"] = brief.get("title")
    return {"brief": brief, "analysis": analysis}


def render_dashboard(
    env: Environment,
    db: sqlite3.Connection,
    atmina_dir: Path,
    stats: dict[str, int],
    contradictions: list[dict[str, Any]],
    votes: list[dict[str, Any]],
    blog_posts: list[dict[str, Any]],
    syntheses: list[dict[str, Any]],
    analyses: list[dict[str, Any]],
    trends_data: dict[str, Any],
    context_notes: list[dict[str, Any]],
    days_until: int,
    rankings: dict[str, list[dict[str, Any]]] | None = None,
    tensions: list[dict[str, Any]] | None = None,
) -> None:
    """Emit ``atmina_dir/index.html`` (homepage hero) + ``analizes.html``
    (combined index for analyses + syntheses + blog posts + trends).

    Mirrors the inline blocks previously at ``src/generate.py`` lines
    498-511 (index) + 553-566 (analizes combined index). Long arg list
    matches peer F3 sub-page pass-through pattern (orchestrator pre-fetches
    shared data once); F3g may bundle into a context object once
    ``generate_public_site`` lifts to ``src/render/__init__.py``.

    ``rankings`` (from ``src.render.rankings.fetch_rankings``) drives the
    homepage "Atklāj" discovery block; ``None`` renders the page without it.
    """
    # 1. Index (hero with metrics + sparklines + live ticker)
    hero_data = _fetch_hero_v2_data(db)

    # "Šonedēļ" strip — factual 7-day recap reusing already-fetched counts
    # + a link to the most recent weekly brief (return-habit hook).
    latest_weekly = next(
        (p for p in blog_posts if p.get("note_type") == "weekly_brief"), None
    )
    week_summary = {
        "claims_7d": stats.get("claims_7d", 0),
        "votes_7d": stats.get("votes_7d", 0),
        "contradictions_7d": hero_data.get("contradictions_7d", 0),
        "votes_fact": week_fact(
            stats.get("votes_7d", 0),
            (votes[0].get("vote_date") if votes else None),
            "pēdējie balsojumi",
        ),
        "contradictions_fact": week_fact(
            hero_data.get("contradictions_7d", 0),
            (contradictions[0].get("new_date") if contradictions else None),
            "pēdējās pretrunas",
        ),
        "weekly_brief": latest_weekly,
    }

    # Hero cards: build smart excerpts at sentence/clause boundaries instead
    # of the template's old |truncate(120), which chopped quotes mid-word
    # ("Esmu…", "…un tikai…"). Copy each row so we never mutate the shared
    # `contradictions` list that the pretrunas page and the focus composite
    # below both reuse.
    hero_cards = []
    for c in contradictions[:5]:
        c = dict(c)
        c["old_excerpt"], c["old_is_quote"] = hero_excerpt(c.get("old_quote"), c.get("old_stance"))
        c["new_excerpt"], c["new_is_quote"] = hero_excerpt(c.get("new_quote"), c.get("new_stance"))
        # Virsraksts nosauc priekšmetu, citāti stāv zemāk: kopsavilkums, kas abus
        # citātus atkārto burtiski, tad kartītē būtu tas pats teksts otrreiz.
        c["summary_repeats_quotes"] = bool(
            c.get("headline") and c["old_is_quote"] and c["new_is_quote"]
            and all(c[k].strip(" .…") in (c.get("summary") or "") for k in ("old_excerpt", "new_excerpt")))
        hero_cards.append(c)

    # Lapas līmeņa dedup (2026-09-23): viena un tā pati pretruna/citāts
    # nedrīkst atkārtoties hero karuselī, «Svaigajā pretrunā», «Karstās tēmas»
    # citātos un «Dienas citātā». Prioritāte augšup:
    #   1) karuselis (pirmais ekrāns) patur savas kartītes;
    #   2) «Svaigā pretruna» (B slots) = pirmā svaigā pretruna ĀRPUS karuseļa;
    #      ja tādas nav — assemble_focus esošais rezerves ceļš
    #      (spriedze → citāts → tukšs slots);
    #   3) karstās tēmas citāti, dienas citāts un karuseļa pozīcijas izlaiž
    #      visu, kas jau redzams — sakritība pēc claim id / source_url /
    #      normalizēta teksta (_Shown).
    hero_cons = _hero_contradictions(hero_cards)
    hero_con_ids = {c.get("id") for c in hero_cons}
    shown = _Shown()
    for c in hero_cons:
        shown.add_contradiction(c)
    # B slota pretrunu var paredzēt pirms focus salikšanas — tās citāti arī
    # ir "jau redzami", tāpēc karstās tēmas/dienas citāta atlase filtrē pret tiem.
    slot_b_con = _slot_b_contradiction(contradictions, hero_con_ids)
    if slot_b_con is not None:
        shown.add_contradiction(slot_b_con)

    # Uzmanības centrā composite (spec 2026-07-07) — visi dati re-compute
    # katrā renderā; contradictions = jau padotais enriched saraksts.
    focus = assemble_focus(
        _hot_topic(db, exclude=shown), contradictions,
        tensions if tensions is not None else _fetch_tensions(db),
        _quote_of_day(db, exclude=shown),
        exclude_con_ids=hero_con_ids,
    )

    # Hero karuselis: jauktais saturs (spec 2026-07-07) — pretrunas no
    # hero_cards, balsojumi no jau nofetčotā votes, pozīcijas dedupē pret
    # kompozīta citātiem UN lapā jau redzamajām pretrunām (shown).
    hero_items = hero_feed(db, hero_cards, votes, focus, shown=shown)
    votes_by_id = {v["id"]: v for v in votes}
    for entry in hero_items:
        if entry["kind"] == "vote":
            entry["item"]["seats"] = vote_seats_svg(db, votes_by_id[entry["item"]["id"]])

    approved = dict(db.execute(
        "SELECT subject_key, approved_at FROM publish_approvals WHERE subject_key LIKE 'analizes/%'"
    ).fetchall()) if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='publish_approvals'").fetchone() else {}
    analyses = [{**a, "approved_at": approved.get(a["url"].removesuffix(".html"), "")}
                for a in analyses]
    items = analysis_items(analyses, syntheses)
    latest = latest_strip(blog_posts, items, today_lv().isoformat())
    if latest and latest["brief"]:
        latest["brief"]["seats"] = brief_vote_seats(db, latest["brief"])

    _render_page(env, "index.html.j2", atmina_dir / "index.html", {
        "stats": stats,
        "days_until_election": days_until,
        "election_date": ELECTION_DATE.isoformat(),
        "laime_link": LAIME_LINK_DATES[0] <= today_lv() <= LAIME_LINK_DATES[1],
        "focus": focus,
        "hero_items": hero_items,
        "rankings": rankings or {},
        "week_summary": week_summary,
        "recent_votes": votes[:5],
        "latest": latest,
        "recent_briefs": blog_posts[1:4],   # [0] jau joslā „Jaunākais"
        "more_analyses": items[1:3],
        "trends_data": trends_data,
        "BASE_URL": BASE_URL,
        **hero_data,
    })

    # 6. Analīzes (tematiskās + dienas pārskati + tendences apvienoti).
    # Atradumi (kind: atradums) iet savā cilnē; «Tematiskās» paliek tikai
    # vecās analīzes — nekas no tām nepārvietojas.
    atradumi = [a for a in analyses if a.get("kind") == "atradums"]
    tematic = [a for a in analyses if a.get("kind") != "atradums"]
    _render_page(env, "analizes.html.j2", atmina_dir / "analizes.html", {
        "analyses": tematic,
        "atradumi": atradumi,
        "syntheses": syntheses,
        "posts": blog_posts,
        "post_months": _post_months(blog_posts),
        "trends_data": trends_data,
        "context_notes": context_notes,
    })
