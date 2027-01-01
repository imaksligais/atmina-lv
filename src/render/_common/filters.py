"""``_common`` drošības + Jinja filtri un markdown satura palīgi.

Izgriezts no vienfaila ``src/render/_common.py`` 2026-09-05 (plāna 5.8).
Atkarīgs tikai no ``constants`` (``WIKI_DIR``) — nekādu māsu-moduļu
``src.render.*`` importu (``src/render/__init__.py:22-30``).
"""

from __future__ import annotations

import json
import re
from typing import Optional

import bleach
import markdown
import yaml
from jinja2 import Undefined
from markupsafe import Markup

from src.render._common.constants import WIKI_DIR
from src.saeima.convocation import BILL_SUFFIX

# Rinda, kas sākas ar gadu un punktu («2026. gada 18. oktobrī …»), markdown
# uztver kā numurētu sarakstu: gads pazūd, teksts kļūst par saraksta punktu
# (2026-10-23, 10 lapas). Īsts numurēts saraksts nesākas ar 1900+, tāpēc
# gadam pirms mazā burta punktu aizsargā. Saukt pirms katra markdown.convert.
_YEAR_LIST_MARKER_RE = re.compile(
    r"(?m)^([ \t]*(?:[-*+][ \t]+)?)((?:19|20)\d\d)\.(?=[ \t]+[a-zāčēģīķļņšūž])"
)


def escape_year_list_markers(text: str) -> str:
    return _YEAR_LIST_MARKER_RE.sub(r"\1\2\\.", text)

# ── Security filters (SEC-01, SEC-02, SEC-04) ───────────────────────

_SAFE_HTML_TAGS = [
    "p", "h1", "h2", "h3", "h4", "h5", "h6",
    "ul", "ol", "li", "a", "strong", "em", "b", "i",
    "code", "pre", "blockquote", "br", "hr",
    "table", "thead", "tbody", "tr", "th", "td",
    "dl", "dt", "dd", "sub", "sup", "abbr",
]
_SAFE_HTML_ATTRS = {
    "a": ["href", "title"],
    "abbr": ["title"],
    "td": ["align"],
    "th": ["align"],
}


def _sanitize_html(html: str) -> str:
    """Sanitize HTML from markdown rendering (SEC-01)."""
    return bleach.clean(
        html,
        tags=_SAFE_HTML_TAGS,
        attributes=_SAFE_HTML_ATTRS,
        protocols=["http", "https", "mailto"],
    )


def _wrap_tables(html: str) -> str:
    """Wrap top-level tables in local horizontal-scroll containers."""
    out: list[str] = []
    pos = 0
    lower = html.lower()
    while True:
        start = lower.find("<table", pos)
        if start == -1:
            out.append(html[pos:])
            break
        depth = 0
        i = start
        end = -1
        while i < len(html):
            if lower.startswith("<table", i):
                depth += 1
                i += 6
            elif lower.startswith("</table>", i):
                depth -= 1
                i += 8
                if depth == 0:
                    end = i
                    break
            else:
                i += 1
        if end == -1:
            out.append(html[pos:])
            break
        preceding = html[pos:start]
        if re.search(r'class="[^"]*table-scroll[^"]*"[^>]*>\s*$', preceding):
            out.append(html[pos:end])
        else:
            out.append(html[pos:start])
            out.append('<div class="table-scroll">')
            out.append(html[start:end])
            out.append("</div>")
        pos = end
    return "".join(out)


