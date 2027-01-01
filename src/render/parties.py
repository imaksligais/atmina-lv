"""Render the Partijas (parties) pages.

Phase F3c (refactor-plan-2026-04-29 § Fāze 3) carve-out from
src/generate.py. Imports flow from ``src.render._common``; kaimiņmoduļi ir
``finanses`` (viena KNAB summa abās lapās), ``personas`` (viens politiķu
saraksts un kategorijas) un ``saeima`` (viena sēdvietu ģeometrija).

Outputs:
- ``output/atmina/partijas.html`` — party index with member/claim/
  contradiction counts
- ``output/atmina/partijas/<short_name>.html`` — per-party detail page
  (~15 pages: JV, ZZS, NA, PRO, LPV, AS, ST, MMN, LA, …) with members,
  positions, faction votes, tensions, KNAB summary
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from jinja2 import Environment

from src.render._common import (
    TENSION_BADGE,
    TENSION_TYPE_LV,
    _date_sort_key,
    _persona_category,
    _party_page_slug,
    _render_page,
    _slugify,
    _titlecase_party_name,
    lookup_party_short_name,
    tension_days,
)
from src.render._common import og_render
from src.render._common.constants import PROJECT_ROOT
from src.render._common.enrich import _MOTIF_DECISION_RE, _MOTIF_STAGE_RE
from src.render._common.cvk import read_election_results
from src.render._common.text import word_truncate
from src.profile_kind import active_role_chunks
from src.render import personas as personas_mod
from src.render.finanses import party_donations
from src.render.saeima import _arc_positions

# scripts/fetch_cvk_results.py. Testi to pārsien uz fiksētu fixture failu, lai
# render baseline nemainās ar katru CVK atjauninājumu.
ELECTION_RESULTS_PATH = PROJECT_ROOT / "data" / "cvk_sv2026_rezultati.yaml"
ELECTION_THRESHOLD_PCT = 5.0
_NBSP = " "

# Cik jaunāko rindu rāda cilne; pārējais ir saitē uz pilno sarakstu. Cilnes
# skaitlis vienmēr ir kopskaits, ne šie griesti.
POSITIONS_SHOWN = 30
VOTES_SHOWN = 30
TENSIONS_SHOWN = 20


def _lv_int(n: int) -> str:
    """1557615 → '1 557 615' (nedalāmās atstarpes)."""
    return f"{n:,}".replace(",", _NBSP)


def _lv_pct(x: float) -> str:
    """35.338 → '35,34 %'. Apaļo uz augšu no puses (6,345 → 6,35), kā lasītājs gaida."""
    q = Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{q}".replace(".", ",") + _NBSP + "%"


def _lv_seats(n: int) -> str:
    if n == 0:
        return "0 vietu"
    return f"{n} {'vieta' if n % 10 == 1 and n % 100 != 11 else 'vietas'}"


def load_election_results(path: Path | None = None) -> dict[str, Any] | None:
    """CVK rezultātu YAML → dict. Nav faila vai nav sarakstu → None (bloks netiek rādīts)."""
    return read_election_results(path or ELECTION_RESULTS_PATH)


def _seat_arcs(doc: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
    """Saraksta nr. → visas Saeimas sēdvietas ar ``own`` šī saraksta vietām.

    Ģeometrija un secība (vietas, tad balsis) ir tā pati, kas saeima.html, lai
    partija abās lapās sēž vienā vietā.
    """
    seated = sorted((x for x in doc["lists"] if x["seats"]), key=lambda x: (-x["seats"], -x["votes"]))
    coords = _arc_positions(doc["seats_total"])
    arcs: dict[int, list[dict[str, Any]]] = {}
    start = 0
    for x in seated:
        end = start + x["seats"]
        arcs[x["list_nr"]] = [
            {"x": cx, "y": cy, "own": start <= i < end} for i, (cx, cy) in enumerate(coords)
        ]
        start = end
    return arcs


def _build_election_context(
    doc: dict[str, Any], parties: list[dict[str, Any]]
) -> dict[str, Any]:
    """Sagatavo partijas.html vēlēšanu bloku un piesien rezultātu partiju kartītēm.

    Mutē ``parties``: katrai partijai ar sarakstu pievieno ``election_result``.
    Koalīcijas statusu NEAIZTIEK — līdz jaunās valdības apstiprināšanai strādā līdzšinējā valdība.
    """
    by_id = {p["id"]: p for p in parties}
    max_pct = max(x["percent"] for x in doc["lists"]) or 1.0
    arcs = _seat_arcs(doc)
    rows = []
    for x in sorted(doc["lists"], key=lambda r: -r["votes"]):
        party = by_id.get(x.get("party_id"))
        row = {
            "list_nr": x["list_nr"],
            "name": party["name"] if party else x["cvk_name"],
            "cvk_name": x["cvk_name"],
            "short_name": party["short_name"] if party else None,
            "color": (party.get("color") if party else None) or "var(--text-muted)",
            "votes": _lv_int(x["votes"]),
            "percent": _lv_pct(x["percent"]),
            "seats": x["seats"],
            "seats_text": _lv_seats(x["seats"]),
            "bar_width": f"{x['percent'] / max_pct * 100:.1f}%",
            "below_threshold": x["percent"] < ELECTION_THRESHOLD_PCT,
        }
        rows.append(row)
        if party is not None:
            party["election_result"] = {
                "votes": x["votes"],
                "percent": row["percent"],
                "seats_text": row["seats_text"],
                "seats": x["seats"],
                "seats_total": doc["seats_total"],
                "votes_text": row["votes"],
                "below_threshold": row["below_threshold"],
                "arc": arcs.get(x["list_nr"], []),
            }
    updated = str(doc.get("cvk_updated_at") or "")  # "YYYY-MM-DD HH:MM"
    updated_text = (
        f"{updated[8:10]}.{updated[5:7]}. plkst. {updated[11:16]}" if len(updated) >= 16 else updated
    )
    return {
        "source_url": doc["source_url"],
        "provisional": bool(doc.get("provisional", True)),
        "precincts_counted": doc["precincts_counted"],
        "precincts_total": doc["precincts_total"],
        "updated_text": updated_text,
        "voted": _lv_int(doc["voted"]),
        "eligible": _lv_int(doc["eligible_voters"]),
        "turnout": _lv_pct(doc["turnout_percent"]),
        "seats_total": doc["seats_total"],
        "rows": rows,
        "threshold_index": sum(1 for r in rows if not r["below_threshold"]),
    }


def _fetch_parties_page(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch party data with aggregated stats."""
    try:
        party_rows = db.execute("SELECT * FROM parties ORDER BY id").fetchall()
    except sqlite3.OperationalError:
        return []

    parties = []
    for r in party_rows:
        p = dict(r)
        # Īpašvārdi latviski nav Title Case («Apvienotais saraksts», ne «… Saraksts»);
        # titlecase tikai VISU-LIELO-BURTU reģistra nosaukumiem («SARAUJ, LATGALE!»).
        p["display_name"] = _titlecase_party_name(p["name"]) if p["name"].isupper() else p["name"]
        short = p["short_name"]
        p["member_count"] = db.execute("""
            SELECT COUNT(*) FROM tracked_politicians
            WHERE (party = ? OR party = ?) AND relationship_type NOT IN ('inactive', 'commentator')
        """, (p["name"], short)).fetchone()[0]
        p["claims_count"] = db.execute("""
            SELECT COUNT(*) FROM claims c
            JOIN tracked_politicians tp ON c.opponent_id = tp.id
            WHERE (tp.party = ? OR tp.party = ?) AND tp.relationship_type NOT IN ('inactive', 'commentator')
              AND c.claim_type = 'position'
        """, (p["name"], short)).fetchone()[0]
        p["contradictions_count"] = db.execute("""
            SELECT COUNT(*) FROM contradictions ct
            JOIN tracked_politicians tp ON ct.opponent_id = tp.id
            WHERE (tp.party = ? OR tp.party = ?) AND tp.relationship_type NOT IN ('inactive', 'commentator')
              AND COALESCE(ct.confirmed, 1) = 1
        """, (p["name"], short)).fetchone()[0]
        parties.append(p)
    return parties


