"""Likumu lapas `wiki/laws/*.md` pret spēkā esošo tekstu likumi.lv.

    .venv/Scripts/python.exe scripts/check_law_pages.py --fetch [slug …]   # nolasa (context.dev, 1 kredīts lapā)
    .venv/Scripts/python.exe scripts/check_law_pages.py [slug …]           # pārbauda nolasīto; exit 1, ja ir kļūda

Nolasītais tekts: `data/law_texts/<slug>.json` (nav gitā). Atslēga `CONTEXT_DEV_API_KEY` tikai no vides.
likumi.lv robots.txt aizliedz `/redakcijas-datums/`, tāpēc lasa tikai spēkā esošo redakciju.
Kad likumam ir jauna redakcija, pārbaude pati parāda, kuri citāti tajā vairs nav.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.saeima.law_pages import HEADER_RE, check_page, parse_law_html  # noqa: E402

LAWS = ROOT / "wiki" / "laws"
TEXTS = ROOT / "data" / "law_texts"
API = "https://api.context.dev/v1/web/scrape"


def fetch(slug: str) -> str:
    import requests
    m = HEADER_RE["url"].search((LAWS / f"{slug}.md").read_text(encoding="utf-8"))
    if not m:
        return f"{slug}: KĻŪDA — lapā nav likumi.lv adreses"
    body = {"url": m[1], "formats": {"html": True}, "maxAgeMs": 0,
            "timeoutOpts": {"milliseconds": 120000, "behavior": "fail"}}
    for attempt in range(3):
        r = requests.post(API, json=body, timeout=150,
                          headers={"Authorization": "Bearer " + os.environ["CONTEXT_DEV_API_KEY"]})
        if r.status_code not in (408, 429, 500, 502, 503) or attempt == 2:
            break
        time.sleep(4 + 3 * attempt)
    if r.status_code != 200:
        return f"{slug}: KĻŪDA — HTTP {r.status_code}"
    page = json.loads(r.content.decode("utf-8"))["html"]
    if not page.get("success"):
        return f"{slug}: KĻŪDA — {page.get('error_code')}"
    law = parse_law_html(page["data"]) | {"fetched_at": datetime.now().isoformat(timespec="seconds")}
    TEXTS.mkdir(parents=True, exist_ok=True)
    (TEXTS / f"{slug}.json").write_text(json.dumps(law, ensure_ascii=False, indent=0), encoding="utf-8")
    return f"{slug}: nolasīts, {len(law['articles'])} enkuri, redakcija no {law['redakcija_no']}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args()
    slugs = a.slugs or sorted(p.stem for p in LAWS.glob("*.md") if p.stem != "likumi")
    if a.fetch:
        with ThreadPoolExecutor(2) as ex:  # context.dev plāns: 2 pieprasījumi reizē
            results = list(ex.map(fetch, slugs))
        print("\n".join(results))
        return int(any("KĻŪDA" in r for r in results))
    total: dict[str, int] = {}
    bad = 0
    for slug in slugs:
        path = TEXTS / f"{slug}.json"
        if not path.exists():
            print(f"{slug}: KĻŪDA — likuma teksts nav nolasīts (--fetch)")
            bad += 1
            continue
        errors, n = check_page((LAWS / f"{slug}.md").read_text(encoding="utf-8"),
                               json.loads(path.read_text(encoding="utf-8")))
        for k, v in n.items():
            total[k] = total.get(k, 0) + v
        bad += bool(errors)
        for e in errors:
            print(f"{slug}: {e}")
    print(f"pārbaudītas {len(slugs)} lapas, ar kļūdām {bad}; " + ", ".join(f"{k} {v}" for k, v in total.items()))
    return int(bad > 0)


if __name__ == "__main__":
    raise SystemExit(main())
