"""Operatora lēmums 2026-12-22 («vari darīt visu»): atsauc pretrunas #8 un #34, precizē pozīcijas #548280 stance.

Otrs lasītājs @devils-advocate: abas ATSAUKT. #34: 08.05., 11.05. un 12.05. (dok. 31429, 33450, 33418) viņš prasa vērtēt
vairāku iestāžu darbu. #8: 13.03. ieraksts (dok. 4399) ir par sankcijām, 929/Lm14 — par saraksta publicēšanu (kā #13).
#548280: «400 darbinieku» ir viņa apgalvojums; Ieslodzījuma vietu pārvalde to tajā pašā rakstā noliedz (dok. 69334).

Bez karoga: dry-run. `--apply`: raksta; pēc tam scripts/reembed_claims.py 548280.
Rollback: data/rollback_pretrunas_8_34_548280_2026-12-22.sql
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.db import get_db, withdraw_contradiction  # noqa: E402

NOTES = {
    34: "Pretruna atsaukta 2026-12-22. Šuvajevs 8. maijā teica, ka svarīgāk ir izanalizēt kļūdas, bet 11. maijā "
        "jautāja, kāpēc visu atbildību virza uz Aizsardzības ministriju un nerunā par VUGD. Abas reizes viņš "
        "aicināja vērtēt vairāku iestāžu darbu, tāpēc viņa nostāja nemainījās.",
    8: "Pretruna atsaukta 2026-12-22. Šuvajeva 13. marta ieraksts ir par sankciju mīkstināšanu, bet 26. martā Saeima "
       "balsoja par to, vai uzdot valdībai publicēt to uzņēmumu sarakstu, kuri tirgojas ar Krieviju un Baltkrieviju. "
       "Par sarakstu viņš ierakstā neko neteica, bet aprīlī balsoja par likumprojektu, kas šādu sarakstu ļauj "
       "publiskot.",
}
OLD = ("Kritizē valsti par Grīvas cietuma slēgšanu un 400 darbinieku pārcelšanas piedāvājumu uz Liepāju, nosaucot to "
       "par 'ņirgāšanos' un valsts bēgšanu no austrumu pierobežas.")
NEW = ("Kritizē valsti par Grīvas cietuma slēgšanu: viņš saka, ka 400 darbiniekiem piedāvā pārcelties uz Liepāju, un "
       "sauc to par «ņirgāšanos» un valsts bēgšanu no austrumu pierobežas.")
ADD = (" Precizēts 2026-12-22: 400 ir viņa nosaukts skaitlis; Ieslodzījuma vietu pārvalde tajā pašā rakstā noliedz, "
       "ka darbu zaudētu 400 cilvēku.")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    db = get_db()
    rows = {r[0]: r[1] for r in db.execute("SELECT id, confirmed FROM contradictions WHERE id IN (8, 34)")}
    st = db.execute("SELECT stance FROM claims WHERE id=548280").fetchone()[0]
    if rows != {8: 1, 34: 1} or st != OLD:
        sys.exit(f"STOP: gaidīts cits stāvoklis: {rows} / {st}")
    if "--apply" not in sys.argv:
        sys.exit("dry-run: 2 pretrunas → confirmed=-1, 1 stance")
    with db:
        for cid, note in NOTES.items():
            withdraw_contradiction(cid, note, db=db)
        n = db.execute("UPDATE claims SET stance=?, reasoning=reasoning||? WHERE id=548280 AND stance=?",
                       (NEW, ADD, OLD)).rowcount
    print(n, [tuple(r) for r in db.execute("SELECT id, confirmed, withdrawn_at FROM contradictions WHERE id IN (8,34)")])
