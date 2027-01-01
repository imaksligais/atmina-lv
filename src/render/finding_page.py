"""«Atraduma» lapas uzbūve (operators 2026-12-27, variants A «rindas»).

Raksts ir garš, tāpēc lasītājs vispirms redz atbildes un pats izvēlas, ko atvērt:
kopsavilkums → katra stāsta sadaļa kā aizvērta rinda (skaitlis, virsraksts,
atbilde) → laika līnija → atrunas → labojumi un papildinājumi.

Autora marķējums (content/analizes/<slug>.md):

``<!-- FAKTS: 416 000 € | izmaksāti, vēl 184 000 plānoti -->``
    tieši aiz ``## Virsraksta``; nākamā rindkopa ir aizvērtās rindas atbilde.
    Skaitlis drīkst būt tukšs; ``| atvērts`` beigās = rinda sākumā ir vaļā. Raksts ar kaut vienu FAKTS lieto šo uzbūvi, un
    tad tas ir obligāts katrai stāsta sadaļai.
``<li class="tl-lv tl-key">``
    laika līnijas notikums, ko rāda uzreiz; pārējie ir aiz pogas «Visi N notikumi».
``## Labojumi un papildinājumi`` ar rindām ``- 2026-12-27 | labots | teksts``
    veidi: ``labots`` (rakstījām nepareizi), ``papildināts`` (jauna
    informācija), ``saites`` (saturs nav mainīts).

Nepilns marķējums aptur renderu: klusi pazudusi sadaļa vai atruna ir sliktāka
par sarkanu būvi.
"""
from __future__ import annotations

import datetime as dt
import html as _html
import re
from typing import Any

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

UPDATES_TITLE = "Labojumi un papildinājumi"
UPDATE_KINDS = {
    "labots": ("Labojumi", "Rakstījām nepareizi vai neprecīzi."),
    "papildināts": ("Papildinājumi", "Jauna informācija kopš publicēšanas."),
    "saites": ("Saites un izkārtojums", "Saturs nav mainīts."),
}
PLAIN = "Vienkāršiem vārdiem"
ABBR = "Saīsinājumi:"  # šīs sadaļas rindkopa, ko lapā rāda aizvērtu zem kopsavilkuma
CAVEATS = "Ko mēs neapgalvojam"
TIMELINE = "Laika līnija"
RELATED = "Saistītie raksti"
# Redzamas kā atrunas, jo pasaka raksta robežas.
LIMITS = ("Ko nevar noteikt", "Ko nevar pārbaudīt un kur to redzētu")
# Aizvērtas rindas lapas beigās.
NOTES = ("Komentāru lūgumi", "Izpētes norādes", "Metode", "Metodika", "Avoti")
CAVEATS_SHOWN = 3
_WORDS_PER_MIN = 200

_FACT = re.compile(r"^\s*FAKTS:(.*?)\|(.*)$", re.S)
_SOURCE_PARENS = re.compile(r"\s*\(((?:[^()]|\([^()]*\))*)\)")
_UPDATE = re.compile(r"^(\d{4}-\d{2}-\d{2}) \| ([^|]+?) \| (.+)$", re.S)


def _frag(markup: str) -> list[Any]:
    return list(BeautifulSoup(markup, "html.parser").contents)


def _date(iso: str) -> str:
    return dt.date.fromisoformat(iso).strftime("%d.%m.%Y.")


def _title(section: list[Any]) -> str:
    return re.sub(r"\s+", " ", section[0].get_text()).strip()


def _tags(section: list[Any]) -> list[Tag]:
    return [x for x in section if isinstance(x, Tag)]


# ── Labojumi un papildinājumi ────────────────────────────────────────────


