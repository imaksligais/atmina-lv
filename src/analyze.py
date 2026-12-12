"""Dynamic analysis helpers for Claude Code-driven politician analysis.

Provides retrieval and storage functions that Claude Code calls interactively:
  1. get_pending_politicians() — who needs analysis?
  2. get_politician_documents() — what did they say/do?
  3. get_existing_claims() — what do we already know?
  4. save_analysis() — store analysis + claims + detect contradictions
"""

import json
import re
import sys
import unicodedata
from typing import Optional

from src.db import _float_list_to_bytes, get_db, lv_cutoff, now_lv
from src.embeddings import embed_text
from src.preflight import ensure_analysis_env
from src.quality import paywall_marker, quote_end_mismatch
from src.quoted_speaker import pending_quoted_mentioned
from src.scope import queue_politician_sql
from src.support import STANCE_MAX_WORDS, check_support, dropped_qualifiers, stance_too_long
from src.tools import (
    store_analysis,
    store_claim,
)
from src.topic_map import normalize_topic

# Phrases that, when present in the extractor's own reasoning, strongly
# indicate the claim is about someone other than the subject politician OR
# that no first-person position exists. Added 2026-04-22 after a batch-drift
# diagnostic found that ~65% of low-confidence saves were docs the isolated
# extractor would correctly mark empty (see
# data/autoresearch/DIAGNOSTIC_SUMMARY.md). The gate is SOFT — we don't drop
# the claim, we prepend a NEEDS_REVIEW marker so @quality-reviewer can
# triage. Hard-dropping would false-positive on legitimate "netiešs citāts"
# (indirect citation) cases where the reasoning describes the quote path
# rather than invalidity.
_INDIRECT_MARKERS_LOWER = (
    "nav paša pozīcij",
    "nav pats formulēj",
    "nevis paša formulēt",
    "pašam nav ekstraktēj",
    "pašam nav pozīcij",
    "tieši nerunā",
    "tieši neizklāsta",
    "does not speak",
    "bare retweet",
    "pure retweet",
    "retvīts bez komentāra",
    "retweet without commentary",
    "tikai pieminē",
    "tikai minē",
    "is not quoted, mentioned",
)

# Negation tokens that, if present in the ~30-char window BEFORE a marker,
# indicate the extractor is denying the marker condition (e.g.
# "(nav bare retweet)" — the reasoning says it is NOT a bare retweet).
# 2026-04-23: added after #11286 false-positive where literal substring
# "bare retweet" inside "(nav bare retweet)" tripped the gate even though
# the extractor was explicitly negating it.
_NEGATIONS_BEFORE = (
    "nav ",
    "nevis ",
    "ne ir ",
    "neizskatās ",
    "nesatur ",
    "not ",
    "is not ",
    "isn't ",
    "doesn't ",
    "does not ",
)

# Negations that only count when they DIRECTLY abut the marker (the window
# ends with them). The Latvian "ne tikai / ne vien" ("not only") construction
# sits immediately before the marker: "ne tikai pieminēts" = NOT ONLY mentioned
# → the politician IS the speaker. A bare "ne " is too common to match anywhere
# in the 30-char window (would over-suppress), so we only treat it as a negation
# when it touches the marker. 2026-06-02 fix after "ne tikai pieminēts"
# false-tripped "tikai pieminē" twice (Kleinbergs, Rinkēvičs).
_NEGATIONS_ABUT = ("ne ",)

# Each marker is matched as a stem at a LEFT word boundary (Unicode-aware, so
# Latvian diacritics count as word chars). The right side stays open so the
# stem still matches inflections (e.g. "nav paša pozīcij" → "...pozīcijas").
# `(?<!\w)` stops a marker matching as a word-internal substring — e.g.
# "tikai minē" must not match inside "kritikai minēšana".
_MARKER_RES = tuple(
    (marker, re.compile(r"(?<!\w)" + re.escape(marker)))
    for marker in _INDIRECT_MARKERS_LOWER
)


# Proximity rule (2026-10-08) for the two "mentioned only" markers: they are
# about WHO is mentioned, so they count only when their clause points at the
# claim's politician. 5 of 6 all-time prod hits described a third person,
# another document or a story (#689220, #689540, #717665, #717982, #725122).
_MENTION_MARKERS = frozenset({"tikai pieminē", "tikai minē"})
# Words that refer back to the claim's politician (prefix match, folded).
_SELF_REF_PREFIXES = (
    "viņš", "viņa", "viņu", "viņam", "viņai", "pats", "pati", "paša", "pašas",
    "politiķ", "deputāt", "ministr",
)
# Capitalized only because they open the sentence — not a named subject.
_CLAUSE_OPENERS = frozenset({
    "šeit", "te", "tur", "citur", "tomēr", "taču", "arī", "bet", "un", "vēl",
    "tikai", "tad", "turpretī",
})
_CLAUSE_BOUNDARY_RE = re.compile(r"[.;:!?\n—(«\"“„]")
_PAREN_GROUP_RE = re.compile(r"\([^()]*\)")
_OTHER_DOC_RE = re.compile(r"\b(?:doc|dok\w*)\s*#?\d+", re.IGNORECASE)
_QUOTES_BEFORE = ("«", '"', "“", "„", "'")


def _fold(s: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", s.lower())
        if not unicodedata.combining(ch)
    )


def _name_stems(name: str) -> list[str]:
    # Latvian inflects the ending (Pūpols → Pūpola, Ķirsis → Ķirša), so keep
    # the start of each name part, diacritics folded.
    stems = []
    for part in re.findall(r"\w+", name or ""):
        f = _fold(part)
        if len(f) >= 3:
            stems.append(f[: max(4, len(f) - 3)] if len(f) > 4 else f[:3])
    return stems


def _mention_counts(reasoning: str, start: int, politician_name: str) -> bool:
    """Does a "tikai pieminē/minē" match at ``start`` refer to the politician?

    Order: quoted phrase → no (meta-reference); clause names another document
    → no; clause names the politician or a pronoun/role word → yes; clause
    names another capitalized word, or the word right before the marker is a
    lowercase nominative noun (-s/-š, e.g. "sižets") → no; else → yes (an
    empty or filler-only subject defaults to the politician — stop beats write).
    """
    if reasoning[:start].endswith(_QUOTES_BEFORE):
        return False
    prefix = reasoning[:start]
    while True:
        stripped = _PAREN_GROUP_RE.sub(" ", prefix)
        if stripped == prefix:
            break
        prefix = stripped
    bounds = list(_CLAUSE_BOUNDARY_RE.finditer(prefix))
    clause = prefix[bounds[-1].end():] if bounds else prefix
    if _OTHER_DOC_RE.search(clause):
        return False
    words = re.findall(r"\w+", clause)
    stems = _name_stems(politician_name)
    for w in words:
        f = _fold(w)
        if any(f.startswith(s) for s in stems):
            return True
        if any(f.startswith(_fold(p)) for p in _SELF_REF_PREFIXES):
            return True
    for i, w in enumerate(words):
        if w[0].isupper() and not (i == 0 and (
            w.lower() in _CLAUSE_OPENERS or w.lower().endswith(("ā", "ē", "ī", "ū"))
        )):
            return False
    if words:
        last = words[-1]
        if (last.islower() and len(last) >= 4 and last.endswith(("s", "š"))
                and not last.endswith(("os", "ās", "ēs", "īs"))):
            return False
    return True


