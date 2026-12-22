"""Saeimas agenda snapshot parsers.

F4.3 izvilkts no src/saeima.py monolīta. Satur TIKAI agenda parsing —
`parse_agenda_snapshot()` + iekšējie helperi. Vote snapshot parsing
(`parse_vote_snapshot`) dzīvo `votes.py`, jo tas ražo `VoteResult` un
loģiski grupējas ar pārējo vote storage pipeline-u; lai izvairītos no
votes ↔ parsing cikla pār `VoteResult` import.
"""

from __future__ import annotations

import html as _html
import re
from typing import Optional

from src.saeima.bills import AgendaBill, SAEIMA_BASE_URL
from src.saeima.convocation import BILL_SUFFIX, bill_type_from_nr

# Bill heading + document_nr on a single line.
# Real Playwright agenda emits each bill multiple times (row, cell, nested
# row/cell, text, link); without DOTALL the `(.+?)` title capture is bounded
# to one line, and dedup-by-doc_nr keeps the first clean match.
# Synthetic test format ("Likumprojekts TITLE (1234/Lp14)" on one line)
# also matches this pattern.
_AGENDA_BILL_RE = re.compile(
    rf"(Likumprojekts|Lēmuma projekts|Paziņojums|Pieprasījums)\s+(.+?)\s*\((\d+/{BILL_SUFFIX})\)",
    re.IGNORECASE,
)
# Individual submitter pattern — institutional submitter is matched inline
# in `_parse_institutional_submitter` (two distinct regex shapes for synthetic
# vs accessibility-tree formats), not via a shared module constant.
# Etiķete ir «Deputāti» ar LIELO burtu, kam seko vārds ar lielo burtu. Bez šī
# nosacījuma (agrāk IGNORECASE) ķēra nosaukuma tekstu «… ievēlētie deputāti
# pilda …» un 500 zīmju logs to nogrieza līdz «pi», «pilda M» (20.11.2026.).
_INDIVIDUAL_SUBMITTER_RE = re.compile(
    r"(?<!\w)Deputāti?\s+([A-ZĀČĒĢĪĶĻŅŠŪŽ][^\n]*)",
)


def _extract_bill_type(doc_nr: str) -> Optional[str]:
    """Derive bill_type from document_nr suffix (jebkurš sasaukums)."""
    return bill_type_from_nr(doc_nr)


def _parse_individual_submitters(window: str) -> list[str]:
    """Extract individual deputy names from a text window."""
    m = _INDIVIDUAL_SUBMITTER_RE.search(window)
    if not m:
        return []
    # A name never contains '"' — in accessibility-tree cells it starts the
    # `" [ref=…]` tail glued to the last name.
    raw = m.group(1).split('"')[0].strip()
    # Strip trailing noise: " Debates", "Nodots", " DKP izskatīšanas gaita" [ref=…]
    raw = re.sub(r"\s+(Debates|Nodots|DKP\b|$).*", "", raw, flags=re.IGNORECASE).strip()
    return [n.strip() for n in raw.split(",") if n.strip()]


def _parse_institutional_submitter(window: str) -> Optional[str]:
    """Extract institutional submitter from a text window."""
    # Check for "Iesniedzējs: X" pattern (synthetic format)
    m_iesn = re.search(r"Iesniedzējs:\s*([^\n]+?)(?=\n|$)", window, re.IGNORECASE)
    if m_iesn:
        val = m_iesn.group(1).strip()
        if not val.lower().startswith("deputāt"):
            return val
    # Check for bare "Ministru kabinets" (accessibility tree format)
    if re.search(r"(?:^|\s|:\s)Ministru kabinets(?:\s|$)", window, re.IGNORECASE | re.MULTILINE):
        return "Ministru kabinets"
    return None


def parse_agenda_snapshot(snapshot_text: str) -> list[AgendaBill]:
    """Izvelk visus Lp/Lm/P items no agenda snapshot (jebkurš sasaukums).

    Pattern: '(Likumprojekts|Lēmuma projekts|Paziņojums|Pieprasījums) TITLE
    (NNNN/XxNN)' uz vienas rindas. Strādā gan sintētiskajam testa formātam
    (viens match per bill), gan Playwright accessibility tree formātam (kur
    katrs bill atkārtojas kā row/cell/nested-row/cell/text rindās — pirmais
    match per `document_nr` uzvar dedup'ā).

    bill_type derivēts no document_nr sufiksa; nezināmi sufiksi netiek izvilkti
    (regex jau ierobežo whitelist).
    Spec § 4.3.
    """
    if not snapshot_text:
        return []

    bills: list[AgendaBill] = []
    seen_doc_nrs: set[str] = set()

    matches = list(_AGENDA_BILL_RE.finditer(snapshot_text))
    for i, m in enumerate(matches):
        raw_title, doc_nr = m.group(2), m.group(3)
        bill_type = _extract_bill_type(doc_nr)
        if bill_type is None or doc_nr in seen_doc_nrs:
            continue

        title = raw_title.strip().rstrip(",").strip()
        # Strip leading "N. N." numbering noise from accessibility-tree row prefix
        title = re.sub(r"^\d+\.\s*\d*\.?\s*", "", title).strip()
        # Accessibility-tree cells are YAML strings — inner quotes arrive as \".
        title = title.replace('\\"', '"')

        # Look ahead up to 500 chars, but cap at the next bill's start so the
        # window cannot bleed deputies from bill i+1 into bill i. 2026-04-27
        # smoke caught MK bills incorrectly inheriting the next bill's deputies.
        end = m.end()
        next_start = matches[i + 1].start() if i + 1 < len(matches) else len(snapshot_text)
        window_end = min(end + 500, next_start)
        window = snapshot_text[end:window_end]

        institutional = _parse_institutional_submitter(window)
        individual = _parse_individual_submitters(window)

        seen_doc_nrs.add(doc_nr)
        bills.append(AgendaBill(
            document_nr=doc_nr,
            bill_type=bill_type,
            title=title,
            individual_submitters=individual,
            institutional_submitter=institutional,
        ))

    return bills


