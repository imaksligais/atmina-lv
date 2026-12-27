"""Nedēļas pārskata lapa (operatora apstiprināta skice 2026-12-26).

Dienas pārskata izskats: galvenais stāsts ar vienu objektu blakus, pārējie
stāsti atveramās rindās, «Īsumā» un «Ko gaidīt» blakus. Kopš 2026-12-27 vāka
paneļi ir stāstu durvis: atvērtā stāsta teksts nosaka attēlu augstumu, tāpēc
blakus tekstam tukšums nevar rasties (operators). Objektu izvēlas
rakstītājs ar marķieri stāstā; kods to pats nemeklē (T14). Pārskati, kas
rakstīti pirms šīs formas, paliek vecajā veidnē (`_weekly_body.html.j2`).
"""

from __future__ import annotations

import math
import re
import sqlite3
from collections.abc import Callable
from datetime import date, timedelta
from html import escape
from typing import Any

from bs4 import BeautifulSoup

from src.briefs import _NOT_NEEDS_REVIEW_SQL, _vote_mismatch, _week_vote_data
from src.render._common import _lv_plural
from src.render._common.contradictions import fetch_contradictions
from src.render._common.dates import lv_date
from src.render.daily_brief import (
    _contradiction_card,
    _face,
    _name,
    _row,
    _table_rows,
    contradiction_card_data,
    vote_picture,
    wrap_brief_tables,
)
from src.weekly_page import (
    BRIEFLY,
    LEAD,
    MORE,
    NEXT,
    Figure,
    WeeklyPage,
    figure_value,
    parse_weekly_page,
)

_DAYS = ("P", "O", "T", "C", "Pk", "S", "Sv")
_WEEKDAYS = ("pirmdien", "otrdien", "trešdien", "ceturtdien", "piektdien", "sestdien", "svētdien")


def week_label(start: str, end: str) -> str:
    """«14.–20.12.2026», «30.11.–06.12.2026», «28.12.2026–03.01.2027»."""
    a, b = lv_date(start), lv_date(end)
    return f"{a[:3] if a[3:] == b[3:] else a[:6] if a[6:] == b[6:] else a}–{b}"


def _figure_html(fig: Figure) -> str:
    """Lielais skaitlis un tā daļas joslās; visām joslām viena mērogs, tāpēc grupas var salīdzināt."""
    top = max((figure_value(v) for _, _, rows in fig.groups for _, v in rows), default=0) or 1
    groups = "".join(
        f'<div class="nf-group"><p class="nf-total"><strong>{escape(total)}</strong> {escape(what)}</p>'
        '<ul class="nf-rows" role="list">' + "".join(
            f'<li style="--pct:{figure_value(v) / top * 100:.1f}%"><span>{escape(k)}</span> <b>{escape(v)}</b></li>'
            for k, v in rows) + "</ul></div>"
        for total, what, rows in fig.groups)
    note = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', escape(fig.note, quote=True))
    return (f'<figure class="nf"><figcaption>{escape(fig.title)}</figcaption>'
            f'<div class="nf-groups">{groups}</div><p class="br-src">{note}</p></figure>')


def _figure_problem(db: sqlite3.Connection, fig: Figure) -> str:
    """Katram grafika skaitlim jābūt kādā no nosaukto avotu tekstiem — tas ir skaitlis, ko citē lapa."""
    texts = []
    for url in fig.sources:
        row = db.execute("SELECT content FROM documents WHERE source_url = ? ORDER BY id DESC LIMIT 1", (url,)).fetchone()
        if row is None or not row[0]:
            return f"avota teksta nav datubāzē: {url}"
        texts.append(re.sub(r"(?<=\d)[\u00a0\u202f]", " ", row[0]))
    lost = [n for n in fig.numbers if not any(re.search(rf"(?<![\d,.]){re.escape(n)}(?![\d]|[,.]\d)", t) for t in texts)]
    return f"avotā nav skaitļa {', '.join(lost)}" if lost else ""


