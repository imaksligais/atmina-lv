#!/usr/bin/env python
"""Pilnā testu kopa divās daļās reizē; sauc `scripts/check.sh`.

1. daļa — faili, kas piemin Playwright: viens process, tests pēc testa (šajā
   datorā drīkst strādāt tikai viens pārlūka darbs reizē).
2. daļa — viss pārējais: pytest-xdist ar 2 darbiniekiem.
Kopā 3 testu procesi; vairāk — «os error 1455» (Windows atmiņas robeža).
Mērīts 2026-12-22: abas daļas 7–8 min, secīgi 20–25 min.

Pirms tam nolasa visu kopu (`--collect-only`) un beigās salīdzina pa testiem:
krīt, ja krīt kāda daļa VAI ja kāds tests nav izpildīts nevienā daļā / ir abās.

Vide: CHECK_PYTEST_WORKERS — 2. daļas darbinieki (noklusējums un griesti 2;
0 = visa kopa vienā procesā secīgi). CHECK_PYTEST_MARKERS — noklusējums "not slow".
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

MAX_WORKERS = 2
_PROGRESS = re.compile(r"^[.sxXFE]+\s*(\[\s*\d+%\])?$")


def _say(text: str) -> None:
    print(text, flush=True)


def _workers() -> int:
    raw = os.environ.get("CHECK_PYTEST_WORKERS", "").strip()
    if raw.isdigit() and int(raw) <= MAX_WORKERS:
        return int(raw)
    if raw:
        _say(f"    CHECK_PYTEST_WORKERS={raw}: lietoju {MAX_WORKERS} (vairāk neļauj atmiņa)")
    return MAX_WORKERS


def browser_files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in (root / "tests").rglob("test_*.py")
                  if "playwright" in p.read_text(encoding="utf-8", errors="replace"))


class Part:
    def __init__(self, root: Path, out: Path, name: str, args: list[str], no_browser=False):
        self.name = name
        self.log = out / f"{name}.log"
        self.result = out / f"{name}.json"
        self.result.unlink(missing_ok=True)
        env = dict(os.environ, ATMINA_SPLIT_LOG=str(self.result),
                   ATMINA_NO_BROWSER="1" if no_browser else "0")
        markers = os.environ.get("CHECK_PYTEST_MARKERS", "not slow")
        cmd = [sys.executable, "-m", "pytest", "-q", "-m", markers,
               "-p", "tests._split_plugin", *args]
        self.started = time.monotonic()
        with self.log.open("wb") as fh:
            self.proc = subprocess.Popen(cmd, cwd=root, env=env, stdout=fh,
                                         stderr=subprocess.STDOUT)

    def outcomes(self) -> dict[str, str]:
        try:
            return json.loads(self.result.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def report(self) -> None:
        """Izdrukā daļas izvadu bez punktu rindām (brīdinājumi un kļūdas paliek)."""
        took = time.monotonic() - self.started
        _say(f"==> testu daļa «{self.name}»: exit {self.proc.returncode}, {took:.0f} s ({self.log})")
        for line in self.log.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip() and not _PROGRESS.match(line):
                _say(line)


def _wait_all(parts: list[Part]) -> None:
    left = list(parts)
    try:
        while left:
            for part in [p for p in left if p.proc.poll() is not None]:
                part.report()
                left.remove(part)
            time.sleep(0.2)
    finally:
        for part in left:
            part.proc.kill()


def _name_some(nodeids: set[str]) -> str:
    shown = "".join(f"\n      {n}" for n in sorted(nodeids)[:10])
    return shown + (f"\n      … un vēl {len(nodeids) - 10}" if len(nodeids) > 10 else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    root = ap.parse_args().root.resolve()
    out = root / ".scratch" / "check-tests"
    out.mkdir(parents=True, exist_ok=True)
    workers = _workers()

    whole = Part(root, out, "saraksts", ["tests", "--collect-only"])
    if whole.proc.wait() != 0:
        whole.report()
        return 1
    expected = set(whole.outcomes())
    _say(f"==> pytest: visa kopa {len(expected)} testi")

    if workers == 0:
        parts = [Part(root, out, "visi", ["tests"])]
    else:
        browser = browser_files(root)
        xdist = ["-n", str(workers)] if workers > 1 and importlib.util.find_spec("xdist") else []
        parts = [Part(root, out, "pārlūks", browser)] if browser else []
        parts.append(Part(root, out, "pārējie",
                          ["tests", *(f"--ignore={f}" for f in browser), *xdist], no_browser=True))
    _wait_all(parts)

    ran: dict[str, str] = {}
    twice: set[str] = set()
    for part in parts:
        got = part.outcomes()
        twice |= ran.keys() & got.keys()
        ran.update(got)
    problems = [f"daļa «{p.name}» krita (exit {p.proc.returncode})" for p in parts if p.proc.returncode]
    for label, bad in (("nav izpildīti nevienā daļā", expected - ran.keys()),
                       ("izpildīti, bet nav kopas sarakstā", ran.keys() - expected),
                       ("izpildīti abās daļās", twice)):
        if bad:
            problems.append(f"{len(bad)} testi {label}:{_name_some(bad)}")
    count = list(ran.values()).count
    split = ", ".join(f"{p.name} {len(p.outcomes())}" for p in parts)
    _say(f"==> testi: izpildīti {len(expected & ran.keys())} no {len(expected)} ({split}) — "
         f"izturēti {count('passed')}, izlaisti {count('skipped')}, krituši {count('failed')}")
    for problem in problems:
        _say(f"    KĻŪDA: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
