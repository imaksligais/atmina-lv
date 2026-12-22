"""Saeimas balsojumu pipeline: parse → match → store → claim → orchestrate.

F4.3 izvilkts no src/saeima.py monolīta. Satur:
- IndividualVote / VoteResult dataclases (vote snapshot output shape)
- parse_vote_snapshot — Playwright accessibility tree → VoteResult
- _build_name_index + match_deputies_to_politicians + match_submitters_to_politicians
  — politiķu name-to-id matching, koplietojams starp vote ledger un bill submitter linkage
- store_vote — saeima_votes + saeima_individual_votes insert
- generate_claims_from_votes — saeima-vote claims (saskaņā ar CLAUDE.md punkts 4
  un punkts 6: claim_type='saeima_vote', document_id=NULL)
- process_vote_snapshot — agenta-vērsts orchestrator (parse → match → store → claim)

DEVIATION NO PLĀNA: `match_submitters_to_politicians` un `generate_claims_from_votes`
plāns paredzēja attiecīgi `bills.py` un `claims.py` lokācijā. Pārvietoti šurp:
- `match_submitters_to_politicians` koplieto `_build_name_index` ar `match_deputies_to_politicians`,
  abi dabiski grupējas; turot `match_submitters_*` `bills.py` būtu prasījis cikla
  bills→votes→bills.
- `generate_claims_from_votes` operē uz `VoteResult` un izsauc visu vote pipeline-u;
  turot to `claims.py` būtu prasījis cikla votes ↔ claims pār `VoteResult` import.
  `claims.py` paliek tīrs leaf-modulis ar topic mapping helperiem.

Aģentu līgums (`@saeima-tracker` prompt + scripts/backfill_*.py) turpina importēt no
`src.saeima` top-level via __init__.py re-export — strukturālā pārvietošana
nemaina publisko API.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from src.db import get_db, log_action, now_lv
from src.saeima.bills import _parse_vote_datetime, _resolve_vote_url
from src.saeima.claims import _motif_to_topic, _vote_salience
from src.saeima.petitions import is_petition_decision_vote, petition_polarity_problem
from src.saeima.topics import (
    REGISTRATION_MOTIF_PREFIX,
    ingest_input_text,
    topic_for_new_vote,
)


# ---------------------------------------------------------------------------
# Faction label canonicalization (shared by EVERY ingest path)
# ---------------------------------------------------------------------------
# ST/ST! = Stabilitātei! (Rosļikova frakcija, atdalījās no LPV 2024-01).
# Titania's cell text drifts by season: 2025-12 sēdēs `ST!`, 2026-03–04-01 `ST`,
# no 2026-04-16 cell ir tukša. Abas formas jāATPAZĪST (citādi parseris pazaudē
# deputātu un saglabā "ST!" kā pseudo-deputy), bet GLABĀT drīkst tikai vienu
# kanonisko formu — `parties.short_name`, jo tieši uz to atslēdzas
# `src.coalition.get_coalition_map()`, `FACTION_COLORS` un /audit-integrity
# 9. pārbaude. Verbatim `ST!` sadala vienas frakcijas vēsturi divās etiķetēs UN
# izkrīt no koalīcijas kartes ('other', ne 'opposition').
#
# ŠIS DZĪVO MODUĻA LĪMENĪ AR NOLŪKU (2026-09-04). Līdz šim karte bija lokāla
# `parse_vote_snapshot()` iekšienē, tāpēc otrs ingest ceļš —
# `scripts/p3_backfill_year_urllib.py::_decode_entry`, kas parsē JS
# `voteFullListByNames`, nevis HTML tabulu — to nekad neredzēja un 2026-08-04
# datu normalizācijas ATPAKAĻ ielika 7 448 `ST!` rindas. Jauns ingest ceļš
# importē `normalize_faction()`; savu karti NETAISA.
FACTION_NORMALIZE = {"ST!": "ST"}

# Šūnu vērtības, kas snapshot tabulā ir frakcijas etiķete (nevis vārds/balss).
# Satur ARĪ ne-kanoniskās formas — atpazīšana un glabāšana ir divi soļi.
FACTION_CELL_VALUES = {
    "LPV", "ZZS", "JV", "NA", "AS", "PRO", "AP", "LA", "K", "NP", "ST", "ST!",
}


def normalize_faction(raw: Optional[str]) -> Optional[str]:
    """Titania frakcijas šūna → kanoniskā `parties.short_name` forma.

    Tukša/None → None (Saeimas Prezidija locekļi balso bez frakcijas, un no
    2026-04-16 šūna ir tukša visiem). Nezināma etiķete iet cauri NEMAINĪTA —
    klusi to nomest nozīmētu pazaudēt jaunu frakciju; vārti
    (`tests/test_faction_label_canonical.py`) to noķer kā nesakritību ar
    `parties.short_name`.
    """
    if raw is None:
        return None
    f = raw.strip()
    if not f:
        return None
    return FACTION_NORMALIZE.get(f, f)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class IndividualVote:
    """One deputy's vote in a single ballot."""
    deputy_name: str
    faction: Optional[str] = None             # LPV, ZZS, JV, NA, AS, PRO, etc.
    vote: str = ""                            # Par, Pret, Atturas, Nebalsoja
    politician_id: Optional[int] = None       # FK to tracked_politicians (if matched)


@dataclass
class VoteResult:
    """Full voting result for one agenda item."""
    motif: str                                # What was voted on
    date: Optional[str] = None                # dd.mm.yyyy
    time: Optional[str] = None                # hh:mm:ss
    total_par: int = 0
    total_pret: int = 0
    total_atturas: int = 0
    total_nebalso: int = 0
    # Stored VERBATIM as the source labels it. The parser below only ever
    # writes `Pieņemts`/`Noraidīts`, but the corpus dictionary is wider: the
    # agenda page sometimes labels the ACTION a carried motion produced
    # (`Nod. kom.` = nodots komisijām, 4 rows, operator verdict 2026-08-18).
    # Readers must NOT assume two values — treat anything that is not
    # `Pieņemts` as "not the generic accept label" and render it literally with
    # a neutral badge. `None` = the source asserts no outcome.
    result: Optional[str] = None              # Pieņemts / Noraidīts / Nod. kom. / None
    # Where `result` came from — 'agenda_label' (burtiska avota etiķete),
    # 'computed' (aprēķināts no klātesošo vairākuma) vai None (nav apgalvojuma).
    # Bez šī lauka `result` ir jauktas izcelsmes un neviena vērtība nav citējama
    # kā avota vārds (BACKLOG § Saeima, 2026-08-18).
    result_source: Optional[str] = None
    url: Optional[str] = None
    individual_votes: list[IndividualVote] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Vote snapshot parser
