"""Likumu lapas (`wiki/laws/*.md`) pret likuma tekstu no likumi.lv (tīras funkcijas, bez tīkla).

Lapas forma: `docs` nav — paraugs ir jebkura lapa. Katrs saraksta punkts un katra rindkopa:
teksts, saite uz pantu `([5. pants](…#p5))` un aiz tās neredzams pierādījums
`<!-- p5: vārds vārdā no panta -->` (renderis komentārus izmet). `[…]` savieno divus
gabalus no viena panta. Tā labojums tekstā un pierādījums dzīvo blakus. Ja teikums balstās uz
pieņemtu grozījumu, kas likuma tekstā vēl nav redzams: saite uz mūsu likumprojekta lapu un citāts
`<!-- 5/Lp15: … -->` no pieņemtā teksta titania (šo citātu skripts nesalīdzina, tikai skaita).

`check_page()` pārbauda formu, enkurus, citātus un skaitļus. Vai teikums citātu
atstāsta pareizi, tas nepārbauda — to dara lasītājs.
"""

from __future__ import annotations

import html as _html
import json
import re
from datetime import date, datetime
from pathlib import Path

from lxml import html as _lxml

_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_UNSUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_BLOCK = {"p", "div", "tr", "li", "table", "ul", "ol", "h1", "h2", "h3", "h4"}
# likumi.lv iekšējie rindkopu enkuri («p-412558») mainās ar redakciju — uz tiem nesaista.
_INTERNAL_ANCHOR = re.compile(r"[a-z]+-\d+")


# ---------------------------------------------------------------------------
# likumi.lv lapa → panti
# ---------------------------------------------------------------------------

def _squeeze(s: str) -> str:
    s = re.sub(r"[ \t\r\f\v\xa0]+", " ", s)
    return re.sub(r"\n{2,}", "\n", re.sub(r" *\n *", "\n", s)).strip()


def _text(el, notes: list[str]) -> str:
    out: list[str] = []

    def walk(e) -> None:
        if not isinstance(e.tag, str) or e.tag in ("script", "style"):
            return
        cls, style = e.get("class") or "", (e.get("style") or "").replace(" ", "")
        if "panta-doc-npk" in cls or "display:none" in style:
            return
        if "labojumu_pamats" in cls:
            notes.append(" ".join(e.text_content().split()))
            return
        block, sup = e.tag in _BLOCK, e.tag == "sup"

        def put(t: str | None) -> None:
            if t:
                t = t.replace("\n", " ")
                out.append(t.translate(_SUP) if sup and t.strip().isdigit() else t)

        if block:
            out.append("\n")
        elif e.tag == "br":
            out.append(" ")
        put(e.text)
        for child in e:
            walk(child)
            put(child.tail)
        if e.tag in ("td", "th"):
            out.append(" | ")
        if block:
            out.append("\n")

    walk(el)
    return _squeeze("".join(out))


def parse_law_html(page: str) -> dict:
    """likumi.lv likuma lapa → {title, url, pienemts, speka, statuss, redakcija_no/_lidz, articles}.

    `articles` = {enkurs: {text, notes}} — panti (`p5`, `p3_1`), pārejas noteikumi (`pn38`) u. c.
    """
    def field(label: str) -> str | None:
        m = re.search(rf"{label}: ?</font>(.*?)</span>", page, re.S)
        return _squeeze(_html.unescape(re.sub(r"<[^>]+>", "", m[1]))) if m else None

    m = re.search(r'<div id="ver_date">(.*?)</div>', page, re.S)
    selected = json.loads(m[1])["selected"]["content"] if m else ""
    dates = re.findall(r"\d{2}\.\d{2}\.\d{4}\.", re.sub(r"<[^>]+>", " ", _html.unescape(selected)))
    doc_id = re.search(r'<div id="doc_id">(\d+)</div>', page)
    slugs = re.findall(rf"/ta/id/{doc_id[1]}-([a-z0-9-]+)", page) if doc_id else []
    articles: dict[str, dict] = {}
    for div in _lxml.fromstring(page).xpath("//div[@data-pfx][not(ancestor::div[@data-pfx])]"):
        anchor = next((a.get("name") for a in div.xpath(".//a[@name]")
                       if a.get("name") and not _INTERNAL_ANCHOR.fullmatch(a.get("name"))), None)
        if anchor and anchor not in articles:
            notes: list[str] = []
            articles[anchor] = {"text": _text(div, notes), "notes": notes}
    return {
        "title": _squeeze(_html.unescape(re.search(r"<title>(.*?)</title>", page, re.S)[1])),
        "url": f"https://likumi.lv/ta/id/{doc_id[1]}-{max(set(slugs), key=slugs.count)}" if slugs else None,
        "pienemts": field("Pieņemts"),
        "speka": field("Stājas spēkā"),
        "speka_esoss": "zaudējis spēku</span>" not in page,
        "redakcija_no": dates[0] if dates else None,
        "redakcija_lidz": dates[1] if len(dates) > 1 else None,
        "articles": articles,
    }


