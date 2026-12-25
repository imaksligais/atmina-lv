"""Neaktīvs politiķis (`relationship_type='inactive'`) vietnē nav redzams nekur.

Viens tests visām lapām reizē: vietne no fixture DB ar pievienotu neaktīvu
politiķi (pozīcijas, tvīts, raksts, spriedze) jābūt baits baitā tādai pašai kā
bez viņa. Raksts un tvīts ir abās DB: savāktā skaits nav atkarīgs no politiķa. Tā krīt arī skaitļi, ko vārda meklēšana neredz: līdz 2026-12-22
sākumlapa rakstīja 15 267 pozīcijas, `pozicijas.html` — 15 216, un
`data/saites-data.json` nesa 51 neaktīvo personu pozīcijas tekstu.

Apzināti ārpus testa:
* pretrunas — publicētas pretrunas lapa nedrīkst pazust, jo uz to saista
  pārskati (CLAUDE.md § Working Conventions);
* Saeimas balsojumi — deputāta balss paliek balsojuma sarakstā bez profila saites.
"""
from __future__ import annotations

import shutil

from src.db import get_db

_PID = 990001
_DOCS = [(_PID, "web", "https://www.lsm.lv/raksts/neredzamais"),
         (_PID + 1, "twitter", "https://x.com/neredzamais/status/1")]


def _add_documents(db_path: str) -> None:
    db = get_db(db_path)
    db.executemany(
        "INSERT INTO documents (id, platform, source_url, source_domain, title, content, content_hash, "
        "scraped_at, published_at) VALUES (?, ?, ?, 'lsm.lv', 'Virsraksts', 'Teksts', 'h' || ?1, "
        "'2026-05-31 10:00:00', '2026-05-31 10:00:00')", _DOCS)
    db.commit()
    db.close()


def _add_inactive_politician(db_path: str) -> None:
    db = get_db(db_path)
    party, other = db.execute(
        "SELECT party, id FROM tracked_politicians WHERE relationship_type = 'tracked' "
        "AND party IS NOT NULL ORDER BY id LIMIT 1").fetchone()
    db.execute(
        "INSERT INTO tracked_politicians (id, name, name_forms, party, role, x_handle, relationship_type) "
        "VALUES (?, 'Zigmārs Neredzamais', '[]', ?, 'Saeimas deputāts', 'neredzamais', 'inactive')",
        (_PID, party))
    db.execute(
        "INSERT INTO social_accounts (opponent_id, platform, handle, feed_type) "
        "VALUES (?, 'twitter', 'neredzamais', 'first_party')", (_PID,))
    for doc, platform, url in _DOCS:
        db.execute("INSERT INTO document_politicians (document_id, politician_id, role) "
                   "VALUES (?, ?, 'subject')", (doc, _PID))
        # 4 vienā nišas tēmā, lai sasniegtu arī kopīgo tēmu slieksni (links.py, ≥3).
        for n in range(4):
            db.execute(
                "INSERT INTO claims (opponent_id, document_id, topic, stance, quote, source_url, stated_at, "
                "created_at, claim_type, confidence, salience) VALUES (?, ?, 'airBaltic', ?, 'Neredzamais citāts', "
                "?, '2026-05-31 10:00:00', '2026-05-31 10:00:00', 'position', 0.9, 1.0)",
                (_PID, doc, f"Neredzamā nostāja {platform} {n}", url))
    db.execute(
        "INSERT INTO political_tensions (source_pid, target_pid, topic, description, tension_type, source_url, "
        "created_at) VALUES (?, ?, 'airBaltic', 'Neredzamais kritizē.', 'uzbrukums', "
        "'https://www.lsm.lv/raksts/neredzamais', '2026-05-31 10:00:00')", (_PID, other))
    db.commit()
    db.close()


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_site_is_byte_identical_with_and_without_an_inactive_politician(
    render_fixture_db, render_fixture_site, tmp_path,
):
    db_path = str(tmp_path / "fixture.db")
    shutil.copy(render_fixture_db, db_path)
    _add_documents(db_path)
    before = _tree(render_fixture_site(db_path, tmp_path / "bez"))
    _add_inactive_politician(db_path)
    after = _tree(render_fixture_site(db_path, tmp_path / "ar"))

    assert len(before) > 300, "fixture vietne ir aizdomīgi maza"
    differing = sorted(f for f in before.keys() | after.keys() if before.get(f) != after.get(f))
    assert not differing, f"neaktīvais politiķis maina {len(differing)} failus: {differing[:15]}"