def _label_table_cells(html: str) -> str:
    """Pieliek katrai `<td>` tās kolonnas nosaukumu kā `data-label`.

    Kāpēc: telefonā pārskata tabulas ir nelasāmas. Mērījums 2026-09-08 uz
    390 px ekrāna (7. septembra pārskats, 12 tabulas): «Aizsardzība un drošība»
    tabula ir 3 980 px plata 358 px kolonnā — vienas rindas izlasīšanai vajag
    vienpadsmit ekrānus horizontālas ritināšanas, un vertikāli paliek tukšums.
    Lasītāja sūdzība (X, @Einaars, 2026-09-08) bija tieši par to.

    CSS pie ≤768 px pārvērš rindas par blokiem un liek šo etiķeti pirms šūnas
    satura. Etiķete jāpieliek ŠEIT, serverī, jo stingrā CSP neļauj inline JS,
    un `assets/*.js` risinājums nozīmētu, ka bez skripta lapa paliek salauzta.

    **Fail-safe:** ja rindas šūnu skaits nesakrīt ar galvenes kolonnu skaitu,
    tabula paliek NEAIZTIKTA. Nepareizi piešķirta etiķete ir sliktāka par
    neviena etiķeti — un klusa šūnas pazušana būtu vēl sliktāka.
    """
    if "<table>" not in html:
        return html
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for table in soup.find_all("table"):
        headers = [th.get_text(strip=True) for th in table.select("thead th")]
        if not headers:
            continue
        for row in table.select("tbody tr"):
            cells = row.find_all("td")
            if len(cells) != len(headers):
                break  # nesakritība -> šo tabulu neaiztiekam vispār
            for cell, label in zip(cells, headers, strict=True):
                if label:
                    cell["data-label"] = label
                _segment_prose_cell(cell)
        _mark_num_columns(table)
    return str(soup)


# Skaitļu šūna: cipari ar atstarpēm, komatu/punktu, «:», %, €, zīmi (operators 2026-10-24).
_NUM_CELL = re.compile(r"^[+\-−–]?\d[\d\s .,:]*\s?[%€]?$")
_EMPTY_CELL = {"", "—", "–", "-"}


def _mark_num_columns(table) -> None:
    """Kolonnu, kuras visas netukšās šūnas ir skaitļi, iezīmē ar `.num` (pa labi,
    vienāda platuma cipari). Viena teksta šūna = kolonna paliek teksta."""
    rows = [r.find_all("td") for r in table.select("tbody tr")]
    heads = table.select("thead th")
    if not rows or any(len(r) != len(heads) for r in rows):
        return
    for i, th in enumerate(heads):
        vals = [r[i].get_text(" ", strip=True) for r in rows]
        real = [v for v in vals if v not in _EMPTY_CELL]
        if real and all(_NUM_CELL.match(v) for v in real):
            for cell in [th] + [r[i] for r in rows]:
                cell["class"] = [*(cell.get("class") or []), "num"]


# Semikols, kas NEATRODAS pēdiņās vai iekavās, ir mūsu pašu salikto pozīciju
# savienotājs («X; vienlaikus Y; norāda, ka Z»). Citātā semikols pieder citātam.
_SEG_MIN_CHARS = 40
_CELL_MIN_CHARS = 170


def _split_top_level_semicolons(text: str) -> list[str]:
    parts, buf, depth, quote = [], [], 0, False
    for ch in text:
        if ch in "«“":
            quote = True
        elif ch in "»”":
            quote = False
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == ";" and not quote and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if p]


def _segment_prose_cell(cell) -> None:
    """Garu prozas šūnu sadala semikolu vietās atsevišķos `<span class="cell-seg">`.

    Telefonā kartītes teksts citādi ir viens palags (operatora novērojums
    2026-09-08). CSS pie ≤768 px šos gabalus liek katru savā rindā; uz datora
    tie paliek inline, tāpēc tabula neizskatās citādi nekā līdz šim.

    Konservatīvi ar nolūku: dala tikai garas šūnas, tikai tad, ja sanāk vismaz
    divi pietiekami gari gabali, un TIKAI ja šūnā nav bērnu elementu — šūna ar
    saiti vai treknrakstu paliek neaiztikta, lai marķējums nesabruktu.
    """
    if cell.find(True) is not None:  # ir bērnu tagi -> neaiztiekam
        return
    text = cell.get_text()
    if len(text) < _CELL_MIN_CHARS:
        return
    parts = _split_top_level_semicolons(text)
    if len(parts) < 2 or any(len(p) < _SEG_MIN_CHARS for p in parts):
        return
    cell.clear()
    for i, part in enumerate(parts):
        seg = _new_span(cell)
        seg["class"] = "cell-seg"
        seg.string = part if i == len(parts) - 1 else part + ";"
        cell.append(seg)


def _new_span(node):
    """`Tag.new_tag()` bs4 nav — jauns tags nāk no dokumenta saknes."""
    root = node
    while root.parent is not None:
        root = root.parent
    return root.new_tag("span")