# ---------------------------------------------------------------------------

def parse_vote_snapshot(snapshot_text: str) -> VoteResult:
    """Parse a Playwright accessibility snapshot of a voting results page.

    Extracts the vote motif, totals, and each deputy's individual vote.
    """
    vote = VoteResult(motif="")

    # Extract motif. Playwright accessibility snapshots wrap the motif in
    # straight quotes; internal straight quotes are escaped as \". Greedy
    # match to the LAST quote on the line so motifs with embedded escaped
    # quotes (e.g. petition titles like "Goda ģimenes") aren't truncated
    # at the first internal \". Falls back to the old non-greedy form for
    # snapshots that lack a closing wrapper quote.
    motif_match = re.search(
        r'Balsošanas motīvs:\s*(.+)"\s*$',
        snapshot_text,
        re.MULTILINE,
    )
    if not motif_match:
        motif_match = re.search(
            r'Balsošanas motīvs:\s*(.+?)(?:\n|$)',
            snapshot_text,
        )
    if motif_match:
        raw = motif_match.group(1)
        # Unescape snapshot quote/backslash escapes
        vote.motif = raw.replace('\\"', '"').replace('\\\\', '\\').strip()

    # Extract date and time — store date as ISO YYYY-MM-DD
    dt_match = re.search(r'Datums:\s*(\d{2}\.\d{2}\.\d{4})\s+(\d{2}:\d{2}:\d{2})', snapshot_text)
    if dt_match:
        dd, mm, yyyy = dt_match.group(1).split(".")
        vote.date = f"{yyyy}-{mm}-{dd}"
        vote.time = dt_match.group(2)

    # Extract totals
    totals_match = re.search(
        r'par\s+(\d+),\s*pret\s+(\d+),\s*atturas\s+(\d+)',
        snapshot_text
    )
    if totals_match:
        vote.total_par = int(totals_match.group(1))
        vote.total_pret = int(totals_match.group(2))
        vote.total_atturas = int(totals_match.group(3))

    # Determine result from totals.
    # Latvian rule (Satversme 24.p, Saeimas kārtības rullis 138.p): ordinary
    # decisions pass with absolute majority of klātesošo deputātu. The 51-of-100
    # absolute majority only applies to special cases (constitutional changes,
    # no-confidence motions, etc.) and is NOT the right default for legislative
    # + Lm votes.
    #
    # Present = par + pret + atturas. `total_nebalso` is NOT in the denominator
    # (corrected 2026-08-17; the evidence is in
    # scripts/audit_saeima_vote_results.py::compute_expected_result).
    #
    # A row where NOBODY cast a ballot is not a motion — attendance
    # registration, quorum check, secret ballot for an office. Leave `result`
    # empty there: the old code fell through to `0 > 0 == False` and wrote
    # "Noraidīts", which put a fabricated rejection on 540 procedural rows.
    #
    # First try to extract the result from snapshot text (authoritative when
    # present). Some Lm-type vote snapshots lack the label entirely, so we
    # fall back to the klātesošo computation.
    #
    # Provenance is recorded alongside the value (`result_source`, 2026-08-18):
    # a label lifted from the page is a source quote ('agenda_label'), the
    # majority computation is ours ('computed'), and no result means no
    # provenance either. The authoritative label is the AGENDA item's — pass it
    # to `store_vote(agenda_result=...)`, which overrides both branches below.
    if "Noraidīts" in snapshot_text:
        vote.result = "Noraidīts"
        vote.result_source = "agenda_label"
    elif "Pieņemts" in snapshot_text or "pieņemts" in snapshot_text:
        vote.result = "Pieņemts"
        vote.result_source = "agenda_label"
    else:
        present = vote.total_par + vote.total_pret + vote.total_atturas
        if present:
            threshold = present // 2  # majority = strictly more than half
            if vote.total_par > threshold:
                vote.result = "Pieņemts"
            else:
                vote.result = "Noraidīts"
            vote.result_source = "computed"

    # Parse individual votes from the table rows
    # The snapshot has rows like:
    #   row "1. Maija Armaņeva LPV Par 7. Edmunds Cepurītis PRO Pret"
    # Each row contains TWO deputies (left and right columns)

    # Extract section markers to know current vote type
    # PAR section, PRET section, ATTURAS section, NEBALSO section
    sections = {
        'PAR': 'Par',
        'PRET': 'Pret',
        'ATTURAS': 'Atturas',
        'NEBALSO': 'Nebalsoja',
    }

    # Strategy: parse cell-by-cell from the YAML-like snapshot
    # Look for patterns like: cell "Maija Armaņeva" ... cell "LPV" ... cell "Par"
    # The table has 9 columns per row: [nr, name, faction, vote, spacer, nr, name, faction, vote]

    row_pattern = re.compile(
        r'row\s+"(.+?)"\s+\[ref=',
        re.DOTALL
    )

    nebalso_count = 0

    for row_match in row_pattern.finditer(snapshot_text):
        row_text = row_match.group(1)

        # Check for section headers
        for section_key, _vote_value in sections.items():
            if f'{section_key}:' in row_text:
                # Extract count if present (e.g., "NEBALSO: 1")
                count_match = re.search(rf'{section_key}:\s*(\d+)', row_text)
                if count_match and section_key == 'NEBALSO':
                    nebalso_count = int(count_match.group(1))
                    vote.total_nebalso = nebalso_count
                break

    # More reliable: extract from cell elements directly
    # Pattern: cell "Name" followed by cell "Faction" followed by cell "Vote"
    cell_pattern = re.compile(r'cell\s+"([^"]+)"\s+\[ref=\w+\]')
    cells = cell_pattern.findall(snapshot_text)

    # Filter out header cells and section markers
    skip_values = {'Vārds', 'Frakcija', 'Balss', ''}
    # Reģistrējies/Nereģistrējies = klātbūtnes reģistrācijas biļetens (#4b: claim
    # tiem netiek veidots); bez tiem reģistrācija iegāja ar 0 deputātu rindu
    # (17.11.2026., backlog/saeima.md).
    vote_values = {'Par', 'Pret', 'Atturas', 'Nebalsoja', 'Reģistrējies', 'Nereģistrējies'}
    faction_values = FACTION_CELL_VALUES

    i = 0
    while i < len(cells):
        cell = cells[i]

        # Skip numbered cells like "1.", "2.", section headers
        if re.match(r'^\d+\.$', cell) or cell in skip_values:
            i += 1
            continue

        # Skip section markers like "PAR: 42", "PRET: 47"
        if re.match(r'^(PAR|PRET|ATTURAS|NEBALSO):', cell):
            i += 1
            continue

        # Try to parse as deputy: Name [Faction] Vote
        name = cell

        # Validate it looks like a name (contains space or Latvian chars)
        if not re.search(r'[a-zA-ZāčēģīķļņōŗšūžĀČĒĢĪĶĻŅŌŖŠŪŽ]', name):
            i += 1
            continue

        # Look ahead for faction and vote
        faction = None
        deputy_vote = None

        if i + 1 < len(cells):
            next_cell = cells[i + 1]
            # Rindas forma ir [nr, vārds, frakcija, balss]: šūna starp vārdu un
            # balsi IR frakcija arī tad, ja tās nav baltajā sarakstā — citādi
            # «SV/AJ» kļuva par deputāta vārdu un 15 deputāti pazuda (20.11.2026.).
            # Nezināmā etiķete iet cauri `normalize_faction` nemainīta; vārti —
            # tests/test_faction_label_canonical.py.
            if (next_cell in faction_values
                    or (next_cell not in vote_values
                        and i + 2 < len(cells) and cells[i + 2] in vote_values)):
                faction = normalize_faction(next_cell)
                if i + 2 < len(cells) and cells[i + 2] in vote_values:
                    deputy_vote = cells[i + 2]
                    i += 3
                else:
                    i += 2
            elif next_cell in vote_values:
                deputy_vote = next_cell
                i += 2
            else:
                i += 1
                continue
        else:
            i += 1
            continue

        if deputy_vote:
            iv = IndividualVote(
                deputy_name=name,
                faction=faction,
                vote=deputy_vote,
            )
            vote.individual_votes.append(iv)

    return vote


