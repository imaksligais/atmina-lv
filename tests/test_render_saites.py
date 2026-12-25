"""Saites cilnes dati: viena rinda uz cilvēku, ne uz ierakstu (2026-12-24)."""

import sqlite3

import pytest

from src.render.politicians_tabs import _fetch_saites_for_profile, _lead_by, _vote_parties


@pytest.fixture
def empty_db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    return db


def _t(source, target, tension_type, day, description="Raksta, ka …", names=None):
    names = names or {1: "Anna Ozola", 2: "Jānis Bērzs", 3: "Āris Šķērslis"}
    return {"source_pid": source, "target_pid": target, "tension_type": tension_type,
            "source_name": names[source], "target_name": names[target],
            "source_party": "JV", "target_party": "NA", "topic": "Drošība",
            "description": description, "created_at": f"{day} 10:00:00", "day": day}


def test_people_are_grouped_with_direction_and_newest_first(empty_db):
    """Kļūme: tas pats pāris stāvēja trīs sarakstos (uzbrukumi, spriedzes, atbalsts),
    un, kurš par kuru runā, bija jālasa no bultiņas. Tagad: viens cilvēks = viena
    rinda, virziens nešķirts nedrīkst apmainīties, kārtība pēc datuma, ne skaita."""
    out = _fetch_saites_for_profile(empty_db, 1, [
        _t(3, 1, "atbalsts", "2026-05-03"),
        _t(1, 2, "spriedze", "2026-05-02"),
        _t(2, 1, "politikas nostāju konflikts", "2026-05-02"),
        _t(1, 2, "uzbrukums", "2026-05-01", "Ozola pārmet, ka …"),
    ], [])
    assert [(p["pid"], p["slug"], p["last"]) for p in out["people"]] == [
        (3, "aris-skerslis", "2026-05-03"), (2, "janis-berzs", "2026-05-02")]
    skerslis, berzs = out["people"]
    assert (skerslis["mine"], skerslis["theirs"]) == ([], ["atbalsts"])
    # Nostāju konflikts apraksta abu teikto → zīme abās pusēs.
    assert (berzs["mine"], berzs["theirs"]) == (["uzbrukums", "spriedze", "konflikts"], ["konflikts"])
    assert berzs["mine_text"] == "1 uzbrukums, 1 spriedze, 1 nostāju konflikts"
    assert skerslis["theirs_text"] == "1 atbalsta izteikums"
    assert [e["day"] for e in berzs["entries"]] == ["2026-05-02", "2026-05-02", "2026-05-01"]
    assert (out["said"], out["heard"]) == (3, 2)
    # Leģenda nosauc tikai lapā redzamos veidus.
    assert [k["key"] for k in out["kinds"]] == ["uzbrukums", "spriedze", "konflikts", "atbalsts"]


def test_newest_statement_names_its_speaker_once(empty_db):
    """Kļūmes: Pārskatā Jurēviča teiktais stāvēja zem «Andris Kulbergs» bez runātāja
    (recenzija 2026-12-24); «Ozola: Ozola pārmet, ka …»; «kontrole saka»."""
    out = _fetch_saites_for_profile(empty_db, 1, [
        _t(1, 2, "uzbrukums", "2026-05-02", "Ozola pārmet, ka …"),
        dict(_t(1, 3, "uzbrukums", "2026-05-01", "Pārmet, ka Šķērslis …")),
        dict(_t(4, 1, "uzbrukums", "2026-04-30", "Norāda, ka Ozola …",
                {1: "Anna Ozola", 4: "Valsts kontrole"}), source_rel="organization"),
    ], [])
    assert [p["lead_by"] for p in out["people"]] == ["", "Ozola", "Valsts kontrole"]
    # Darītājs aiz amata — vārds jau ir; nelokāms adresāts nav darītājs.
    for text, target, by in (("Ministre Anna Ozola iebilst, ka …", "Jānis Bērzs", ""),
                             ("Valdībā Bērzs rosina, bet Ozola iebilst.", "Jānis Bērzs", ""),
                             ("Aicina Stepaņenko netēlot.", "Vija Stepaņenko", "Ozola"),
                             ("Apgalvo, ka Bērzs kavējas.", "Jānis Bērzs", "Ozola")):
        assert _lead_by({"source_name": "Anna Ozola", "target_name": target, "description": text}) == by
    assert out["people"][2]["surname"] == "Valsts kontrole"


def test_vote_rows_join_party_aliases_and_skip_people_without_a_profile():
    """Kļūmes: «MMN» krita ārpus partiju nosaukumiem; nezināma partija rādīta kā «Bez partijas»; saite uz
    neaktīvu politiķi ved uz neesošu lapu; 998 no 1000 rādīja kā «100 %»."""
    meta = {
        2: {"name": "B Bērzs", "party": "MMN", "relationship_type": "tracked"},
        3: {"name": "C Celms", "party": "Bezpartejisks", "relationship_type": "tracked"},
        4: {"name": "D Dzenis", "party": None, "relationship_type": "tracked"},
        5: {"name": "E Egle", "party": "MMN", "relationship_type": "inactive"},
    }
    rows = _vote_parties({2: (998, 1000), 3: (50, 100), 4: (70, 100), 5: (100, 100)}, meta,
                         {}, {"MMN": "MMN"}, {"MMN": "Mēs mainām noteikumus"})
    assert [(r["name"], r["short"], r["avg"], [d["pct"] for d in r["people"]]) for r in rows] == [
        ("Mēs mainām noteikumus", "MMN", 99, [99]), ("Partija nav norādīta", "", 70, [70]),
        ("Bezpartejisks", "", 50, [50])]
