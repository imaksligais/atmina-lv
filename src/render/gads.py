"""Render 2026.html — gada atskats telefonam: abu Saeimu sastāvs,
valdības, 12 mēneši, ciešākie balsojumi un pa pretrunai no katras frakcijas.

Skaitļi nāk no DB renderēšanas brīdī; `content/gads-2026.yaml` dod tikai
redakcionālos teikumus un izvēles ar avotu pie katra. Trūkstošu vai vairs
nederīgu YAML ierakstu renderis nosauc stderr rindā «[gads]».

Ko skaita:
- pozīcijas = ``claim_type='position'`` politiķiem (``relationship_type='tracked'``,
  tātad bez medijiem un organizācijām), bez ``needs_review``;
- balsojumi = ``saeima_votes`` bez klātbūtnes reģistrācijas;
- pretrunas = ``confirmed=1`` (``fetch_contradictions``), publicētas šajā gadā.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from src.briefs import brief_publish_key, brief_subject_date, is_brief_published, published_brief_keys
from src.render._common import (
    ASSETS_DIR,
    ELECTION_DATE,
    _lv_number,
    _party_page_slug,
    _render_page,
    _slugify,
    lv_date,
    lv_date_locative,
    og_render,
)
from src.render._common.constants import PROJECT_ROOT
from src.render.contradictions import _og_text
from src.render.daily_brief import vote_picture, vote_seats_svg
from src.render.saeima import SEATS_TOTAL, _arc_positions
from src.render.votes_matrix import (
    _is_procedural_vote,
    presence_motif_exclusion_sql,
    vote_faction_label,
)

# Publicēšanas slēdzis: False = lapa rodas tikai ar --drafts, sitemapā tās nav.
# Uz True tikai pēc operatora apstiprinājuma.
GADS_PUBLISHED = True

YEAR = 2026
# Pēdējā diena, kad sākumlapā ir saite uz gada lapu; pati lapa paliek.
LINK_LAST_DAY = date(2027, 1, 15)
# Pilna pozīciju vākšana sākās 2026. gada pavasarī; agrākie mēneši nav salīdzināmi.
FIRST_FULL_MONTH = 4
CONTENT_PATH = PROJECT_ROOT / "content" / "gads-2026.yaml"
TOPICS_SHOWN = 3
# «Ciešs» = lēmumu izšķīra ne vairāk kā tik balsis.
CLOSE_MARGIN = 3
QUOTE_LIMIT = 320

_MONTHS = ("Janvāris", "Februāris", "Marts", "Aprīlis", "Maijs", "Jūnijs", "Jūlijs",
           "Augusts", "Septembris", "Oktobris", "Novembris", "Decembris")
_KNOWN_RESULTS = {"Pieņemts", "Likums", "Paziņojums", "Noraidīts", "Nod. kom."}

_POSITIONS = (
    "FROM claims c JOIN tracked_politicians t ON t.id = c.opponent_id "
    "WHERE c.claim_type = 'position' AND t.relationship_type = 'tracked' "
    "AND c.review_status IS NOT 'needs_review' "
    f"AND c.stated_at >= '{YEAR}-01-01' AND c.stated_at < '{YEAR + 1}-01-01' "
)


def _warn(message: str) -> None:
    print(f"[gads] {message}", file=sys.stderr)


def _unbroken(text: str) -> str:
    """Nedalāma atstarpe aiz skaitļa: «10. maijā» un «43 par» rindas beigās nešķirsies."""
    return re.sub(r"(\d\.?) (?=[a-zāčēģīķļņšūž%])", "\\1\u00a0", text)


def headline_numbers(db: sqlite3.Connection, contradictions: list[dict[str, Any]]) -> dict[str, Any]:
    positions, people, last = db.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT c.opponent_id), MAX(c.stated_at) {_POSITIONS}").fetchone()
    votes, last_vote = db.execute(
        "SELECT COUNT(*), MAX(vote_date) FROM saeima_votes WHERE vote_date LIKE ? "
        f"AND {presence_motif_exclusion_sql('motif')}", (f"{YEAR}-%",)).fetchone()
    return {
        "positions": positions, "people": people, "votes": votes,
        "contradictions": sum((c.get("detected_at") or "").startswith(str(YEAR)) for c in contradictions),
        "as_of": max((last or "")[:10], last_vote or ""),
    }


def _news(db: sqlite3.Connection, month: str, items: list[dict[str, Any]],
          published: set[str]) -> list[dict[str, Any]]:
    """Mēneša ziņas ar saiti uz avotu; nepublicēts pārskats vai svešs balsojums aptur renderi.

    `talak` = kas no ziņas iznāca, ar savu avotu; tam mēnesis nav jāsakrīt.
    """
    def links_of(item: dict[str, Any], any_month: bool = False) -> list[tuple[str, str]]:
        if briefs := item.get("parskats"):
            links = []
            for brief in [briefs] if isinstance(briefs, str) else briefs:
                if brief not in published:
                    raise ValueError(f"gads: {month} ziņas avots {brief} nav publicēts pārskats")
                links.append((f"blog/{brief}.html", "Nedēļas pārskats" if brief.startswith("nedela-")
                              else f"Dienas pārskats, {lv_date(brief)}"))
        elif vote := item.get("balsojums"):
            row = db.execute("SELECT vote_date FROM saeima_votes WHERE id = ?", (vote,)).fetchone()
            if row is None or not (any_month or row[0].startswith(month)):
                raise ValueError(f"gads: {month} ziņas balsojums {vote} nav šajā mēnesī")
            links = [(f"balsojumi.html#vote-{vote}", f"Saeimas balsojums, {lv_date(row[0])}")]
        else:
            links = [(item["saite"], item["avots"])]
        return links

    out = []
    for item in items:
        news = {"text": _unbroken(item["teksts"]), "links": links_of(item), "after": ""}
        if after := item.get("talak"):
            news["after"] = _unbroken(after["teksts"])
            news["links"] += [link for link in links_of(after, any_month=True) if link not in news["links"]]
        out.append(news)
    return out


def months(db: sqlite3.Connection, news: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Mēneša ziņas un, kopš vāc visas pozīcijas, biežākās tēmas (daļa no mēneša pozīcijām)."""
    counts: dict[str, Counter[str]] = {}
    for month, topic, n in db.execute(
            f"SELECT substr(c.stated_at, 1, 7), c.topic, COUNT(*) {_POSITIONS} GROUP BY 1, 2"):
        if int(month[5:]) >= FIRST_FULL_MONTH:
            counts.setdefault(month, Counter())[topic] = n
    approved = published_brief_keys(db)
    published = {
        brief_publish_key(kind, day) for kind, topic, content, created in db.execute(
            "SELECT note_type, topic, substr(content, 1, 200), created_at FROM context_notes "
            "WHERE note_type IN ('daily_brief', 'weekly_brief')")
        if (day := brief_subject_date(topic, content.split("\n", 1)[0], created))
        and is_brief_published(kind, day, approved)
    }
    for month in sorted(counts.keys() - news.keys()):
        _warn(f"{month}: YAML nav mēneša ziņas — mēnesis izlaists")
    out = []
    for month in sorted(news):
        count = counts.get(month, Counter())
        total = count.total()
        out.append({
            "name": _MONTHS[int(month[5:]) - 1], "nr": int(month[5:]), "total": total,
            "news": _news(db, month, news[month], published),
            "top": [{"topic": t, "slug": _slugify(t), "share": 100 * n / total}
                    for t, n in sorted(count.items(), key=lambda kv: (-kv[1], kv[0]))[:TOPICS_SHOWN]],
        })
    return out