# ---------------------------------------------------------------------------
# Politician name matching (deputies + bill submitters)
# ---------------------------------------------------------------------------

def _build_name_index(db_path: str | None = None) -> dict[str, int]:
    """Build a name → politician_id lookup from tracked_politicians.

    Uses both the canonical name and all name_forms for fuzzy matching.
    Returns a dict mapping lowercase name variants to politician IDs.
    """
    db = get_db(db_path)
    rows = db.execute(
        "SELECT id, name, name_forms FROM tracked_politicians"
    ).fetchall()
    db.close()

    index: dict[str, int] = {}
    for row in rows:
        pid = row["id"]
        # Canonical name
        index[row["name"].lower().strip()] = pid
        # Name forms (stored as JSON list)
        try:
            forms = json.loads(row["name_forms"] or "[]")
            for form in forms:
                index[form.lower().strip()] = pid
        except (json.JSONDecodeError, TypeError):
            pass

    return index


def _exact_match(name_index: dict[str, int], raw_name: str | None) -> int | None:
    """Precīza vārda atrašana indeksā; nekā cita (T1).

    «Vārds Uzvārds», (tieši divi vārdi) «Uzvārds Vārds» vai (tieši trīs vārdi)
    abas rotācijas: «Kariņš Arturs Krišjānis» (uzvārds priekšā) un «Abu Meri
    Hosams» (priekšvārds beigās). Ja abas rotācijas trāpa DAŽĀDIEM pid —
    divdomīgs → None. Viens vārds (kails uzvārds) NEsaskaņojas nekad, pat ja
    tāda atslēga indeksā ir — tas ir T1 slazds (namesake).
    """
    if not raw_name:
        return None
    parts = raw_name.lower().split()
    if len(parts) < 2:
        return None
    key = " ".join(parts)
    if key in name_index:
        return name_index[key]
    if len(parts) == 2:
        return name_index.get(f"{parts[1]} {parts[0]}")
    if len(parts) == 3:
        hits = {name_index[k] for k in (" ".join(parts[1:] + parts[:1]),
                                         " ".join(parts[2:] + parts[:2]))
                if k in name_index}
        return hits.pop() if len(hits) == 1 else None
    return None


def match_deputies_to_politicians(
    votes: list[IndividualVote],
    db_path: str | None = None,
) -> list[IndividualVote]:
    """Match deputy names from voting records to tracked_politicians.

    Sets politician_id on each IndividualVote — ONLY on an exact name match
    (`_exact_match`, incl. reversed order). No substring fallback: until
    2026-10-17 a loose `in` fallback handed an untracked namesake («Bērziņš
    Kārlis») a tracked politician's votes and claims (T1). An unmatched deputy
    keeps politician_id=None; callers report the names via
    `unmatched_deputies()` (Silent success).
    """
    name_index = _build_name_index(db_path)
    for iv in votes:
        iv.politician_id = _exact_match(name_index, iv.deputy_name)
    return votes


def unmatched_deputies(votes: list[IndividualVote]) -> list[str]:
    """Sorted distinct deputy names left without politician_id after matching.

    An untracked deputy is normal (no claim is written for them); a TRACKED
    politician's name here is a `name_forms` gap — operator review, never an
    automatic form (CLAUDE.md § Short generated name forms).
    """
    return sorted({iv.deputy_name for iv in votes if iv.politician_id is None})