def _indirect_marker_in(
    reasoning: str, politician_name: str | None = None
) -> str | None:
    """Return the first NON-NEGATED indirect-reference marker, else None.

    Markers match as stems at a left word boundary (``_MARKER_RES``). A match
    is skipped if a negation token from ``_NEGATIONS_BEFORE`` appears within 30
    chars before it (e.g. "(nav bare retweet)"), or if a ``_NEGATIONS_ABUT``
    token directly precedes it (e.g. "ne tikai pieminēts"). Lexical, not
    semantic; covers the common explicit-denial cases only.

    With ``politician_name`` given, the ``_MENTION_MARKERS`` additionally need
    their clause to point at that politician (``_mention_counts``). Without a
    name they keep the old behaviour (fire on any non-negated match).
    """
    if not reasoning:
        return None
    low = reasoning.lower()
    # str.lower() can change length for a few non-Latvian characters; then
    # offsets into the original no longer line up — keep the old behaviour.
    proximity = bool(politician_name) and len(low) == len(reasoning)
    for marker, rx in _MARKER_RES:
        for match in rx.finditer(low):
            window = low[max(0, match.start() - 30): match.start()]
            if any(neg in window for neg in _NEGATIONS_BEFORE):
                continue
            if window.endswith(_NEGATIONS_ABUT):
                continue
            if (proximity and marker in _MENTION_MARKERS
                    and not _mention_counts(reasoning, match.start(), politician_name)):
                continue
            return marker
    return None


def mark_documents_reviewed(doc_ids: list[int], db=None) -> int:
    """Mark documents as reviewed (with or without claims). Returns count updated.

    ``db`` is an optional externally-managed connection — when provided, the
    function reuses it and does NOT commit or close, letting the caller run
    this as part of a larger atomic transaction (see ``save_analysis``).
    """
    if not doc_ids:
        return 0
    owns_connection = db is None
    if owns_connection:
        db = get_db()
    try:
        now = now_lv()
        placeholders = ",".join("?" for _ in doc_ids)
        cur = db.execute(
            f"UPDATE documents SET reviewed_at = ? WHERE id IN ({placeholders}) AND reviewed_at IS NULL",
            [now] + doc_ids,
        )
        updated = cur.rowcount
        if owns_connection:
            db.commit()
        return updated
    finally:
        if owns_connection:
            db.close()


def get_pending_politicians(days: int = 1) -> list[dict]:
    """Return politicians that have truly actionable documents for analysis.

    A politician is "pending" iff there exists at least one document where:
      - the junction role is 'subject' (the politician is the document's subject,
        not merely mentioned or a mention target)
      - ``documents.reviewed_at IS NULL`` (not yet human-reviewed)
      - ``documents.scraped_at`` is within the ``days`` window
      - the politician's ``relationship_type`` is not 'inactive' (excludes
        sentinel entries like 'Nepareizais' or 'Kas Notiek Latvijā')

    Each entry: {id, name, party, role, relationship_type, doc_count,
    last_analyzed}. Sorted by doc_count descending.

    History note: earlier versions of this query ignored ``reviewed_at`` and
    ``role='subject'``, causing a ~100% false-positive rate — politicians kept
    appearing as pending even after their subject docs had been processed, and
    sentinel entities were counted as work. See ``get_politician_documents``
    for the downstream filter that this now mirrors.
    """
    db = get_db()
    cutoff = lv_cutoff(days)

    # platform='vestnesis' rows are excluded from claim-extractor queue
    # (added 2026-05-06 after SA-3 batch found 24/33 docs procedural ministerial
    # signatures with no first-party position). The exclusion still holds for
    # the announcement class, which is most of the corpus: of 2 149 vestnesis
    # documents (2026-04-30..09-04) the twelve largest title classes — auctions,
    # inheritance notices, UR entries, court summons — are ~800, and 11 claims
    # have EVER come out of the whole platform (measured 2026-09-06).
    #
    # What used to stand here was false and had a cost. It claimed the content
    # "reaches the brief's 'Šodien izsludināts' section via document_politicians
    # junction". That section lived inside `generate_telegram_brief()` and was
    # deleted with the Telegram flow on 2026-08-03 (`60c878f4`); it has never
    # appeared in a published brief. So the exclusion had no compensating
    # surface, and doc 95670 — «Ministru kabineta krīzes vadības sēdes
    # protokols» (2026-08-26), seven government deadlines on the day whose brief
    # lead was that exact topic — was never read by anyone.
    #
    # The compensating surface now exists and is a REPORT, not a queue entry:
    # `src.routine.vestnesis_acts_for()` lists the day's documents whose title
    # starts with «Ministru kabineta» / «Saeimas» / «Valsts prezidenta» (24 of
    # 2 149, i.e. 0–1 a day) to the orchestrator in `print_routine`, with the
    # day's vestnesis total as the denominator. `wiki/log-ingest` still records
    # that the ingest ran. Substantive cases are still processed manually —
    # `get_politician_documents` below takes an explicit pid and is the way in.
    # Relay news accounts are excluded from the QUEUE (2026-08-02). The
    # predicate itself lives in `src/scope.py` — it is ALSO the routine status
    # denominator and the wiki backlog figure, and typing it inline is what let
    # those three drift apart inside a single commit. Read that module before
    # changing the rule; it carries the measurements and the scope boundary.
    #
    # Deliberately NOT mirrored in get_politician_documents(): that takes an
    # explicit pid, so it stays the escape hatch for reviewing a relay slot on
    # purpose. Nothing becomes unreachable — it only stops being proposed.
    rows = db.execute(
        f"""SELECT tp.id, tp.name, tp.party, tp.role, tp.relationship_type,
                  COUNT(DISTINCT d.id) AS doc_count,
                  (SELECT MAX(created_at) FROM analyses WHERE opponent_id = tp.id)
                      AS last_analyzed
           FROM tracked_politicians tp
           JOIN document_politicians dp
                ON dp.politician_id = tp.id AND dp.role = 'subject'
           JOIN documents d
                ON d.id = dp.document_id
                AND d.reviewed_at IS NULL
                AND d.scraped_at >= ?
                AND d.platform != 'vestnesis'
           WHERE {queue_politician_sql()}
           GROUP BY tp.id, tp.name, tp.party, tp.role, tp.relationship_type
           HAVING doc_count > 0
           ORDER BY doc_count DESC""",
        (cutoff,),
    ).fetchall()

    result: dict[int, dict] = {r["id"]: dict(r) for r in rows}

    # OTRĀ JOSLA (2026-08-04, junction inversijas plāns § 5): citētie
    # `mentioned` runātāji. Doks, kur pid ir tikai 'mentioned', bet detektors
    # (src/quoted_speaker.py) viņu atzīmē kā vienīgo citēto runātāju, pirmajā
    # joslā neienāk nekad — un `reviewed_at` to maskē uz mūžu, tiklīdz subject
    # slots doku apstrādājis. Josla filtrē pēc per-pāra `extracted_at IS NULL`
    # un `reviewed_at` APZINĀTI neskatās. Scope predikāts (relay/inactive
    # izslēgšana) tas pats, kas pirmajai joslai.
    lane_pairs = pending_quoted_mentioned(db, days=days)
    if lane_pairs:
        lane_counts: dict[int, int] = {}
        for p in lane_pairs:
            lane_counts[p["politician_id"]] = lane_counts.get(p["politician_id"], 0) + 1
        ph = ",".join("?" for _ in lane_counts)
        allowed = {
            r["id"]: r for r in db.execute(
                f"""SELECT tp.id, tp.name, tp.party, tp.role, tp.relationship_type,
                          (SELECT MAX(created_at) FROM analyses
                           WHERE opponent_id = tp.id) AS last_analyzed
                   FROM tracked_politicians tp
                   WHERE tp.id IN ({ph}) AND {queue_politician_sql("tp.id", "NULL")}""",
                list(lane_counts),
            ).fetchall()
        }
        for lane_pid, cnt in lane_counts.items():
            if lane_pid not in allowed:
                continue
            if lane_pid in result:
                result[lane_pid]["doc_count"] += cnt
                result[lane_pid]["mentioned_doc_count"] = cnt
            else:
                entry = dict(allowed[lane_pid])
                entry["doc_count"] = cnt
                entry["mentioned_doc_count"] = cnt
                result[lane_pid] = entry

    db.close()
    return sorted(result.values(), key=lambda e: e["doc_count"], reverse=True)


