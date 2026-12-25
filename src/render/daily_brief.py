"""Dienas pārskata lapas uzbūve: galvenā ziņa, balsojuma attēls, atveramas rindas.

Strādā ar jau renderētu pārskata HTML, tāpēc publicētais teksts un tā
publicēšanas hešs nemainās. Ko šis modulis neatpazīst (vecs formāts, sadaļa ar
citu uzbūvi), to atstāj lapā tādu, kāds tas bija — nekad neizmet.

Uzbūve (operatora apstiprināta skice 2026-12-24):

1. «Galvenais» pirmais punkts = galvenā ziņa, blakus attēls vai balsojums;
2. pārējie punkti, tēmas un fona sadaļas = `<details>` rindas;
3. cilvēku tabulas = seja, vārds, partija un viņa pozīcijas kopā.
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from datetime import datetime, timedelta
from html import escape
from typing import Any

from bs4 import BeautifulSoup, NavigableString, Tag

from src.briefs import ROUTINE_DAY_START_HOUR
from src.render._common import _initials_from_name, _lv_plural, _slugify, _wrap_tables
from src.render._common.dates import lv_date, lv_date_locative
from src.render._common.text import hero_excerpt
from src.render._common.politician_links import person_anchor
from src.render.saeima import _arc_positions
from src.render.votes_matrix import _is_procedural_vote, vote_faction_label

# ── Avotu saites ─────────────────────────────────────────────────────────────

_CITATION_RE = re.compile(r'\s*\(<a href="(https?://[^"]+)"[^>]*>[^<]*</a>\)')
_EXT_LINK_RE = re.compile(r'<a href="(https?://[^"]+)"')
_BLOCK_RE = re.compile(r"(<(p|li|td)\b[^>]*>)(.*?)(</\2>)", re.S)


def _drop_repeats(html: str) -> str:
    """Viena rindkopa: ja nākamā saite ir uz to pašu rakstu, iepriekšējo «(avots)» izlaiž."""
    urls = [m.group(1) for m in _EXT_LINK_RE.finditer(html)]
    out, pos, seen = [], 0, 0
    for m in _CITATION_RE.finditer(html):
        seen += len(_EXT_LINK_RE.findall(html[pos:m.start()]))
        out.append(html[pos:m.start()])
        following = urls[seen + 1] if seen + 1 < len(urls) else None
        if following != m.group(1):
            out.append(m.group(0))
        seen += 1
        pos = m.end()
    out.append(html[pos:])
    return "".join(out)


def collapse_repeated_sources(html: str) -> str:
    """Secīgi teikumi no viena raksta → viena avota saite aiz pēdējā no tiem.

    23.12.2026. pārskata «Galvenais» nesa 29 saites uz 8 rakstiem. Saite, pēc
    kuras seko cits avots, paliek savā vietā, tāpēc katram teikumam avots
    joprojām ir pirmā saite aiz tā.
    """
    return _BLOCK_RE.sub(lambda m: m[1] + _drop_repeats(m[3]) + m[4], html)


# ── Balsojuma attēls ─────────────────────────────────────────────────────────

VOTE_MARKER_RE = re.compile(r"<!--\s*BALSOJUMS:\s*(\d+)\s*(?:\|\s*(.*?)\s*)?-->", re.S)
_BALLOTS = ("Par", "Pret", "Atturas", "Nebalsoja")
_NONE = "Nav"
_BALLOT_CLASS = {"Par": "par", "Pret": "pret", "Atturas": "att", "Nebalsoja": "neb", _NONE: "nav"}
_BALLOT_HEAD = {
    "Atturas": '<abbr title="Atturas">Att.</abbr>',
    "Nebalsoja": '<abbr title="Nebalsoja">Neb.</abbr>',
    _NONE: '<abbr title="Nav ieraksta">Nav</abbr>',
}
_SEAT_ORDER = ("Par", "Atturas", "Nebalsoja", _NONE, "Pret")
SEATS = 100


# Balsojumi par daļu no jautājuma vai par gaitu: matricā tie ir saturiski, bet
# galvenās ziņas attēlam neder bez redaktora marķiera (T14).
_PARTIAL_MOTIF_RE = re.compile(
    r"^Par (?:priekšlikum|debašu|pārtraukum)|termiņu|nodošan\w* .*komisij|darba kārtīb", re.IGNORECASE)


def _lead_vote_urls(content: str) -> list[str]:
    section = re.search(r"^## Galvenais[^\n]*\n(.*?)(?=^## |\Z)", content, re.M | re.S)
    lead = re.search(r"^[-*] (.+)$", section[1], re.M) if section else None
    return re.findall(r"\((https?://titania[^)\s]+)\)", lead[1]) if lead else []


def _vote_for_brief(db: sqlite3.Connection, content: str) -> tuple[sqlite3.Row | None, str | None]:
    """(balsojums, paraksts). Marķieris vai vienīgais saturiskais balsojums, ko citē galvenā ziņa.

    Vairāki saturiski balsojumi bez marķiera = attēla nav: kurš no ķēdes ir
    īstais, jāizlemj redaktoram (T14).
    """
    if marker := VOTE_MARKER_RE.search(content):
        row = db.execute("SELECT * FROM saeima_votes WHERE id = ?", (int(marker[1]),)).fetchone()
        if row is None:
            raise ValueError(f"marķieris BALSOJUMS: {marker[1]} — tāda balsojuma nav")
        return row, marker[2] or None
    rows = {}
    for url in _lead_vote_urls(content):
        row = db.execute("SELECT * FROM saeima_votes WHERE url = ?", (url,)).fetchone()
        if row is not None and not (
            _is_procedural_vote(dict(row)) or _PARTIAL_MOTIF_RE.search(row["motif"] or "")):
            rows[row["id"]] = row
    return (next(iter(rows.values())) if len(rows) == 1 else None), None


def _seats(db: sqlite3.Connection, vote: Any) -> list[tuple[str, str, str]]:
    """100 vietas kā (frakcija, balss, vārds); tukšs saraksts, ja balsu nav.

    Vieta bez ieraksta pieder frakcijai tikai tad, ja tās pašas dienas ieraksti
    kopā dod tieši 100 deputātus; citādi tukšās vietas paliek bez frakcijas.
    """
    ballots = {
        r["deputy_name"]: (vote_faction_label(r["faction"]), r["vote"])
        for r in db.execute(
            "SELECT deputy_name, faction, vote FROM saeima_individual_votes WHERE vote_id = ?",
            (vote["id"],))
        if r["vote"] in _BALLOTS
    }
    if not ballots or len(ballots) > SEATS:
        return []
    # MAX izlaiž NULL: klātbūtnes rindas frakciju bieži nenes, balsojumu rindas nes.
    roster = {
        r[0]: vote_faction_label(r[1])
        for r in db.execute(
            "SELECT i.deputy_name, MAX(NULLIF(TRIM(i.faction), '')) FROM saeima_individual_votes i "
            "JOIN saeima_votes v ON v.id = i.vote_id WHERE v.vote_date = ? GROUP BY i.deputy_name",
            (vote["vote_date"],))
    }
    seats = [(faction, ballot, name) for name, (faction, ballot) in ballots.items()]
    if len(roster) == SEATS:
        seats += [(f, _NONE, n) for n, f in roster.items() if n not in ballots]
    else:
        seats += [("", _NONE, "")] * (SEATS - len(ballots))
    return seats


def _seats_svg(seats: list[tuple[str, str, str]], *, names: bool = True) -> str:
    """Pusloks. `names=False` = kompakts variants kartītei, kas pati ir saite."""
    table: dict[str, Counter[str]] = {}
    for faction, ballot, _ in seats:
        table.setdefault(faction, Counter())[ballot] += 1

    def order(faction: str) -> tuple[int, int, str]:
        c = table[faction]
        side = 0 if c["Par"] > c["Pret"] else 2 if c["Pret"] > c["Par"] else 1
        # Lielākās frakcijas ārmalās, dalītās un klusējošās vidū.
        return (side, c.total() * (1 if side == 2 else -1), faction)

    factions = sorted(table, key=order)
    seats.sort(key=lambda s: (factions.index(s[0]), _SEAT_ORDER.index(s[1]), s[2]))
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="9" class="vp-{_BALLOT_CLASS[ballot]}">'
        + (f"<title>{escape(name)}{f' ({escape(faction)})' if faction else ''}: "
           f"{'nav ieraksta' if ballot == _NONE else ballot.lower()}</title>" if name and names else "")
        + "</circle>"
        for (x, y), (faction, ballot, name) in zip(_arc_positions(SEATS), seats, strict=True)
    )
    total = Counter(ballot for _, ballot, _ in seats)
    label = ", ".join(
        f"{total[b]} {'bez ieraksta' if b == _NONE else b.lower()}" for b in (*_BALLOTS, _NONE) if total[b])
    return (
        f'<svg class="vote-seats" viewBox="-212 -212 424 224" role="img" aria-label="{escape(label)}">{dots}'
        f'<text y="-16" class="vp-big">{total["Par"]}</text><text y="3" class="vp-unit">par</text></svg>')


def vote_seats_svg(db: sqlite3.Connection, vote: Any) -> str:
    """Tikai pusloks (sākumlapas kartītēm). Tukša virkne, ja balsu nav."""
    seats = _seats(db, vote)
    return _seats_svg(seats, names=False) if seats else ""


def _default_caption(vote: Any) -> str:
    return f"{lv_date_locative(vote['vote_date'])} Saeima balsoja: {vote['motif']}"


def vote_picture(
    db: sqlite3.Connection, vote: Any, caption: str | None = None, prefix: str = "../",
) -> str:
    """Sēdvietu pusloks + frakciju tabula vienam balsojumam (HTML).

    `prefix` = ceļš no lapas līdz vietnes saknei (saitei uz balsojumu).
    """
    seats = _seats(db, vote)
    if not seats:
        return ""
    table: dict[str, Counter[str]] = {}
    for faction, ballot, _ in seats:
        table.setdefault(faction, Counter())[ballot] += 1
    total = Counter(ballot for _, ballot, _ in seats)
    columns = [b for b in (*_BALLOTS, _NONE) if total[b]]
    head = "".join(
        f'<th scope="col"><span class="vp-key vp-{_BALLOT_CLASS[b]}" aria-hidden="true"></span>'
        f"{_BALLOT_HEAD.get(b, b)}</th>"
        for b in columns)

    def cells(c: Counter[str]) -> str:
        return "".join(f"<td>{c[b]}</td>" if c[b] else '<td class="is-zero">–</td>' for b in columns)

    body = "".join(
        f'<tr><th scope="row">{escape(f) or "Bez ieraksta"}</th>{cells(table[f])}</tr>'
        for f in sorted(table, key=lambda f: (not f, -table[f].total(), f)))
    text = caption or _default_caption(vote)
    return (
        '<figure class="vote-pic">'
        f"<figcaption>{escape(text)}</figcaption>{_seats_svg(seats)}"
        f'<table class="vp-table"><thead><tr><td></td>{head}</tr></thead><tbody>{body}</tbody>'
        f'<tfoot><tr><th scope="row">Kopā</th>{cells(total)}</tr></tfoot></table>'
        f'<a class="brief-more" href="{prefix}balsojumi.html#vote-{vote["id"]}">Kā balsoja katrs deputāts</a>'
        "</figure>"
    )


def brief_vote_seats(db: sqlite3.Connection, post: dict[str, Any]) -> str:
    """Pusloks ar parakstu sākumlapas kartītei; tukšs, ja pārskatam balsojuma nav.

    Paraksts ir obligāts: bez tā «62 par» blakus virsrakstam lasītos kā balsojums
    par pašu ziņu (23.12.2026.: Saeima atbalstīja iesaldēšanu, ziņa — ka tās nebūs).
    """
    if post.get("note_type") != "daily_brief":
        return ""
    try:
        vote, caption = _vote_for_brief(db, post["content"])
    except ValueError:
        return ""  # to pašu kļūdu nosauc brief_vote_pictures
    svg = vote_seats_svg(db, vote) if vote is not None else ""
    return f"{svg}<p>{escape(caption or _default_caption(vote))}</p>" if svg else ""


def brief_vote_pictures(
    db: sqlite3.Connection, posts: list[dict[str, Any]],
) -> tuple[dict[str, str], list[str]]:
    """{slug: balsojuma attēls} dienas pārskatiem un kļūdu saraksts (nederīgi marķieri)."""
    out: dict[str, str] = {}
    problems: list[str] = []
    for post in posts:
        if post.get("note_type") != "daily_brief":
            continue
        try:
            vote, caption = _vote_for_brief(db, post["content"])
        except ValueError as err:
            problems.append(f"{post['slug']}: {err}")
            continue
        if vote is not None and (html := vote_picture(db, vote, caption)):
            out[post["slug"]] = html
        elif re.search(r"<!--\s*BALSOJUMS\b", post["content"]):
            problems.append(f"{post['slug']}: marķieris BALSOJUMS nedeva attēlu (pieraksts vai balsojums bez balsīm)")
    return out, problems


# ── Cilvēki ──────────────────────────────────────────────────────────────────

def _face(person: dict[str, Any] | None, name: str) -> str:
    data = (person or {}).get("data") or {}
    if data.get("photo"):
        return (f'<img class="bp-face" src="{escape(data["photo"])}" alt="" width="40" height="40" '
                'loading="lazy" decoding="async">')
    return f'<span class="bp-face bp-face--none" aria-hidden="true">{escape(_initials_from_name(name))}</span>'


def _name(person: dict[str, Any] | None, name: str) -> str:
    return person_anchor(person, escape(name)) if person else escape(name)


def _table_rows(table: Tag) -> list[dict[str, Tag]] | None:
    """Tabulas rindas kā {kolonna: šūna}; None, ja kāda rinda neatbilst galvenei."""
    heads = [th.get_text(strip=True) for th in table.select("thead th")]
    rows = []
    for tr in table.select("tbody tr"):
        tds = tr.find_all("td")
        if len(tds) != len(heads):
            return None
        rows.append(dict(zip(heads, tds, strict=True)))
    return rows or None


_POSITION_COLUMNS = {"Politiķis", "Partija", "Tēma", "Pozīcija", "Avots"}


def _people_positions(table: Tag, people: dict[str, dict[str, Any]]) -> str | None:
    """Pozīciju tabula → pozīcijas zem cilvēka, kas tās teica. None = cita tabula."""
    rows = _table_rows(table)
    if not rows or not {"Politiķis", "Pozīcija"} <= set(rows[0]) <= _POSITION_COLUMNS:
        return None
    grouped: dict[tuple[str, str], list[str]] = {}
    for row in rows:
        party = row["Partija"].get_text(" ", strip=True) if "Partija" in row else ""
        parts = []
        if "Tēma" in row:
            parts.append(f'<span class="bp-topic">{row["Tēma"].decode_contents().strip()}</span>')
        parts.append(row["Pozīcija"].decode_contents().strip())
        source = row["Avots"].decode_contents().strip() if "Avots" in row else ""
        if source and source not in ("—", "-"):
            parts.append(f'<span class="bp-src">{source}</span>')
        key = (row["Politiķis"].get_text(" ", strip=True), party)
        grouped.setdefault(key, []).append(f"<li>{' '.join(parts)}</li>")
    items = []
    for (name, party), positions in grouped.items():
        person = people.get(name)
        items.append(
            f'<li class="bp-person">{_face(person, name)}<div class="bp-head">'
            f'<span class="bp-name">{_name(person, name)}</span>'
            + (f'<span class="bp-party">{escape(party)}</span>' if party and party != "—" else "")
            + f'</div><ul class="bp-said" role="list">{"".join(positions)}</ul></li>')
    return f'<ul class="bp-list" role="list">{"".join(items)}</ul>'


def _topic_line(topics: str) -> str:
    """Divas pilnas tēmas un «+N»; pārējās paliek ekrānlasītājam un meklēšanai."""
    if topics in ("", "—"):
        return ""
    names = topics.split(", ")
    more = (f' <span aria-hidden="true">+{len(names) - 2}</span>'
            f'<span class="sr-only">, {escape(", ".join(names[2:]))}</span>') if len(names) > 2 else ""
    return f'<span class="ba-topics">{escape(", ".join(names[:2]))}{more}</span>'


def _most_active(table: Tag, people: dict[str, dict[str, Any]]) -> str | None:
    """«Aktīvākie politiķi» → seja, vārds, tēmas, skaits. None = cita tabula."""
    rows = _table_rows(table)
    if not rows or not {"Politiķis", "Pozīcijas"} <= set(rows[0]):
        return None
    if set(rows[0]) - {"Politiķis", "Partija", "Pozīcijas", "Galvenās tēmas"}:
        return None
    items = []
    for row in rows:
        name = row["Politiķis"].get_text(" ", strip=True)
        person = people.get(name)
        party, topics = (row[k].get_text(" ", strip=True) if k in row else "" for k in ("Partija", "Galvenās tēmas"))
        items.append(
            f'<li class="ba-row">{_face(person, name)}<div class="bp-head">'
            f'<span class="bp-name">{_name(person, name)}</span>'
            + (f'<span class="bp-party">{escape(party)}</span>' if party not in ("", "—") else "")
            + _topic_line(topics)
            + f'</div><span class="ba-n">{escape(row["Pozīcijas"].get_text(strip=True))}</span></li>')
    return f'<ol class="ba-list" role="list">{"".join(items)}</ol>'


# Kājenes pretrunu skaits pa rutīnas dienu tikai tām pretrunu RINDĀM, kuru
# rutīnas diena ir šī vai vēlāka; pamatojums — blog._compute_brief_footers.
FOOTER_ROUTINE_DAY_FROM = "2026-09-25"


# ── Pretrunas ────────────────────────────────────────────────────────────────

def contradictions_by_day(contradictions: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Publicētās pretrunas pa rutīnas dienām, ar to pašu pāreju kā kājenes skaitlim.

    Rutīnas diena sākas 05:00; rindas pirms ``FOOTER_ROUTINE_DAY_FROM`` paliek
    kalendāra dienā (sk. ``blog._compute_brief_footers``), lai kartīšu skaits
    sakristu ar kājeni.
    """
    out: dict[str, list[dict[str, Any]]] = {}
    for c in contradictions:
        try:
            detected = datetime.fromisoformat((c.get("detected_at") or "")[:19])
        except ValueError:
            continue
        card = dict(c)
        for which in ("old", "new"):
            card[f"{which}_excerpt"], card[f"{which}_is_quote"] = hero_excerpt(
                c.get(f"{which}_quote"), c.get(f"{which}_stance"), limit=320)
            card[f"{which}_date_lv"] = lv_date(c.get(f"{which}_date"))
        day = (detected - timedelta(hours=ROUTINE_DAY_START_HOUR)).date().isoformat()
        if day < FOOTER_ROUTINE_DAY_FROM:
            day = detected.date().isoformat()
        out.setdefault(day, []).append(card)
    return out