def weekly_objects(
    db: sqlite3.Connection, page: WeeklyPage, contradictions: list[dict[str, Any]] | None = None,
) -> tuple[list[str], list[str]]:
    """Objekta HTML katram stāstam (galvenais pirmais; "" = objekta nav) un problēmas.

    To pašu funkciju izsauc glabāšana un `approve_publish.py`, tāpēc pārskats ar
    objektu, ko lapa nevar parādīt, līdz publicēšanai netiek.
    """
    html, problems = [], []
    votes: dict[int, Any] | None = None
    for story in page.all_stories:
        out = ""
        if story.figure:
            if why := _figure_problem(db, story.figure):
                problems.append(f"«{story.title}»: SKAITĻI: {why}")
            else:
                out = _figure_html(story.figure)
        elif story.marker:
            kind, ident, caption = story.marker
            why = ""
            if kind == "BALSOJUMS":
                if votes is None:
                    rows, ballots = _week_vote_data(db, page.start, page.end)
                    votes = {r["id"]: r for r in rows}
                vote = votes.get(ident)
                if vote is None:
                    why = "šajā nedēļā tāda balsojuma nav (klātbūtnes reģistrācija neskaitās)"
                elif mismatch := _vote_mismatch(vote, ballots.get(ident, {})):
                    why = "; ".join(mismatch)
                elif not (out := vote_picture(db, vote, caption)):
                    why = "balsojumam nav deputātu balsu"
            else:
                if contradictions is None:
                    contradictions = fetch_contradictions(db)
                row = next((c for c in contradictions if c["id"] == ident), None)
                if row is None:
                    why = "tādas publicētas pretrunas nav"
                else:
                    card = contradiction_card_data(row)
                    out = _contradiction_card({**card, "summary": "", "badge_label": "Visa pretruna",
                                               "context_note": caption or card.get("context_note")})
            if why:
                problems.append(f"«{story.title}»: {kind} {ident}: {why}")
        html.append(out)
    return html, problems


def weekly_object_problems(db: sqlite3.Connection, content: str) -> list[str]:
    """Viss, kādēļ lapa parādītu mazāk, nekā rakstīts: formas kļūdas un neparādāmi objekti."""
    page = parse_weekly_page(content)
    return page.problems + weekly_objects(db, page)[1] if page else []


def all_weekly_objects(
    db: sqlite3.Connection, posts: list[dict[str, Any]], contradictions: list[dict[str, Any]],
) -> tuple[dict[str, list[str]], list[str]]:
    """{slug: objekti} jaunās formas pārskatiem un visu problēmu saraksts."""
    out, problems = {}, []
    for post in posts:
        if post.get("note_type") == "weekly_brief" and (page := parse_weekly_page(post["content"])):
            out[post["slug"]], bad = weekly_objects(db, page, contradictions)
            problems += [f"{post['slug']}: {p}" for p in page.problems + bad]
    return out, problems


def _dots(total: int, hot: int, cols: int) -> str:
    """Viens punkts = viena pozīcija; lielākās tēmas punkti ir apakšā."""
    rows = max(1, math.ceil(total / cols))

    def path(a: int, b: int) -> str:
        return "".join(f"M{i % cols * 10 + 5} {(rows - i // cols) * 10 - 5}h0" for i in range(a, b))

    return (f'<svg viewBox="0 0 {cols * 10} {rows * 10}" aria-hidden="true"><path d="{path(hot, total)}"/>'
            f'<path class="wk-hot" d="{path(0, hot)}"/></svg>')


def weekly_days(db: sqlite3.Connection, page: WeeklyPage) -> list[dict[str, Any]]:
    """Pa dienām: pozīcijas (tas pats filtrs, kas WEEKLY_STATS), lielākā tēma un Saeimas balsojumi."""
    try:
        first = date.fromisoformat(page.start)
    except ValueError:
        return []
    counts: dict[str, list[int]] = {}
    for day, topic, n in db.execute(
        "SELECT date(c.stated_at), c.topic, COUNT(*) FROM claims c WHERE c.claim_type = 'position' "
        f"AND date(c.stated_at) BETWEEN ? AND ? AND {_NOT_NEEDS_REVIEW_SQL} GROUP BY 1, 2", (page.start, page.end)):
        cell = counts.setdefault(day, [0, 0])
        cell[0] += n
        cell[1] += n if topic == page.top_topic else 0
    votes: dict[str, int] = {}
    for vote in _week_vote_data(db, page.start, page.end)[0]:
        votes[vote["vote_date"][:10]] = votes.get(vote["vote_date"][:10], 0) + 1
    days = [(first + timedelta(days=i)).isoformat() for i in range(7)]
    return [{"day": d, "label": _DAYS[i], "total": counts.get(d, [0, 0])[0], "hot": counts.get(d, [0, 0])[1],
             "votes": votes.get(d, 0)} for i, d in enumerate(days)]


