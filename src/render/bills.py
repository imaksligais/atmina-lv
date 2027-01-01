"""Render Saeimas likumprojekti (bill) detail pages.

Phase F3e (refactor-plan-2026-04-29 § Fāze 3) carve-out from
src/generate.py. Imports flow strictly from ``src.render._common`` and
``src.saeima`` (leaf) — no peer-module dependencies on laws/votes.

Outputs:
- ``output/atmina/likumprojekti/<slug>.html`` — per-bill timeline page
  with stages, submitters, amendment authors, vote summary and (when
  ``base_law_slug`` is set) a back-link to the parent law page.

Bill index data (``_fetch_bills``) is also reused by the orchestrator
in ``src/render/_orchestrator.py`` to populate ``env.globals["bill_slugs"]`` for
``_autolink_bills_filter``, and feeds the ``likumprojekti.html`` catalogue
(``render_bills_index``). The function therefore stays importable from this
module rather than being inlined into ``render_bills``.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections import Counter
from datetime import date
from itertools import groupby
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment

from src.db import now_lv
from src.render._common import _bill_slug, _lv_plural, _render_page, _slugify
from src.render._common.dates import LV_MONTHS
from src.render.vietas import lv_sort_key
from src.saeima.bill_sync import SECOND_LOOK
from src.saeima.bills import CONTINUED_AS_SQL, amended_law_name
from src.saeima.convocation import (
    SAEIMA_CONVOCATION, bill_document_url, bill_kind, bill_type_filter_label,
    bill_type_sort_key, unfinished_in_saeima)
from src.saeima.claims import procedure_name
from src.wiki_format import _BILLS_SINCE

logger = logging.getLogger(__name__)


# Cache: wiki_dir → {slug: title}. Keyed so test fixtures with distinct
# tmp_paths never collide with the production cache.
_LAW_TITLES_CACHE: dict[Path, dict[str, str]] = {}



def _public_summary(summary):
    """P3 vēsturiskās ielādes marķieris «Kopsavilkums nav pieejams — historic
    backfill …» nav kopsavilkums — lapā to nerāda (2026-10-09, 20 lapas)."""
    if summary and summary.startswith("Kopsavilkums nav pieejams"):
        return None
    return summary

def _get_law_titles(wiki_dir: Path | None = None) -> dict[str, str]:
    """Lazy cache of slug → title from wiki/laws/. Single read per process per wiki_dir."""
    if wiki_dir is None:
        from src.render import laws as _laws
        wiki_dir = _laws.LAWS_DIR.parent
    if wiki_dir not in _LAW_TITLES_CACHE:
        from src.saeima import load_laws_index
        _LAW_TITLES_CACHE[wiki_dir] = load_laws_index(wiki_dir)
    return _LAW_TITLES_CACHE[wiki_dir]


# Kartītes stadijas teksts. Atslēgas = saeima_bills.current_stage vērtības
# (2026-10-16: SELECT DISTINCT current_stage). Nezināmu vērtību rāda, kā ir.
# tiesneša_amats = iecelšana UN atbrīvošana (src/saeima/bills.py:146-148).
_STAGE_LABELS = {
    "1.lasījums": "1. lasījums",
    "2.lasījums": "2. lasījums",
    "3.lasījums": "3. lasījums",
    "2.lasījums priekšlikums": "2. lasījuma priekšlikums",
    "3.lasījums priekšlikums": "3. lasījuma priekšlikums",
    "otrreizēja caurlūkošana priekšlikums": "otrreizējas caurlūkošanas priekšlikums",
    "tiesneša_amats": "lēmums par tiesneša amatu",
    "paziņojuma_balsojums": "balsojums par pieprasījumu",
    "atbilde": "atbilde uz pieprasījumu",
    "procesuāls": "procedūras balsojums",
    "nezināms": None,
}
_LM_OTHER_RE = re.compile(r"^Lm\d+ cits$")
_MERGED_RE = re.compile(r"^Iekļauts (\d+/Lp\d+)$")


def _timeline_stage_name(stage_name: str | None, motif: str | None) -> str:
    # Procedūras balsojums lapā nedrīkst izskatīties pēc paša lasījuma (1521/Lp14, 2026-11-03).
    if name := procedure_name(motif):
        return name
    if stage_name == "iesniegts":  # balsojums vai lēmums par nodošanu, ne pati iesniegšana
        return "Nodošana komisijām"
    return _stage_label(stage_name) or "balsojums"


def _stage_label(stage: str | None) -> str | None:
    if not stage:
        return None
    if _LM_OTHER_RE.match(stage):
        return "lēmums"
    return _STAGE_LABELS.get(stage, stage)


# Kur likumprojekts ir tagad: atslēga (kvadrāta krāsa), leģendā, rindā.
# Atslēgas līdz «palika» ir tās pašas, kas BUCKETS; pēdējās trīs tur neskaita.
BILL_STATES = [
    ("iesniegts", "Iesniegts", "Iesniegts"),
    ("pec1", "1. lasījums", "Pieņemts 1. lasījumā"),
    ("pec2", "2. lasījums", "Pieņemts 2. lasījumā"),
    ("pienemts", "Likums", "Kļuvis par likumu"),
    ("noraidits", "Noraidīts", "Noraidīts"),
    ("atsaukts", "Atsaukts", "Atsaukts"),
    ("palika", "Nav turpināts", "Nav turpināts"),
    ("ieklauts", "Iekļauts citā", "Iekļauts citā likumprojektā"),
    ("turpinats", "Turpināts citur", "Turpināts ar jaunu numuru"),
    ("nav", "Nav posma datu", "Nav posma datu"),
]
STATE_TEXT = {key: text for key, _, text in BILL_STATES}


# Kvadrāti «Kur likumprojekti ir tagad» — tikai Lp (lēmumiem/paziņojumiem nav
# lasījumu). Grupa = kur likumprojekts ir TAGAD, ne cik posmu tas izgāja:
# dati sākas 2026-04-27, agrākie posmi DB trūkst (67 Lp ar 3. bez 1. las.).
BUCKETS = [
    ("iesniegts", "Iesniegti"),
    ("pec1", "Pieņemti 1. lasījumā"),
    ("pec2", "Pieņemti 2. lasījumā"),
    ("pienemts", "Kļuvuši par likumu"),
    ("noraidits", "Noraidīti"),
    ("atsaukts", "Atsaukti"),
    ("palika", "Nav turpināti"),
    ("nav", "Nav posma datu"),
]


def _stage_bucket(bill_type: str | None, stage: str | None, status: str | None,
                  continued_as: str | None = None) -> str:
    """Tukšs = joslā neskaita: nav Lp vai projekts skaitīts ar citu numuru
    (turpinātais ar jauno, iekļautais ar likumu, kurā tas iekļauts)."""
    if not (bill_type or "").startswith("Lp") or status == "iekļauts":
        return ""
    if status == "pieņemts":       # ietver steidzamos: likums jau 2. lasījumā
        return "pienemts"
    if status == "noraidīts":
        return "noraidits"
    if status == "atsaukts":
        return "atsaukts"
    if status == "nav izskatāms":
        return "palika"
    if unfinished_in_saeima(bill_type, status):
        return "" if continued_as else "palika"
    return {"iesniegts": "iesniegts", "1.lasījums": "pec1",
            "2.lasījums": "pec2", "3.lasījums": "pec2"}.get(stage or "iesniegts", "nav")


def _bill_state(bucket: str, bill_type: str | None, status: str | None, renumbered: bool) -> str:
    """BILL_STATES atslēga; tukšs lēmumiem un pieprasījumiem."""
    if not (bill_type or "").startswith("Lp"):
        return ""
    if status == "iekļauts":
        return "ieklauts"
    if status == "nav izskatāms":
        return "palika"
    return bucket or ("turpinats" if renumbered else "nav")


def _row_status(b: dict[str, Any]) -> str:
    """Rindas stāvoklis sarakstā. Likumprojektam BILL_STATES teksts, lēmumam un
    pieprasījumam iznākums; balsojums par darba kārtību nav lēmums pēc būtības."""
    if b["state"] == "turpinats" and b["continued_as"]:
        return f"Turpināts kā {b['continued_as']}"
    if b["state"]:
        return STATE_TEXT[b["state"]]
    if b["old_saeima"]:
        return f"Palika {b['old_saeima']}. Saeimā"
    status = b["current_status"] or ""
    if b["current_stage"] == "procesuāls":
        agenda = {("Iekļaušana darba kārtībā", "noraidīts"): "Nav iekļauts darba kārtībā",
                  ("Izslēgšana no darba kārtības", "procesā"): "Izņemts no darba kārtības"}
        if text := agenda.get((procedure_name(b["last_motif"]), status)):
            return text
    if (b["bill_type"] or "").startswith("P") and (b["current_stage"], status) == ("iesniegts", "procesā"):
        return "Nodots komisijai"
    return status.capitalize()


def card_status(bill_type: str | None, stage: str | None, status: str | None,
                continued_as: str | None = None) -> str:
    """Kartītes statusa rinda. Lp ar statusu «pieņemts» = «kļuvis par likumu»
    arī steidzamam likumam 2. lasījumā (kā joslā «Kļuvuši par likumu»);
    citādi «posms · statuss». Atsaukts = tikai «atsaukts» (posms arī ir
    «atsaukts»; 2026-10-20)."""
    if (bill_type or "").startswith("Lp") and status == "pieņemts":
        return "kļuvis par likumu"
    if status in ("atsaukts", "nav izskatāms"):
        return status
    if status == "iekļauts":
        return "iekļauts citā likumprojektā"
    old = unfinished_in_saeima(bill_type, status)
    if old and continued_as:
        return f"jauns numurs {continued_as}"
    if old:
        return " · ".join(p for p in (f"palika {old}. Saeimā", _stage_label(stage)) if p)
    return " · ".join(p for p in (_stage_label(stage), status) if p)


def _fetch_bills(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch all bills with denormalized current_stage/status + counts.

    Returns list ordered by last_updated_at DESC (newest first).
    Used both for the /likumprojekti.html grid and as index for detail page generation.
    """
    rows = db.execute(f"""
        SELECT
            b.id, b.document_nr, b.bill_type, b.title, b.summary, b.topic,
            b.current_stage, b.current_status, b.continues_nr, {CONTINUED_AS_SQL},
            b.first_seen_at, b.last_updated_at,
            b.institutional_submitter, b.base_law_slug,
            (SELECT MAX(stage_date) FROM saeima_bill_stages WHERE bill_id=b.id) AS last_day,
            (SELECT v.motif FROM saeima_bill_stages st JOIN saeima_votes v ON v.id = st.vote_id
             WHERE st.bill_id = b.id ORDER BY st.stage_date DESC, st.id DESC LIMIT 1) AS last_motif,
            (SELECT COUNT(*) FROM saeima_bill_politicians WHERE bill_id=b.id AND role='submitter') AS submitter_count,
            (SELECT COUNT(*) FROM saeima_bill_stages WHERE bill_id=b.id) AS stage_count,
            (SELECT COUNT(*) FROM saeima_votes WHERE bill_id=b.id) AS vote_count,
            (SELECT MIN(name) FROM saeima_bill_committees WHERE bill_id=b.id AND role='atbildīgā') AS committee,
            -- Priekšlikumus gaida tikai vēl nenotikušam lasījumam; pagājušu termiņu sarakstā nerāda. Otrreizējai
            -- caurlūkošanai posma vārds ir tas pats jau no nodošanas komisijai (1030/Lp14).
            (SELECT MIN(due) FROM saeima_bill_deadlines WHERE bill_id=b.id
             AND (stage_name IS NOT b.current_stage OR stage_name = 'otrreizēja caurlūkošana')
             AND due >= substr(?, 1, length(due))) AS due,
            -- Tikai nākamā lasījuma termiņš: agrāka lasījuma termiņš par šo posmu neko nesaka.
            EXISTS (SELECT 1 FROM saeima_bill_deadlines WHERE bill_id=b.id AND stage_name =
             CASE b.current_stage WHEN '1.lasījums' THEN '2.lasījums' WHEN '2.lasījums' THEN '3.lasījums'
             WHEN 'otrreizēja caurlūkošana' THEN 'otrreizēja caurlūkošana' END) AS had_due,
            b.referent, b.page_read_at
        FROM saeima_bills b
        ORDER BY b.last_updated_at DESC, b.id DESC
    """, (now_lv()[:16],)).fetchall()
    numbers = {r["document_nr"] for r in rows}
    renumbered = {r["continues_nr"] for r in rows}
    bills = [
        {
            "id": r["id"],
            "document_nr": r["document_nr"],
            "slug": _bill_slug(r["document_nr"]),
            "bill_type": r["bill_type"],
            "title": r["title"],
            "summary": _public_summary(r["summary"]),
            "topic": r["topic"],
            "current_stage": r["current_stage"],
            "stage_label": _stage_label(r["current_stage"]),
            "current_status": r["current_status"],
            "card_status": card_status(r["bill_type"], r["current_stage"], r["current_status"], r["continued_as"]),
            # Neturpināts projekts ar diviem numuriem: skaita veco, ja tas ir sarakstā.
            "bucket": "" if r["current_status"] == "nav izskatāms" and r["continues_nr"] in numbers
            else _stage_bucket(r["bill_type"], r["current_stage"], r["current_status"], r["continued_as"]),
            "old_saeima": unfinished_in_saeima(r["bill_type"], r["current_status"]),
            "law": amended_law_name(r["title"]),
            "base_law_slug": r["base_law_slug"],
            "continues_nr": r["continues_nr"],
            "continued_as": r["continued_as"],
            "last_motif": r["last_motif"],
            "last_day": r["last_day"] or "",  # diena Saeimā, ne mūsu ieraksta diena
            "first_seen_at": r["first_seen_at"],
            "last_updated_at": r["last_updated_at"],
            "institutional_submitter": r["institutional_submitter"],
            "submitter_count": r["submitter_count"],
            "stage_count": r["stage_count"],
            "vote_count": r["vote_count"],
            "committee": r["committee"],
            "referent": r["referent"],
            "page_read_at": r["page_read_at"],
            "due_passed": bool(r["had_due"] and not r["due"]),
            "due": r["due"] if r["current_status"] == "procesā" and not unfinished_in_saeima(r["bill_type"], r["current_status"]) else None,
        }
        for r in rows
    ]
    for b in bills:
        b["state"] = _bill_state(b["bucket"], b["bill_type"], b["current_status"], b["document_nr"] in renumbered)
    return bills