def parse_updates(name: str, body_md: str) -> list[dict[str, str]]:
    """Sadaļas rindas → [{date, kind}], jaunākā pirmā. Tukšs, ja sadaļas nav."""
    m = re.search(rf"^## {UPDATES_TITLE}\s*\n(.*?)(?=^## |\Z)", body_md, flags=re.M | re.S)
    if not m:
        return []
    rows = []
    for line in m[1].splitlines():
        if not line.strip():
            continue
        u = _UPDATE.match(line.removeprefix("- "))
        if not line.startswith("- ") or not u or u[2] not in UPDATE_KINDS:
            raise ValueError(
                f"{name}: «{UPDATES_TITLE}» rinda nav «- GGGG-MM-DD | {'/'.join(UPDATE_KINDS)} | teksts»: {line[:80]!r}"
            )
        dt.date.fromisoformat(u[1])
        rows.append({"date": u[1], "kind": u[2]})
    if not rows:
        raise ValueError(f"{name}: «{UPDATES_TITLE}» ir tukša — bez ierakstiem sadaļu neraksti")
    return sorted(rows, key=lambda r: r["date"], reverse=True)


def updates_label(updates: list[dict[str, str]]) -> str:
    """Saite raksta galvā: «Labots un papildināts 22.12.2026.»; tikai satura izmaiņas."""
    content = [u for u in updates if u["kind"] != "saites"]
    if not content:
        return ""
    last = content[0]["date"]
    kinds = {u["kind"] for u in content if u["date"] == last}
    verb = "Labots un papildināts" if len(kinds) == 2 else kinds.pop().capitalize()
    return f"{verb} {_date(last)}"


def render_updates(html: str) -> str:
    """Gatavā HTML sadaļu «Labojumi un papildinājumi» pārveido trīs grupās."""
    if UPDATES_TITLE not in html:
        return html
    soup = BeautifulSoup(html, "html.parser")
    h2 = next((h for h in soup.find_all("h2") if h.get_text(strip=True) == UPDATES_TITLE), None)
    if h2 is None:
        return html
    ul = h2.find_next_sibling("ul")
    rows = []
    for li in ul.find_all("li", recursive=False):
        date, kind, text = _UPDATE.match(li.decode_contents().strip()).groups()
        rows.append((date, kind, text))
    rows.sort(key=lambda r: r[0], reverse=True)
    out = []
    for kind, (label, note) in UPDATE_KINDS.items():
        got = [r for r in rows if r[1] == kind]
        if not got:
            continue
        last = ("pēdējais " if len(got) > 1 else "") + _date(got[0][0])
        items = "".join(
            f'<li><time datetime="{d}">{_date(d)}</time><div>{t}</div></li>' for d, _, t in got
        )
        out.append(
            f'<details class="fu-kind fu-{"fix" if kind == "labots" else "add" if kind == "papildināts" else "link"}"'
            f'{" open" if kind == "labots" else ""}><summary><b class="fu-n">{len(got)}</b>'
            f'<span class="fu-h"><strong>{label}</strong><span>{note}</span></span>'
            f'<span class="fu-d">{last}</span></summary><ol>{items}</ol></details>'
        )
    section = soup.new_tag("section", attrs={"class": "fu"})
    h2.insert_before(section)
    # Vecās saites uz #labojumi strādā arī pēc pārdēvēšanas.
    section.append(soup.new_tag("span", id="labojumi"))
    section.append(h2.extract())
    ul.extract()
    for x in _frag("".join(out)):
        section.append(x)
    return str(soup)


# ── Rindas ───────────────────────────────────────────────────────────────


def is_finding_page(html: str) -> bool:
    return "<!-- FAKTS:" in html


def _sections(name: str, soup: BeautifulSoup) -> tuple[list[Any], dict[str, list[Any]]]:
    pre: list[Any] = []
    out: dict[str, list[Any]] = {}
    cur = pre
    for node in list(soup.contents):
        node.extract()
        head = node if isinstance(node, Tag) and node.name == "h2" else None
        if isinstance(node, Tag) and "fu" in node.get("class", []):  # render_updates
            cur = out[UPDATES_TITLE] = [node]
            continue
        if head is not None:
            cur = [head]
            title = _title(cur)
            if title in out:
                raise ValueError(f"{name}: divas sadaļas «{title}»")
            out[title] = cur
            continue
        cur.append(node)
    return pre, out


