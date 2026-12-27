"""End-to-end tests for scripts/quality_checks.py (korektūras mehāniskās pārbaudes).

Failures named first:
1. Campaign language sits in a WEEKLY brief and the gate reports clean, because it
   only ever looked up the daily brief of that day (996 on 2026-12-20: never read).
2. A check examined 0 rows and the table says OK — or a missing brief passes.
3. A reasoning about a PHP or power-grid «ievainojamība» fails the gate (12 of 12
   historic hits, 2026-12-22), or real campaign language in a reasoning passes.
4. The high-confidence sample shows old positions instead of the routine day's.
"""

import re

import pytest

import src.db
import src.routine
from scripts import quality_checks as script

DAY = "2026-12-20"
DAILY = ("# Dienas analīze — 2026-12-20\n\n## Galvenais\n\n- Teksts.\n\n## Aktīvākie politiķi\n\n"
         "| Politiķis | Partija |\n|---|---|\n\n## Galvenās tēmas\n\n## Koalīcija vs Opozīcija\n\n" + "Vārds šeit. " * 400)
WEEKLY = ("# Nedēļas stāsti — 2026-12-14 līdz 2026-12-20\n\n## Pirmais\n\n## Otrais\n\n## Trešais\n\n"
          "Partija gatavo pretuzbrukumu.\n\n## Nedēļa skaitļos\n\n" + "Vārds šeit. " * 250)


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(src.db, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(src.routine, "STANCE_CHECK_DIR", tmp_path / "stance")
    monkeypatch.chdir(tmp_path)  # wiki/ te nav — vikijas pārbaudēm 0 lapu
    src.db.init_db()

    def _run(*argv):
        code = script.main(["--day", DAY, *argv])
        out = capsys.readouterr().out
        rows = {m[1]: (m[2], int(m[3])) for m in
                re.finditer(r"^\| (.+?) \| (.+?) \| pārbaudīti (\d+), atrasti \d+ \|", out, re.M)}
        return code, rows

    return _run


def test_weekly_brief_gets_its_own_neutrality_and_section_check(run, capsys):
    db = src.db.get_db()
    db.executemany(
        "INSERT INTO context_notes (id, note_type, topic, content, created_at) VALUES (?, ?, ?, ?, '2026-12-20 21:00:00')",
        [(1, "daily_brief", f"dienas analīze {DAY}", DAILY),
         (2, "weekly_brief", "nedēļas analīze 2026-12-14 līdz 2026-12-20", WEEKLY)])
    db.execute("INSERT INTO context_notes (note_type, topic, content, created_at) VALUES "
               "('context', 'Droni', 'Abi to teica vienā dienā.', '2026-12-16 21:00:00')")
    db.commit()
    db.close()

    _, daily = run()
    code, weekly = run("--note", "2")

    assert daily["E pārskats"] == ("OK", 1)
    assert weekly["E pārskats"] == ("FAIL", 1)
    assert code == 1
    assert daily["D pārskats"] == weekly["D pārskats"] == ("OK", 1)  # katrs pēc sava note_type
    # Trešdienas piezīmi redz tikai nedēļas logs (26.12.2026. mēģinājumā nedēļai skatīja vienu dienu).
    assert daily["C2 laika apgalvojumi"][1] == 0 and weekly["C2 laika apgalvojumi"] == ("LASI", 1)
    script.main(["--note", "2"])
    assert f"Rutīnas diena {DAY}:" in capsys.readouterr().out  # bez --day: nedēļas svētdiena, ne šodiena


def _claim(db, cid, reasoning, *, confidence=0.7, created="2026-12-20 18:00:00"):
    db.execute("INSERT OR IGNORE INTO tracked_politicians (id, name) VALUES (1, 'Testa Politiķe')")
    db.execute("INSERT INTO claims (id, opponent_id, topic, stance, reasoning, confidence, source_url, stated_at, created_at) "
               "VALUES (?, 1, 'Droni', ?, ?, ?, 'https://example.lv/a', '2026-12-20', ?)",
               (cid, f"Nostāja {cid}", reasoning, confidence, created))


def test_reasoning_gate_ignores_technical_vulnerability_but_catches_campaign_language(run):
    db = src.db.get_db()
    _claim(db, 1, "LSM raksts par PHP ievainojamību; runātājs nosaukts.")
    _claim(db, 2, "Vērtējums par elektroapgādes sistēmas ievainojamību pret sabotāžu.", confidence=0.95)
    _claim(db, 3, "Vecs ieraksts.", confidence=0.95, created="2026-12-01 18:00:00")
    db.commit()
    _, clean = run()
    assert clean["E pamatojumi"] == ("OK", 2)
    assert clean["A confidence > 0.9"] == ("LASI", 2)  # tikai rutīnas diena: 2 pārbaudītas, #3 ārpus loga

    for i, text in enumerate(("Labs uzbrukuma leņķis pret ministru.", "Izmantojama pretinieka ievainojamība.",
                              "Partijas politiskā ievainojamība vēlēšanās.", "Der pretuzbrukumam."), start=4):
        _claim(db, i, text)
        db.commit()
        code, rows = run()
        assert rows["E pamatojumi"][0] == "FAIL" and code == 1, text
        db.execute("DELETE FROM claims WHERE id = ?", (i,))
        db.commit()
    db.close()


def test_zero_examined_is_never_ok_and_missing_brief_fails(run):
    code, rows = run()

    empty_ok = [name for name, (status, checked) in rows.items() if checked == 0 and status == "OK"]
    assert len(rows) == 20 and empty_ok == []
    assert rows["B @devils-advocate"] == ("nav pārbaudīts", 0)
    assert rows["D pārskats"][0] == rows["E pārskats"][0] == rows["F ievākšanas žurnāls"][0] == "FAIL"
    assert code == 1