def _contradiction_card(c: dict[str, Any]) -> str:
    face = _face({"data": {"photo": f"../assets/photos/{c['slug']}.jpg"}} if c["has_photo"] else None,
                 c["politician_name"])

    def side(which: str) -> str:
        text = escape(c[f"{which}_excerpt"] or "")
        if c[f"{which}_is_quote"]:
            text = f"„{text}”"
        when = escape(c[f"{which}_date_lv"])
        source = c.get(f"{which}_source") or ""
        link = (f' <a href="{escape(source)}">{escape(c.get(f"{which}_source_domain") or "avots")}</a>'
                if source.startswith("http") else "")
        return (f'<div class="bc-side"><dt>{escape(c[f"{which}_label"])}, {when}{link}</dt>'
                f"<dd>{text}</dd></div>")

    # Kopsavilkumu izlaiž tikai tad, ja tas burtiski atkārto abus citātus zemāk.
    # Salīdzina sākumu: citāts te mēdz būt garāks nekā kopsavilkumā.
    summary = c.get("summary") or ""
    repeats = c["old_is_quote"] and c["new_is_quote"] and all(
        (c[k] or "").strip(" .…")[:40] in summary for k in ("old_excerpt", "new_excerpt"))
    about = f"<p>{escape(summary)}</p>" if summary and not repeats else ""
    context = f'<p class="bc-context">{escape(c["context_note"])}</p>' if c.get("context_note") else ""

    return (
        f'<article class="bc"><div class="bc-who">{face}<div class="bp-head">'
        f'<span class="bp-name">{escape(c["politician_name"])}</span>'
        f'<span class="bp-party">{escape(c.get("party_short") or "")}</span></div></div>'
        + (f'<h3 class="bc-title">{escape(c["headline"])}</h3>' if c.get("headline") else "")
        + about
        + f'<dl class="bc-pair">{side("old")}{side("new")}</dl>{context}'
        f'<a class="brief-more" href="../pretrunas/{c["id"]}.html">{escape(c["badge_label"])}</a></article>'
    )