def _pairs(scope: Tag, soup: BeautifulSoup) -> None:
    """«**Kas.** teksts» → etiķete savā slejā, teksts blakus (arī turpinājuma rindkopas)."""
    def lead(el: Tag) -> Tag | None:
        kids = [k for k in el.contents if not (isinstance(k, NavigableString) and not k.strip())]
        first = kids[0] if len(kids) > 1 else None
        if not isinstance(first, Tag) or first.name != "strong" or len(first.get_text()) > 60:
            return None
        # Etiķete ir pabeigta tikai ar pieturzīmi aiz tās; citādi treknais vārds
        # ir teikuma sākums, un sadalot teikums pārtrūktu.
        rest = "".join(k.get_text() if isinstance(k, Tag) else str(k) for k in kids[1:]).lstrip()
        done = first.get_text().rstrip().endswith((".", ":", "?", "!")) or rest.startswith(("—", "–", ",", "("))
        return first if done else None

    for el in scope.find_all(["p", "li"]):
        if el.find_parent(["table", "blockquote"]) or el.find_parent(class_="claim-card"):
            continue
        label = lead(el)
        if label is None:
            continue
        box = soup.new_tag("div", attrs={"class": "fp-pair-t"})
        label.extract()
        for k in list(el.contents):
            box.append(k.extract())
        if box.contents and isinstance(box.contents[0], NavigableString):
            box.contents[0].replace_with(re.sub(r"^\s*[—–,]\s*", "", box.contents[0]))
        label["class"] = "fp-pair-k"
        was_p = el.name == "p"
        if was_p:
            el.name = "div"
        el["class"] = [*el.get("class", []), "fp-pair"]
        el.append(label)
        el.append(NavigableString(" "))
        el.append(box)
        while was_p:
            sib = el.find_next_sibling()
            if sib is None or sib.name not in ("p", "ul", "ol") or sib.find("img"):
                break
            if lead(sib) or (sib.li and lead(sib.li)):
                break
            box.append(sib.extract())


def _drop_source(m: re.Match[str]) -> str:
    """Iekavas izņem tikai tad, ja tajās ir vienīgi avoti («([UR](…), 3. lpp.)»)."""
    left = re.sub(r"<a\b.*?</a>", "", m[1], flags=re.S)
    return "" if "<a" in m[1] and re.fullmatch(r"(?:[\s\d.,;–-]|lpp|punkts|punkti|pants)*", left) else m[0]


def _fact_row(name: str, section: list[Any], soup: BeautifulSoup) -> Tag:
    title = _title(section)
    rest = [x for x in section[1:] if not (type(x) is NavigableString and not x.strip())]
    m = _FACT.match(rest[0]) if rest and isinstance(rest[0], Comment) else None
    if not m:
        raise ValueError(f"{name}: sadaļai «{title}» trūkst <!-- FAKTS: skaitlis | paraksts -->")
    answer = rest[1] if len(rest) > 1 else None
    if not isinstance(answer, Tag) or answer.name != "p":
        raise ValueError(f"{name}: sadaļā «{title}» aiz FAKTS jābūt atbildes rindkopai")
    number, unit = m[1].strip(), m[2].strip()
    unit, is_open = re.subn(r"\s*\|\s*atvērts$", "", unit)
    if number and not unit:
        raise ValueError(f"{name}: sadaļā «{title}» skaitlim «{number}» nav paraksta")

    row = soup.new_tag("details", attrs={"class": "fp-row", **({"open": ""} if is_open else {})})
    body = soup.new_tag("div", attrs={"class": "fp-in"})
    # Saite summary iekšā būtu poga pogā, tāpēc avoti ir pirmā rinda aiz atvēršanas.
    links = answer.find_all("a")
    for label, keep in (
        ("Avots", [a for a in links if "pol-link" not in a.get("class", [])]),
        ("Profili", [a for a in links if "pol-link" in a.get("class", [])]),
    ):
        if keep:
            body.append(BeautifulSoup(
                f'<p class="fp-src">{label}: {", ".join(str(a) for a in keep)}</p>', "html.parser"))
    text = re.sub(r"</?a\b[^>]*>", "", _SOURCE_PARENS.sub(_drop_source, answer.decode_contents()))
    for x in rest[2:]:
        body.append(x)
    _pairs(body, soup)

    minutes = max(1, round(len(body.get_text(" ").split()) / _WORDS_PER_MIN))
    num = ""
    if number:
        pre = re.match(r"(līdz|vismaz|ap) (.+)", number)
        shown = f"<small>{pre[1]}</small> {_html.escape(pre[2])}" if pre else _html.escape(number)
        num = f'<b{" class=fp-long" if len(number) > 8 else ""}>{shown}</b>'
    # <h2> drīkst stāvēt tikai tieši <summary> iekšā; vadīklas nosaukums ir
    # virsraksts, nevis visa atbilde (aria-labelledby).
    h2 = section[0]
    summary = soup.new_tag("summary", attrs={"aria-labelledby": h2["id"]})
    for part in (
        BeautifulSoup(f'<span class="fp-num">{num}<span>{_html.escape(unit)}</span></span>', "html.parser"),
        h2,
        BeautifulSoup(f'<span class="fp-ans">{text}</span><span class="fp-min">{minutes} min</span>', "html.parser"),
    ):
        summary.append(part)
    row.append(summary)
    row.append(body)
    return row