# Bare claim-ID citations (e.g. "claim #208", "(#6757)", "(#14411)") lead
# nowhere in the public UI — strip them per house citation style. The optional
# "claim " prefix is consumed with the ID so no orphan word remains. The 3-6
# digit bound spares contradiction refs like "#1"/"#12" (house style keeps those).
_CLAIM_ID_RE = re.compile(r"\s*\(?(?:claim\s+)?#\d{3,6}\)?")


def _clean_context_note(content: str | None) -> str:
    """Clean a context-note body for public display.

    Strips bare claim-ID citations, renders markdown (bold/italic/lists),
    and sanitizes the resulting HTML. Returns ``""`` for empty/None input.
    """
    if not content:
        return ""
    text = _CLAIM_ID_RE.sub("", content)
    # Collapse only space/tab runs left where an ID was removed — NOT newlines,
    # which markdown needs for paragraph breaks. Then drop any space stranded
    # before punctuation (e.g. "pārbaudi (#208)." -> "pārbaudi.").
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    # Markdown sarakstu atpazīst tikai aiz tukšas rindas; rutīnas piezīmēs tās
    # mēdz trūkt, un punkti saplūst vienā rindkopā («… atbildes: - A - B»).
    text = re.sub(r"(?m)^(?![-*][ \t])(\S.*)\n(?=[-*][ \t]+\S)", r"\1\n\n", text)
    md = markdown.Markdown(extensions=["tables", "fenced_code"])
    return _sanitize_html(md.convert(escape_year_list_markers(text.strip())))


def _safe_json_filter(value: str) -> Markup:
    """Jinja2 filter: mark JSON safe for inline <script> after escaping </script> (SEC-02).

    Replaces '</' with '<\\/' to prevent script tag breakout in inline JSON.
    """
    if isinstance(value, str):
        escaped = value.replace("</", r"<\/")
    else:
        escaped = json.dumps(value, ensure_ascii=False, default=str).replace("</", r"<\/")
    return Markup(escaped)


def _safe_url_filter(url: str) -> str:
    """Jinja2 filter: validate URL protocol to prevent javascript: injection (SEC-04)."""
    if url and isinstance(url, str):
        stripped = url.strip()
        if stripped.lower().startswith(("http://", "https://", "mailto:")):
            return stripped
    return "#"


_BILL_REF_RE = re.compile(rf"\b(\d+)/({BILL_SUFFIX})\b")


def _autolink_bills_filter(
    text: str | None,
    bill_slugs: set[str] | None = None,
    prefix: str = "",
) -> str:
    """Wrap '1288/Lp14' / '1/Lp15' style references in <a href="likumprojekti/<slug>.html">.

    Unknown document_nr (slug not in bill_slugs) preserved as plain text — no
    broken links. Caller must ensure input is trusted (claim summaries are
    plain Latvian text); template uses `| safe` after this filter.
    bill_slugs=None is graceful (renders as plain text); never crash on
    missing context.

    ``prefix`` = depth-prefikss (``assets_prefix``): depth-1 lapas
    (politiki/<slug>.html, pretrunas/<id>.html) padod ``"../"``, citādi
    saite atrisinās uz neeksistējošu ``politiki/likumprojekti/...``.
    Tas pats depth-paterns kā ``_bill_card.html.j2`` makro ``prefix``.
    """
    if not text:
        return text or ""
    bill_slugs = bill_slugs or set()

    def _sub(m: re.Match) -> str:
        nr, suffix = m.group(1), m.group(2)
        slug = f"{nr}-{suffix.lower()}"
        if slug not in bill_slugs:
            return m.group(0)
        return f'<a href="{prefix}likumprojekti/{slug}.html">{m.group(0)}</a>'

    return _BILL_REF_RE.sub(_sub, text)


# ── Markdown content helpers ────────────────────────────────────────


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """Parse YAML frontmatter from markdown text.

    Shared across ``src.render.analyses`` (``_load_wiki_profile`` +
    ``_load_analyses``) and ``src.render.syntheses`` (``_load_syntheses``).
    Promoted from ``src/generate.py:143`` in F3f.5 — both sub-page
    modules consume it, and keeping it in ``_common`` avoids a reverse
    back-import from the then-monolithic renderer (F3-prep
    promotion rule). Note: ``_fetch_blog_posts`` (F3f.4 ``src.render.blog``)
    does NOT call this — blog posts come from the ``context_notes`` DB
    table, not markdown files.
    """
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    yaml_block = text[3:end].strip()
    body = text[end + 4:].lstrip("\n")
    try:
        fm = yaml.safe_load(yaml_block) or {}
    except yaml.YAMLError:
        fm = {}
    return fm, body


