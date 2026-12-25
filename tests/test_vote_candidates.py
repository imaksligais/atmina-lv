"""End-to-end test for scripts/vote_candidates.py (balsojumu īsais saraksts medniekam).

Failures named first:
1. The bill the politician actually voted on, about the very thing the position
   speaks of, is not at the top — the hunter reads the wrong bills first.
2. A bill with only procedural ballots, or one the politician never cast a
   ballot on, is offered as a candidate (T14: procedure is not a stance).
3. On a sitting day the new thing is the vote, and an older statement about the
   same bill is never put next to it (#56: statement 16.09., vote 08.10.).
4. A bill that reached the sitting only as a committee referral vanishes from the
   sitting-day list (03.12.2026: Jurēvics lost his own excise bill 14/Lp15) — or
   comes back looking like a vote on the merits. Operator 2026-12-04: show it,
   marked as procedure, with the recorded result (a referral can be REJECTED).
5. The position NAMES a bill by number, but only in `reasoning`, and the bill is
   ranked low or is procedure-only — so it never reaches the list (04.12.2026:
   Stepaņenko 17/Lp15, Jurēvics 15/Lp15). A named bill with the deputy's own
   ballot goes on top, marked. An UNNAMED referral-only chain used to be left out
   altogether (998/Lm14, 826/Lp14 found only by SQL); since 2026-12-23 it stands
   in its own marked block after the ranked list, never inside it.
6. The brief says something about a vote that no row says (04.12.2026: «nolēma
   turpināt izskatīt» came from the bill summary; «1. lasījumā» was dropped and
   put back across three review rounds). The skeleton prints one fact line per
   vote on a bill the day's positions name: what was decided comes from the
   motif's own leading sentence, and the outcome is quoted only when it is the
   agenda's word.
"""

import struct

import numpy as np
import pytest

import src.db
from scripts import vote_candidates as script
from src import vote_candidates as vc
from src.db import get_db, init_db, store_claim
from src.saeima.schema import init_saeima_bills, init_saeima_tables

DIM = 384


def _axis(i: int) -> np.ndarray:
    v = np.zeros(DIM, dtype=np.float32)
    v[i] = 1.0
    return v


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    db = get_db(path)
    db.execute("INSERT INTO tracked_politicians (id, name) VALUES (1, 'Testa Deputāts'), (2, 'Cits Deputāts')")
    db.execute("INSERT INTO documents (id, content, content_hash) VALUES (10, 'teksts', 'h10')")
    votes = [  # id, motif, date, url, document_nr, summary
        (1, "Grozījumi ministriju likumā (11/Lp14), 2.lasījums", "2026-03-01", "u1", "11/Lp14", "Izveido jaunu klimata ministriju."),
        (2, "Grozījumi mežu likumā (22/Lp14), 2.lasījums", "2026-03-01", "u2", "22/Lp14", "Maina mežu ciršanas noteikumus."),
        (3, "Grozījumi klimata likumā (33/Lp14), nodošana komisijām", "2026-03-01", "u3", "33/Lp14", "Klimata ministrijas pilnvaras."),
        (4, "Grozījumi klimata fonda likumā (44/Lp14), 2.lasījums", "2026-03-01", "u4", "44/Lp14", "Klimata ministrijas fonds."),
        # Sēdes vadība bez numura: 13.11. rutīnā tādi ierindojās Šlesera sarakstā.
        (5, "Par sēdes pārtraukumu", "2026-03-01", "u5", None, "Pārtraukums pirms klimata ministrijas likuma."),
        # Vēl viena tikai-procedūras ķēde ar paša balsi, ko pozīcija NEnosauc — tikai atsevišķajā blokā.
        (6, "Grozījumi klimata nodokļa likumā (55/Lp14), nodošana komisijām", "2026-02-01", "u6", "55/Lp14", "Klimata ministrijas nodoklis."),
    ]
    for vid, motif, day, url, nr, summary in votes:
        db.execute("INSERT INTO saeima_votes (id, motif, vote_date, url, document_nr, summary, topic) VALUES (?,?,?,?,?,?,'Vide')",
                   (vid, motif, day, url, nr, summary))
    for vid, pid in ((1, 1), (2, 1), (3, 1), (4, 2), (5, 1), (6, 1)):  # 44/Lp14 balsoja tikai cits deputāts
        db.execute("INSERT INTO saeima_individual_votes (vote_id, deputy_name, faction, vote, politician_id) VALUES (?, 'x', 'TP', 'Par', ?)",
                   (vid, pid))
    db.execute("UPDATE saeima_votes SET result = 'Noraidīts', result_source = 'agenda_label' WHERE id = 3")
    db.commit()
    db.close()
    cid = store_claim(
        opponent_id=1, topic="Vide", stance="Bija pret klimata ministrijas izveidi.", quote=None, confidence=0.8,
        reasoning="Runā par 33/Lp14 un 44/Lp14 iekļaušanu darba kārtībā.", salience=0.5, document_id=10,
        source_url="https://x/1", stated_at="2026-03-10",
        embedding_bytes=struct.pack(f"{DIM}f", *_axis(0)), db_path=path,
    )
    store_claim(
        opponent_id=1, topic="Vide", stance="Atbalsta stingrākus mežu ciršanas noteikumus.", quote=None, confidence=0.8,
        reasoning="Tests.", salience=0.5, document_id=10, source_url="https://x/2", stated_at="2026-01-10",
        embedding_bytes=struct.pack(f"{DIM}f", *_axis(1)), db_path=path,
    )
    monkeypatch.setattr(src.db, "DB_PATH", path)
    monkeypatch.setattr(vc, "CACHE_PATH", tmp_path / "vec.npz")
    # Viltus embedētājs: viss par klimata ministriju ir pozīcijas virzienā, mežs — perpendikulāri.
    monkeypatch.setattr(vc, "_embed", lambda texts: np.stack([_axis(0) if "limata" in t else _axis(1) for t in texts]))
    return cid