def _timeline(name: str, section: list[Any], soup: BeautifulSoup) -> Tag:
    ol = next((x for x in _tags(section) if x.name == "ol"), None)
    if ol is None:
        raise ValueError(f"{name}: sadaļā «{TIMELINE}» nav <ol class=\"post-timeline\">")
    items = ol.find_all("li", recursive=False)
    key = [li for li in items if "tl-key" in li.get("class", [])]
    if not key:
        raise ValueError(f"{name}: laika līnijā nav neviena tl-key notikuma")
    for t in ol.find_all("time"):
        parts = t["datetime"].split("-")
        t["title"] = t.get_text()
        t.string = ".".join(reversed(parts)) + ("." if len(parts) > 1 else "")
    out = soup.new_tag("section", attrs={"class": "fp-tl"})
    for x in section:
        out.append(x)
    if len(key) < len(items):  # bez JS redzami visi; fpv1.js pārējos paslēpj ar until-found
        ol.insert_after(BeautifulSoup(
            f'<button type="button" class="fp-more" hidden>Visi {len(items)} notikumi</button>', "html.parser"))
    return out


def _side(section: list[Any], soup: BeautifulSoup, cls: str) -> Tag:
    """Virsraksts kreisajā slejā, saturs labajā."""
    out = soup.new_tag("section", attrs={"class": f"fp-side {cls}"})
    for x in section:
        out.append(x)
    return out


