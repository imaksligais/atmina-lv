"""End-to-end test for scripts/store_day_notes.py (/dienas-rutina 5.–6. solis).

Failures named first:
1. One bad text in the batch (loose quote, long sentence, unknown document, misspelt
   key) — and the rest is stored anyway, or the bad one disappears without a word.
2. The check without --apply writes something.
3. A second --apply after an interrupted run stores every row twice.
"""

import json

import pytest

import src.db
from scripts import store_day_notes as script
from src.db import get_db, init_db, now_lv

NOTE = "Tendence (2026-12-21, tilta remonts): Rīgas dome lems par pagaidu tiltu. Satiksmes ministrija gaida aprēķinus."


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    init_db(path)
    monkeypatch.setattr(src.db, "DB_PATH", path)
    db = get_db(path)
    db.execute("INSERT INTO tracked_politicians (id, name) VALUES (1, 'Anna Pirmā'), (2, 'Jānis Otrais')")
    db.execute("INSERT INTO documents (id, content, content_hash, source_url, published_at) "
               "VALUES (10, 'Pirmā saka: tilts ir bīstams visiem.', 'h', 'https://lsm.test/1', ?), "
               "(11, 'Pirmā saka: tilts ir bīstams visiem.', 'h2', 'https://lsm.test/2', '2026-01-05')", (now_lv(),))
    db.execute("INSERT INTO tension_proposals (id, document_id, source_pid, target_pid, relation, p_link, p_relation, p_speaks) "
               "VALUES (5, 10, 2, 1, 'atbalsts', 0.9, 0.9, 0.9), (6, 10, 1, 2, 'atbalsts', 0.9, 0.9, 0.9)")
    db.commit()
    db.close()

    def run(data, *flags):
        f = tmp_path / "notes.json"
        f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return script.main([str(f), *flags])

    def counts():
        db = get_db(path)
        out = tuple(db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("context_notes", "political_tensions"))
        status = [r[0] for r in db.execute("SELECT status FROM tension_proposals ORDER BY id")]
        db.close()
        return out, status

    return run, counts


def _batch(**tension):
    direct = {"source_pid": 1, "target_pid": 2, "type": "uzbrukums", "topic": "Transports", "doc": 10,
              "description": "Pirmā iebilst Otrajam: «tilts ir bīstams visiem»."}
    return {"notes": [{"topic": "Transports", "content": NOTE}],
            "tensions": [{**direct, **tension},
                         {"proposal": 5, "type": "spriedze", "topic": "Transports", "description": "Otrais apšauba Pirmās vērtējumu."}],
            "reject": [6]}


def test_the_whole_batch_is_checked_then_stored_once(env, capsys):
    run, counts = env
    assert run(_batch()) == 0
    assert counts() == ((0, 0), ["pending", "pending"])  # bez --apply neko neraksta
    assert run(_batch(), "--apply") == 0
    assert counts() == ((1, 2), ["accepted", "rejected"])
    capsys.readouterr()
    assert run(_batch(), "--apply") == 0
    assert counts() == ((1, 2), ["accepted", "rejected"])
    assert "glabātas 0 [], jau bija 2, iecerētas 2" in capsys.readouterr().out


@pytest.mark.parametrize("bad, named", [
    ({"tensions": [_batch(description="Pirmā saka, ka «tiltu slēgs rīt».")["tensions"][0]]}, "tiltu slēgs rīt"),
    ({"tensions": [_batch(doc=99)["tensions"][0]]}, "nav priekšlikuma, dokumenta"),
    ({"tensions": [], "notes": [{"topic": "Transports", "content": "Tendence (2026-12-21, x): " + "vārds " * 31 + "beidzas."}]}, "teikumā 32"),
    ({"tension": []}, "nezināma atslēga «tension»"),
    ({"notes": [{"topic": "Transports", "content": NOTE, "sorce": "x"}]}, "nezināma atslēga «sorce»"),
    ({"notes": [{"topic": "Transports", "content": NOTE + " Pirmā saka: «tiltu slēgs rīt».", "docs": [10]}]}, "tiltu slēgs rīt"),
    ({"notes": [{"topic": "Tilti un ceļi", "content": NOTE}]}, "nav kanoniska"),
    ({"tensions": [_batch(description="Pirmā iebilst Otrajam (#94).")["tensions"][0]]}, "#94"),
    ({"tensions": [_batch(doc=11)["tensions"][0]]}, "dienas vecs"),
    ({"notes": [{"topic": "Transports", "content": NOTE}] * 2}, "failā ir divreiz"),
    ({"reject": [77]}, "priekšlikums 77: nav atrasts"),
])
def test_one_bad_text_stops_everything_and_is_named(env, capsys, bad, named):
    run, counts = env
    assert run({**_batch(), **bad}, "--apply") == 1
    assert counts() == ((0, 0), ["pending", "pending"])
    assert named in capsys.readouterr().out
