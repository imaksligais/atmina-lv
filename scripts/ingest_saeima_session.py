"""Saeimas sēdes ielāde: ievākšana mapē un glabāšana DB.

    .venv/Scripts/python.exe scripts/ingest_saeima_session.py fetch --date 2026-12-17 --dir .scratch/saeima-2026-12-17
    .venv/Scripts/python.exe scripts/ingest_saeima_session.py store --dir .scratch/saeima-2026-12-17
    .venv/Scripts/python.exe scripts/ingest_saeima_session.py store --dir .scratch/saeima-2026-12-17 --apply

`fetch` saglabā visu, ko titania par datuma sēdēm rāda: kalendāru, katru `nr={uuid}`
darba kārtību, dzīvo `actual=1` lapu, `getTechDKP`, visas balsojumu lapas un dokumentu lapas
(darba kārtībā esošie, nepabeigtie un pēdējo 60 dienu likumi: prezidents tos var atdot). Dzīvās
lapas nākamajā dienā ir tukšas, tāpēc to palaiž sēdes dienā, arī vairākas reizes:
katrs skrējiens pievieno `runs/<laiks>.json`, neko vecu nepārraksta.

`store` strādā tikai no mapes (tīkls nav vajadzīgs) un no `summaries.json`, ko raksta
aģents. Bez `--apply` tas pārbauda, izdrukā saucējus un uzraksta `plan.txt`. Jebkurš
STOP = DB netiek rakstīts nekas. Atkārtots skrējiens papildina tikai to, kā trūkst
(balsojums, pozīcijas, posms); DB jau esošu vērtību tas nemaina, tikai nosauc atšķirību.
Lēmumus bez balsojuma («Nod. kom.», atdots likums) un trūkstošu iesniedzēju, komisiju, referentu un
priekšlikumu termiņus ņem no dokumenta lapas; šos trīs pārraksta ar jaunāko nolasīto.
Kad visi mapes balsojumi ir DB, arī skrējiens bez `--apply` izdrukā gala vārtus.

`summaries.json`: {"2026-12-17 10:05:00": {…}, …}, viens ieraksts balsojumam. Lauki:
  summary            obligāts (reģistrācijai to ieliek skripts)
  petition_decision  kolektīvā iesnieguma lēmumam (`petition_decision_verb()`)
  document_nr        obligāts, ja motīvā nav tieši viena numura; null = bez dokumenta
  stage              obligāts, ja numura motīvā nav; citādi labo posmu no motīva
  result             "none" = pārbalsota balsojuma pirmais mēģinājums, iznākuma nav;
                     "computed" = etiķetes nebūs, der balsu aprēķins
  reason             obligāts pie document_nr, stage un result; atļauj arī to, ko
                     izvadē atzīmē «der ar `reason`»
  note               brīvs teksts, netiek glabāts
Likumprojektam, par ko sēdē nebija balsojuma par saturu: {"64/Lp15": {"summary": "…"}}. Tas ir apraksts
likumprojekta lapā; pārējiem to ņem no balsojuma kopsavilkuma.

Izejas kods: 0 tīrs; 1 `store` STOP vai kas palicis nepabeigts; 2 ievākšana nepilnīga.
"""
from __future__ import annotations

import argparse
import hashlib
import html as html_mod
import json
import re
import sqlite3
import sys
import time
import urllib.parse
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import src.db  # noqa: E402
from scripts.audit_saeima_agenda_parity import _DKID_RE, _dashed  # noqa: E402
from scripts.p3_backfill_year_urllib import (  # noqa: E402
    _DRAW_DKP_ARG_RE, _DRAW_DKP_PR_RE, _DRAW_DKP_UNID_ARG, TechDKPError, _fetch, _page_vote_urls,
    _parse_vote_page, _tech_points, _to_vote_result, collect_agenda_votes,
)
from src.preflight import ensure_embeddings_live  # noqa: E402
from src.saeima import (  # noqa: E402
    _canonicalize_stage_name, _reading_from_motif, append_bill_stage, extract_agenda_result_labels,
    generate_claims_from_votes, init_saeima_bills, init_saeima_tables, match_deputies_to_politicians,
    match_submitters_to_politicians, store_vote, unmatched_deputies, upsert_bill,
)
from src.saeima.bill_sync import (  # noqa: E402
    CONTENT_STAGES, describe_bill, fetch_bill_page, file_time, missing_decisions, missing_submitter, new_facts,
    write_facts, write_missing,
)
from src.saeima.bills import (  # noqa: E402
    _DOCUMENT_NR_RE, KNOWN_INSTITUTIONAL_SUBMITTERS, bill_summary_problem, canonical_submitter,
)
from src.saeima.convocation import (  # noqa: E402
    BILL_SUFFIX, SAEIMA_CONVOCATION, base_url, bill_document_url, bill_type_from_nr,
)
from src.saeima.petitions import (  # noqa: E402
    DECISION_FORWARD, DECISION_REJECT, DECISION_SHELVE, is_petition_decision_vote,
    petition_polarity_problem,
)
from src.saeima.summaries import summary_readability_problems, votes_summary_readability  # noqa: E402
from src.saeima.unloadable import is_unloadable  # noqa: E402
from src.saeima.votes import (  # noqa: E402
    _BALLOT_VALUES_THAT_ARE_POSITIONS, REGISTRATION_MOTIF_PREFIX, _build_name_index, _exact_match,
    bill_votes_missing_summary, petition_votes_polarity, stance_summary_case,
)

RETRIES, RETRY_PAUSE = 4, 3  # titania reizēm neatbild; mēģinājumi un sekundes starp tiem

REGISTRATION_SUMMARY = ("Deputātu klātbūtnes reģistrācija — procesuāla kvoruma pārbaude, "
                        "nav saturisks balsojums.")
SENTINEL_PREFIX = "Kopsavilkums nav pieejams"
ONLY_THIS_VOTE = "Šis balsojums izšķīra tikai"
ENTRY_KEYS = {"summary", "petition_decision", "document_nr", "stage", "result", "reason", "note"}
OVERRIDE_KEYS = {"document_nr", "stage", "result"}
PETITION_DECISIONS = (DECISION_REJECT, DECISION_FORWARD, DECISION_SHELVE)

_CALENDAR_RE = re.compile(r'dCC\("[^"]*","(\d{4})","(\d{1,2})","([^"]*)","[^"]*","[^"]*","([0-9a-fA-F-]{36})"\)')
_ITEM_LINK_RE = re.compile(r'addVotesLink\("([A-F0-9]{32})","([A-F0-9]{32})"')
_NR_RE = re.compile(rf"\d+/{BILL_SUFFIX}")
# Balsojums par gaitu, arī ja motīvs nosauc lasījumu; darba kārtība tam etiķeti nerāda.
_PROCEDURAL_MOTIF_RE = re.compile(
    r"atzīšanu par steidzamu|darba kārtīb|iesniegšanas termiņ|pārbalso|^Par nodošanu ")