# personas.html kategorija → partijas lapas grupa; secība = secība lapā.
_GROUP_LABELS = {
    "Valdība": "Valdībā", "Saeima": "Saeimā", "EP deputāti": "Eiropas Parlamentā",
    "Pašvaldības": "Pašvaldībās", "Citi": "Citi",
}


def _group_key(p: dict[str, Any]) -> str:
    """Kur politiķis strādā TAGAD. personas.html «Deputāti» ietver arī bijušos
    (ir balsojumi), tāpēc Saeimā liek tikai šī sasaukuma sarakstu; pārējos — pēc amata."""
    if p["category"] == "Valdība":
        return "Valdība"
    if p.get("saeima15"):
        return "Saeima"
    category = _persona_category(0, "tracked", p.get("party"), p.get("role"), 0)
    return category if category in _GROUP_LABELS else "Citi"


def _office_rank(role: str | None) -> int:
    """Vadība pirms pārējiem: premjers, ministri, Saeimas priekšsēdētājs, frakcijas vadītājs."""
    best = 9
    for part in active_role_chunks((role or "").replace(";", ",")):
        if "(14. saeima)" in part:  # iepriekšējā sasaukuma amats
            continue
        part = re.sub(r"\(.*?\)", "", part).strip()
        if part in ("ministru prezidents", "ministru prezidente"):
            best = min(best, 0)
        elif re.search(r"ministr(s|e)$", part):
            best = min(best, 1)
        elif re.fullmatch(r"saeimas priekšsēdētāj(s|a)", part):
            best = min(best, 2)
        elif re.search(r"frakcijas (vadītāj|priekšsēdētāj)(s|a)$", part):
            best = min(best, 3)
    return best


