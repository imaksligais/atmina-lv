"""Render the Statistika (CSP statistical data) pages.

Domēns ``statistika``; renderē arī kopā ar ``pozicijas``, jo rādītāju lapās ir
bloks «Ko saka politiķi» (atlase — ``src/csp/positions.py``). Līdz 2026-12-19
lapas bija iesaldētas ``curated/atmina/``.

Outputs:
- ``output/atmina/statistika.html`` — viena tabula, rinda katram no 10
  rādītājiem (``DASHBOARD_ORDER``, grupas pēc ``cfg["group"]``)
- ``output/atmina/statistika/<table_id>.html`` — detail page per CSP
  series with full chart, event annotations, politician positions, raw data table
"""

from __future__ import annotations

import json
import logging
import sqlite3 as _sqlite3
from itertools import groupby
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment

from src.csp import insights, positions
from src.csp.tables import DASHBOARD_ORDER as CSP_ORDER, TABLES as CSP_TABLES
from src.db import today_lv
from src.render._common import PROJECT_ROOT, _render_page

logger = logging.getLogger(__name__)


_CSP_CATEGORY_LABELS = {
    "crisis": "Krīzes", "milestone": "Pagrieziena punkti",
    "policy": "Politika", "elections": "Vēlēšanas", "government": "Valdības",
}
_STEP_MONTHS = {"M": 1, "Q": 3, "A": 12}
_SPARK_YEARS = 10
_SPARK_W, _SPARK_H = 160, 36


def _source_url(cfg: dict) -> str:
    """CSP datubāzes lapa tieši šai tabulai: EMP/DS/DSV/DSV010m →
    …/START__EMP__DS__DSV/DSV010m/."""
    *folders, table = cfg["path"].split("/")
    return f"https://data.stat.gov.lv/pxweb/lv/OSP_PUB/START__{'__'.join(folders)}/{table}/"


def _period_at(index: int, freq: str) -> str:
    """``insights.period_index`` apgrieztā funkcija."""
    year, month = divmod(index, 12)
    if freq == "M":
        return f"{year}M{month + 1:02d}"
    return f"{year}Q{month // 3 + 1}" if freq == "Q" else str(year)


def _sparkline(values: list[tuple[str, float]]) -> dict:
    """Pēdējie 10 gadi kā SVG līnija; x ir laiks, ne kārtas numurs."""
    end = insights.period_index(values[-1][0])
    start = end - _SPARK_YEARS * 12
    pts = [(insights.period_index(p) - start, v) for p, v in values
           if insights.period_index(p) >= start]
    low, high = min(v for _, v in pts), max(v for _, v in pts)
    span = (high - low) or 1
    pad = 4

    def xy(point):
        x = pad + point[0] / (end - start) * (_SPARK_W - 2 * pad)
        y = pad + (high - point[1]) / span * (_SPARK_H - 2 * pad)
        return f"{x:.1f}", f"{y:.1f}"

    last = xy(pts[-1])
    return {"points": " ".join(",".join(xy(p)) for p in pts), "x": last[0], "y": last[1]}


