"""P3 Phase 2 — pure-urllib backfill (no Playwright dependency).

Discovered 2026-05-27 night: the JS-rendered titania pages serve their data
inside the source HTML — agenda page contains `addVotesLink("DKP","VOTE",...)`
calls, vote page contains `var voteFullListByNames = [...]` with all deputies
URL-encoded. So a plain urllib fetch + regex parse is sufficient.

This is the fallback for environments where Playwright cannot run (no chromium,
network sandboxing, etc.) and the preferred tool for unattended bulk runs
(no browser startup overhead, ~3x faster).

Same idempotency + sentinel-summary contract as p3_backfill_year.py — DB-side
behavior is identical, only the transport changes.

Usage:
    python scripts/p3_backfill_year_urllib.py --year 2025
    python scripts/p3_backfill_year_urllib.py --year 2024 --limit 5
    python scripts/p3_backfill_year_urllib.py --year 2025 --session-uuid <U>

Per-year log: data/p3_backfill_{year}.log (append, shared with Playwright tool).
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.preflight import ensure_embeddings_live  # noqa: E402
from src.saeima import (  # noqa: E402
    IndividualVote,
    VoteResult,
    generate_claims_from_votes,
    init_saeima_tables,
    match_deputies_to_politicians,
    unmatched_deputies,
    store_vote,
    _resolve_vote_url,
)
# Frakcijas etiķetes kanonizācija — VIENA karte visiem ingest ceļiem.
# Šis parseris lasa JS `voteFullListByNames`, ne HTML tabulu, tāpēc tas
# NEIET caur parse_vote_snapshot(); līdz 2026-09-04 tam nebija nekādas
# normalizācijas, un tas atkārtoti ielika `ST!` rindas, ko 2026-08-04
# migrācija jau bija iztīrījusi (7 448 rindas / 975 balsojumi).
from src.saeima.votes import normalize_faction  # noqa: E402
from src.saeima.manifest import load_manifest  # noqa: E402
from src.saeima.convocation import BILL_SUFFIX, base_url  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "data" / "saeima_backfill_sessions.json"
DB_PATH = str(REPO_ROOT / "data" / "atmina.db")
SENTINEL_SUMMARY = "Kopsavilkums nav pieejams — historic backfill 2026-05-26"

SAEIMA_BASE = base_url()
USER_AGENT = "atmina/P3-backfill (+https://atmina.lv)"
HTTP_TIMEOUT = 30  # seconds

# Agenda vote links appear in FOUR layouts (union all — checking only one is
# how the 2026-06-04 session was silently missed; sk. saeima-tracker.md 2.B):
#  1. static `./0/{HEX32}?OpenDocument` anchors (older sessions),
#  2. JS `addVotesLink("DKP","VOTE","hidden","cand","byCard")` calls (newer DK),
#  3. `./Voting?ReadForm&parentID={GUID}` links (2026-06-11+). NB: these vote
#     pages carry NO result label — `_to_vote_result` computes the result from
#     the attendance-majority fallback. NB2 (verified 2026-06-12): titania
#     serves the embedded vote data on these pages only while the session is
#     "actual" — one day later the same URL returns empty voteFullListByNames
#     (`&tm=` variants don't unlock it either). A late backfill therefore
#     DISCOVERS the votes but each fetch logs a visible `SKIP … empty data`
#     failure instead of silently missing the session. ReadForm-era sessions
#     must be ingested same-day (the daily @saeima-tracker flow does).
#  4. LIVE agenda (`DK?ReadForm&actual=1`, `IsActual="1"`) — since 2026-09-10
#     it renders NO vote link at all: patterns 1–3 each returned 0 on the
#     2026-09-10 sitting, which really had 16 votes, and the day read as a
#     formal 2.B STOP. The vote GUID sits in the **21st argument** of a
#     `drawDKP_*(...)` call; the URL is built exactly like pattern 3.
#     Same freshness caveat as pattern 3 — a live day must be ingested
#     same-day. (In the helper since 2026-09-16; before that it lived only in
#     `.claude/agents/saeima-tracker.md` Step 2.B.)
_STATIC_VOTE_RE = re.compile(r'\./0/([A-F0-9]{32})\?OpenDocument')
_ADD_VOTES_RE = re.compile(r'addVotesLink\("([A-F0-9]{32})","([A-F0-9]{32})"')
_VOTING_READFORM_RE = re.compile(
    r'\./Voting\?ReadForm&(?:amp;)?parentID=([A-Fa-f0-9-]{36})'
)
# Pattern 4. Same call shape as `src/saeima/parsing.py::_DRAW_DKP_RE` (that one
# reads the 9th argument for the outcome label; this one reads the vote GUID) —
# keep both in step if titania changes the call form.
#
# DELIBERATELY WIDER than the prompt's `drawDKP_Pr`: registration items are
# drawn by `drawDKP_UT(...)`, and 2 of the 16 votes on 2026-09-10 were
# attendance registrations. A narrower class would drop them silently — the T8
# class. Over-inclusion costs one visible `SKIP … empty data` line per false
# candidate (76 candidates → 16 real votes on 2026-09-10); omission costs a vote.
_DRAW_DKP_PR_RE = re.compile(r"drawDKP\w*\((.*?)\);", re.DOTALL)
_DRAW_DKP_ARG_RE = re.compile(r'"(.*?)"', re.DOTALL)
# Two live arg layouts measured on real pages:
#  - 21 args (the 2026-09-10 form): vote GUID at [20].
#  - 34 args (since 2026-09-17, ALL 71 calls on that sitting): [5] `unid` is
#    the vote GUID (== [21] `DKPid` on the live page), [20] is `urgentDep`
#    (empty — reading the GUID there is what returned 0/37 on 2026-09-17),
#    [28] `voteType` gates whether a vote exists ('0#0#0' on all 32 voted
#    items, '' on the rest — incl. items carrying a "Nod. kom." label but no
#    vote), [29] `hasTechChilds` marks sub-item votes (fetched via a separate
#    getTechDKP agent call — followed only on opt-in, see
#    `collect_agenda_votes()`).
#    NB: on the `nr={uuid}` form the same 34-arg call has the 32-hex DKP item
#    UNID at [5] instead — it fails the GUID check below, so pattern 4 adds
#    nothing there. That is correct: nr= renders the same votes via
#    addVotesLink, and emitting parentID= for them would double-load one vote
#    under two URL forms.
_DRAW_DKP_VOTE_GUID_ARG = 20  # 21st argument, 0-based (21-arg live form)
_DRAW_DKP_UNID_ARG = 5        # 34-arg live form: vote GUID
_DRAW_DKP_VOTETYPE_ARG = 28   # 34-arg live form: non-empty ⇔ vote exists
_DRAW_DKP_TECH_ARG = 29       # 34-arg form: "1" ⇔ point has getTechDKP sub-items
# The parentID form is a 36-char dashed GUID — same class as
# `_VOTING_READFORM_RE`, because pattern 4 builds the SAME URL. A bare 32-hex
# UNID is NOT accepted here: that id belongs to the `/0/{HEX}?OpenDocument`
# form, and feeding it to `parentID=` would manufacture a URL titania never
# serves.
_DKP_VOTE_GUID_RE = re.compile(r"^[A-Fa-f0-9-]{36}$")

# Vote page embeds full deputy list in `var voteFullListByNames=["...","...",...]`
# Each entry URL-encoded with 0xFF byte separator (rendered as U+FFFD in UTF-8).
_VOTE_LIST_RE = re.compile(r'var\s+voteFullListByNames\s*=\s*(\[.*?\]);', re.DOTALL)
_VOTE_ENTRY_RE = re.compile(r'"([^"]*)"')
# Field separator: 0xFF byte → decoded as U+FFFD when force-utf8
_FIELD_SEP = "�"

# Motif extraction handles two layouts:
#  (a) inline after label:  "Balsošanas motīvs: <MOTIF_TEXT>\n"
#  (b) in next <b> tag:     "<span>Balsošanas motīvs: </span><b>MOTIF_TEXT</b>"
# We try (b) first because that's the standard titania form; (a) is a fallback
# for any older/variant pages.
_MOTIF_BTAG_RE = re.compile(
    r'Balso(?:&#353;|š)anas\s*mot(?:&#299;|ī)vs:?\s*</span>\s*<b>([^<]+)</b>',
    re.IGNORECASE,
)
_MOTIF_INLINE_RE = re.compile(
    r'Balso(?:&#353;|š)anas\s*mot(?:&#299;|ī)vs:?\s*([^<\n]+)', re.IGNORECASE,
)
_TOTALS_RE = re.compile(r'par\s+(\d+),\s*pret\s+(\d+),\s*atturas\s+(\d+)')
# Datums label is followed by HTML tags before the value: "Datums: </span><b>DD.MM.YYYY HH:MM:SS </b>".
# Allow up to ~50 chars of intermediate HTML between the label and the date.
_DATETIME_RE = re.compile(
    r'Datums:?\s*(?:<[^>]*>\s*){0,5}(\d{2}\.\d{2}\.\d{4})\s+(\d{2}:\d{2}:\d{2})'
)
# Result label lives in a dedicated red-text span next to "Balsošanas rezultāti".
# Generic Pieņemts/Noraidīts regex hits JS string literals (e.g. `hideSend2Com['Noraidīts']=true`),
# so we scope to the span. If span is empty, fall back to compute-from-totals.
_RESULT_RE = re.compile(
    r'<span[^>]*color\s*:\s*red[^>]*>\s*(Pieņemts|Noraidīts)\s*</span>',
    re.IGNORECASE,
)

_DOC_NR_RE = re.compile(rf"\((\d+/{BILL_SUFFIX})\)")
_BILL_LIKE_RE = re.compile(r"\(\d+/L[pm]\d{2}\)")


def _fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
        return r.read().decode("utf-8", errors="replace")


def _extract_vote_urls_from_agenda(agenda_html: str, base: str = SAEIMA_BASE, *,
                                   follow_tech: bool = False, fetch=None,
                                   actual: bool = False) -> list[str]:
    """Extract unique vote URLs from all four agenda layouts (union, deduped).

    `follow_tech=True` (opt-in, 2026-11-10) also fetches `getTechDKP` for every
    point with `hasTechChilds` and adds those votes — see
    `collect_agenda_votes()`; `fetch` is then required (injectable for tests).
    The default keeps the old behaviour: only what the page itself renders.

    Patterns 1–2 yield HEX32 ids → built as `/0/{HEX}?OpenDocument`; patterns
    3–4 yield a GUID → built as `/Voting?ReadForm&parentID={GUID}` (the `./` in
    the agenda anchor resolves against the .nsf base). Preserves first-on-page
    order within each pattern, patterns concatenated 1→2→3→4.

    `base` ir sēdes sasaukuma bāze (`base_url(N)`); noklusējums — kārtējais
    sasaukums. Cita sasaukuma sēdes darba kārtībai jāpadod tā sasaukuma bāze.

    Pattern 4 (2026-09-16) reads the vote GUID out of each `drawDKP_*(...)`
    call, which is the ONLY place a LIVE (`IsActual="1"`) agenda carries the
    vote id — it renders no vote link at all. Two arg layouts exist (see the
    constants above): the 34-arg form is detected by the presence of the
    `voteType` position and is gated on it being non-empty, then the GUID is
    read from `unid` [5]; shorter calls keep the legacy 21st-arg read. A call
    whose vote position is absent, empty or non-GUID is skipped silently:
    most agenda items simply have no vote.
    """
    if follow_tech:
        return collect_agenda_votes(agenda_html, base, fetch=fetch, actual=actual)["union"]
    return _page_vote_urls(agenda_html, base)


def _page_vote_urls(agenda_html: str, base: str) -> list[str]:
    """Vote URLs rendered on ONE page (agenda or getTechDKP response), no fetch."""
    seen: set[str] = set()
    out: list[str] = []

    def _add(url: str) -> None:
        if url not in seen:
            seen.add(url)
            out.append(url)

    for m in _STATIC_VOTE_RE.finditer(agenda_html):
        _add(f"{base}/0/{m.group(1)}?OpenDocument")
    for m in _ADD_VOTES_RE.finditer(agenda_html):
        _add(f"{base}/0/{m.group(2)}?OpenDocument")
    for m in _VOTING_READFORM_RE.finditer(agenda_html):
        _add(f"{base}/Voting?ReadForm&parentID={m.group(1)}")
    for call in _DRAW_DKP_PR_RE.finditer(agenda_html):
        args = _DRAW_DKP_ARG_RE.findall(call.group(1))
        if len(args) > _DRAW_DKP_VOTETYPE_ARG:
            # 34-arg form: voteType decides whether the item was voted at all
            # (the GUID sits at [5] even on items never voted on).
            if not args[_DRAW_DKP_VOTETYPE_ARG].strip():
                continue
            guid = args[_DRAW_DKP_UNID_ARG].strip()
        elif len(args) > _DRAW_DKP_VOTE_GUID_ARG:
            guid = args[_DRAW_DKP_VOTE_GUID_ARG].strip()
        else:
            continue
        if not _DKP_VOTE_GUID_RE.match(guid):
            continue
        _add(f"{base}/Voting?ReadForm&parentID={guid}")
    return out


class TechDKPError(RuntimeError):
    """A point flagged `hasTechChilds` whose getTechDKP response parsed to nothing.

    Escalation 5 / T12: titania said «this point has sub-items», and we read
    none — that is a pattern error, never «missing 0».
    """


# A getTechDKP response for a sub-item can itself flag `hasTechChilds`
# (`tLevel=2` …). Three levels is beyond anything measured; deeper = STOP.
TECH_DKP_MAX_LEVEL = 3


def _tech_points(page_html: str) -> list[str]:
    """`unid` [5] of every `drawDKP_*` call with `hasTechChilds` == "1", page order.

    [5] is the 32-hex point UNID on the `nr=` form and the GUID on the live
    form; getTechDKP accepts both (measured on 2026-09-10, 2026-11-10).
    Deliberately NOT filtered by `ownNum != "*"` (titania's own link filter):
    following one point too many costs one request, skipping one costs votes.
    """
    seen: set[str] = set()
    out: list[str] = []
    for call in _DRAW_DKP_PR_RE.finditer(page_html):
        args = _DRAW_DKP_ARG_RE.findall(call.group(1))
        if len(args) <= _DRAW_DKP_TECH_ARG or args[_DRAW_DKP_TECH_ARG].strip() != "1":
            continue
        unid = args[_DRAW_DKP_UNID_ARG].strip()
        if unid and unid not in seen:
            seen.add(unid)
            out.append(unid)
    return out


def tech_dkp_url(base: str, unid: str, level: int = 1, actual: bool = False) -> str:
    """The URL titania's own JS opens for «DKP izskatīšanas gaita».

    `&actual=1` only with the live page's GUID: on a live sitting titania answers
    a 32-hex UNID + `&actual=1` with an empty page (measured 2026-12-10, 12-17).
    """
    live_guid = actual and not re.fullmatch(r"[0-9A-Fa-f]{32}", unid)
    return (f"{base}/getTechDKP?OpenAgent&dkp={unid}&tLevel={level}"
            + ("&actual=1" if live_guid else ""))


def collect_agenda_votes(agenda_html: str, base: str = SAEIMA_BASE, *, fetch,
                         actual: bool = False) -> dict:
    """Agenda votes ∪ getTechDKP sub-item votes, with per-source counts.

    Returns {"agenda": [...], "tech": [...], "union": [...], "tech_points": N,
    "tech_fetched": M}. `tech` holds every vote URL any getTechDKP response
    rendered (some may repeat agenda URLs — on an archived `nr=` page titania
    already inlines most sub-items). `fetch(url) -> html` is injected.

    Raises `TechDKPError` when a flagged point's response renders no
    `drawDKP_*` row and no vote link at all: a response we cannot read is a
    format change (T12), not an empty point.
    """
    if fetch is None:
        raise ValueError("collect_agenda_votes: fetch is required")
    agenda = _page_vote_urls(agenda_html, base)
    tech: list[str] = []
    tech_seen: set[str] = set()
    fetched = 0
    visited: set[str] = set()
    queue = [(u, 1) for u in _tech_points(agenda_html)]
    n_points = len(queue)
    while queue:
        unid, level = queue.pop(0)
        if unid in visited:
            continue
        visited.add(unid)
        if level > TECH_DKP_MAX_LEVEL:
            raise TechDKPError(
                f"getTechDKP līmenis {level} > {TECH_DKP_MAX_LEVEL} punktam {unid} — "
                "tik dziļu apakšpunktu koku neesam mērījuši; pārbaudi ar roku")
        url = tech_dkp_url(base, unid, level, actual)
        page = fetch(url)
        fetched += 1
        rows = len(_DRAW_DKP_PR_RE.findall(page))
        votes = _page_vote_urls(page, base)
        if not rows and not votes:
            raise TechDKPError(
                f"getTechDKP punktam ar `hasTechChilds`=1 nedeva nevienu rindu un "
                f"nevienu balsojumu: {url}\n  Tas ir formāta robs (T12), ne tukšs "
                "punkts — paritāte šai sēdei NAV pilnīga.")
        for v in votes:
            if v not in tech_seen:
                tech_seen.add(v)
                tech.append(v)
        queue.extend((u, level + 1) for u in _tech_points(page) if u not in visited)
    union = list(agenda)
    have = set(agenda)
    for v in tech:
        if v not in have:
            have.add(v)
            union.append(v)
    return {"agenda": agenda, "tech": tech, "union": union,
            "tech_points": n_points, "tech_fetched": fetched}


def _decode_entry(entry: str) -> tuple[str, str | None, str]:
    """Decode one voteFullListByNames entry into (name, faction, vote).

    Entry format: "{idx}.{SEP}{name_urlenc}{SEP}{faction}{SEP}{vote}"
    Faction can be empty string (Saeima Prezidijs members vote without faction).
    """
    parts = entry.split(_FIELD_SEP)
    if len(parts) < 4:
        return ("", None, "")
    name_enc = parts[1].strip()
    faction = normalize_faction(parts[2])
    # 2026-07-28 — vote value carries HTML entities in the raw page
    # ("Re&#291;istr&#275;jies"): the deputies block is parsed from RAW html,
    # and only the name went through URL-decoding. Par/Pret/Atturas/Nebalsoja
    # are ASCII so the gap was invisible until registration events (~31k rows,
    # backfilled 2026-07-28). ingest_saeima_missing_votes.py reuses this
    # parser, so the 2025 bulk load inherits the fix.
    vote = html_mod.unescape(parts[3].strip())
    name = urllib.parse.unquote(name_enc.replace("+", " "))
    return (name, faction, vote)


def _parse_vote_page(html: str) -> dict:
    """Parse vote results page HTML into structured dict.

    Returns: {motif, par, pret, atturas, nebalso, date, time, result, deputies[]}
    """
    out = {
        "motif": "",
        "par": 0, "pret": 0, "atturas": 0, "nebalso": 0,
        "date": None, "time": None, "result": None,
        "deputies": [],
    }

    # Motif — try the <b>...</b> form first (standard), fall back to inline.
    import html as _html
    text = _html.unescape(html)
    mm = _MOTIF_BTAG_RE.search(text)
    if not mm:
        mm = _MOTIF_INLINE_RE.search(text)
    if mm:
        out["motif"] = mm.group(1).strip().rstrip('"').rstrip(',').strip()

    tm = _TOTALS_RE.search(text)
    if tm:
        out["par"] = int(tm.group(1))
        out["pret"] = int(tm.group(2))
        out["atturas"] = int(tm.group(3))

    dm = _DATETIME_RE.search(text)
    if dm:
        out["date"] = dm.group(1)
        out["time"] = dm.group(2)

    rm = _RESULT_RE.search(text)
    if rm:
        out["result"] = rm.group(1)

    # Deputies
    vlm = _VOTE_LIST_RE.search(html)
    if vlm:
        raw = vlm.group(1)
        for entry in _VOTE_ENTRY_RE.findall(raw):
            name, faction, vote = _decode_entry(entry)
            if name and vote:
                out["deputies"].append({"name": name, "faction": faction, "vote": vote})
                if vote == "Nebalsoja":
                    out["nebalso"] += 1
    return out


def _to_vote_result(parsed: dict, vote_url: str) -> VoteResult:
    iso_date = None
    if parsed.get("date"):
        try:
            dd, mm, yyyy = parsed["date"].split(".")
            iso_date = f"{yyyy}-{mm}-{dd}"
        except ValueError:
            pass

    individual_votes: list[IndividualVote] = []
    for d in parsed["deputies"]:
        individual_votes.append(IndividualVote(
            deputy_name=d["name"],
            faction=d.get("faction"),
            vote=d.get("vote", ""),
        ))

    vote = VoteResult(
        motif=parsed["motif"],
        date=iso_date,
        time=parsed["time"],
        total_par=parsed["par"],
        total_pret=parsed["pret"],
        total_atturas=parsed["atturas"],
        total_nebalso=parsed["nebalso"],
        result=parsed["result"],
        # `_RESULT_RE` lifts the red span verbatim = source label; the fallback
        # below is our arithmetic (result_source, 2026-08-18). On this urllib
        # path the span is empty in practice (titania writes it with JS), so
        # rows from here are 'computed' or NULL — never a source quote.
        result_source="agenda_label" if parsed["result"] else None,
        url=vote_url,
        individual_votes=individual_votes,
    )

    # Present = cast ballots only; `total_nebalso` is NOT in the denominator —
    # see scripts/audit_saeima_vote_results.py::compute_expected_result for the
    # evidence (2026-08-17). And a procedural row where nobody cast a ballot
    # (attendance registration, quorum check) has no result to compute: leave it
    # empty rather than fabricating "Noraidīts".
    if not vote.result:
        present = vote.total_par + vote.total_pret + vote.total_atturas
        if present:
            threshold = present // 2
            vote.result = "Pieņemts" if vote.total_par > threshold else "Noraidīts"
            vote.result_source = "computed"
    return vote


def _vote_already_stored(url: str) -> bool:
    full = _resolve_vote_url(url)
    db = sqlite3.connect(DB_PATH)
    row = db.execute("SELECT 1 FROM saeima_votes WHERE url = ?", (full,)).fetchone()
    db.close()
    return row is not None


def _extract_doc_nr(motif: str) -> str | None:
    m = _DOC_NR_RE.search(motif or "")
    return m.group(1) if m else None


def _is_bill_type(motif: str) -> bool:
    return bool(_BILL_LIKE_RE.search(motif or ""))


def _log(log_file: Path, msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def process_session(session: dict, year: int, log_file: Path) -> dict:
    uuid = session["uuid"]
    date_str = f"{session['year']}-{session['month']:02d}-{session['day']:02d}"
    session_type = session["session_type"]

    if not uuid:
        # Dzīvā (`active=1`) manifesta rinda — 2026-09-16. UUID tai nav, tāpēc
        # `nr={uuid}` uzbūvētu `nr=None` un nolasītos kā tukša darba kārtība.
        # Dzīvu dienu ielādē @saeima-tracker tajā pašā dienā, ne šis backfill.
        _log(log_file, f"  SKIP dzīvā sēde {date_str} ({session_type}) — nav nr={{UUID}}")
        return {"skipped_live": True}

    if session_type == "jautajumi":
        _log(log_file, f"  SKIP jautājumi session {date_str} {uuid}")
        return {"skipped_jautajumi": True}

    # Sēdes SAVA sasaukuma bāze: jauktā manifestā 14. sasaukuma sēde uz LIVS15
    # atvērtu tukšu darba kārtību un klusi ziņotu „0 votes” (T8). Rinda bez
    # atslēgas = 14 (vecie manifesti).
    base = base_url(session.get("convocation", 14))
    agenda_url = f"{base}/DK?ReadForm&nr={uuid}"
    try:
        agenda_html = _fetch(agenda_url)
    except Exception as e:
        _log(log_file, f"  FAIL agenda fetch {date_str} {uuid} err={e}")
        return {"agenda_failed": True}

    vote_urls = _extract_vote_urls_from_agenda(agenda_html, base=base)
    if not vote_urls:
        _log(log_file, f"  empty agenda {date_str} {uuid} ({session_type}) — 0 votes")
        return {"empty_session": True, "votes": 0}

    _log(log_file, f"  {date_str} ({session_type}) — {len(vote_urls)} vote URLs")

    report = {
        "votes_total": len(vote_urls),
        "votes_processed": 0,
        "votes_skipped_existing": 0,
        "votes_failed": 0,
        "individual_total": 0,
        "individual_matched": 0,
        "claims_generated": 0,
        "unmatched_deputies": [],
    }

    for idx, vote_url in enumerate(vote_urls):
        if _vote_already_stored(vote_url):
            report["votes_skipped_existing"] += 1
            continue

        try:
            html = _fetch(vote_url)
            parsed = _parse_vote_page(html)
        except Exception as e:
            report["votes_failed"] += 1
            _log(log_file, f"    FAIL fetch idx={idx} url={vote_url} err={e}")
            continue

        if not parsed["motif"] or not parsed["deputies"]:
            report["votes_failed"] += 1
            _log(log_file, f"    SKIP idx={idx} empty data (motif='{parsed['motif'][:60]}' deputies={len(parsed['deputies'])})")
            continue

        vote = _to_vote_result(parsed, vote_url)
        match_deputies_to_politicians(vote.individual_votes, DB_PATH)

        summary = SENTINEL_SUMMARY if _is_bill_type(vote.motif) else None
        doc_nr = _extract_doc_nr(vote.motif)

        try:
            vote_db_id = store_vote(
                vote, agenda_item_id=None, db_path=DB_PATH,
                summary=summary, document_url=None, document_nr=doc_nr,
            )
            claim_ids = generate_claims_from_votes(vote, vote_db_id, DB_PATH)
        except Exception as e:
            report["votes_failed"] += 1
            _log(log_file, f"    FAIL store idx={idx} err={e}")
            continue

        matched = sum(1 for iv in vote.individual_votes if iv.politician_id)
        report["votes_processed"] += 1
        report["individual_total"] += len(vote.individual_votes)
        report["individual_matched"] += matched
        report["claims_generated"] += len(claim_ids)
        report["unmatched_deputies"] = sorted(
            set(report["unmatched_deputies"]) | set(unmatched_deputies(vote.individual_votes)))

    rate = (100.0 * report["individual_matched"] / report["individual_total"]) if report["individual_total"] else 0.0
    _log(
        log_file,
        f"  done {date_str}: processed={report['votes_processed']}/{report['votes_total']} "
        f"existing={report['votes_skipped_existing']} failed={report['votes_failed']} "
        f"indiv={report['individual_matched']}/{report['individual_total']} ({rate:.1f}%) "
        f"claims={report['claims_generated']}"
    )
    if report["unmatched_deputies"]:
        _log(log_file, f"  unmatched deputies {date_str}: {', '.join(report['unmatched_deputies'])}")
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--session-uuid", type=str, default=None)
    args = ap.parse_args()

    # Sk. p3_backfill_year.py — balsojumi commit-ojas pirms claims, tāpēc
    # salauzts embedding steks atstāj balsojumus bez pozīcijām.
    ensure_embeddings_live()

    init_saeima_tables(DB_PATH)
    log_file = REPO_ROOT / "data" / f"p3_backfill_{args.year}.log"

    manifest, _generated_at = load_manifest(MANIFEST_PATH)
    sessions = [s for s in manifest if s["year"] == args.year]
    if args.session_uuid:
        sessions = [s for s in sessions if s["uuid"] == args.session_uuid]
    elif args.limit > 0:
        sessions = sessions[: args.limit]

    _log(log_file, f"==== P3 urllib backfill year={args.year} sessions={len(sessions)} ====")
    overall = {
        "sessions_total": len(sessions),
        "sessions_processed": 0,
        "sessions_skipped": 0,
        "votes_processed": 0,
        "votes_skipped_existing": 0,
        "votes_failed": 0,
        "individual_total": 0,
        "individual_matched": 0,
        "claims_generated": 0,
    }
    start_time = time.time()

    for s in sessions:
        try:
            rpt = process_session(s, args.year, log_file)
        except Exception as e:
            _log(log_file, f"  SESSION CRASH {s['uuid']} err={e}")
            continue
        if (rpt.get("skipped_jautajumi") or rpt.get("empty_session")
                or rpt.get("skipped_live")):
            overall["sessions_skipped"] += 1
            continue
        if rpt.get("agenda_failed"):
            continue
        overall["sessions_processed"] += 1
        overall["votes_processed"] += rpt.get("votes_processed", 0)
        overall["votes_skipped_existing"] += rpt.get("votes_skipped_existing", 0)
        overall["votes_failed"] += rpt.get("votes_failed", 0)
        overall["individual_total"] += rpt.get("individual_total", 0)
        overall["individual_matched"] += rpt.get("individual_matched", 0)
        overall["claims_generated"] += rpt.get("claims_generated", 0)

    elapsed = time.time() - start_time
    _log(log_file, "")
    _log(log_file, f"==== {args.year} urllib backfill DONE in {elapsed/60:.1f} min ====")
    for k, v in overall.items():
        _log(log_file, f"  {k}: {v}")
    if overall["individual_total"]:
        rate = 100.0 * overall["individual_matched"] / overall["individual_total"]
        _log(log_file, f"  match_rate: {rate:.2f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
