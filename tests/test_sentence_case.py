"""Etiķetes teikuma reģistrā: nevienā publiskās vietnes avotā nav `text-transform: uppercase`
un etiķetēm nav platas burtu atstarpes.

Kļūme, ko ķer: LIELIE BURTI ar platām atstarpēm virs virsrakstiem un pogās ir AI
šablona zīme (dizaina likums §5.1; operators 2026-11-25). Līdz 2026-11-28 tādi
bija 95 likumi `assets/style.css` + inline stili veidnēs un iesaldētajās lapās
(būves kokā 276 faili). Saīsinājumi (JV, NA, PRO) paliek lielajiem burtiem pašā
tekstā — CSS tos nemaina.
"""
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_UPPER = re.compile(r"text-transform\s*:\s*uppercase", re.IGNORECASE)
_SOURCES = ("assets/*.css", "assets/*.js", "templates/**/*.j2", "curated/atmina/**/*.html",
            "src/render/**/*.py")
# Plata atstarpe: ≥0,05em vai ≥0,5px. Izņēmumi — ne etiķetes: iniciāļi avatāra
# vietā, īsvārda čips (MMN, NA), kalendāra mēneša lodziņš.
_WIDE = re.compile(r"([^{}]*)\{[^{}]*letter-spacing\s*:\s*(0?\.\d+|\d+(?:\.\d+)?)(em|px)", re.IGNORECASE)
_WIDE_OK = ("avatar-ph", "avatar-placeholder", ".syn-chip", ".daily-date-month")


def test_no_uppercase_text_transform_in_public_sources():
    files = [p for g in _SOURCES for p in _ROOT.glob(g)]
    assert len(files) > 50, f"saucējs {len(files)} — glob neatrod avotus"
    hits = [str(p.relative_to(_ROOT)) for p in files
            if _UPPER.search(p.read_text(encoding="utf-8", errors="replace"))]
    assert not hits, f"{len(hits)} faili ar text-transform: uppercase, piem. {hits[:5]}"


def test_no_wide_letter_spacing_in_stylesheet():
    css = (_ROOT / "assets" / "style.css").read_text(encoding="utf-8")
    rules = list(_WIDE.finditer(css))
    assert rules, "saucējs 0 — regex neatrod nevienu letter-spacing"
    wide = []
    for m in rules:
        sel, val, unit = m.group(1).strip().splitlines()[-1].strip(), float(m.group(2)), m.group(3)
        if (unit == "em" and val >= 0.05) or (unit == "px" and val >= 0.5):
            if not any(ok in sel for ok in _WIDE_OK):
                wide.append(f"{sel} {val}{unit}")
    assert not wide, f"{len(wide)} etiķetes ar platu burtu atstarpi: {wide[:5]}"
