"""scripts/clean_scratch.py — iknedēļas `.scratch` tīrīšana.

30.12.2026. tur bija 28 GB: 82 vietnes priekšskatījumi (katrs ar visiem attēliem) un
piecas pilnas DB kopijas. Dzēst drīkst tikai tos un tikai vecus; blakus guļ skices,
ekrānuzņēmumi un saglabātas avotu lapas, ko otrreiz nedabūt.
"""
from __future__ import annotations

import os
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import scripts.clean_scratch as cs
from src.db import get_db, init_db
from src.routine import weekly_status

NOW = datetime.now()


def _file(path: Path, days_old: float, data: bytes = b"x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    t = (NOW - timedelta(days=days_old)).timestamp()
    os.utime(path, (t, t))
    return path


def _site(root: Path, days_old: float) -> Path:
    for name in ("index.html", "temas.html", "assets/style.css", "images/a.png"):
        _file(root / name, days_old)
    return root


def _db(path: Path, days_old: float, table: str = "tracked_politicians") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute(f"CREATE TABLE {table} (id INTEGER)")
    con.commit()
    con.close()
    return _file(path, days_old, path.read_bytes())


def _link_dir(link: Path, target: Path) -> None:
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    live = _site(tmp_path / "output" / "atmina", 0)
    monkeypatch.setattr(cs, "SITE", live)
    monkeypatch.setattr(cs, "SCRATCH", tmp_path / ".scratch")
    monkeypatch.setattr(cs, "MIN_DB_BYTES", 1)
    main_db = str(tmp_path / "main.db")
    init_db(main_db)
    db = get_db(main_db)
    db.execute("INSERT INTO logs (timestamp, action, status) VALUES (?, 'db_backup', 'success')",
               ((NOW - timedelta(days=9)).isoformat(" ", "seconds"),))
    db.commit()
    return tmp_path / ".scratch", main_db


def test_deletes_only_old_previews_and_backed_up_db_copies(scratch, tmp_path, capsys):
    root, main_db = scratch
    outside = _file(tmp_path / "darbs" / "svarigs.txt", 30)

    old = _site(root / "skats-1" / "atmina", 10)
    _link_dir(old / "assets" / "saite", outside.parent)
    foreign = _site(outside.parent / "skats" / "atmina", 10)
    _link_dir(root / "saite-uz-darbu", outside.parent)
    old_db = _db(root / "gm2" / "data" / "atmina.db", 12)
    _file(root / "gm2" / "data" / "atmina.db-wal", 12)

    keep = [
        _file(root / "gm2" / "piezimes.md", 30),
        _file(_site(root / "skats-2" / "atmina", 10) / "assets" / "tikko.css", 1),
        _site(root / "drafts" / "atmina", 10) / "index.html",
        # Saglabātas avotu lapas ar mūsu assets/ blakus: nav priekšskatījums.
        _file(_site(root / "audits", 10) / "cvk-saraksti.html", 10),
        _db(root / "pirms_migracijas.db", 8),          # jaunāka par ārējo kopiju
        _db(root / "vad.db", 30, table="declarations"),  # cita datubāze
    ]

    assert cs.main([], db_path=main_db) == 0
    assert old.exists() and old_db.exists(), "bez --apply neko nedzēš"
    assert "skats-1" in capsys.readouterr().out

    assert cs.main(["--apply"], db_path=main_db) == 0
    assert not (root / "skats-1").exists(), "tukšā vecākmape paliek"
    assert not (root / "gm2" / "data").exists()
    assert [str(p) for p in keep if not p.exists()] == []
    assert outside.exists() and foreign.exists(), "dzēsts caur saiti ārpus .scratch"
    assert not weekly_status(get_db(main_db), NOW)["scratch_cleanup"]["due"]


def test_failed_deletion_is_reported_and_stays_due(scratch, monkeypatch):
    root, main_db = scratch
    _site(root / "skats-1" / "atmina", 10)
    monkeypatch.setattr(cs.shutil, "rmtree", lambda *a, **k: None)  # fails ir atvērts citur

    assert cs.main(["--apply"], db_path=main_db) == 1
    assert weekly_status(get_db(main_db), NOW)["scratch_cleanup"]["due"]
