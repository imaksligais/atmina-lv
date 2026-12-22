"""Forward 2026-12-18: #90 un #91 (Šuvajevs) publicēšana ar operatora «Ok, jā».

#90 papildina ar 17.12. balsojumu avotiem (Šuvajeva priekšlikumi Nr. 3 un Nr. 5), ko teksts piemin.
Rollback: data/rollback_contradictions_90_91_publish_2026-12-18.sql
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.db import get_db, store_contradiction_sources  # noqa: E402

SOURCES_90 = [
    {"url": "https://titania.saeima.lv/LIVS15/SaeimaLIVS2_DK.nsf/0/399CBBEBF5186680C2258ED1002D9398?OpenDocument",
     "text": "Par priekšlikumu Nr.3 (79/Lp15; parlamentāro sekretāru alga, iesniedza Šuvajevs), 2026-12-17 20:51: Noraidīts 19:43:16; Šuvajevs «Par»."},
    {"url": "https://titania.saeima.lv/LIVS15/SaeimaLIVS2_DK.nsf/0/59898726E14E4537C2258ED1002D93A2?OpenDocument",
     "text": "Par priekšlikumu Nr.5 (79/Lp15; ministru reprezentācijas izdevumi, iesniedza Šuvajevs), 2026-12-17 20:57: Noraidīts 19:2:45; Šuvajevs «Par»."},
]
db = get_db()
with db:
    have = {r[0] for r in db.execute("SELECT url FROM contradiction_sources WHERE contradiction_id = 90")}
    store_contradiction_sources(db, 90, [s for s in SOURCES_90 if s["url"] not in have])
    n = db.execute("UPDATE contradictions SET confirmed = 1 WHERE id IN (90, 91) AND confirmed = 0").rowcount
print("publicētas", n, "| #90 avoti", db.execute("SELECT COUNT(*) FROM contradiction_sources WHERE contradiction_id = 90").fetchone()[0],
      "| confirmed", db.execute("SELECT id, confirmed FROM contradictions WHERE id IN (90, 91)").fetchall())
