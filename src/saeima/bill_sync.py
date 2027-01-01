"""Likumprojekta rindas pilnība no titania lapas: lēmumi bez balsojuma, iesniedzējs, komisija, referents,
priekšlikumu termiņi; arī apraksts un tēma.

Ielāde posmus ņem no balsojumiem. Ko Saeima izlemj bez balsošanas («Nod. kom.», «Nav
izskatāms», «Iekļauts», prezidenta atdota likuma nodošana komisijai), stāv tikai
likumprojekta lapā: 28.12.2026. tāpēc trūka 290 lēmumu, un atdotais 1030/Lp14 divus mēnešus
bija «kļuvis par likumu». Aprakstu un tēmu ielāde no 03.11. nelika vispār: 115 no 115
15. Saeimas projektiem lapa nepateica, ko tie maina. Lietotāji: `scripts/ingest_saeima_session.py`
(katrā sēdē) un `scripts/sync_bills_from_titania.py` (visiem reizē). Posmus raksta tikai `append_bill_stage()`.

Lēmumi, komisija un termiņi: visiem dokumentiem (Lp, Lm, P); iesniedzējs un apraksts: tikai Lp.
Nezināma kolonna, iznākums vai komisija nav minējums, bet problēma (T12); tukšs lauks nav kļūda.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Iterable

from src.db import get_db
from src.saeima.bills import (
    KNOWN_COMMITTEES, KNOWN_INSTITUTIONAL_SUBMITTERS, append_bill_stage, bill_summary_problem, canonical_submitter,
    set_bill_summary,
)
from src.saeima.claims import REFERRAL, procedure_name
from src.saeima.convocation import bill_document_url
from src.saeima.titania import (
    parse_deadlines, parse_fields, parse_merged_into, parse_sasaiste_row, parse_stage_table, parse_submitters,
)
from src.saeima.topics import current_decision, ingest_input_text, topic_for_new_vote
from src.saeima.votes import _exact_match, match_submitters_to_politicians

SECOND_LOOK = "otrreizēja caurlūkošana"
_RESULTS = {"Pieņemts", "Noraidīts", "Likums", "Nod. kom.", "Nav izskatāms", "Nav izskatīts", "Atsaukts"}
_READING_RE = re.compile(r"(\d)\. lasījums")
CONTENT_STAGES = ("iesniegts", "1.lasījums", "2.lasījums", "3.lasījums")
_THIS_VOTE_RE = re.compile(r"\s*Šis balsojums izšķīra[^.]*\.?(?=\s|$)")

Decision = tuple[str, str, str]  # (posms, iznākums titania vārdiem, datums)

# Lm un P: iznākums titania vārdiem → (posms, kā glabājam). Pieprasījuma tabulā «Saeimas sēde I» ir
# nodošana komisijai, «II» lēmums pēc komisijas atzinuma, «III» ministra atbilde; datums bez iznākuma
# ir tikai plāns (1/P15: 07.01.2027.). Posmu nosaka iznākums, ne kolonnas numurs.
_OTHER_RESULTS = {
    "Nodots komisijai": ("iesniegts", "Nod. kom."),
    "Nodots Pieprasījumu komisijai": ("iesniegts", "Nod. kom."),
    "Atbildēts": ("atbilde", "Atbildēts"),
    "Pieņemts": (None, "Pieņemts"),
    "Noraidīts": (None, "Noraidīts"),
    "Paziņojums": (None, "Paziņojums"),
    "Izskatīts": (None, "Izskatīts"),
}
_MAIN_STAGE = {"Lm": "Lm14 cits", "P": "paziņojuma_balsojums"}
_AGENDA_RESULT = "Iekļauts nākamās sēdes darba kārtībā"


def fetch_bill_page(nr: str, get: Callable[[str], str]) -> str:
    """Likumprojekta lapa (divi pieprasījumi: numurs → UNID → lapa)."""
    url = bill_document_url(nr) or ""
    row = parse_sasaiste_row(get(url), nr) if url else None
    if row is None:
        raise LookupError(f"{nr}: titania nav likumprojekta rindas (T12)")
    return get(f"{url.split('/webSasaiste')[0]}/0/{row['unid']}?OpenDocument")


def file_time(path: Path) -> str:
    """Kad lapa saglabāta (LV laiks) = kad nolasīta."""
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(sep=" ", timespec="seconds")


def _kind(nr: str) -> str:
    return re.sub(r"[\d/]", "", nr)


def _other_decisions(stages: list[dict], kind: str) -> tuple[list[Decision], list[str]]:
    """Lēmumu projekta (Lm) vai pieprasījuma (P) lēmumi."""
    out: list[Decision] = []
    problems: list[str] = []
    for s in stages:
        result = (s["result"] or "").rstrip(":- ")
        if result.startswith("Nodots komisijai:"):  # 1083/Lm14: aiz kola ir komisiju saraksts
            result = "Nodots komisijai"
        if not result:
            continue
        if not s["name"].startswith("Saeimas sēde"):
            problems.append(f"nezināma posmu tabulas aile «{s['name']}» ar iznākumu «{result}»")
        elif result != _AGENDA_RESULT and result not in _OTHER_RESULTS and not result.startswith("Atsaukts"):
            problems.append(f"nezināms iznākums «{result}» ({s['name']})")
        elif not s["date"]:
            problems.append(f"{s['name']} «{result}» bez datuma")
        elif result.startswith("Atsaukts"):
            out.append(("atsaukts", result, s["date"]))
        elif result == _AGENDA_RESULT:
            out.append(("procesuāls", result, s["date"]))
        else:
            stage, stored = _OTHER_RESULTS[result]
            out.append((stage or _MAIN_STAGE[kind], stored, s["date"]))
    return out, problems


def page_decisions(page: str, kind: str = "Lp") -> tuple[list[Decision], list[str]]:
    """→ (Saeimas lēmumi lapas secībā, problēmas)."""
    stages = parse_stage_table(page)
    if not stages:
        return [], ["posmu tabula nav atrasta (T12)"]
    if kind != "Lp":
        return _other_decisions(stages, kind)
    out: list[Decision] = []
    problems: list[str] = []
    after_law = False  # aiz «Izsludināts» sākas prezidenta atdotā likuma otrā kārta
    for s in stages:
        name, result, day = s["name"], s["result"], s["date"]
        if name == "Izsludināts":
            after_law = True
            continue
        if not result:
            continue
        if after_law and name == "Prezidijs":
            # Prezidenta motivētais raksts nodots komisijai; titania to sauc arī par «Pieņemts»
            # (56/Lp14, 23.07.2026.), bet likums ar to nav pieņemts no jauna.
            stage, result = SECOND_LOOK, "Nod. kom." if result == "Pieņemts" else result
        elif after_law and name == "Saeimas sēde":
            stage = SECOND_LOOK
        elif name == "Nodošana komis.":
            stage = "iesniegts"
        elif m := _READING_RE.fullmatch(name):
            stage = f"{m[1]}.lasījums"
        else:
            problems.append(f"nezināma posmu tabulas aile «{name}» ar iznākumu «{result}»")
            continue
        if result == "Iekļauts" and (into := parse_merged_into(page)):
            result = f"Iekļauts {into}"
        elif result not in _RESULTS:
            problems.append(f"nezināms iznākums «{result}» ({stage})")
            continue
        if not day:
            problems.append(f"{stage} «{result}» bez datuma")
            continue
        out.append(("atsaukts" if result == "Atsaukts" else stage, result, day))
    return out, problems


def _settles(stage: str, result: str | None, motif: str | None) -> bool:
    """Vai mūsu posms ir pats lēmums, ne tās pašas dienas balsojums par gaitu.

    «Par steidzamu» nav 1. lasījums (111/Lp15), «iekļaut darba kārtībā» nav nodošana (1552/Lp14),
    un vienai komisijai nenodotu projektu Saeima var nodot citai bez balsojuma (1591/Lp14).
    """
    name = procedure_name(motif)
    if name == REFERRAL and stage == "iesniegts":
        return result != "Noraidīts"
    return name is None


_AGENDA = {"Iekļaušana darba kārtībā", "Izslēgšana no darba kārtības"}


def _stored_other(rows: list[tuple], stage: str, result: str, day: str) -> str | None:
    """Lm un P: "" = lēmums DB jau ir, None = nav, citādi problēma.

    Mūsu posma vārds nāk no motīva (`tiesneša_amats`, `procesuāls`, `nezināms`…), lapā katrai sēdei ir
    viens iznākums, tāpēc salīdzina dienu un iznākumu: atteikta nodošana komisijai lapā ir «Noraidīts» (12/Lm15)."""
    today = [(s, (r or "").lower(), motif) for s, d, r, motif, *_ in rows if d == day]
    if stage == "iesniegts":
        return "" if any(s == stage and r != "noraidīts" for s, r, _ in today) else None
    if stage == "procesuāls":
        found = any(r == "pieņemts" and procedure_name(motif) for _, r, motif in today)
        return "" if found else "balsojuma par gaitu DB nav"
    same = {"pieņemts", "paziņojums"} if result in ("Pieņemts", "Paziņojums") else {result.lower()}
    # Pieņemta iekļaušana darba kārtībā nav pieņemts lēmums (9/Lm15: abi balsojumi vienā dienā); noraidīta to slēdz.
    if any(r in same and (r == "noraidīts" or s != "iesniegts" and procedure_name(motif) not in _AGENDA)
           for s, r, motif in today):
        return ""
    if final := [r for s, r, motif in today if s != "iesniegts" and not procedure_name(motif)]:
        return f"mums tajā dienā ir «{final[0]}»"
    # Lapā ir sēdes diena, balsojums var būt tās turpinājumā nedēļu vēlāk (138/P14: 10.09. un 17.09.).
    until = (date.fromisoformat(day) + timedelta(days=7)).isoformat()
    return "" if any(s == stage and (r or "").lower() in same and motif and day < d <= until
                     for s, d, r, motif, *_ in rows) else None


def missing_decisions(db: sqlite3.Connection, nr: str, page: str,
                      planned: Iterable[tuple[str, str, str | None, str | None]] = (),
                      loading: Iterable[str] = ()) -> tuple[list[Decision], list[str], int]:
    """→ (lēmumi, kam DB nav posma, problēmas, cik lēmumu lapā). DB tikai lasa.

    Pirms glabāšanas: `planned` = šī projekta gaidāmie balsojumi (posms, datums, iznākums, motīvs),
    `loading` = sēžu dienas.
    """
    decisions, problems = page_decisions(page, _kind(nr))
    rows = [tuple(r) for r in db.execute(
        """SELECT s.stage_name, s.stage_date, s.stage_result, v.motif, b.current_status FROM saeima_bill_stages s
           JOIN saeima_bills b ON b.id = s.bill_id LEFT JOIN saeima_votes v ON v.id = s.vote_id
           WHERE b.document_nr = ?""", (nr,))]
    rows += planned
    have = {(stage, day) for stage, day, result, motif, *_ in rows if _settles(stage, result, motif)}
    if decisions and decisions[-1][1] == "Likums" and (*decisions[-1][::2], "procesā") in {(r[0], r[1], r[4]) for r in rows if len(r) > 4}:
        problems.append(f"{decisions[-1][2]} {decisions[-1][0]}: titania «Likums», mums likumprojekts ir «procesā»")
    missing = []
    for stage, result, day in decisions:
        stored = _stored_other(rows, stage, result, day) if _kind(nr) != "Lp" else "" if (stage, day) in have else None
        if stored is not None:
            if stored:
                problems.append(f"{day} «{result}»: {stored}")
            continue
        if day not in loading and not db.execute(
                "SELECT 1 FROM saeima_votes WHERE vote_date = ? LIMIT 1", (day,)).fetchone():
            problems.append(f"{day} {stage} «{result}»: šīs dienas sēde DB nav ielādēta")
        elif ("nezināms", day) in have or db.execute(
                "SELECT 1 FROM saeima_votes WHERE vote_date = ? AND document_nr = ? AND bill_id IS NULL",
                (day, nr)).fetchone():
            problems.append(f"{day} {stage} «{result}»: tajā dienā ir balsojums bez skaidra posma")
        else:
            missing.append((stage, result, day))
    return missing, problems, len(decisions)


def _first_last(name: str) -> str:
    """«Uzvārds Vārds» → «Vārds Uzvārds»."""
    last, *first = name.split()
    return " ".join((*first, last))


# Lauki zem posmu tabulas; jauna etiķete = mainījusies lapa (T12).
_COMMITTEE_ROLES = {"Atbildīgā komisija": "atbildīgā", "Līdzatbildīgās komisijas": "līdzatbildīgā",
                    "Līdzatbildīgā komisija": "līdzatbildīgā"}
_KNOWN_FIELDS = {*_COMMITTEE_ROLES, "Referents", "Iesniedzēji", "Adresāts", "Adresāti", "Sasaiste", "Dokumenti"}
_COMMITTEE_RE = re.compile(r"\s*(.+?komisija)\s*(?:,|$)")  # komati ir arī pašos nosaukumos
_LISTED_COMMITTEE_RE = re.compile(r"\d+\.\s*(\S.*?komisija) \((atbildīgā|līdzatbildīgā)\)")
_DUE_RE = re.compile(r"(?:Priekšlikumi līdz )?(\d{2})\.(\d{2})\.(\d{4})\s*(\d{2}:\d{2})?")
FACT_NAMES = {"submitted_on": "iesniegts", "referent": "referents", "committees": "komisija", "deadlines": "termiņš"}


def page_facts(page: str) -> tuple[dict, list[str]]:
    """→ ({submitted_on, referent, committees {(loma, nosaukums)}, deadlines {posms: līdz}}, problēmas).

    Tukšs lauks ir tukšs; nesaprasts lauks ir problēma, un to neraksta."""
    fields, problems = parse_fields(page), []
    problems += [f"nezināms lauks «{x}»" for x in fields if x not in _KNOWN_FIELDS]
    committees = set()
    for s in parse_stage_table(page):  # 1083/Lm14: līdzatbildīgā komisija nosaukta tikai iznākumā
        listed = _LISTED_COMMITTEE_RE.findall(s["result"] or "")
        problems += [f"nezināma komisija «{n}»" for n, _ in listed if canonical_submitter(n) not in KNOWN_COMMITTEES]
        committees |= {(role, canonical_submitter(n)) for n, role in listed if canonical_submitter(n) in KNOWN_COMMITTEES}
    for label, role in _COMMITTEE_ROLES.items():
        raw = fields.get(label, "")
        names = [canonical_submitter(n) for n in _COMMITTEE_RE.findall(raw)]
        if raw and (_COMMITTEE_RE.sub("", raw).strip() or set(names) - KNOWN_COMMITTEES):
            problems.append(f"nezināma komisija «{raw}»")
        else:
            committees |= {(role, n) for n in names}
    deadlines, after_law = {}, False
    for name, text in parse_deadlines(page):
        after_law = after_law or name == "Saeimas sēde"
        m, reading = _DUE_RE.fullmatch(text), _READING_RE.fullmatch(name)
        stage = f"{reading[1]}.lasījums" if reading else SECOND_LOOK if name == "Saeimas sēde" else None
        if not m or not stage or stage in deadlines:
            problems.append(f"nesaprasts termiņš «{text}» ({name})")
        else:
            deadlines[stage] = f"{m[3]}-{m[2]}-{m[1]}" + (f" {m[4]}" if m[4] else "")
    submitted = next((s["date"] for s in parse_stage_table(page) if s["name"] == "Iesniegts"), None)
    if not submitted:
        problems.append("lapā nav iesniegšanas dienas (T12)")
    referent = fields.get("Referents")
    return {"submitted_on": submitted, "referent": _first_last(referent) if referent else None,
            "committees": committees, "deadlines": deadlines}, problems


def stored_facts(db: sqlite3.Connection, nr: str) -> dict:
    """Tie paši lauki no DB; DB bez jaunajām kolonnām (plāns pirms migrācijas) = tukši."""
    empty = {"submitted_on": None, "referent": None, "committees": set(), "deadlines": {}, "read_at": None}
    row = db.execute("SELECT * FROM saeima_bills WHERE document_nr = ?", (nr,)).fetchone()
    if row is None or "referent" not in row.keys():
        return empty
    return {"submitted_on": row["submitted_on"], "referent": row["referent"], "read_at": row["page_read_at"],
            "committees": {tuple(r) for r in db.execute(
                "SELECT role, name FROM saeima_bill_committees WHERE bill_id = ?", (row["id"],))},
            "deadlines": dict(tuple(r) for r in db.execute(
                "SELECT stage_name, due FROM saeima_bill_deadlines WHERE bill_id = ?", (row["id"],)))}


def new_facts(db: sqlite3.Connection, nr: str, page: str, name_index, read_at: str,
              accept_removed: bool = False) -> tuple[dict, list[str], list[str]]:
    """→ (lauki, kas DB jābūt; izmaiņas vārdos; problēmas).

    Lapā pazudušu vērtību nedzēš, tikai nosauc: tā var būt mainīta lapa, ne atcelta komisija (T12, T19).
    `accept_removed` = cilvēks lapu ir apskatījis, vērtības tiešām vairs nav. `read_at` = kad lapa nolasīta (LV):
    vecāka lapa par to, no kuras DB ir pildīta, neko nemaina (atkārtoti glabāta vecas sēdes mape)."""
    old = stored_facts(db, nr)
    if old["read_at"] and read_at < old["read_at"]:
        return old, [], []
    facts, problems = page_facts(page)
    facts["read_at"] = read_at
    if not accept_removed:
        for key in ("submitted_on", "referent"):
            if old[key] and not facts[key]:
                facts[key] = old[key]
                problems.append(f"{FACT_NAMES[key]} «{old[key]}» lapā vairs nav; DB paliek")
        roles = {role for role, _ in facts["committees"]}
        for role, name in sorted(old["committees"]):
            if role not in roles:
                facts["committees"].add((role, name))
                problems.append(f"{role} komisija «{name}» lapā vairs nav; DB paliek")
        for stage, due in old["deadlines"].items():
            if stage not in facts["deadlines"]:
                facts["deadlines"][stage] = due
                problems.append(f"termiņš {stage} «{due}» lapā vairs nav; DB paliek")
    if facts["referent"] and _exact_match(name_index, facts["referent"]) is None:
        problems.append(f"nesasaistīts referents {facts['referent']!r}")

    def words(key: str, value) -> str:
        if key == "committees":
            return ", ".join(name if role == "atbildīgā" else f"{name} ({role})" for role, name in sorted(value)) or "-"
        if key == "deadlines":
            return ", ".join(f"{stage} {due}" for stage, due in sorted(value.items())) or "-"
        return value or "-"

    return facts, [f"{label}: {words(key, old[key])} → {words(key, facts[key])}"
                   for key, label in FACT_NAMES.items() if facts[key] != old[key]], problems


def write_facts(db_path: str, nr: str, facts: dict, name_index) -> None:
    """Vienīgais rakstītājs šiem laukiem; `last_updated_at` nemaina (tā nav jauna diena Saeimā)."""
    with closing(get_db(db_path)) as db, db:
        bill_id = db.execute("SELECT id FROM saeima_bills WHERE document_nr = ?", (nr,)).fetchone()[0]
        db.execute("UPDATE saeima_bills SET submitted_on = ?, referent = ?, referent_id = ?, page_read_at = ? WHERE id = ?",
                   (facts["submitted_on"], facts["referent"], _exact_match(name_index, facts["referent"]), facts["read_at"],
                    bill_id))
        db.execute("DELETE FROM saeima_bill_committees WHERE bill_id = ?", (bill_id,))
        db.executemany("INSERT INTO saeima_bill_committees (bill_id, role, name) VALUES (?, ?, ?)",
                       [(bill_id, *c) for c in sorted(facts["committees"])])
        db.execute("DELETE FROM saeima_bill_deadlines WHERE bill_id = ?", (bill_id,))
        db.executemany("INSERT INTO saeima_bill_deadlines (bill_id, stage_name, due) VALUES (?, ?, ?)",
                       [(bill_id, *d) for d in sorted(facts["deadlines"].items())])


def page_submitter(page: str, name_index) -> tuple[str | None, list[str], list[str]]:
    """→ (iestāde, deputāti «Vārds Uzvārds», problēmas). Nepazīstamu vārdu nemin."""
    raw = parse_submitters(page)
    if not raw:
        return None, [], ["lapā nav iesniedzēja (T12)"]
    who = canonical_submitter(raw)
    if who in KNOWN_INSTITUTIONAL_SUBMITTERS:
        return who, [], []
    people = [_first_last(n) for n in raw.split(",") if n.strip()]
    unknown = [n for n in people if _exact_match(name_index, n) is None]
    return None, people, [f"nesasaistīts iesniedzējs {n!r}" for n in unknown]


def missing_submitter(db: sqlite3.Connection, nr: str, page: str, name_index):
    """→ (iestāde vai None, deputāti, problēmas), ja DB iesniedzēja nav; esošu nemaina,
    atšķirība ir problēma (1105/Lp14: valdības projekts bija pierakstīts 10 deputātiem)."""
    institution, people, problems = page_submitter(page, name_index)
    row = db.execute("SELECT id, institutional_submitter FROM saeima_bills WHERE document_nr = ?", (nr,)).fetchone()
    old = [] if row is None else db.execute(
        "SELECT t.id, t.name FROM saeima_bill_politicians p JOIN tracked_politicians t ON t.id = p.politician_id "
        "WHERE p.bill_id = ? AND p.role = 'submitter' ORDER BY p.id", (row[0],)).fetchall()
    if problems:
        return None, [], problems
    if row is None or not (row[1] or old):
        return institution, people, []
    if row[1] == institution and {r[0] for r in old} == {_exact_match(name_index, n) for n in people}:
        return None, [], []
    return None, [], [f"DB iesniedzējs {row[1] or ', '.join(r[1] for r in old)}, lapā {institution or ', '.join(people)}"]


def write_missing(db_path: str, nr: str, decisions: list[Decision], institution: str | None,
                  people: list[str], fresh_days: Iterable[str] = ()) -> None:
    """Pieliek iztrūkstošo. `fresh_days` = sēdes, kas tikko ielādētas: tikai tās ir jauna aktivitāte."""
    db = get_db(db_path)
    bill_id = db.execute("SELECT id FROM saeima_bills WHERE document_nr = ?", (nr,)).fetchone()[0]
    if institution:
        db.execute("UPDATE saeima_bills SET institutional_submitter = ? WHERE id = ?", (institution, bill_id))
        db.commit()
    db.close()
    if people:
        match_submitters_to_politicians(db_path, bill_id, people)
    for stage, result, day in decisions:
        append_bill_stage(db_path, bill_id, stage, result, day, stage_kind="decision",
                          touch_updated_at=day in set(fresh_days))


def text_from_votes(db: sqlite3.Connection, nr: str) -> str | None:
    """Apraksts no jaunākā balsojuma par saturu (nodošana, lasījums) bez teikuma par pašu balsojumu."""
    for (summary,) in db.execute(
            f"""SELECT v.summary FROM saeima_votes v JOIN saeima_bill_stages s ON s.vote_id = v.id
                JOIN saeima_bills b ON b.id = s.bill_id
                WHERE b.document_nr = ? AND s.stage_name IN ({", ".join("?" * len(CONTENT_STAGES))})
                ORDER BY v.vote_date DESC, v.vote_time DESC""", (nr, *CONTENT_STAGES)):
        text = _THIS_VOTE_RE.sub("", summary or "").strip()
        if not bill_summary_problem(text):
            return text
    return None


def describe_bill(db_path: str, nr: str, written: str | None = None) -> bool:
    """Pieliek trūkstošu aprakstu (`written`, citādi no balsojuma) un izlemtu tēmu; → vai apraksts ir.

    Esošu nemaina. Tēma ir tā pati, kas dokumenta balsojumiem; `pending` lēmums tēmu nedod.
    """
    with closing(get_db(db_path)) as db:
        title, summary, topic = db.execute(
            "SELECT title, summary, topic FROM saeima_bills WHERE document_nr = ?", (nr,)).fetchone()
        new = None if summary else written or text_from_votes(db, nr)
    if new:
        set_bill_summary(db_path, nr, new)
    text = summary or new
    if text and not topic:
        with closing(get_db(db_path)) as db:
            topic_for_new_vote(db, nr, title, ingest_input_text(db, nr, title, text))
            decision = current_decision(db, nr)
            if decision and decision["review_status"] != "pending":
                db.execute("UPDATE saeima_bills SET topic = ? WHERE document_nr = ?", (decision["topic"], nr))
                db.commit()
    return bool(text)