_CONTEXT_LABELS = {
    "quote": "Citē",
    "reply": "Atbild",
    "reply_root": "Sarunas sākums",
}


def format_tweet_context(context_json: str | None) -> str | None:
    """Extractor-only view of ``documents.context_json`` (2026-11-10).

    One ``[Atbild @x: …]`` / ``[Citē @x: …]`` / ``[Sarunas sākums @x: …]``
    line per item. It is READ-ONLY context: ``quote`` and ``support`` come
    from ``content`` only — the ``support`` gate checks ``title + content``
    and refuses anything from here (``.claude/agents/claim-extractor.md``).
    """
    if not context_json:
        return None
    try:
        items = json.loads(context_json)
    except (TypeError, ValueError):
        return None
    lines = []
    for c in items if isinstance(items, list) else []:
        label = _CONTEXT_LABELS.get(c.get("kind"))
        if label and c.get("author") and c.get("text"):
            lines.append(f"[{label} @{c['author']}: {c['text']}]")
    return "\n".join(lines) or None


def _attach_context(d: dict) -> None:
    """Replace the raw ``context_json`` column with the extractor view."""
    ctx = format_tweet_context(d.pop("context_json", None))
    if ctx:
        d["context"] = ctx


def get_claim_source(claim_id: int) -> dict | None:
    """The source a claim is JUDGED against, as the extractor saw it.

    For readers that check a stored claim against its document —
    ``@stance-checker``, ``@devils-advocate``, the NEEDS_REVIEW resolution
    (``/dienas-rutina`` 2c): ``{claim_id, document_id, source_url, title,
    content}`` plus ``context`` when the tweet replies to or quotes another
    one. ``context`` is read-only: quote/support come only from
    ``title + content``. None when the claim or its document is missing.
    """
    db = get_db()
    try:
        row = db.execute(
            """SELECT c.id AS claim_id, d.id AS document_id, d.source_url,
                      d.title, d.content, d.context_json
               FROM claims c JOIN documents d ON d.id = c.document_id
               WHERE c.id = ?""",
            (claim_id,),
        ).fetchone()
    finally:
        db.close()
    if row is None:
        return None
    d = dict(row)
    _attach_context(d)
    return d


def get_politician_documents(
    pid: int, days: int = 1, max_results: int = 20
) -> list[dict]:
    """Return recent documents for a politician as structured dicts.

    Each entry: {id, content, source_url, source_domain, platform, language,
                 scraped_at, word_count, is_auto_caption}
    Content is truncated to ~2000 words if very long. A tweet that quotes or
    replies to another tweet also carries ``context`` (``format_tweet_context``)
    — read-only, never a source for ``quote``/``support``.

    When the pending queue holds MORE than ``max_results`` docs, the cut is
    reported instead of silent: stderr gets a warning and every returned doc
    carries ``queue_total`` (the real queue size). The 2026-08-03 LB case cut
    the operator's #1-priority doc as the 21st of 21 with no signal at all.
    """
    db = get_db()
    cutoff = lv_cutoff(days)

    # platform='vestnesis' filtered out — see get_pending_politicians comment
    # for why (announcement class) and for the report that compensates it
    # (`src.routine.vestnesis_acts_for`). Note the asymmetry: this function is
    # PID-EXPLICIT, so the filter here only stops a vestnesis doc arriving as a
    # side effect of asking for a politician's day. A doc named by the routine
    # report is reached by doc id, not through this queue.
    queue_sql = """FROM documents d
           JOIN document_politicians dp ON dp.document_id = d.id
           WHERE dp.politician_id = ? AND d.scraped_at >= ?
           AND d.reviewed_at IS NULL
           AND d.platform != 'vestnesis'
           AND dp.role = 'subject'"""
    queue_total = db.execute(
        f"SELECT COUNT(*) {queue_sql}", (pid, cutoff)
    ).fetchone()[0]
    rows = db.execute(
        f"""SELECT d.id, d.content, d.source_url, d.source_domain, d.platform, d.language,
                  d.scraped_at, d.published_at, d.word_count, d.is_auto_caption, dp.role,
                  d.context_json
           {queue_sql}
           ORDER BY d.scraped_at DESC LIMIT ?""",
        (pid, cutoff, max_results),
    ).fetchall()

    docs = []
    for r in rows:
        d = dict(r)
        _attach_context(d)
        # Truncate very long content
        content = d.get("content", "")
        if content and len(content.split()) > 2000:
            words = content.split()
            d["content"] = " ".join(words[:2000])
            d["truncated"] = True
            d["total_words"] = len(words)
        docs.append(d)

    # OTRĀ JOSLA (2026-08-04, junction inversijas plāns § 5): citētie
    # `mentioned` runātāji ar `extracted_at IS NULL`. `reviewed_at` šeit
    # APZINĀTI netiek skatīts — dokumenta-līmeņa zīmogs ir tieši tas, kas šo
    # klasi maskēja (sk. src/quoted_speaker.py). Subject joslas vaicājums
    # augstāk paliek neizmainīts.
    subject_ids = {d["id"] for d in docs}
    lane_pairs = pending_quoted_mentioned(db, days=days, pid=pid)
    lane_ids = [
        p["document_id"] for p in lane_pairs
        if p["document_id"] not in subject_ids
    ]
    lane_total = len(lane_ids)
    budget = max(0, max_results - len(docs))
    take = lane_ids[:budget]
    if take:
        ph = ",".join("?" for _ in take)
        lane_rows = db.execute(
            f"""SELECT d.id, d.content, d.source_url, d.source_domain,
                      d.platform, d.language, d.scraped_at, d.published_at,
                      d.word_count, d.is_auto_caption, 'mentioned' AS role,
                      d.context_json
               FROM documents d WHERE d.id IN ({ph})
               ORDER BY d.scraped_at DESC""",
            take,
        ).fetchall()
        for r in lane_rows:
            d = dict(r)
            _attach_context(d)
            content = d.get("content", "")
            if content and len(content.split()) > 2000:
                words = content.split()
                d["content"] = " ".join(words[:2000])
                d["truncated"] = True
                d["total_words"] = len(words)
            d["quoted_mentioned_lane"] = True
            docs.append(d)

    total_pending = queue_total + lane_total
    if total_pending > len(docs):
        print(
            f"WARNING get_politician_documents(pid={pid}): queue holds "
            f"{total_pending} docs, returning only {len(docs)} "
            f"(max_results={max_results}) — the cut docs stay pending; "
            f"re-run or raise max_results.",
            file=sys.stderr,
        )
        for d in docs:
            d["queue_total"] = total_pending

    db.close()
    return docs