# ---------------------------------------------------------------------------
# Skaitļi tekstā: cipari un latviešu skaitļa vārdi
# ---------------------------------------------------------------------------

_ORD = "(?:ais|ā|o|ie|ās|os|iem|ām|am|ai|ajam|ajai|ajā|ajos|ajās|ajiem|ajām)"  # «pirmais», ne «pirms»
_CARD = "(?:i|as|u|iem|ām|us|ās|os)"
_UNITS = [(rf"vien(?:s|a|u|as|am|ai|ā|i)|pirm{_ORD}", 1), (rf"div{_CARD}|otr{_ORD}", 2),
          (rf"trīs|trij\w+|trim|treš{_ORD}", 3), (rf"četr{_CARD}|ceturt{_ORD}", 4), (rf"piec{_CARD}|piekt{_ORD}", 5),
          (rf"seš{_CARD}|sest{_ORD}", 6), (rf"septiņ{_CARD}|septīt{_ORD}", 7), (rf"astoņ{_CARD}|astot{_ORD}", 8),
          (rf"deviņ{_CARD}|devīt{_ORD}", 9)]
_PREFIX = {"vien": 1, "div": 2, "trīs": 3, "četr": 4, "piec": 5, "seš": 6, "septiņ": 7, "astoņ": 8, "deviņ": 9}
_DIGITS = re.compile(r"\d{1,3}(?: \d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?")


def _word_value(word: str) -> int | None:
    for pattern, value in _UNITS:
        if re.fullmatch(pattern, word):
            return value
    m = re.fullmatch(r"(\w*?)(padsmit|desmit|simt|tūksto[šs])\w*", word)
    if not m or (m[1] and m[1] not in _PREFIX):
        return None
    head, kind = _PREFIX.get(m[1], 1), m[2]
    if kind == "padsmit":
        return 10 + head if m[1] else None
    return head * {"desmit": 10, "simt": 100}.get(kind, 1000)


def numbers_in(text: str) -> set[str]:
    """Visi skaitļi: «2,75» → 2.75, «1 002 485» → 1002485, «simt četrdesmit» → 140 (un 100, 40)."""
    text = text.replace("\xa0", " ").translate(_UNSUP)
    found = {m.replace(" ", "").replace(",", ".") for m in _DIGITS.findall(text)}
    run = 0
    for word in re.findall(r"\w+", text.lower()) + [""]:
        value = _word_value(word)
        if value is None:
            run = 0
            continue
        run = run * value if value == 1000 and run else run + value
        found |= {str(value), str(run)}
    return found


# ---------------------------------------------------------------------------
# Lapas pārbaude
# ---------------------------------------------------------------------------

BILLS_BLOCK_START = "<!-- BILLS-SYNC-AUTO -->"
HEADER_RE = {
    "pienemts": re.compile(r"^\*\*Pieņemts:\*\* (\d{2}\.\d{2}\.\d{4}\.) \(spēkā no (\d{2}\.\d{2}\.\d{4}\.)\)$", re.M),
    "redakcija": re.compile(
        r"^\*\*Redakcija:\*\* spēkā no (\d{2}\.\d{2}\.\d{4}\.)(?: līdz (\d{2}\.\d{2}\.\d{4}\.))?; "
        r"nolasīta (\d{2}\.\d{2}\.\d{4}\.)$", re.M),
    "url": re.compile(r"^\*\*Likumi\.lv:\*\* (https://likumi\.lv/ta/id/\d+-[a-z0-9-]+)$", re.M),
}
_EVIDENCE = re.compile(r"<!-- ([a-z]+[\d_]+|\d+/Lp\d+): (.+?) -->")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_LABEL = re.compile(r"(?:(pārejas noteikumu|pielikum\w*) )?(\d+)\.([⁰¹²³⁴⁵⁶⁷⁸⁹]*) ?(pants|panta|punkts|punkta|pielikum\w*)?")


def _label_fits(label: str, anchor: str, before: str) -> bool:
    """«3.¹ pants» → #p3_1, «38. punkts» → #pn38. Kailam «14.» (saraksta sākums) der abi, bet
    pārejas noteikumu punktam vārdi «pārejas noteikumu» ir etiķetē vai tekstā pirms tās."""
    m, target = _LABEL.search(label), re.fullmatch(r"(pn?)([\d_]+)", anchor)
    if not m or not target:
        return False
    number = m[2] + (f"_{m[3].translate(_UNSUP)}" if m[3] else "")
    annex = "pielikum" in f"{m[1]}{m[4]}"
    kind = "p" if annex or (m[4] or "").startswith("pant") else "pn" if (m[4] or "").startswith("punkt") else target[1]
    named = kind == "p" or "pārejas noteikumu" in before + label
    return (kind, number) == target.groups() and named