def build_finding_page(name: str, html: str) -> str:
    """Raksta HTML (ar h2 enkuriem) → lapas ķermenis rindās."""
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one(".post-brief"):
        raise ValueError(f"{name}: «Īsumā» kaste neiet kopā ar FAKTS — tās punkti ir rindu atbildes")
    pre, secs = _sections(name, soup)
    for title in (PLAIN, CAVEATS):
        if title not in secs:
            raise ValueError(f"{name}: trūkst sadaļas «{title}»")
    source = next((x for x in _tags(pre) if x.name == "p" and "Dati uz:" in x.get_text()), None)
    extra = [x for x in _tags(pre) if x is not source]
    if source is None or extra:
        raise ValueError(
            f"{name}: pirms pirmās sadaļas jābūt tikai rindai «Avoti: … | Dati uz: …»"
            + (f", bet ir arī {str(extra[0])[:80]!r}" if extra else ""))

    page = soup.new_tag("div", attrs={"class": "fp"})
    plain = _side(secs.pop(PLAIN), soup, "fp-plain")
    page.append(plain)

    caveats = _side(secs.pop(CAVEATS), soup, "fp-cav")
    cav_items = caveats.find("ul").find_all("li", recursive=False)
    page.append(BeautifulSoup(
        f'<p class="fp-main-cav">{cav_items[0].decode_contents()} '
        f'<a href="#{caveats.h2["id"]}">Visas atrunas</a></p>', "html.parser"))
    abbr = next((p for p in plain.find_all("p") if p.get_text().startswith(ABBR)), None)
    if abbr:
        box = BeautifulSoup('<details class="fp-rest"><summary>Saīsinājumi</summary></details>', "html.parser")
        text = abbr.extract().decode_contents().strip()[len(ABBR):].strip()
        box.details.append(BeautifulSoup(f"<p>{text}</p>", "html.parser"))
        page.append(box)
    if len(cav_items) > CAVEATS_SHOWN + 1:
        more = BeautifulSoup(
            f'<details class="fp-rest"><summary>Vēl {len(cav_items) - CAVEATS_SHOWN} atrunas</summary><ul></ul></details>',
            "html.parser")
        for li in cav_items[CAVEATS_SHOWN:]:
            more.ul.append(li)
        caveats.ul.insert_after(more)

    timeline = secs.pop(TIMELINE, None)
    updates = secs.pop(UPDATES_TITLE, None)
    related = secs.pop(RELATED, None)
    limits = [secs.pop(t) for t in LIMITS if t in secs]
    notes = [secs.pop(t) for t in NOTES if t in secs]

    facts = soup.new_tag("section", attrs={"class": "fp-facts"})
    facts.append(BeautifulSoup(
        '<div class="fp-head"><h2 id="ko-rada-avoti">Ko rāda avoti</h2>'
        '<button type="button" class="fp-toggle" hidden>Atvērt visu</button></div>', "html.parser"))
    for section in secs.values():
        facts.append(_fact_row(name, section, soup))
    page.append(facts)
    if timeline:
        page.append(_timeline(name, timeline, soup))
    page.append(caveats)
    for section in limits:
        page.append(_side(section, soup, "fp-limits"))
    if related:
        page.append(_side(related, soup, "fp-related"))
    if updates:
        if _tags(updates[1:]):
            raise ValueError(f"{name}: aiz «{UPDATES_TITLE}» saraksta ir lieks teksts")
        page.append(updates[0])

    foot = soup.new_tag("section", attrs={"class": "fp-notes", "aria-label": "Par rakstu"})
    asof = re.split(r"\s*\|\s*(?=<strong>Dati uz:)", source.decode_contents(), maxsplit=1)
    if len(asof) != 2:
        raise ValueError(f"{name}: avotu rindā gaidīts «**Avoti:** … | **Dati uz:** …»")
    foot.append(BeautifulSoup(
        f"<details><summary><h2>Avoti un datu datumi</h2></summary><div><p>{asof[1]}</p><p>{asof[0]}</p></div></details>",
        "html.parser"))
    for section in notes:
        box = BeautifulSoup("<details><summary></summary><div></div></details>", "html.parser")
        for x in section:
            (box.summary if isinstance(x, Tag) and x.name == "h2" else box.div).append(x)
        foot.append(box)
    page.append(foot)

    _link_references(page)
    return str(page)


def _link_references(page: Tag) -> None:
    """«sk. «Zinātniskais profils»» → saite uz sadaļu tajā pašā rakstā."""
    ids = {re.sub(r"\s+", " ", h.get_text()).strip(): h["id"] for h in page.find_all("h2") if h.get("id")}

    def target(ref: str) -> str | None:
        return next((i for t, i in ids.items() if t == ref or t.startswith(ref + ":")), None)

    for text in list(page.find_all(string=re.compile(r"(?:sk\.|sadaļ\w+) «"))):
        if isinstance(text, Comment) or text.find_parent(["a", "h2", "summary", "blockquote"]):
            continue
        new = re.sub(
            r"((?:sk\.|sadaļ\w+) )«([^»]+)»",
            lambda m: f'{m[1]}<a href="#{i}">«{m[2]}»</a>' if (i := target(_html.unescape(m[2]))) else m[0],
            _html.escape(str(text), quote=False),
        )
        if "<a href" in new:
            for x in _frag(new):
                text.insert_before(x)
            text.extract()
