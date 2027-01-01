"""`scripts/rotate_migrations.py`: vecie SQL pāri aiziet mēneša mapē, un neviens lasītājs tos nepazaudē.

Kļūme, ko tests ķer: pēc pārvietošanas audita 23. pārbaude failu vairs neatrod vai par tā pirmo commit
uzskata pārvietošanu — tad atgriezusies saite vairs netiek pamanīta, un pārbaude klusē. Otra: skrējiens
apstājas pusceļā, un kods paliek ar ceļu uz vietu, kur faila vairs nav.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess

from scripts import audit_dp_readds, rotate_migrations


def _commit(root, day):
    env = os.environ | {"GIT_AUTHOR_DATE": f"{day}T12:00:00+00:00", "GIT_COMMITTER_DATE": f"{day}T12:00:00+00:00"}
    for cmd in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                                "commit", "-qm", day]):
        subprocess.run(["git", *cmd], cwd=root, env=env, check=True, capture_output=True)


def test_old_months_move_and_readers_still_find_them(tmp_path, monkeypatch, capsys):
    data = tmp_path / "data"
    (tmp_path / "docs" / "audits").mkdir(parents=True)
    data.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    restore = ("INSERT INTO document_politicians (document_id, politician_id, role, created_at) "
               "VALUES (1, 7, 'subject', '2026-09-01 00:00:00');\n")
    (data / "rollback_vote_topics_b01.sql").write_text("-- bez datuma\n", encoding="utf-8")
    (data / "control.ids").write_text("1\n", encoding="utf-8")
    _commit(tmp_path, "2026-10-05")
    # Garumzīme nosaukumā: git to bez `quotePath=false` izdrukā ar kodiem, un pirmo commit neatrod.
    (data / "rollback_noņemtās_2026-11-02.sql").write_text(restore, encoding="utf-8")
    (data / "fix_noņemtās_2026-11-02.sql").write_text("-- labojums\n", encoding="utf-8")
    (data / "20261102-partija.sql").write_text("-- vēlāk pārdēvēts\n", encoding="utf-8")
    (data / "rollback_new_2026-12-01.sql").write_text("-- šis mēnesis\n", encoding="utf-8")
    cited = "sk. `data/{fix,rollback}_noņemtās_2026-11-02.sql` un data/rollback_new_2026-12-01.sql\n"
    (tmp_path / "CLAUDE.md").write_text(cited, encoding="utf-8")
    (tmp_path / "docs" / "audits" / "vesture.md").write_text(cited, encoding="utf-8")
    (tmp_path / "scripts").mkdir()
    tool = tmp_path / "scripts" / "tool.py"
    tool.write_text('UNDO = ROOT / "data" / "rollback_vote_topics_b01.sql"\nNOTE = "fix_noņemtās_2026-11-02.sql"\n',
                    encoding="utf-8")
    _commit(tmp_path, "2026-11-02")
    (data / "20261102-partija.sql").rename(data / "rollback_20261102-partija.sql")
    _commit(tmp_path, "2026-12-14")

    monkeypatch.setattr(rotate_migrations, "ROOT", tmp_path)
    monkeypatch.setattr(rotate_migrations, "now_lv", lambda: "2026-12-15 10:00:00")
    taken = data / "rollback" / "2026-11" / "fix_noņemtās_2026-11-02.sql"
    taken.parent.mkdir(parents=True)
    taken.write_text("-- cits fails ar to pašu nosaukumu\n", encoding="utf-8")
    assert rotate_migrations.main(["--apply"]) == 1
    assert (data / "rollback_vote_topics_b01.sql").is_file(), "pārvietots, lai gan mērķis ir aizņemts"
    taken.unlink()

    # Skrējiens pārtrūcis pēc pirmā mēneša: fails jau jaunajā vietā, ceļš kodā vēl vecais.
    (data / "rollback" / "2026-10").mkdir()
    subprocess.run(["git", "mv", "data/rollback_vote_topics_b01.sql", "data/rollback/2026-10"], cwd=tmp_path, check=True)
    capsys.readouterr()
    assert rotate_migrations.main(["--apply"]) == 0
    assert 'scripts/tool.py:2: NOTE = "fix_noņemtās' in capsys.readouterr().out, "pieminējums bez ceļa nav izdrukāts"
    _commit(tmp_path, "2026-12-15")
    audit_dp_readds.first_commits.cache_clear()

    assert sorted(p.name for p in data.iterdir()) == ["control.ids", "rollback", "rollback_new_2026-12-01.sql"]
    assert tool.read_text(encoding="utf-8").splitlines()[0] == (
        'UNDO = ROOT / "data" / "rollback" / "2026-10" / "rollback_vote_topics_b01.sql"')
    assert (data / "rollback" / "2026-10" / "rollback_vote_topics_b01.sql").is_file()
    assert (tmp_path / "CLAUDE.md").read_text(encoding="utf-8") == (
        "sk. `data/rollback/2026-11/{fix,rollback}_noņemtās_2026-11-02.sql` un data/rollback_new_2026-12-01.sql\n")
    assert (tmp_path / "docs" / "audits" / "vesture.md").read_text(encoding="utf-8") == cited

    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE document_politicians (document_id INT, politician_id INT, role TEXT, created_at TEXT)")
    db.execute("INSERT INTO document_politicians VALUES (1, 7, 'subject', '2026-11-20 00:00:00')")
    res = audit_dp_readds.scan_readds(db, data)
    assert res["files"] == 1
    assert [r["rollback_commit"] for r in res["readded"]] == ["2026-11-02 12:00:00"]
    renamed = data / "rollback" / "2026-11" / "rollback_20261102-partija.sql"
    assert audit_dp_readds.file_commit_utc(renamed, data) == "2026-11-02 12:00:00", "skaitās no pārdēvēšanas"