# ---------------------------------------------------------------------------
# Agenda outcome labels (result provenance, 2026-08-18)
# ---------------------------------------------------------------------------
#
# The outcome label ("Pieņemts", "Nod. kom.", "Likums", "Paziņojums", …) does
# NOT live on the vote page — its red `<span>` is empty there, which is exactly
# why the backfill fell back to arithmetic and produced 562 unsourced values
# (BACKLOG § Saeima). The label lives on the DK (agenda) page, inside the 9th
# argument of a `drawDKP_*(...)` call, wrapped in `<b>…</b>` next to the totals:
#
#   drawDKP_Pr("1","","Groz%C4%ABjums","1471/Lp14","1",
#              "0D2D…86","Komisija","",
#              "par 48, pret 16, atturas 0 &nbsp; <b>Likums</b>", …);
#
# and it is keyed to the agenda ITEM (arg index 5 = DKP hex), not to a vote.
# `addVotesLink(DKP_HEX, VOTE_HEX)` — the same call Step 2.B already reads for
# vote discovery — is the bridge from item to vote page. Items without a label
# (attendance registration, sub-item votes like "Par priekšlikumu Nr.N") simply
# do not appear in the returned map: absence is NULL provenance, never a guess.
_DRAW_DKP_RE = re.compile(r"drawDKP\w*\((.*?)\);", re.DOTALL)
_JS_STRING_ARG_RE = re.compile(r'"(.*?)"', re.DOTALL)
_DKP_LABEL_RE = re.compile(r"<b>(.*?)</b>", re.IGNORECASE | re.DOTALL)
# Same shape as scripts/p3_backfill_year_urllib.py::_ADD_VOTES_RE (canonical).
_ADD_VOTES_LINK_RE = re.compile(r'addVotesLink\("([A-F0-9]{32})","([A-F0-9]{32})"')

_DKP_ITEM_ID_ARG = 5
_DKP_RESULT_ARG = 8
# Dzīvās (34 arg.) formas konstantes — tās pašas kā
# scripts/p3_backfill_year_urllib.py `_DRAW_DKP_VOTETYPE_ARG` / `_DKP_VOTE_GUID_RE`.
_DKP_VOTETYPE_ARG = 28
_DKP_LEGACY_GUID_ARG = 20  # 21 arg. dzīvā forma (2026-09-10)
_DKP_VOTE_GUID_RE = re.compile(r"^[A-Fa-f0-9-]{36}$")


def extract_agenda_result_labels(agenda_html: str,
                                 base: Optional[str] = None) -> dict[str, str]:
    """Map vote URL → VERBATIM agenda outcome label.

    Feed the result to `store_vote(agenda_result=...)` /
    `process_vote_snapshot(agenda_result=...)`, which records it as
    `result_source='agenda_label'`. Labels are returned exactly as the agenda
    prints them (HTML entities decoded, whitespace trimmed) — the corpus
    dictionary is wider than Pieņemts/Noraidīts and must not be mapped onto a
    two-value scale (operator verdict 2026-08-18).

    Keys are the same URLs Step 2.B discovery builds: `addVotesLink` (pattern 2)
    and the live-page `drawDKP_*` GUID (pattern 4, 21- and 34-arg forms); a vote
    whose item carries no label is absent from the map. `base` = the sitting's
    convocation base (`base_url(N)`), as passed to discovery; default — the
    current convocation.
    """
    base = base or SAEIMA_BASE_URL
    # Pārbalsotam punktam titania saites kārto no jaunākās (17.09. un 17.12.2026.), un
    # etiķete ir par pēdējo balsojumu — tātad der pirmā saite.
    vote_hex_by_item: dict[str, str] = {}
    for m in _ADD_VOTES_LINK_RE.finditer(agenda_html):
        vote_hex_by_item.setdefault(m.group(1), m.group(2))

    labels: dict[str, str] = {}
    for call in _DRAW_DKP_RE.finditer(agenda_html):
        args = _JS_STRING_ARG_RE.findall(call.group(1))
        if len(args) <= _DKP_RESULT_ARG:
            continue
        item_id = args[_DKP_ITEM_ID_ARG].strip()
        vote_hex = vote_hex_by_item.get(item_id)
        if vote_hex:
            url = f"{base}/0/{vote_hex}?OpenDocument"
        else:
            # Dzīvā lapa (bez addVotesLink): balsojuma GUID tieši kā
            # `p3_backfill_year_urllib._page_vote_urls` 4. paraugā — 34 arg.
            # formā [5] `unid` ar voteType [28] vārtiem, 21 arg. formā [20].
            if len(args) > _DKP_VOTETYPE_ARG:
                if not args[_DKP_VOTETYPE_ARG].strip():
                    continue
                guid = item_id
            elif len(args) > _DKP_LEGACY_GUID_ARG:
                guid = args[_DKP_LEGACY_GUID_ARG].strip()
            else:
                continue
            if not _DKP_VOTE_GUID_RE.match(guid):
                continue
            url = f"{base}/Voting?ReadForm&parentID={guid}"
        label_match = _DKP_LABEL_RE.search(args[_DKP_RESULT_ARG])
        if not label_match:
            continue
        label = _html.unescape(label_match.group(1)).replace("\xa0", " ").strip()
        if not label:
            continue
        labels[url] = label

    return labels