_WORK_GROUPS = [  # tuvākie likumam vispirms: atslēga, grupas virsraksts, leģendā
    ("pec2", "Pieņemti 2. lasījumā", "pieņemts 2. lasījumā"),
    ("pec1", "Pieņemti 1. lasījumā", "pieņemts 1. lasījumā"),
    ("iesniegts", "Gaida 1. lasījumu", "gaida 1. lasījumu"),
    ("otr", "Otrreizējā caurlūkošana", "otrreizējā caurlūkošanā"),
    ("nav", "Nav posma datu", "nav posma datu"),
    ("P", "Deputātu pieprasījumi", ""),
    ("Lm", "Lēmumu projekti", ""),
]


def committee_work(db: sqlite3.Connection, bills: list[dict[str, Any]], names: list[str]) -> dict[str, Any]:
    """Ko 15. Saeimas komisijas izskata tagad (saeima.html sadaļa «Komisijas»).

    Tikai šī sasaukuma dokumenti: 14. Saeimas komisijas ar to pašu nosaukumu ir cits
    sastāvs. ``unknown`` = komisijas, kuru nav ``names``: to dokumenti lapā nenonāk."""
    kind_re = re.compile(rf"(Lp|Lm|P){SAEIMA_CONVOCATION}")
    active = {}
    for b in bills:
        kind = kind_re.fullmatch(b["bill_type"] or "")
        if kind and b["current_status"] == "procesā":
            group = b["state"] if kind[1] == "Lp" else kind[1]
            if group == "nav" and b["current_stage"] == "otrreizēja caurlūkošana":
                group = "otr"
            active[b["id"]] = {**b, "title": _row_title(b["title"]), "group": group}
    work: dict[str, dict[str, Any]] = {n: {"own": [], "co": []} for n in names}
    unknown: Counter[str] = Counter()
    for r in db.execute("SELECT bill_id, name, role FROM saeima_bill_committees"):
        if b := active.get(r["bill_id"]):
            if r["name"] in work:
                work[r["name"]]["own" if r["role"] == "atbildīgā" else "co"].append(b)
            else:
                unknown[r["name"]] += 1

    def number(b: dict[str, Any]) -> int:
        return int(b["document_nr"].split("/")[0])

    keys: set[str] = set()
    for w in work.values():
        w["co"].sort(key=number)
        w["groups"] = []
        for key, label, legend in _WORK_GROUPS:
            rows = sorted((b for b in w["own"] if b["group"] == key), key=lambda b: (b["due"] or "9999", number(b)))
            if rows:
                keys.add(key)
                w["groups"].append({
                    "key": key, "square": "nav" if key == "otr" else key, "label": label, "legend": legend, "rows": rows,
                    # Pirms 1. lasījuma referenta un termiņa vēl nav: tukšas kolonnas nerāda.
                    "facts": key in ("pec1", "pec2") or any(b["referent"] or b["due"] or b["due_passed"] for b in rows),
                })
        w["squares"] = [g for g in w["groups"] if g["legend"]]
        w["lp_n"] = sum(len(g["rows"]) for g in w["squares"])
        w["requests_n"], w["lm_n"] = (sum(len(g["rows"]) for g in w["groups"] if g["key"] == k) for k in ("P", "Lm"))
        n = len(w["co"])
        w["co_text"] = f"{n} " + (_lv_plural(n, "likumprojektu", "likumprojektiem")
                                  if all(b["bill_type"].startswith("Lp") for b in w["co"])
                                  else _lv_plural(n, "dokumentu", "dokumentiem"))
        assert sum(len(g["rows"]) for g in w["groups"]) == len(w["own"]), "dokuments bez grupas"
    read = [b["page_read_at"] for w in work.values() for b in w["own"] + w["co"] if b["page_read_at"]]
    return {
        "by_name": work,
        "legend": [("nav" if key == "otr" else key, legend) for key, _, legend in _WORK_GROUPS if legend and key in keys],
        # «Nav norādīta» drīkst teikt tikai par nolasītu lapu.
        "without_committee": sum(1 for b in active.values()
                                 if b["bill_type"].startswith("Lp") and not b["committee"] and b["page_read_at"]),
        "read_on": min(read)[:10] if read else "",
        "unknown": unknown,
    }


