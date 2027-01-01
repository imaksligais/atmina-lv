"""Latvijas Vēstnesis (JL feed) two-stage fetcher.

The JL RSS at https://www.vestnesis.lv/feed/JL exposes only title+link+pubDate
per item; the body lives at /ta/id/<N>. This module fetches the feed,
parses act IDs out of the URLs, and pulls each detail page through
trafilatura.

Used by scripts/ingest_vestnesis.py — manual, idempotent ingest path.
"""

import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

import httpx
import trafilatura

JL_FEED_URL = "https://www.vestnesis.lv/feed/JL"
ACT_URL_RE = re.compile(r"vestnesis\.lv/ta/id/(\d+)")
DEFAULT_TIMEOUT = 30
USER_AGENT = "atmina-bot/1.0 (+https://atmina.lv)"

# Match signer lines like:
#   "Ministru prezidente: E. Siliņa"
#   "Klimata un enerģētikas ministrs K. Melnis"
#   "Valsts prezidents E. Rinkēvičs"
# Captures the I. Uzvārds form.
_SIGNER_RE = re.compile(
    r"(?:Valsts\s+prezident\w*|Saeimas\s+priekšsēdētāj\w*|"
    r"Ministru\s+prezident\w*|"
    r"[A-ZĀČĒĢĪĶĻŅŠŪŽ][\w-]+(?:\s+un\s+\w+)?\s+ministr\w*|"
    r"Tieslietu\s+ministr\w*)"
    r"\s*[:.]?\s*"
    r"([A-ZĀČĒĢĪĶĻŅŠŪŽ]\.\s*[A-ZĀČĒĢĪĶĻŅŠŪŽ][\wāčēģīķļņšūž-]+)",
    re.UNICODE,
)

# Saeimas stenogrammas runātāja rinda: «E. Jurēvics (JV).» viena pati rindā
# (doc 135704 u. c. 30 stenogrammas). Iniciālis vai vairāki («D. M. Daugavietis»,
# sakrīt pēc PIRMĀ) + viena vārda uzvārds (ar defisi: «A. Zariņa-Stūre») +
# etiķete iekavās + punkts rindas beigās. Etiķetei jābūt Saeimas frakcijai vai
# amatam (30 stenogrammās: frakcijas, «pie frakcijām nepiederošs deputāts»,
# ministri, parlamentārie sekretāri, Saeimas amati), un dokumentam jābūt
# stenogrammai (rinda «Sēdes vadītāj…»). «A. Bērziņš (SIA Test).» — nē.
_SPEAKER_RE = re.compile(
    r"^([A-ZĀČĒĢĪĶĻŅŠŪŽ])\.(?: [A-ZĀČĒĢĪĶĻŅŠŪŽ]\.)* ([A-ZĀČĒĢĪĶĻŅŠŪŽ][\w-]+) \(([^()\n]{1,80})\)\.[ \t\r]*$",
    re.MULTILINE | re.UNICODE,
)
_TRANSCRIPT_RE = re.compile(r"^Sēdes vadītāj", re.MULTILINE)
_SPEAKER_OFFICE_RE = re.compile(
    r"pie frakcijām nepiederoš|ministr|sekretār|priekšsēdētāj|prezident|tiesībsardz",
    re.IGNORECASE,
)


def _is_saeima_speaker_label(label: str) -> bool:
    from src.saeima.votes import FACTION_CELL_VALUES  # lazy: vestnesis must not pull saeima at import

    return label.strip() in FACTION_CELL_VALUES or bool(_SPEAKER_OFFICE_RE.search(label))


def extract_transcript_speakers(text: str) -> set[tuple[str, str]]:
    """Saeimas stenogrammas runātāju rindas → {(pirmais iniciālis, uzvārds)}.

    Tukšs, ja dokuments nav stenogramma vai etiķete nav frakcija/amats."""
    if not text or not _TRANSCRIPT_RE.search(text):
        return set()
    return {(m.group(1), m.group(2)) for m in _SPEAKER_RE.finditer(text)
            if _is_saeima_speaker_label(m.group(3))}