_CONDITIONAL_RE = re.compile(r"\b(?:būtu|varētu|drīkstētu|paliktu|maksātu)\b")
_TALLY_RE = re.compile(r"\b(\d{1,3})\s*:\s*(\d{1,3})\b")
_READING_OUTCOME_RE = re.compile(r"lasījumā (?:atbalstīt|pieņemt|noraidīt)")


# ---------------------------------------------------------------------------
# Ievākšana
# ---------------------------------------------------------------------------

class FetchError(RuntimeError):
    """Lapa neatvērās arī pēc atkārtojumiem."""


def _get(url: str) -> str:
    for left in range(RETRIES - 1, -1, -1):
        try:
            return _fetch(url)
        except Exception as e:  # urllib un http.client kļūdām nav kopīgas klases
            if not left:
                raise FetchError(f"{url}: {type(e).__name__} {e}") from e
            time.sleep(RETRY_PAUSE)
    raise AssertionError("RETRIES >= 1")


def sitting_uuids(calendar_html: str, day: str) -> tuple[int, list[str]]:
    """(kalendāra rindas, datuma sēžu UUID). «10 / 17» = 10. datuma sēdes turpinājums 17. datumā."""
    rows = _CALENDAR_RE.findall(calendar_html)
    out = [uuid.lower() for y, m, label, uuid in rows
           if (d := re.findall(r"\d+", label)) and f"{y}-{int(m):02d}-{int(d[-1]):02d}" == day]
    return len(rows), list(dict.fromkeys(out))


def bills_to_recheck(db_path: str, day: str) -> list[str]:
    """Šīs Saeimas nepabeigtie dokumenti un 60 dienu likumi un pieprasījumi: par tiem lemj arī bez darba
    kārtības rindas (komisija, termiņš, ministra atbilde)."""
    with _open(db_path) as db:
        return [r[0] for r in db.execute(
            """SELECT document_nr FROM saeima_bills b WHERE
                 (current_status = 'procesā' AND bill_type IN (?, ?, ?)) OR (current_status = 'pieņemts' AND
                   bill_type NOT LIKE 'Lm%' AND
                   (SELECT MAX(stage_date) FROM saeima_bill_stages WHERE bill_id = b.id) >= date(?, '-60 day'))""",
            (*(f"{kind}{SAEIMA_CONVOCATION}" for kind in ("Lp", "Lm", "P")), day))]


def fetch(dates: list[str], folder: Path, db_path: str) -> int:
    base = base_url()
    calendar = _get(f"{base}/DK?ReadForm&calendar=1")
    uuids: list[str] = []
    for day in dates:
        rows, found = sitting_uuids(calendar, day)
        print(f"{day}: kalendārā {rows} rindas, sēdes {len(found)} {found}")
        if not found:
            print("STOP: kalendārā šim datumam nav sēdes (vai mainīts kalendāra formāts, T12).")
            return 2
        uuids += [u for u in found if u not in uuids]

    (folder / "pages").mkdir(parents=True, exist_ok=True)
    (folder / "runs").mkdir(exist_ok=True)

    def save(page: str) -> str:
        name = hashlib.sha1(page.encode("utf-8")).hexdigest()[:16] + ".html"
        path = folder / "pages" / name
        if not path.exists():
            path.write_bytes(page.encode("utf-8"))
        return name

    run = {"dates": dates, "base": base, "calendar": save(calendar), "agendas": [], "votes": {},
           "bills": {}, "bills_unread": {}, "errors": [], "done": False}
    run_file = folder / "runs" / f"{datetime.now():%Y-%m-%dT%H%M%S.%f}.json"

    def checkpoint() -> None:
        tmp = run_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(run_file)

    def failed(what: str) -> None:
        run["errors"].append(what)
        print(f"  KĻŪDA {what}")

    checkpoint()
    todo: list[str] = []

    def agenda(form: str, sitting: str, url: str, page: str) -> None:
        actual = form == "actual"
        entry = {"form": form, "sitting": sitting, "url": url, "actual": actual, "file": save(page), "tech": []}
        run["agendas"].append(entry)

        def tech(tech_url: str) -> str:
            tech_page = _get(tech_url)
            entry["tech"].append({"url": tech_url, "file": save(tech_page)})
            return tech_page

        points = len(_DRAW_DKP_PR_RE.findall(page))
        if not points:
            failed(f"{form}: darba kārtībā 0 punktu (T12): {url}")
        try:
            r = collect_agenda_votes(page, base, fetch=tech, actual=actual)
            votes, note = r["union"], f"apakšpunktu lapas {r['tech_fetched']}"
        except (TechDKPError, FetchError) as e:
            failed(f"{form}: {e}")
            votes, note = _page_vote_urls(page, base), "apakšpunkti NEPILNĪGI"
        labels = len(extract_agenda_result_labels(page, base))
        print(f"  {form}: punkti {points}, balsojumu saites {len(votes)}, {note}, etiķetes {labels}"
              + ("  ← 0 balsojumu" if points and not votes else ""))
        todo.extend(u for u in votes if u not in todo)
        checkpoint()

    actual_url = f"{base}/DK?ReadForm&actual=1"
    for form in [*uuids, "actual"]:
        sitting = form
        url = actual_url if form == "actual" else f"{base}/DK?ReadForm&nr={form}"
        try:
            page = _get(url)
        except FetchError as e:
            failed(f"{form}: {e}")
            continue
        if form == "actual":
            if 'actualXML_DkId=""' in page and not _DRAW_DKP_PR_RE.search(page):
                print("  actual: dzīvas sēdes šobrīd nav, izlaista")
                continue
            m = _DKID_RE.search(page)
            if not m:
                failed("actual: lapā nav `actualXML_DkId` (T12)")
                continue
            sitting = _dashed(m.group(1))
            if sitting not in uuids:
                print(f"  actual: rāda citu sēdi ({sitting}), izlaista")
                continue
        agenda(form, sitting, url, page)

    moments, empty = set(), 0
    for i, url in enumerate(todo, 1):
        try:
            page = _get(url)
        except FetchError as e:
            failed(str(e))
            continue
        run["votes"][url] = save(page)
        p = _parse_vote_page(page)
        if p["motif"] and p["deputies"] and p["date"]:
            moments.add((p["date"], p["time"]))
        else:
            empty += 1
            print(f"  tukša balsojuma lapa: {url}")
        if not i % 25:
            checkpoint()
    by_day = Counter("-".join(reversed(d.split("."))) for d, _ in moments)
    for day in dates:
        if not by_day[day]:
            failed(f"{day}: 0 nolasāmu balsojumu — STOP, ne tukša sēde (T8, T12)")
    on_agenda = {nr for a in run["agendas"] for nr in _NR_RE.findall((folder / "pages" / a["file"]).read_text(encoding="utf-8"))}
    numbers = sorted(on_agenda | set(bills_to_recheck(db_path, max(dates))))
    for nr in numbers:  # kļūda te sēdes glabāšanu neaptur; `store` to nosauc
        try:
            run["bills"][nr] = save(fetch_bill_page(nr, _get))
        except (FetchError, LookupError) as e:
            run["bills_unread"][nr] = str(e)
            print(f"  KĻŪDA dokumenta lapa: {e}")
    print(f"dokumentu lapas {len(run['bills'])} no {len(numbers)} (darba kārtībā {len(on_agenda)})")
    run["done"] = True
    checkpoint()

    print(f"balsojumu saites {len(todo)}, saglabātas lapas {len(run['votes'])}, tukšas {empty}, "
          f"balsojumi {len(moments)} {dict(by_day)}")
    print(f"skrējiens: {run_file}")
    if run["errors"]:
        print(f"STOP: ievākšana nepilnīga, kļūdas {len(run['errors'])}; palaid vēlreiz.")
        return 2
    return 0