def render_statistika(
    env: Environment,
    atmina_dir: Path,
    claims: list[dict[str, Any]],
    csp_db_path: Path | None = None,
    events_path: Path | None = None,
) -> None:
    """Statistikas pārskats un rādītāju lapas.

    ``claims`` — ``src.render.positions._fetch_claims`` rindas.
    """
    csp_db_path = csp_db_path or PROJECT_ROOT / "data" / "csp.db"
    events_path = events_path or PROJECT_ROOT / "data" / "events.yaml"
    stat_dir = atmina_dir / "statistika"
    stat_dir.mkdir(parents=True, exist_ok=True)

    # mode=ro: trūkstošs fails ir kļūda, nevis jauna tukša datubāze bez lapām.
    csp_conn = _sqlite3.connect(f"{Path(csp_db_path).resolve().as_uri()}?mode=ro", uri=True)

    # Load events
    events = []
    ep = Path(events_path)
    if ep.exists():
        events = yaml.safe_load(ep.read_text(encoding="utf-8")).get("events", [])

    # ── Helper functions (local) ──

    def _series(table_id: str, breakdown: str) -> list[tuple[str, float]]:
        rows = csp_conn.execute(
            "SELECT period, value FROM csp_data WHERE table_id=? AND geo='LV' "
            "AND breakdown=? AND value IS NOT NULL ORDER BY period",
            (table_id, breakdown),
        ).fetchall()
        return [(r[0], r[1]) for r in rows]

    def _shown_series(table_id: str, cfg: dict) -> list[tuple[str, float]]:
        values = _series(table_id, cfg["breakdown"])
        return insights.yoy_pct(values) if cfg.get("derive") == "yoy_pct" else values

    def _event_applies(event, table_id):
        tables = event.get("tables", "all")
        return tables in ("all", None) or table_id in tables

    def _build_events(table_id: str, freq: str, values: list[tuple[str, float]]) -> list[dict]:
        """Notikumi sērijas laikā. Punkta augstums — pēdējā zināmā vērtība:
        iedzīvotāju skaits līdz 2011. gadam ir tikai par ceturkšņiem, un
        notikumi starp tiem agrāk pazuda bez pēdām."""
        step = _STEP_MONTHS[freq]
        known = [(insights.period_index(p), v) for p, v in values]
        out = []
        for evt in sorted(events, key=lambda e: e["date"]):
            if not _event_applies(evt, table_id):
                continue
            index = int(evt["date"][:4]) * 12 + int(evt["date"][5:7]) - 1
            index -= index % step
            if not known[0][0] <= index <= known[-1][0]:
                continue
            out.append({
                "idx": len(out), "text": evt["label"],
                "period": _period_at(index, freq),
                "date_label": insights.period_name(f"{evt['date'][:4]}M{evt['date'][5:7]}"),
                "category": evt.get("category", "milestone"),
                "y": [v for i, v in known if i <= index][-1],
            })
        return out

    indicators = []
    for table_id in CSP_ORDER:
        cfg = CSP_TABLES[table_id]
        values = _shown_series(table_id, cfg)
        if not values:
            logger.warning("Statistika: %s izlaists — nav datu sērijai %r", table_id, cfg["breakdown"])
            continue
        meta_row = csp_conn.execute(
            "SELECT csp_updated FROM csp_metadata WHERE table_id=?", (table_id,)
        ).fetchone()
        aside = insights.aside_breakdown(table_id)
        change = insights.compare(values, cfg)
        indicators.append({
            "table_id": table_id, "label": cfg["label"], "group": cfg["group"],
            "note": cfg["note"], "values": values,
            "period": insights.period_name(values[-1][0]),
            "value": cfg["format_value"](values[-1][1]),
            "change": change["text"] if change else "—",
            "sentence": insights.sentence(
                table_id, values, cfg, dict(_series(table_id, aside)) if aside else None),
            "spark": _sparkline(values),
            "updated": ((meta_row and meta_row[0]) or "")[:10],
            "source_url": _source_url(cfg),
        })

    # ── Overview ──

    _render_page(env, "statistika.html.j2", atmina_dir / "statistika.html", {
        "groups": [(name, list(rows)) for name, rows in groupby(indicators, key=lambda r: r["group"])],
        "total": len(indicators),
        "last_updated": max((r["updated"] for r in indicators), default=""),
        "spark_w": _SPARK_W, "spark_h": _SPARK_H, "spark_years": _SPARK_YEARS,
    })
    logger.info("Generated statistika overview with %d indicators", len(indicators))

    # ── Detail pages ──

    today, verdicts, unreviewed = today_lv(), positions.load_verdicts(), 0
    for ind in indicators:
        table_id, values = ind["table_id"], ind["values"]
        cfg = CSP_TABLES[table_id]
        scale, step = cfg.get("scale", 1), _STEP_MONTHS[cfg["freq"]]

        # Vienmērīga laika ass: trūkstošs periods = null, nevis izlaista vieta.
        by_index = {insights.period_index(p): v for p, v in values}
        first, last = min(by_index), max(by_index)
        axis = [(_period_at(i, cfg["freq"]), by_index.get(i)) for i in range(first, last + 1, step)]

        years = (last - first) // 12
        # Gada datiem 5 gadi ir pieci punkti — tos nepiedāvā.
        ranges = [n for n in ((10,) if cfg["freq"] == "A" else (5, 10)) if n < years]

        evts = _build_events(table_id, cfg["freq"], values)
        categories = []
        for cat, label in _CSP_CATEGORY_LABELS.items():
            n = sum(1 for e in evts if e["category"] == cat)
            if n:
                categories.append({"id": cat, "label": label, "count": n})
        categories.sort(key=lambda c: -c["count"])

        # Datu bloks CSP-drošam ārējam skriptam (stv1.js).
        detail_json = json.dumps({
            "label": cfg["label"],
            "periods": [p for p, _ in axis],
            "names": [insights.period_name(p) for p, _ in axis],
            "values": [None if v is None else round(v * scale, 2) for _, v in axis],
            "texts": [None if v is None else cfg["format_value"](v) for _, v in axis],
            "per_year": 12 // step,
            "events": [{"period": e["period"], "text": e["text"], "category": e["category"],
                        "y": round(e["y"] * scale, 2)} for e in evts],
        }, ensure_ascii=False)

        shown, pending = positions.select(claims, table_id, today, verdicts)
        unreviewed += len(pending)

        _render_page(env, "statistika-detail.html.j2", stat_dir / f"{table_id}.html", {
            "ind": ind, "detail_json": detail_json,
            "ranges": ranges, "default_range": 10 if 10 in ranges else 0,
            "events_list": evts, "event_categories": categories,
            "politician_positions": shown,
            "data_rows": [{"period": insights.period_name(p), "formatted": cfg["format_value"](v)}
                          for p, v in reversed(values)],
        })
        logger.info("Generated statistika detail: %s (%d events)", table_id, len(evts))

    if unreviewed:
        logger.warning("Statistika: nepārskatītās pozīcijas (lapās to nav): %d — "
                       "scripts/statistika_pozicijas.py", unreviewed)
    csp_conn.close()
    logger.info("Statistika generation complete → %s", stat_dir)
