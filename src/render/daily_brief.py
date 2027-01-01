"""Dienas pārskata lapas uzbūve: galvenā ziņa, balsojuma attēls, atveramas rindas.

Strādā ar jau renderētu pārskata HTML, tāpēc publicētais teksts un tā
publicēšanas hešs nemainās. Ko šis modulis neatpazīst (vecs formāts, sadaļa ar
citu uzbūvi), to atstāj lapā tādu, kāds tas bija — nekad neizmet.

Uzbūve (operatora apstiprināta skice 2026-12-24):

1. «Galvenais» pirmais punkts = galvenā ziņa, blakus attēls vai balsojums;
2. pārējie punkti un tēmas = `<details>` rindas; fons un spriedzes ir savā tēmā (2026-12-27);
3. cilvēku tabulas = seja, vārds, partija un viņa pozīcijas kopā.
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from html import escape
from typing import Any

from bs4 import BeautifulSoup, NavigableString, Tag
from markupsafe import Markup
from markupsafe import escape as escape_markup

from src.briefs import ROUTINE_DAY_START_HOUR
from src.render._common import _initials_from_name, _lv_plural, _slugify, _wrap_tables
from src.render._common.dates import lv_date, lv_date_locative
from src.render._common.text import hero_excerpt
from src.render._common.politician_links import person_anchor
from src.render.saeima import _arc_positions
from src.render.votes_matrix import _is_procedural_vote, vote_faction_label
from src.topic_map import TOPIC_GROUPS



def headline_clauses(text: str) -> Markup:
    """Virsraksts ar divām daļām → katra savā <span>, lai rinda lūst pie komata.

    Tikai tad, ja ir viens komats vai semikols un abās pusēs vismaz trīs vārdi:
    uzskaitījumu («Rinkēvičs, Sprūds, Siliņa saskaņo») vai īsu ievadu atstāj
    pārlūka līdzsvarotajam lauzumam.
    """
    parts = re.split(r"(?<=[,;]) ", text)
    if len(parts) != 2 or min(len(p.split()) for p in parts) < 3:
        return escape_markup(text)
    return Markup("<span>{}</span> <span>{}</span>").format(*parts)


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


def vote_seats_svg(db: sqlite3.Connection, vote: Any, *, names: bool = False) -> str:
    """Tikai pusloks (sākumlapas kartītēm). Tukša virkne, ja balsu nav."""
    seats = _seats(db, vote)
    return _seats_svg(seats, names=names) if seats else ""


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


@dataclass
class _Said:
    """Viena pozīcija: tēma (jauktā rindā), teksts, avots un pret ko tā vērsta."""

    text: str
    source: str = ""
    topic: str = ""
    against: list[str] = field(default_factory=list)


_People = dict[tuple[str, str], list[_Said]]


def _positions(table: Tag) -> _People | None:
    """Pozīciju tabula → {(vārds, partija): pozīcijas}. None = cita tabula."""
    rows = _table_rows(table)
    if not rows or not {"Politiķis", "Pozīcija"} <= set(rows[0]) <= _POSITION_COLUMNS:
        return None
    grouped: _People = {}
    for row in rows:
        party = row["Partija"].get_text(" ", strip=True) if "Partija" in row else ""
        source = row["Avots"].decode_contents().strip() if "Avots" in row else ""
        grouped.setdefault((row["Politiķis"].get_text(" ", strip=True), party), []).append(_Said(
            row["Pozīcija"].decode_contents().strip(),
            "" if source in ("—", "-") else source,
            row["Tēma"].decode_contents().strip() if "Tēma" in row else ""))
    return grouped


def _people_html(grouped: _People, people: dict[str, dict[str, Any]]) -> str:
    """Pozīcijas zem cilvēka, kas tās teica."""
    items = []
    for (name, party), said in grouped.items():
        person = people.get(name)
        lines = []
        for s in said:
            parts = [f'<span class="bp-topic">{s.topic}</span>'] if s.topic else []
            if s.against:
                names = ", ".join(_name(people.get(n), n) for n in s.against)
                parts.append(f'<span class="bp-to"><span aria-hidden="true">→</span>'
                             f'<span class="sr-only">Vērsts pret:</span> {names}</span>')
            parts.append(s.text)
            if s.source:
                parts.append(f'<span class="bp-src">{s.source}</span>')
            lines.append(f"<li>{' '.join(parts)}</li>")
        items.append(
            f'<li class="bp-person">{_face(person, name)}<div class="bp-head">'
            f'<span class="bp-name">{_name(person, name)}</span>'
            + (f'<span class="bp-party">{escape(party)}</span>' if party and party != "—" else "")
            + f'</div><ul class="bp-said" role="list">{"".join(lines)}</ul></li>')
    return f'<ul class="bp-list" role="list">{"".join(items)}</ul>'


def _short_names(names: list[str], people: dict[str, dict[str, Any]]) -> list[str]:
    """Uzvārdi rindas priekšskatam; organizācijai pilns nosaukums, vienādiem uzvārdiem iniciālis."""
    def split(name: str) -> tuple[str, str]:
        words = name.split()
        if (people.get(name) or {}).get("organization") or len(words) != 2:
            return "", name
        return words[0], words[1]

    pairs = [split(n) for n in names]
    seen = Counter(last for _, last in pairs)
    return [f"{first[0]}. {last}" if first and seen[last] > 1 else last for first, last in pairs]


def _most_active(table: Tag, people: dict[str, dict[str, Any]]) -> str | None:
    """«Aktīvākie politiķi» → seja, vārds, skaits. None = cita tabula.

    Tēmas šeit neatkārto: tās ar to pašu cilvēku sejām ir tūlīt zem šī saraksta.
    """
    rows = _table_rows(table)
    if not rows or not {"Politiķis", "Pozīcijas"} <= set(rows[0]):
        return None
    if set(rows[0]) - {"Politiķis", "Partija", "Pozīcijas", "Galvenās tēmas"}:
        return None
    items = []
    for row in rows:
        name = row["Politiķis"].get_text(" ", strip=True)
        person = people.get(name)
        party = row["Partija"].get_text(" ", strip=True) if "Partija" in row else ""
        items.append(
            f'<li class="ba-row">{_face(person, name)}<div class="bp-head">'
            f'<span class="bp-name">{_name(person, name)}</span>'
            + (f'<span class="bp-party">{escape(party)}</span>' if party not in ("", "—") else "")
            + f'</div><span class="ba-n">{escape(row["Pozīcijas"].get_text(strip=True))}</span></li>')
    return f'<ol class="ba-list" role="list" style="--n:{len(items)}">{"".join(items)}</ol>'


# Kājenes pretrunu skaits pa rutīnas dienu tikai tām pretrunu RINDĀM, kuru
# rutīnas diena ir šī vai vēlāka; pamatojums — blog._compute_brief_footers.
FOOTER_ROUTINE_DAY_FROM = "2026-09-25"


# ── Pretrunas ────────────────────────────────────────────────────────────────

def contradiction_card_data(c: dict[str, Any]) -> dict[str, Any]:
    """Pretrunas rinda + lauki, ko lasa `_contradiction_card`."""
    card = dict(c)
    for which in ("old", "new"):
        card[f"{which}_excerpt"], card[f"{which}_is_quote"] = hero_excerpt(
            c.get(f"{which}_quote"), c.get(f"{which}_stance"), limit=320)
        card[f"{which}_date_lv"] = lv_date(c.get(f"{which}_date"))
    return card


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
        card = contradiction_card_data(c)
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


def _row(summary: str, body: str, *, count: str = "", anchor: str = "", preview: str = "") -> str:
    ident = f' id="{anchor}"' if anchor else ""
    n = f'<span class="br-n">{count}</span>' if count else ""
    return (f'<details class="brief-row"{ident}><summary><h3 class="br-t">{summary}</h3>{preview}{n}</summary>'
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


def wrap_brief_tables(html: str) -> str:
    return _wrap_tables(html).replace(
        '<div class="table-scroll"><table class="vp-table">', '<div class="vp-scroll"><table class="vp-table">')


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
    background: dict[str, list[Any]] = {}
    topics: list[Any] | None = None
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
            topics = nodes
            out.append("\0TOPICS\0")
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
        if title in _FOLDED and title not in background:
            background[title] = nodes
            continue
        out.append(f"<h2>{heading.decode_contents()}</h2>{_html(nodes)}")
    if not lead_done:
        out.insert(0, aside() + support_html + "\0ACTIVE\0")
    topics_html = _topics(topics, background, by_name, topic_pages) if topics is not None else ""
    if folded := [_row(escape(t), _html(n)) for t, n in background.items() if _html(n)]:
        out.append(f'<section class="brief-rows"><h2>Plašāk</h2>{"".join(folded)}</section>')
    return wrap_brief_tables("\n".join(out).replace("\0TOPICS\0", topics_html).replace("\0ACTIVE\0", active))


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


_REST = "Pārējās tēmas"
_BLOCS = {"Neitrāli": "komentētāji un organizācijas"}


@dataclass
class _Topic:
    name: str
    count: int = 0
    notes: list[str] = field(default_factory=list)   # fons no «Papildu konteksts»
    prose: list[str] = field(default_factory=list)
    people: _People = field(default_factory=dict)
    tensions: list[str] = field(default_factory=list)
    lead: str = ""                                   # fona virsraksts, ja neviens nerunāja


def _topics(nodes: list[Any], background: dict[str, list[Any]], people: dict[str, dict[str, Any]],
            topic_pages: frozenset[str]) -> str:
    """«Galvenās tēmas» + fona sadaļas → viens saraksts, kurā aizvērta rinda jau pasaka, kas runāja.

    Ko no fona ieliek tēmās, to izņem no `background`; atlikušais paliek «Plašāk».
    """
    before, parts = _split(nodes, "h3")
    topics: list[_Topic] = []
    for heading, body in parts:
        title = heading.get_text(" ", strip=True)
        m = _COUNT_RE.match(title)
        topic = _Topic(m[1] if m else title)
        for node in body:
            grouped = _positions(node) if isinstance(node, Tag) and node.name == "table" else None
            if grouped is None:
                topic.prose.append(_html([node]))
            for key, said in (grouped or {}).items():
                topic.people.setdefault(key, []).extend(said)
        topic.count = int(m[2]) if m else sum(map(len, topic.people.values()))
        topics.append(topic)
    # Vecos pārskatos tēmās nav pozīciju tabulu: tur nav, kam fonu pievienot.
    blocs = ""
    if any(t.people for t in topics):
        _merge_notes(topics, background)
        _merge_tensions(topics, background, people)
        blocs = _blocs_row(background.pop("Koalīcija vs Opozīcija", []))
        topics = [t for t in topics if t.name != _REST or t.people or "".join(t.prose).strip()]
        topics.sort(key=lambda t: (t.name == _REST, -t.count))
    used: set[str] = set()
    rows = []
    for t in topics:
        slug = _slugify(t.name)
        more = (f'<a class="brief-more" href="../temas/{slug}.html">Visa tēma</a>'
                if slug in topic_pages else "")
        anchor = "" if slug in used else f"tema-{slug}"
        used.add(slug)
        body = ("".join(t.notes) + "".join(t.prose).strip()
                + (_people_html(t.people, people) if t.people else "") + "".join(t.tensions) + more)
        rows.append(_row(escape(t.name), body, count=str(t.count or ""), anchor=anchor,
                         preview=_preview(t, people)))
    return (f'<section class="brief-rows brief-topics"><div class="ba-title"><h2>Kas par ko runāja</h2>'
            f'<span>pozīcijas</span></div>{_html(before)}{"".join(rows)}{blocs}</section>')


def _note(text: str) -> str:
    return f'<span class="br-who br-note">{text}</span>' if text else ""


def _preview(t: _Topic, people: dict[str, dict[str, Any]]) -> str:
    """Kas runāja (sejas un uzvārdi); jauktai rindai tēmas; fonam bez pozīcijām tā virsraksts."""
    named = list(dict.fromkeys(s.topic for said in t.people.values() for s in said if s.topic))
    if named:
        def cut(n: int) -> str:
            return ", ".join(named[:n]) + (f" +{len(named) - n}" if len(named) > n else "")
        return _note(f'<span class="br-wide">{cut(4)}</span><span class="br-slim">{cut(2)}</span>')
    if not t.people:
        return _note(escape(t.lead))
    names = [name for (name, _), _ in sorted(t.people.items(), key=lambda kv: -len(kv[1]))]
    short = _short_names(names, people)
    shown = "".join(f'<span class="br-p">{_face(people.get(n), n)}<span>{escape(s)}</span></span>'
                    for n, s in zip(names[:4], short[:4], strict=True))
    # Cik sejas redzamas, nosaka platums (CSS), tāpēc katram skaitam ir savs «+N».
    more = "".join(f'<span class="br-m br-m{k}">+{len(names) - k}</span>' for k in range(1, 5) if len(names) > k)
    return f'<span class="br-who">{shown}{more}</span>'


def _topic_for(topics: list[_Topic], name: str) -> _Topic:
    """Tēmas rinda; ja tās nav, izveido un pārnes uz to šīs tēmas pozīcijas no «Pārējās tēmas»."""
    for t in topics:
        if t.name == name:
            return t
    topic = _Topic(name)
    for rest in topics:
        if rest.name != _REST:
            continue
        for key, said in list(rest.people.items()):
            moved = [s for s in said if s.topic == escape(name)]
            if not moved:
                continue
            topic.people[key] = moved
            topic.count += len(moved)
            rest.count -= len(moved)
            if kept := [s for s in said if s not in moved]:
                rest.people[key] = kept
            else:
                del rest.people[key]
            for s in moved:
                s.topic = ""
    topics.append(topic)
    return topic


def _merge_notes(topics: list[_Topic], background: dict[str, list[Any]]) -> None:
    """«Papildu konteksts» → katra piezīme pie savas tēmas. Kas nav tēmas piezīme, paliek."""
    left = []
    for node in background.get("Papildu konteksts", []):
        label = node.select_one(".context-label") if isinstance(node, Tag) else None
        name = label.get_text(" ", strip=True) if label else ""
        if name not in TOPIC_GROUPS:
            left.append(node)
            continue
        topic = _topic_for(topics, name)
        label.string = "Konteksts"
        title = node.find("strong")
        topic.lead = topic.lead or (title.get_text(" ", strip=True) if title else "")
        topic.notes.append(_html([node]))
    background["Papildu konteksts"] = left


def _merge_tensions(topics: list[_Topic], background: dict[str, list[Any]],
                    people: dict[str, dict[str, Any]]) -> None:
    """«Spriedzes» → «→ vārds» pie tās pašas pozīcijas (tas pats runātājs un avots).

    Līdz 2026-12-26 tā var salikt ap 90 % spriedžu: apraksts tur atstāsta to pašu
    izteikumu. Pārējās ar aprakstu paliek savas tēmas beigās.
    """
    left = []
    for node in background.get("Spriedzes", []):
        rows = _table_rows(node) if isinstance(node, Tag) and node.name == "table" else None
        if not rows or not {"Avots", "Mērķis", "Tēma", "Apraksts", "Saite"} <= set(rows[0]):
            left.append(node)
            continue
        for row in rows:
            source, target = (re.sub(r"\s*\([^()]*\)$", "", row[k].get_text(" ", strip=True))
                              for k in ("Avots", "Mērķis"))
            link = row["Saite"].find("a")
            url = f'href="{escape(link["href"])}"' if link else None
            said = next((s for t in topics for (name, _), ss in t.people.items() if name == source
                         for s in ss if url and url in s.source), None)
            if said:
                if target not in said.against:
                    said.against.append(target)
                continue
            name = row["Tēma"].get_text(" ", strip=True)
            topic = next((t for t in topics if t.name == name), None) or next(
                (t for t in topics if t.name == _REST), None) or _topic_for(topics, name)
            topic.tensions.append(
                f'<div class="br-tension"><p class="br-pair">{_name(people.get(source), source)} → '
                f'{_name(people.get(target), target)}</p><p>{row["Apraksts"].decode_contents().strip()}'
                f' {link or ""}</p></div>')
    background["Spriedzes"] = left


def _blocs_row(nodes: list[Any]) -> str:
    """«Koalīcija vs Opozīcija» → saraksta pēdējā rinda: skaitļi priekšskatā, teksts pirms tabulas."""
    if not _html(nodes):
        return ""
    tables = [n for n in nodes if isinstance(n, Tag) and n.name == "table"]
    rows = (_table_rows(tables[0]) if tables else None) or []
    counts = [(r["Bloks"].get_text(" ", strip=True), r["Pozīcijas"].get_text(" ", strip=True))
              for r in rows if {"Bloks", "Pozīcijas"} <= set(r)]
    text = ", ".join(f"{_BLOCS.get(b, b[:1].lower() + b[1:])}\u00a0{n}" for b, n in counts)
    explainer = [n for n in nodes if isinstance(n, Tag) and n.select_one(".bloc-explainer")]
    prose = [n for n in nodes if all(n is not x for x in (*tables, *explainer))]
    return _row("Koalīcija un opozīcija", _html(prose) + _html(tables) + _html(explainer),
                preview=_note(escape(text[:1].upper() + text[1:])))
