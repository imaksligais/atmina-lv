"""Render the Likumi (base-law) pages.

Phase F3e (refactor-plan-2026-04-29 § Fāze 3) carve-out from
src/generate.py. Bill statuses come from ``src.render.bills`` (one source).

Outputs:
- ``output/atmina/likumi.html`` — base laws, one square per likumprojekts
  coloured by where it is now.
- ``output/atmina/likumi/<slug>.html`` — per-law page: ``wiki/laws/<slug>.md``
  (skipping the ``likumi.md`` index file) split into rows with links to the
  articles, plus the bills that touch the same base_law_slug.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from jinja2 import Environment
from markupsafe import Markup, escape

from src.render._common import _render_page, _safe_url_filter
from src.render.bills import BILL_STATES, STATE_TEXT, _fetch_bills
from src.render.vietas import lv_sort_key
from src.saeima import LAW_TITLE_RE
from src.saeima.law_pages import BILLS_BLOCK_START, HEADER_RE
from src.wiki_format import _BILLS_SINCE

logger = logging.getLogger(__name__)

# Vienīgais wiki/laws/ ceļa punkts render ceļā (laws, bills titulu kešs,
# sitemap). Lasa izsaukuma brīdī, lai testi to var aizstāt ar fixture kopiju.
LAWS_DIR = Path("wiki/laws")

_LAW_LIKUMI_LV_RE = re.compile(r"^\*\*Likumi\.lv:\*\*\s+(\S+)\s*$", re.MULTILINE)
_META_RE = re.compile(r"^(#\s+.+|\*\*(?:Pieņemts|Redakcija|Likumi\.lv):\*\*.*)$", re.MULTILINE)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_REF_GROUP_RE = re.compile(r"\s*\(((?:[^()\[\]]|\[[^\]]+\]\([^)]+\))*)\)")
# 1. panta citāts «termins — skaidrojums» (parasti) vai pati norma (Satversme, Saeimas vēlēšanu likums).
_TERMS_RE = re.compile(r"<!-- p1: (?:(?!-->).)*—")
_QUOTED_RE = re.compile(r'"([^"]+)"')

_STATE_ORDER = {key: i for i, (key, _, _) in enumerate(BILL_STATES)}


def _title(raw: str) -> str:
    return _QUOTED_RE.sub(r"«\1»", raw)


# ---------------------------------------------------------------------------
# wiki/laws/<slug>.md → rindas
# ---------------------------------------------------------------------------

def _href(url: str) -> str:
    return ".." + url if url.startswith("/") else _safe_url_filter(url)


def _inline(md: str) -> Markup:
    """Teikums ar saitēm un **izcēlumu**; viss pārējais ir teksts, ne HTML."""
    out, pos = Markup(), 0
    for m in _LINK_RE.finditer(md):
        out += escape(md[pos:m.start()])
        out += Markup('<a href="{}"{}>{}</a>').format(
            _href(m[2]), Markup("") if m[2].startswith("/") else Markup(' target="_blank" rel="noopener"'), m[1])
        pos = m.end()
    out += escape(md[pos:])
    return Markup(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out))


def _refs(links: list[tuple[str, str]], terms_first: bool) -> list[dict[str, str]]:
    """Pantu saites rindas malai: pirmais pants ar lielu ciparu, pārējie zem tā ar vārdu.

    1. pants, kas tikai skaidro terminus (`terms_first`), nav rindas galvenais, tāpēc tas ir pēdējais.
    Pārejas noteikumu punktiem vārdi «pārejas noteikumu» ir tikai pirmajam."""
    links = sorted(dict.fromkeys(links), key=lambda x: (not re.search(r"#p[\d_]+$", x[1]), terms_first and x[1].endswith("#p1")))
    out: list[dict[str, str]] = []
    transitional = False
    for label, url in links:
        anchor = url.rpartition("#")[2]
        number = re.sub(r"^pārejas noteikumu | ?(?:pants|punkts)$", "", label)
        text = label
        if re.fullmatch(r"p[\d_]+", anchor) and "punkt" not in label:
            text = f"{number} pants"
        elif re.fullmatch(r"pn[\d_]+", anchor):
            text = f"{number} punkts" if transitional else f"pārejas noteikumu {number} punkts"
            transitional = True
        out.append({"href": _href(url), "text": text,
                    "number": number if not out and text.endswith("pants") else ""})
    return out


def _row(md: str) -> dict[str, Any]:
    """«- **Virsraksts.** Teksts ([5. pants](…)).» → virsraksts, teksts, saites.

    Iekavas no teksta izņem tikai tad, ja tajās nav nekā cita kā saites un «un», «pārejas noteikumu»."""
    links: list[tuple[str, str]] = []

    def take(m: re.Match) -> str:
        found = _LINK_RE.findall(m[1])
        if not found or not set(re.findall(r"\w+", _LINK_RE.sub("", m[1]))) <= {"un", "pārejas", "noteikumu"}:
            return m[0]
        links.extend(found)
        return ""

    text = _REF_GROUP_RE.sub(take, _COMMENT_RE.sub("", md)).strip()
    m = re.match(r"\*\*(.+?)\*\*\s*(.*)$", text, re.DOTALL)
    return {"name": m[1].rstrip(".") if m else "", "text": _inline(m[2] if m else text), "refs": _refs(links, bool(_TERMS_RE.search(md)))}


def _parse_law(md: str) -> dict[str, Any]:
    """Lapas teksts daļās: ievads, «Kas mainīsies», pārējās sadaļas. Katra rinda paliek kaut kur."""
    body = _META_RE.sub("", md.split(BILLS_BLOCK_START)[0])
    parts = re.split(r"^## (.+)$", body, flags=re.MULTILINE)
    out: dict[str, Any] = {"lead": [], "changes": [], "sections": []}
    for title, text in [("", parts[0]), *zip(parts[1::2], parts[2::2], strict=True)]:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if title in ("", "Par ko ir šis likums"):
            out["lead"] += [_inline(_COMMENT_RE.sub("", ln.removeprefix("- ")).strip()) for ln in lines]
            continue
        rows = [_row(ln.removeprefix("- ")) for ln in lines]
        if title == "Kas mainīsies":
            out["changes"] += rows
        elif rows:
            out["sections"].append({"title": "Ko likums nosaka" if title == "Galvenās normas" else title, "rows": rows})
    return out


# ---------------------------------------------------------------------------
# Likumprojekti
# ---------------------------------------------------------------------------

def _law_bills(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """base_law_slug → likumprojekti, jaunākie vispirms.

    Projekts, ko jaunā Saeima turpina ar citu numuru, ir VIENS: rinda ir jaunajam
    numuram, vecais stāv tajā kā `earlier_nr` (operators 2026-12-28)."""
    bills = _fetch_bills(db)
    last_day = {b["document_nr"]: b["last_day"] for b in bills}
    replaced = {(b["base_law_slug"], b["continues_nr"]) for b in bills if b["continues_nr"]}
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for b in bills:
        slug, nr = b["base_law_slug"], b["document_nr"]
        if not slug or (slug, nr) in replaced:
            continue
        state = b["state"] or "nav"
        out[slug].append({
            "document_nr": nr,
            "slug": b["slug"],
            "earlier_nr": b["continues_nr"],
            "text": b["summary"] or b["title"],
            "state": state,
            "state_text": STATE_TEXT[state],
            "last_day": max(last_day[nr], last_day.get(b["continues_nr"], "")),
        })
    for rows in out.values():
        rows.sort(key=lambda x: x["last_day"], reverse=True)
    return out


def _squares(bills: list[dict[str, Any]]) -> dict[str, Any]:
    """Kvadrāti posmu secībā un tas pats vārdos ekrānlasītājam."""
    states = sorted((b["state"] for b in bills), key=_STATE_ORDER.__getitem__)
    n = Counter(states)
    return {"states": states, "words": ", ".join(f"{name.lower()}: {n[key]}" for key, name, _ in BILL_STATES if n[key])}


def _fetch_law_pages(db: sqlite3.Connection, laws_dir: Path | None = None) -> list[dict[str, Any]]:
    """Katrs wiki/laws/<slug>.md (izņemot likumi.md) → likuma lapas dati."""
    laws_dir = laws_dir or LAWS_DIR
    if not laws_dir.exists():
        return []
    bills = _law_bills(db)
    pages = []
    for md_file in sorted(laws_dir.glob("*.md")):
        if md_file.name == "likumi.md":
            continue
        slug = md_file.stem
        content = md_file.read_text(encoding="utf-8")
        title_m = LAW_TITLE_RE.search(content)
        url_m = _LAW_LIKUMI_LV_RE.search(content)
        version_m = HEADER_RE["redakcija"].search(content)
        adopted_m = HEADER_RE["pienemts"].search(content)
        pages.append({
            "slug": slug,
            "title": _title(title_m.group(1)) if title_m else slug.replace("-", " ").title(),
            "likumi_lv_url": url_m.group(1) if url_m else None,
            "adopted": adopted_m[1] if adopted_m else None,
            "version": version_m.groups() if version_m else None,
            **_parse_law(content),
            "bills": bills.get(slug, []),
            "squares": _squares(bills.get(slug, [])),
            "bills_since": _BILLS_SINCE,
        })
    return pages


def _generate_law_pages(db: sqlite3.Connection, env: Environment, output_dir: Path, laws_dir: Path | None = None) -> int:
    """Renderē /likumi/<slug>.html katram wiki/laws/<slug>.md (izņemot likumi.md)."""
    out_laws = output_dir / "likumi"
    out_laws.mkdir(parents=True, exist_ok=True)
    pages = _fetch_law_pages(db, laws_dir=laws_dir)
    count = 0
    for law in pages:
        # _render_page, ne template.render: tikai tas ieliek canonical_url/og:url.
        _render_page(env, "likums.html.j2", out_laws / f"{law['slug']}.html", {"law": law})
        count += 1
    logger.info("_generate_law_pages: wrote %d law pages to %s", count, out_laws)
    return count


# Likuma paša tēma, kur biežākā likumprojektu tēma maldina (2026-12-28).
_LAW_TOPICS = {
    "farmacijas-likums": "Veselības aprūpe",
    "lauksaimniecibas-un-lauku-attistibas-likums": "Lauksaimniecība",
    "par-valsts-socialo-apdrosinasanu": "Sociālā politika",
    "satversme": "Tieslietas",
}


def _fetch_law_index_page(
    db: sqlite3.Connection,
    laws_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Index of base laws for /likumi.html, alphabetical (Latvian order).

    For each wiki/laws/<slug>.md (skipping likumi.md): its likumprojekti
    (``_law_bills``) and the last day one of them was on the Saeima's agenda
    (stage date, not our record date). Topic is ``_LAW_TOPICS`` or the most
    frequent saeima_bills.topic. Empty bill_count is OK — no amendments.
    """
    from src.saeima import load_laws_index
    # load_laws_index expects the wiki root (it appends /laws internally).
    # _fetch_law_index_page accepts laws_dir (default LAWS_DIR) like _fetch_law_pages,
    # so pass the parent to maintain a consistent caller API.
    laws = load_laws_index((laws_dir or LAWS_DIR).parent)
    if not laws:
        return []

    bills = _law_bills(db)
    topic_rows = db.execute("""
        SELECT base_law_slug, topic, COUNT(*) AS n
        FROM saeima_bills
        WHERE base_law_slug IS NOT NULL AND topic IS NOT NULL AND topic != ''
        GROUP BY base_law_slug, topic
        ORDER BY base_law_slug, n DESC, topic ASC
    """).fetchall()
    topics = dict(_LAW_TOPICS)
    for r in topic_rows:
        if r["base_law_slug"] not in topics:
            topics[r["base_law_slug"]] = r["topic"]

    out = []
    for slug, title in sorted(laws.items(), key=lambda kv: lv_sort_key(kv[1])):
        rows = bills.get(slug, [])
        out.append({
            "slug": slug,
            "title": _title(title),
            "topic": topics.get(slug, ""),
            "bill_count": len(rows),
            "last_activity": rows[0]["last_day"] if rows else "",
            "squares": _squares(rows),
        })
    return out


def render_laws(env: Environment, db: sqlite3.Connection, atmina_dir: Path) -> int:
    """Render likumi.html + likumi/<slug>.html. Returns base-law index size.

    Laws with the most likumprojekti come first; equal ones alphabetically.
    """
    _generate_law_pages(db, env, atmina_dir)
    laws_index = _fetch_law_index_page(db)
    law_topics = sorted({l["topic"] for l in laws_index if l["topic"]})
    totals = Counter(state for l in laws_index for state in l["squares"]["states"])
    _render_page(env, "likumi-index.html.j2", atmina_dir / "likumi.html", {
        "laws": sorted(laws_index, key=lambda l: -l["bill_count"]),
        "law_topics": law_topics,
        "legend": [(key, name, totals[key]) for key, name, _ in BILL_STATES if totals[key]],
        "bills_since": _BILLS_SINCE,
    })
    return len(laws_index)