# ── Sadaļas ──────────────────────────────────────────────────────────────────

_FOLDED = ("Papildu konteksts", "Koalīcija vs Opozīcija", "Spriedzes")
_COUNT_RE = re.compile(r"^(.*?)\s*\((\d+)\s+pozīcij.*\)$", re.S)


def _split(nodes: list[Any], tag: str) -> tuple[list[Any], list[tuple[Tag, list[Any]]]]:
    before: list[Any] = []
    parts: list[tuple[Tag, list[Any]]] = []
    for node in nodes:
        if isinstance(node, Tag) and node.name == tag:
            parts.append((node, []))
        else:
            (parts[-1][1] if parts else before).append(node)
    return before, parts


def _html(nodes: Any) -> str:
    """HTML ar ekranētu tekstu: `str(NavigableString)` atgrieztu «&lt;» kā «<»."""
    return "".join(
        n.output_ready("minimal") if isinstance(n, NavigableString) else str(n) for n in nodes).strip()


def _row(summary: str, body: str, *, count: str = "", anchor: str = "") -> str:
    ident = f' id="{anchor}"' if anchor else ""
    n = f'<span class="br-n">{count}</span>' if count else ""
    return (f'<details class="brief-row"{ident}><summary><h3 class="br-t">{summary}</h3>{n}</summary>'
            f'<div class="br-body">{body}</div></details>')