def _fetch_bill_detail(
    db: sqlite3.Connection,
    bill_id: int,
    wiki_dir: Optional[Path] = None,
) -> Optional[dict[str, Any]]:
    """Fetch one bill ar pilnu stages timeline + submitters + amendment_authors.

    Returns None ja bill_id neeksistē. Stages ordered chronologiski (stage_date, vote_time, id).
    wiki_dir: override for testing (passed to _get_law_titles).
    """
    bill_row = db.execute(f"""
        SELECT b.id, b.document_nr, b.bill_type, b.title, b.summary, b.topic,
               b.current_stage, b.current_status, b.continues_nr, {CONTINUED_AS_SQL},
               b.first_seen_at, b.last_updated_at, b.institutional_submitter,
               b.base_law_slug, b.submitted_on, b.referent, b.page_read_at,
               p.name AS referent_name, p.relationship_type AS referent_type
        FROM saeima_bills b LEFT JOIN tracked_politicians p ON p.id = b.referent_id WHERE b.id=?
    """, (bill_id,)).fetchone()
    if bill_row is None:
        return None

    def result(stage: str, value: str | None) -> str | None:
        if value != "Nod. kom.":
            return value
        # 39. p. 2. d.: tā nodots iepriekšējās Saeimas projekts ir pieņemts 1. lasījumā.
        return "Pieņemts" if stage == "1.lasījums" else "Nodots"

    stages = []
    for s in db.execute("""
        SELECT
            st.id, st.stage_name, st.stage_result, st.stage_date, st.amendment_nr, st.vote_id,
            st.stage_kind,
            v.motif AS vote_motif, v.summary AS vote_summary, v.total_par, v.total_pret, v.total_atturas
        FROM saeima_bill_stages st
        LEFT JOIN saeima_votes v ON v.id = st.vote_id
        WHERE st.bill_id=?
        -- Vienas dienas posmi balsošanas secībā, ne ielādes (1432/Lp14, 2026-11-03). Posmam bez
        -- balsojuma (titania lēmums) vieta ir uzreiz aiz sava posma balsojumiem par gaitu
        -- (111/Lp15: steidzamība, 1. lasījums, tad 2. lasījuma priekšlikumi); ja tādu nav,
        -- nodošana komisijām ir pirmā, pārējie pēdējie.
        ORDER BY st.stage_date ASC, CASE WHEN st.vote_id IS NULL THEN COALESCE((
                SELECT MAX(COALESCE(v2.vote_time, '99')) || '~' FROM saeima_bill_stages s2 JOIN saeima_votes v2 ON v2.id = s2.vote_id
                WHERE s2.bill_id = st.bill_id AND s2.stage_date = st.stage_date AND s2.stage_name = st.stage_name),
                CASE st.stage_name WHEN 'iesniegts' THEN '' ELSE '99' END)
            ELSE COALESCE(v.vote_time, '99') END, st.id ASC
    """, (bill_id,)).fetchall():
        stages.append({
            "stage_name": _timeline_stage_name(s["stage_name"], s["vote_motif"]),
            "stage_result": result(s["stage_name"], s["stage_result"]),
            "stage_date": s["stage_date"],
            "amendment_nr": s["amendment_nr"],
            "vote_id": s["vote_id"],
            "stage_kind": s["stage_kind"],
            "is_answer": s["stage_name"] == "atbilde",  # atbild ministrs, Saeima neko nelemj
            "vote_summary": s["vote_summary"],
            "total_par": s["total_par"],
            "total_pret": s["total_pret"],
            "total_atturas": s["total_atturas"],
        })

    # relationship_type comes along because the politician renderer emits NO page
    # for 'inactive' people, while this template linked unconditionally — 17 dead
    # <a href> across 17 bill pages (2026-08-01 audit). The row is kept, because a
    # transparency record should not drop who submitted a bill; only the link goes.
    submitters = []
    for s in db.execute("""
        SELECT tp.name, tp.party, tp.relationship_type
        FROM saeima_bill_politicians j
        JOIN tracked_politicians tp ON tp.id = j.politician_id
        WHERE j.bill_id=? AND j.role='submitter'
        ORDER BY tp.name ASC
    """, (bill_id,)).fetchall():
        submitters.append({
            "slug": _slugify(s["name"]),
            "name": s["name"],
            "party": s["party"],
            "has_page": s["relationship_type"] != "inactive",
        })

    base_law_slug = bill_row["base_law_slug"]
    base_law_title: Optional[str] = None
    if base_law_slug:
        kw = {"wiki_dir": wiki_dir} if wiki_dir is not None else {}
        titles = _get_law_titles(**kw)
        base_law_title = titles.get(base_law_slug, base_law_slug.replace("-", " ").title())

    kind = bill_kind(bill_row["bill_type"])
    previous, continued_as = bill_row["continues_nr"], bill_row["continued_as"]
    old_saeima = unfinished_in_saeima(bill_row["bill_type"], bill_row["current_status"])
    merged = next((m[1] for s in stages if (m := _MERGED_RE.match(s["stage_result"] or ""))), None)

    committees: dict[str, list[str]] = {"atbildīgā": [], "līdzatbildīgā": []}
    for role, name in db.execute(
            "SELECT role, name FROM saeima_bill_committees WHERE bill_id=? ORDER BY name", (bill_id,)):
        committees[role].append(name)
    # «Vēl nav» saka tikai tad, ja lapa ir nolasīta un projekts vēl gaida nodošanu.
    awaits_committee = bool(
        bill_row["page_read_at"] and not committees["atbildīgā"] and bill_row["current_status"] == "procesā"
        and not old_saeima and kind and kind[0] == "Likumprojekts")
    deadlines = [{"stage": "otrreizējai caurlūkošanai" if stage == SECOND_LOOK else stage.replace(".lasījums", ".\u00a0lasījumam"),
                  "day": due[:10], "time": due[11:]}
                 for stage, due in db.execute(
                     "SELECT stage_name, due FROM saeima_bill_deadlines WHERE bill_id=? ORDER BY due", (bill_id,))]

    def link(nr: str | None) -> str | None:
        """Mūsu lapa, ja numurs ir DB (18 no 69 priekštečiem nav), citādi titania."""
        if nr and db.execute("SELECT 1 FROM saeima_bills WHERE document_nr=?", (nr,)).fetchone():
            return f"{_bill_slug(nr)}.html"
        return bill_document_url(nr)

    return {
        "id": bill_row["id"],
        "document_nr": bill_row["document_nr"],
        "slug": _bill_slug(bill_row["document_nr"]),
        "bill_type": bill_row["bill_type"],
        "kind_label": kind[0] if kind else "",
        "convocation": kind[1] if kind else None,
        "title": bill_row["title"],
        "summary": _public_summary(bill_row["summary"]),
        "topic": bill_row["topic"],
        "current_stage": bill_row["current_stage"],
        "current_status": bill_row["current_status"],
        "old_saeima": old_saeima,
        "current_saeima": SAEIMA_CONVOCATION,
        "not_continued": bill_row["current_status"] == "nav izskatāms" or bool(
            old_saeima and not continued_as and kind[0] == "Likumprojekts"),
        "continued_as": continued_as, "continued_as_url": link(continued_as),
        "continues_nr": previous, "continues_url": link(previous),
        "merged_into": merged, "merged_into_url": link(merged),
        "first_seen_at": bill_row["first_seen_at"],
        "last_updated_at": bill_row["last_updated_at"],
        "institutional_submitter": bill_row["institutional_submitter"],
        "submitted_on": bill_row["submitted_on"],
        "committees": committees["atbildīgā"],
        "co_committees": committees["līdzatbildīgā"],
        "awaits_committee": awaits_committee,
        "referent": bill_row["referent_name"] or bill_row["referent"],
        "referent_slug": _slugify(bill_row["referent_name"])
        if bill_row["referent_name"] and bill_row["referent_type"] != "inactive" else None,
        "deadlines": deadlines,
        "stages": stages,
        "submitters_individual": submitters,
        "amendment_authors": [],  # Phase 2 — see master spec § 7.1 (priekšlikumu scrape)
        "external_document_url": bill_document_url(bill_row["document_nr"]),
        "base_law_slug": base_law_slug,
        "base_law_title": base_law_title,
    }


