"""scripts/check.sh — iznākumu nosauc gan pēdējā rinda, gan izejas kods.

Kļūme, ko tests ķer: mapē bez datubāzes puse pārbaužu izlaista, bet kods ir 0, tāpēc
`check.sh && …` vai fona darba paziņojums to nolasa kā «viss pārbaudīts».
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_deploy_script import _BASH

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.mark.parametrize(("python_exit", "has_db", "code", "last"), [
    (0, True, 0, "==> all checks passed"),
    (0, False, 3, "==> ruff un testi izturēti; IZLAISTS: lapu ģenerēšana un check_output (nav data/atmina.db)"),
    (1, False, 1, "==> CHECK FAILED (exit 1)"),
])
def test_outcome_line_and_exit_code(tmp_path, python_exit, has_db, code, last):
    (tmp_path / "scripts").mkdir()
    shutil.copy(_SCRIPTS / "check.sh", tmp_path / "scripts")
    (tmp_path / "scripts" / "kill_stale_pytest.sh").write_bytes(b"exit 0\n")
    python = tmp_path / ".venv" / "bin" / "python"  # aizstāj ruff, testus un renderi
    python.parent.mkdir(parents=True)
    python.write_bytes(f"#!/usr/bin/env bash\nexit {python_exit}\n".encode())
    python.chmod(0o755)
    if has_db:
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "atmina.db").touch()
    run = subprocess.run([_BASH, "scripts/check.sh"], cwd=tmp_path, capture_output=True, encoding="utf-8", check=False)
    marks = [line for line in run.stdout.splitlines() if line.startswith("==>")]
    assert run.returncode == code, run.stdout + run.stderr
    assert marks[-1].startswith(last)
