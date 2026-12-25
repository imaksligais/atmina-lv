"""scripts/run_tests.py — check.sh testu solis divās daļās, ar kopskaita sargu.

Katrs tests palaiž īsto skriptu pār mazu pagaidu testu koku, tāpēc krišana te
nozīmē, ka krišanu palaistu garām arī `check.sh`.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = _ROOT / "scripts" / "run_tests.py"

# Pārlūka daļā failu ieliek pieminējums tekstā, tāpēc te pietiek ar komentāru.
_BROWSER_OK = "# playwright\ndef test_page():\n    pass\n"
_REST_OK = "def test_a():\n    pass\n\ndef test_b():\n    pass\n"


def _run(tmp_path, browser=_BROWSER_OK, rest=_REST_OK, workers="1"):
    tests = tmp_path / "tests"
    tests.mkdir()
    shutil.copy(_ROOT / "tests" / "_split_plugin.py", tests)
    (tests / "test_browser_part.py").write_text(browser, encoding="utf-8")
    (tests / "test_rest_part.py").write_text(rest, encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", CHECK_PYTEST_WORKERS=workers)
    env.pop("CHECK_PYTEST_MARKERS", None)
    env.pop("PYTEST_ADDOPTS", None)
    r = subprocess.run([sys.executable, str(_SCRIPT), "--root", str(tmp_path)],
                       env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, check=False)
    return r.returncode, r.stdout + r.stderr


@pytest.mark.parametrize("workers", ["1", "0"])
def test_green_tree_passes_and_reports_whole_count(tmp_path, workers):
    code, out = _run(tmp_path, workers=workers)
    assert code == 0, out
    assert "3 no 3" in out


@pytest.mark.parametrize("part", ["browser", "rest"])
def test_failure_in_either_part_fails_the_run(tmp_path, part):
    bad = "# playwright\n" if part == "browser" else ""
    bad += "def test_broken():\n    assert 1 == 2\n"
    code, out = _run(tmp_path, **{part: bad})
    assert code != 0
    assert "test_broken" in out


def test_part_that_exits_zero_without_running_everything_fails(tmp_path):
    """Process, kas beidzas ar kodu 0 pusceļā, izskatās zaļš; pieķer tikai skaits."""
    code, out = _run(tmp_path, browser="# playwright\nimport os\n"
                     "def test_dies():\n    os._exit(0)\n\ndef test_never_runs():\n    pass\n")
    assert code != 0
    assert "test_never_runs" in out


def test_browser_launch_outside_browser_part_fails(tmp_path):
    """Jauns pārlūka tests, ko failu atlase nepazīst, nedrīkst klusi iet otrajā daļā."""
    pytest.importorskip("playwright.sync_api")
    code, out = _run(tmp_path, rest="import importlib\ndef test_hidden_browser():\n"
                     "    api = importlib.import_module('play' + 'wright.sync_api')\n"
                     "    with getattr(api, 'sync_play' + 'wright')() as p:\n        p.chromium.launch()\n")
    assert code != 0
    assert "pārlūka daļ" in out
