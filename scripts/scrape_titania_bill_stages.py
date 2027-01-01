"""titania.saeima.lv posmu tabulas `saeima_bills` rindām: «procesā» vai ar `--all` visām.

Kāpēc: līdz ~2026-09 ielāde steidzama likumprojekta galīgajā (2.) lasījumā
`saeima_bill_stages.stage_result` ierakstīja «Pieņemts», nevis Saeimas iznākumu
«Likums», tāpēc pieņemti likumi rādās «procesā». Patiesības avots ir titania;
šis skripts tikai LASA (DB `mode=ro`) un raksta CSV, ko izmanto
`scripts/backfill_bill_stage_result_from_titania.py`.

`--all` ir īstā pārbaude (2026-12-28): prezidenta atdots likums DB paliek «pieņemts»,
un «Iekļauts»/«Nav izskatāms» citur nav redzams. `continues` = vecais numurs no lauka
«14.Saeimas likumprojekta Nr.».

Neapstrādātais HTML → `E:/atmina/.scratch/titania_html/`. Kļūda → 1 atkārtojums,
tad ierakstīta `error` kolonnā; skrējiens neapstājas.

Lietošana:
    .venv/Scripts/python.exe scripts/scrape_titania_bill_stages.py --all --workers 3 --out x.csv   (~10 min)
    .venv/Scripts/python.exe scripts/scrape_titania_bill_stages.py --limit 5 --out x.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.db import PRODUCTION_DB_PATH  # noqa: E402
from src.saeima.convocation import bill_document_url  # noqa: E402
from src.saeima.titania import parse_sasaiste_row, parse_stage_table  # noqa: E402

CONTINUES_RE = re.compile(r"\d+\.\s*Saeimas\s+likumprojekta\s+Nr\.\s*(?:<[^>]+>|\s)*(\d+/Lp\d+)")
PAUSE_S = 0.5
HTML_DIR = ROOT / ".scratch" / "titania_html"
DEFAULT_OUT = ROOT / "data" / "titania_bill_stages_2026-10-19.csv"
FIELDS = ["document_nr", "bill_type", "titania_status", "stages", "continues", "error"]


def fetch(session: requests.Session, url: str) -> tuple[bytes, str]:
    """→ (neapstrādātie baiti, atkodēts teksts). 1 atkārtojums, tad izņēmums."""
    last: Exception | None = None
    for attempt in range(2):
        time.sleep(PAUSE_S)
        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            return r.content, r.content.decode(r.encoding or "utf-8", errors="replace")
        except Exception as e:  # noqa: BLE001 — jebkura kļūda → atkārto, tad ziņo
            last = e
    raise RuntimeError(f"{url}: {last}")


def scrape_one(session: requests.Session, nr: str, bill_type: str) -> dict:
    row = {"document_nr": nr, "bill_type": bill_type, "titania_status": "",
           "stages": "[]", "continues": "", "error": ""}
    url = bill_document_url(nr)
    if url is None:
        row["error"] = f"neatpazīstams numurs {nr!r}"
        return row
    base = url.split("/webSasaiste")[0]
    slug = nr.replace("/", "_")
    try:
        raw, text = fetch(session, url)
        (HTML_DIR / f"{slug}_sasaiste.html").write_bytes(raw)
        meta = parse_sasaiste_row(text, nr)
        if meta is None:
            row["error"] = "webSasaiste: nav dvRow_LPView rindas ar šo numuru"
            return row
        row["titania_status"] = meta["status"]
        raw, text = fetch(session, f"{base}/0/{meta['unid']}?OpenDocument")
        (HTML_DIR / f"{slug}_doc.html").write_bytes(raw)
        stages = parse_stage_table(text)
        row["stages"] = json.dumps(stages, ensure_ascii=False)
        if m := CONTINUES_RE.search(text):
            row["continues"] = m[1]
        if not stages:
            row["error"] = "posmu tabula tukša vai nav atrasta"
    except Exception as e:  # noqa: BLE001
        row["error"] = str(e)[:300]
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--all", action="store_true", help="arī pabeigtie, ne tikai «procesā»")
    ap.add_argument("--workers", type=int, choices=(1, 2, 3), default=1, help="vienlaicīgi pieprasījumi")
    args = ap.parse_args(argv)

    db_path = Path(PRODUCTION_DB_PATH)
    if not db_path.is_absolute():
        db_path = ROOT / db_path
    db = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    bills = db.execute(
        "SELECT document_nr, bill_type FROM saeima_bills "
        "WHERE ? OR current_status = 'procesā' ORDER BY id DESC", (args.all,)).fetchall()
    db.close()
    if args.limit:
        bills = bills[: args.limit]
    HTML_DIR.mkdir(parents=True, exist_ok=True)

    local = threading.local()  # requests.Session nav drošs vairākiem pavedieniem

    def one(bill: tuple[str, str]) -> dict:
        if not hasattr(local, "session"):
            local.session = requests.Session()
            local.session.headers["User-Agent"] = "Mozilla/5.0 (compatible; bill-stage-reader)"
        return scrape_one(local.session, *bill)

    rows = []
    with ThreadPoolExecutor(args.workers) as pool:
        for i, row in enumerate(pool.map(one, bills), 1):
            rows.append(row)
            if row["error"]:
                print(f"[{i}/{len(bills)}] {row['document_nr']}: KĻŪDA {row['error']}", flush=True)
            elif i % 20 == 0:
                print(f"[{i}/{len(bills)}] …", flush=True)

    out = Path(args.out)
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    errors = sum(1 for r in rows if r["error"])
    print(f"pārbaudīti: {len(rows)}; kļūdas: {errors}; CSV: {out}")
    for st, n in Counter(r["titania_status"] or "(nav)" for r in rows).most_common():
        print(f"  {st}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