def get_existing_claims(
    pid: int,
    days: int = 90,
    claim_types: Optional[tuple[str, ...]] = ("position", "commentary"),
    stated_around: str | None = None,
) -> list[dict]:
    """Return recent claims for a politician (feeds extractor-agent context).

    Each entry: {id, topic, stance, quote, confidence, salience, stated_at,
    source_url, claim_type}

    ``claim_types`` filters the returned rows by ``claim_type``. The default
    ``("position", "commentary")`` EXCLUDES ``saeima_vote``: the ~520k-row
    Saeima vote corpus (2026-05-27 bulk import) all has ``created_at`` inside
    any reasonable ``days`` window, so vote-heavy politicians would otherwise
    return thousands of rows (~98% vote noise) into every claim-extractor
    subagent's context. Contradiction detection against votes runs separately
    via ``search_similar_claims`` with its own ``claim_type_filter`` — this
    function only supplies the "what do we already know" context list. Pass
    ``claim_types=None`` to return ALL claim types (legacy behavior).

    ``stated_around`` (ISO date/datetime — the article's date) replaces the
    ``created_at`` window with ``stated_at`` within ±5 days of it; ``days`` is
    then ignored. This is the extractor's same-event duplicate check: a claim
    backfilled today about a May event has a fresh ``created_at`` but a May
    ``stated_at``, so the ``created_at`` window both misses same-event claims
    stored long ago and floods the list with unrelated recent ones.
    """
    db = get_db()

    sql = (
        "SELECT id, topic, stance, quote, confidence, salience, stated_at, "
        "source_url, claim_type "
        "FROM claims WHERE opponent_id = ? "
    )
    params: list = [pid]
    if stated_around is not None:
        sql += "AND ABS(julianday(stated_at) - julianday(?)) <= 5"
        params.append(stated_around)
    else:
        sql += "AND created_at >= ?"
        params.append(lv_cutoff(days))
    if claim_types is not None:
        placeholders = ",".join("?" for _ in claim_types)
        sql += f" AND claim_type IN ({placeholders})"
        params.extend(claim_types)
    sql += " ORDER BY stated_at DESC, created_at DESC"

    rows = db.execute(sql, params).fetchall()

    db.close()
    return [dict(r) for r in rows]


# Gandrīz-dublikāta slieksnis `claim_vectors` attālumam (sqlite-vec vec0
# noklusējums = L2 uz normalizētiem e5-small vektoriem — tas pats skaitlis, ko
# atdod `search_similar_claims`). Kalibrēts 2026-09-24 ar
# `scripts/calibrate_dup_threshold.py`:
#   pozitīvie (backfill 1. partijas dublikāti, 10 pāri; dzēstā puse iegulta no
#     rollback faila): 0.2590 0.2751 0.3131 0.3751 0.3868 0.3969 | 0.4046
#     0.4241 0.4308 0.4695;
#   negatīvie (40 pāri: 30 nejauši ar citu tēmu 0.4613–0.6138, 10 tās pašas
#     tēmas ar citu nostāju 0.3995–0.4495): tuvākais 0.3995;
#   θ = 0.398 → recall 6/10 = 60 %, FP 0/40 (10 pāri, ne neatkarīgi: #18230
#     ir divos pāros; vektori atjaunoti no rollback teksta). Rezerve līdz tuvākajam
#     negatīvajam ir tikai 0.0015 — tāpēc vārts ir TIKAI ziņojošs.
#   Robežgadījumi (θ izvēlē neiekļauti): #718086↔#718085 0.3680 (zem θ),
#     #718081↔#718013 0.4366 (virs θ).
#   Bāzes biežums: 38 no 726 claims kopš 2026-09-10 (5,2 %) ar kaimiņu ≤ θ;
#     roku lasījumā aptuveni 3 no 5 ir tas pats notikums vai tā pati nostāja.
DUP_DISTANCE_MAX: float = 0.398


def _nearest_position_claim(
    db,
    *,
    opponent_id: int,
    claim_id: int,
    stated_at: str,
    embedding_bytes: bytes,
    exclude_ids: list[int],
):
    """Tuvākais tā paša politiķa `position` claim ar `stated_at` ±5 d.

    Tas pats vec0 k-NN ceļš, ko `db.search_similar_claims` (filtrs iebīdīts
    `claim_id IN (subquery)`, tāpēc k=1 ir budžets tikai šī politiķa logā).
    Atgriež rindu (claim_id, distance, stated_at) vai None.
    """
    import sqlite_vec

    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)

    excluded = [claim_id, *exclude_ids]
    placeholders = ",".join("?" for _ in excluded)
    return db.execute(
        f"""SELECT cv.claim_id, cv.distance, c.stated_at
            FROM claim_vectors cv JOIN claims c ON c.id = cv.claim_id
            WHERE cv.embedding MATCH ? AND k = 1
              AND cv.claim_id IN (
                  SELECT id FROM claims
                  WHERE opponent_id = ? AND claim_type = 'position'
                    AND id NOT IN ({placeholders})
                    AND ABS(julianday(stated_at) - julianday(?)) <= 5)
            ORDER BY cv.distance""",
        (embedding_bytes, opponent_id, *excluded, stated_at),
    ).fetchone()


