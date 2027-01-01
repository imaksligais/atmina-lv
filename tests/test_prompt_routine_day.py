"""Promptu SQL nedrīkst filtrēt rutīnas kolonnas pēc KALENDĀRA dienas.

Rutīna beidzas pēc pusnakts; `date(created_at) = ?` / `date(detected_at) = ?`
izmet 00:00–05:00 rindas (2026-09-25: 46/349 konteksta piezīmes, 41/366
spriedzes, 3/35 pretrunas). Fiksēta `+N hours` nobīde salūzt 2026-10-25.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_TEXT_SUFFIXES = {".md", ".js", ".json", ".py", ".txt"}
PROMPTS = sorted({
    *ROOT.glob(".claude/agents/*.md"),
    *ROOT.glob(".claude/commands/*.md"),
    *ROOT.glob(".claude/skills/**/*.md"),
    *ROOT.glob(".claude/references/**/*.md"),
    *(p for p in ROOT.glob(".claude/workflows/**/*")
      if p.is_file() and p.suffix in _TEXT_SUFFIXES),
    # @quality-reviewer SQL, līdz 2026-12-21 prompta koda blokos.
    ROOT / "scripts" / "quality_checks.py",
})
# Jebkurš salīdzinājums ar kalendāra dienu — arī `>=`, `<`, `IN (…)` — ir tā pati
# kļūme: robeža stāv pusnaktī, nevis 05:00.
_COL = r"(?:\w+\.)?(?:created_at|detected_at)\b"
CAL_DAY = re.compile(
    rf"(?:date\(\s*{_COL}[^)]*\)"
    rf"|strftime\(\s*['\"]%Y-%m-%d['\"]\s*,\s*{_COL}[^)]*\)"
    rf"|substr(?:ing)?\(\s*{_COL}\s*,\s*1\s*,\s*10\s*\))"
    r"\s*(<=|>=|=|<|>|BETWEEN\b|IN\b)",
    re.I)
FIXED_OFFSET = re.compile(r"date(?:time)?\('now'\s*,\s*'[+-]\d+ hours?'\)", re.I)


def test_prompts_are_scanned():
    assert len(PROMPTS) >= 10, f"atrasti tikai {len(PROMPTS)} prompti — salūzis glob"


@pytest.mark.parametrize(("sql", "caught"), [
    ("WHERE date(created_at) = ?", True),
    ("WHERE strftime('%Y-%m-%d', c.created_at) = ?", True),
    ("WHERE strftime('%Y-%m-%d', detected_at, 'localtime') >= ?", True),
    ("WHERE substr(created_at,1,10) = ?", True),
    ("WHERE substr(k.detected_at, 1, 10) IN (?, ?)", True),
    ("SELECT substr(created_at, 1, 10) AS diena", False),
    ("WHERE strftime('%Y-%m', created_at) = ?", False),
    ("WHERE substr(stated_at, 1, 10) = ?", False),
])
def test_calendar_day_forms(sql, caught):
    assert bool(CAL_DAY.search(sql)) is caught


def test_no_calendar_day_filter_on_routine_columns():
    hits = [f"{p.relative_to(ROOT)}:{i}: {line.strip()}"
            for p in PROMPTS
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if CAL_DAY.search(line) or FIXED_OFFSET.search(line)]
    assert not hits, "kalendāra dienas filtri promptos:\n" + "\n".join(hits)