# ---------------------------------------------------------------------------
# Mapes nolasīšana (bez DB)
# ---------------------------------------------------------------------------

def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", html_mod.unescape(text)).strip()


def _agenda_items(page: str, tech: list[tuple[str, str]], base: str):
    """([(nr, nosaukums, iesniedzējs)], {saite: punkta nr}, {saite: rindas nosaukums})."""
    links: dict[str, list[str]] = {}
    for item, vote in (m for source in (page, *(t[1] for t in tech)) for m in _ITEM_LINK_RE.findall(source)):
        links.setdefault(item, []).append(f"{base}/0/{vote}?OpenDocument")
    items, parents, point_nr, titles = [], {}, {}, {}
    for source in (page, *(t[1] for t in tech)):
        for call in _DRAW_DKP_PR_RE.finditer(source):
            args = _DRAW_DKP_ARG_RE.findall(call.group(1))
            if len(args) > 6:
                for url in _page_vote_urls(call.group(0), base) + links.get(args[_DRAW_DKP_UNID_ARG].strip(), []):
                    titles.setdefault(url, _flat(urllib.parse.unquote(args[2])))
    for call in _DRAW_DKP_PR_RE.finditer(page):
        args = _DRAW_DKP_ARG_RE.findall(call.group(1))
        nr = next((a for a in args if _NR_RE.fullmatch(a)), None)
        if not nr or len(args) <= 6:
            continue
        items.append((nr, _flat(urllib.parse.unquote(args[2])), _flat(args[6])))
        unid = args[_DRAW_DKP_UNID_ARG].strip()
        point_nr.setdefault(unid, nr)
        for url in _page_vote_urls(call.group(0), base) + links.get(unid, []):
            parents.setdefault(url, nr)
    for tech_url, tech_page in tech:  # ievākšanas secībā: vecāks vienmēr pirms bērna
        nr = point_nr.get(re.search(r"[?&]dkp=([^&]+)", tech_url).group(1))
        if nr:
            for url in _page_vote_urls(tech_page, base):
                parents.setdefault(url, nr)
            for unid in _tech_points(tech_page):
                point_nr.setdefault(unid, nr)
    return items, parents, titles


def read_folder(folder: Path, known_urls: dict[str, tuple[str, str]], stops: list[str], notes: list[str],
                leftovers: list[str]):
    """({(datums, laiks): balsojums}, {nr: dokuments}) no visiem skrējieniem kopā.

    Balsojuma identitāte ir (datums, laiks): dzīvā punkta saite rāda pēdējo balsojumu,
    tāpēc pēc pārbalsošanas tā pati saite citā skrējienā nozīmē citu balsojumu.
    """
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "runs").glob("*.json"))]
    if not runs:
        stops.append(f"{folder}: nav neviena ievākšanas skrējiena")
        return {}, {}
    latest = {day: run for run in runs for day in run["dates"]}  # jaunākais skrējiens katram datumam
    for day, run in latest.items():
        if not run["done"] or run["errors"]:
            stops.append(f"{day}: pēdējais ievākšanas skrējiens ir nepilnīgs ({len(run['errors'])} kļūdas): "
                         "palaid `fetch` vēlreiz")

    def page(name: str) -> str:
        return (folder / "pages" / name).read_text(encoding="utf-8")

    parsed: dict[str, dict] = {}
    votes: dict[tuple[str, str], dict] = {}
    bills: dict[str, dict] = {}
    read_as: dict[str, set] = {}       # saite → balsojumi, ko tā rādījusi
    no_ballots: dict[tuple[str, str], str] = {}
    pages_titles: list[tuple[str, dict[str, tuple]]] = []  # (forma, {saite: (sēde, nosaukums)})
    for run in runs:
        is_latest = any(run is r for r in latest.values())
        moment_of = {}
        for url, name in run["votes"].items():
            if name not in parsed:
                parsed[name] = _parse_vote_page(page(name))
            p = parsed[name]
            iso = "-".join(reversed(p["date"].split("."))) if p["date"] else ""
            if not (p["motif"] and p["deputies"] and iso and p["time"]):
                if iso and p["time"] and p["motif"]:
                    read_as.setdefault(url, set()).add((iso, p["time"]))
                    if not is_unloadable(iso, p["time"]):
                        no_ballots[(iso, p["time"])] = p["motif"]
                continue
            key = moment_of[url] = (iso, p["time"])
            read_as.setdefault(url, set()).add(key)
            v = votes.setdefault(key, {"page": p, "url": url, "label": None, "parent": None})
            if v["page"] != p:
                stops.append(f"{' '.join(key)}: saites rāda atšķirīgus datus ({v['url']} un {url})")
            if "parentID=" not in url:
                v["url"] = url  # pastāvīgā saite; pārarhivējot der jaunākā
        labels: dict[tuple[str, str], str] = {}
        for agenda in run["agendas"]:
            tech = [(t["url"], page(t["file"])) for t in agenda["tech"]]
            main = page(agenda["file"])
            for html in (main, *(t[1] for t in tech)):
                for url, label in extract_agenda_result_labels(html, run["base"]).items():
                    if key := moment_of.get(url):
                        if labels.setdefault(key, label) != label and is_latest:
                            stops.append(f"{' '.join(key)}: vienā skrējienā divas etiķetes "
                                         f"«{labels[key]}» un «{label}»")
            items, parents, titles = _agenda_items(main, tech, run["base"])
            pages_titles.append((agenda["form"], {u: (agenda["sitting"], title) for u, title in titles.items()}))
            for nr, title, submitter in items:
                b = bills.setdefault(nr, {"title": title, "submitter": submitter, "seen": []})
                b["submitter"] = b["submitter"] or submitter
                if submitter and submitter not in b["seen"]:
                    b["seen"].append(submitter)
            for url, nr in parents.items():
                if key := moment_of.get(url):
                    votes[key]["parent"] = votes[key]["parent"] or nr
        for key, label in labels.items():
            old = votes[key]["label"]
            if old and old != label:
                notes.append(f"{' '.join(key)}: etiķete mainījusies «{old}» → «{label}», der jaunākā")
            votes[key]["label"] = label
    for key, motif in no_ballots.items():
        if key not in votes and key not in set(known_urls.values()):
            leftovers.append(f"{' '.join(key)}: lapā nav deputātu balsu (aizklāts balsojums?), netiek glabāts; "
                             f"pārbaudi un pieraksti `src/saeima/unloadable.py` | {motif}")
    # Saite, ko neviens skrējiens nav nolasījis: vai tas pats balsojums ir nolasīts ar citu saiti?
    # Dzīvajai un pastāvīgajai saitei kopīgs ir tikai rindas nosaukums, tāpēc salīdzina skaitu.
    read_titles: dict[tuple, set] = {}
    for _, titles in pages_titles:
        for url, title in titles.items():
            read_titles.setdefault(title, set()).update(
                read_as.get(url) or ({known_urls[url]} if url in known_urls else ()))
    unread = {}
    for form, titles in pages_titles:
        count = Counter(titles.values())
        for url, title in titles.items():
            if url not in read_as and url not in known_urls and len(read_titles[title]) < count[title]:
                unread[url] = f"{url}: balsojums nav nolasīts nevienā skrējienā ({form}) | {title[1]}"
    leftovers += unread.values()
    # Pārbalsojot dzīvā saite pāriet jaunajam balsojumam: vecajam savas saites vairs nav.
    # `saeima_votes.url` ir unikāla, un `store_vote()` divus balsojumus klusi sapludinātu.
    owner = {v["url"]: key for key, v in sorted(votes.items())}
    for key, v in votes.items():
        if owner[v["url"]] != key or known_urls.get(v["url"], key) != key:
            v["url"] = None
    print(f"mape: skrējieni {len(runs)}, balsojumu lapas {len(parsed)}, balsojumi {len(votes)}, "
          f"dokumenti darba kārtībās {len(bills)}")
    return dict(sorted(votes.items())), bills