def _story(li: Tag) -> tuple[str, str] | None:
    """Punkts → (treknais ievads, pārējais teksts). None, ja ievada nav."""
    nodes = list(li.children)
    if len(nodes) == 1 and isinstance(nodes[0], Tag) and nodes[0].name == "p":
        nodes = list(nodes[0].children)
    while nodes and isinstance(nodes[0], NavigableString) and not nodes[0].strip():
        nodes.pop(0)
    if not nodes or not isinstance(nodes[0], Tag) or nodes[0].name != "strong":
        return None
    title = nodes[0].decode_contents().strip()
    rest = _html(nodes[1:])
    # Virsraksta avots: ja nākamā saite ir tas pats raksts, pietiek ar to.
    title_source = ""
    if m := re.match(r'\s*\((<a href="(https?://[^"]+)"[^>]*>[^<]*</a>)\)', rest):
        rest = rest[m.end():]
        following = _EXT_LINK_RE.search(rest)
        if following is None or following[1] != m[2]:
            title_source = f'<p class="br-src">Virsraksta avots: {m[1]}</p>'
    rest = re.sub(r"^\s*[.:—–-]\s*", "", rest)
    # Bez kola teksts ir savs teikums. «airBaltic» un «eID» paliek, kā rakstīti.
    if (word := re.match(r"\w+", rest)) and word[0].islower():
        rest = rest[0].upper() + rest[1:]
    if title.count("<a ") or not (rest or title_source):
        return None
    return title.rstrip(" .:"), (f"<p>{rest}</p>" if rest else "") + title_source


