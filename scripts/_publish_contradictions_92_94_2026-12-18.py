"""Forward 2026-12-18 (rutīna): #92 (Vītols) un #94 (Tavars) publicēšana ar operatora izvēli; #93 paliek confirmed=0.

Pievieno balsojumu avotus, ko teksti piemin. Rollback: data/rollback_contradictions_92_94_publish_2026-12-18.sql
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.db import get_db, store_contradiction_sources  # noqa: E402

B = "https://titania.saeima.lv/LIVS14/SaeimaLIVS2_DK.nsf/0/"
SOURCES = {
    92: [{"url": B + "6A34DADB238C1020C2258E7C00459DA6?OpenDocument",
          "text": "Grozījumi Naftas produktu cenu pieauguma ierobežošanas likumā (1557/Lp14), 2. lasījums, steidzams, 2026-09-24 11:32: 85:0:0, likums pieņemts."}],
    94: [{"url": B + "55A6457614827CA3C2258904003BE6A9?OpenDocument",
          "text": "Grozījumi Ministru kabineta iekārtas likumā (11/Lp14), nodošana komisijām, 2022-11-24 09:25: Pieņemts 62:35:0; Tavars «Par»."},
         {"url": B + "EAE181D30D833C33C225890B00288AAD?OpenDocument",
          "text": "Par likumprojekta atzīšanu par steidzamu (11/Lp14), 2022-11-24 16:21: Pieņemts 53:43:0; Tavars «Par»."},
         {"url": B + "0D5CE94E4CC7B7D8C225890B00288AAA?OpenDocument",
          "text": "Grozījumi Ministru kabineta iekārtas likumā (11/Lp14), 1. lasījums, 2022-11-24 17:38: Pieņemts 53:41:0; Tavars «Par»."},
         {"url": B + "92C13CDDCBC11021C2258C9A000AFD45?OpenDocument",
          "text": "Grozījumi Ministru kabineta iekārtas likumā (949/Lp14), nodošana komisijām, 2025-05-29 09:14: Noraidīts 33:46:0; Tavars «Par»."}],
}
db = get_db()
with db:
    for cid, src in SOURCES.items():
        have = {r[0] for r in db.execute("SELECT url FROM contradiction_sources WHERE contradiction_id = ?", (cid,))}
        store_contradiction_sources(db, cid, [s for s in src if s["url"] not in have])
    n = db.execute("UPDATE contradictions SET confirmed = 1 WHERE id IN (92, 94) AND confirmed = 0").rowcount
print("publicētas", n, "| avoti",
      [tuple(r) for r in db.execute("SELECT contradiction_id, COUNT(*) FROM contradiction_sources WHERE contradiction_id IN (92, 94) GROUP BY 1")],
      "| confirmed", [tuple(r) for r in db.execute("SELECT id, confirmed FROM contradictions WHERE id IN (92, 93, 94)")])
