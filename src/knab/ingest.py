"""KNAB politiskā finansējuma ielādes slānis (tīkls + glabāšana).

Ielādē ziedojumus un deklarācijas no info.knab.gov.lv JSON API un glabā tos
`knab_*` tabulās caur dedup kāpnēm.  Konstantes un tīrie parseri dzīvo
``src/knab/parse.py``; lasīšanas puses vaicājumi — ``src/knab/queries.py``.

VĒSTURE: KNAB 2026-07-23 pārbūvēja info.knab.gov.lv par JS SPA.  Vecās
servera renderētās HTML tabulas ir pazudušas (lapas tagad ir ~730 baitu
čaulas), un dati nāk no JSON API zem ``/api``.  Dzīvais ielādes dzinējs
(``fetch_all_donations`` / ``fetch_all_declarations``) runā ar to API.
HTML parsēšanas palīgi ``parse.py`` ir LEGACY un vairs netiek sasniegti.
"""

import re
import time
from collections import Counter
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
from bs4 import BeautifulSoup

from src.db import get_db, log_action, now_lv
from src.knab.parse import (
    API_BASE,
    KNAB_BASE,
    LVL_TO_EUR_RATE,
    RATE_LIMIT_SECONDS,
    TRACKED_PARTIES,
    _declaration_detail_from_rows,
    _parse_date_lv,
    parse_declaration_detail,
)

# ---------------------------------------------------------------------------
# Paginated fetch engine
# ---------------------------------------------------------------------------


def _build_url(base: str, page: int = 0, per_page: int = 500, **filters) -> str:
    """Build paginated KNAB URL with query params."""
    params = {"page": page, "recordsPerPage": per_page}
    params.update(filters)
    return f"{base}?{urlencode(params)}"


def _fetch_page(url: str, client: httpx.Client) -> str:
    """Fetch one page with 3-retry logic and exponential backoff."""
    for attempt in range(3):
        try:
            resp = client.get(url, timeout=30)
            resp.raise_for_status()
            return resp.text
        except (httpx.HTTPError, httpx.TimeoutException) as exc:
            if attempt == 2:
                raise
            wait = 2 ** (attempt + 1)
            print(f"[KNAB] Error ({exc}), retrying in {wait}s...")
            time.sleep(wait)
    # Unreachable, but keeps type checker happy
    raise RuntimeError("_fetch_page: exhausted retries")


# ---------------------------------------------------------------------------
# JSON API client (2026-07 SPA rebuild)
# ---------------------------------------------------------------------------


