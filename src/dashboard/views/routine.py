"""Routine panel view helper — thin wrapper over `check_routine()`.

The wrapper augments each step with LV-language `label` + status `icon`
so the partial template stays declarative. Morning-window awareness
itself lives in `src.routine.check_routine` (single source of truth);
this module only wires display-side concerns.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from src.briefs import current_routine_day
from src.db import now_lv_dt
from src.routine import check_routine

_STATUS_ICONS = {
    "done": "✓",
    # 'n/a' — the step had nothing to do. Complete, but not the same claim as
    # 'done', and it must not render as ✓: on a day the ingest fails, every
    # downstream step has nothing to do (src/routine.py::check_routine).
    "n/a": "○",
    "partial": "◐",
    "missing": "✗",
    "stale": "◐",
    "waiting": "⏳",
}

_STEP_LABELS = {
    "ingest": "Ielāde",
    "analysis": "Pozīciju analīze",
    "backlog": "Veci neizskatīti pāri",
    "transcripts": "Saeimas stenogrammas",
    "stance": "Pozīciju neatkarīgā pārbaude",
    "contradictions": "Pretrunu pārbaude",
    "devils_advocate": "Devils-advocate",
    "tensions": "Spriedzes",
    "tendences": "Konteksta piezīmes",
    "daily_brief": "Dienas pārskats",
    "featured_image": "Pārskata attēls",
    "wiki_sync": "Wiki sync",
    "generate": "Statiskā vietne",
    "deploy": "Vietnes publicēšana",
    "quality": "Korektūra un testi",
    "approval": "Publicēšanas atļauja",
}


def _default_now() -> datetime:
    """Module-level seam so tests can monkeypatch the wall clock."""
    return now_lv_dt()


def get_routine_context(
    date: str | None = None,
    db_path: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return routine status augmented with display metadata.

    Args:
        date: ISO date. Defaults to the LV routine day (05:00 boundary).
        db_path: Optional override for tests.
        now: Optional LV-time datetime override for morning-window logic.

    Returns:
        dict with keys: date, all_complete, steps. Each step has the
        original status/details plus `label` (LV) and `icon` (glyph).
    """
    if now is None:
        now = _default_now()
    if date is None:
        date = current_routine_day(now)

    result = check_routine(date, db_path=db_path, now=now)

    for key, step in result["steps"].items():
        step["label"] = _STEP_LABELS.get(key, key)
        step["icon"] = _STATUS_ICONS.get(step["status"], "?")

    return result
