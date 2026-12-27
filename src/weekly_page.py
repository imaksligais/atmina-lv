"""Nedēļas pārskata glabātā forma (kopš 2026-12-26): viens sadalītājs visiem.

Glabāšanas pārbaude (`src.tools`), renderis (`src/render/weekly_brief.py`),
vārdu skaitītājs un publicēšanas vārti lasa tekstu caur `parse_weekly_page()`,
tāpēc tie nevar atšķirties par to, kas ir stāsts, objekts vai datums. Vecākās
formas («Nedēļas stāsti», «Nedēļas analīze») šis modulis neaiztiek: tām
`parse_weekly_page()` atgriež None.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

LEAD = "Galvenais stāsts"
MORE = "Vēl šonedēļ"
BRIEFLY = "Īsumā"
NEXT = "Ko gaidīt"
PEOPLE = "Visvairāk runāja"
VISUAL = "Vizuālais brief"
_SECTIONS = (LEAD, MORE, BRIEFLY, NEXT, PEOPLE, VISUAL)
MORE_STORIES = (2, 4)

_H1_RE = re.compile(r"# Nedēļas pārskats — (\d{4}-\d{2}-\d{2}) līdz (\d{4}-\d{2}-\d{2})\s*")
_OBJECT_RE = re.compile(r"^<!-- (BALSOJUMS|PRETRUNA): (\d+)(?: \| ([^\n]*?))? -->[ \t]*$", re.M)
# «SKAITĻI»: virsraksts, 1–2 grupas («kopā | kas» un «- rinda | skaitlis») un avota rinda.
_FIGURE_RE = re.compile(r"^<!-- SKAITĻI: ([^\n]+)\n(.*?)\n-->[ \t]*$", re.M | re.S)
_FIGURE_ROW_RE = re.compile(r"(- )?([^|<>\[\]*]+?) \| ([^|<>\[\]*]+)")
_FIGURE_NUMBER_RE = re.compile(r"\d{1,3}(?: \d{3})+(?:,\d+)?|\d+(?:,\d+)?")
_SOURCE_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_NEXT_RE = re.compile(r"- (\d{2})\.(\d{2})\.(\d{4}): (\S.*)")
# «Paneļi» blokā «Vizuālais brief»: kurš vāka panelis (no kreisās) pieder kuram stāstam;
# «50/80» = kura attēla vieta paliek redzama, kad paneli apgriež (procenti no kreisās/augšas).
_PANELS_RE = re.compile(r"^- \*\*Paneļi:\*\*[ \t]*(.*?)[ \t]*$", re.M)
_PANEL_RE = re.compile(r"(galvenais|[1-4]|-)(?: (\d{1,3})/(\d{1,3}))?")
_DAY_LINK_RE = re.compile(r"\[([^\]]+)\]\(/blog/(\d{4}-\d{2}-\d{2})\.html\)")
# «Visvairāk runāja» raksta skelets; rakstītājs to nemaina, tāpēc forma ir precīza.
_PEOPLE_RE = re.compile(
    r"<!-- WEEKLY_STATS: [^\n]*?top_topic=(?P<topic>[^\n]+?) top_party=[^\n]+ -->\n+"
    r"(?P<table>\| Politiķis \| Partija \| Pozīcijas \| Iepriekšējā nedēļā \|\n\|---\|---\|---\|---\|"
    r"(?:\n\| [^|\n]+ \| [^|\n]+ \| \d+ \| \d+ \|)*)"
    rf"(?:\n+\*\*Dienu pārskati:\*\* (?P<days>{_DAY_LINK_RE.pattern}(?: · {_DAY_LINK_RE.pattern})*))?")


@dataclass
class Figure:
    """Skaitļu grafiks: grupas ir (kopā, kas tas ir, [(rinda, skaitlis)]), skaitļi — kā avotā."""
    title: str
    groups: list[tuple[str, str, list[tuple[str, str]]]]
    note: str                                       # avota rinda: teksts ar saitēm

    @property
    def numbers(self) -> list[str]:
        return [n for total, _, rows in self.groups for n in (total, *(v for _, v in rows))]

    @property
    def sources(self) -> list[str]:
        return [url for _, url in _SOURCE_LINK_RE.findall(self.note)]

    def as_text(self) -> str:
        """Tas pats vienā rindā linterim un avotu pārbaudei."""
        parts = [self.title, *(f"{total} {what}: " + ", ".join(f"{k} {v}" for k, v in rows)
                               for total, what, rows in self.groups), self.note]
        return ". ".join(p.rstrip(".") for p in parts) + "."


def figure_value(number: str) -> float:
    return float(number.replace(" ", "").replace(",", "."))


def parse_figure(title: str, body: str) -> tuple[Figure, list[str]]:
    """Skaitļu bloks → `Figure` un kļūdas."""
    problems, groups, note = [], [], ""
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if lines and lines[-1].startswith("Avots: "):
        note = lines.pop().removeprefix("Avots: ")
    if not _SOURCE_LINK_RE.search(note):
        problems.append("pēdējā rinda ir «Avots: [etiķete](saite)»")
    for line in lines:
        m = _FIGURE_ROW_RE.fullmatch(line)
        number = m and (m[3] if m[1] else m[2]).strip()
        if not m or not _FIGURE_NUMBER_RE.fullmatch(number):
            problems.append(f"vajag «kopā | kas» vai «- rinda | skaitlis»: {line[:50]}")
        elif not m[1]:
            groups.append((number, m[3].strip(), []))
        elif groups:
            groups[-1][2].append((m[2].strip(), number))
        else:
            problems.append("pirms rindām vajag grupu «kopā | kas»")
    if not 1 <= len(groups) <= 2 or any(not 2 <= len(rows) <= 5 for _, _, rows in groups):
        problems.append("vajag 1–2 grupas ar 2–5 rindām katrā")
    for total, what, rows in groups:
        if sum(figure_value(v) for _, v in rows) > figure_value(total) + 0.5:
            problems.append(f"«{what}»: rindu summa pārsniedz {total}")
    return Figure(title.strip(), groups, note), problems


@dataclass
class Story:
    title: str
    text: str                                       # markdown bez marķiera
    marker: tuple[str, int, str] | None = None      # (veids, id, paraksts)
    figure: Figure | None = None


@dataclass
class Panel:
    story: int | None                               # 0 = galvenais, 1.. = «Vēl šonedēļ», None = tikai attēls
    focus: str = "50% 60%"


@dataclass
class WeeklyPage:
    start: str
    end: str
    intro: str
    lead: Story
    stories: list[Story]
    briefly: str
    upcoming: list[tuple[date | None, str]]
    people: str                                     # markdown tabula
    days: list[tuple[str, str]]                     # (P, YYYY-MM-DD)
    extra: list[tuple[str, str]]                    # neparedzētas sadaļas: renderis tās neizmet
    problems: list[str] = field(default_factory=list)
    panels: list[Panel] = field(default_factory=list)
    top_topic: str = ""

    @property
    def all_stories(self) -> list[Story]:
        return [self.lead, *self.stories]


def parse_panels(visual: str, stories: int) -> tuple[list[Panel], list[str]]:
    """«galvenais; 1; 2 50/80» → paneļi un kļūdas. Ar kļūdu paneļu nav: nepareizs attēls pie stāsta ir sliktāks par veselu vāku."""
    line = _PANELS_RE.search(visual)
    found = [_PANEL_RE.fullmatch(p.strip()) for p in line[1].split(";")] if line else []
    if not 2 <= len(found) <= 3 or not all(found):
        return [], [f"«{VISUAL}»: vajag «- **Paneļi:** galvenais; 1; 2» (stāsts katram vāka panelim no kreisās, «-» = neviens)"]
    ids = [{"galvenais": 0, "-": None}.get(m[1], m[1]) for m in found]
    ids = [int(i) if i is not None else None for i in ids]
    used = [i for i in ids if i is not None]
    if 0 not in used or len(used) != len(set(used)) or len(used) < 2 or max(used) > stories:
        return [], [f"«{VISUAL}», Paneļi: vajag «galvenais» un vēl vismaz vienu esošu stāstu, katru vienreiz"]
    if any(m[2] and max(int(m[2]), int(m[3])) > 100 for m in found):
        return [], [f"«{VISUAL}», Paneļi: vieta attēlā ir 0–100"]
    return [Panel(i, f"{m[2]}% {m[3]}%") if m[2] else Panel(i) for i, m in zip(ids, found, strict=True)], []


def parse_weekly_page(content: str | None) -> WeeklyPage | None:
    """Jaunās formas pārskats pa daļām un visas tā formas kļūdas; None = cita forma."""
    text = (content or "").replace("\r\n", "\n").strip()
    if not (text.startswith("# Nedēļas pārskats") or re.search(rf"^## {LEAD}[ \t]*$", text, re.M)):
        return None
    problems: list[str] = []
    head, *parts = re.split(r"^## (.+?)[ \t]*$", text, flags=re.M)
    first, _, before = head.partition("\n")
    h1 = _H1_RE.fullmatch(first)
    start, end = h1.groups() if h1 else ("", "")
    try:
        end_day = date.fromisoformat(end)
        first_day = date.fromisoformat(start)
        whole_week = first_day.weekday() == 0 and first_day + timedelta(days=6) == end_day
    except ValueError:
        end_day, whole_week = None, False
    if not whole_week:
        problems.append("Jāsākas ar «# Nedēļas pārskats — YYYY-MM-DD līdz YYYY-MM-DD» (septiņas dienas no pirmdienas)")
    if before.strip():
        problems.append(f"Teksts vai komentārs pirms «## {LEAD}»: {before.strip()[:60]}")

    sections: dict[str, str] = {}
    extra = []
    for title, body in zip(parts[::2], parts[1::2], strict=True):
        if title not in _SECTIONS or title in sections:
            problems.append(f"Neparedzēta vai atkārtota sadaļa: ## {title}")
            extra.append((title, _COMMENT_RE.sub("", body).strip()))
        else:
            sections[title] = body
    problems += [f"Trūkst sadaļa: ## {t}" for t in (LEAD, MORE, PEOPLE, VISUAL) if t not in sections]

    def clean(where: str, body: str) -> str:
        if "<!--" in body or "-->" in body:
            problems.append(f"{where}: skeleta komentārs vai neatpazīts marķieris")
        return _COMMENT_RE.sub("", body).strip()

    def story(title: str, body: str, kinds: tuple[str, ...]) -> Story:
        title = clean("«### » virsraksts", title)
        found = [(m[1], int(m[2]), (m[3] or "").strip()) for m in _OBJECT_RE.finditer(body)]
        figures = _FIGURE_RE.findall(body)
        rest = _FIGURE_RE.sub("", _OBJECT_RE.sub("", body))
        out = Story(title, clean(f"«{title}»", rest), found[0] if found else None)
        if figures:
            out.figure, bad = parse_figure(*figures[0])
            problems.extend(f"«{title}», SKAITĻI: {b}" for b in bad)
            if "SKAITĻI" not in kinds:
                problems.append(f"«{title}»: SKAITĻI drīkst būt tikai galvenajā stāstā")
        if len(found) + len(figures) > 1:
            problems.append(f"«{title}»: {len(found) + len(figures)} objekti, drīkst būt viens")
        for kind, _, caption in found:
            if kind not in kinds:
                problems.append(f"«{title}»: šeit drīkst būt tikai {' vai '.join(kinds)}")
            if kind == "BALSOJUMS" and not caption:
                problems.append(f"«{title}»: marķierim BALSOJUMS vajag parakstu aiz «|»")
            if re.search(r"[<\[*]", caption):
                problems.append(f"«{title}»: objekta parakstā tikai teksts, bez saitēm un marķējuma")
        return out

    lead = story(LEAD, sections.get(LEAD, ""), ("PRETRUNA", "BALSOJUMS", "SKAITĻI"))
    intro, _, lead.text = lead.text.partition("\n\n")
    lead.text = lead.text.strip()
    if LEAD in sections and not (intro and lead.text):
        problems.append(f"«{LEAD}»: vajag ievadu un aiz tā vismaz vienu rindkopu")

    loose, *more = re.split(r"^### (.+?)[ \t]*$", sections.get(MORE, ""), flags=re.M)
    if clean(f"«{MORE}»", loose):
        problems.append(f"«{MORE}»: teksts pirms pirmā «### » virsraksta")
        extra.append((MORE, _COMMENT_RE.sub("", loose).strip()))
    stories = [story(t, b, ("BALSOJUMS",)) for t, b in zip(more[::2], more[1::2], strict=True)]
    problems += [f"«{s.title}»: stāstam nav teksta" for s in stories if not s.text]
    if MORE in sections and not MORE_STORIES[0] <= len(stories) <= MORE_STORIES[1]:
        problems.append(f"«{MORE}»: {len(stories)} stāsti (jābūt {MORE_STORIES[0]}–{MORE_STORIES[1]} «### »)")

    briefly = clean(f"«{BRIEFLY}»", sections.get(BRIEFLY, ""))
    upcoming: list[tuple[date | None, str]] = []
    for line in filter(str.strip, clean(f"«{NEXT}»", sections.get(NEXT, "")).splitlines()):
        m = _NEXT_RE.fullmatch(line.strip())
        try:
            day = date(int(m[3]), int(m[2]), int(m[1])) if m else None
        except ValueError:
            day = None
        if day is None or (end_day and day <= end_day):
            problems.append(f"«{NEXT}»: vajag «- DD.MM.GGGG: teksts» ar datumu pēc pārskata nedēļas: {line[:50]}")
        upcoming.append((day, m[4] if m else line.strip().removeprefix("- ")))
    upcoming.sort(key=lambda u: u[0] or date.max)
    problems += [f"«{t}» ir tukša: sadaļu dzēs" for t, filled in ((BRIEFLY, briefly), (NEXT, upcoming))
                 if t in sections and not filled]

    listed = _PEOPLE_RE.fullmatch(sections.get(PEOPLE, "").strip())
    if PEOPLE in sections and not listed:
        problems.append(f"«{PEOPLE}»: sadaļa atšķiras no skeleta (WEEKLY_STATS, tabula, dienu saites)")
    table = listed["table"] if listed else ""
    clean(f"«{VISUAL}»", sections.get(VISUAL, ""))
    panels, bad = parse_panels(sections.get(VISUAL, ""), len(stories))
    problems += bad if VISUAL in sections else []
    days = [(label.rstrip("."), day) for label, day in _DAY_LINK_RE.findall((listed and listed["days"]) or "")]
    if any(not start <= day <= end for _, day in days):
        problems.append(f"«{PEOPLE}»: dienas pārskata saite ārpus nedēļas (atšķiras no skeleta)")
    return WeeklyPage(start, end, intro, lead, stories, briefly, upcoming, table, days, extra, problems,
                      panels, listed["topic"] if listed else "")


def show_captions(content: str) -> str:
    """Objektu marķieri → to publiskie paraksti («Paraksts: …»), rindu skaits nemainās.

    Lapā paraksts ir `<figcaption>`, ne rindkopa, tāpēc «17. decembrī …» sākumā
    nav saraksta slazds; priekšvārds to pasaka arī linterim.
    """
    content = _FIGURE_RE.sub(
        lambda m: "Paraksts: " + parse_figure(m[1], m[2])[0].as_text() + "\n" * m[0].count("\n"), content)
    return re.sub(r"<!--\s*(?:BALSOJUMS|PRETRUNA):\s*\d+\s*(?:\|\s*(.*?)\s*)?-->",
                  lambda m: (f"Paraksts: {m[1]}" if m[1] else "")
                  + "\n" * (m[0].count("\n") - (m[1] or "").count("\n")),
                  content, flags=re.S)


def public_text(content: str) -> str:
    """Teksts, ko redz lasītājs: objektu paraksti paliek, citi komentāri ne (rindu skaits nemainās)."""
    return _COMMENT_RE.sub(lambda m: "\n" * m[0].count("\n"), show_captions(content))


def repeated_sources(page: WeeklyPage) -> list[tuple[str, list[str]]]:
    """Saites divās sadaļās; «Ko gaidīt» drīkst atkārtot viena stāsta avotu."""
    places: dict[str, list[str]] = {}
    for where, text in ((LEAD, f"{page.intro}\n{page.lead.text}"), *((s.title, s.text) for s in page.stories),
                        (BRIEFLY, page.briefly), (NEXT, "\n".join(t for _, t in page.upcoming))):
        for url in dict.fromkeys(re.findall(r"\]\((https?://[^)\s]+)\)", text)):
            places.setdefault(url, []).append(where)
    return [(url, where) for url, where in places.items()
            if len(where) > 1 and not (len(where) == 2 and where[1] == NEXT and where[0] != BRIEFLY)]


# ── Garums ───────────────────────────────────────────────────────────────────

HEADLINE_CHARS = (1, 60)
INTRO_SENTENCES = (2, 2)
INTRO_WORDS = (1, 40)
LEAD_WORDS = (90, 130)
STORY_WORDS = (60, 100)
_WORD_RE = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*|\d+(?:[.,]\d+)*")


def _words(text: str) -> int:
    """Vārdi bez avotu iekavām «([lsm.lv](…))»; citai saitei skaita etiķeti."""
    text = re.sub(r"\s*\(\[[^\]]*\]\([^)\s]*\)\)", "", text)
    return len(_WORD_RE.findall(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)))


def length_report(page: WeeklyPage, headline: str) -> list[tuple[str, int, int, int]]:
    """(kas, cik, no, līdz) katrai garuma latiņai. Tikai ziņo, glabāšanu neaptur."""
    from src.lv_style import _sentences

    intro = re.sub(r"\s*\(\[[^\]]*\]\([^)\s]*\)\)", "", page.intro)
    return [
        ("virsraksts, zīmes", len(headline), *HEADLINE_CHARS),
        ("ievads, teikumi", len(_sentences(intro)), *INTRO_SENTENCES),
        ("ievads, vārdi", _words(page.intro), *INTRO_WORDS),
        (f"{LEAD}, vārdi bez ievada", _words(page.lead.text), *LEAD_WORDS),
        *((f"{s.title}, vārdi", _words(s.text), *STORY_WORDS) for s in page.stories),
    ]
