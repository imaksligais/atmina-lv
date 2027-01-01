"""scripts/archive_scratch.py — vecie `.scratch` darba faili aiziet uz arhīvu, un nekas nepazūd.

Kļūme, ko testi ķer: avots izdzēsts, lai gan kopija nesakrīt, nav pilna vai pa kopēšanas laiku
novecojusi, vai aizvākts tas, ko vēl nosauc dzīvs fails.
"""
from __future__ import annotations

import os
import stat
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

import scripts.archive_scratch as arch
from tests.test_clean_scratch import _link_dir


def _file(path: Path, days_old: float, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    t = (datetime.now() - timedelta(days=days_old)).timestamp()
    os.utime(path, (t, t))
    return path


def _month_later(monkeypatch) -> None:
    """Testa faili ir radīti tikko, un svaigi radītus skripts neaiztiek, tāpēc pagriež tā pulksteni."""
    now = time.time() + 30 * 86400
    monkeypatch.setattr(arch, "time", SimpleNamespace(
        time=lambda: now, strftime=time.strftime, localtime=time.localtime))


def _archived(to: Path) -> list[str]:
    return sorted(p.relative_to(to).as_posix() for p in to.rglob("*") if p.is_file())


def test_moves_only_old_unreferenced_entries_and_keeps_source_on_bad_copy(tmp_path, monkeypatch, capsys):
    scratch, to = tmp_path / ".scratch", tmp_path / "arhivs"
    monkeypatch.setattr(arch, "SCRATCH", scratch)
    monkeypatch.setattr(arch, "live_names", lambda: {"nosaukts"})
    outside = _file(tmp_path / "darbs" / "svarigs.txt", 90)
    old = _file(scratch / "izpete" / "dziļi" / "avots.html", 40, "vienīgā kopija")
    _link_dir(scratch / "izpete" / "saite", outside.parent)
    loose = _file(scratch / "piezime.txt", 40)
    loose.chmod(stat.S_IREAD)  # tādi ir git objekti; Windows tos bez atļaujas maiņas nedzēš
    stays = [_file(scratch / "nosaukts" / "a.txt", 90), _file(scratch / "drafts" / "index.html", 90),
             _file(scratch / "jaukta" / "veca.txt", 90), _file(scratch / "jaukta" / "jauna.txt", -29)]
    month = datetime.fromtimestamp(old.stat().st_mtime).strftime("scratch-%Y-%m")

    if hasattr(old.stat(), "st_birthtime"):  # tikai Windows; šodien ienesta mape ar veciem datumiem
        assert arch.main(["--apply", "--to", str(to)]) == 0
        assert old.exists() and loose.exists(), "aizvākts tas, kas te nonāca tikai šodien"

    _month_later(monkeypatch)
    assert arch.main(["--to", str(to)]) == 0
    assert old.exists() and not to.exists(), "bez --apply neko nepārvieto"

    real = arch.sha256
    monkeypatch.setattr(arch, "sha256", lambda p: "bojāts" if "arhivs" in p else real(p))
    assert arch.main(["--apply", "--to", str(to)]) == 1
    assert old.exists() and loose.exists(), "avots izdzēsts, lai gan kopija nesakrīt"
    assert "NEIZDEVĀS izpete" in capsys.readouterr().out and _archived(to) == []

    monkeypatch.setattr(arch, "sha256", real)
    _file(to / ".nepabeigts" / "izpete" / "puse.txt", 1)  # no pārtraukta skrējiena
    assert arch.main(["--apply", "--to", str(to)]) == 0
    assert _archived(to) == [f"{month}/MANIFEST.sha256", f"{month}/izpete/dziļi/avots.html", f"{month}/piezime.txt"]
    assert (to / month / "izpete" / "dziļi" / "avots.html").read_text(encoding="utf-8") == "vienīgā kopija"
    assert not old.exists() and not loose.exists() and not (scratch / "izpete").exists()
    assert len((to / month / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()) == 2
    assert [p.name for p in stays if not p.exists()] == []
    assert outside.exists(), "dzēsts caur saiti ārpus .scratch"


@pytest.mark.parametrize("name", ["avots.html", "jauns.txt"])
def test_entry_someone_is_still_writing_stays(tmp_path, monkeypatch, name):
    """Kamēr kopē, kāds papildina failu vai pieliek jaunu: arhīvā būtu vecais, un dzēst nedrīkst."""
    scratch, to = tmp_path / ".scratch", tmp_path / "arhivs"
    monkeypatch.setattr(arch, "SCRATCH", scratch)
    monkeypatch.setattr(arch, "live_names", lambda: set())
    _file(scratch / "izpete" / "avots.html", 40, "pirms")
    _month_later(monkeypatch)
    real = arch.copy_verified

    def busy(src, dst):
        digest = real(src, dst)
        (scratch / "izpete" / name).write_text("pierakstīts pa vidu", encoding="utf-8")
        return digest

    monkeypatch.setattr(arch, "copy_verified", busy)
    assert arch.main(["--apply", "--to", str(to)]) == 1
    assert (scratch / "izpete" / "avots.html").exists()
    assert (scratch / "izpete" / name).read_text(encoding="utf-8") == "pierakstīts pa vidu"
    assert _archived(to) == [], "arhīvā palikusi nepilna kopija"
