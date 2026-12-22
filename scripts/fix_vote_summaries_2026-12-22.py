"""14. Saeimas balsojumu kopsavilkumi ar faktu kļūdu vai aprautu tekstu (operators 2026-12-22, 12. punkts).

Kandidāti: `data/saeima_topic_gold/BATCH_LOG.md` «Nepareizi `summary`» rindas; katrs salīdzināts ar titania
avotu, verdikti un pierādījumi — `docs/audits/2026-12-22-kopsavilkumi/`. T20 klase (cita lasījuma iznākums pie
priekšlikuma vai steidzamības balsojuma) NAV defekts un nav aiztikta.
Teksti: data/vote_summaries_2026-12-22.json ({vote_id: {old, new}}). Tas pats teksts ir `saeima_vote` stancēs,
tāpēc abus maina kopā; `topic` un `source_url` neaiztiek, vektoru šīm rindām nav.
Vecākām rindām stance ne vienmēr ir prefikss + pašreizējais summary, tāpēc rollback glabā katru stanci pēc id.

Bez karoga — dry-run; --write-rollback | --apply
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from src.db import get_db  # noqa: E402
from src.saeima.summaries import summary_readability_problems  # noqa: E402
from src.saeima.votes import stance_summary_case  # noqa: E402

PREFIXES = ("Atbalsta", "Iebilst pret", "Atturējās balsojumā par", "Nebalsoja par")
TEXTS = ROOT / "data/vote_summaries_2026-12-22.json"
ROLLBACK = ROOT / "data/rollback_vote_summaries_2026-12-22.sql"


def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def main() -> int:
    plan = {int(k): v for k, v in json.loads(TEXTS.read_text(encoding="utf-8")).items()}
    db = get_db()
    votes, stances = [], []  # (vote_id, old, new); (claim_id, old, new)
    for vid, t in sorted(plan.items()):
        summary, url = db.execute("SELECT summary, url FROM saeima_votes WHERE id=?", (vid,)).fetchone()
        assert summary == t["old"], (vid, "summary vairs nav vecais")
        assert not summary_readability_problems(t["new"]), (vid, summary_readability_problems(t["new"]))
        rows = db.execute("SELECT id, stance FROM claims WHERE claim_type='saeima_vote' AND source_url=?", (url,)).fetchall()
        assert rows, (vid, "nav pozīciju")
        for cid, stance in rows:
            prefix = next((p for p in PREFIXES if stance.startswith(p + ": ")), None)
            assert prefix, (vid, cid, "stance bez zināma prefiksa", stance[:80])
            stances.append((cid, stance, f"{prefix}: {stance_summary_case(t['new'])}"))
        votes.append((vid, t["old"], t["new"]))
    print(f"plāns: {len(votes)} balsojumi, {len(stances)} claims")

    if "--write-rollback" in sys.argv:
        out = [f"-- Rollback: scripts/{Path(__file__).name} (apply 2026-12-22): {len(votes)} saeima_votes.summary"
               f" + {len(stances)} saeima_vote claims.stance", "BEGIN;"]
        out += [f"UPDATE saeima_votes SET summary={q(old)} WHERE id={vid};" for vid, old, _ in votes]
        by_text: dict[str, list[int]] = {}
        for cid, old, _ in stances:
            by_text.setdefault(old, []).append(cid)
        out += [f"UPDATE claims SET stance={q(old)} WHERE id IN ({','.join(map(str, ids))});" for old, ids in by_text.items()]
        ROLLBACK.write_text("\n".join([*out, "COMMIT;"]) + "\n", encoding="utf-8", newline="\n")
        print("rakstīts", ROLLBACK.name)
    elif "--apply" in sys.argv:
        rel = ROLLBACK.relative_to(ROOT).as_posix()
        if not subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT, capture_output=True,
                              text=True).stdout.strip():
            sys.exit(f"STOP: {rel} nav commitā")
        with db:
            n = sum(db.execute("UPDATE saeima_votes SET summary=? WHERE id=? AND summary=?", (new, vid, old)).rowcount
                    for vid, old, new in votes)
            m = sum(db.execute("UPDATE claims SET stance=? WHERE id=? AND stance=?", (new, cid, old)).rowcount
                    for cid, old, new in stances)
            if (n, m) != (len(votes), len(stances)):
                raise SystemExit(f"STOP — mainīts {n}, {m} ≠ plāns; atcelts")
        print(f"labots: {n} balsojumi, {m} claims")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