def read_summaries(path: Path, votes: dict, stops: list[str]) -> tuple[dict[tuple[str, str], dict], dict[str, str]]:
    """→ (balsojumu ieraksti, {likumprojekta numurs: apraksts})."""
    if not path.exists():
        return {}, {}

    def pairs(items):
        keys = [k for k, _ in items]
        for k in {k for k in keys if keys.count(k) > 1}:
            stops.append(f"{path.name}: atslēga {k!r} ir divreiz")
        return dict(items)

    out, texts = {}, {}
    for key, e in json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs).items():
        if re.fullmatch(r"\d+/Lp\d+", key):
            texts[key] = text = (e.get("summary") or "").strip()
            problem = bill_summary_problem(text)
            stops += [f"{key}: {x}" for x in ([problem] if problem else summary_readability_problems(text))]
            continue
        moment = tuple(key.split(" "))
        if moment not in votes:
            stops.append(f"{path.name}: {key!r} neatbilst nevienam balsojumam mapē")
        if unknown := set(e) - ENTRY_KEYS:
            stops.append(f"{key}: nezināmi lauki {sorted(unknown)}")
        if e.get("petition_decision") not in (None, *PETITION_DECISIONS):
            stops.append(f"{key}: `petition_decision` drīkst būt tikai {PETITION_DECISIONS}")
        if e.get("result") not in (None, "none", "computed"):
            stops.append(f"{key}: `result` drīkst būt tikai \"none\" vai \"computed\"")
        if OVERRIDE_KEYS & set(e) and not (e.get("reason") or "").strip():
            stops.append(f"{key}: {sorted(OVERRIDE_KEYS & set(e))} bez `reason`")
        out[moment] = e
    return out, texts


# ---------------------------------------------------------------------------
# Plāns un STOP pārbaudes (DB tikai lasa)
# ---------------------------------------------------------------------------

def _vote_kind(nr: str, stage: str, motif: str, stage_given: bool) -> str:
    """"lēmums" (lasījums, lēmuma projekts, pieprasījums), "nodošana" vai "gaita".

    Aģenta norādīts posms ir stiprāks par motīvu. Lēmuma projekta «procesuāls» bez
    gaitas vārdiem motīvā ir galīgs lēmums (deputāta atsaukšana no komisijas).
    """
    if stage.endswith("priekšlikums"):
        return "gaita"
    if not stage_given and _PROCEDURAL_MOTIF_RE.search(motif):
        return "gaita"
    if stage == "procesuāls" and (stage_given or "/Lp" in nr):
        return "gaita"
    return "nodošana" if stage == "iesniegts" else "lēmums"


def _reading_rank(stage: str) -> str:
    return stage[0] if re.match(r"\d\.lasījums", stage) else ""


def _text_problems(p: dict) -> list[str]:
    """Kopsavilkuma pretrunas ar balsojumu; katru var atļaut ar `reason`."""
    s, v, label = p["summary"], p["vote"], p["label"]
    out = []
    if any((int(a), int(b)) != (v.total_par, v.total_pret) for a, b in _TALLY_RE.findall(s)) \
            or _READING_OUTCOME_RE.search(s):
        out.append("kopsavilkumā, iespējams, cita balsojuma iznākums")
    if label == "Likums" and (m := _CONDITIONAL_RE.search(s)):
        out.append(f"iznākums ir «Likums», bet teksts vēlējuma izteiksmē («{m.group(0)}»)")
    if p["kind"]:
        if p["kind"] != "lēmums" and ONLY_THIS_VOTE not in s:
            out.append(f"balsojuma veids «{p['kind']}», bet nav teikuma «{ONLY_THIS_VOTE} …»")
        if p["kind"] == "lēmums" and ONLY_THIS_VOTE in s:
            out.append(f"balsojuma veids «lēmums», bet ir teikums «{ONLY_THIS_VOTE} …»")
        if "/P" in p["nr"] and p["kind"] == "lēmums" and not s.startswith("Deputātu pieprasījums"):
            out.append("pieprasījuma kopsavilkums nesākas ar «Deputātu pieprasījums»")
    return out


def _stored_rows(db, dates: list[str]) -> dict[tuple[str, str], dict]:
    marks = ",".join("?" * len(dates))
    values = ",".join(f"'{v}'" for v in sorted(_BALLOT_VALUES_THAT_ARE_POSITIONS))
    rows = db.execute(
        f"""SELECT v.*,
              (SELECT COUNT(DISTINCT c.opponent_id) FROM claims c
                WHERE c.source_url = v.url AND c.claim_type = 'saeima_vote') AS claims,
              (SELECT COUNT(DISTINCT i.politician_id) FROM saeima_individual_votes i
                WHERE i.vote_id = v.id AND i.vote IN ({values})) AS ballots,
              (SELECT COUNT(*) FROM saeima_individual_votes i
                WHERE i.vote_id = v.id AND i.politician_id IS NULL) AS unmatched,
              (SELECT s.stage_name FROM saeima_bill_stages s WHERE s.vote_id = v.id) AS stage
            FROM saeima_votes v WHERE v.vote_date IN ({marks}) ORDER BY v.vote_time""", dates)
    return {(r["vote_date"], r["vote_time"]): dict(r) for r in rows}


