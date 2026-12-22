"""Operatora lēmums 2026-12-22 (1.–2. punkts): #13 atsaukta, #34 smagums `direct_contradiction` → `minor_shift`.

Abas puses izlasītas avotos, otrs lasītājs @devils-advocate. #13: 31.03. ieraksts (dok. 4483) ir par kara
noziegumiem, 26.03. balsojums (929/Lm14) — par tirgotāju saraksta publicēšanu; viņas vārdu par sarakstu nav.
#34: 08.05. un 11.05. teiktais var būt patiess vienlaikus, un iekšlietu pusi viņš nosauca jau 08.05.

    .venv/Scripts/python.exe scripts/_fix_pretrunas_13_34_2026_12_22.py            # dry-run
    .venv/Scripts/python.exe scripts/_fix_pretrunas_13_34_2026_12_22.py --apply

Rollback: data/rollback_pretrunas_13_34_2026-12-22.sql
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.db import get_db, withdraw_contradiction  # noqa: E402

NOTE_13 = (
    "Pretruna atsaukta 2026-12-22. Mieriņas 31. marta ieraksts ir par Krievijas kara noziegumiem un Bučas samitu, "
    "bet Saeimas balsojums 26. martā bija par to, vai publicēt to uzņēmumu sarakstu, kuri tirgojas ar Krieviju un "
    "Baltkrieviju. Par saraksta publicēšanu viņa ierakstā neko neteica, tāpēc atturēšanās balsojumā nav pretrunā "
    "ar viņas vārdiem."
)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db()
    rows = {r[0]: tuple(r) for r in db.execute(
        "SELECT id, severity, confirmed FROM contradictions WHERE id IN (13, 34)")}
    if rows != {13: (13, "minor_shift", 1), 34: (34, "direct_contradiction", 1)}:
        sys.exit(f"STOP: gaidīts cits stāvoklis: {rows}")
    if "--apply" not in sys.argv:
        sys.exit("dry-run: #13 → confirmed=-1, #34 → minor_shift")
    with db:
        withdraw_contradiction(13, NOTE_13, db=db)
        db.execute("UPDATE contradictions SET severity='minor_shift' WHERE id=34")
    print([tuple(r) for r in db.execute(
        "SELECT id, severity, confirmed, withdrawn_at FROM contradictions WHERE id IN (13, 34)")])