def test_the_bill_the_position_speaks_of_comes_first_and_procedure_stands_apart(env, capsys):
    assert script.main(["1", "--claims", str(env)]) == 0
    out = capsys.readouterr().out
    assert "likumprojekti ar paša nodotu balsi 2" in out  # 11 un 22; 33, 55 un sēdes pārtraukums ir procedūra, 44 nav paša balss
    # 33/Lp14 nosaukts tikai `reasoning` un ir tikai procedūra: virs saraksta, ar abām zīmēm.
    named = next(line for line in out.splitlines() if "1. 33/Lp14" in line)
    assert "NOSAUKTS POZĪCIJĀ" in named and "TIKAI PROCEDŪRA (T14)" in named
    assert out.index("1. 33/Lp14") < out.index("2. 11/Lp14") < out.index("3. 22/Lp14") and "paša balsis: Par×1" in out
    assert "NOSAUKTS" not in out.split("2. 11/Lp14")[1]
    # 55/Lp14 pozīcija nenosauc: rangā tā nav, bet ir zem atzīmes, kas saka, ka tā nav balss pēc būtības.
    merits, procedure = out.split("--- TIKAI PROCEDŪRA (T14)")
    assert "55/Lp14" not in merits and "1. 55/Lp14" in procedure and "tikai nodošana komisijām (procedurāls)" in procedure
    assert "33/Lp14" not in procedure  # nosauktais neatkārtojas
    # 44/Lp14 arī nosaukts, bet paša balss nav — tikai piezīme, ne kandidāts.
    assert "paša nodotas balss nav: 44/Lp14" in out and ". 44/Lp14" not in out
    assert "vote:5" not in out  # sēdes vadība paliek ārā


def test_sitting_day_votes_are_put_next_to_the_older_positions_they_touch(env, capsys):
    assert script.main(["1", "--votes-day", "2026-03-01"]) == 0
    out = capsys.readouterr().out
    assert "likumprojekti ar paša saturisku balsi 2, tikai procedūra 1" in out
    merits, procedure = out.split("TIKAI PROCEDŪRA")
    climate, forest = merits.split("LIKUMPROJEKTS 22/Lp14")
    assert "LIKUMPROJEKTS 11/Lp14" in climate and "33/Lp14" not in merits
    assert climate.index("klimata ministrijas izveidi") < climate.index("mežu ciršanas")
    assert forest.index("mežu ciršanas") < forest.index("klimata ministrijas izveidi")
    # 33/Lp14 tajā dienā tikai nodots komisijām: redzams, bet ar atzīmi un ierakstīto iznākumu.
    assert "LIKUMPROJEKTS 33/Lp14" in procedure
    assert "tikai nodošana komisijām (procedurāls) — iznākums: Noraidīts" in procedure
    assert "FAKTS: balsojums 3 (2026-03-01)" in procedure and "| paša balss: Par" in procedure
    assert "klimata ministrijas izveidi" in procedure
    assert "vote:5" not in out and "44/Lp14" not in out  # sēdes vadība un sveša balss paliek ārā


