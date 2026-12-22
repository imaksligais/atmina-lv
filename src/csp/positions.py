"""Pozīcijas statistikas rādītāju lapām (bloks «Ko saka politiķi»).

Vārdu likums (``PATTERNS``) tikai ATROD kandidātus. Lapā nonāk vienīgi tie, kas
pārskatīti un ierakstīti ``data/statistika_pozicijas.yaml`` ar ``rada: true``:
no 43 pozīcijām, ko vārdu likums rādītu viens pats, par rādītāju skaidri bija
19 (2026-12-19). Nepārskatīts = nerāda. Stance heša maiņa atver pozīciju
pārskatīšanai no jauna.

Kritērijs (vienāds visām partijām; noraidīto pieraksta ar iemeslu):
pozīcijas galvenā tēma ir šis rādītājs Latvijā — tā līmenis, izmaiņas, cēlonis,
sekas vai mērķis, arī politika, ko pamato ar ietekmi uz rādītāju —, un
politiķis runā politiķa, nevis cita amata vārdā.
Nav par rādītāju: cita valsts, rādītājs kā mērvienība vai fons citai tēmai.
Ass tonis nav noraidīšanas iemesls; partiju līdzsvaru ar roku neveido.

Pārskatīšana: ``scripts/statistika_pozicijas.py``.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

VERDICTS_PATH = Path(__file__).resolve().parents[2] / "data" / "statistika_pozicijas.yaml"

MAX_SHOWN = 5
MIN_SHOWN = 3
MAX_AGE_DAYS = 365

PATTERNS: dict[str, str] = {
    "PCI021m": r"\b(stag)?inflācij|patēriņa cen|cenu līmen",
    "DSV010m": r"vidēj\w* (bruto |neto |mēneša |darba |tautsaimniecības )*(alg|samaks|atalgoj)"
               r"|\balgu (kāpum|pieaugum|līmen|statistik)",
    "NVA011m": r"\bbezdarb(s|a|u|am|ā|nie\w+)\b",
    "NNI030": r"\bdžini\b|nevienlīdzīb",
    "ISP010c": r"\b(IKP|kopprodukt\w*) (pieaug|izaug|kāpum|krit)"
               r"|\b(ekonomi(kas|sk\w+)|tautsaimniecības) (izaugsm|pieaugum|lejupslīd|stagnāc)"
               r"[^.;]{0,60}(\d|procent|temp|prognoz)"
               r"|\bekonomika (ne)?(aug|stagn)|\brecesij",
    "IKP010": r"\b(IKP|kopprodukt\w*) uz (vienu )?iedzīvotāj",
    "VFV050": r"\bvalsts (ārēj\w+ )?parād|\bārēj\w+ parād|parādu spirāl",
    "KRE020m": r"\bkonfidenc(e|es|i|ē)\b|rūpni(ecības|eku) (noskaņ|uzticīb)",
    "IRS010m": r"\biedzīvotāju (skait|samazin|sarukum)|\bmirst \S+ (vairāk|nekā)|\bizmir(st|šan)|\bdepopul",
    "IBE010": r"\b(re|r)?emigrāc|\baizbraukuš|\baizbraukšan|\bmigrācijas (saldo|bilanc)"
              r"|\btautieš|latviešus atpakaļ",
}


def stance_hash(stance: str) -> str:
    return hashlib.sha1(stance.strip().encode("utf-8")).hexdigest()[:8]


def load_verdicts(path: Path | None = None) -> dict[str, dict[int, dict[str, Any]]]:
    raw = yaml.safe_load((path or VERDICTS_PATH).read_text(encoding="utf-8")) or {}
    return {table: dict(rows or {}) for table, rows in raw.items()}


def candidates(claims: list[dict[str, Any]], table_id: str, today: date) -> list[dict[str, Any]]:
    """Politiķu pozīcijas pēdējā gada laikā, kuru tekstā rādītājs ir nosaukts.

    ``claims`` — rindas no ``src.render.positions._fetch_claims`` (tikai
    ``claim_type='position'``, bez neaktīvajiem), jaunākās pirmās.
    """
    rx = re.compile(PATTERNS[table_id], re.IGNORECASE)
    oldest = (today - timedelta(days=MAX_AGE_DAYS)).isoformat()
    return [
        c for c in claims
        if c["relationship_type"] == "tracked"
        and c.get("speaker_id") in (None, c["opponent_id"])
        and c.get("review_status") != "needs_review"
        and c.get("source_url")
        and oldest <= c["date_iso"] <= today.isoformat()
        and rx.search(c["stance"])
    ]


def select(
    claims: list[dict[str, Any]], table_id: str, today: date,
    verdicts: dict[str, dict[int, dict[str, Any]]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(rādāmās, nepārskatītās). Rādāmās: jaunākā no katra politiķa, līdz
    ``MAX_SHOWN``; mazāk par ``MIN_SHOWN`` → tukšs saraksts, bloka nav."""
    decided = verdicts.get(table_id, {})
    shown: dict[int, dict[str, Any]] = {}
    pending = []
    for c in sorted(candidates(claims, table_id, today),
                    key=lambda c: (c["date_iso"], c["id"]), reverse=True):
        verdict = decided.get(c["id"])
        if not verdict or verdict["hash"] != stance_hash(c["stance"]):
            pending.append(c)
        elif verdict["rada"]:
            shown.setdefault(c["opponent_id"], c)
    top = list(shown.values())[:MAX_SHOWN]
    return (top if len(top) >= MIN_SHOWN else []), pending