def build_daily_html(
    content_html: str,
    *,
    people: list[dict[str, Any]] | None = None,
    visual_html: str = "",
    support_html: str = "",
    contradictions: list[dict[str, Any]] | None = None,
    topic_pages: frozenset[str] = frozenset(),
) -> str:
    """Pārskata HTML → lapas ķermenis. `visual_html` = balsojums vai attēls blakus galvenajai ziņai."""
    by_name = {p["name"]: p for p in people or [] if p.get("name")}
    contradictions = contradictions or []
    content_html = re.sub(r"(?<=\d) (?=[%€])", "\u00a0", content_html)
    soup = BeautifulSoup(content_html, "html.parser")
    before, sections = _split(list(soup.children), "h2")
    out: list[str] = []
    folded: list[str] = []
    active = ""
    lead_done = False

    def aside() -> str:
        return f'<div class="brief-visual">{visual_html}</div>' if visual_html else ""

    if _html(before):
        out.append(_html(before))
    for heading, nodes in sections:
        title = heading.get_text(" ", strip=True)
        tables = [n for n in nodes if isinstance(n, Tag) and n.name == "table"]
        if title == "Galvenais" and not lead_done:
            lead_done = True
            out.append(_lead(nodes, aside()) + support_html)
            if contradictions:
                word = _lv_plural(len(contradictions), "Pretruna", "Pretrunas")
                out.append(f'<section class="brief-contra"><h2>{word}</h2>'
                           + "".join(map(_contradiction_card, contradictions)) + "</section>")
            out.append("\0ACTIVE\0")
            continue
        if title == "Aktīvākie politiķi" and len(tables) == 1 and not active:
            if rows := _most_active(tables[0], by_name):
                rest = _html([n for n in nodes if n is not tables[0]])
                active = f'<section class="brief-active"><div class="ba-title"><h2>Visvairāk runāja</h2><span>pozīcijas</span></div>{rows}{rest}</section>'
                continue
        if title == "Galvenās tēmas":
            out.append(_topics(nodes, by_name, topic_pages))
            continue
        if title == "Pretrunas" and contradictions and len(tables) == 1:
            rows = _table_rows(tables[0]) or []
            shown = {(c["politician_name"], c.get("topic")) for c in contradictions}
            named = {tuple(r[k].get_text(" ", strip=True) if k in r else "" for k in ("Politiķis", "Tēma"))
                     for r in rows}
            if named and named <= shown:
                # Kartītes augstāk rāda tās pašas pretrunas ar aprakstu un avotiem.
                if rest := _html([n for n in nodes if n is not tables[0]]):
                    out.append(rest)
                continue
        if title in _FOLDED and _html(nodes):
            count = str(len(_table_rows(tables[0]) or [])) if title == "Spriedzes" and tables else ""
            folded.append(_row(escape(title), _html(nodes), count="" if count == "0" else count))
            continue
        out.append(f"<h2>{heading.decode_contents()}</h2>{_html(nodes)}")
    if not lead_done:
        out.insert(0, aside() + support_html + "\0ACTIVE\0")
    if folded:
        out.append(f'<section class="brief-rows"><h2>Plašāk</h2>{"".join(folded)}</section>')
    return _wrap_tables("\n".join(out).replace("\0ACTIVE\0", active)).replace(
        '<div class="table-scroll"><table class="vp-table">', '<div class="vp-scroll"><table class="vp-table">')