def governments(db: sqlite3.Connection, texts: dict[int, dict[str, str]], as_of: str,
                seats: dict[str, int]) -> list[dict[str, Any]]:
    """Valdības, kas strādāja šajā gadā: no uzticības balsojuma līdz nākamajam."""
    rows = db.execute(
        "SELECT p.valid_from_date, p.factions, v.id, v.total_par, v.total_pret, v.total_atturas "
        "FROM coalition_periods p JOIN saeima_votes v ON v.id = p.source_vote_id "
        "WHERE p.valid_from_date <= ? ORDER BY p.valid_from_date, p.valid_from_time",
        (f"{YEAR}-12-31",)).fetchall()
    colors = dict(db.execute("SELECT short_name, color FROM parties").fetchall())
    start, days = date(YEAR, 1, 1), (date(YEAR + 1, 1, 1) - date(YEAR, 1, 1)).days
    out = []
    for i, (since, factions, vote_id, par, pret, att) in enumerate(rows):
        until = rows[i + 1][0] if i + 1 < len(rows) else None
        if until and until <= start.isoformat():
            continue
        if vote_id not in texts:
            _warn(f"uzticības balsojumam {vote_id} YAML nav valdības nosaukuma — izlaista")
            continue
        a = max(date.fromisoformat(since), start)
        b = date.fromisoformat(until or as_of)
        out.append({
            "name": texts[vote_id]["nosaukums"], "factions": factions.split(","), "vote_id": vote_id,
            "color": colors.get(texts[vote_id].get("partija", ""), ""),
            "text": texts[vote_id].get("teksts", "").format(
                vietas=sum(seats.get(f, 0) for f in factions.split(","))),
            # Balsojums no agrāka gada (Siliņas valdība, 2023) te būtu maldinošs.
            "vote": f"{par} par, {pret} pret" + (f", {att} atturējās" if att else "")
            if since >= start.isoformat() else "",
            "since": since, "until": until,
            "from_pct": round(100 * (a - start).days / days, 2),
            "width_pct": round(100 * (b - a).days / days, 2),
        })
    return out