def _fetch_people(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Tie paši cilvēki un skaitļi kā personas.html, ar 15. Saeimas atzīmi."""
    people = personas_mod._fetch_personas(db)
    personas_mod._apply_saeima15(people, *personas_mod._load_saeima15_names(
        personas_mod.ELECTED_PATH, personas_mod.COHORT_PATH, personas_mod.AMATI_PATH))
    return people


def _member_groups(members: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = {}
    for m in members:
        buckets.setdefault(_group_key(m), []).append(m)
    labels = _GROUP_LABELS if len(buckets) > 1 else {**_GROUP_LABELS, "Citi": "Politiķi"}
    return [
        {"label": label, "members": sorted(
            buckets[key], key=lambda m: (_office_rank(m.get("role")), -m["claims_count"], m["name"]))}
        for key, label in labels.items() if key in buckets
    ]


# saeima_votes.result → vārds lasītājam (tie paši vārdi kā balsojumi.html, bmv1.js).
# «Paziņojums» un tukšs nav iznākums — nerāda.
_OUTCOME = {
    "Pieņemts": "Pieņemts", "Likums": "Pieņemts likums", "Noraidīts": "Noraidīts",
    "Nod. kom.": "Nodots komisijām",
}


def _vote_decision(motif: str | None, result: str | None) -> str:
    """Par ko TIEŠI balsoja un kas iznāca: «Par priekšlikumu Nr. 2 · Noraidīts».

    Virsraksts apraksta likumprojektu, ne šo balsojumu (T14, T20): bez šīs rindas
    termiņa balsojums 8888 izskatījās pēc noraidīta līguma, ko 8887 pieņēma.
    """
    text = " ".join((motif or "").split())
    decision = _MOTIF_DECISION_RE.match(text)
    stage = _MOTIF_STAGE_RE.search(text)
    if decision:
        what = decision.group(1)
    elif stage and "darba kārtībā" in stage.group(1):
        what = "Par iekļaušanu sēdes darba kārtībā"
    elif stage:
        what = stage.group(1).removesuffix(", steidzams")
        what = what[0].upper() + what[1:]
    else:
        what = ""
    what = re.sub(r"(Nr\.|\b\d\.)(?=\d|lasīj)", r"\1 ", what)
    return " · ".join(x for x in (what, _OUTCOME.get(result or "")) if x)


# Teikuma beigas: mazais burts un punkts, tad lielais («1. jūlija», «J. Viļums» nav).
_SENTENCE_END = re.compile(r"(?<=[a-zāčēģīķļņšūž»”\")]\.)\s+(?=[«“\"A-ZĀČĒĢĪĶĻŅŠŪŽ])")


def _vote_title(summary: str | None) -> str:
    """Pirmais kopsavilkuma teikums; pārējais ir balsojuma kartītē, uz kuru ved saite."""
    return word_truncate(_SENTENCE_END.split((summary or "").strip(), maxsplit=1)[0], 220)


def _fetch_faction_votes(db: sqlite3.Connection, short: str) -> tuple[list[dict[str, Any]], int]:
    """(jaunākie balsojumi, kopskaits) partijas FRAKCIJAI balsošanas brīdī.

    Pēc ``siv.faction``, ne pēc politiķa šodienas partijas (T6): citādi partijai
    bez frakcijas parādās viena bijušā deputāta balsis no citas frakcijas. Skaita
    arī neizsekotos deputātus; klātbūtnes reģistrācija nav balsojums (DC 4b).
    """
    slug = _party_page_slug(short)  # «SV-AJ» un frakcijas «SV/AJ» ir viena partija
    labels = [r[0] for r in db.execute(
        "SELECT DISTINCT faction FROM saeima_individual_votes WHERE TRIM(COALESCE(faction, '')) != ''")
        if _party_page_slug(r[0]) == slug]
    if not labels:
        return [], 0
    ph = ",".join("?" * len(labels))
    where = f"siv.faction IN ({ph}) AND siv.vote IN ('Par','Pret','Atturas','Nebalsoja')"
    total = db.execute(
        f"SELECT COUNT(DISTINCT siv.vote_id) FROM saeima_individual_votes siv WHERE {where}", labels,
    ).fetchone()[0]
    rows = db.execute(f"""
        SELECT sv.id, sv.vote_date AS date, COALESCE(NULLIF(sv.summary, ''), sv.motif) AS summary, sv.motif, sv.result,
               SUM(siv.vote = 'Par') AS par, SUM(siv.vote = 'Pret') AS pret,
               SUM(siv.vote = 'Atturas') AS atturas, SUM(siv.vote = 'Nebalsoja') AS nebalsoja
        FROM saeima_individual_votes siv JOIN saeima_votes sv ON sv.id = siv.vote_id
        WHERE {where}
        GROUP BY sv.id ORDER BY sv.vote_date DESC, sv.vote_time DESC, sv.id DESC LIMIT {VOTES_SHOWN}
    """, labels).fetchall()
    votes = []
    for r in rows:
        v = dict(r)
        v["title"] = _vote_title(v["summary"])
        v["decision"] = _vote_decision(v["motif"], v["result"])
        v["cells"] = [v["par"], v["pret"], v["atturas"], v["nebalsoja"]]
        v["top"] = max(v["cells"])
        votes.append(v)
    return votes, total


def _fetch_party_detail(
    db: sqlite3.Connection, party: dict, knab_summary: dict[str, Any] | None = None,
    people: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Fetch full detail for one party: members, claims, votes, tensions, KNAB."""
    name = party["name"]
    short = party["short_name"]
    if people is None:
        people = _fetch_people(db)
    members = [p for p in people if p.get("party") in (name, short)]

    claims = [dict(r, slug=_slugify(r["politician_name"])) for r in db.execute(f"""
        SELECT c.*, tp.name AS politician_name
        FROM claims c
        JOIN tracked_politicians tp ON c.opponent_id = tp.id
        WHERE (tp.party = ? OR tp.party = ?) AND tp.relationship_type NOT IN ('inactive', 'commentator')
          AND c.claim_type = 'position'
        ORDER BY c.stated_at DESC, c.id DESC LIMIT {POSITIONS_SHOWN}
    """, (name, short)).fetchall()]
    claims.sort(key=lambda c: _date_sort_key(c.get("stated_at") or ""), reverse=True)

    # Party election-program promises (claim_type='program_promise'), attributed
    # to the party via party_id. These are deliberately EXCLUDED from every
    # position feed above (and site-wide) by the `claim_type = 'position'`
    # filter, so they surface only in the party's "Programma" section. Grouped
    # by topic, highest-salience first within each topic.
    program_rows = db.execute("""
        SELECT c.topic, c.stance, c.source_url
        FROM claims c
        WHERE c.party_id = ? AND c.claim_type = 'program_promise'
        ORDER BY c.topic, c.salience DESC
    """, (party["id"],)).fetchall()
    _program_topics: dict[str, list[dict]] = {}
    for r in program_rows:
        _program_topics.setdefault(r["topic"], []).append(dict(r))
    sources = {r["source_url"] for r in program_rows}

    votes, votes_total = _fetch_faction_votes(db, short)

    said = tension_days(db)
    tension_rows = db.execute("""
        SELECT pt.*,
               s.name AS source_name, s.party AS source_party,
               t.name AS target_name, t.party AS target_party
        FROM political_tensions pt
        JOIN tracked_politicians s ON pt.source_pid = s.id
        JOIN tracked_politicians t ON pt.target_pid = t.id
        WHERE (s.party IN (?, ?) OR t.party IN (?, ?))
          AND s.relationship_type NOT IN ('inactive', 'commentator')
          AND t.relationship_type NOT IN ('inactive', 'commentator')
    """, (name, short, name, short)).fetchall()
    newest = sorted(tension_rows, key=lambda r: (said[r["id"]], r["id"]), reverse=True)
    tensions = [
        dict(r,
             day=said[r["id"]],
             type_label=TENSION_TYPE_LV.get(r["tension_type"], r["tension_type"]),
             badge=TENSION_BADGE.get(r["tension_type"], "badge-muted"),
             source_slug=_slugify(r["source_name"]), target_slug=_slugify(r["target_name"]),
             source_short=lookup_party_short_name(r["source_party"], db),
             target_short=lookup_party_short_name(r["target_party"], db))
        for r in newest[:TENSIONS_SHOWN]
    ]

    return {
        "members": members,
        "member_groups": _member_groups(members),
        # Filtru saitēm: partija tā, kā tā stāv politiķu rindās («MMN», ne pilnais nosaukums).
        "party_filter": Counter(m["party"] for m in members).most_common(1)[0][0] if members else name,
        "claims": claims,
        "claims_count": sum(m["claims_count"] for m in members),
        "contradictions_count": sum(m["contradictions_count"] for m in members),
        "program_by_topic": [{"topic": t, "promises": items} for t, items in sorted(_program_topics.items())],
        "program_count": len(program_rows),
        # Viena programma = viens avots: saite vienreiz augšā, ne pie katra solījuma.
        "program_source": next(iter(sources)) if len(sources) == 1 else None,
        "votes": votes,
        "votes_total": votes_total,
        "tensions": tensions,
        "tensions_total": len(tension_rows),
        "knab_summary": knab_summary,
    }


def render_parties(
    env: Environment,
    db: sqlite3.Connection,
    atmina_dir: Path,
    parties: list[dict[str, Any]],
) -> None:
    """Render partijas.html + per-party detail pages.

    Mirrors the inline block previously at ``src/generate.py`` lines
    2186-2207. Self-contained post-F3g.2: takes pre-fetched ``parties``
    list (orchestrator pre-fetches via ``_fetch_parties_page`` once and
    threads it to both this and ``_generate_sitemap``). No return value.
    """
    partijas_dir = atmina_dir / "partijas"
    partijas_dir.mkdir(parents=True, exist_ok=True)
    partijas_metrics = {
        "total": len(parties),
        "coalition": sum(1 for p in parties if p.get("coalition_status") == "coalition"),
        "opposition": sum(1 for p in parties if p.get("coalition_status") == "opposition"),
    }
    election_doc = load_election_results()
    election = _build_election_context(election_doc, parties) if election_doc else None
    # Kartītes pēc 2026. gada vēlēšanu balsīm; nestartējušās — beigās, id secībā.
    cards = sorted(parties, key=lambda p: -(p.get("election_result") or {}).get("votes", -1))
    _render_page(env, "partijas.html.j2", atmina_dir / "partijas.html", {
        "parties": cards,
        "metrics": partijas_metrics,
        "election": election,
    })

    og_tpl = env.get_template("og-section.html.j2")
    og_jobs = []
    knab = party_donations(db)
    people = _fetch_people(db)
    for party in parties:
        detail = _fetch_party_detail(db, party, knab.get(party["name"]), people)
        slug = _party_page_slug(party["short_name"])
        _render_page(env, "partija.html.j2", partijas_dir / f"{slug}.html", {
            "party": party,
            **detail,
        })
        name = party.get("display_name") or party["name"]
        stats = [
            og_render.og_stat(detail["claims_count"], "pozīcija", "pozīcijas"),
            og_render.og_stat(len(detail["members"]), "politiķis", "politiķi"),
        ]
        if detail["program_count"]:
            stats.append(og_render.og_stat(
                detail["program_count"], "programmas solījums", "programmas solījumi"))
        card = og_render.section_card(
            "Partija", name,
            "Partijas politiķu teiktais, balsojumi un programmas solījumi."
            if detail["votes_total"] else "Partijas politiķu teiktais un programmas solījumi."
            if detail["program_count"] else "Partijas politiķu teiktais.",
            stats, f"atmina.lv/partijas/{slug}",
        )
        og_jobs.append((atmina_dir / "assets" / "og" / "partijas" / f"{slug}.png",
                        og_tpl.render(card=card)))
    og_rendered = og_render.render_og_images(og_jobs, atmina_dir)
    print(f"  assets/og/partijas/: rendered {og_rendered}/{len(og_jobs)} party preview PNGs")