def statements(md: str) -> list[str]:
    """Lapas apgalvojumi: katrs saraksta punkts un katra rindkopa pirms likumprojektu tabulas."""
    body = md.split(BILLS_BLOCK_START)[0]
    lines = [ln.strip() for ln in body.splitlines()]
    return [re.sub(r"^- ", "", ln) for ln in lines if ln and not ln.startswith(("#", "**Pieņemts", "**Redakcija", "**Likumi.lv"))]


def check_page(md: str, law: dict) -> tuple[list[str], dict[str, int]]:
    """→ (kļūdas, skaits: teikumi, saites, citāti, skaitļi). `law` = `parse_law_html()` rezultāts."""
    errors: list[str] = []
    n = {"apgalvojumi": 0, "saites": 0, "citāti": 0, "skaitļi": 0, "citāti no likumprojektiem": 0}
    head = {k: rx.search(md) for k, rx in HEADER_RE.items()}
    for key, m in head.items():
        if m is None:
            errors.append(f"galvenē trūkst vai nepareiza rinda «{key}»")
    if head["pienemts"] and head["pienemts"].groups() != (law["pienemts"], law["speka"]):
        errors.append(f"pieņemts/spēkā {head['pienemts'].groups()} ≠ likumi.lv ({law['pienemts']}, {law['speka']})")
    if head["redakcija"] and head["redakcija"].groups()[:2] != (law["redakcija_no"], law["redakcija_lidz"]):
        errors.append(f"redakcija {head['redakcija'].groups()[:2]} ≠ likumi.lv ({law['redakcija_no']}, {law['redakcija_lidz']})")
    if head["url"] and head["url"][1] != law["url"]:
        errors.append(f"adrese {head['url'][1]} ≠ {law['url']}")
    if not law["speka_esoss"]:
        errors.append("likums ir zaudējis spēku")

    for st in statements(md):
        n["apgalvojumi"] += 1
        where = f"«{st[:60]}…»"
        evidence = _EVIDENCE.findall(st)
        visible = _EVIDENCE.sub("", st)
        linked, bills = set(), set()
        for link in _LINK.finditer(visible):
            label, href = link.groups()
            n["saites"] += 1
            if not href.startswith("http"):
                bills.add(label)
                continue
            base, _, anchor = href.partition("#")
            if base != law["url"] or anchor not in law["articles"]:
                errors.append(f"{where}: saite uz neesošu vietu {href}")
                continue
            linked.add(anchor)
            if anchor.startswith("p") and not _label_fits(label, anchor, visible[:link.start()]):
                errors.append(f"{where}: «{label}» ved uz #{anchor}")
        if not linked:
            errors.append(f"{where}: nav saites uz avotu")
        cited = {a for a, _ in evidence if "/" not in a}
        if linked != cited:
            errors.append(f"{where}: saites {sorted(linked)} ≠ citāti {sorted(cited)}")
        quoted = {a for a, _ in evidence if "/" in a}
        n["citāti no likumprojektiem"] += len(quoted)
        if bills != quoted:
            errors.append(f"{where}: likumprojekti {sorted(bills)} ≠ citāti {sorted(quoted)}")
        for anchor, quote in evidence:
            if "/" in anchor:
                continue
            n["citāti"] += 1
            text, pos = " ".join(law["articles"].get(anchor, {}).get("text", "").split()), 0
            for part in (" ".join(p.split()) for p in quote.split("[…]")):
                at = text.find(part, pos) if part else -1
                if at < 0:
                    errors.append(f"{where}: #{anchor} tekstā nav «{part[:80]}»")
                    break
                pos = at + len(part)
        known = numbers_in(" ".join(q for _, q in evidence))
        for num in sorted(numbers_in(_LINK.sub("", visible)) - known):
            errors.append(f"{where}: skaitļa {num} citātā nav")
        n["skaitļi"] += len(numbers_in(_LINK.sub("", visible)))
    if n["apgalvojumi"] < 4:
        errors.append(f"tikai {n['apgalvojumi']} apgalvojumi")
    return errors, n


def expired_line(laws_dir: Path, today: date) -> str:
    """Rutīnas statusa rinda: kurām likumu lapām galvenē rakstītā redakcija ir beigusies.

    2027-01-01 vienā dienā novecoja 14 lapas; likumi.lv par to neziņo, un lapa pati nemainās."""
    late, checked = [], 0
    for page in sorted(laws_dir.glob("*.md")):
        m = HEADER_RE["redakcija"].search(page.read_text(encoding="utf-8"))
        if not m:
            continue
        checked += 1
        if m[2] and datetime.strptime(m[2], "%d.%m.%Y.").date() < today:
            late.append(page.stem)
    if not late:
        return f"Likumu lapas: spēkā esoša redakcija visām ({checked})" if checked else "⚠ Likumu lapas: nav nevienas"
    return (f"⚠ Likumu lapas: redakcija beigusies {len(late)} no {checked} — {', '.join(late)}; "
            "scripts/check_law_pages.py --fetch <lapas>")