def _roster(db: sqlite3.Connection, convocation: int) -> tuple[str, dict[str, str]] | None:
    """(diena, {deputāts: frakcija}) pēdējai šī gada dienai, kurā ir tieši 100 deputāti ar frakcijām."""
    days = db.execute(
        "SELECT DISTINCT vote_date FROM saeima_votes WHERE vote_date LIKE ? AND url LIKE ? "
        "ORDER BY vote_date DESC", (f"{YEAR}-%", f"%/LIVS{convocation}/%")).fetchall()
    for (day,) in days:
        # MAX izlaiž NULL: klātbūtnes rindas frakciju bieži nenes, balsojumu rindas nes.
        rows = db.execute(
            "SELECT i.deputy_name, MAX(NULLIF(TRIM(i.faction), '')) FROM saeima_individual_votes i "
            "JOIN saeima_votes v ON v.id = i.vote_id WHERE v.vote_date = ? GROUP BY 1", (day,)).fetchall()
        if len(rows) == SEATS_TOTAL and any(f for _, f in rows):
            return day, {name: vote_faction_label(f) for name, f in rows}
    return None


def two_saeimas(db: sqlite3.Connection) -> dict[str, Any] | None:
    """Abu sasaukumu frakcijas pēdējā dienā, kurai ir visi 100 deputāti, un kopīgie deputāti."""
    old, new = _roster(db, 14), _roster(db, 15)
    if old is None or new is None:
        _warn("kādai Saeimai nav dienas ar 100 deputātiem — daļa «Divas Saeimas» izlaista")
        return None
    parties = {r["short_name"]: r for r in db.execute("SELECT short_name, name, color FROM parties")}
    before, after = Counter(old[1].values()), Counter(new[1].values())
    outside = vote_faction_label(None)
    factions = sorted(before | after, key=lambda f: (f == outside, -after[f], -before[f], f))
    rows = []
    for f in factions:
        # Frakcija «SV/AJ» = partiju tabulas «SV-AJ».
        p = parties.get(f.replace("/", "-"))
        rows.append({
            "key": f,
            # Nulles platuma atstarpe: garš saraksta nosaukums drīkst lūzt pie «/».
            "name": "Ārpus frakcijām" if f == outside else (p["name"] if p else f).replace("/", "/\u200b"),
            "slug": _party_page_slug(p["short_name"]) if p else "",
            "color": (p["color"] if p else "") or "", "before": before[f], "after": after[f],
        })

    def arc(count: Counter[str]) -> list[dict[str, Any]]:
        seats = [r["color"] for f, r in zip(factions, rows, strict=True) for _ in range(count[f])]
        return [{"x": x, "y": y, "color": c}
                for (x, y), c in zip(_arc_positions(SEATS_TOTAL), seats, strict=True)]

    # Viens punkts = viens cilvēks ar vietu vienā vai abās Saeimās; pārslēdzot tas aizslīd.
    # Neaktīvam profilam lapas nav, bet vārds pareizā secībā vajadzīgs arī tam.
    profiles = {r[0]: (r[1], "" if r[2] == "inactive" else _slugify(r[1])) for r in db.execute(
        "SELECT DISTINCT i.deputy_name, t.name, t.relationship_type FROM saeima_individual_votes i "
        "JOIN saeima_votes v ON v.id = i.vote_id JOIN tracked_politicians t ON t.id = i.politician_id "
        "WHERE v.vote_date IN (?, ?)", (old[0], new[0]))}
    places: list[dict[str, tuple[float, float]]] = []
    for _, roster in (old, new):
        order = sorted(roster, key=lambda n: (factions.index(roster[n]), n))  # noqa: B023
        places.append(dict(zip(order, _arc_positions(SEATS_TOTAL), strict=True)))
    colors = {f: r["color"] for f, r in zip(factions, rows, strict=True)}
    people = []
    for name in sorted(old[1].keys() | new[1].keys(), key=lambda n: (n not in new[1], places[1].get(n, places[0].get(n)))):
        f14, f15 = old[1].get(name, ""), new[1].get(name, "")
        shown, slug = profiles.get(name, (name, ""))
        # Kam vienā Saeimā vietas nav, tas parādās vai pazūd uz vietas.
        a, b = places[0].get(name) or places[1][name], places[1].get(name) or places[0][name]
        people.append({
            "name": shown, "slug": slug, "f14": f14, "f15": f15, "x0": a[0], "y0": a[1], "x1": b[0], "y1": b[1],
            "c14": colors.get(f14 or f15, ""), "c15": colors.get(f15 or f14, ""),
            "photo": bool(slug) and (ASSETS_DIR / "photos" / f"{slug}.jpg").exists(),
        })

    # Saeimas lapās frakcija «Stabilitātei!» (ST) gada laikā izzuda; bijušie tās
    # deputāti tur ir bez frakcijas, tāpēc to pasaka blakus skaitlim.
    was_st = {r[0] for r in db.execute(
        "SELECT DISTINCT i.deputy_name FROM saeima_individual_votes i JOIN saeima_votes v ON v.id = i.vote_id "
        "WHERE i.faction = 'ST' AND v.vote_date LIKE ?", (f"{YEAR}-%",))}
    return {
        "seats_before": dict(before), "seats_after": dict(after),
        "outside": before[outside],
        "former": sum(f == outside and name in was_st for name, f in old[1].items()),
        "people": people,
        "rows": rows, "stayed": len(old[1].keys() & new[1].keys()),
        "sides": [{"nr": 14, "when": lv_date_locative(old[0]), "seats": arc(before), "key": "before"},
                  {"nr": 15, "when": lv_date_locative(new[0]), "seats": arc(after), "key": "after"}],
    }