def plan_votes(db, db_path: str, votes: dict, entries: dict, titles: set[str], stored: dict,
               stops: list[str], notes: list[str], leftovers: list[str]) -> list[dict]:
    plan, unmatched, missing = [], Counter(), []
    for key, raw in votes.items():
        at = " ".join(key)
        if key not in stored and not raw["url"]:
            leftovers.append(f"{at}: pārbalsots, un tā saite jau rāda citu balsojumu; NETIEK glabāts, kamēr nav "
                             f"pastāvīgās saites (`fetch` nākamajā dienā) | {raw['page']['motif']}")
            continue
        e = entries.get(key, {})
        v = _to_vote_result(raw["page"], raw["url"])
        registration = v.motif.startswith(REGISTRATION_MOTIF_PREFIX)
        old = stored.get(key)
        cast = Counter(i.vote for i in v.individual_votes)

        allowed: list[str] = []  # STOP, ko aģents drīkst atcelt ar `reason`
        if not registration and (cast["Par"], cast["Pret"], cast["Atturas"]) != (
                v.total_par, v.total_pret, v.total_atturas):
            stops.append(f"{at}: kopsummas nesakrīt ar deputātu rindām {dict(cast)} | {v.motif}")
        match_deputies_to_politicians(v.individual_votes, db_path)

        # Dokuments un posms.
        in_motif = list(dict.fromkeys(re.sub(r"\s", "", n) for n in _DOCUMENT_NR_RE.findall(v.motif)))
        if "document_nr" in e:
            nr = e["document_nr"]
            if nr and in_motif and nr not in in_motif:
                stops.append(f"{at}: `document_nr` {nr}, bet motīvā {in_motif}")
        else:
            nr = in_motif[0] if len(in_motif) == 1 else None
        stage = e.get("stage") or (_reading_from_motif(v.motif) if nr and in_motif else None)
        if stage:
            try:
                stage = _canonicalize_stage_name(stage)
            except ValueError as err:
                stops.append(f"{at}: {err}")
        p = {"key": key, "at": at, "vote": v, "nr": nr, "stage": stage, "old": old, "url": raw["url"],
             "label": raw["label"],
             "kind": _vote_kind(nr, stage, v.motif, "stage" in e) if nr and stage else None, "decision": e.get("petition_decision"), "result": e.get("result"),
             "summary": REGISTRATION_SUMMARY if registration else (e.get("summary") or "").strip(),
             "ballots": len({i.politician_id for i in v.individual_votes
                             if i.politician_id and i.vote in _BALLOT_VALUES_THAT_ARE_POSITIONS})}
        plan.append(p)
        if old:
            _check_stored(db, p, stops, notes, leftovers)
            continue

        unmatched.update(unmatched_deputies(v.individual_votes))
        if not registration:
            if "document_nr" not in e and len(in_motif) != 1:
                stops.append(f"{at}: motīvā numuri {in_motif}, darba kārtībā zem {raw['parent']}; norādi "
                             f"`document_nr` (arī null) | {v.motif}")
            if nr and not stage:
                stops.append(f"{at}: {nr} bez posma; norādi `stage` | {v.motif}")
            if nr and len(in_motif) > 1:
                notes.append(f"{at}: motīvā {in_motif}, posmu dabū tikai {nr}; otram dokumentam to pievieno "
                             "`append_bill_stage(keep_vote_bill_id=True)`")
            if nr and raw["parent"] and nr != raw["parent"]:
                allowed.append(f"plānā {nr}, darba kārtībā zem {raw['parent']}")
        if nr and nr not in titles:
            stops.append(f"{at}: {nr} nav ne darba kārtībā, ne DB, tāpēc nav nosaukuma | {v.motif}")

        # Kopsavilkums.
        if not p["summary"]:
            missing.append(f"{at} {nr or '-'} (darba kārtībā zem {raw['parent'] or '-'}, "
                           f"{p['label'] or v.result or '-'}) | {v.motif}")
        elif p["summary"].startswith(SENTINEL_PREFIX):
            if is_petition_decision_vote(v.motif):
                stops.append(f"{at}: iesnieguma lēmumam vajag īstu kopsavilkumu | {v.motif}")
        elif not registration:
            if bad := summary_readability_problems(p["summary"]):
                stops.append(f"{at}: lasāmība {bad}")
            allowed += _text_problems(p)
            if is_petition_decision_vote(v.motif):
                if problem := petition_polarity_problem(p["summary"], p["decision"]):
                    stops.append(f"{at}: kolektīvais iesniegums {problem} | {v.motif}")
            elif p["decision"]:
                stops.append(f"{at}: `petition_decision` balsojumam, kas nav iesnieguma lēmums | {v.motif}")

        # Iznākums. store_vote() to vēlāk nelabo, un bez «Likums» likums paliktu «procesā».
        if p["kind"] and not p["result"]:
            if p["kind"] != "gaita":
                if not p["label"]:
                    stops.append(f"{at}: {nr} iznākuma etiķetes vēl nav (aprēķināts «{v.result}»); palaid "
                                 f"`fetch` vēlreiz vai norādi `result` | {v.motif}")
            elif p["label"]:
                allowed.append(f"etiķete «{p['label']}» balsojumam par gaitu (posms «{stage}»)")
        if (p["label"] and v.result and not p["label"].startswith("Atsaukts")
                and p["label"].startswith("Noraidīt") != (v.result == "Noraidīts")):
            allowed.append(f"etiķete «{p['label']}», bet balsu vairākums dod «{v.result}»")
        if (nr and not e.get("stage") and "/Lp" not in nr
                and stage in ("Lm14 cits", "paziņojuma_balsojums", "nezināms")
                and p["kind"] == "gaita"):
            stops.append(f"{at}: procedūras balsojums ar posmu «{stage}» lēmumu padarītu par izlemtu; "
                         f"norādi `stage` | {v.motif}")
        if p["result"] == "none" and nr and stage and not stage.endswith("priekšlikums") and stage != "procesuāls":
            stops.append(f"{at}: pārbalsotam mēģinājumam (`result`: \"none\") posms ir «procesuāls», ne «{stage}»")
        # Vienas dienas vienāda lasījuma posmus kārto pēc rindas id, ne laika.
        if nr and stage and stage != "procesuāls" and not stage.endswith("priekšlikums"):
            for k, r in stored.items():
                if (k[0] == key[0] and k[1] > key[1] and r["document_nr"] == nr and r["stage"]
                        and r["stage"] != "procesuāls" and _reading_rank(r["stage"]) == _reading_rank(stage)):
                    stops.append(f"{at}: DB jau ir vēlāks {nr} balsojums {r['vote_time']} ar posmu "
                                 f"«{r['stage']}»; šis kļūtu par pēdējo. Ja tas ir par gaitu, "
                                 "norādi `stage`: \"procesuāls\", citādi ziņo operatoram.")
        if reason := (e.get("reason") or "").strip():
            notes += [f"{at}: {x}; atļauts: {reason}" for x in allowed]
        else:
            stops += [f"{at}: {x} (der ar `reason`) | {v.motif}" for x in allowed]

    # Pārbalsošana: tas pats motīvs tajā pašā dienā, iznākums ir tikai pēdējam.
    groups: dict[tuple, list[dict]] = {}
    for p in plan:
        if p["nr"]:
            groups.setdefault((p["key"][0], p["nr"], p["vote"].motif), []).append(p)
    for group in groups.values():
        for p in group[:-1]:
            again = f"pārbalsots {group[-1]['key'][1]}"
            if p["old"] and p["old"]["result"]:
                leftovers.append(f"{p['at']} vote_id={p['old']['id']}: {again}, bet DB ir iznākums "
                                 f"«{p['old']['result']}»; labo ar pārī saglabātu rollback | {p['vote'].motif}")
            elif not p["old"] and p["result"] != "none":
                stops.append(f"{at_motif(p)}: {again}; norādi `result`: \"none\"")

    new = [p for p in plan if not p["old"]]
    print(f"balsojumi: {len(plan)}, jau DB {len(plan) - len(new)}, jauni {len(new)} "
          f"{dict(Counter(p['key'][0] for p in new))}")
    print(f"  bez kopsavilkuma: {len(missing)} no {len(new)}")
    print(f"  deputātu rindas {sum(len(p['vote'].individual_votes) for p in new)}, nesasaistīti vārdi {len(unmatched)}")
    print(f"  gaidāmās pozīcijas {sum(p['ballots'] for p in new)}")
    print(f"  iznākums: etiķete {sum(1 for p in new if p['label'])}, bez etiķetes "
          f"{sum(1 for p in new if not p['label'])}; dokumentu nosauc {sum(1 for p in new if p['nr'])}")
    stops += [f"nav kopsavilkuma: {m}" for m in missing]
    stops += [f"nesasaistīts deputāts {n!r} ({c} balsojumos): jauns deputāts vai rakstības variants, "
              "izlemj operators" for n, c in unmatched.items()]
    return plan