def test_hunt_preparation_covers_every_voter_and_every_named_sitting_day(env, tmp_path, monkeypatch, capsys):
    """04.12.2026: 39 (deputāts, sēdes diena) pāriem `--votes-day` neviens nepalaida, jo to vajadzēja atcerēties."""
    import src.routine
    monkeypatch.setattr(src.routine, "hunt_scope", lambda db, day: {
        "claim_ids": [env], "politician_ids": [1, 2], "voter_ids": [1, 2], "votes_days": {1: ["2026-03-01"]}})
    out_dir = tmp_path / "hunt"
    assert script.main(["--hunt", "--day", "2026-03-10", "--out", str(out_dir)]) == 0
    assert sorted(p.name for p in out_dir.iterdir()) == ["votes-1.txt", "votes-2.txt", "votesday-1-2026-03-01.txt"]
    assert "LIKUMPROJEKTS 11/Lp14" in (out_dir / "votesday-1-2026-03-01.txt").read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert "balsotāji 2, grupas 1; sēžu dienu saraksti 1" in out and "groups=['G1']" in out

    # Vakara kārta: pēcpusdienas pēdā jau nosaukta pozīcija otrreiz neiet, un jaunas grupas neviens nepārraksta.
    # Bet pozīcija pēdā bez paša balsotāja nozīmē, ka viņa balsojumi nav pārbaudīti.
    evening = tmp_path / "evening"
    for traced_voters, left in (([1], 1), ([1, 2], 0)):
        src.routine.log_hunt_trace(claim_ids=[env], politician_ids=traced_voters, found=0, rejected_candidates=[],
                                   day="2026-03-10", db_path=src.db.DB_PATH)
        out_n = tmp_path / f"evening{left}"
        assert script.main(["--hunt", "--new-only", "--day", "2026-03-10", "--out", str(out_n)]) == 0
        assert f"pozīcijas 0 no 1, balsotāji {left}" in capsys.readouterr().out
    assert script.main(["--hunt", "--new-only", "--day", "2026-03-10", "--out", str(evening)]) == 0
    assert list(evening.iterdir()) == []


def test_brief_skeleton_states_what_each_named_vote_decided_and_quotes_only_the_agendas_outcome(env):
    from src.briefs import generate_daily_brief

    db = get_db(src.db.DB_PATH)
    cols = "id, motif, vote_date, vote_time, url, document_nr, result, result_source, total_par, total_pret, total_atturas"
    db.execute(f"INSERT INTO saeima_votes ({cols}) VALUES "
               "(8, 'Par likumprojekta atzīšanu par steidzamu . Grozījumi klimata likumā (33/Lp14), 1.lasījums', "
               " '2026-03-09', '10:00:00', 'u8', '33/Lp14', 'Pieņemts', 'computed', 60, 30, 1), "
               "(9, 'Grozījumi klimata likumā (33/Lp14), 1.lasījums', "
               " '2026-03-09', '10:05:00', 'u9', '33/Lp14', 'Pieņemts', 'agenda_label', 61, 29, 2), "
               "(10, 'Par Jāņa Bērziņa 15. Saeimas deputāta pilnvaru apstiprināšanu (33/Lp14)', "
               " '2026-03-09', '10:10:00', 'u10', '33/Lp14', NULL, NULL, 90, 0, 0)")
    db.commit()
    db.close()
    brief = generate_daily_brief(db_path=src.db.DB_PATH, date="2026-03-10")  # pozīcija nosauc 33/Lp14 tikai `reasoning`
    block = brief[brief.index("<!-- BALSOJUMU FAKTI (3;"):]
    block = block[: block.index("-->")]
    urgency, reading = (next(line for line in block.splitlines() if f"balsojums {n} " in line) for n in (8, 9))
    # Steidzamības balsojums: lēmums ir priekšteikums; «1.lasījums» nav tas, par ko balsoja; aprēķinātu iznākumu necitē.
    assert "lemts: «Par likumprojekta atzīšanu par steidzamu»" in urgency
    assert "(«1.lasījums» ir punkta posms, ne šis lēmums)" in urgency
    assert "iznākums nav citējams" in urgency and "Pieņemts" not in urgency and "60 par, 30 pret, 1 atturas" in urgency
    assert "lemts: darba kārtības punkts «Grozījumi klimata likumā (33/Lp14), 1.lasījums»" in reading
    assert "iznākums: «Pieņemts» (darba kārtības vārds)" in reading and "61 par, 29 pret, 2 atturas" in reading
    # Kārtas skaitlis «15. Saeimas» nav priekšteikuma beigas (īstais balsojums 8663).
    assert "balsojums 10 (2026-03-09) | lemts: darba kārtības punkts «Par Jāņa Bērziņa 15. Saeimas" in block
    assert "balsojums 3 " not in block  # 01.03. ir ārpus 7 dienu loga