def fetch_jl_feed(max_age_days: int = 7, timeout: int = DEFAULT_TIMEOUT) -> list[dict]:
    """Fetch the JL RSS. Returns newest-first list of:
    {act_id, title, url, published_at}.
    """
    cutoff = datetime.now() - timedelta(days=max_age_days)
    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(timeout=timeout, headers=headers, follow_redirects=True) as client:
        resp = client.get(JL_FEED_URL)
        resp.raise_for_status()
        xml_text = resp.text

    # 2026-10-23: feed sāk ar "\n" pirms <?xml …?> — parseris to atsaka.
    root = ET.fromstring(xml_text.lstrip())
    items: list[dict] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date_str = item.findtext("pubDate")
        m = ACT_URL_RE.search(link)
        if not m:
            continue
        act_id = m.group(1)
        pub_dt = None
        if pub_date_str:
            try:
                pub_dt = parsedate_to_datetime(pub_date_str).replace(tzinfo=None)
                if pub_dt < cutoff:
                    continue
            except (ValueError, TypeError):
                pass
        items.append({
            "act_id": act_id,
            "title": title,
            "url": link,
            "published_at": pub_dt.isoformat() if pub_dt else None,
        })
    return items


def fetch_act_body(url: str, timeout: int = DEFAULT_TIMEOUT) -> str | None:
    """Fetch a single vestnesis act detail page. Returns plain-text body or None."""
    headers = {"User-Agent": USER_AGENT}
    try:
        with httpx.Client(timeout=timeout, headers=headers, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return None
            html = resp.text
    except httpx.HTTPError:
        return None
    body = trafilatura.extract(
        html, include_comments=False, include_tables=True, favor_recall=True
    )
    if not body or len(body) < 200:
        return None
    return body


def extract_signers(body: str) -> list[str]:
    """Extract distinct signer names ('I. Uzvārds' form) from act body."""
    seen: set[str] = set()
    out: list[str] = []
    for m in _SIGNER_RE.finditer(body):
        name = re.sub(r"\s+", " ", m.group(1).strip())
        if name not in seen:
            seen.add(name)
            out.append(name)
    return out


# ── Stenogramma pa runātājiem (docs/plans/archive/2026-11-30-stenogrammas-pa-runatajiem.md) ──
#
# Runas ROBEŽA ir plašāka par runātāja IDENTITĀTI: runu sāk arī rinda bez
# etiķetes «J. Skrastiņš. Paldies.» (3 628 rindas 40 stenogrammās), ar vairākiem
# iniciāļiem «D. M. Daugavietis.» (168) un ar divvārdu uzvārdu «H. Abu Meri
# (veselības ministrs).». Ja robežu neredz, teksts nonāk iepriekšējam runātājam.
# Punkts aiz uzvārda atšķir runu no virsraksta «I. Par valsts vērtspapīru …».

_UP = "A-ZĀČĒĢĪĶĻŅŠŪŽ"
_HEAD_START = rf"(?P<inits>[{_UP}]\.(?: [{_UP}]\.)*) (?P<surname>[{_UP}][\w-]+(?: [{_UP}][\w-]+){{0,2}})"
_HEAD_LABEL_RE = re.compile(rf"^{_HEAD_START} \((?P<label>[^()\n]{{1,80}})\)\.[ \t\r]*$")
_HEAD_INLINE_RE = re.compile(rf"^{_HEAD_START}\.(?: (?P<rest>\S.*)|[ \t\r]*)$")
# Frakcijas saīsinājums etiķetē («SV/AJ», «ST!»): `FACTION_CELL_VALUES` 15. Saeimas
# «SV/AJ» nav (`parties.short_name` = «SV-AJ»), tāpēc 17.11. sēdē bez šī noteikuma
# pazustu 20 runas. Tikai stenogrammas ceļā — ingest etiķešu vārti nav mainīti.
_FACTION_ABBR_RE = re.compile(rf"^[{_UP}]{{1,4}}(?:[/-][{_UP}]{{1,4}})?!?$")
_HEAD_BARE_RE = re.compile(rf"^(?P<inits>[{_UP}]\.(?: [{_UP}]\.)*) (?P<words>[{_UP}][\w-]+(?: [{_UP}][\w-]+){{0,2}})")
# Vienādiem iniciāļiem stenogramma raksta pilnu vārdu: «Irma Kalniņa (JV).» (mērīts
# 2026-11-30: 34 ar etiķeti + 107 bez tās, tikai Inese un Irma Kalniņa). Forma bez
# etiķetes ir robeža tikai, ja tas pats vārds šajā dokā jau bija ar etiķeti.
_FULL_START = rf"(?P<first>[{_UP}][a-zāčēģīķļņšūž]+) (?P<surname>[{_UP}][\w-]+(?: [{_UP}][\w-]+){{0,2}})"
_FULL_LABEL_RE = re.compile(rf"^{_FULL_START} \((?P<label>[^()\n]{{1,80}})\)\.[ \t\r]*$")
_FULL_INLINE_RE = re.compile(rf"^{_FULL_START}\.(?: (?P<rest>\S.*)|[ \t\r]*)$")
_CHAIR_RE = re.compile(r"^Sēdes vadītāj")
_TITLE_RE = re.compile(r"^Latvijas Republikas (?:\d{1,2}\. )?Saeimas")
# Zāles piezīmes iekavās — citu vārdi vai skaņas. Tās runu SADALA fragmentos
# (neizņem), lai `support`/`quote` paliek burtiski pret glabāto `content`.
_STAGE_RE = re.compile(
    r"\((?:Starpsauc|Aplaus|Smiekl|Zālē|Daži |Deputāt|Troksn|Pauz|Ar humoru|No zāles|Dzirdam)[^()]*\)")
_MONTHS = {"janvār": 1, "februār": 2, "mart": 3, "aprīl": 4, "maij": 5, "jūnij": 6,
           "jūlij": 7, "august": 8, "septembr": 9, "oktobr": 10, "novembr": 11, "decembr": 12}
_CONTEXT_CHARS = 400


@dataclass
class Turn:
    initial: str
    surname: str
    label: str | None
    form: str                      # 'label' | 'inline' | 'malformed'
    first: str | None = None       # pilns vārds («Irma»), ja galvene to dod
    passages: list[str] = field(default_factory=list)
    context: str = ""              # vadītāja bloks pirms runas — TIKAI konteksts
    committee_voice: bool = False  # pieteikums «… komisijas vārdā»


def is_saeima_transcript(title: str | None, content: str | None) -> bool:
    """Saeimas sēdes stenogramma — ne pašvaldības lēmums ar «Sēdes vadītāj»."""
    return bool(title and _TITLE_RE.match(title) and content and _TRANSCRIPT_RE.search(content))


# Rindas sākums: pirmā stenogramma, ko vecais ceļš neapstrādāja (141308, ielādēta
# 2026-10-23). Agrākās 30 apstrādāja pa dokiem; to pāri ir ārpus plāna tvēruma.
TRANSCRIPT_LANE_START = "2026-10-23"


def transcript_doc_sql(alias: str) -> str:
    """Tas pats, kas `is_saeima_transcript`, kā SQL nosacījums `documents` rindai *alias*."""
    return (f"({alias}.platform = 'vestnesis' "
            f"AND ({alias}.title LIKE 'Latvijas Republikas Saeimas%' OR {alias}.title LIKE 'Latvijas Republikas 1_. Saeimas%') "
            f"AND instr({alias}.content, 'Sēdes vadītāj') > 0)")


def pending_transcripts(db, since: str) -> list[dict]:
    """Stenogrammas (`scraped_at` >= *since*, LV, bet ne pirms `TRANSCRIPT_LANE_START`) ar neizlasītiem runātājiem.

    ``pending`` — runātāji ar saiti bez `extracted_at`; ``missing`` — runātāji bez
    saites (tos pieliek `plan_transcripts.py --link-missing`; cilvēka noņemtās saites
    neskaita); ``done`` — jau izlasītie.
    """
    out = []
    for doc_id, title, content in db.execute(
        f"SELECT d.id, d.title, d.content FROM documents d WHERE {transcript_doc_sql('d')} "
        "AND d.scraped_at >= ? ORDER BY d.id", (max(since, TRANSCRIPT_LANE_START),)
    ).fetchall():
        day = sitting_day(title)
        speakers = set(assign_turns(db, content, day)[0])
        linked: dict[int, bool] = {}
        for pid, stamp in db.execute(
            "SELECT politician_id, extracted_at FROM document_politicians WHERE document_id = ?", (doc_id,)
        ):
            linked[pid] = linked.get(pid, False) or stamp is not None
        removed = {r[0] for r in db.execute(
            "SELECT politician_id FROM document_politician_suppressions "
            "WHERE document_id = ? AND scope = 'pair' AND lifted_at IS NULL", (doc_id,))}
        pending = sorted(p for p in speakers if linked.get(p) is False)
        missing = sorted(speakers - set(linked) - removed)
        if pending or missing:
            out.append({"document_id": doc_id, "sitting_day": day, "pending": pending, "missing": missing,
                        "done": sum(1 for p in speakers if linked.get(p))})
    return out


def sitting_day(title: str | None) -> str | None:
    """Sēdes diena no virsraksta: PĒDĒJAIS datums (turpinājuma sēdes diena).
    Mērīts 2026-11-30: 40/40 stenogrammās virsraksta datums = galvenes datums."""
    ms = list(re.finditer(r"(\d{4})\. gada (\d{1,2})\. (\w+)", title or ""))
    if not ms:
        return None
    y, d, word = ms[-1].groups()
    mon = next((v for k, v in _MONTHS.items() if word.startswith(k)), None)
    return f"{y}-{mon:02d}-{int(d):02d}" if mon else None


def _passages(text: str) -> list[str]:
    return [p.strip() for p in _STAGE_RE.split(text) if p.strip()]


def speaker_turns(content: str) -> list[Turn]:
    """Stenogrammas runas secībā. Vadītāja rindas nav runas — tās ir nākamās
    runas konteksts. Bojāts pieteikums («A. Šuvajevs Komisija piedāvā …») ir
    robeža ar `form='malformed'`: tā tekstu nesaņem neviens."""
    lines = (content or "").split("\n")
    known = set()
    known_full = set()
    for line in lines:
        m = _HEAD_LABEL_RE.match(line) or _HEAD_INLINE_RE.match(line)
        if m:
            known.add((m.group("inits")[0], m.group("surname")))
        mf = _FULL_LABEL_RE.match(line)
        if mf:
            known_full.add((mf.group("first"), mf.group("surname")))
    turns: list[Turn] = []
    cur: Turn | None = None
    body: list[str] = []
    chair: list[str] = []

    def close():
        if cur is not None:
            cur.passages = _passages("\n".join(body))
            turns.append(cur)

    for line in lines:
        m_label, m_inline = _HEAD_LABEL_RE.match(line), _HEAD_INLINE_RE.match(line)
        m_full = _FULL_LABEL_RE.match(line)
        if not m_full:
            mfi = _FULL_INLINE_RE.match(line)
            m_full = mfi if mfi and (mfi.group("first"), mfi.group("surname")) in known_full else None
        if m_full and not (m_label or m_inline):
            close()
            ctx = "\n".join(chair)[-_CONTEXT_CHARS:]
            labelled = "label" in m_full.re.groupindex
            cur = Turn(initial=m_full.group("first")[0], surname=m_full.group("surname"),
                       label=m_full.group("label").strip() if labelled else None,
                       form="label" if labelled else "inline", first=m_full.group("first"),
                       context=ctx, committee_voice="komisijas vārdā" in ctx.lower())
            rest = None if labelled else m_full.group("rest")
            body, chair = ([rest] if rest else []), []
            continue
        m_bare = None if (m_label or m_inline) else _HEAD_BARE_RE.match(line)
        malformed = None
        if m_bare:
            words = m_bare.group("words").split()
            for k in range(len(words), 0, -1):
                if (m_bare.group("inits")[0], " ".join(words[:k])) in known:
                    malformed = " ".join(words[:k])
                    break
        if _CHAIR_RE.match(line):
            close()
            cur, body = None, []
            chair = [line]
        elif m_label or m_inline or malformed:
            close()
            ctx = "\n".join(chair)[-_CONTEXT_CHARS:]
            m = m_label or m_inline or m_bare
            cur = Turn(initial=m.group("inits")[0],
                       surname=malformed or m.group("surname"),
                       label=m_label.group("label").strip() if m_label else None,
                       form="label" if m_label else "inline" if m_inline else "malformed",
                       context=ctx,
                       committee_voice="komisijas vārdā" in ctx.lower())
            body = [m_inline.group("rest")] if m_inline and m_inline.group("rest") else []
            chair = []
        elif cur is not None:
            body.append(line)
        else:
            chair.append(line)
    close()
    # A reporter reads amendments one by one: the chair calls «Atbalstīts» and the
    # reporter goes on under a bare «J. Skrastiņš. Paldies.» line, still for the committee.
    for prev, t in zip(turns, turns[1:], strict=False):
        if (t.form == "inline" and prev.committee_voice
                and (t.initial, t.surname) == (prev.initial, prev.surname)):
            t.committee_voice = True
    return turns


def _owner_index(db) -> list[tuple[int, str, str, bool]]:
    return [(r[0], r[1], (r[1] or "").split()[0] if r[1] else "", r[2] == "inactive")
            for r in db.execute("SELECT id, name, relationship_type FROM tracked_politicians")]


def _not_yet_deputy(db, pid: int, day: str) -> bool:
    """Ir Saeimas balsojumi, bet neviens līdz `day` — tobrīd nebija deputāts.
    Tikai divdomīgas atslēgas kandidātiem: viss balsojumu GROUP BY bija 4,3 s
    rakstīšanas transakcijā (2026-11-30)."""
    q = ("SELECT EXISTS (SELECT 1 FROM saeima_individual_votes iv JOIN saeima_votes v "
         "ON v.id = iv.vote_id WHERE iv.politician_id = ?{})")
    try:
        before = db.execute(q.format(" AND v.vote_date <= ?"), (pid, day)).fetchone()[0]
        return not before and bool(db.execute(q.format(""), (pid,)).fetchone()[0])
    except sqlite3.OperationalError:
        return False


def assign_turns(db, content: str, day: str | None = None
                 ) -> tuple[dict[int, list[Turn]], list[tuple[Turn, str]]]:
    """Runas → politiķis. Atslēga (pirmais iniciālis vai pilns vārds, uzvārds)
    jāpieder vienam politiķim (visas rindas). Divdomīgu izšķir (1) vārda sākums
    vadītāja pieteikumā («deputātam Edmundam Zivtiņam»), (2) ja `day` dots —
    kandidāts, kura pirmais Saeimas balsojums ir PĒC sēdes dienas, tobrīd nebija
    deputāts (279 Eduards Zivtiņš 14. Saeimā). Neizšķirtais netiek minēts
    (eskalācija 1)."""
    owners = _owner_index(db)
    by_pid: dict[int, list[Turn]] = {}
    unassigned: list[tuple[Turn, str]] = []
    for t in speaker_turns(content):
        if t.form == "malformed":
            unassigned.append((t, "bojāts pieteikums"))
            continue
        if t.label is not None and not (_is_saeima_speaker_label(t.label)
                                        or _FACTION_ABBR_RE.match(t.label.strip())):
            unassigned.append((t, "etiķete nav Saeimas"))
            continue
        cands = [o for o in owners if (o[2] == t.first if t.first else o[2][:1] == t.initial)
                 and f" {o[1]}".endswith(f" {t.surname}")]
        ambiguous = len(cands) > 1
        if ambiguous:
            ctx = t.context.lower()
            by_ctx = [o for o in cands if o[2][:4].lower() in ctx]
            if len(by_ctx) == 1:
                cands = by_ctx
            elif day:
                cands = [o for o in cands if not _not_yet_deputy(db, o[0], day)]
        if not cands:
            unassigned.append((t, "divdomīgs" if ambiguous else "nav izsekots"))
        elif len(cands) > 1:
            unassigned.append((t, "divdomīgs"))
        elif cands[0][3]:
            unassigned.append((t, "neaktīvs"))
        else:
            by_pid.setdefault(cands[0][0], []).append(t)
    return by_pid, unassigned


def check_speaker_words(passages: list[str], support, quote: str | None) -> tuple[str | None, str]:
    """`support` un `quote` katram jābūt VIENĀ šī runātāja fragmentā (pēc
    `src.support.norm`). Vadītāja konteksts un citi runātāji neskaitās."""
    from src.support import MIN_FRAGMENT_CHARS, norm

    if not passages:
        return "not_in_speaker_turns", "speaker has no assigned turn in this transcript"
    normed = [norm(p) for p in passages]
    frags = [support] if isinstance(support, str) else list(support or [])
    frags = [f for f in frags if isinstance(f, str) and f.strip()]
    if not frags:
        return "missing_support", "claim has no support fragment"
    for f in frags:
        nf = norm(f)
        if len(nf) < MIN_FRAGMENT_CHARS:
            return "support_not_in_source", f"fragment shorter than {MIN_FRAGMENT_CHARS} chars: {f!r}"
        if not any(nf in p for p in normed):
            return "not_in_speaker_turns", f"support not in this speaker's own words: {f[:120]!r}"
    if quote and quote.strip() and not any(norm(quote) in p for p in normed):
        return "not_in_speaker_turns", f"quote not in one passage of this speaker: {quote[:120]!r}"
    return None, ""
