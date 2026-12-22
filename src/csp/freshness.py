"""Vai CSP ir jaunāki dati nekā statistikas lapā — viena rinda rutīnas statusam.

Tikai lasa: datus atsvaidzina ar roku (``python -m src.csp --apply``), jo tā ir
datu mutācija un publicēšana. Salīdzina CSP mapes saraksta ``updated`` ar
``csp_metadata.csp_updated``, ko pēdējā ielāde saglabāja.
"""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from src.csp.client import BASE_URL
from src.csp.tables import DASHBOARD_ORDER, TABLES

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "csp.db"
_RIGA = ZoneInfo("Europe/Riga")
_TIMEOUT = 8


def _folder_listing(folder: str) -> list[dict]:
    resp = httpx.get(f"{BASE_URL}/{folder}", timeout=_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def _published_at(table_id: str) -> datetime:
    """Kad CSP tabulu pēdējoreiz atjaunoja. Saraksts raksta Latvijas laiku bez
    joslas, ielāde (``csp_updated``) — UTC ar «Z» (T17)."""
    folder, _, name = TABLES[table_id]["path"].rpartition("/")
    for item in _folder_listing(folder):
        if item["id"] == name:
            return datetime.fromisoformat(item["updated"]).replace(tzinfo=_RIGA)
    raise LookupError(f"{name} nav mapē {folder}")


def check_freshness(db_path: str | Path = DEFAULT_DB) -> dict:
    """``{"checked": n, "newer": [(nosaukums, datums)], "failed": [nosaukums]}``."""
    with closing(sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)) as conn:
        stored = dict(conn.execute("SELECT table_id, csp_updated FROM csp_metadata").fetchall())

    def probe(table_id: str):
        try:
            return _published_at(table_id)
        except (httpx.HTTPError, LookupError, KeyError, ValueError, TypeError) as exc:
            return exc

    with ThreadPoolExecutor(5) as pool:
        results = dict(zip(DASHBOARD_ORDER, pool.map(probe, DASHBOARD_ORDER), strict=True))

    newer, failed = [], []
    for table_id, published in results.items():
        label = TABLES[table_id]["label"]
        if isinstance(published, Exception):
            failed.append(label)
            continue
        ours = stored.get(table_id)
        if not ours or published > datetime.fromisoformat(ours).astimezone(timezone.utc):
            newer.append((label, published.strftime("%d.%m.%Y")))
    return {"checked": len(results) - len(failed), "newer": newer, "failed": failed}


def freshness_line(db_path: str | Path = DEFAULT_DB) -> str:
    """Rinda ``print_routine``: kas jauns, cik pārbaudīts un kas neizdevās."""
    result = check_freshness(db_path)
    total = len(TABLES)
    tail = f"pārbaudīti {result['checked']} no {total}"
    if result["failed"]:
        tail += f"; neizdevās: {', '.join(result['failed'])}"
    if result["newer"]:
        names = ", ".join(f"{label} ({day})" for label, day in result["newer"])
        return (f"⚠ Statistikas lapa: CSP ir jaunāki dati — {names}; {tail} — "
                "wiki/operations/commands.md § CSP statistikas datu atsvaidzināšana")
    if result["failed"]:
        return f"⚠ Statistikas lapa: CSP dati nav pilnībā pārbaudīti ({tail})"
    return f"Statistikas lapa: CSP nekā jaunāka nav ({tail})"
