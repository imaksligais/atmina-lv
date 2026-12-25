"""Balsojumu īsais saraksts — ko `@contradiction-hunter` lasa PIRMO retorikai pret balsojumu.

Katrai deputāta pozīcijai izdrukā tuvākos likumprojektus, par kuriem viņš ir balsojis,
ar paša balsīm visā ķēdē. Tā ir LASĪŠANAS SECĪBA ar izmērītu pilnīgumu (10 no 13
publicēto balsojumu pretrunu ir top-10, 12 no 13 top-40 —
`docs/audits/2026-11-13-pretrunu-faktu-parbaude/eval_vote_candidates.py`), ne verdikts.
Tukšs saraksts neko nepierāda; strukturālā pārbaude (T9) paliek obligāta. Tikai lasa DB.

Usage:
  .venv/Scripts/python.exe scripts/vote_candidates.py 105                    # šīs rutīnas dienas pozīcijas
  .venv/Scripts/python.exe scripts/vote_candidates.py 105 --claims 527657 --top 20
  .venv/Scripts/python.exe scripts/vote_candidates.py 105 --day 2026-11-12
  .venv/Scripts/python.exe scripts/vote_candidates.py 105 --votes-day 2026-11-18   # sēdes diena: balsojumi pret visām pozīcijām
  .venv/Scripts/python.exe scripts/vote_candidates.py --hunt                 # rutīnas 3. solis: visi dienas balsotāji uzreiz
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.briefs import current_routine_day, routine_day_window  # noqa: E402
from src.db import get_db  # noqa: E402
from src.render._common.enrich import vote_fact_line  # noqa: E402
from src.vote_candidates import DEFAULT_TOP, positions_for_votes, shortlist  # noqa: E402


def _day_positions(db, pid: int, day: str) -> list[int]:
    start, end = routine_day_window(day)
    return [r[0] for r in db.execute(
        """SELECT id FROM claims WHERE opponent_id = ? AND claim_type = 'position'
           AND (speaker_id IS NULL OR speaker_id = opponent_id) AND created_at >= ? AND created_at < ? ORDER BY id""",
        (pid, start, end),
    )]


def format_shortlist(name: str, result: dict) -> str:
    st = result["stats"]
    lines = [f"Balsojumu īsais saraksts: {name} — pozīcijas {st['positions_in']}, bez vektora izlaistas {st['no_vector']}, "
             f"likumprojekti ar paša nodotu balsi {st['bills_voted']}, rāda top {st['top']}"]
    if not st["bills_voted"]:
        lines.append("  Šim politiķim nav nodotu balsu — retorikai pret balsojumu nav ko salīdzināt.")
    for p in result["positions"]:
        lines.append(f"\nPOZĪCIJA {p['claim_id']} ({(p['stated_at'] or '')[:10]}, {p['topic']}): {p['stance']}")
        if p.get("named_without_ballot"):
            lines.append(f"  Pozīcijā nosaukts, bet paša nodotas balss nav: {', '.join(p['named_without_ballot'])}")
        def bill(i: int, b: dict, mark: str) -> None:
            own = Counter(v["vote"] for v in b["ballots"])
            dates = sorted({v["vote_date"] for v in b["ballots"]})
            span = dates[0] if len(dates) == 1 else f"{dates[0]}…{dates[-1]}"
            mixed = (" JAUKTA ĶĒDE (T14)" if len(own) > 1 else "") + mark
            lines.append(f"  {i}. {b['key']} [{b['score']}] {span}, {b['topic']} | paša balsis: "
                         + ", ".join(f"{k}×{n}" for k, n in own.items()) + mixed)
            lines.append(f"     {b['text'][:260]}")
            lines.append(f"     balsojumi: {', '.join(str(v['id']) for v in b['ballots'][:12])}"
                         + (" …" if len(b["ballots"]) > 12 else ""))

        for i, b in enumerate(p["bills"], 1):
            bill(i, b, (" | NOSAUKTS POZĪCIJĀ" if b.get("named") else "")
                 + (" | TIKAI PROCEDŪRA (T14) — nav balss par likumprojektu pēc būtības" if b.get("procedural_only") else ""))
        if p["procedural_bills"]:
            lines.append("  --- TIKAI PROCEDŪRA (T14): deputāts balsoja tikai par nodošanu vai darba kārtību; viena pati nav pretrunas pamats ---")
        for i, b in enumerate(p["procedural_bills"], 1):
            bill(i, b, f" | {b['procedural']}")
    return "\n".join(lines)


def format_votes_day(name: str, day: str, result: dict) -> str:
    st = result["stats"]
    lines = [f"Dienas balsojumi pret pozīcijām: {name}, {day} — likumprojekti ar paša saturisku balsi {st['bills_today']}, "
             f"tikai procedūra {st['procedural_today']}, pozīcijas ar vektoru un datumu {st['positions']}, rāda top {st['top']}"]

    def block(b: dict, mark: str = "") -> None:
        own = Counter(v["vote"] for v in b["ballots"])
        mixed = " JAUKTA ĶĒDE (T14)" if len(own) > 1 else ""
        lines.append(f"\nLIKUMPROJEKTS {b['key']} ({b['topic']}){mark} | paša balsis visā ķēdē: "
                     + ", ".join(f"{k}×{n}" for k, n in own.items()) + mixed)
        lines.append(f"   {b['text'][:260]}")
        # Tās dienas balsojumi vārdos, kurus drīkst citēt (kas izlemts, iznākums, skaitļi) + paša balss.
        for v in b["ballots"]:
            if v["vote_date"] == day:
                lines.append(f"   FAKTS: {vote_fact_line(v)} | paša balss: {v['vote']}")
        for i, p in enumerate(b["positions"], 1):
            lines.append(f"  {i}. pozīcija {p['claim_id']} [{p['score']}] {(p['stated_at'] or '')[:10]}, {p['topic']}: {(p['stance'] or '')[:200]}")

    for b in result["bills"]:
        block(b)
    if result["procedural_bills"]:
        lines.append("\n=== TIKAI PROCEDŪRA (T14) — par šiem likumprojektiem deputāts tajā dienā balsoja tikai procedūras jautājumā. "
                     "Tā NAV balss par likumprojektu pēc būtības un viena pati nav pretrunas pamats; "
                     "rādīts, lai blakus būtu redzams, ko deputāts par likumprojektu ir teicis. ===")
    for b in result["procedural_bills"]:
        block(b, f" | {b['procedural']} — iznākums: {b['outcome']}")
    return "\n".join(lines)


HUNT_GROUP_SIZE = 5


def prepare_hunt(db, day: str, out_dir: Path, top: int = DEFAULT_TOP, new_only: bool = False) -> list[str]:
    """Rutīnas 3. soļa sagatave: katram `hunt_scope()` balsotājam īsais saraksts failā un dalījums grupās.

    Agrāk orķestrators katru dienu ar roku rakstīja ciklu pār balsotājiem un atsevišķi `--votes-day`
    izsaukumus; 04.12.2026. `--votes-day` tā palika nepalaists 39 pāriem.
    `new_only` (vakara kārta): bez pozīcijām, ko dienas agrāka `contradiction_hunt` pēda jau nosauc;
    balsotājs, kura neviena pēda nenosauc, paliek ar visām dienas pozīcijām.
    """
    from src.routine import _hunt_rows_for, hunt_scope
    scope = hunt_scope(db, day)
    out_dir.mkdir(parents=True, exist_ok=True)
    voters, votes_days, claim_ids = scope["voter_ids"], scope["votes_days"], scope["claim_ids"]
    if new_only:
        rows = _hunt_rows_for(db, day)
        traced = {c for r in rows for c in r.get("claim_ids") or []}
        hunted = {p for r in rows for p in r.get("politician_ids") or []}
        left_out = {c for p in voters if p not in hunted for c in _day_positions(db, p, day)}
        claim_ids = [c for c in claim_ids if c not in traced or c in left_out]
        voters = [p for p in voters if p not in hunted or set(_day_positions(db, p, day)) & set(claim_ids)]
    names = dict(db.execute("SELECT id, name FROM tracked_politicians").fetchall())
    day_files = 0
    lines = []
    for start in range(0, len(voters), HUNT_GROUP_SIZE):
        lines.append(f"G{start // HUNT_GROUP_SIZE + 1}")
        for pid in voters[start:start + HUNT_GROUP_SIZE]:
            ids = [c for c in _day_positions(db, pid, day) if c in claim_ids]
            files = [out_dir / f"votes-{pid}.txt"]
            files[0].write_text(format_shortlist(names[pid], shortlist(db, pid, ids, top=top)) + "\n", encoding="utf-8")
            for vday in votes_days.get(pid, []):
                f = out_dir / f"votesday-{pid}-{vday}.txt"
                f.write_text(format_votes_day(names[pid], vday, positions_for_votes(db, pid, vday, top=top)) + "\n",
                             encoding="utf-8")
                files.append(f)
                day_files += 1
            lines.append(f"  {pid} {names[pid]} | pozīcijas {', '.join(map(str, ids)) or '—'} | "
                         + " ".join(f.as_posix() for f in files))
    groups = -(-len(voters) // HUNT_GROUP_SIZE)
    return [f"Medību sagatave {day}: pozīcijas {len(claim_ids)} no {len(scope['claim_ids'])}, "
            f"balsotāji {len(voters)}, grupas {groups}; sēžu dienu saraksti {day_files}",
            *lines,
            f"claim_ids={claim_ids}", f"politician_ids={voters}",
            f"groups={[f'G{i + 1}' for i in range(groups)]}"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("politician", type=int, nargs="?", help="tracked_politicians.id")
    ap.add_argument("--hunt", action="store_true", help="visi rutīnas dienas balsotāji: faili + dalījums grupās pa 5")
    ap.add_argument("--new-only", action="store_true",
                    help="--hunt vakara kārtai: tikai pozīcijas bez šīs dienas pēdas; mape .scratch/hunt-<diena>-vakars")
    ap.add_argument("--out", type=Path, help="--hunt mape (noklusējums: .scratch/hunt-<diena>)")
    ap.add_argument("--claims", type=int, nargs="+", help="pozīciju id (noklusējums: rutīnas dienas pozīcijas)")
    ap.add_argument("--day", help="rutīnas diena YYYY-MM-DD (noklusējums: šodienas)")
    ap.add_argument("--votes-day", help="sēdes diena YYYY-MM-DD: tās dienas balsojumi pret visām deputāta pozīcijām")
    ap.add_argument("--top", type=int, default=DEFAULT_TOP)
    args = ap.parse_args(argv)
    if args.hunt == (args.politician is not None):
        ap.error("dod vai nu politiķa id, vai --hunt")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    db = get_db()
    try:
        if args.hunt:
            day = args.day or current_routine_day()
            out = args.out or Path(f".scratch/hunt-{day}{'-vakars' if args.new_only else ''}")
            print("\n".join(prepare_hunt(db, day, out, top=args.top, new_only=args.new_only)))
            return 0
        row = db.execute("SELECT name FROM tracked_politicians WHERE id = ?", (args.politician,)).fetchone()
        if row is None:
            print(f"KĻŪDA: politiķa {args.politician} nav")
            return 1
        if args.votes_day:
            print(format_votes_day(row["name"], args.votes_day, positions_for_votes(db, args.politician, args.votes_day, top=args.top)))
            return 0
        ids = args.claims or _day_positions(db, args.politician, args.day or current_routine_day())
        print(format_shortlist(row["name"], shortlist(db, args.politician, ids, top=args.top)))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
