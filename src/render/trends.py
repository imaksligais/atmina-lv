"""Cilne «Tendences» (analizes.html): kas mainījies, kurš izteicies, kas jauns tēmās.

Salīdzina divus pilnus 14 dienu periodus pēc Rīgas kalendāra; šodiena vēl nav
pilna, tāpēc pēdējā diena ir vakardiena. Tēmas mērs ir tās DAĻA no visām
pozīcijām, jo kopējais skaits svārstās līdz ar ielādi. Saeimas sēžu
stenogrammas neskaita nevienā periodā: viena sēde dod desmitiem pozīciju, un
citādi izmaiņa rādītu sēžu grafiku, ne sarunu maiņu.
"""
from __future__ import annotations

import re
import sqlite3
import sys
from datetime import date, timedelta
from typing import Any

from src.render._common import PUBLIC_OPPONENT_WHERE, _clean_context_note, _slugify
from src.vestnesis import transcript_doc_sql

PERIOD_DAYS = 14
MIN_POSITIONS = 40   # abos periodos kopā; redakcionāls slieksnis, lapā nosaukts
MIN_CHANGE = 2.0     # procentpunkti; tāpat
SPEAKERS = 15
SPEAKERS_SHOWN = 8

_MONTHS = ("janvāris februāris marts aprīlis maijs jūnijs jūlijs augusts "
           "septembris oktobris novembris decembris").split()


def _span(first: date, last: date) -> str:
    """«13.–26. decembris», «29. novembris–12. decembris»."""
    end = f"{last.day}. {_MONTHS[last.month - 1]}"
    if first.month == last.month:
        return f"{first.day}.–{end}"
    return f"{first.day}. {_MONTHS[first.month - 1]}–{end}"


def fetch_trends(db: sqlite3.Connection, today: date) -> dict[str, Any]:
    end = today - timedelta(days=1)
    start = end - timedelta(days=PERIOD_DAYS - 1)
    before_end = start - timedelta(days=1)
    before_start = before_end - timedelta(days=PERIOD_DAYS - 1)
    base = f"""FROM claims c WHERE c.claim_type = 'position' AND c.{PUBLIC_OPPONENT_WHERE}
        AND DATE(c.stated_at) BETWEEN ? AND ?
        AND NOT EXISTS (SELECT 1 FROM documents d WHERE d.id = c.document_id AND {transcript_doc_sql('d')})"""
    counts: list[dict[str, tuple[int, int]]] = []
    totals: list[int] = []
    for a, b in ((before_start, before_end), (start, end)):
        rows = db.execute(
            f"SELECT c.topic, COUNT(*), COUNT(DISTINCT c.opponent_id) {base} GROUP BY c.topic",
            (a.isoformat(), b.isoformat())).fetchall()
        totals.append(sum(r[1] for r in rows))
        counts.append({r[0]: (r[1], r[2]) for r in rows if r[0]})

    changed = []
    for topic in sorted({*counts[0], *counts[1]}) if all(totals) else []:
        (n0, s0), (n1, s1) = (c.get(topic, (0, 0)) for c in counts)
        share = [100 * n0 / totals[0], 100 * n1 / totals[1]]
        delta = share[1] - share[0]
        if n0 + n1 >= MIN_POSITIONS and abs(delta) >= MIN_CHANGE:
            changed.append({"topic": topic, "slug": _slugify(topic), "delta": delta,
                            "share": share, "count": [n0, n1], "speakers": [s0, s1]})
    widest = max((max(r["share"]) for r in changed), default=1)
    for r in changed:
        r["width"] = [round(100 * s / widest, 1) for s in r["share"]]

    people = [dict(zip(("name", "party", "role", "count"), r, strict=True)) for r in db.execute(
        f"""SELECT tp.name, tp.party, tp.role, s.n FROM
            (SELECT c.opponent_id AS oid, COUNT(*) AS n {base} GROUP BY c.opponent_id) s
            JOIN tracked_politicians tp ON tp.id = s.oid ORDER BY s.n DESC, tp.name LIMIT {SPEAKERS}""",
        (start.isoformat(), end.isoformat()))]
    for p in people:
        p["slug"] = _slugify(p["name"])
        p["width"] = round(100 * p["count"] / people[0]["count"], 1)
        party = p["party"] or ""
        p["who"] = party if party and party != "Bezpartejisks" else (p["role"] or party)

    return {
        "now": _span(start, end), "before": _span(before_start, before_end), "totals": totals,
        "up": sorted((r for r in changed if r["delta"] > 0), key=lambda r: -r["delta"]),
        "down": sorted((r for r in changed if r["delta"] < 0), key=lambda r: r["delta"]),
        "people": people[:SPEAKERS_SHOWN], "people_more": people[SPEAKERS_SHOWN:],
        "min_positions": MIN_POSITIONS, "min_change": int(MIN_CHANGE),
    }


# «Tendence (2026-12-26, virsraksts): teksts» — tā piezīmes raksta rutīna.
_NOTE_HEAD = re.compile(r"\s*Tendence \(\d{4}-\d{2}-\d{2}, (.+?)\):\s*(.*)\Z", re.S)


def note_parts(note_id: int, content: str) -> tuple[str | None, str]:
    """(virsraksts, pārējais teksts). Citāda forma → (None, viss teksts) + stderr."""
    m = _NOTE_HEAD.match(content)
    if not m:
        print(f"[tendences] piezīme {note_id}: nav «Tendence (datums, virsraksts):» — rāda visu tekstu",
              file=sys.stderr)
        return None, content
    return m[1][0].upper() + m[1][1:], m[2]


def group_notes(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Piezīmes pa tēmām; tēmu secību nosaka jaunākā piezīme."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for n in notes:
        title, body = note_parts(n["id"], n["content"] or "")
        groups.setdefault(n["topic"] or "Citas tēmas", []).append(
            {"title": title, "created_at": n["created_at"], "body_html": _clean_context_note(body)})
    return [{"topic": t, "notes": g} for t, g in groups.items()]
