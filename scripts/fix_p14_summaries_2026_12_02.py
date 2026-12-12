"""Ģenerē data/fix_p14_summaries_2026-12-02.sql + data/rollback_p14_summaries_2026-12-02.sql.

67 `/P14` balsojumiem (deputātu pieprasījumi) `saeima_votes.summary` sauca pieprasījumu par
«lēmumprojektu»/«iniciatīvu»/«priekšlikumu»/«paziņojumu», 22 no tiem apgrieza virzienu
(Par balsotājs izskatījās atbalstām kritizēto politiku). Jaunie teksti ņemti no pieprasījumu
pirmavotiem (titania `saeimalivs_lmp.nsf`, skenēti PDF), pārbaudīti pret DB skaitļiem.
Pierādījumi un verdikti: wiki/CHANGELOG.md 2026-12-02 (3).

Ievade: TSV `vote_id, nr, verdikts, new_summary` (pirmais arguments). DB atver tikai lasīšanai;
izmainīto stanču skaitu ieraksta SQL sargos. Stance = «<prefikss>: » + stance_summary_case(summary).

    .venv/Scripts/python.exe scripts/fix_p14_summaries_2026_12_02.py <new_summaries.tsv> [tag]

`tag` (noklusējums `p14_summaries_2026-12-02`) nosaka izvades failu vārdu; 2. kārta (13 teksti pēc
pārbaudes pret pirmavotu) = `p14_summaries_2026-12-02b`. Rinda, kuras teksts DB jau ir jaunais, aptur skriptu.
"""
import csv
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from src.db import PRODUCTION_DB_PATH  # noqa: E402
from src.saeima.votes import stance_summary_case  # noqa: E402

HEAD = """-- {kind} 2026-12-02, kārta `{tag}` (ievade `data/{src}`; piemērošanas datums — CHANGELOG).
-- Forward: saeima_votes.summary {n} `/P14` balsojumiem (deputātu pieprasījumi) un no tā atvasinātās
--   saeima_vote claims.stance ({total} rindas). 1. kārta: 24 vecie teksti apgrieza virzienu, pārējie sauca
--   pieprasījumu par «lēmumprojektu»/«iniciatīvu»/«priekšlikumu»/«paziņojumu». 2. kārta (`…b`): 13 teksti
--   precizēti pēc pārbaudes pret pirmavotu (atribūcija, fakti, valoda). «Par» = atbalsta pieprasījumu.
--   Pierādījumi: wiki/CHANGELOG.md 2026-12-02 (3).
--   Ģenerators: scripts/fix_p14_summaries_2026_12_02.py. Prefiksi, topic, result nemainās;
--   saeima_vote rindām vektoru nav (re-embed nevajag).
-- Sargi: katrs UPDATE prasa veco tekstu; _sargs CHECK krīt, ja izmainīto rindu skaits nav gaidītais.
-- Izpildi ar sqlite3 executescript(); kļūdas gadījumā aizver savienojumu bez COMMIT.
BEGIN TRANSACTION;
CREATE TEMP TABLE _sargs(ok INTEGER CHECK(ok=1));

"""


def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def block(vid: int, frm: str, to: str, cnt: int) -> str:
    a, b = stance_summary_case(frm), stance_summary_case(to)
    return (f"UPDATE claims SET stance=replace(stance, {q(a)},\n  {q(b)})\n"
            f" WHERE claim_type='saeima_vote' AND source_url=(SELECT url FROM saeima_votes WHERE id={vid}) "
            f"AND instr(stance, {q(a)})>0;\n"
            f"INSERT INTO _sargs SELECT changes()={cnt};\n"
            f"UPDATE saeima_votes SET summary={q(to)}\n WHERE id={vid} AND summary={q(frm)};\n"
            f"INSERT INTO _sargs SELECT changes()=1;\n")


def main() -> None:
    rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8"), delimiter="\t"))
    c = sqlite3.connect(f"file:{PRODUCTION_DB_PATH}?mode=ro", uri=True)
    fwd, rb, total = [], [], 0
    for r in rows:
        vid, new = int(r["vote_id"]), r["new_summary"]
        old, url, nr, d, t = c.execute(
            "SELECT summary, url, document_nr, vote_date, vote_time FROM saeima_votes WHERE id=?", (vid,)).fetchone()
        assert nr == r["nr"], (vid, nr, r["nr"])
        assert old != new, f"{nr}: DB jau satur jauno tekstu — atkārtota ģenerēšana pārrakstītu SQL ar tukšu labojumu"
        allc = c.execute("SELECT COUNT(*) FROM claims WHERE claim_type='saeima_vote' AND source_url=?", (url,)).fetchone()[0]
        cnt = c.execute("SELECT COUNT(*) FROM claims WHERE claim_type='saeima_vote' AND source_url=? "
                        "AND instr(stance, ?)>0", (url, stance_summary_case(old))).fetchone()[0]
        assert cnt == allc and cnt > 0, (vid, cnt, allc)
        total += cnt
        fwd.append(f"-- #{vid} {nr} ({d} {t}) {r['verdikts']}: {cnt} stances\n{block(vid, old, new, cnt)}\n")
        rb.append(f"-- #{vid} {nr}: {cnt} stances atpakaļ\n{block(vid, new, old, cnt)}\n")
    tag = sys.argv[2] if len(sys.argv) > 2 else "p14_summaries_2026-12-02"
    tail = "DROP TABLE _sargs;\nCOMMIT;\n"
    for kind, parts, name in (("Labojums", fwd, "fix"), ("ROLLBACK", rb, "rollback")):
        (REPO / f"data/{name}_{tag}.sql").write_text(
            HEAD.format(kind=kind, n=len(rows), total=total, tag=tag, src=Path(sys.argv[1]).name)
            + "".join(parts) + tail, encoding="utf-8")
    print(f"balsojumi {len(rows)}, stances {total}")


if __name__ == "__main__":
    main()