def save_analysis(
    pid: int,
    analysis_date: str,
    sentiment: float,
    topics: list[str],
    quotes: list[str],
    brief: str,
    confidence: float,
    claims: Optional[list[dict]] = None,
    position_shifts: Optional[dict] = None,
    empty_doc_ids: Optional[list[int]] = None,
) -> dict:
    """Store analysis + claims + detect contradictions. Single call to do it all.

    Args:
        pid: politician ID
        analysis_date: ISO date string (e.g. "2026-03-26")
        sentiment: deprecated — always pass 0.0 (sentiment analysis removed)
        topics: list of key topic strings
        quotes: list of notable quote strings
        brief: markdown analysis text
        confidence: 0.0 to 1.0
        claims: list of claim dicts, each with keys:
            document_id, topic, stance, quote (optional), confidence, reasoning,
            salience, source_url (optional)
        position_shifts: optional dict of position changes
        empty_doc_ids: optional list of document IDs the analyst looked at
            but judged empty (ceremonial, duplicate, off-topic, third-party
            only). These are marked reviewed alongside claim-bearing docs,
            which prevents them from reappearing in the backlog on the next
            routine run. Required whenever the analyst wants to say "I read
            this doc and there is nothing to extract"; previously the daily-
            routine docs suggested `save_analysis(claims=[])` for that case,
            but the old code never actually marked anything reviewed without
            a claims entry (2026-04-10 backlog audit finding).

    Returns:
        dict with analysis_id, claim_ids, contradiction_ids, failures,
        and status ("success" | "partial")

    Raises:
        RuntimeError: if the interpreter cannot embed claims. Deliberately the
            FIRST thing this function does, before any claim-count branch —
            the failure mode being closed is a zero-claim call quietly
            succeeding in an environment where a claim-bearing call could not.
            See src.preflight.ensure_analysis_env.
    """
    ensure_analysis_env()

    # Store the analysis
    analysis_json = json.dumps({
        "sentiment_score": sentiment,
        "key_topics": topics,
        "notable_quotes": quotes,
        "position_shifts": position_shifts,
        "brief_markdown": brief,
        "confidence": confidence,
    }, ensure_ascii=False)

    failures: list[dict] = []
    claim_ids: list[int] = []
    # claim_id -> index of the batch entry that first produced it, so a second
    # entry collapsing onto the same id can be reported (see silent_dedup).
    seen_claim_ids: dict[int, int] = {}
    contradiction_ids: list[int] = []
    analysis_id = None

    # Collect document IDs to mark reviewed: any doc that contributed a claim,
    # plus any doc the caller explicitly flagged as empty. The old code only
    # collected from claims, so docs judged "ceremonial" reappeared in the
    # backlog every day — the 2026-04-10 audit traced the bogus 209 "backlog"
    # to this.
    reviewed_doc_ids: set[int] = set()
    refused_doc_ids: set[int] = set()
    stored_doc_ids: set[int] = set()
    # Saeimas stenogramma: atteikums vai T2 sadursme pāri NEzīmogo arī tad, ja
    # cita tā runātāja pozīcija glabāta (docs/plans/2026-11-30-stenogrammas-…).
    held_doc_ids: set[int] = set()
    if claims:
        reviewed_doc_ids.update(
            c["document_id"] for c in claims if c.get("document_id")
        )
    if empty_doc_ids:
        reviewed_doc_ids.update(int(d) for d in empty_doc_ids)

    # S10 atomicity: own a single connection and wrap the whole analysis +
    # claims + reviewed-docs update in one transaction. If anything raises
    # mid-batch, the ``with db:`` context manager rolls back and no half-saved
    # state persists. Individual claim-level skips (missing source_url,
    # store_claim returning status='error') are recorded in ``failures`` and
    # do NOT raise — they remain best-effort drops so one bad claim doesn't
    # nuke the whole batch. The transaction rollback only triggers on truly
    # unexpected exceptions (DB lock timeout, schema error, disk full, etc.)
    # that would otherwise leave mixed state across analyses/claims/documents.
    db = get_db()
    try:
        # Precompute claim embeddings BEFORE the write transaction. store_claim
        # otherwise computes an e5-small embedding (100ms-10s) per claim UNDER
        # the single ``with db:`` write lock held across the whole batch,
        # summing N embedding costs into the lock-hold window and blowing past
        # the 30s busy_timeout under parallel extraction fan-out ("database is
        # locked"). The connection is open here but no transaction has begun,
        # so no lock is held. Inside the try so a malformed claim dict (missing
        # topic/stance) still returns the structured status="failed" response
        # instead of raising. The embedded text MUST be byte-identical to
        # db.store_claim's internal computation, which embeds
        # ``f"{topic}: {stance}"`` where ``topic`` has already passed through
        # normalize_topic (applied in tools.store_claim) and the pydantic Claim
        # model. The Claim model does NOT transform topic/stance (no
        # validators, no str-strip config), so replicating the normalization is
        # sufficient. Precomputed here so slow embedding work happens OUTSIDE
        # the held SQLite write transaction (see db.store_claim docstring).
        precomputed_embeddings: list[bytes] = []
        if claims:
            for c in claims:
                norm_topic = normalize_topic(c["topic"])
                precomputed_embeddings.append(
                    _float_list_to_bytes(embed_text(f"{norm_topic}: {c['stance']}"))
                )

        with db:
            # Robeža "jaunam" claim: store_claim ir idempotents, tāpēc
            # atkārtots izsaukums atdod esošu id — tam dublikātu pārbaudi
            # nedara (tas nav jauns ieraksts).
            pre_call_max_id = db.execute(
                "SELECT COALESCE(MAX(id), 0) FROM claims"
            ).fetchone()[0]
            analysis_result = json.loads(
                store_analysis(pid, analysis_date, analysis_date, analysis_json, db=db)
            )
            analysis_id = analysis_result.get("analysis_id")
            if analysis_id is None:
                err = analysis_result.get("message", "unknown store_analysis error")
                failures.append({
                    "type": "store_analysis_failed",
                    "opponent_id": pid,
                    "analysis_date": analysis_date,
                    "error": err,
                })
                print(
                    f"[save_analysis] store_analysis failed for pid={pid} "
                    f"date={analysis_date}: {err}",
                    file=sys.stderr,
                )

            if claims:
                # Always derive source_url from the claim's document — never
                # trust the caller's source_url field. Earlier extractor
                # sessions occasionally passed hallucinated or truncated URLs
                # (e.g. profile URL instead of status URL, scheme-stripped
                # paths, fake status IDs ending in zeros), which caused 121
                # claim/document URL drifts in production. The document is
                # the authoritative source — its URL was set at ingest time
                # and is stable. See post-launch debt resolution log.
                doc_url_cache: dict[int, str | None] = {}
                doc_text_cache: dict[int, str] = {}
                # doc_id → (šī runātāja fragmenti, sēdes diena) — tikai stenogrammai
                transcript_cache: dict[int, tuple[list[str], str | None]] = {}
                pol_row = db.execute(
                    "SELECT name FROM tracked_politicians WHERE id = ?", (pid,)
                ).fetchone()
                politician_name = pol_row["name"] if pol_row else None

                for idx, c in enumerate(claims):
                    doc_id = c["document_id"]
                    if doc_id not in doc_url_cache:
                        row = db.execute(
                            "SELECT source_url, title, content, platform FROM documents WHERE id = ?",
                            (doc_id,),
                        ).fetchone()
                        doc_url_cache[doc_id] = row["source_url"] if row else None
                        doc_text_cache[doc_id] = (
                            f"{row['title'] or ''}\n\n{row['content'] or ''}" if row else ""
                        )
                        if row and row["platform"] == "vestnesis":
                            # vestnesis velk httpx/trafilatura — importē tikai šeit
                            from src.vestnesis import assign_turns, is_saeima_transcript, sitting_day
                            if is_saeima_transcript(row["title"], row["content"]):
                                by_pid, _ = assign_turns(db, row["content"], sitting_day(row["title"]))
                                transcript_cache[doc_id] = (
                                    [p for t in by_pid.get(pid, []) for p in t.passages],
                                    sitting_day(row["title"]),
                                )
                    source_url = doc_url_cache[doc_id]
                    transcript = transcript_cache.get(doc_id)

                    if not source_url:
                        # Skip claims without any source URL — record as a
                        # failure so callers see that the claim was dropped
                        # instead of silently losing it in claim_ids.
                        failures.append({
                            "type": "missing_source_url",
                            "opponent_id": pid,
                            "document_id": doc_id,
                            "topic": c.get("topic"),
                            "error": "document has no source_url; claim dropped",
                        })
                        print(
                            f"[save_analysis] dropping claim pid={pid} "
                            f"doc={doc_id} topic={c.get('topic')!r}: "
                            f"document has no source_url",
                            file=sys.stderr,
                        )
                        continue

                    # support vārti (2026-09-30, src/support.py): pozīcijas
                    # pamatojumam jābūt burtiski ŠĪ dokumenta tekstā. Atteikums
                    # ir ziņots, ne kluss; doks netiek zīmogots kā izskatīts,
                    # ja tam nekas netika saglabāts (sk. refused_doc_ids).
                    if c.get("claim_type", "position") == "position":
                        if transcript is not None:
                            # Stenogramma: tikai TĀ runātāja vārdi; bez atkāpes uz visu doku.
                            from src.vestnesis import check_speaker_words
                            s_fail, s_detail = (
                                ("transcript_without_sitting_day",
                                 "sitting day not parseable from the transcript title")
                                if transcript[1] is None else
                                check_speaker_words(transcript[0], c.get("support"), c.get("quote"))
                            )
                        else:
                            s_fail, s_detail = check_support(
                                c.get("support"), doc_text_cache.get(doc_id)
                            )
                        if s_fail:
                            if transcript is not None:
                                held_doc_ids.add(doc_id)
                            failures.append({
                                "type": s_fail,
                                "opponent_id": pid,
                                "document_id": doc_id,
                                "topic": c.get("topic"),
                                "stance": c.get("stance"),
                                "error": s_detail,
                                "hint": (
                                    "Copy the fragment verbatim from THIS "
                                    "document; if the stance rests on text "
                                    "that is not there, fix the stance."
                                ),
                            })
                            refused_doc_ids.add(doc_id)
                            print(
                                f"[save_analysis] {s_fail} pid={pid} doc={doc_id} "
                                f"topic={c.get('topic')!r}: {s_detail}",
                                file=sys.stderr,
                            )
                            continue

                        # Stance garuma vārti (2026-11-20): glabātu stance
                        # atkārtota saglabāšana nemaina (first-write-wins), un
                        # 10.–19.11. 7 no 134 labotajām stance bija >45 vārdi —
                        # tās labošana prasīja papildu QR kārtas. Atsaka pirms
                        # glabāšanas, lai aģents saīsina un saglabā vēlreiz.
                        n_words = stance_too_long(c.get("stance"))
                        if n_words:
                            failures.append({
                                "type": "stance_too_long",
                                "opponent_id": pid,
                                "document_id": doc_id,
                                "topic": c.get("topic"),
                                "stance": c.get("stance"),
                                "error": f"stance has {n_words} words (max {STANCE_MAX_WORDS})",
                                "hint": (
                                    "Shorten the stance to one sentence of at "
                                    "most 45 words and save it again. Do not "
                                    "split it into two claims on the same topic "
                                    "(T2 merge)."
                                ),
                            })
                            refused_doc_ids.add(doc_id)
                            if transcript is not None:
                                held_doc_ids.add(doc_id)
                            print(
                                f"[save_analysis] stance_too_long pid={pid} doc={doc_id} "
                                f"topic={c.get('topic')!r}: {n_words} words",
                                file=sys.stderr,
                            )
                            continue

                    reasoning = c.get("reasoning", "")
                    marker = _indirect_marker_in(reasoning, politician_name)
                    if marker:
                        # Prepend NEEDS_REVIEW tag so @quality-reviewer sees
                        # the flag during triage; do not drop the claim — a
                        # false-positive hard-drop would kill legitimate
                        # saves where "netiešs citāts" just describes the
                        # quote path. See DIAGNOSTIC_SUMMARY.md.
                        reasoning = (
                            f"NEEDS_REVIEW: reasoning contains indirect-reference "
                            f"phrase {marker!r}; verify subject politician is "
                            f"actually the speaker before publishing. "
                            f"Original reasoning: {reasoning}"
                        )
                        print(
                            f"[save_analysis] indirect-reference gate tripped "
                            f"pid={pid} doc={doc_id} marker={marker!r}",
                            file=sys.stderr,
                        )

                    # Paywall ievads (claim-extractor § 4 šaubu pazīme): pozīcija
                    # balstās tikai uz bezmaksas daļu. Nebloķē — atzīmē pārskatei
                    # (līdz 2026-11-10 23 no 51 šādām pozīcijām bija confidence > 0,6).
                    paywall = (
                        paywall_marker(doc_text_cache.get(doc_id))
                        if c.get("claim_type", "position") == "position" else None
                    )
                    if paywall and "NEEDS_REVIEW" not in reasoning:
                        reasoning = (
                            f"NEEDS_REVIEW: paywall stub — source text is only the "
                            f"free preview ({paywall!r}). Original reasoning: {reasoning}"
                        )

                    claim_result = json.loads(store_claim(
                        opponent_id=pid,
                        document_id=c["document_id"],
                        topic=c["topic"],
                        stance=c["stance"],
                        quote=c.get("quote"),
                        confidence=c.get("confidence", 0.5),
                        reasoning=reasoning,
                        salience=c.get("salience", 0.5),
                        source_url=source_url,
                        # Stenogrammai `stated_at` = sēdes diena kā noteikums, ne
                        # rezerve: 101 kļūdainajai rindai datums bija dots (2026-11-22).
                        stated_at=(transcript[1] if transcript and transcript[1]
                                   else c.get("stated_at")),
                        claim_type=c.get("claim_type", "position"),
                        speaker_id=c.get("speaker_id"),
                        party_id=c.get("party_id"),
                        embedding_bytes=precomputed_embeddings[idx],
                        db=db,
                    ))
                    new_claim_id = claim_result.get("claim_id")
                    if new_claim_id:
                        stored_doc_ids.add(doc_id)
                        # Silent idempotency merge (trap T2, Data Contract #3).
                        # store_claim is idempotent on
                        # (opponent_id, source_url, topic) and is first-write-
                        # wins, so a document carrying several DISTINCT stances
                        # in one topic collapses them into the first claim: the
                        # second stance is discarded, store_claim reports
                        # success, and ``failures`` stays empty. The only trace
                        # was a repeated id inside ``claim_ids`` — which nobody
                        # reads. Observed repeatedly (06-17/06-18: Vītols,
                        # Krusts, Rokpelnis, Abu Meri, Tāvars).
                        #
                        # A repeat WITHIN this batch is the loss signal. An id
                        # that merely already existed before the call is normal
                        # idempotence (a re-run of the same day) and is not
                        # reported.
                        first_idx = seen_claim_ids.get(new_claim_id)
                        if first_idx is not None:
                            if transcript is not None:
                                held_doc_ids.add(doc_id)
                            first = claims[first_idx]
                            failures.append({
                                "type": "silent_dedup",
                                "opponent_id": pid,
                                "claim_id": new_claim_id,
                                "document_id": doc_id,
                                "topic": c["topic"],
                                "source_url": source_url,
                                "kept_stance": first["stance"],
                                "dropped_stance": c["stance"],
                                "hint": (
                                    "Two distinct stances collapsed onto one "
                                    "claim via the (opponent_id, source_url, "
                                    "topic) key. Differentiate the topic or "
                                    "consolidate the stances deliberately, "
                                    "then verify stored-count == intended-count."
                                ),
                            })
                            print(
                                f"[save_analysis] silent_dedup pid={pid} "
                                f"claim_id={new_claim_id} topic={c['topic']!r}: "
                                f"stance {idx + 1} collapsed onto stance "
                                f"{first_idx + 1}",
                                file=sys.stderr,
                            )
                        else:
                            seen_claim_ids[new_claim_id] = idx

                        # Gandrīz-dublikāts (tikai ziņo, nekad nebloķē): tas
                        # pats politiķis, cits avots, tas pats notikums —
                        # idempotences atslēga to nenoķer (cits source_url).
                        # Kļūda šeit nedrīkst sabojāt transakciju: izdrukā un
                        # turpina.
                        if (
                            new_claim_id > pre_call_max_id
                            and first_idx is None
                            and c.get("claim_type", "position") == "position"
                        ):
                            try:
                                own = db.execute(
                                    "SELECT stated_at FROM claims WHERE id = ?",
                                    (new_claim_id,),
                                ).fetchone()
                                near = None
                                if own and own["stated_at"]:
                                    near = _nearest_position_claim(
                                        db,
                                        opponent_id=pid,
                                        claim_id=new_claim_id,
                                        stated_at=own["stated_at"],
                                        embedding_bytes=precomputed_embeddings[idx],
                                        # Šī paša izsaukuma iepriekšējie claims
                                        # tiek salīdzināti apzināti: dublikāti
                                        # var nākt arī no viena izsaukuma.
                                        exclude_ids=[],
                                    )
                                if near is not None and near["distance"] <= DUP_DISTANCE_MAX:
                                    failures.append({
                                        "type": "possible_duplicate",
                                        "opponent_id": pid,
                                        "claim_id": new_claim_id,
                                        "similar_claim_id": near["claim_id"],
                                        "distance": float(near["distance"]),
                                        "stated_at": own["stated_at"],
                                        "similar_stated_at": near["stated_at"],
                                        "hint": (
                                            "Stored, not blocked. Same politician, "
                                            "stated_at within ±5 days, near-identical "
                                            "stance vector. Read both: if it is the "
                                            "same statement from another source, "
                                            "delete one (paired rollback); if it is "
                                            "a distinct position, leave both."
                                        ),
                                    })
                                    print(
                                        f"[save_analysis] possible_duplicate "
                                        f"pid={pid} claim_id={new_claim_id} ~ "
                                        f"#{near['claim_id']} "
                                        f"distance={near['distance']:.4f}",
                                        file=sys.stderr,
                                    )
                            except Exception as dup_err:  # noqa: BLE001
                                print(
                                    f"[save_analysis] possible_duplicate check "
                                    f"skipped pid={pid} claim_id={new_claim_id}: "
                                    f"{dup_err}",
                                    file=sys.stderr,
                                )

                        # Citāts nogriezts izteikuma vidū (claim-extractor § 3
                        # q4; kritēriji — quote_end_mismatch). Tikai ziņo. Tikai
                        # jaunam claim: idempotentā atkārtojumā glabātais
                        # citāts ir pirmais, nevis šī izsaukuma `quote`.
                        cut = (
                            quote_end_mismatch(c.get("quote"), doc_text_cache.get(doc_id))
                            if new_claim_id > pre_call_max_id and first_idx is None
                            and c.get("claim_type", "position") == "position"
                            else None
                        )
                        if cut is not None:
                            failures.append({
                                "type": "quote_end_mismatch",
                                "opponent_id": pid,
                                "claim_id": new_claim_id,
                                "document_id": doc_id,
                                "topic": c.get("topic"),
                                "quote_end": c["quote"].rstrip()[-30:],
                                "detail": cut,
                                "hint": (
                                    "Stored, not blocked. The speaker's "
                                    "utterance goes on after the quote "
                                    "(detail): the quote is cut mid-sentence. "
                                    "Re-saving cannot change a stored quote "
                                    "(first-write-wins): name claim_id + detail "
                                    "in the report for the orchestrator."
                                ),
                            })
                            print(
                                f"[save_analysis] quote_end_mismatch pid={pid} "
                                f"claim_id={new_claim_id} source continues {cut!r}",
                                file=sys.stderr,
                            )

                        if paywall and new_claim_id > pre_call_max_id and first_idx is None:
                            failures.append({
                                "type": "paywall_stub",
                                "opponent_id": pid,
                                "claim_id": new_claim_id,
                                "document_id": doc_id,
                                "marker": paywall,
                                "hint": (
                                    "Stored, marked NEEDS_REVIEW, not blocked. "
                                    "The document is a paywall preview: keep "
                                    "confidence <= 0.6 and make sure the stance "
                                    "rests only on the visible text."
                                ),
                            })
                            print(
                                f"[save_analysis] paywall_stub pid={pid} "
                                f"claim_id={new_claim_id} doc={doc_id}",
                                file=sys.stderr,
                            )

                        # Atruna nomesta (Šnores klase): `support` saka «ja …»,
                        # «varētu», «daļa», bet stance to nesaka. Tikai ziņo;
                        # tikai jaunam claim (glabātais stance ir pirmais).
                        if (
                            new_claim_id > pre_call_max_id
                            and first_idx is None
                            and c.get("claim_type", "position") == "position"
                        ):
                            try:
                                missing = dropped_qualifiers(c.get("support"), c.get("stance"))
                                if missing:
                                    failures.append({
                                        "type": "qualifier_dropped",
                                        "opponent_id": pid,
                                        "claim_id": new_claim_id,
                                        "qualifiers": missing,
                                        "hint": (
                                            "Stored, not blocked. The support "
                                            "contains a qualifier the stance lacks "
                                            "(condition / possibility / part). "
                                            "Re-read the source: if the stance "
                                            "turned a conditional or partial "
                                            "statement into a flat one, it is "
                                            "wrong. Re-saving cannot change a "
                                            "stored stance (first-write-wins): "
                                            "name claim_id + qualifiers in the "
                                            "report for the orchestrator. If the "
                                            "qualifier does not change the "
                                            "meaning, leave it."
                                        ),
                                    })
                                    print(
                                        f"[save_analysis] qualifier_dropped pid={pid} "
                                        f"claim_id={new_claim_id} missing={missing}",
                                        file=sys.stderr,
                                    )
                            except Exception as q_err:  # noqa: BLE001
                                print(
                                    f"[save_analysis] qualifier_dropped check "
                                    f"skipped pid={pid} claim_id={new_claim_id}: "
                                    f"{q_err}",
                                    file=sys.stderr,
                                )

                        claim_ids.append(new_claim_id)
                    else:
                        # store_claim returned no claim_id — surface the
                        # error instead of silently dropping it. Prior to
                        # 2026-04-10 these failures were invisible to
                        # callers and only caught by post-hoc DB diffing.
                        err = claim_result.get("message", "unknown store_claim error")
                        if transcript is not None:
                            held_doc_ids.add(doc_id)
                        failures.append({
                            "type": "store_claim_failed",
                            "opponent_id": pid,
                            "document_id": doc_id,
                            "topic": c.get("topic"),
                            "error": err,
                        })
                        print(
                            f"[save_analysis] store_claim failed pid={pid} "
                            f"doc={doc_id} topic={c.get('topic')!r}: {err}",
                            file=sys.stderr,
                        )

            # Mark processed documents (inside the same transaction).
            #
            # Divi zīmogi ar atšķirīgu granularitāti (2026-08-04, junction
            # inversijas plāns):
            #  - `documents.reviewed_at` paliek DOKUMENTA līmenī un tiek likts
            #    TIKAI dokiem, kur analizētajam politiķim ir 'subject' junction
            #    rinda. Mentioned joslas apstrāde (citēts runātājs caur rindas
            #    otro joslu) doku zīmogot NEDRĪKST — citādi subject slots to
            #    pazaudētu, pirms vispār palaists: tā pati maskēšana, ko šis
            #    plāns noņem, tikai spoguļvirzienā. Blakusefekts: doks, kurā
            #    pid nav NEVIENAS junction rindas, reviewed_at vairs nesaņem —
            #    tas arī agrāk slēpa doku no CITU politiķu rindām.
            #  - `document_politicians.extracted_at` ir PĀRA līmenī un tiek
            #    likts katrai šī izsaukuma apstrādātajai (doks, pid) junction
            #    rindai — gan claims, gan empty iznākumā (nezīmogots tukšais
            #    doks mentioned joslā atgrieztos mūžīgi, T5).
            # Doks, kura VISAS pozīcijas atteica support vārti, nav izskatīts:
            # citādi tas pamestu rindu bez pozīcijas un bez pēdas (T5).
            reviewed_doc_ids -= refused_doc_ids - stored_doc_ids - set(
                int(d) for d in (empty_doc_ids or [])
            )
            # Stenogramma: jaukts iznākums (viena glabāta, otra atteikta vai
            # saplūdusi) pāri atstāj rindā — citādi atteiktā pozīcija pazūd.
            reviewed_doc_ids -= held_doc_ids
            if reviewed_doc_ids:
                doc_list = list(reviewed_doc_ids)
                placeholders = ",".join("?" for _ in doc_list)
                subject_docs = [
                    r["document_id"] for r in db.execute(
                        f"SELECT DISTINCT document_id FROM document_politicians "
                        f"WHERE politician_id = ? AND role = 'subject' "
                        f"AND document_id IN ({placeholders})",
                        [pid, *doc_list],
                    ).fetchall()
                ]
                if subject_docs:
                    mark_documents_reviewed(subject_docs, db=db)
                db.execute(
                    f"UPDATE document_politicians SET extracted_at = ? "
                    f"WHERE politician_id = ? AND extracted_at IS NULL "
                    f"AND document_id IN ({placeholders})",
                    [now_lv(), pid, *doc_list],
                )
        # ``with db:`` has committed at this point. If any exception bubbled
        # out of the block it has already rolled back the whole transaction
        # and ``failures`` / ``claim_ids`` from this call are no longer
        # persisted — the except clause below converts that to a structured
        # failure response.
    except Exception as e:
        # Catastrophic failure: DB write error, lock timeout, disk full, etc.
        # The ``with db:`` context already rolled back; we surface a single
        # structured failure and clear any IDs we thought we had (since they
        # were rolled back).
        print(
            f"[save_analysis] transaction rolled back for pid={pid} "
            f"date={analysis_date}: {e}",
            file=sys.stderr,
        )
        return {
            "status": "failed",
            "analysis_id": None,
            "claim_ids": [],
            "contradiction_ids": [],
            "failures": [
                *failures,
                {
                    "type": "transaction_rolled_back",
                    "opponent_id": pid,
                    "analysis_date": analysis_date,
                    "error": str(e),
                },
            ],
        }
    finally:
        db.close()

    return {
        "status": "partial" if failures else "success",
        "analysis_id": analysis_id,
        "claim_ids": claim_ids,
        "contradiction_ids": contradiction_ids,
        "failures": failures,
    }