def at_motif(p: dict) -> str:
    return f"{p['at']} | {p['vote'].motif}"


def _check_stored(db, p: dict, stops: list[str], notes: list[str], leftovers: list[str]) -> None:
    """Jau glabāts balsojums: vērtības nemaina, tikai nosauc atšķirības un robus."""
    old, v = p["old"], p["vote"]
    at = f"{p['at']} vote_id={old['id']}"
    ours = Counter((i.deputy_name, i.vote) for i in v.individual_votes)
    theirs = Counter((r[0], r[1]) for r in db.execute(
        "SELECT deputy_name, vote FROM saeima_individual_votes WHERE vote_id = ?", (old["id"],)))
    totals = (old["total_par"], old["total_pret"], old["total_atturas"])
    if totals != (v.total_par, v.total_pret, v.total_atturas) or ours != theirs:
        stops.append(f"{at}: DB balsis nesakrīt ar lapu, atšķiras {sum(((ours - theirs) + (theirs - ours)).values())} "
                     f"deputātu rindas, kopsummas DB {totals} | {v.motif}")
    if old["unmatched"]:
        leftovers.append(f"{at}: DB ir {old['unmatched']} deputātu rindas bez politiķa")
    want = None if p["result"] else p["label"]
    for name, mine in (("result", want), ("document_nr", p["nr"]), ("stage", p["stage"] if old["stage"] else None),
                       ("summary", p["summary"])):
        if mine and old[name] != mine:
            (notes if name == "summary" else leftovers).append(
                f"{at}: {name} DB {str(old[name])[:60]!r}, mapē {str(mine)[:60]!r}; netiek mainīts")
    p["ballots"], p["nr"] = old["ballots"], old["document_nr"]
    if v.motif.startswith(REGISTRATION_MOTIF_PREFIX):
        p["ballots"] = 0
    if old["claims"] != p["ballots"]:
        notes.append(f"{at}: pozīcijas {old['claims']} no {p['ballots']}, tiks papildinātas")
    if old["document_nr"] and not old["stage"]:
        p["stage"] = p["stage"] or _reading_from_motif(v.motif)
        notes.append(f"{at}: posma nav, tiks pievienots «{p['stage']}»")


def plan_bills(db, db_path: str, agenda: dict, plan: list[dict], stops: list[str], notes: list[str]) -> list[dict]:
    """Darba kārtību dokumenti, kam DB vajag rindu vai iesniedzējus. Esošu rindu nelabo."""
    stages: dict[str, set[str]] = {}
    for p in plan:
        stages.setdefault(p["nr"], set()).add(p["stage"])
    have = {r["document_nr"]: dict(r) for r in db.execute(
        """SELECT document_nr, institutional_submitter,
                  (SELECT COUNT(*) FROM saeima_bill_politicians x WHERE x.bill_id = b.id)
                + (SELECT COUNT(*) FROM saeima_bill_stages s WHERE s.bill_id = b.id) AS used
           FROM saeima_bills b""")}
    index = _build_name_index(db_path)
    todo, people_total = [], 0
    for nr, b in agenda.items():
        who = canonical_submitter(b["submitter"])
        row = have.get(nr)
        deputies = re.match(r"Deputāt\w* (.+)", who)
        people = [n.strip() for n in deputies.group(1).split(",") if n.strip()] if deputies else []
        # Pārtraukta ielāde: rinda ir, bet ne posma, ne iesniedzēju.
        unfinished = bool(row and people and not row["used"] and not row["institutional_submitter"])
        problems = [f"nesasaistīts iesniedzējs {n!r}" for n in people if _exact_match(index, n) is None]
        if who and not people and who not in KNOWN_INSTITUTIONAL_SUBMITTERS:
            problems.append(f"nezināms iesniedzējs {who!r}")
        if row and not unfinished:
            notes += [f"{nr}: {x}; rinda jau ir DB, netiek mainīta" for x in problems]
            continue
        stops += [f"{nr}: {x}; izlemj operators" for x in problems]
        if not who:
            notes.append(f"{nr}: darba kārtībā nav iesniedzēja")
        # Pēc nodošanas komisijai rinda rāda atbildīgo komisiju, pieprasījumam — vienmēr.
        seen_from = {s for s in stages.get(nr, ()) if s and _reading_rank(s)}
        if who.endswith("komisija") and ("/P" in nr or seen_from and not seen_from & {"1.lasījums"}
                                         and "iesniegts" not in stages[nr]):
            notes.append(f"{nr}: rindā ir {who!r}, tā var būt atbildīgā komisija; iesniedzējs paliek tukšs")
            who = ""
        if len(b["seen"]) > 1:
            notes.append(f"{nr}: darba kārtībā vairāki iesniedzēji {b['seen']}, ņemts pirmais")
        people_total += len(people)
        todo.append({"nr": nr, "title": b["title"], "institution": None if people else who or None,
                     "people": people, "new": row is None})
    print(f"dokumenti: darba kārtībās {len(agenda)}, jauni {sum(1 for t in todo if t['new'])}, "
          f"to deputāti iesniedzēji {people_total}")
    return todo


