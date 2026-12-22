"""3.–26.11.2026. sēdes: 29 balsojumu kopsavilkumi vienkāršā valodā (operators 2026-12-21)
un 19/Lp15 trīs decembra balsojumi (8692, 8693, 8870): aviokompānijas soda par degvielas
neuzpildīšanu ES lidostās, ne par ilgtspējīgās degvielas prasībām.

Teksti: data/vote_summaries_plain_2026-12-21.json ({vote_id: {old, new}}). Noteikums:
.claude/agents/saeima-tracker.md 3.B 5. punkts. Tas pats teksts ir `saeima_vote` stancēs
(«Atbalsta: …»), tāpēc abus maina kopā; `topic` un `source_url` neaiztiek, vektoru šīm
rindām nav. Stance = prefikss + stance_summary_case(summary) KATRAI rindai (pārbaudīts
pirms rakstīšanas), tāpēc rollback ir viens UPDATE uz (balsojums, prefikss).
Rollback: data/rollback_vote_summaries_plain_2026-12-21.sql

Bez karoga — dry-run; --write-rollback | --apply
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from src.db import get_db  # noqa: E402
from src.saeima.summaries import summary_readability_problems  # noqa: E402
from src.saeima.votes import stance_summary_case  # noqa: E402

DATES = ("2026-11-03", "2026-11-17", "2026-11-20", "2026-11-26", "2026-12-03", "2026-12-17")
PREFIXES = ("Atbalsta", "Iebilst pret", "Atturējās balsojumā par", "Nebalsoja par")
TEXTS = ROOT / "data/vote_summaries_plain_2026-12-21.json"
ROLLBACK = ROOT / "data/rollback_vote_summaries_plain_2026-12-21.sql"


def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def main() -> int:
    plan = {int(k): v for k, v in json.loads(TEXTS.read_text(encoding="utf-8")).items()}
    db = get_db()
    rows = []  # (vote_id, url, old, new, {prefikss: skaits})
    for vid, t in sorted(plan.items()):
        date, summary, url = db.execute(
            "SELECT vote_date, summary, url FROM saeima_votes WHERE id=?", (vid,)).fetchone()
        assert date in DATES, vid
        assert summary == t["old"], (vid, "summary vairs nav vecais — jau labots?")
        assert not summary_readability_problems(t["new"]), vid
        stances = [r[0] for r in db.execute(
            "SELECT stance FROM claims WHERE claim_type='saeima_vote' AND source_url=?", (url,))]
        counts = {p: stances.count(f"{p}: {stance_summary_case(t['old'])}") for p in PREFIXES}
        assert sum(counts.values()) == len(stances) > 0, (vid, "stance nav prefikss + summary")
        rows.append((vid, url, t["old"], t["new"], {p: n for p, n in counts.items() if n}))
    planned = sum(sum(c.values()) for *_, c in rows)
    print(f"plāns: {len(rows)} balsojumi, {planned} claims")

    if "--write-rollback" in sys.argv:
        out = [f"-- Rollback: scripts/{Path(__file__).name} (apply 2026-12-21): {len(rows)} saeima_votes.summary"
               f" + {planned} saeima_vote claims.stance", "BEGIN;"]
        for vid, url, old, new, counts in rows:
            out.append(f"UPDATE saeima_votes SET summary={q(old)} WHERE id={vid};")
            out += [f"UPDATE claims SET stance={q(p + ': ' + stance_summary_case(old))} WHERE claim_type='saeima_vote'"
                    f" AND source_url={q(url)} AND stance={q(p + ': ' + stance_summary_case(new))};" for p in counts]
        out.append("COMMIT;")
        ROLLBACK.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
        print("rakstīts", ROLLBACK.name)
    elif "--apply" in sys.argv:
        assert ROLLBACK.exists(), "vispirms --write-rollback un commit"
        changed = [0, 0]
        for vid, url, old, new, counts in rows:
            changed[0] += db.execute("UPDATE saeima_votes SET summary=? WHERE id=?", (new, vid)).rowcount
            for p in counts:
                changed[1] += db.execute(
                    "UPDATE claims SET stance=? WHERE claim_type='saeima_vote' AND source_url=? AND stance=?",
                    (f"{p}: {stance_summary_case(new)}", url, f"{p}: {stance_summary_case(old)}")).rowcount
        if changed != [len(rows), planned]:
            db.rollback()
            print("STOP — mainīts", changed, "≠ plāns; atcelts")
            return 1
        db.commit()
        print(f"labots: {changed[0]} balsojumi, {changed[1]} claims")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
