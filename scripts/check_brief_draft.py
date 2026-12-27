"""Pārskata priekšpārbaude pirms korektūras. Tikai ziņo, tekstu nemaina."""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.briefs import brief_subject_date  # noqa: E402
from src.db import get_db  # noqa: E402
from src.lv_style import _sentences, long_sentences  # noqa: E402
from src.support import unverbatim_quotes  # noqa: E402
from src.weekly_page import public_text  # noqa: E402

_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_DATE = re.compile(
    r"\b(?:vakar|aizvakar|(?:pirm|otr|treš|cetur|piekt|sest|svēt)dien\w*|\d{1,2}\.\s*"
    r"(?:\d{1,2}\.|janvār|februār|mart|aprīl|maij|jūnij|jūlij|august|septembr|oktobr|novembr|decembr))", re.I)
# «18. decembrī», «18.12.2026.» — kalendāra datums, ne skaitlis no avota.
_CALENDAR = re.compile(
    r"(?<!\w)\d{1,2}\.\s*(?:\d{1,2}\.(?:\s*\d{4}\b)?|(?:janvār|februār|mart|aprīl|maij|jūnij|jūlij|august|"
    r"septembr|oktobr|novembr|decembr)\w*)", re.I)
# Ziņojuma darbības vārdi tagadnē; agrāku izteikumu raksta pagātnē (brief-writer.md 21. punkts).
_PRESENT = re.compile(
    r"\b(?:saka|raksta|sauc|jautā|atzīst|apgalvo|uzskata|cer|vērtē|norāda|skaidro|pauž|uzsver|aicina|"
    r"brīdina|iebilst|kritizē|atbild|paziņo|vēsta)\b", re.I)
_NUMBER = re.compile(r"(?<!\w)\d+(?:[.,] ?\d+)?")


def _numbers(text: str) -> set[str]:
    return {n.replace(" ", "").replace(".", ",") for n in _NUMBER.findall(text)}


def _stated_days(db, url: str) -> list[str]:
    return [r[0][:10] for r in db.execute(
        "SELECT stated_at FROM claims WHERE source_url=? AND claim_type='position' AND stated_at IS NOT NULL",
        (url,))]


def _without_stance_cells(db, line: str, urls: list[str]) -> str:
    """Tabulas rinda bez šūnām, kas ir burtiski `claims.stance` — tās jau pārbauda `@stance-checker`."""
    stances = {(r[0] or "").strip() for url in urls for r in db.execute(
        "SELECT stance FROM claims WHERE source_url=? AND claim_type='position'", (url,))}
    return " | ".join(c for c in line.split("|") if c.strip() not in stances)


def inspect_draft(db, content: str, day: str) -> list[str]:
    # Preserve original line numbers while skipping editorial instructions.
    body = re.split(r"^## Vizuālais brief\b", content, maxsplit=1, flags=re.M)[0]
    body = public_text(body)
    findings = []
    checked = linked = resolved = 0
    for i, line in enumerate(body.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("#", '<span class="bloc-explainer">')):
            continue
        table = line.lstrip().startswith("|")
        links = _LINK.findall(line)
        if table and not links:
            continue
        checked += 1
        # Iekšējā saite «[visa pretruna](/pretrunas/99.html)» ir teksts; tās numurs nav skaitlis.
        text = re.sub(r"\[([^\]]+)\]\(/[^)\s]*\)", r"\1", _LINK.sub("", line)).replace("**", "").strip()
        if not table:
            for n, start in long_sentences(text):
                findings.append(f"{i}. rinda [garums] {n} vārdi — {start}")
        sources, earlier = [], set()
        for label, url in links:
            linked += 1
            doc = db.execute("SELECT content, source_domain FROM documents WHERE source_url=? "
                             "ORDER BY id DESC LIMIT 1", (url,)).fetchone()
            host = (urlsplit(url).hostname or "").lower().removeprefix("www.")
            publisher = (doc["source_domain"] or "").lower().removeprefix("www.") if doc else ""
            shown = label.lower().removeprefix("www.")
            if re.fullmatch(r"[\w.-]+\.[a-z]{2,}", shown) and shown not in (host, publisher):
                findings.append(f"{i}. rinda [avots] {label} → {host}")
            if doc and doc["content"]:
                resolved += 1
                sources.append(doc["content"])
            else:
                findings.append(f"{i}. rinda [nav teksta] {url}")
            if not table:
                earlier.update(d for d in _stated_days(db, url) if d < day)
        if earlier and not _DATE.search(text):
            findings.append(f"{i}. rinda [datums] Agrāks izteikums — {', '.join(sorted(earlier))}")
        for sentence in () if table else _sentences(line):
            days = {d for _, url in _LINK.findall(sentence) for d in _stated_days(db, url)}
            verb = _PRESENT.search(re.sub(r"«[^»]*»", "", _LINK.sub("", sentence)))
            if days and verb and max(days) < day:
                findings.append(f"{i}. rinda [tagadne] «{verb[0]}», izteikums {max(days)} — {sentence.strip()[:60]}")
        if not sources:
            continue
        quoted = _LINK.sub("", _without_stance_cells(db, line, [u for _, u in links])) if table else text
        for quote in unverbatim_quotes(quoted, "\n".join(sources)):
            findings.append(f"{i}. rinda [citāts] Avotu tekstā nav «{quote}»")
        # Table counts, dates and vote tallies are checked separately.
        prose = text.split("|")[3] if table and text.count("|") >= 5 else text
        original = "\n".join(sources)
        for token in sorted(set(re.findall(r"\b[A-ZĀČĒĢĪĶĻŅŠŪŽ]{3,}\b", prose))):
            forms = set(re.findall(rf"\b{token}\b", original, re.I))
            if forms and token not in forms:
                findings.append(f"{i}. rinda [rakstība] {token} — avotā {', '.join(sorted(forms))}")
        for number in sorted(_numbers(_CALENDAR.sub(" ", prose)) - _numbers(original)):
            findings.append(f"{i}. rinda [skaitlis] {number} nav atrodams piesaistītajā tekstā")
    print(f"Pārbaudītas {checked} rindas · datubāzē atrasti {resolved}/{linked} saišu teksti · "
          f"pārskatāmi {len(findings)} gadījumi")
    return findings