def all_weekly_days(db: sqlite3.Connection, posts: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    return {post["slug"]: weekly_days(db, page) for post in posts
            if post.get("note_type") == "weekly_brief" and (page := parse_weekly_page(post["content"]))}


def _rhythm(page: WeeklyPage, days: list[dict[str, Any]], headlines: dict[str, str]) -> str:
    """«Nedēļa punktos»: datorā septiņas kolonnas, telefonā viena diagramma un zem tās dienu saraksts."""
    total = sum(d["total"] for d in days)
    if not total:
        return ""
    linked = {day for _, day in page.days}
    items = ""
    for d in days:
        head = escape(headlines.get(d["day"], "")) if d["day"] in linked else ""
        votes = (f'<span class="wk-day-votes">{d["votes"]} {_lv_plural(d["votes"], "balsojums", "balsojumi")} Saeimā</span>'
                 if d["votes"] else "")
        body = (f'<span class="wk-dots">{_dots(d["total"], d["hot"], 14)}</span>'
                f'<span class="wk-day"><b>{d["label"]}</b> {d["day"][8:]}.{d["day"][5:7]}.</span>'
                f'<span class="wk-day-n">{d["total"]}<span> {_lv_plural(d["total"], "pozīcija", "pozīcijas")}</span></span>'
                f'<span class="wk-day-head">{head}</span>{votes}')
        items += f'<li><a href="{d["day"]}.html">{body}</a></li>' if head else f"<li><div>{body}</div></li>"
    chart = "".join(f'<span>{_dots(d["total"], d["hot"], 7)}<b>{d["label"]}</b></span>' for d in days)
    return (f'<h2>Nedēļa punktos</h2><p class="wk-key">Viens punkts ir viena atmina.lv reģistrēta pozīcija. '
            f'<span><i aria-hidden="true"></i>Nedēļas lielākā tēma: {escape(page.top_topic)}, '
            f'<b>{sum(d["hot"] for d in days)} no {total}</b></span></p>'
            f'<div class="wk-chart" aria-hidden="true">{chart}</div><ol class="wk-days" role="list">{items}</ol>')


def _people(table_html: str, people: list[dict[str, Any]]) -> str:
    table = BeautifulSoup(table_html, "html.parser").table
    rows = (_table_rows(table) if table else None) or []
    by_name = {p["name"]: p for p in people if p.get("name")}
    items = ""
    for row in rows:
        name, party, count, before = (td.get_text(" ", strip=True) for td in row.values())
        person = by_name.get(name)
        shown = f'<span class="wk-party">{escape(party)}</span>' if party not in ("", "—") else ""
        items += (f'<li>{_face(person, name)}<span class="wk-n">{escape(count)}</span>'
                  f'<span class="bp-name">{_name(person, name)}</span><span class="wk-sub">{shown}'
                  f'<span class="wk-before"><span>nedēļu iepriekš </span>{escape(before)}</span></span></li>')
    return (f'<h3>Visvairāk pozīciju</h3><p class="wk-heads" aria-hidden="true"><span>šonedēļ</span><span>iepriekš</span></p>'
            f'<ol class="wk-people" role="list">{items}</ol>') if items else ""


def _nb(text: str) -> str:
    return re.sub(r"(?<=\d) (?=\d{3}\b|eiro\b|[%€])", "\u00a0", text)


def _book(stories: list[tuple[str, str, str]], pictures: list[tuple[str, str]]) -> str:
    """Vāka paneļi ar stāstiem: (virsraksts, teksts, objekts) un (attēls, fokuss), galvenais pirmais."""
    out = ""
    for n, ((title, text, obj), (src, focus)) in enumerate(zip(stories, pictures, strict=True)):
        shut, first = (" hidden", "") if n else ("", ' fetchpriority="high"')
        head = f"<h2>{title}</h2>" if n else ""
        targets = f"stasts-{n}" + (f" objekts-{n}" if obj else "")
        out += (f'<button class="wk-panel" type="button" aria-expanded="{"false" if n else "true"}" aria-controls="{targets}">'
                f'<span class="wk-pic" style="--focus:{focus}"><img src="{escape(src)}" alt="" '
                f'loading="eager"{first}></span>'
                f'<span class="wk-panel-t">{title}</span></button>'
                f'<div class="wk-story" id="stasts-{n}"{shut}>{head}{text}</div>')
        if obj:
            out += f'<div class="wk-object" id="objekts-{n}"{shut}>{obj}</div>'
    return f'<div class="wk-book" data-open="0" data-panels="{len(stories)}">{out}</div>'


def _split(left: list[str], right: list[str], width: int) -> str:
    """Kolonnu attiecība, ar kuru «Īsumā» un «Ko gaidīt» ir vienlīdz augsti (CSS izlīdzina atlikušos pikseļus)."""
    def height(items: list[str], w: float, least: float) -> float:
        total = 0.0
        for text in items:
            lines, at = 1, 0.0
            for word in text.split():
                if at and at + len(word) * 7.3 > w:
                    lines, at = lines + 1, 0.0
                at += len(word) * 7.3 + 4.2
            total += max(least, lines) * 25.6 + 27
        return total

    def slack(share: float) -> float:
        a, b = height(left, width * share, 1), height(right, width * (1 - share) - 76, 1.9)
        return abs(a - b) / max(1, len(left if a < b else right) - 1)

    best = min((n / 100 for n in range(40, 73)), key=lambda f: (0 if slack(f) <= 9 else slack(f), abs(f - 0.5)))
    return f"{best:.2f}fr {1 - best:.2f}fr"


def build_weekly_html(
    page: WeeklyPage,
    objects: list[str],
    to_html: Callable[[str], str],
    *,
    people: list[dict[str, Any]] | None = None,
    support_html: str = "",
    cover_html: str = "",
    pictures: list[str] | None = None,
    days: list[dict[str, Any]] | None = None,
    headlines: dict[str, str] | None = None,
) -> str:
    """Pārskata daļas → lapas ķermenis. `to_html` = tas pats markdown ceļš, kas dienas pārskatam.

    `pictures` = attēls katram `page.panels` elementam; bez tiem vāks paliek vesels (`cover_html`)."""
    def md(text: str) -> str:
        html = to_html(text).replace('href="/', 'href="../')
        return re.sub(r"(?<=\d) (?=[%€])", "\u00a0", html)

    def inline(text: str) -> str:
        return re.sub(r"^<p>(.*)</p>$", r"\1", md(text).strip(), flags=re.S)

    def when(day: date | None) -> str:
        return f"{day:%d.%m.}<span>{_WEEKDAYS[day.weekday()]}</span>" if day else ""

    lead_object, *row_objects = objects
    rest = list(zip(page.stories, row_objects, strict=True))
    standfirst = f'<h2 class="sr-only">{LEAD}</h2><p class="brief-standfirst">{inline(page.intro)}</p>'
    if pictures:
        shown = sorted((p.story, src, p.focus) for p, src in zip(page.panels, pictures, strict=True) if p.story is not None)
        stories = [("Galvenais stāsts" if n == 0 else _nb(escape(page.all_stories[n].title)),
                    md(page.all_stories[n].text), objects[n]) for n, _, _ in shown]
        out = [f'<section class="wk-lead">{standfirst}{_book(stories, [(src, focus) for _, src, focus in shown])}</section>']
        rest = [pair for n, pair in enumerate(rest, 1) if n not in {n for n, _, _ in shown}]
    else:
        # Attēls stāv blakus stāstam, objekts zem tā pilnā platumā; kamēr attēls nav
        # apstiprināts, objekts paliek blakus, lai labā puse nebūtu tukša.
        beside = cover_html or lead_object
        visual = f'<div class="brief-visual">{beside}</div>' if beside else ""
        out = [f'<section class="brief-lead{" has-visual" if visual else ""}"><div class="brief-lead-text">'
               f"{standfirst}{md(page.lead.text)}</div>{visual}</section>"]
        if cover_html and lead_object:
            out.append(f'<section class="wk-object">{lead_object}</section>')
    # Rindas ir AIZ .brief-lead, ne tajā: `.brief-lead:has(.vote-pic)` citādi
    # nostrādātu arī uz pusloku atveramajā rindā un sarakstu iespiestu puslapā.
    rows = "".join(
        _row(_nb(escape(s.title)), f'<div class="wk-text">{md(s.text)}</div>' + (f'<div class="wk-object">{obj}</div>' if obj else ""))
        for s, obj in rest)
    if rows:
        out.append(f'<section class="brief-rows"><h2>{MORE}</h2>{rows}</section>')
    pair = f"<div><h2>{BRIEFLY}</h2>{md(page.briefly)}</div>" if page.briefly else ""
    if page.upcoming:
        pair += f'<div><h2>{NEXT}</h2><dl class="wk-next">' + "".join(
            f"<div><dt>{when(day)}</dt><dd>{inline(text)}</dd></div>" for day, text in page.upcoming) + "</dl></div>"
    if pair:
        style = ""
        if page.briefly and page.upcoming:
            plain = [[BeautifulSoup(inline(t), "html.parser").get_text() for t in items] for items in (
                [ln.removeprefix("- ") for ln in page.briefly.splitlines() if ln.strip()], [t for _, t in page.upcoming])]
            style = ' style="' + ";".join(f"--split-{k}:{_split(*plain, w)}" for k, w in (("s", 792), ("m", 888), ("l", 1024))) + '"'
        out.append(f'<section class="wk-two wk-brief"{style}>{pair}</section>')
    out += [f"<section><h2>{escape(title)}</h2>{md(body)}</section>" for title, body in page.extra]
    out.append(support_html)
    bottom = _rhythm(page, days or [], headlines or {}) + _people(md(page.people), people or [])
    if bottom:
        out.append(f'<section class="wk-week">{bottom}</section>')
    return wrap_brief_tables("\n".join(out))