def _salience_label(value: object) -> str:
    """Pretrunas ``salience`` (0–1) → lasītājam saprotams vārds.

    Sliekšņi: ≥0.7 «augsta», ≥0.5 «vidēja», citādi «zema». 0.5 ir tas pats
    slieksnis, ko profila Pārskata bloks B lieto atlasei (``salience>=0.5``),
    tāpēc «vidēja» un «augsta» = bloka B tvērums. Kailais skaitlis kartītē
    lasītājam neko neteica (2026-09-06 lēmums); detaļu lapa skaitli patur
    iekavās. Registered as Jinja filter ``salience_label``.
    """
    try:
        v = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""
    if v >= 0.7:
        return "augsta"
    if v >= 0.5:
        return "vidēja"
    return "zema"


_NBSP = "\u00a0"


def _lv_number(value: object, decimals: int = 0, sign: bool = False) -> str:
    """Skaitlis LV pierakstā: «80 000», «1 200,50», «−3» (tūkstošus atdala
    nedalāma atstarpe, decimāldaļu — komats, mīnuss ir U+2212). ``sign=True``
    pozitīvai vērtībai pieliek «+» (izmaiņām: «+12 345»). Neparsējama vērtība →
    tukša virkne. Registered as Jinja filter ``lv_number``."""
    if isinstance(value, Undefined):  # kā {{ x }}: trūkstoša atslēga → ""
        return ""
    try:
        v = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""
    s = f"{abs(v):,.{decimals}f}".replace(",", _NBSP).replace(".", ",")
    nonzero = bool(s.strip("0,\u00a0"))
    if v < 0 and nonzero:
        return f"−{s}"
    if sign and v > 0 and nonzero:
        return f"+{s}"
    return s


def _lv_money(amount: object, currency: Optional[str] = None) -> str:
    """Naudas summa LV stilā: EUR → «80 000,00 €», cita valūta paliek kods
    («1 200,00 USD»); tukša vai «-» valūta → tikai skaitlis. Registered as
    Jinja filter ``lv_money``."""
    num = _lv_number(amount, 2)
    cur = (currency or "").strip()
    if not num or cur in ("", "-"):
        return num
    return f"{num}{_NBSP}{'€' if cur == 'EUR' else cur}"


def _lv_plural(n: object, singular: str, plural: str) -> str:
    """Latvian count→noun agreement. Numbers ending in 1 (but NOT 11) take the
    singular form; everything else (including 0 and 2–9, 11–19, …) takes the
    plural. Registered as a Jinja filter ``lv_plural`` — use as
    ``{{ n }} {{ n|lv_plural("pozīcija", "pozīcijas") }}``.
    """
    try:
        i = int(n)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return plural
    return singular if (i % 10 == 1 and i % 100 != 11) else plural


def _load_wiki_profile(slug: str) -> Optional[str]:
    """Load editorial profile body from ``wiki/persons/<slug>.md``.

    Strips the auto-synced stats block bracketed by ``<!-- SYNC-AUTO -->`` /
    ``<!-- /SYNC-AUTO -->`` markers — that block is for Obsidian graph view
    (uses ``[[wikilinks]]``) and is not meant for public render.

    Promoted from ``src/render/analyses.py`` in F3g.3 alongside
    restoring the callsite at ``src/render/politicians.py:310``
    (F3f.5 follow-up — the function had been dead code since F3b
    PR #7 hardcoded ``wiki_profile = None``). It belongs in
    ``_common`` semantically: its only consumer is
    ``render_politicians``, not analyses-themed rendering.
    """
    path = WIKI_DIR / "persons" / f"{slug}.md"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    _fm, body = _parse_frontmatter(text)
    body = re.sub(
        r"<!--\s*SYNC-AUTO\s*-->.*?<!--\s*/SYNC-AUTO\s*-->",
        "",
        body,
        flags=re.DOTALL,
    ).strip()
    if not body:
        return None
    md = markdown.Markdown(extensions=["tables", "fenced_code"])
    return _sanitize_html(md.convert(escape_year_list_markers(body)))