def _lead(nodes: list[Any], aside: str) -> str:
    lists = [n for n in nodes if isinstance(n, Tag) and n.name == "ul"]
    extra = _html([n for n in nodes if not (isinstance(n, Tag) and n.name == "ul")])
    items = lists[0].find_all("li", recursive=False) if len(lists) == 1 else []
    stories = [_story(li) for li in items]
    if extra or not stories or not all(stories):
        # Vecais formāts: teksts paliek, kā rakstīts, tikai blakus attēlam.
        return (f'<section class="brief-lead{" has-visual" if aside else ""}">'
                f'<div class="brief-lead-text"><h2>Galvenais</h2>{_html(nodes)}</div>{aside}</section>')
    title, body = stories[0]
    more = ('<div class="brief-rows brief-stories"><h2>Vēl šajā dienā</h2>'
            + "".join(_row(t, b) for t, b in stories[1:]) + "</div>") if stories[1:] else ""
    return (f'<section class="brief-lead{" has-visual" if aside else ""}">'
            f'<div class="brief-lead-text"><h2 class="sr-only">Galvenais</h2>'
            f'<p class="brief-standfirst">{title}{"" if title[-1:] in "?!…" else "."}</p>{body}</div>'
            f"{aside}{more}</section>")


def _topics(nodes: list[Any], people: dict[str, dict[str, Any]], topic_pages: frozenset[str]) -> str:
    before, topics = _split(nodes, "h3")
    rows, used = [], set()
    for heading, body in topics:
        title = heading.get_text(" ", strip=True)
        m = _COUNT_RE.match(title)
        name, count = (m[1], m[2]) if m else (title, "")
        prose, positions = [], []
        for node in body:
            grouped = (_people_positions(node, people)
                       if isinstance(node, Tag) and node.name == "table" else None)
            (positions if grouped else prose).append(grouped or _html([node]))
        slug = _slugify(name)
        more = (f'<a class="brief-more" href="../temas/{slug}.html">Visa tēma</a>'
                if slug in topic_pages else "")
        anchor = "" if slug in used else f"tema-{slug}"
        used.add(slug)
        rows.append(_row(escape(name), "".join(prose).strip() + "".join(positions) + more,
                         count=count, anchor=anchor))
    return (f'<section class="brief-rows brief-topics"><h2>Kas par ko runāja</h2>{_html(before)}'
            f'{"".join(rows)}</section>')
