"""Render 2026.html — gada atskats telefonam: septiņas īsas daļas.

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

import sqlite3
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from src.briefs import brief_subject_date, is_brief_published, published_brief_keys
from src.render._common import (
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
from src.render.daily_brief import vote_picture
from src.render.saeima import SEATS_TOTAL, _arc_positions
from src.render.votes_matrix import (
    _is_procedural_vote,
    presence_motif_exclusion_sql,
    vote_faction_label,
)

# Publicēšanas slēdzis: False = lapa rodas tikai ar --drafts, sitemapā tās nav.
# Uz True tikai pēc operatora apstiprinājuma.
GADS_PUBLISHED = False

YEAR = 2026
# Pilna pozīciju vākšana sākās 2026. gada pavasarī; agrākie mēneši nav salīdzināmi.
FIRST_FULL_MONTH = 4
CONTENT_PATH = PROJECT_ROOT / "content" / "gads-2026.yaml"
TOPICS_SHOWN = 3
# «Ciešs» = lēmumu izšķīra ne vairāk kā tik balsis.
CLOSE_MARGIN = 3
QUOTE_LIMIT = 320

_MONTHS = ("Janvāris", "Februāris", "Marts", "Aprīlis", "Maijs", "Jūnijs", "Jūlijs",
           "Augusts", "Septembris", "Oktobris", "Novembris", "Decembris")
_OUTCOME = {"Pieņemts": "pieņēma", "Likums": "pieņēma", "Paziņojums": "pieņēma",
            "Noraidīts": "nepieņēma", "Nod. kom.": "nodeva komisijām"}

_POSITIONS = (
    "FROM claims c JOIN tracked_politicians t ON t.id = c.opponent_id "
    "WHERE c.claim_type = 'position' AND t.relationship_type = 'tracked' "
    "AND c.review_status IS NOT 'needs_review' "
    f"AND c.stated_at >= '{YEAR}-01-01' AND c.stated_at < '{YEAR + 1}-01-01' "
)


def _warn(message: str) -> None:
    print(f"[gads] {message}", file=sys.stderr)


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


def months(db: sqlite3.Connection, news: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    """Katram mēnesim biežākās tēmas (daļa no mēneša pozīcijām) un galvenā ziņa."""
    counts: dict[str, Counter[str]] = {}
    for month, topic, n in db.execute(
            f"SELECT substr(c.stated_at, 1, 7), c.topic, COUNT(*) {_POSITIONS} GROUP BY 1, 2"):
        if int(month[5:]) >= FIRST_FULL_MONTH:
            counts.setdefault(month, Counter())[topic] = n
    approved = published_brief_keys(db)
    published = {
        day for topic, content, created in db.execute(
            "SELECT topic, substr(content, 1, 200), created_at FROM context_notes "
            "WHERE note_type = 'daily_brief'")
        if (day := brief_subject_date(topic, content.split("\n", 1)[0], created))
        and is_brief_published("daily_brief", day, approved)
    }
    out = []
    for month in sorted(counts):
        total = counts[month].total()
        top = [{"topic": t, "slug": _slugify(t), "n": n, "share": 100 * n / total}
               for t, n in sorted(counts[month].items(), key=lambda kv: (-kv[1], kv[0]))[:TOPICS_SHOWN]]
        item = news.get(month)
        if item is None:
            _warn(f"{month}: YAML nav mēneša ziņas")
        elif item["parskats"] not in published:
            raise ValueError(f"gads: {month} ziņas avots {item['parskats']} nav publicēts pārskats")
        out.append({"name": _MONTHS[int(month[5:]) - 1], "total": total, "top": top,
                    "news": item["teksts"] if item else "", "brief": item["parskats"] if item else ""})
    widest = max((m["top"][0]["share"] for m in out), default=1)
    for m in out:
        m["bar"] = round(100 * m["top"][0]["share"] / widest, 1)
    return out


def governments(db: sqlite3.Connection, names: dict[int, str], as_of: str) -> list[dict[str, Any]]:
    """Valdības, kas strādāja šajā gadā: no uzticības balsojuma līdz nākamajam."""
    rows = db.execute(
        "SELECT p.valid_from_date, p.factions, v.id, v.total_par, v.total_pret, v.total_atturas "
        "FROM coalition_periods p JOIN saeima_votes v ON v.id = p.source_vote_id "
        "WHERE p.valid_from_date <= ? ORDER BY p.valid_from_date, p.valid_from_time",
        (f"{YEAR}-12-31",)).fetchall()
    start, days = date(YEAR, 1, 1), (date(YEAR + 1, 1, 1) - date(YEAR, 1, 1)).days
    out = []
    for i, (since, factions, vote_id, par, pret, att) in enumerate(rows):
        until = rows[i + 1][0] if i + 1 < len(rows) else None
        if until and until <= start.isoformat():
            continue
        if vote_id not in names:
            _warn(f"uzticības balsojumam {vote_id} YAML nav valdības nosaukuma — izlaista")
            continue
        a = max(date.fromisoformat(since), start)
        b = date.fromisoformat(until or as_of)
        out.append({
            "name": names[vote_id], "factions": factions.split(","), "vote_id": vote_id,
            "par": par, "pret": pret, "att": att, "since": since, "until": until,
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
            # Nulles platuma atstarpe: garš saraksta nosaukums drīkst lūzt pie «/».
            "name": "Ārpus frakcijām" if f == outside else (p["name"] if p else f).replace("/", "/\u200b"),
            "slug": _party_page_slug(p["short_name"]) if p else "",
            "color": (p["color"] if p else "") or "", "before": before[f], "after": after[f],
        })

    def arc(count: Counter[str]) -> list[dict[str, Any]]:
        seats = [r["color"] for f, r in zip(factions, rows, strict=True) for _ in range(count[f])]
        return [{"x": x, "y": y, "color": c}
                for (x, y), c in zip(_arc_positions(SEATS_TOTAL), seats, strict=True)]

    # Saeimas lapās frakcija «Stabilitātei!» (ST) gada laikā izzuda; bijušie tās
    # deputāti tur ir bez frakcijas, tāpēc to pasaka blakus skaitlim.
    was_st = {r[0] for r in db.execute(
        "SELECT DISTINCT i.deputy_name FROM saeima_individual_votes i JOIN saeima_votes v ON v.id = i.vote_id "
        "WHERE i.faction = 'ST' AND v.vote_date LIKE ?", (f"{YEAR}-%",))}
    return {
        "outside": before[outside],
        "former": sum(f == outside and name in was_st for name, f in old[1].items()),
        "rows": rows, "stayed": len(old[1].keys() & new[1].keys()),
        "sides": [{"nr": 14, "when": lv_date_locative(old[0]), "seats": arc(before), "key": "before"},
                  {"nr": 15, "when": lv_date_locative(new[0]), "seats": arc(after), "key": "after"}],
    }


def close_votes(db: sqlite3.Connection, texts: dict[int, dict[str, str]]) -> dict[str, Any]:
    """Balsojumi, ko izšķīra ≤ CLOSE_MARGIN balsis, un tie no tiem, ko drīkst rādīt vienus.

    Lēmumam vajag «par» vairāk nekā «pret» un «atturas» kopā. Rāda tikai
    dokumentus ar vienu vienīgu balsojumu (T14); pārējos tikai saskaita.
    """
    chain = Counter(r[0] for r in db.execute("SELECT document_nr FROM saeima_votes"))
    close = []
    for row in db.execute("SELECT * FROM saeima_votes WHERE vote_date LIKE ?", (f"{YEAR}-%",)):
        blockers = row["total_pret"] + row["total_atturas"]
        if not _is_procedural_vote(dict(row)) and abs(row["total_par"] - blockers) <= CLOSE_MARGIN:
            close.append((abs(row["total_par"] - blockers), row["vote_date"], blockers, row))
    close.sort(key=lambda c: c[:2])
    shown = []
    for _, day, blockers, row in close:
        if not row["document_nr"] or chain[row["document_nr"]] != 1 or row["result"] not in _OUTCOME:
            continue
        text = texts.get(row["id"])
        if text is None:
            _warn(f"ciešam balsojumam {row['id']} ({row['motif'][:60]}) YAML nav nosaukuma — nav parādīts")
            continue
        shown.append({
            "id": row["id"], "question": text["jautajums"], "day": day, "outcome": _OUTCOME[row["result"]],
            "par": row["total_par"], "blockers": blockers,
            "picture": vote_picture(db, row, text.get("piezime"), prefix=""),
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
        out.append({**c, "sides": sides})
    return sorted(out, key=lambda c: c["new_date"] or "")


def render_gads(env, db: sqlite3.Connection, atmina_dir: Path,
                contradictions: list[dict[str, Any]]) -> None:
    """Emit ``atmina_dir/2026.html`` un tās dalīšanās kartīti."""
    content = yaml.safe_load(CONTENT_PATH.read_text(encoding="utf-8"))
    numbers = headline_numbers(db, contradictions)
    _render_page(env, "gads.html.j2", atmina_dir / f"{YEAR}.html", {
        "year": YEAR,
        "election": lv_date_locative(ELECTION_DATE.isoformat()),
        "numbers": numbers,
        "months": months(db, content["menesi"]),
        "governments": governments(db, content["valdibas"], numbers["as_of"]),
        "saeimas": two_saeimas(db),
        "close": close_votes(db, content["balsojumi"]),
        "then_now": then_and_now(contradictions, content["pretrunas"]),
    })
    card = og_render.section_card(
        "Gada atskats", f"{YEAR}. gads politiskajā atmiņā",
        f"Ko politiķi teica un kā balsoja, līdz {lv_date(numbers['as_of'])}",
        [og_render.og_stat(numbers["positions"], "politiķu pozīcija", "politiķu pozīcijas"),
         og_render.og_stat(numbers["votes"], "Saeimas balsojums", "Saeimas balsojumi")],
        "atmina.lv")
    og_render.render_og_images(
        [(atmina_dir / "assets" / "og" / f"gads-{YEAR}.png",
          env.get_template("og-section.html.j2").render(card=card))], atmina_dir)
    _warn(f"{YEAR}.html: {_lv_number(numbers['positions'])} pozīcijas, {numbers['votes']} balsojumi")