def match_submitters_to_politicians(
    db_path: str,
    bill_id: int,
    submitter_names: list[str],
) -> tuple[int, list[str]]:
    """Match submitter names to tracked_politicians via existing name_forms index.

    Inserts role='submitter' rows into saeima_bill_politicians.

    Idempotency note: uses SELECT-before-INSERT (not the UNIQUE constraint),
    because SQLite treats each NULL `amendment_nr` as distinct — so the
    UNIQUE(bill_id, politician_id, role, amendment_nr) constraint would
    permit duplicate (1, 5, 'submitter', NULL) rows. The explicit check
    is the actual idempotency guarantee.

    Returns (matched_count, unmatched_names) for caller logging.
    Same exact-only rule as match_deputies_to_politicians (`_exact_match`);
    the substring fallback was removed 2026-10-17 (T1).

    Spec § 4.3.
    """
    if not submitter_names:
        return 0, []

    name_index = _build_name_index(db_path)
    db = get_db(db_path)
    matched = 0
    unmatched: list[str] = []

    for raw in submitter_names:
        pid = _exact_match(name_index, raw)
        if pid is None:
            unmatched.append(raw)
            continue

        # Check for existing link before inserting (idempotency)
        existing = db.execute(
            "SELECT id FROM saeima_bill_politicians "
            "WHERE bill_id=? AND politician_id=? AND role='submitter'",
            (bill_id, pid),
        ).fetchone()
        if existing is not None:
            # Already linked, skip
            continue

        db.execute(
            "INSERT INTO saeima_bill_politicians "
            "(bill_id, politician_id, role) VALUES (?, ?, 'submitter')",
            (bill_id, pid),
        )
        matched += 1

    db.commit()
    db.close()
    return matched, unmatched


# ---------------------------------------------------------------------------
# DB storage
# ---------------------------------------------------------------------------

_VOTE_TIME_WITH_SECONDS = re.compile(r"\d{2}:\d{2}:\d{2}")