def write_sources(db, content: str, out: Path) -> tuple[int, int, list[int]]:
    """Katrai prozas rindai — tās teksts un piesaistīto avotu pilnie teksti (katrs avots vienreiz)."""
    body = re.split(r"^## Vizuālais brief\b", content, maxsplit=1, flags=re.M)[0]
    seen: dict[str, bool] = {}
    parts, unlinked = [], []
    for i, line in enumerate(body.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("|", "#", "<")):
            continue
        links = _LINK.findall(line)
        if not links:
            unlinked.append(i)
            continue
        parts.append(f"\n===== {i}. RINDA\n{_LINK.sub('', line).strip()}")
        for _, url in links:
            if url in seen:
                parts.append(f"--- {url} (teksts augstāk)")
                continue
            doc = db.execute("SELECT id, title, content FROM documents WHERE source_url=? "
                             "ORDER BY id DESC LIMIT 1", (url,)).fetchone()
            seen[url] = bool(doc and doc["content"])
            parts.append(f"--- {url} · dok. {doc['id']} · {doc['title'] or ''}\n{doc['content']}"
                         if seen[url] else f"--- {url} · NAV TEKSTA DATUBĀZĒ")
    out.write_text("\n".join(parts), encoding="utf-8")
    return sum(seen.values()), len(seen), unlinked


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument("--note", type=int)
    parser.add_argument("--day", type=date.fromisoformat, help="Pārskata diena failam")
    parser.add_argument("--sources", type=Path, help="Fails, kurā ierakstīt prozas rindas ar to avotu tekstiem")
    args = parser.parse_args(argv)
    db = get_db()
    try:
        if args.file:
            if not args.day:
                parser.error("--file prasa --day")
            content, day = args.file.read_text(encoding="utf-8-sig"), args.day.isoformat()
        else:
            note = db.execute("SELECT topic, content, created_at, note_type FROM context_notes "
                              "WHERE id=? AND note_type IN ('daily_brief', 'weekly_brief')", (args.note,)).fetchone()
            if not note:
                parser.error("Pārskats nav atrasts.")
            day = brief_subject_date(*note[:3])
            if note["note_type"] == "weekly_brief":  # temats ir pirmdiena, bet raksta par visu nedēļu
                day = (date.fromisoformat(day) + timedelta(days=6)).isoformat()
            content = note["content"]
        if not day or not (content or "").strip():
            parser.error("Nav pārskata teksta vai datuma.")
        for item in inspect_draft(db, content, day):
            print(item)
        if args.sources:
            found, total, unlinked = write_sources(db, content, args.sources)
            print(f"Avoti: {found}/{total} teksti → {args.sources} · bez saites (avotu meklē pats): "
                  f"{len(unlinked)} rindas {unlinked}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
