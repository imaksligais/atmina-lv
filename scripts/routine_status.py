"""Dienas rutīnas turpināšana. Noklusējums tikai lasa, neviena darbība nepublicē."""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.briefs import current_routine_day, publish_content_hash  # noqa: E402
from src.db import get_db, log_action  # noqa: E402
from src.routine import check_routine, print_routine  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--day", type=date.fromisoformat)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="Statuss aģentam, ieskaitot next_step")
    mode.add_argument("--review", choices=("PASS", "BLOCKED"), help="Reģistrēt korektūras iznākumu")
    mode.add_argument("--weekly", choices=("deep_check", "saeima_vote_audit", "weekly_checks"))
    parser.add_argument("--rounds", help="Obligāto labojumu skaits katrā kārtā, piem., 2,1,0")
    parser.add_argument("--sha256", help="Pārbaudītās versijas kontrolsumma no steps.quality.sha256")
    parser.add_argument("--tests-passed", type=int)
    parser.add_argument("--checked", type=int)
    parser.add_argument("--findings", type=int)
    args = parser.parse_args(argv)
    day = args.day.isoformat() if args.day else current_routine_day()
    if args.review:
        if not re.fullmatch(r"[0-9]+(?:,[0-9]+){0,4}", args.rounds or ""):
            parser.error("Norādi vienas līdz piecu kārtu rezultātus ar --rounds.")
        passed = args.review == "PASS"
        if passed and (int(args.rounds.split(",")[-1]) or (args.tests_passed or 0) <= 0):
            parser.error("PASS vajag tīru pēdējo kārtu un izturēto testu skaitu.")
        db = get_db()
        try:
            if not args.sha256 or args.sha256 != publish_content_hash(db, day):
                print("Pārskata nav vai mainījies tā saturs.", file=sys.stderr)
                return 1
        finally:
            db.close()
        log_action("routine_review", status="success" if passed else "blocked",
                   details={"day": day, "sha256": args.sha256, "rounds": args.rounds,
                            "tests_passed": args.tests_passed or 0})
        print(f"Korektūra reģistrēta · {day} · {args.review}")
        return 0
    if args.weekly:
        if args.day or not args.checked or args.checked < 1 or args.findings is None or args.findings < 0:
            parser.error("Šodienas darbam norādi --checked (>0) un --findings (≥0).")
        failed = args.weekly != "deep_check" and args.findings > 0
        log_action(args.weekly, status="failure" if failed else "success",
                   details={"checked": args.checked, "findings": args.findings})
        print(f"Reģistrēts · {args.weekly} · pārbaudīts {args.checked}, atradumi {args.findings}")
        return int(failed)
    if args.json:
        report = check_routine(day)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        report = print_routine(day)
    return {"done": 0, "blocked": 1, "waiting": 3}[report["state"]]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
