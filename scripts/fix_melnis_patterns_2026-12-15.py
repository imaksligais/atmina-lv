"""Raivis Melnis (pid 224): no `negative_patterns` ārā «klimat» un «enerģētik» — operatora «dari, kā ieteici» 2026-12-15.

Paterns veto VISU dokumentu. Abi ielikti pret Kasparu Melni (bijušais klimata un enerģētikas ministrs), bet
izmet arī katru rakstu, kur aizsardzības ministrs nosaukts blakus Klimata un enerģētikas ministrijai. Pret
vārdabrāli paliek «Kaspars», «Kaspars Melnis», «Kaspars_Melnis_» un sveša priekšvārda veto.
Mērījums pār visiem dokiem ar «Meln-»/«Meļņ-» (1533): jaunas sakritības tikai tur, kur ir «Raivis …», «R. Melnis»
vai viņa X rokturis. Web dokiem bez saites pievieno `mentioned`; citu politiķu lomas nemaina. Vēstneša aktus
(paraksts zem akta) un X nepievieno.

    .venv/Scripts/python.exe scripts/fix_melnis_patterns_2026-12-15.py           # dry-run + rollback
    .venv/Scripts/python.exe scripts/fix_melnis_patterns_2026-12-15.py --apply   # pēc rollback commita

Otrā kārta (operatora «jā» 2026-12-15): `--kaspars` noņem arī «Kaspars», kas izmeta katru rakstu ar jebkuru Kasparu
(piem., NBS komandieri Pudānu). Paliek «Kaspars Melnis» un «Kaspars_Melnis_».
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import matcher  # noqa: E402
from src.db import get_db, link_document_politicians  # noqa: E402

PID = 224
KASPARS = "--kaspars" in sys.argv
DROP = {"Kaspars"} if KASPARS else {"klimat", "enerģētik"}
FULL = re.compile(r"Raiv\w* Me(?:ln|ļņ)|\bR\. ?Me(?:ln|ļņ)|@RMelnis", re.I)
ROLLBACK = ROOT / f"data/rollback_melnis_patterns_{'kaspars_' if KASPARS else ''}2026-12-15.sql"


def matched(rows, pats=None) -> set[int]:
    """Doki, kuros matcher trāpa PID; `pats` aizstāj viņa paternus, DB nemainot."""
    load = matcher._load_politician_forms
    matcher._clear_politician_cache()
    forms = [(p, f, n, pats if p == PID and pats is not None else neg) for p, f, n, neg in load()]
    matcher._load_politician_forms = lambda *a, **k: forms
    try:
        return {r["id"] for r in rows if any(p == PID for p, _ in matcher.match_politicians(r["content"]))}
    finally:
        matcher._load_politician_forms = load


def main(apply: bool) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db(None)
    raw = db.execute("SELECT negative_patterns FROM tracked_politicians WHERE id=?", (PID,)).fetchone()[0]
    old = json.loads(raw)
    new = [p for p in old if p not in DROP]
    if len(old) - len(new) != len(DROP):
        sys.exit(f"STOP: paterni jau mainīti: {old}")
    rows = db.execute("SELECT id, platform, content FROM documents WHERE content LIKE '%Melni%' "
                      "OR content LIKE '%Meļņ%' OR content LIKE '%Melna %' OR content LIKE '%MELNIS%'").fetchall()
    before, after = matched(rows, old), matched(rows, new)
    gained = after - before
    text = {r["id"]: r for r in rows}
    bad = sorted(i for i in gained if not FULL.search(text[i]["content"]))
    linked = {r[0] for r in db.execute("SELECT document_id FROM document_politicians WHERE politician_id=?", (PID,))}
    links = sorted(i for i in gained - linked if text[i]["platform"] == "web")
    print(f"doki {len(rows)}; trāpa {len(before)} → {len(after)}, zaudēti {len(before - after)}; "
          f"jauni bez viņa pilnā vārda: {bad}; web saites pievienot: {len(links)}")
    if bad or before - after:
        sys.exit("STOP: paterna noņemšana maina ko citu, ne tikai viņa rakstus")
    if not ROLLBACK.exists():
        ids = ", ".join(map(str, links))
        sql_raw = raw.replace("'", "''")
        ROLLBACK.write_bytes(
            (f"-- Rollback: scripts/fix_melnis_patterns_2026-12-15.py (apply 2026-12-15).\n"
             f"-- Forward: pid {PID} negative_patterns bez {sorted(DROP)}; {len(links)} web dokiem pievienota `mentioned` saite.\n"
             "-- Režīms 'off': saites pievienojums ir pareizs, tāpēc atcelšana to neapspiež uz visiem laikiem.\n"
             f"BEGIN;\nUPDATE tracked_politicians SET negative_patterns = '{sql_raw}' WHERE id = {PID};\n"
             "UPDATE dp_suppression_mode SET mode='off';\n"
             f"DELETE FROM document_politicians WHERE politician_id = {PID} AND role = 'mentioned' AND document_id IN ({ids});\n"
             "UPDATE dp_suppression_mode SET mode='record';\nCOMMIT;\n").encode())
        print(f"rollback uzrakstīts: {ROLLBACK.relative_to(ROOT)}")
    if not apply:
        return
    if subprocess.run(["git", "ls-files", "--error-unmatch", str(ROLLBACK)], cwd=ROOT, capture_output=True).returncode \
            or subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(ROLLBACK)], cwd=ROOT).returncode:
        sys.exit("STOP: rollback nav commitēts")
    db.execute("UPDATE tracked_politicians SET negative_patterns=? WHERE id=?",
               (json.dumps(new, ensure_ascii=False), PID))
    skipped = sum(link_document_politicians(db, i, [(PID, "mentioned")], source="fix_melnis_2026-12-15") for i in links)
    n = sum(db.execute("SELECT COUNT(*) FROM document_politicians WHERE document_id=? AND politician_id=?",
                       (i, PID)).fetchone()[0] for i in links)
    if n + skipped != len(links):
        db.rollback()
        sys.exit(f"STOP: pievienotas {n}, izlaistas {skipped}, gaidītas {len(links)}")
    db.commit()
    print(f"piemērots: paterni {new}; saites {n}, apspiestas (izlaistas) {skipped}")


if __name__ == "__main__":
    main("--apply" in sys.argv)
