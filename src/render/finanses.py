"""Partiju finanses (``finanses.html``) no ``knab_*`` tabulām.

Lapa rāda tikai to, ko KNAB publicē. Secinājumus par radniecību vai koordinētiem
ziedojumiem te neliek: vecajā, ar roku rakstītajā lapā tie neturējās pretī avotam
(docs/audits/2026-12-25-finanses.md). Ielāde: wiki/operations/knab-guide.md.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any, NamedTuple, Optional

from jinja2 import Environment

from src.coalition import get_coalition_map, lookup_party_short_name
from src.knab.queries import latest_declarations
from src.render._common import _slugify
from src.render._common.slugs import _party_page_slug

logger = logging.getLogger(__name__)

# Kampaņas deklarācijas un ziedojumi: pēdējo Saeimas vēlēšanu gads.
ELECTION_YEAR = 2026
TOP_DONORS = 20


class Party(NamedTuple):
    name: str
    short: str
    db_name: Optional[str] = None  # parties.name, ja partijai ir sava lapa
    members: tuple[str, ...] = ()  # dalībpartijas, kurām KNAB ir sava rinda


# KNAB nosaukums (lielajiem burtiem) → partija. Nosaukums jāatpazīst precīzi;
# nezināmu partiju lapa rāda ar KNAB nosaukumu, nevis izlaiž.
PARTIES: dict[str, Party] = {
    "JAUNĀ VIENOTĪBA": Party("Jaunā Vienotība", "JV", "Jaunā Vienotība", ("Partija «Vienotība»",)),
    'PARTIJA "VIENOTĪBA"': Party("Partija «Vienotība»", "Vienotība"),
    '"PROGRESĪVIE"': Party("Progresīvie", "PRO", "Progresīvie"),
    'NACIONĀLĀ APVIENĪBA "VISU LATVIJAI!"-"TĒVZEMEI UN BRĪVĪBAI/LNNK"': Party(
        "Nacionālā apvienība", "NA", "Nacionālā apvienība"),
    "LATVIJA PIRMAJĀ VIETĀ": Party("Latvija Pirmajā Vietā", "LPV", "Latvija Pirmajā Vietā"),
    '"APVIENOTAIS SARAKSTS - LATVIJAS ZAĻĀ PARTIJA, LATVIJAS REĢIONU APVIENĪBA, LIEPĀJAS PARTIJA"': Party(
        "Apvienotais saraksts", "AS", "Apvienotais saraksts",
        ("Latvijas Zaļā partija", "Latvijas Reģionu Apvienība")),
    "LATVIJAS ZAĻĀ PARTIJA": Party("Latvijas Zaļā partija", "LZP", "Latvijas Zaļā partija"),
    'POLITISKĀ PARTIJA "LATVIJAS REĢIONU APVIENĪBA"': Party(
        "Latvijas Reģionu Apvienība", "LRA", "Latvijas Reģionu Apvienība"),
    "SUVERĒNĀ VARA / APVIENĪBA JAUNLATVIEŠI": Party(
        "Suverēnā vara / Apvienība Jaunlatvieši", "SV-AJ", "Suverēnā vara/Jaunlatvieši",
        ("Suverēnā vara", "Apvienība Jaunlatvieši")),
    '"SUVERĒNĀ VARA"': Party("Suverēnā vara", "SV"),
    "APVIENĪBA JAUNLATVIEŠI": Party("Apvienība Jaunlatvieši", "AJ"),
    "ZAĻO UN ZEMNIEKU SAVIENĪBA": Party(
        "Zaļo un Zemnieku savienība", "ZZS", "Zaļo un Zemnieku savienība",
        ("Latvijas Zemnieku savienība",)),
    '"LATVIJAS ZEMNIEKU SAVIENĪBA"': Party("Latvijas Zemnieku savienība", "LZS"),
    '"MĒS MAINĀM NOTEIKUMUS"': Party("Mēs mainām noteikumus", "MMN", "Mēs mainām noteikumus"),
    'POLITISKĀ PARTIJA "STABILITĀTEI!"': Party("Stabilitātei!", "ST", "Stabilitātei!"),
    '"AUSTOŠĀ SAULE LATVIJAI"': Party("Austošā Saule Latvijai", "ASL", "Austošā Saule Latvijai"),
    '"SARAUJ, LATGALE!"': Party("Sarauj, Latgale!", "SL", "SARAUJ, LATGALE!"),
    '"GOBZEMA SARAKSTS"': Party("Gobzema saraksts", "GS", "Gobzema saraksts"),
    '"PLATFORMA 21"': Party("Gobzema saraksts", "GS", "Gobzema saraksts"),  # agrākais nosaukums
    'POLITISKĀ PARTIJA "KOPĀ LATVIJAI"': Party("Kopā Latvijai", "KL", "Kopā Latvijai"),
    '"LATVIJAS ATTĪSTĪBAI"': Party("Latvijas attīstībai", "LA", "Latvijas attīstībai"),
    'KUSTĪBA "PAR!"': Party("Kustība «Par!»", "Par!"),
    "PLI": Party("Par!/LA/Izaugsme (PLI)", "PLI", None, ("Latvijas attīstībai", "Kustība «Par!»")),
    'POLITISKO PARTIJU APVIENĪBA "SASKAŅAS CENTRS"': Party("Saskaņas Centrs", "SC", "Saskaņas Centrs"),
    '"SASKAŅA" SOCIĀLDEMOKRĀTISKĀ PARTIJA': Party("Saskaņa", "Saskaņa"),
    '"CENTRA PARTIJA"': Party("Centra partija", "Centra partija"),
    'PARTIJA "GODS KALPOT RĪGAI"': Party("Gods kalpot Rīgai", "GKR", "Gods kalpot Rīgai"),
    "JKP JAUNĀ KONSERVATĪVĀ PARTIJA": Party(
        "Jaunā konservatīvā partija", "JKP", "Jaunā konservatīvā partija"),
    "LATVIJAS SOCIĀLDEMOKRĀTISKĀ STRĀDNIEKU PARTIJA": Party(
        "Latvijas Sociāldemokrātiskā strādnieku partija", "LSDSP"),
}

# Reklāmas izvietošanas rindas vēlēšanu deklarācijā (II daļa, 1. punkts).
_CHANNELS = (
    ("telpās un publiskās vietās", ("h) telpās un publiskās",)),
    ("radio", ("b) sabiedriskajā radio", "d) komerciālajā radio")),
    ("internetā", ("g) internetā",)),
    ("presē", ("e) laikrakstos", "f) laikrakstos")),
    ("televīzijā", ("a) sabiedriskajā televīzijā", "c) komerciālajā televīzijā")),
)

METRICS = (
    ("kampana", f"Kampaņas izdevumi {ELECTION_YEAR}"),
    ("ziedojumi", f"Ziedojumi un biedru nauda {ELECTION_YEAR}"),
    ("ienemumi", "Ieņēmumi {report_year}"),
    ("valsts", "Valsts finansējuma daļa {report_year}"),
    ("nauda", "Nauda {report_year}. gada beigās"),
)


def _raw_value(raw: dict[str, float], prefix: str) -> Optional[float]:
    """Deklarācijas rindas summa. Trūkstoša rinda ir ``None``, nevis 0 €."""
    return next((v for label, v in raw.items() if label.strip().startswith(prefix)), None)


def _campaign(decl: Optional[dict]) -> Optional[dict]:
    if not decl:
        return None
    raw = json.loads(decl["raw_data"] or "{}")
    total = _raw_value(raw, "IZDEVUMI KOPĀ")
    if total is None:
        logger.warning("KNAB deklarācijā nav rindas «IZDEVUMI KOPĀ»: %s", decl["detail_url"])
        return None
    channels = [
        (label, sum(_raw_value(raw, p) or 0 for p in prefixes)) for label, prefixes in _CHANNELS
    ]
    return {
        "expenses": total,
        "income": _raw_value(raw, "IEŅĒMUMI KOPĀ"),
        "ads": sum(v for _, v in channels),
        "channels": sorted((c for c in channels if c[1]), key=lambda c: -c[1]),
        "date": decl["date"],
        "url": decl["detail_url"],
    }


def _annual(decl: Optional[dict]) -> Optional[dict]:
    if not decl or decl["income_total"] is None:
        return None
    return {
        "income": decl["income_total"],
        "state": decl["income_state_budget"],
        "donations": decl["income_donations"],
        "fees": decl["income_membership"],
        "expenses": decl["expenses_total"],
        "cash": _raw_value(json.loads(decl["raw_data"] or "{}"), "XX. Naudas atlikums"),
        "date": decl["date"],
        "url": decl["detail_url"],
    }


def _report_year(db: sqlite3.Connection) -> int:
    """Jaunākais gads, par kuru pārskatu iesniegusi vismaz puse partiju."""
    counts = db.execute(
        "SELECT year, COUNT(DISTINCT UPPER(party)) AS n FROM knab_declarations "
        "WHERE declaration_type = 'Gada pārskats' GROUP BY year ORDER BY year DESC"
    ).fetchall()
    most = max((r["n"] for r in counts), default=0)
    return next((r["year"] for r in counts if r["n"] * 2 >= most), ELECTION_YEAR - 1)


def _ledger(rows: list[sqlite3.Row]) -> Optional[dict]:
    """Partijas maksājumu kopsavilkums; atmaksas ir negatīvas summas."""
    if not rows:
        return None
    by_donor: dict[tuple, float] = defaultdict(float)
    for r in rows:
        by_donor[_donor_key(r)] += r["amount_eur"]
    total = sum(by_donor.values())
    year = [r["amount_eur"] for r in rows if r["date"][:4] == str(ELECTION_YEAR)]
    return {
        "total": total,
        "payments": sum(r["amount_eur"] > 0 for r in rows),
        "since": min(r["date"] for r in rows)[:4],
        "top10": sum(sorted(by_donor.values(), reverse=True)[:10]) / total * 100
        if total > 0 and len(by_donor) > 10 else None,
        "year_received": sum(a for a in year if a > 0),
        "year_refunded": -sum(a for a in year if a < 0),
        "year_net": sum(year) if year else None,
    }


def _donor_key(r: sqlite3.Row) -> tuple[str, str]:
    """Viens cilvēks = vārds un maskētais kods; kods vien atkārtojas dažādiem cilvēkiem."""
    return " ".join(r["donor_name"].upper().split()), r["donor_pid_masked"] or ""


def _party(knab_name: str) -> Party:
    key = " ".join(knab_name.upper().split())
    if key not in PARTIES:
        logger.warning("KNAB partijai nav ieraksta PARTIES: %s", knab_name)
        return Party(knab_name, knab_name)
    return PARTIES[key]


def _by_party(latest: dict[str, dict]) -> dict[str, dict]:
    """Pārdēvētas partijas vecais un jaunais KNAB nosaukums ir viena rinda; uzvar jaunākais."""
    return {_party(d["party"]).name: d for d in sorted(latest.values(), key=lambda d: d["date"] or "")}


def _top_donors(rows: list[sqlite3.Row], profiles: dict[int, str]) -> list[dict]:
    donors: dict[tuple, dict] = {}
    for r in rows:
        d = donors.setdefault(_donor_key(r), {
            "name": r["donor_name"], "sum": 0.0, "parties": set(), "page": None})
        d["sum"] += r["amount_eur"]
        d["parties"].add(_party(r["party"]).short)
        if not r["donor_name"].isupper():
            d["name"] = r["donor_name"]
        if r["politician_id"] in profiles:
            d["name"], d["page"] = profiles[r["politician_id"]], _slugify(profiles[r["politician_id"]])
    top = sorted(donors.values(), key=lambda d: (-d["sum"], d["name"]))[:TOP_DONORS]
    for d in top:
        d["name"] = d["name"].title() if d["name"].isupper() else d["name"]
        d["parties"] = ", ".join(sorted(d["parties"]))
    return top


def party_donations(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """``parties.name`` → KNAB maksājumu kopsavilkums partijas lapai.

    Tie paši nosaukumi un tas pats aprēķins kā finanses.html. Apvienības summā
    dalībpartiju maksājumu nav: tām KNAB ir savas rindas (``members``).
    """
    payments: dict[str, list] = defaultdict(list)
    members: dict[str, tuple[str, ...]] = {}
    for r in db.execute(
            "SELECT party, amount_eur, donor_name, donor_pid_masked, date, scraped_at FROM knab_donations"):
        party = _party(r["party"])
        if party.db_name:
            payments[party.db_name].append(r)
            members[party.db_name] = party.members
    out = {}
    for name, rows in payments.items():
        ledger = _ledger(rows)
        out[name] = {
            "total": ledger["total"],
            "since": ledger["since"],
            "year": ELECTION_YEAR,
            "year_net": ledger["year_net"],
            # Kam reģistrēta tikai atmaksa, tas šai partijai nav maksājis.
            "payers": len({_donor_key(r) for r in rows if r["amount_eur"] > 0}),
            "members": members[name],
            "data_date": max(r["scraped_at"] for r in rows),
        }
    return out


def finanses_context(db: sqlite3.Connection) -> dict[str, Any]:
    rows = db.execute(
        "SELECT k.party, k.amount_eur, k.donor_name, k.donor_pid_masked, k.date, "
        "k.scraped_at, d.politician_id FROM knab_donations k "
        "LEFT JOIN knab_donors d ON d.id = k.donor_id"
    ).fetchall()
    payments: dict[str, list] = defaultdict(list)
    for r in rows:
        payments[_party(r["party"]).name].append(r)
    report_year = _report_year(db)
    campaigns = _by_party(latest_declarations(db, "Vēlēšanu deklarācija", ELECTION_YEAR))
    reports = _by_party(latest_declarations(db, "Gada pārskats", report_year))
    parties = {_party(r["party"]).name: _party(r["party"]) for r in [*rows, *campaigns.values(), *reports.values()]}
    status = get_coalition_map(db)

    in_saeima, others = [], []
    for key, party in parties.items():
        camp, rep, led = _campaign(campaigns.get(key)), _annual(reports.get(key)), _ledger(payments.get(key, []))
        short = lookup_party_short_name(party.db_name, db) if party.db_name else None
        share = rep["state"] / rep["income"] * 100 if rep and rep["income"] and rep["state"] is not None else None
        entry = {
            "name": party.name, "members": party.members, "camp": camp, "rep": rep, "led": led,
            "page": _party_page_slug(short) if party.db_name in status and short else None,
            "kampana": camp and camp["expenses"],
            "ziedojumi": led and led["year_net"],
            "ienemumi": rep and rep["income"],
            "valsts": share,
            "nauda": rep and rep["cash"],
        }
        seated = status.get(party.db_name) in ("coalition", "opposition")
        (in_saeima if seated else others).append(entry)
    for group in (in_saeima, others):
        group.sort(key=lambda p: (-(p["kampana"] if p["kampana"] is not None else -1), p["name"]))

    # Saite uz profilu tikai tad, ja politiķim atbilst viens ziedotājs: sasaiste
    # notiek pēc vārda, un vairāki kodi nozīmē iespējamu vārdabrāli (T1).
    profiles = {r["id"]: r["name"] for r in db.execute(
        "SELECT p.id, p.name FROM tracked_politicians p JOIN knab_donors d ON d.politician_id = p.id "
        "WHERE COALESCE(p.relationship_type, '') != 'inactive' "
        "GROUP BY p.id HAVING COUNT(DISTINCT d.personal_id_masked) = 1")}
    return {
        "groups": [g for g in (("15. Saeimā", in_saeima), ("Citas partijas un apvienības", others)) if g[1]],
        "metrics": [(k, label.format(report_year=report_year)) for k, label in METRICS],
        "donors": _top_donors(rows, profiles),
        "election_year": ELECTION_YEAR,
        "report_year": report_year,
        "data_date": max((r["scraped_at"] for r in rows), default=""),
        "last_payment": max((r["date"] for r in rows), default=""),
    }


def render_finanses(env: Environment, db: sqlite3.Connection, atmina_dir: Path) -> None:
    html = env.get_template("finanses.html.j2").render(**finanses_context(db))
    (atmina_dir / "finanses.html").write_text(html, encoding="utf-8")