def _generate_bill_pages(db: sqlite3.Connection, env: Environment, output_dir: Path) -> int:
    """Render likumprojekti/<slug>.html katram bill. Returns count.

    Uzcel mapi `output_dir/likumprojekti/`. Pieņem env ar filters jau registered.
    """
    bills_dir = output_dir / "likumprojekti"
    bills_dir.mkdir(parents=True, exist_ok=True)
    bills = _fetch_bills(db)
    count = 0
    for b in bills:
        detail = _fetch_bill_detail(db, b["id"])
        if detail is None:
            logger.warning("_generate_bill_pages: bill_id=%s detail returned None — skip", b["id"])
            continue
        # _render_page, ne template.render: tikai tas ieliek canonical_url/og:url.
        _render_page(env, "likumprojekts.html.j2", bills_dir / f"{detail['slug']}.html",
                     {"bill": detail})
        count += 1
    logger.info("_generate_bill_pages: wrote %d bill pages to %s", count, bills_dir)
    return count


def render_bills(env: Environment, db: sqlite3.Connection, atmina_dir: Path) -> int:
    """Render every likumprojekti/<slug>.html. Returns the page count.

    Thin orchestrator over ``_generate_bill_pages``. Kept separate so the
    orchestrator-level shape (``render_<page>(env, db, atmina_dir)``) stays
    consistent across F3 sub-modules. The catalogue grid that links to
    these pages (``likumprojekti.html``) is ``render_bills_index`` below.
    """
    return _generate_bill_pages(db, env, atmina_dir)