def write_plan(path: Path, plan: list[dict], bills: list[dict]) -> None:
    """Tabula un stances korektūrai: kļūdu kopsavilkumā pēc glabāšanas nes ~85 pozīcijas."""
    lines = []
    for p in plan:
        v = p["vote"]
        outcome = "nav (pārbalsots)" if p["result"] == "none" else (
            f"{p['label']} (etiķete)" if p["label"] else f"{v.result} (aprēķināts)" if v.result else "-")
        lines.append(f"{p['at']} | {'DB' if p['old'] else 'JAUNS'} | {p['nr'] or '-'} | {p['stage'] or '-'} | {outcome} | "
                     f"{v.total_par}/{v.total_pret}/{v.total_atturas}/{v.total_nebalso} | {v.motif}")
        if not p["old"] and p["summary"] and p["ballots"]:
            lines += [f"    Atbalsta: {stance_summary_case(p['summary'])}",
                      f"    Iebilst pret: {stance_summary_case(p['summary'])[:90]}…"]
    lines += ["", "Jaunie dokumenti:"]
    lines += [f"{b['nr']} | {b['title']} | {b['institution'] or ', '.join(b['people']) or '-'}" for b in bills]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Glabāšana
# ---------------------------------------------------------------------------

def _open(db_path: str):
    db = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True, timeout=30)
    db.row_factory = sqlite3.Row
    return closing(db)


def apply_plan(db_path: str, plan: list[dict], bills: list[dict]) -> list[str]:
    bad: list[str] = []
    for b in bills:
        bill_id = upsert_bill(db_path=db_path, document_nr=b["nr"], title=b["title"],
                              bill_type=bill_type_from_nr(b["nr"]), institutional_submitter=b["institution"])
        _, left = match_submitters_to_politicians(db_path, bill_id, b["people"])
        bad += [f"{b['nr']}: nesasaistīts iesniedzējs {n!r}" for n in left]
    with _open(db_path) as db:
        bill_ids = {r["document_nr"]: r["id"] for r in db.execute("SELECT id, document_nr FROM saeima_bills")}

    for p in plan:
        v, nr, old = p["vote"], p["nr"], p["old"]
        if old:
            vote_id, v.url = old["id"], old["url"]
        else:
            label = p["label"]
            if p["result"] == "none":
                v.result = v.result_source = label = None
            elif p["result"] == "computed":
                label = None
            vote_id = store_vote(v, None, db_path, summary=p["summary"], document_nr=nr,
                                 document_url=bill_document_url(nr), agenda_result=label)
        # Pilnam balsojumam atkārtots izsaukums pārrakstītu žurnālā iesnieguma lēmuma vārdu.
        if not old or old["claims"] != p["ballots"]:
            generate_claims_from_votes(v, vote_id, db_path, petition_decision=p["decision"])
        with _open(db_path) as db:
            row = _stored_rows(db, [v.date])[p["key"]]
        if row["claims"] != p["ballots"]:
            bad.append(f"{p['at']} vote_id={vote_id}: pozīcijas {row['claims']}, nodotās balsis {p['ballots']}")
        if nr and not row["stage"]:
            append_bill_stage(db_path=db_path, bill_id=bill_ids[nr], stage_name=p["stage"],
                              stage_result=row["result"], stage_date=v.date, vote_id=vote_id)
        if not old:
            print(f"  {p['at']} vote_id={vote_id} {nr or '-'} {p['stage'] or '-'} {row['result'] or '-'} "
                  f"pozīcijas {row['claims']}", flush=True)
    return bad


def sync_bills(folder: Path, db_path: str, agenda: dict, plan: list[dict], texts: dict[str, str],
               apply: bool) -> list[str]:
    """No dokumentu lapām: lēmumi bez balsojuma, komisija, referents un termiņi; likumprojektiem arī
    iesniedzēji, apraksts un tēma; → nepabeigtais."""
    pages: dict[str, str] = {}
    unread = set(agenda)
    for run in sorted((folder / "runs").glob("*.json")):  # der jaunākā nolasītā lapa
        run = json.loads(run.read_text(encoding="utf-8"))
        pages |= run.get("bills", {})
        # Agrāka lapa nav pietiekama: sēdes laikā lēmuma tajā var vēl nebūt.
        unread = (unread | set(run.get("bills_unread", {}))) - set(run.get("bills", {}))
    bad = [f"{nr}: dokumenta lapa nav nolasīta, lēmumi bez balsojuma nav pārbaudīti; palaid `fetch` vēlreiz"
           for nr in sorted(unread)]
    index, days, found, added = _build_name_index(db_path), {p["key"][0] for p in plan}, 0, []
    with_facts = Counter()
    for nr, name in sorted(pages.items()):
        page = (folder / "pages" / name).read_text(encoding="utf-8")
        planned = [(p["stage"], p["key"][0], p["label"] or p["vote"].result, p["vote"].motif) for p in plan if p["nr"] == nr]
        with _open(db_path) as db:
            stored = db.execute("SELECT 1 FROM saeima_bills WHERE document_nr = ?", (nr,)).fetchone()
            if not stored and (apply or nr not in agenda):
                bad.append(f"{nr}: minēts darba kārtības tekstā, bet nav ne tās rindās, ne DB")
                continue
            decisions, problems, total = missing_decisions(db, nr, page, *(() if apply else (planned, days)))
            institution, people, unclear = missing_submitter(db, nr, page, index) if "/Lp" in nr else (None, [], [])
            facts, changes, unread_facts = new_facts(db, nr, page, index, file_time(folder / "pages" / name))
            if not stored:
                institution, people = None, []  # jaunam projektam to ieliks darba kārtības rinda
        found += total
        bad += [f"{nr}: {x}" for x in problems + unclear + unread_facts]
        with_facts.update({"komisija": bool(facts["committees"]), "referents": bool(facts["referent"]),
                           "termiņš": bool(facts["deadlines"]), "mainīti": bool(changes)})
        if changes and stored:  # komisijas vai termiņa maiņu nosauc, citādi to neviens nepamana
            print(f"  {nr} {'; '.join(changes)}")
        if apply:
            write_facts(db_path, nr, facts, index)
        if decisions or institution or people:
            added.append(f"  {nr}: {', '.join(f'{d} {s} «{r}»' for s, r, d in decisions) or 'lēmumu netrūkst'}"
                         + (f" | iesniedzējs {institution or ', '.join(people)}" if institution or people else ""))
            if apply:
                write_missing(db_path, nr, decisions, institution, people, fresh_days=days)
                with _open(db_path) as db:
                    if missing_decisions(db, nr, page)[0]:
                        bad.append(f"{nr}: lēmums bez balsojuma nav saglabājies")
    voted = {p["nr"] for p in plan if p["stage"] in CONTENT_STAGES}
    for nr in [nr for nr in agenda if "/Lp" in nr]:
        if apply:
            described = describe_bill(db_path, nr, texts.get(nr))
        else:
            with _open(db_path) as db:
                described = nr in voted or nr in texts or db.execute(
                    "SELECT 1 FROM saeima_bills WHERE document_nr = ? AND summary != ''", (nr,)).fetchone()
        if not described:
            bad.append(f'{nr}: nav apraksta; ieraksti summaries.json: "{nr}": {{"summary": "…"}}')
    print(f"laukos: {', '.join(f'{k} {v}' for k, v in with_facts.items())} no {len(pages)} lapām")
    print(f"dokumentu lapas {len(pages)}, lēmumi tajās {found}; bez balsojuma vai iesniedzēja DB trūka: "
          f"{len(added)}{' (pielikti)' if apply and added else ''}")
    for line in added:
        print(line)
    return bad