def store_vote(
    vote: VoteResult,
    agenda_item_id: Optional[int] = None,
    db_path: str | None = None,
    *,
    summary: Optional[str] = None,
    document_url: Optional[str] = None,
    document_nr: Optional[str] = None,
    agenda_result: Optional[str] = None,
) -> int:
    """Store a vote result with all individual ballots. Returns vote DB id.

    `agenda_result` is the VERBATIM outcome label of the agenda item this vote
    belongs to (`extract_agenda_result_labels()` on the DK page, or read off the
    rendered agenda). When given it wins over anything the parser produced and
    is recorded as `result_source='agenda_label'` — the source's own word.
    Without it the parser's provenance carries through ('computed' for the
    majority calculation, NULL when no outcome is asserted). Never synthesize a
    label to fill this: absent provenance is NULL, not a guess.

    Keyword-only `summary`, `document_url`, `document_nr` capture Step 3.5
    (bill substance) at INSERT time. Prior pattern was NULL on INSERT followed
    by a separate UPDATE — that update was being skipped, leaving 21 votes
    NULL across 07.05+14.05 sessions (sk. CHANGELOG 2026-05-16). Writing them
    in the same call eliminates the forgettable second step.
    """
    db = get_db(db_path)

    # Resolve to absolute URL before any DB operation. Playwright snapshot
    # parser yields relative anchors ('./0/HEX?OpenDocument'); persisting
    # those raw breaks the public-site "Balsojuma tabula" link (safe_url
    # filter rejects non-http(s) values, rendering href="#").
    vote.url = _resolve_vote_url(vote.url)

    # Check if already stored (by URL)
    if vote.url:
        existing = db.execute(
            "SELECT id FROM saeima_votes WHERE url = ?", (vote.url,)
        ).fetchone()
        if existing:
            db.close()
            return existing["id"]

    # Tas pats balsojums ar citu saiti: titania to rāda ar `parentID=`, pēc tam ar
    # pastāvīgo un pārarhivējot ar jaunu UNID. Identitāte ir (datums, laiks), bet
    # tikai ar sekundēm: minūtes precizitātē divi īsti balsojumi var sakrist.
    # Mērīts 2026-11-07: 8 528 rindās 0 sakritību.
    if vote.date and vote.time and _VOTE_TIME_WITH_SECONDS.fullmatch(vote.time):
        same = db.execute(
            "SELECT id, url, total_par, total_pret, total_atturas FROM saeima_votes"
            " WHERE vote_date = ? AND vote_time = ?",
            (vote.date, vote.time),
        ).fetchone()
        if same:
            db.close()
            stored = (same["total_par"], same["total_pret"], same["total_atturas"])
            incoming = (vote.total_par, vote.total_pret, vote.total_atturas)
            if stored != incoming:
                raise ValueError(
                    f"{vote.date} {vote.time}: rinda {same['id']} ar kopsummām {stored}, "
                    f"bet {vote.url} rāda {incoming}; nekas nav rakstīts"
                )
            log_action(
                action="saeima_vote_same_moment",
                status="success",
                details={"vote_db_id": same["id"], "kept_url": same["url"], "dropped_url": vote.url},
                db_path=db_path,
            )
            # Claim atslēgā ir source_url: ar jauno saiti generate_claims_from_votes()
            # ielādētu tos pašus balsojumus vēlreiz.
            vote.url = same["url"]
            return same["id"]

    # Tēma no dokumenta lēmuma (viens klasifikatora zvans dokumentam; plāns
    # 2026-10-21, 8. uzd.). Pirms INSERT: lēmums komitējas savā transakcijā.
    topic = topic_for_new_vote(
        db, document_nr, vote.motif,
        ingest_input_text(db, document_nr, vote.motif or "", summary))

    result = vote.result
    result_source = vote.result_source
    if agenda_result and agenda_result.strip():
        result = agenda_result.strip()
        result_source = "agenda_label"
    if not result:
        # No outcome asserted → no provenance to record either.
        result_source = None
    # Keep the in-memory object consistent with what is persisted (same reason
    # `vote.url` is normalized in place above) — callers report from it.
    vote.result, vote.result_source = result, result_source

    db.execute(
        """INSERT INTO saeima_votes
           (agenda_item_id, motif, vote_date, vote_time,
            total_par, total_pret, total_atturas, total_nebalso,
            result, result_source, url, topic, summary, document_url,
            document_nr, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (agenda_item_id, vote.motif, vote.date, vote.time,
         vote.total_par, vote.total_pret, vote.total_atturas, vote.total_nebalso,
         result, result_source, vote.url, topic, summary, document_url,
         document_nr, now_lv()),
    )
    vote_db_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

    # Store individual votes
    for iv in vote.individual_votes:
        db.execute(
            """INSERT INTO saeima_individual_votes
               (vote_id, deputy_name, faction, vote, politician_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (vote_db_id, iv.deputy_name, iv.faction, iv.vote,
             iv.politician_id, now_lv()),
        )

    db.commit()
    db.close()
    return vote_db_id


# Matches "(1286/Lp14)", "(976/Lm14)", "(1/Lp15)" — jebkurš sasaukums.
# Used to detect bill-type votes that should have a summary. Procedural
# votes without a bill reference are exempt.
_BILL_LIKE_MOTIF = re.compile(r"\(\d+/L[pm]\d{2}\)")


def bill_votes_missing_summary(db, vote_date: str) -> tuple[int, list[tuple[int, str]]]:
    """saeima-tracker Step 5 vārti: sēdes likumprojektu balsojumi bez summary.

    Atslēga ir SĒDES datums `vote_date`, ne `created_at`: `created_at` ir
    glabāšanas brīdis, un sēde, kas ielādēta pāri pusnaktij, sadalīja veco
    `date(created_at) = date('now','+3 hours')` pārbaudi divās dienās — pēc
    pusnakts saglabātās rindas vārti vairs neredzēja.

    Likumprojekta numurs tiek atpazīts jebkuram sasaukumam (`/Lp14`, `/Lm14`,
    `/Lp15` …): 15. Saeima sanāk pēc 2026-10-03 vēlēšanām, un ar piesietu `14`
    saucējs kristu līdz 0. Deputātu pieprasījumi (`/P15`) skaitās līdzi kopš
    2026-12-21: to balsojumam kopsavilkums ir tikpat obligāts.

    Atgriež `(checked, missing)`: `checked` = šī datuma balsojumi ar likumprojekta
    numuru motīvā (saucējs — 0 nozīmē, ka nav ko pārbaudīt, nevis tīru rezultātu);
    `missing` = to `(id, motif)`, kuriem `summary IS NULL`.
    """
    rows = db.execute(
        "SELECT id, motif, summary FROM saeima_votes"
        " WHERE vote_date = ? AND (motif GLOB '*/L[pm][0-9]*)*' OR motif GLOB '*/P[0-9]*)*')"
        " ORDER BY id",
        (vote_date,),
    ).fetchall()
    missing = [(r[0], r[1]) for r in rows if r[2] is None]
    return len(rows), missing

_PETITION_LOG_ACTIONS = ("saeima_petition_decision", "saeima_petition_polarity")


def record_petition_decision(
    vote_db_id: int, motif: Optional[str], summary: Optional[str],
    decision: Optional[str], db_path: str | None = None,
) -> Optional[str]:
    """Ieraksta kolektīvā iesnieguma lēmumprojekta darbības vārdu žurnālā.

    Viena `logs` rinda uz lēmuma balsojumu: `saeima_petition_decision`
    (success), ja summary atbilst lēmumprojektam, citādi
    `saeima_petition_polarity` (warning) ar iemeslu. Tāpat kā
    `saeima_summary_missing` — neaptur ielādi, bet Step 5 vārti
    `petition_votes_polarity()` šo rindu nolasa. Atgriež problēmu vai None;
    ne-iesnieguma balsojumam neraksta neko.
    """
    if not is_petition_decision_vote(motif):
        return None
    problem = petition_polarity_problem(summary, decision)
    log_action(
        action=_PETITION_LOG_ACTIONS[1] if problem else _PETITION_LOG_ACTIONS[0],
        status="warning" if problem else "success",
        error_message=(
            f"vote_db_id={vote_db_id} kolektīvā iesnieguma summary: {problem} — "
            f"lēmumprojekts «{decision}». Stance var būt apgriezts; sk. "
            f"saeima-tracker.md 3.B." if problem else None
        ),
        details={"vote_db_id": vote_db_id, "decision": decision, "problem": problem},
        db_path=db_path,
    )
    return problem


def petition_votes_polarity(db, vote_date: str) -> tuple[int, list[tuple[int, str, str]]]:
    """saeima-tracker Step 5 vārti: kolektīvo iesniegumu lēmuma balsojumu polaritāte.

    Saucējs = sēdes `vote_date` lēmuma balsojumi par kolektīvajiem iesniegumiem
    (`is_petition_decision_vote`; procedurālie apakšbalsojumi neskaitās).
    Katram ņem PĒDĒJO žurnālā ierakstīto lēmumprojekta darbības vārdu un
    pārbauda PAŠREIZĒJO summary — summary labojums vārtus aizver bez žurnāla
    tīrīšanas. Bez žurnāla rindas → 'decision_unrecorded' (ielāde apgāja
    `generate_claims_from_votes`).

    Atgriež `(checked, problems)`, `problems` = `[(id, motif, reason)]`.
    """
    votes = [r for r in db.execute(
        "SELECT id, motif, summary FROM saeima_votes WHERE vote_date = ? ORDER BY id",
        (vote_date,),
    ).fetchall() if is_petition_decision_vote(r[1])]
    problems = []
    for vid, motif, summary in votes:
        row = db.execute(
            "SELECT details FROM logs WHERE action IN (?, ?)"
            " AND json_extract(details, '$.vote_db_id') = ?"
            " ORDER BY id DESC LIMIT 1",
            (*_PETITION_LOG_ACTIONS, vid),
        ).fetchone()
        if row is None:
            problems.append((vid, motif, "decision_unrecorded"))
            continue
        decision = json.loads(row[0]).get("decision")
        reason = petition_polarity_problem(summary, decision)
        if reason:
            problems.append((vid, motif, reason))
    return len(votes), problems


# Klātbūtnes reģistrācija NAV balsojums: nav priekšlikuma, totāli ir 0:0:0, un
# biļetenu vērtības ir Reģistrējies/Nereģistrējies, kas nav Par/Pret/Atturas.
# Prefikss, NE '%reģistrācij%' — pēdējais noķertu īstus likumus (Civilstāvokļa
# aktu reģistrācijas likums); tā pati izvēle kā render/votes.py:173.
_REGISTRATION_MOTIF_PREFIX = REGISTRATION_MOTIF_PREFIX

# Vienīgās biļetena vērtības, kas ir nostāja. Reģistrējies/Nereģistrējies ir
# klātbūtnes stāvokļi — tie parādās gan reģistrācijas notikumos, gan atsevišķi
# īstu balsojumu vidū ("Kvoruma pārbaude"), un `vote_lv` kartē to nav, tāpēc
# stance sanāca no atkāpšanās zara ar neapstrādātu vērtību. Filtrs pēc vērtības,
# ne pēc motīva, noķer abas vietas un jebkuru nākotnes procedūru ar to pašu
# biļetena semantiku. Nebalsoja PALIEK — deputāts bija klāt un nenobalsoja, kas
# ir jēgpilna atzīme. (2026-07-25)
_BALLOT_VALUES_THAT_ARE_POSITIONS = frozenset({"Par", "Pret", "Atturas", "Nebalsoja"})


# ---------------------------------------------------------------------------
# Claim generation (saeima_vote claim_type)
# ---------------------------------------------------------------------------

# Īpašvārdu sākumi, kuru lielo burtu stance NEDRĪKST pazemināt (2026-10-08;
# wiki/CHANGELOG.md 2026-10-08 (6): 2006 balsojumi / 175 684 claims
# «Atbalsta: ministru kabineta…»). Izvēle — apzināti konservatīvs, pārbaudāms
# saraksts, ne vispārīga heiristika: palaists garām īpašvārds atstāj līdzšinējo
# stāvokli (mazais burts), bet kļūdains trāpījums ieviestu JAUNU kļūdu
# («Atbalsta: Valsts budžets…»). Tāpēc NAV kaila «Valsts» (346 no 498 sākumiem ir
# «Valsts budžets/budžeta» — sugas vārds) un nav «vārds ar lielo burtu ir arī
# teksta vidū» heiristikas (tā nostrādā uz katra teikuma sākuma pēc punkta).
_PROPER_NOUN_STARTS = (
    "Saeim", "Satversm", "Ministru kabinet", "Ministru prezident",
    "Valsts prezident", "Valsts kontrole", "Valsts kontroles",
    "Valsts ieņēmumu dienest", "Valsts policij", "Valsts kancelej",
    "Valsts drošības dienest", "Valsts robežsardz", "Valsts valodas centr",
    "Valsts pārvaldes un pašvaldības komisij",
    "Latvij", "Rīg", "Eirop", "Vidzem", "Kurzem", "Latgal", "Zemgal",
    "Ukrain", "Krievij", "Baltkrievij", "Lietuv", "Igaunij",
    # Saeimas pastāvīgās komisijas.
    "Juridiskā komisij", "Juridiskās komisij", "Budžeta un finanšu",
    "Tautsaimniecības, agrārās", "Aizsardzības, iekšlietu",
    "Izglītības, kultūras un zinātnes", "Sociālo un darba lietu",
    "Cilvēktiesību un sabiedrisko lietu", "Mandātu, ētikas", "Ārlietu komisij",
    "Eiropas lietu", "Publisko izdevumu un revīzijas", "Pilsonības, migrācijas",
    "Ilgtspējīgas attīstības komisij", "Nacionālās drošības",
    # 15. Saeimas nosaukumi (20.11.2026.).
    "Pagaidu Mandātu", "Mandātu ētikas", "Ilgtspējīgas attīstības un demogrāfijas",
    "Centrālā vēlēšanu komisij", "Centrālās vēlēšanu komisij",
    "Korupcijas novēršanas un apkarošanas biroj", "Tiesībsarg",
    "Augstākā tiesa", "Augstākās tiesas",
    # Partijas / frakcijas.
    "Nacionālās apvienības", "Nacionālā apvienība", "Apvienotā saraksta",
    "Apvienotais saraksts", "Jaunās Vienotības", "Jaunā Vienotība",
    "Zaļo un Zemnieku", "Progresīvie", "Progresīvo frakcij", "Stabilitātei",
    "Suverēnā vara",
)
# «Finanšu ministrija…», «Izglītības likuma…»: viens ģenitīva vārds (-as/-es/-u)
# + iestāde/likums. Likumam — ne lokatīvs «likumā» («Nosaka likumā…»,
# «Grozījumi likumā…») un ne nominatīvs pirmais vārds («Jaunais likums…»).
_PROPER_NOUN_RES = (
    re.compile(r"^\w+ ministrij"),
    re.compile(r"^\w+(?:as|es|u) likum(?:s|a|am|u)\b"),
)
_COMMON_NOUN_FIRST_WORDS = frozenset({"Grozījums", "Grozījumus", "Likumprojekts",
                                      "Likumprojektus", "Jauns", "Viens", "Šis", "Tas"})


def stance_summary_case(summary: str) -> str:
    """Kopsavilkums stance turpinājumam pēc «Atbalsta: » — pirmais burts mazais,
    izņemot akronīmu (≥2 lielie burti, «LPV deputātu…») un īpašvārdu sākumu."""
    if not summary or summary[:2].isupper():
        return summary
    first = summary.split(" ", 1)[0]
    if first not in _COMMON_NOUN_FIRST_WORDS and (
        summary.startswith(_PROPER_NOUN_STARTS)
        or any(rx.match(summary) for rx in _PROPER_NOUN_RES)
    ):
        return summary
    return summary[0].lower() + summary[1:]


def generate_claims_from_votes(
    vote: VoteResult,
    vote_db_id: int,
    db_path: str | None = None,
    *,
    petition_decision: Optional[str] = None,
) -> list[int]:
    """Generate politracker claims from tracked politicians' votes.

    For each tracked politician who voted, creates a claim (their vote = their
    stance on the issue) directly — no synthetic document. Vote provenance is
    fully reconstructable from saeima_votes + saeima_individual_votes via
    (claims.opponent_id, claims.source_url, claims.stated_at). Storing the
    bill page as a "document" was an anti-pattern that grew documents-table
    by 8985 fake rows (8876 of them claim-linked) and skewed every
    documents-based statistic. See 2026-04-25 plan
    docs/superpowers/plans/archive/2026-04-25-saeima-vote-doc-cleanup.md.

    Returns list of created claim IDs.

    Layer-1 of the Step 3.5 regress defense (sk. CHANGELOG 2026-05-16):
    when summary IS NULL on a bill-like motif, emit a single warning log
    row (action='saeima_summary_missing') so the routine post-check
    surfaces missed summaries. We do NOT refuse the call — image-only PDFs
    legitimately produce no machine-readable summary, and a hard block
    would strand agents in those cases. Discipline lives in the prompt;
    the log is the safety-net signal.

    Māsas balsojumu kopsavilkuma konvencija (operatora lēmums 2026-08-17,
    atkārtoti apstiprināts 2026-08-18; variants b): `stance` top no `summary`,
    bet `summary` pieder LIKUMPROJEKTAM, ne konkrētajam balsojumam — viena
    `document_nr` balsojumi (lasījumi, priekšlikumi Nr.N, steidzamība) mēdz
    dalīt vienu tekstu. Ja tajā ir cita balsojuma iznākuma teikums («pirmajā
    lasījumā vienbalsīgi pieņemts (84 par)»), tas ieaužas arī māsas balsojuma
    stancē: 6916 (priekšlikums Nr.1, 2. lasījums, Noraidīts) nes 6103
    (1. lasījums) iznākumu visos 84 claims. Mērogs 2026-08-05 — 246 priekšlikumu
    balsojumi, ~20k claims. Operators to pieņēma kā likumprojekta KONTEKSTU:
    vēsturiskās rindas NETIEK pārrakstītas, un iznākuma frāze stancē lasāma kā
    ziņa par likumprojekta gaitu, nevis par šo balsojumu — paša balsojuma
    iznākums vienmēr ir `saeima_votes.result`, bet totāļi — `reasoning` laukā.
    Jauniem ne-lasījumu balsojumiem noteikums ir stingrāks: kopsavilkums saka
    tikai priekšlikuma būtību, bez cita balsojuma iznākuma teikuma
    (`.claude/agents/saeima-tracker.md` 3.B, vēsturiskais nosaukums Step 3.5).
    """
    claim_ids = []

    # Divi vārti pret to pašu defektu, aizsardzība dziļumā: notikuma tips un
    # biļetena vērtība. Biļetena filtrs viens pats pietiktu šodienas datiem, bet
    # motīva vārti tur arī gadījumu, kur reģistrācijas notikums kaut kā atnāktu
    # ar Par/Pret biļeteniem. Kopā tie 2026-07-25 aizvēra 30 476 claims (5,5% no
    # visiem) — sk. abu konstanšu komentārus augstāk.
    if (vote.motif or "").startswith(_REGISTRATION_MOTIF_PREFIX):
        return claim_ids

    tracked_votes = [
        iv for iv in vote.individual_votes
        if iv.politician_id and iv.vote in _BALLOT_VALUES_THAT_ARE_POSITIONS
    ]
    if not tracked_votes:
        return claim_ids

    # Layer-1 warning: bill-like motif without a stored summary.
    _db_check = get_db(db_path)
    _summary_row = _db_check.execute(
        "SELECT summary, topic FROM saeima_votes WHERE id = ?", (vote_db_id,)
    ).fetchone()
    _db_check.close()
    _has_summary = bool(_summary_row and _summary_row["summary"])
    if not _has_summary and _BILL_LIKE_MOTIF.search(vote.motif or ""):
        log_action(
            action="saeima_summary_missing",
            status="warning",
            error_message=(
                f"vote_db_id={vote_db_id} bill-like motif lacks summary — "
                f"Step 3.5 (read bill text + write summary) was likely skipped. "
                f"Generic 'Balsoja PAR: <motif>' stance will be produced for "
                f"{len(tracked_votes)} tracked deputies."
            ),
            details={
                "vote_db_id": vote_db_id,
                "motif": vote.motif,
                "tracked_count": len(tracked_votes),
            },
            db_path=db_path,
        )

    # Tēma nāk no saglabātā balsojuma (spec 2026-10-21 § Lēmumi 1): pēc partijas
    # pārrakstīšanas motīva pārrēķins dotu citu tēmu un store_claim idempotences
    # atslēga (opponent_id, source_url, topic) ievietotu otru ierakstu (T2).
    topic = (_summary_row["topic"] if _summary_row and _summary_row["topic"]
             else _motif_to_topic(vote.motif))

    full_url = _resolve_vote_url(vote.url)

    # The summary is loop-invariant — it was already read into `_summary_row`
    # above, for this same `vote_db_id`. Until 2026-08-15 the loop re-opened a
    # connection and re-ran that identical query once PER DEPUTY (~85 per vote)
    # and closed none of them: `_db.close()` appears nowhere in this file.
    summary = _summary_row["summary"] if _has_summary else None

    # Sentinel summaries (P3 historic backfill) signal "summary not available"
    # — fall through to the motif-based stance so the UI doesn't surface
    # "Atbalsta: kopsavilkums nav pieejams …" as the deputy's position.
    # Sentinel format: "Kopsavilkums nav pieejams — …"
    _is_sentinel = bool(summary and summary.startswith("Kopsavilkums nav pieejams"))

    # Kolektīvā iesnieguma lēmuma balsojums: lēmumprojekta darbības vārds pret
    # summary (polaritāte, 2026-10-07). Brīdinājums, ne bloks — tāpat kā augstāk.
    # Sentinel summary dod «Balsoja PAR: <motif>» — motīvs nosauc objektu pats.
    if summary and not _is_sentinel:
        record_petition_decision(vote_db_id, vote.motif, summary,
                                 petition_decision, db_path=db_path)

    for iv in tracked_votes:
        # Map vote to stance — use bill summary if available

        if summary and summary != vote.motif and not _is_sentinel:
            # Build meaningful stance from summary
            vote_prefix = {
                'Par': 'Atbalsta',
                'Pret': 'Iebilst pret',
                'Atturas': 'Atturējās balsojumā par',
                'Nebalsoja': 'Nebalsoja par',
            }
            prefix = vote_prefix.get(iv.vote, iv.vote)
            # Lowercase first char for natural flow — except acronyms
            # ("LPV deputātu…" → "lPV") and proper nouns ("Ministru kabineta…").
            stance = f"{prefix}: {stance_summary_case(summary)}"
        else:
            # Fallback to old format
            vote_lv = {
                'Par': 'Balsoja PAR',
                'Pret': 'Balsoja PRET',
                'Atturas': 'ATTURĒJĀS',
                'Nebalsoja': 'NEBALSOJA',
            }
            stance = f"{vote_lv.get(iv.vote, iv.vote)}: {vote.motif}"

        # Determine salience based on vote type
        salience = _vote_salience(vote.motif)

        from src.db import store_claim
        claim_id = store_claim(
            opponent_id=iv.politician_id,
            document_id=None,
            topic=topic,
            stance=stance,
            quote=None,
            confidence=1.0,  # Voting records are factual, not interpreted
            reasoning=f"Saeimas balsojums {vote.date}: {iv.deputy_name} balsoja {iv.vote}. "
                      f"Kopējais rezultāts: par {vote.total_par}, pret {vote.total_pret}, "
                      f"atturas {vote.total_atturas}.",
            salience=salience,
            source_url=full_url,
            stated_at=_parse_vote_datetime(vote.date, vote.time),
            claim_type="saeima_vote",
            db_path=db_path,
        )
        claim_ids.append(claim_id)

    # 2026-08-21 operatora verdikts: VIENA kopsavilkuma rinda uz ielādi, nevis
    # claim-pa-claim — 642 764 no 646k logs rindām bija šī darbība (~246 MB).
    # Deputātu līmeņa informācija jau pilnībā dzīvo claims +
    # saeima_individual_votes; žurnāls tur auditu ielādes līmenī. Darbības
    # vārds saglabāts, lai dashboard aktivitātes filtrs (kas šo action klasi
    # apzināti izlaiž) un vēsturiskie vaicājumi paliek saderīgi.
    if claim_ids:
        log_action(
            action="saeima_vote_claim",
            opponent_id=None,
            status="success",
            details={
                "vote_motif": vote.motif,
                "vote_db_id": vote_db_id,
                "claims_generated": len(claim_ids),
                "first_claim_id": claim_ids[0],
                "last_claim_id": claim_ids[-1],
            },
            db_path=db_path,
        )

    return claim_ids


# ---------------------------------------------------------------------------
# High-level orchestration (called by sub-agent)
# ---------------------------------------------------------------------------

def process_vote_snapshot(
    snapshot_text: str,
    vote_url: str,
    agenda_item_id: Optional[int] = None,
    db_path: str | None = None,
    *,
    summary: Optional[str] = None,
    document_url: Optional[str] = None,
    document_nr: Optional[str] = None,
    agenda_result: Optional[str] = None,
    petition_decision: Optional[str] = None,
) -> dict:
    """Full pipeline: parse snapshot → match deputies → store → generate claims.

    Args:
        snapshot_text: Raw text from Playwright browser_snapshot
        vote_url: The URL of the voting page (for dedup and linking)
        agenda_item_id: Optional FK to saeima_agenda_items
        db_path: Database path
        summary: 1-2 sentence LV summary of the bill substance (Step 3.5).
                 Passing it here writes it atomically with the vote insert,
                 avoiding the NULL→UPDATE pattern that silently regressed in
                 May 2026 sessions. Skip only for procedural votes without
                 a bill reference.
        document_url: URL of the bill text page (titania.saeima.lv document).
        document_nr: Document number (e.g. '1286/Lp14').
        agenda_result: verbatim outcome label of the agenda item (from
                 `extract_agenda_result_labels()` on the DK page). Stored as
                 `result_source='agenda_label'`; omit when the agenda states
                 none — the row then keeps the computed value or stays NULL.
        petition_decision: kolektīvā iesnieguma lēmuma balsojumam — darbības
                 vārds no `petition_decision_verb(<Lēmumprojekta teksts>)`
                 ('noraidīt' / 'nodot' / 'atstāt bez virzības'). Citiem — None.

    Returns:
        dict with vote_db_id, matched_politicians, unmatched_deputies,
        claim_ids, summary
    """
    # 1. Parse
    vote = parse_vote_snapshot(snapshot_text)
    vote.url = vote_url

    # 2. Match deputies to tracked politicians
    match_deputies_to_politicians(vote.individual_votes, db_path)

    # 3. Store (with optional Step 3.5 fields written inline)
    vote_db_id = store_vote(
        vote, agenda_item_id, db_path,
        summary=summary, document_url=document_url, document_nr=document_nr,
        agenda_result=agenda_result,
    )

    # 4. Generate claims for tracked politicians
    claim_ids = generate_claims_from_votes(vote, vote_db_id, db_path,
                                           petition_decision=petition_decision)

    matched = [
        {"name": iv.deputy_name, "faction": iv.faction, "vote": iv.vote, "pid": iv.politician_id}
        for iv in vote.individual_votes
        if iv.politician_id
    ]
    unmatched = unmatched_deputies(vote.individual_votes)

    return {
        "vote_db_id": vote_db_id,
        "motif": vote.motif,
        "date": vote.date,
        "totals": f"par {vote.total_par}, pret {vote.total_pret}, atturas {vote.total_atturas}",
        "result": vote.result,
        "result_source": vote.result_source,
        "total_deputies": len(vote.individual_votes),
        "matched_politicians": matched,
        # Deputies with no tracked politician (exact match only). Untracked
        # deputy = normal; a tracked politician listed here = name_forms gap.
        "unmatched_deputies": unmatched,
        "claim_ids": claim_ids,
    }