_CARRIED_OVER_RE = re.compile(r"\s*\(Saeimas kārtības ruļļa 39\. ?p\. kārtībā\)")


def _row_title(title: str) -> str:
    """Bez piezīmes, ka projekts pārņemts no iepriekšējās Saeimas: rindā jau ir vecais numurs."""
    title = _CARRIED_OVER_RE.sub("", title)
    return title[:1].upper() + title[1:]


def _day_name(day: date) -> str:
    return f"{day.day}. {LV_MONTHS[day.month - 1]}"


def _until(day: date) -> str:
    """«pirmdienai, 4. janvārim» — datīvs pēc «līdz»."""
    weekday = ("pirm", "otr", "treš", "ceturt", "piekt", "sest", "svēt")[day.weekday()]
    name = _day_name(day)
    return f"{weekday}dienai, {name[:-1]}{'' if name.endswith('ris') or name.endswith('lis') else 'a'}m"


def _month_label(month: str) -> str:
    return f"{month[:4]}. gada {LV_MONTHS[int(month[5:]) - 1]}" if month else "Bez sēdes datuma"


def render_bills_index(
    env: Environment,
    bills: list[dict[str, Any]],
    atmina_dir: Path,
) -> None:
    """Render likumprojekti.html — visu likumprojektu katalogs (līdz
    2026-10-16 paslēpta balsojumi.html cilne, 77 % no tās HTML)."""
    # Jaunākā diena Saeimā vispirms; bez sēdes datuma — savā grupā beigās.
    bills = sorted(bills, key=lambda b: (b["last_day"], b["id"]), reverse=True)
    rows = [{**b, "title": _row_title(b["title"]), "status_text": _row_status(b)} for b in bills]
    # Kam vēl var ierosināt izmaiņas; skaitu un tuvāko datumu lpv1.js pārrēķina, kad lapa noveco.
    for b in rows:
        if b.get("due"):
            day = date.fromisoformat(b["due"][:10])
            b |= {"until": _until(day), "due_day": _day_name(day)}
    open_bills = sorted((b for b in rows if b.get("due")), key=lambda b: b["due"])
    months = [(_month_label(m), list(group)) for m, group in groupby(rows, key=lambda b: b["last_day"][:7])]
    types = sorted({b["bill_type"] for b in bills if b.get("bill_type")}, key=bill_type_sort_key)
    # Veids («Likumprojekts») → cik sasaukumu tas aptver šajā sarakstā.
    kinds = Counter(k[0] for k in map(bill_kind, types) if k)
    counts = Counter(b["bucket"] for b in bills if b["bucket"])
    by_kind = Counter(re.sub(r"\d", "", b["bill_type"] or "") for b in bills)
    law_counts = Counter(b["law"] for b in bills if b.get("law"))
    _render_page(env, "likumprojekti-index.html.j2", atmina_dir / "likumprojekti.html", {
        "months": months,
        "open_bills": open_bills,
        "total": len(bills),
        "bill_types": [(t, bill_type_filter_label(t, bool(bill_kind(t)) and kinds[bill_kind(t)[0]] > 1))
                       for t in types],
        "bill_committees": sorted({b["committee"] for b in bills if b.get("committee")}, key=lv_sort_key),
        "bill_topics": sorted({b["topic"] for b in bills if b.get("topic")}),
        # «51 pieņemts», «283 kļuvuši»: skaitlis un vārds ir viens teikums.
        "buckets": [(k, _lv_plural(counts[k], STATE_TEXT[k], label), counts[k]) for k, label in BUCKETS if counts[k]],
        "lp_total": counts.total(),
        "lp_uncounted": by_kind["Lp"] - counts.total(),
        "lm_total": by_kind["Lm"],
        "p_total": by_kind["P"],
        "bills_since": _BILLS_SINCE,
        "top_laws": [(name, k) for name, k in law_counts.most_common(10) if k >= 3],
    })