def year_link(db: sqlite3.Connection, today: date) -> dict[str, Any] | None:
    """Sākumlapas saite ar 15. Saeimas zāli; None pēc LINK_LAST_DAY."""
    if today > LINK_LAST_DAY:
        return None
    saeimas = two_saeimas(db)
    return {"year": YEAR, "seats": saeimas["sides"][1]["seats"] if saeimas else []}


def close_votes(db: sqlite3.Connection, texts: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """Balsojumi, ko izšķīra ≤ CLOSE_MARGIN balsis, un tie no tiem, ko drīkst rādīt vienus.

    Lēmumam vajag «par» vairāk nekā «pret» un «atturas» kopā. Rāda tikai
    dokumentus ar vienu vienīgu balsojumu (T14); pārējos tikai saskaita.
    """
    chain = Counter(r[0] for r in db.execute("SELECT document_nr FROM saeima_votes"))
    close = []
    for row in db.execute("SELECT * FROM saeima_votes WHERE vote_date LIKE ?", (f"{YEAR}-%",)):
        blockers = row["total_pret"] + row["total_atturas"]
        if not _is_procedural_vote(dict(row)) and abs(row["total_par"] - blockers) <= CLOSE_MARGIN:
            close.append((abs(row["total_par"] - blockers), row["vote_date"], row))
    close.sort(key=lambda c: c[:2])
    # Saeimas ierakstos ir «Uzvārds Vārds»; punkta parakstam vajag parasto secību.
    names = dict(db.execute(
        "SELECT DISTINCT i.deputy_name, t.name FROM saeima_individual_votes i "
        "JOIN tracked_politicians t ON t.id = i.politician_id"))

    def first_name_first(svg: str) -> str:
        return re.sub(r"(?<=<title>)[^<(:]+?(?= \(|:)", lambda m: names.get(m[0], m[0]), svg)

    shown = []
    for _, day, row in close:
        if not row["document_nr"] or chain[row["document_nr"]] != 1 or row["result"] not in _KNOWN_RESULTS:
            continue
        text = texts.get(row["id"])
        if text is None:
            _warn(f"ciešam balsojumam {row['id']} ({row['motif'][:60]}) YAML nav nosaukuma — nav parādīts")
            continue
        if text["pienemts"] != (row["result"] != "Noraidīts"):
            raise ValueError(f"gads: balsojuma {row['id']} teikums neatbilst iznākumam {row['result']}")
        shown.append({
            "id": row["id"], "text": text["teksts"], "day": day,
            "par": row["total_par"], "pret": row["total_pret"], "att": row["total_atturas"],
            "seats": first_name_first(vote_seats_svg(db, row, names=True)),
            "decided": text.get("izskira", ""),
            "picture": first_name_first(vote_picture(db, row, text.get("piezime"), prefix="")),
        })
    for missing in texts.keys() - {s["id"] for s in shown}:
        _warn(f"YAML balsojums {missing} vairs neatbilst ciešo balsojumu noteikumam — nav parādīts")
    return {"total": len(close), "shown": shown}


def then_and_now(contradictions: list[dict[str, Any]], picks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Izvēlētās pretrunas ar abām pusēm; neapstiprināta vai atsaukta klusi neparādās, bet tiek nosaukta."""
    published = {c["id"]: c for c in contradictions}
    out = []
    for pick in picks:
        c = published.get(pick["id"])
        if c is None:
            _warn(f"pretruna {pick['id']} nav publicēta — nav parādīta")
            continue
        sides = []
        for which, key in (("old", "agrak"), ("new", "velak")):
            quote, fragment = c.get(f"{which}_quote"), pick.get(f"{key}_fragments")
            if fragment and fragment not in (quote or ""):
                raise ValueError(f"gads: pretrunas {c['id']} fragments nav burtisks citāts")
            text, is_quote = _og_text(fragment or quote, c.get(f"{which}_stance"), QUOTE_LIMIT)
            if own := pick.get(f"{key}_teksts"):
                text, is_quote = own, False
            sides.append({"day": c[f"{which}_date"], "text": text, "is_quote": is_quote,
                          "moment": pick.get(f"{key}_kad", "")})
        out.append({**c, "sides": sides, "faction": pick["frakcija"], "caveat": _unbroken(pick["atruna"])})
    return out


def render_gads(env, db: sqlite3.Connection, atmina_dir: Path,
                contradictions: list[dict[str, Any]]) -> None:
    """Emit ``atmina_dir/2026.html`` un tās dalīšanās kartīti."""
    content = yaml.safe_load(CONTENT_PATH.read_text(encoding="utf-8"))
    numbers = headline_numbers(db, contradictions)
    saeimas = two_saeimas(db)
    before, after = (saeimas["seats_before"], saeimas["seats_after"]) if saeimas else ({}, {})
    lead = content["ievada_frakcija"]
    then_now = then_and_now(contradictions, content["pretrunas"])
    if missing := after.keys() - {c["faction"] for c in then_now} - {vote_faction_label(None)}:
        _warn(f"pretrunu izlasē nav frakcijas: {', '.join(sorted(missing))}")
    _render_page(env, "gads.html.j2", atmina_dir / f"{YEAR}.html", {
        "year": YEAR,
        "month_names": _MONTHS,
        "election": lv_date_locative(ELECTION_DATE.isoformat()),
        "numbers": numbers,
        "lead": content["ievads"].format(pirms=before.get(lead, 0), pec=after.get(lead, 0)),
        "months": months(db, content["menesi"]),
        "governments": governments(db, content["valdibas"], numbers["as_of"], after),
        "saeimas": saeimas,
        "roster_note": content.get("sastava_piezime", ""),
        "close": close_votes(db, content["balsojumi"]),
        "then_now": then_now,
    })
    card = {"title": f"{YEAR}. gads Latvijas politikā", "saeimas": saeimas,
            "url": f"atmina.lv/{YEAR}.html", "tag": "Trīs valdības, vēlēšanas un jauna Saeima"}
    og_render.render_og_images(
        [(atmina_dir / "assets" / "og" / f"gads-{YEAR}.png",
          env.get_template("og-gads.html.j2").render(card=card))], atmina_dir)
    _warn(f"{YEAR}.html: {_lv_number(numbers['positions'])} pozīcijas, {numbers['votes']} balsojumi")
