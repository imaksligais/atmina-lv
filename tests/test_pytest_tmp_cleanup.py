"""Testu skrējiens nedrīkst atstāt gigabaitus mapē `.pytest-tmp`.

30.12.2026. trijās darba kopijās bija 14,8 GB. Trīs cēloņi: pytest pēc noklusējuma
glabā arī izturēto testu mapes (katrā uzbūvēta vietne, ~55 MB) no trim pēdējiem
skrējieniem; pārtraukts skrējiens atstāj `.lock`, ko pytest trīs dienas uzskata par
dzīvu; un twikit js2py katrā importā uztaisa `mkdtemp()`, ko neviens nedzēš.

Te īstais `pyproject.toml` un `tests/conftest.py` strādā mazā repo kopijā.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

PROBE = '''
import os, tempfile, time
from pathlib import Path

tempfile.mkdtemp()  # kā js2py importā
MODE = os.environ["PROBE_MODE"]


def _site(tmp_path):
    (tmp_path / "vietne.html").write_text("x")
    os.close(tempfile.mkstemp(suffix=".db")[0])


def test_passes(tmp_path):
    _site(tmp_path)


def test_other(tmp_path):
    _site(tmp_path)
    if MODE == "hang":
        Path(os.environ["PROBE_READY"]).write_text(str(tmp_path))
        time.sleep(120)
    assert MODE != "red"
'''


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    (r / "tests").mkdir(parents=True)
    shutil.copy(ROOT / "pyproject.toml", r)
    for f in [ROOT / "tests" / "conftest.py", *(ROOT / "tests").glob("_*.py")]:
        shutil.copy(f, r / "tests")
    (r / "tests" / "test_probe.py").write_text(PROBE, encoding="utf-8")
    return r


def _start(repo: Path, mode: str) -> subprocess.Popen:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTEST_", "COV_"))}
    env.update(PROBE_MODE=mode, PROBE_READY=str(repo / "ready"), PYTHONPATH=str(ROOT))
    return subprocess.Popen(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
        cwd=repo, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def _run(repo: Path, mode: str) -> int:
    proc = _start(repo, mode)
    out = proc.communicate(timeout=90)[0].decode("utf-8", "replace")
    assert proc.returncode in (0, 1), out[-1500:]
    return proc.returncode


def _left(repo: Path) -> list[str]:
    """Viss, kas palicis, bez tukšās `pytest-of-<lietotājs>` mapes."""
    base = repo / ".pytest-tmp"
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("*")
                  if not (p.parent == base and p.name.startswith("pytest-of-")))


def test_green_run_leaves_nothing(repo):
    assert _run(repo, "green") == 0
    assert _left(repo) == []


def test_red_run_keeps_only_the_failed_test(repo):
    assert _run(repo, "red") == 1
    files = [p for p in _left(repo) if p.endswith((".html", ".db"))]
    assert [p.split("/")[-2:] for p in files] == [["test_other0", "vietne.html"]]


def test_killed_run_is_cleared_by_the_next_one_but_a_live_run_is_not(repo):
    ready = repo / "ready"
    hung = _start(repo, "hang")
    try:
        deadline = time.monotonic() + 60
        while not (ready.exists() and ready.read_text()) and time.monotonic() < deadline:
            assert hung.poll() is None, hung.communicate()[0].decode("utf-8", "replace")[-1500:]
            time.sleep(0.1)
        site = Path(ready.read_text()) / "vietne.html"
        assert site.exists()

        assert _run(repo, "green") == 0
        assert site.exists(), "izdzēsta mape, ko vēl lieto cits skrējiens"
    finally:
        hung.kill()
        hung.communicate()
    assert site.exists()  # pārtraukts skrējiens pats aiz sevis nesatīra

    assert _run(repo, "green") == 0
    assert _left(repo) == []