def _fetch_json(url: str, client: httpx.Client) -> dict:
    """GET *url* and return parsed JSON, with the same 3-retry/backoff shape
    as ``_fetch_page``.
    """
    for attempt in range(3):
        try:
            resp = client.get(url, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except (httpx.HTTPError, httpx.TimeoutException, ValueError) as exc:
            if attempt == 2:
                raise
            wait = 2 ** (attempt + 1)
            print(f"[KNAB] API error ({exc}), retrying in {wait}s...")
            time.sleep(wait)
    raise RuntimeError("_fetch_json: exhausted retries")


def _get_total_pages(html: str, per_page: int = 500) -> int:  # noqa: ARG001 - per_page accepted for API consistency; callers pass it, pagination extracted from HTML directly
    """Extract total page count from pagination.

    KNAB pagination uses 0-indexed page params in the last <li><a> before
    the "next" arrow.  The displayed text is 1-indexed (e.g. "1467" means
    page=1466).  We find the highest page number in the pagination links
    and add 1 to get the total page count.
    """
    soup = BeautifulSoup(html, "lxml")
    pagination = soup.find("ul", class_="pagination")
    if pagination is None:
        return 1

    max_page = 0
    for link in pagination.find_all("a"):
        href = link.get("href", "")
        qs = parse_qs(urlparse(href).query)
        if "page" in qs:
            try:
                p = int(qs["page"][0])
                # Exclude "next" arrow links — they point to page+1, not the last page
                # We only want the numbered page links
                if p > max_page:
                    max_page = p
            except ValueError:
                continue

    return max_page + 1  # 0-indexed → count


def _upsert_donor(db, name: str, pid_masked: str) -> int:
    """Get or create donor record in knab_donors, return donor_id."""
    row = db.execute(
        "SELECT id FROM knab_donors WHERE name = ? AND personal_id_masked = ?",
        (name, pid_masked),
    ).fetchone()
    if row:
        return row[0]

    db.execute(
        "INSERT INTO knab_donors (name, personal_id_masked) VALUES (?, ?)",
        (name, pid_masked),
    )
    return db.execute("SELECT last_insert_rowid()").fetchone()[0]


class IncompleteSnapshotError(RuntimeError):
    """KNAB atbilde nav pilna vai nav ticama — DB paliek neskarta."""


# Partijai pazudis vairāk par šo daļu ierakstu → apstājas, nevis dzēš.
MAX_PARTY_SHRINK = 0.05


def _donor_key(name: str, code: str) -> tuple[str, str]:
    """KNAB vienu cilvēku raksta gan «Dace Pūce», gan «DACE PŪCE»."""
    return " ".join((name or "").upper().split()), (code or "").strip()


def _check_snapshot(db, donations: list[dict]) -> None:
    """Atsakās, ja jaunā kopa ir mazāka, nekā esošā DB ļauj ticēt."""
    if not donations:
        raise IncompleteSnapshotError("KNAB neatdeva nevienu ziedojumu")
    ids = {d["knab_id"] for d in donations}
    if None in ids or "" in ids or len(ids) != len(donations):
        raise IncompleteSnapshotError(
            f"{len(donations)} ierakstiem ir tikai {len(ids)} derīgi public_id"
        )
    incoming = Counter(d["party"].upper() for d in donations)
    stored = Counter(
        r["party"].upper() for r in db.execute("SELECT party FROM knab_donations")
    )
    shrunk = {
        party: (n, incoming[party])
        for party, n in stored.items()
        if incoming[party] < n - max(5, n * MAX_PARTY_SHRINK)
    }
    if shrunk:
        raise IncompleteSnapshotError(f"partijām pazuduši ieraksti (bija, ir): {shrunk}")


def _replace_donations(db, donations: list[dict]) -> int:
    """Aizstāj visu ``knab_donations`` saturu ar pilno KNAB kopu vienā transakcijā.

    KNAB maina ``public_id``, veidu un vecus ierakstus, un viena diena var saturēt
    vairākus pilnīgi vienādus īstus maksājumus. Sapludināšana pēc satura to
    nespēja atšķirt: 2026-12-25 izmēģinājums beidzās 438 574 € zem KNAB kopsummas
    (docs/audits/2026-12-25-finanses.md). Kopa ir pilna un maza, tāpēc to aizstāj.

    ``knab_donors`` rindas un to saites ar politiķiem paliek. Atgriež rindu skaitu.
    """
    _check_snapshot(db, donations)
    scraped_at = now_lv()
    # Saistītā rinda pirmā: dažādi rakstītam vārdam paliek tā, kurai ir politiķis.
    donor_ids: dict[tuple[str, str], int] = {}
    for r in db.execute(
        "SELECT id, name, personal_id_masked FROM knab_donors "
        "ORDER BY politician_id IS NULL, id"
    ):
        donor_ids.setdefault(_donor_key(r["name"], r["personal_id_masked"]), r["id"])
    try:
        db.execute("DELETE FROM knab_donations")
        for d in donations:
            key = _donor_key(d["donor_name"], d["donor_pid_masked"])
            if key not in donor_ids:
                donor_ids[key] = _upsert_donor(db, d["donor_name"], d["donor_pid_masked"])
            db.execute(
                """INSERT INTO knab_donations
                   (knab_id, donor_id, party, donation_type, amount_eur, currency,
                    original_amount, donor_name, donor_pid_masked, date, detail_url, scraped_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    d["knab_id"], donor_ids[key], d["party"], d["donation_type"],
                    d["amount_eur"], d["currency"], d["original_amount"],
                    d["donor_name"], d["donor_pid_masked"], d["date"],
                    d["detail_url"], scraped_at,
                ),
            )
        n = db.execute("SELECT COUNT(*) FROM knab_donations").fetchone()[0]
        if n != len(donations):
            raise IncompleteSnapshotError(f"ierakstītas {n} no {len(donations)} rindām")
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return n


def _fetch_all_parties(client: httpx.Client) -> list[dict]:
    """Fetch ALL parties from /api/parties, following pagination.

    The endpoint is paginated like every other list endpoint (default limit
    20, ~113 parties total) — reading only the first response silently
    dropped 16 of the 21 tracked parties on the first API-era refresh
    (2026-07-24: "5/20 tracked"). Request a large limit AND follow
    totalPages defensively in case the server caps the limit.
    """
    parties: list[dict] = []
    page = 1
    while True:
        data = _fetch_json(f"{API_BASE}/parties?page={page}&limit=500", client)
        parties.extend(data.get("parties", []))
        total_pages = data.get("pagination", {}).get("totalPages", page)
        if page >= total_pages:
            return parties
        page += 1


def _payment_to_donation(pay: dict) -> dict:
    """Map one ``/api/payments`` record to the ``_store_donations`` dict shape.

    ``amountDisplay`` is the display value in the record's own currency; for
    non-EUR (historical LVL) rows ``amount_eur`` is converted, while
    ``original_amount`` keeps the display value.  ``knab_id`` is the API's
    stable ``public_id``.
    """
    original = float(pay["amountDisplay"])
    currency = pay.get("currency", "EUR")
    if currency == "EUR":
        amount_eur = original
    else:
        # Only LVL is known to appear; convert at the fixed adoption rate.
        amount_eur = round(original / LVL_TO_EUR_RATE, 2)

    public_id = pay["public_id"]
    detail_url = f"{KNAB_BASE}/donations/show?public_id={public_id}"

    return {
        "knab_id": public_id,
        "party": pay["party"],
        "donation_type": pay.get("type", ""),
        "amount_eur": amount_eur,
        "currency": currency,
        "original_amount": original,
        "donor_name": pay.get("person", ""),
        "donor_pid_masked": pay.get("personCode", ""),
        "date": _parse_date_lv(pay["date"]),
        "detail_url": detail_url,
    }


def _fetch_party_payments(
    party: dict, client: httpx.Client, per_page: int = 500, delay: float = RATE_LIMIT_SECONDS
) -> list[dict]:
    """Visi vienas partijas maksājumi; kļūda, ja skaits nesakrīt ar API ``total``."""
    rows: list[dict] = []
    page = 1
    while True:
        data = _fetch_json(
            f"{API_BASE}/payments?party_public_id={party['public_id']}"
            f"&page={page}&limit={per_page}",
            client,
        )
        payments = data.get("payments", [])
        rows.extend(_payment_to_donation(p) for p in payments)
        paging = data["pagination"]
        if page >= paging["totalPages"] or not payments:
            break
        page += 1
        time.sleep(delay)
    if len(rows) != paging["total"]:
        raise IncompleteSnapshotError(
            f"{party.get('name')}: saņemti {len(rows)} no {paging['total']} maksājumiem"
        )
    return rows


def fetch_all_donations(
    db_path: str | None = None,
    per_page: int = 500,
    delay: float = RATE_LIMIT_SECONDS,
) -> int:
    """Lejupielādē visu izsekoto partiju maksājumus un aizstāj tabulu.

    DB tiek aiztikta tikai pēc tam, kad visas partijas saņemtas pilnībā.
    Atgriež saglabāto rindu skaitu.
    """
    headers = {"User-Agent": "atmina.lv political transparency research"}
    donations: list[dict] = []
    with httpx.Client(headers=headers, follow_redirects=True) as client:
        parties = _fetch_all_parties(client)
        tracked = [p for p in parties if _is_tracked_party(p.get("name", ""))]
        print(f"[KNAB] Donations: {len(tracked)}/{len(parties)} tracked parties")
        for party in tracked:
            time.sleep(delay)
            donations.extend(_fetch_party_payments(party, client, per_page, delay))

    db = get_db(db_path)
    try:
        before = db.execute("SELECT COUNT(*) FROM knab_donations").fetchone()[0]
        stored = _replace_donations(db, donations)
    finally:
        db.close()

    log_action(
        action="knab_fetch_donations",
        status="success",
        details={"rows_before": before, "rows": stored, "tracked_parties": len(tracked)},
        db_path=db_path,
    )
    print(f"[KNAB] Done: {stored} donations (before: {before})")
    return stored


# ---------------------------------------------------------------------------
# Declaration fetch engine
# ---------------------------------------------------------------------------


def _is_tracked_party(party_name: str) -> bool:
    """Check if *party_name* matches any entry in TRACKED_PARTIES.

    Uses case-insensitive comparison with both prefix and contains
    matching because KNAB party names can be longer than what we store
    (e.g. ``"APVIENOTAIS SARAKSTS"`` is a prefix of the full coalition
    name that includes partner parties).
    """
    party_lower = party_name.lower()
    for tracked in TRACKED_PARTIES:
        tracked_lower = tracked.lower()
        if tracked_lower in party_lower or party_lower.startswith(tracked_lower):
            return True
    return False


def _declaration_known(db, d: dict) -> bool:
    """Vai tieši šis iesniegums jau ir DB.

    Partija to pašu pārskatu var iesniegt atkārtoti ar jaunu ``public_id``; tas
    ir jauns iesniegums, un lasītāji ņem jaunāko (``queries.latest_declarations``).
    Vecajām HTML laika rindām ir sintētisks ``DDMMGGGG-skaitlis`` id, tāpēc tās
    atpazīst pēc partijas, veida, gada un iesniegšanas dienas.
    """
    rows = db.execute(
        """SELECT knab_id, party, date FROM knab_declarations
           WHERE knab_id = ? OR (declaration_type = ? AND year = ?)""",
        (d["knab_id"], d["declaration_type"], d["year"]),
    ).fetchall()
    return any(
        r["knab_id"] == d["knab_id"]
        or (
            re.fullmatch(r"\d{8}-\d+", r["knab_id"] or "")
            # SQLite UPPER() ir tikai ASCII, tāpēc partiju salīdzina Python.
            and r["party"].upper() == d["party"].upper()
            and r["date"] == d.get("date")
        )
        for r in rows
    )


def _store_declarations(db, declarations: list[dict]) -> int:
    """Store parsed declarations that ``_declaration_known`` does not recognise.

    Each dict may carry the financial detail fields (income_*/expenses_*/
    raw_data); when present they are written on INSERT so no separate detail
    pass is required.  Returns count of new records inserted.
    """
    total_new = 0
    for d in declarations:
        if _declaration_known(db, d):
            continue
        db.execute(
            """INSERT OR IGNORE INTO knab_declarations
               (knab_id, party, declaration_type, year, date, detail_url,
                income_total, income_donations, income_membership,
                income_state_budget, expenses_total, expenses_advertising,
                expenses_salaries, raw_data, scraped_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                d["knab_id"],
                d["party"],
                d["declaration_type"],
                d["year"],
                d.get("date", ""),
                d.get("detail_url", ""),
                d.get("income_total"),
                d.get("income_donations"),
                d.get("income_membership"),
                d.get("income_state_budget"),
                d.get("expenses_total"),
                d.get("expenses_advertising"),
                d.get("expenses_salaries"),
                d.get("raw_data"),
                now_lv(),
            ),
        )
        total_new += db.execute("SELECT changes()").fetchone()[0]
    db.commit()
    return total_new


# SPA detail route + list-endpoint config per declaration source. Annual
# reports live in /api/reports (NOT /api/declarations); both share the row
# shape and detail endpoints.
_DECL_SOURCES = [
    # (list_endpoint, list_key, detail_endpoint, spa_show_route)
    ("declarations", "declarations", "declarations", "declarations/show"),
    ("reports", "reports", "reports", "annual-reports/show"),
]


def _record_to_declaration(rec: dict, spa_show_route: str) -> dict:
    """Map a ``/api/declarations`` or ``/api/reports`` list record to the base
    ``_store_declarations`` dict (financial fields filled in later from detail).
    """
    public_id = rec["public_id"]
    return {
        "knab_id": public_id,
        "party": rec["party"],
        "declaration_type": rec.get("type", ""),
        "year": rec.get("year", 0),
        "date": _parse_date_lv(rec["date"]) if rec.get("date") else "",
        "detail_url": f"{KNAB_BASE}/{spa_show_route}?public_id={public_id}",
    }


def fetch_all_declarations(
    db_path: str | None = None,
    per_page: int = 500,
    delay: float = RATE_LIMIT_SECONDS,
    max_pages: int = 0,
) -> int:
    """Page through both KNAB declaration JSON endpoints, storing only tracked
    parties with their full financial detail.

    Election declarations come from ``/api/declarations`` and annual reports
    from ``/api/reports``.  These endpoints have no server-side party filter, so
    tracked parties are selected client-side via ``_is_tracked_party``.  For
    each tracked record the detail endpoint is fetched and its ``rows`` mapped
    to income_*/expenses_*/raw_data (section-gated FIELD_MAP), then written on
    INSERT.  ``max_pages`` caps the TOTAL list pages fetched across BOTH
    endpoints.  Returns count of newly inserted records.
    """
    db = get_db(db_path)

    headers = {"User-Agent": "atmina.lv political transparency research"}
    total_new = 0
    total_seen = 0
    total_filtered = 0
    pages_fetched = 0

    with httpx.Client(headers=headers, follow_redirects=True) as client:
        for list_ep, list_key, detail_ep, spa_route in _DECL_SOURCES:
            page = 1
            while True:
                if max_pages > 0 and pages_fetched >= max_pages:
                    break
                if pages_fetched > 0 and delay > 0:
                    time.sleep(delay)

                url = f"{API_BASE}/{list_ep}?page={page}&limit={per_page}"
                data = _fetch_json(url, client)
                pages_fetched += 1

                records = data.get(list_key, [])
                total_seen += len(records)
                tracked_recs = [r for r in records if _is_tracked_party(r.get("party", ""))]
                total_filtered += len(records) - len(tracked_recs)

                for rec in tracked_recs:
                    d = _record_to_declaration(rec, spa_route)
                    # Skip the detail fetch when we already have this submission.
                    if _declaration_known(db, d):
                        continue
                    if delay > 0:
                        time.sleep(delay)
                    detail = _fetch_json(
                        f"{API_BASE}/{detail_ep}/{rec['public_id']}", client
                    )
                    # /api/declarations/{id} -> {"declaration": {...}},
                    # /api/reports/{id}      -> {"report": {...}}
                    obj = detail.get(detail_ep[:-1], {})
                    financials = _declaration_detail_from_rows(obj.get("rows", []))
                    d.update(financials)
                    total_new += _store_declarations(db, [d])

                total_pages = data.get("pagination", {}).get("totalPages", page)
                if page >= total_pages or not records:
                    break
                page += 1

            if max_pages > 0 and pages_fetched >= max_pages:
                break

    db.close()

    log_action(
        action="knab_fetch_declarations",
        status="success",
        details={
            "pages": pages_fetched,
            "new_records": total_new,
            "total_seen": total_seen,
            "filtered_out": total_filtered,
            "per_page": per_page,
        },
        db_path=db_path,
    )

    print(
        f"[KNAB] Done: {total_new} new declarations from {pages_fetched} pages "
        f"({total_filtered}/{total_seen} filtered)"
    )
    return total_new


# ---------------------------------------------------------------------------
# Declaration detail fetch engine
# ---------------------------------------------------------------------------


def fetch_declaration_details(
    db_path: str | None = None,
    delay: float = RATE_LIMIT_SECONDS,
    max_count: int = 0,
) -> int:
    """Fetch detail pages for declarations missing financial data.

    LEGACY: superseded by the JSON-API ``fetch_all_declarations``, which now
    writes income_*/expenses_*/raw_data inline on INSERT.  This function still
    targets the old server-rendered HTML detail pages via ``parse_declaration_detail``
    and ``_fetch_page``; against the current SPA those URLs return empty shells.
    Kept for reference / historical backfill of any legacy NULL rows only.

    Queries all rows with NULL income_total and a non-empty detail_url,
    fetches each detail page, parses financials, and UPDATEs the row.

    If *max_count* > 0, stop after that many (useful for testing).
    Returns count of successfully updated declarations.
    """

    db = get_db(db_path)
    rows = db.execute(
        "SELECT id, detail_url FROM knab_declarations "
        "WHERE income_total IS NULL AND detail_url != ''"
    ).fetchall()

    if not rows:
        print("[KNAB] No declarations need detail fetching.")
        db.close()
        return 0

    total = len(rows)
    if max_count > 0:
        rows = rows[:max_count]
        total = len(rows)

    print(f"[KNAB] Fetching details for {total} declarations...")

    headers = {"User-Agent": "atmina.lv political transparency research"}
    updated = 0

    with httpx.Client(headers=headers, follow_redirects=True) as client:
        for i, row in enumerate(rows):
            decl_id = row[0]
            url = row[1]

            try:
                html = _fetch_page(url, client)
                data = parse_declaration_detail(html)

                db.execute(
                    """UPDATE knab_declarations SET
                       income_total = ?,
                       income_donations = ?,
                       income_membership = ?,
                       income_state_budget = ?,
                       expenses_total = ?,
                       expenses_advertising = ?,
                       expenses_salaries = ?,
                       raw_data = ?
                    WHERE id = ?""",
                    (
                        data.get("income_total"),
                        data.get("income_donations"),
                        data.get("income_membership"),
                        data.get("income_state_budget"),
                        data.get("expenses_total"),
                        data.get("expenses_advertising"),
                        data.get("expenses_salaries"),
                        data.get("raw_data", "{}"),
                        decl_id,
                    ),
                )
                db.commit()
                updated += 1

            except Exception as exc:
                print(f"[KNAB] Error fetching detail id={decl_id}: {exc}")

            if (i + 1) % 20 == 0:
                print(f"[KNAB] Detail progress: {i + 1}/{total}, {updated} updated")

            if delay > 0 and i < len(rows) - 1:
                time.sleep(delay)

    db.close()

    log_action(
        action="knab_fetch_declaration_details",
        status="success",
        details={"total_queued": total, "updated": updated},
        db_path=db_path,
    )

    print(f"[KNAB] Done: {updated}/{total} declaration details fetched")
    return updated


# ---------------------------------------------------------------------------
# Convenience entry points
# ---------------------------------------------------------------------------


def fetch_all(db_path: str | None = None, delay: float = RATE_LIMIT_SECONDS) -> dict:
    """Full KNAB refresh: init DB, fetch donations + declarations, run checks.

    Prints a banner summarising results.  Returns a summary dict.
    """
    from src.db import init_db
    from src.knab.analyze import run_all_checks

    init_db(db_path)
    new_donations = fetch_all_donations(db_path=db_path, delay=delay)
    new_declarations = fetch_all_declarations(db_path=db_path, delay=delay)
    checks = run_all_checks(db_path)

    summary = {
        "new_donations": new_donations,
        "new_declarations": new_declarations,
        "checks": checks,
    }

    print("=" * 60)
    print("[KNAB] Full update complete")
    print(f"  New donations:      {new_donations}")
    print(f"  New declarations:   {new_declarations}")
    print(f"  Checks:             {checks}")
    print("=" * 60)

    return summary
