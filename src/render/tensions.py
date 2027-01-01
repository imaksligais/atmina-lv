"""Render spriedzes.html — political tensions index page.

Pass-through pattern: ``tensions`` is pre-fetched once in
``generate_public_site`` and reused by ``render_links`` (saites.html).
Self-contained data fetcher ``_fetch_tensions`` lives here so the F3g
orchestrator-lift can keep one canonical location.

Sub-page boundary: imports only from ``src.render._common`` and stdlib.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from itertools import groupby
from pathlib import Path
from typing import Any

from src.render._common import (
    TENSION_TYPE_LV,
    _domain_from_url,
    _render_page,
    _slugify,
    lookup_party_short_name,
    tension_days,
)
from src.render._common.dates import LV_MONTHS

# Tabulas asis: lielākās partijas, tad šīs trīs (saīsinājums, nosaukums).
_AXIS_PARTIES = 7
_NO_PARTY = "Partija nav norādīta"
_INDEPENDENT = ("Bezp.", "Bezpartejiski")
_UNKNOWN = ("Nav", _NO_PARTY)
_OTHER = ("Citas", "Citas partijas")
# Šūnas krāsas pakāpe l1–l5 (style.css .spv-matrix): no cik ierakstiem tā sākas.
_LEVELS = (1, 5, 10, 20, 40)


def _fetch_tensions(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch political tensions between politicians."""
    rows = db.execute("""
        SELECT t.id, t.source_pid, t.target_pid, t.topic, t.description, t.tension_type,
               t.source_url, t.target_url, t.created_at,
               -- created_at is UTC (schema.sql); the page shows the LV day.
               date(t.created_at, 'localtime') AS lv_date,
               s.name AS source_name, s.party AS source_party,
               s.relationship_type AS source_rel,
               tgt.name AS target_name, tgt.party AS target_party,
               tgt.relationship_type AS target_rel
        FROM political_tensions t
        JOIN tracked_politicians s ON t.source_pid = s.id
        JOIN tracked_politicians tgt ON t.target_pid = tgt.id
        WHERE s.relationship_type NOT IN ('inactive', 'commentator')
          AND tgt.relationship_type NOT IN ('inactive', 'commentator')
        ORDER BY t.created_at DESC
    """).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["source_slug"] = _slugify(d["source_name"])
        d["target_slug"] = _slugify(d["target_name"])
        d["type_lv"] = TENSION_TYPE_LV.get(d["tension_type"], d["tension_type"])
        # pop, don't keep: this same dict list is serialized verbatim into
        # data/saites-graph.json (src/render/links.py), where a stray key
        # changes the sidecar bytes. The LV day is a display concern only.
        d["date"] = d.pop("lv_date") or (d["created_at"] or "")[:10]
        result.append(d)
    return result


def _party_matrix(cards: list[dict[str, Any]], names: dict[str, str]) -> dict[str, Any]:
    """Partija × partija: visi ieraksti, kas nav atbalsts. Katrs trāpa tieši vienā šūnā.

    Saskaitītajām kartītēm pieliek ``cell`` («AS>JV») — pēc tā spv1.js atver šūnas ierakstus.
    """
    counted = [c for c in cards if c["tension_type"] != "atbalsts"]
    size = Counter(c[side] for c in counted for side in ("source_short", "target_short"))
    fixed = (_INDEPENDENT[0], _UNKNOWN[0], _OTHER[0])
    # Vienāds skaits → pēc saīsinājuma, lai secība nemainās no renderes uz renderi.
    ranked = sorted((p for p in size if p not in fixed), key=lambda p: (-size[p], p))
    axis = [*ranked[:_AXIS_PARTIES], *fixed]
    table: Counter[tuple[str, str]] = Counter()
    for c in counted:
        pair = tuple(p if p in axis else _OTHER[0] for p in (c["source_short"], c["target_short"]))
        table[pair] += 1
        c["cell"] = ">".join(pair)
    return {
        "rows": [{"short": a, "name": names[a], "sum": sum(table[a, b] for b in axis),
                  "cells": [{"short": b, "name": names[b], "n": table[a, b],
                             "level": sum(table[a, b] >= x for x in _LEVELS)} for b in axis]}
                 for a in axis],
        "cols": [{"short": b, "name": names[b], "sum": sum(table[a, b] for a in axis)} for b in axis],
        "counted": len(counted),
        "small": sorted(names[p] for p in ranked[_AXIS_PARTIES:]),
    }


def _month_groups(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mēnesis → diena → ieraksti; ``cards`` jau kārtoti no jaunākā."""
    months = []
    for month, group in groupby(cards, key=lambda c: c["date"][:7]):
        days = [(day, list(items)) for day, items in groupby(group, key=lambda c: c["date"])]
        months.append({
            "label": f"{month[:4]}. gada {LV_MONTHS[int(month[5:]) - 1]}" if month else "Bez datuma",
            "n": sum(len(items) for _, items in days),
            "days": days,
        })
    return months


def render_tensions(
    env, db: sqlite3.Connection, atmina_dir: Path, tensions: list[dict[str, Any]]
) -> None:
    """Emit ``atmina_dir/spriedzes.html``."""
    names = dict([_INDEPENDENT, _UNKNOWN, _OTHER])

    def _short(party: str | None) -> str:
        if not party:
            return _UNKNOWN[0]
        if party == "Bezpartejisks":
            return _INDEPENDENT[0]
        short = lookup_party_short_name(party, db) or party
        names[short] = party
        return short

    # ``t["date"]`` ir diena, kad MĒS ierakstījām (tā to rāda saites.html);
    # šajā lapā lasītājam vajag dienu, kad tas teikts — kā politiķa profilā.
    said = tension_days(db)
    # Display copies: the shared dicts are serialized verbatim into
    # data/saites-graph.json (see the note in _fetch_tensions), so page-only
    # keys go on a copy.
    cards = [
        dict(
            t,
            date=said[t["id"]],
            type_label=t["type_lv"],
            source_short=_short(t.get("source_party")),
            target_short=_short(t.get("target_party")),
            source_domain=_domain_from_url(t.get("source_url")),
        )
        for t in sorted(tensions, key=lambda t: (said[t["id"]], t["id"]), reverse=True)
    ]
    sides = [t.get(side) for t in tensions for side in ("source_party", "target_party")]
    _render_page(env, "spriedzes.html.j2", atmina_dir / "spriedzes.html", {
        "tensions": cards,
        "months": _month_groups(cards),
        **_party_matrix(cards, names),
        "no_party": _NO_PARTY,
        "type_labels": TENSION_TYPE_LV,
        "parties": sorted({p for p in sides if p}) + ([_NO_PARTY] if not all(sides) else []),
        "tension_types": sorted({t["tension_type"] for t in tensions if t.get("tension_type")}),
        "persons": sorted({t[side] for t in tensions for side in ("source_name", "target_name")}),
    })