def final_gates(db_path: str, plan: list[dict]) -> list[str]:
    """Pārlasa DB pēc glabāšanas: katram datumam saucējs un robi."""
    bad = []
    with _open(db_path) as db:
        for day in sorted({p["key"][0] for p in plan}):
            rows = _stored_rows(db, [day])
            mine = {p["key"] for p in plan if p["key"][0] == day}
            short = [k for k, r in rows.items() if r["claims"] != r["ballots"]
                     and not r["motif"].startswith(REGISTRATION_MOTIF_PREFIX)]
            unbound = [k for k, r in rows.items() if r["document_nr"] and not (r["stage"] and r["bill_id"])]
            # Noraidīta steidzamība vai izslēgšana likumprojektu nenoraida, bet posmu noteikums to nezina.
            wrong = [p["nr"] for p in plan if p["key"][0] == day and p["kind"] == "gaita" and "/Lp" in p["nr"]
                     and rows.get(p["key"], {}).get("result") == "Noraidīts" and db.execute(
                         "SELECT 1 FROM saeima_bills WHERE document_nr = ? AND current_status = 'noraidīts'",
                         (p["nr"],)).fetchone()
                     and not any(q["nr"] == p["nr"] and q["kind"] == "lēmums"
                                 and rows.get(q["key"], {}).get("result") == "Noraidīts" for q in plan)]
            bad += [f"{day}: {nr} statuss ir «noraidīts» gaitas balsojuma dēļ; labo operators" for nr in set(wrong)]
            checked, no_summary = bill_votes_missing_summary(db, day)
            petitions, polarity = petition_votes_polarity(db, day)
            readable, unreadable = votes_summary_readability(db, day)
            print(f"{day}: DB balsojumi {len(rows)}, mapē {len(mine)}, trūkst {len(mine - set(rows))} | "
                  f"pozīcijas {sum(r['claims'] for r in rows.values())}, nepilni balsojumi {len(short)} | "
                  f"bez posma vai dokumenta saites {len(unbound)} | kopsavilkumi {checked}, trūkst {len(no_summary)} | "
                  f"iesniegumi {petitions}, problēmas {len(polarity)} | lasāmība {readable}, problēmas {len(unreadable)}")
            for name, found in (("nav DB", mine - set(rows)), ("nepilnas pozīcijas", short),
                                ("bez posma vai dokumenta saites", unbound), ("bez kopsavilkuma", no_summary),
                                ("iesnieguma polaritāte", polarity), ("lasāmība", unreadable)):
                bad += [f"{day} {name}: {x}" for x in sorted(found)]
    return bad


def store(folder: Path, summaries: Path, db_path: str, apply: bool) -> int:
    src.db.DB_PATH = db_path  # arī izsaukumi bez ceļa iet uz norādīto DB
    if apply:
        ensure_embeddings_live()  # balsojums komitējas pirms pozīcijām
        init_saeima_tables(db_path)
        init_saeima_bills(db_path)
    stops: list[str] = []
    notes: list[str] = []
    leftovers: list[str] = []
    with _open(db_path) as db:
        known = {r["url"]: (r["vote_date"], r["vote_time"])
                 for r in db.execute("SELECT url, vote_date, vote_time FROM saeima_votes")}
        votes, agenda = read_folder(folder, known, stops, notes, leftovers)
        entries, texts = read_summaries(summaries, votes, stops)
        titles = set(agenda) | {r["document_nr"] for r in db.execute("SELECT document_nr FROM saeima_bills")}
        stored = _stored_rows(db, sorted({k[0] for k in votes}))
        plan = plan_votes(db, db_path, votes, entries, titles, stored, stops, notes, leftovers)
        bills = plan_bills(db, db_path, agenda, plan, stops, notes)
        if extra := sorted(set(stored) - set(votes)):
            notes.append(f"DB ir {len(extra)} šo datumu balsojumi, kuru mapē nav: {[' '.join(k) for k in extra]}")
    write_plan(folder / "plan.txt", plan, bills)
    print(f"tabula un stances: {folder / 'plan.txt'}")
    for title, lines in (("Piezīmes", notes), ("Jālabo ar roku", leftovers), ("STOP", stops)):
        print(f"{title}: {len(lines)}")
        for line in lines:
            print(f"  {line}")
    if stops or not plan:
        print("STOP: DB nav rakstīts nekas.")
        return 1
    if not apply and not all(p["old"] for p in plan):
        leftovers += sync_bills(folder, db_path, agenda, plan, texts, apply=False)
        for line in leftovers:
            print(f"NEPABEIGTS {line}")
        print("Pārbaude tīra, DB nav rakstīts nekas. Glabā ar --apply.")
        return 1 if leftovers else 0
    bad = apply_plan(db_path, plan, bills) if apply else []
    bad += sync_bills(folder, db_path, agenda, plan, texts, apply) + final_gates(db_path, plan) + leftovers
    for line in bad:
        print(f"NEPABEIGTS {line}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch", help="saglabā mapē visu, ko titania par sēdi rāda")
    f.add_argument("--date", action="append", required=True, help="sēdes datums YYYY-MM-DD; var atkārtot")
    f.add_argument("--dir", type=Path, required=True)
    f.add_argument("--db", default=src.db.DB_PATH, help="no tās ņem nepabeigtos projektus un jaunos likumus")
    s = sub.add_parser("store", help="pārbauda mapi un ar --apply glabā DB")
    s.add_argument("--dir", type=Path, required=True)
    s.add_argument("--summaries", type=Path, help="noklusējums: <dir>/summaries.json")
    s.add_argument("--db", default=src.db.DB_PATH)
    s.add_argument("--apply", action="store_true", help="rakstīt DB")
    a = ap.parse_args(argv)
    if a.command == "fetch":
        return fetch(a.date, a.dir, a.db)
    return store(a.dir, a.summaries or a.dir / "summaries.json", a.db, a.apply)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
