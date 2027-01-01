"""Likumprojekta lapa → lēmumi: ko nedrīkst uzminēt un ko nedrīkst klusi izlaist.

Pilnais ceļš līdz DB ir `test_ingest_saeima_session.py`; te tikai lapas formas, kādu tajā nav.
"""

import pytest

import scripts.sync_bills_from_titania as sync
from src.db import get_db, init_db
from src.saeima import append_bill_stage, init_saeima_bills, init_saeima_tables, upsert_bill
from src.saeima.bill_sync import (
    missing_decisions, missing_submitter, new_facts, page_decisions, page_facts, write_facts,
)
from src.saeima.votes import _build_name_index


@pytest.fixture
def path(tmp_path):
    path = str(tmp_path / "t.db")
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    return path


def add_vote(path, nr, stage, result, day, motif, linked=True):
    db = get_db(path)
    vote = db.execute("INSERT INTO saeima_votes (motif, vote_date, vote_time, result, url, document_nr) VALUES (?, ?, '10:00:00', ?, ?, ?)",
                      (motif, day, result, f"{nr} {motif}", nr)).lastrowid
    db.commit()
    db.close()
    bill = upsert_bill(path, nr, "x", "Lp" + nr[-2:])
    if linked:
        append_bill_stage(path, bill, stage, result, day, vote_id=vote)


def page(*stages: tuple[str, str, str], tail: str = "") -> str:
    row = lambda label, i: f"<td>{label}</td>" + "".join(f"<td>{s[i]}</td>" for s in stages)  # noqa: E731
    return (f'<table id="mainInfoTable"><tr class="headRowCT">{row("", 0)}</tr><tr class="infoRowCT">{row("Datums", 1)}</tr>'
            f'<tr class="infoRowCT">{row("Rezultāts", 2)}</tr></table>{tail}')


MERGED = ("Ar likumprojektu, kurā likumprojekts ir iekļauts <a href=\"javascript:openSasaiste('1189/Lp14', 'lp')\">")


@pytest.mark.parametrize("html, decisions, problem", [
    (page(("3. lasījums", "18.06.2026", "Iekļauts"), tail=MERGED), [("3.lasījums", "Iekļauts 1189/Lp14", "2026-06-18")], None),
    (page(("Nodošana komis.", "10.09.2026", "Atsaukts")), [("atsaukts", "Atsaukts", "2026-09-10")], None),
    (page(("1. lasījums", "21.12.2026", "Nav izskatāms")), [("1.lasījums", "Nav izskatāms", "2026-12-21")], None),
    (page(("Izsludināts", "01.09.2026", ""), ("Saeimas sēde", "20.08.2026", "Likums")),
     [("otrreizēja caurlūkošana", "Likums", "2026-08-20")], None),
    (page(("Prezidijs", "20.08.2026", "Pieņemts")), [], "nezināma posmu tabulas aile «Prezidijs»"),
    (page(("1. lasījums", "20.08.2026", "Atlikts")), [], "nezināms iznākums «Atlikts»"),
    (page(("3. lasījums", "18.06.2026", "Iekļauts")), [], "nezināms iznākums «Iekļauts»"),
    ("<p>cita lapa</p>", [], "posmu tabula nav atrasta"),
])
def test_page_decisions(html, decisions, problem):
    got, problems = page_decisions(html)
    assert got == decisions
    assert (len(problems) == 1 and problem in problems[0]) if problem else not problems


DAY = "2026-12-17"
READ, SENT = ("1. lasījums", "17.12.2026", "Pieņemts"), ("Nodošana komis.", "17.12.2026", "Nod. kom.")


@pytest.mark.parametrize("stage, result, motif, html, missing", [
    # Balsojums par gaitu nav pats lēmums (111/Lp15, 1552/Lp14: lapā pietrūka 1. lasījuma un nodošanas).
    ("1.lasījums", "Pieņemts", "Par likumprojekta atzīšanu par steidzamu. Grozījums X likumā (1/Lp15), 1.lasījums", page(READ), True),
    ("iesniegts", "Pieņemts", "Par likumprojekta X (1/Lp15), nodošana komisijām iekļaušanu Saeimas sēdes darba kārtībā", page(SENT), True),
    # Vienai komisijai nenodeva, citai nodeva bez balsojuma (1591/Lp14).
    ("iesniegts", "Noraidīts", "Par nodošanu Pilsonības komisijai. X (1/Lp15), nodošana komisijām", page(SENT), True),
    ("iesniegts", "Pieņemts", "Par nodošanu Pilsonības komisijai. X (1/Lp15), nodošana komisijām", page(SENT), False),
    ("1.lasījums", "Pieņemts", "Grozījums X likumā (1/Lp15), 1.lasījums", page(READ), False),
])
def test_procedure_vote_does_not_hide_the_decision(path, stage, result, motif, html, missing):
    want = page_decisions(html)[0] if missing else []
    db = get_db(path)
    planned = missing_decisions(db, "1/Lp15", html, [(stage, DAY, result, motif)], {DAY})  # pirms glabāšanas
    db.close()
    add_vote(path, "1/Lp15", stage, result, DAY, motif)
    db = get_db(path)
    assert (planned[0], missing_decisions(db, "1/Lp15", html)[0]) == (want, want)
    db.close()


def sittings(*rows: tuple[str, str]) -> str:
    """Lēmuma projekta lapa: katra rinda = (sēdes diena, iznākums)."""
    cells = lambda *c: "".join(f"<td>{x}</td>" for x in c)  # noqa: E731
    return ('<table id="mainInfoTable"><tr class="headRowCT">' + cells("Iesniegts", "Saeimas sēde", "Dok. nr.", "Rezultāts") + "</tr>"
            + "".join(f'<tr class="infoRowCT">{cells("01.12.2026", day, "5", result)}</tr>' for day, result in rows) + "</table>")


AGENDA, REFER = "Par iekļaušanu nākamās sēdes darba kārtībā. X (1/Lm15)", "Par nodošanu Ārlietu komisijai. X (1/Lm15)"
SENT_WITHOUT_VOTE = ("iesniegts", "Nod. kom.", DAY)


@pytest.mark.parametrize("votes, result, missing, problem", [
    # Mūsu posma vārds nāk no motīva, lapā ir tikai sēde un iznākums: tas pats lēmums divreiz nedrīkst parādīties.
    ([("tiesneša_amats", "Paziņojums", DAY, "Par iecelšanu (1/Lm15)")], "Paziņojums", [], None),
    ([("procesuāls", "Noraidīts", DAY, AGENDA), ("iesniegts", "Noraidīts", DAY, REFER)], "Noraidīts", [], None),  # 12/Lm15
    ([("Lm14 cits", "Noraidīts", "2026-12-21", "X (1/Lm15)")], "Noraidīts", [], None),  # sēdes turpinājums, 138/P14
    # 1083/Lm14: iekļaut darba kārtībā atteica, bet komisijai nodeva bez balsojuma.
    ([("procesuāls", "Noraidīts", DAY, AGENDA)], "Nodots komisijai:Nodots komisijām: 1. Juridiskā komisija", [SENT_WITHOUT_VOTE], None),
    ([("procesuāls", "Noraidīts", "2026-12-03", AGENDA)], "Atsaukts", [("atsaukts", "Atsaukts", DAY)], None),  # 1124/Lm14
    ([("Lm14 cits", "Noraidīts", DAY, "X (1/Lm15)")], "Pieņemts", [], "mums tajā dienā ir «noraidīts»"),
    ([("procesuāls", "Pieņemts", DAY, AGENDA)], "Pieņemts", [("Lm14 cits", "Pieņemts", DAY)], None),  # 9/Lm15
    ([], "Iekļauts nākamās sēdes darba kārtībā:-", [], "balsojuma par gaitu DB nav"),
    ([], "Atlikts", [], "nezināms iznākums «Atlikts»"),
    ([], "", [], None),  # sēde tikai plānota
])
def test_decisions_of_other_documents(path, votes, result, missing, problem):
    bill = upsert_bill(path, "1/Lm15", "X", "Lm15")
    db = get_db(path)
    db.execute("INSERT INTO saeima_votes (motif, vote_date, url) VALUES ('Reģistrācija', ?, 'r')", (DAY,))
    db.commit()
    for i, (stage, outcome, day, motif) in enumerate(votes):
        vote = db.execute("INSERT INTO saeima_votes (motif, vote_date, url, document_nr) VALUES (?, ?, ?, '1/Lm15')", (motif, day, str(i))).lastrowid
        db.commit()
        append_bill_stage(path, bill, stage, outcome, day, vote_id=vote)
    got, problems, _ = missing_decisions(db, "1/Lm15", sittings(("17.12.2026", result)))
    db.close()
    assert got == missing
    assert (len(problems) == 1 and problem in problems[0]) if problem else not problems


def facts_page(committee="", co="", referent="", due="", label="Atbildīgā komisija") -> str:
    """Aile «2. lasījums» ar termiņu un lauki zem tabulas; tukša vērtība = lauka lapā nav."""
    field = lambda name, value: f"<font>{name}: </font>{value}&nbsp;&nbsp;" if value else ""  # noqa: E731
    row = lambda kind, *c: f'<tr class="{kind}">' + "".join(f"<td>{x}</td>" for x in c) + "</tr>"  # noqa: E731
    return ('<table id="mainInfoTable">' + row("headRowCT", "", "Iesniegts", "2. lasījums") + row("infoRowCT", "Datums", "02.12.2026", "")
            + row("infoRowCT", "Termiņš", "", due) + "</table>"
            + field(label, committee) + field("Līdzatbildīgās komisijas", co) + field("Referents", referent))


LAW, ECONOMY = "Juridiskā komisija", "Tautsaimniecības, agrārās, vides un reģionālās politikas komisija"


@pytest.mark.parametrize("fields, committees, due, problem", [
    ({}, [], None, None),
    # Komatus satur arī paši nosaukumi.
    ({"committee": ECONOMY, "co": f"{LAW}, {ECONOMY}"},
     [("atbildīgā", ECONOMY), ("līdzatbildīgā", LAW), ("līdzatbildīgā", ECONOMY)], None, None),
    ({"committee": "Kosmosa komisija"}, [], None, "nezināma komisija «Kosmosa komisija»"),
    ({"committee": f"{LAW} un vēl kas"}, [], None, "nezināma komisija"),
    ({"committee": LAW, "label": "Vadošā komisija"}, [], None, "nezināms lauks «Vadošā komisija»"),
    ({"due": "<span>Priekšlikumi līdz</span><br>&nbsp;20.02.2027"}, [], "2027-02-20", None),
    ({"due": "17.12.2026<br>14:02"}, [], "2026-12-17 14:02", None),
    ({"due": "piecas dienas"}, [], None, "nesaprasts termiņš «piecas dienas»"),
])
def test_page_facts(fields, committees, due, problem):
    facts, problems = page_facts(facts_page(**fields))
    assert (sorted(facts["committees"]), facts["deadlines"].get("2.lasījums")) == (sorted(committees), due)
    assert (len(problems) == 1 and problem in problems[0]) if problem else not problems


def test_committees_named_only_in_the_outcome():
    """1083/Lm14: līdzatbildīgā komisija ir tikai iznākuma tekstā, ne laukā."""
    html = sittings(("17.12.2026", f"Nodots komisijai:Nodots komisijām: 1. {ECONOMY} (atbildīgā) 2. {LAW} (līdzatbildīgā)"))
    facts, problems = page_facts(html + f"<font>Atbildīgā komisija: </font>{ECONOMY}")
    assert (facts["committees"], problems) == ({("atbildīgā", ECONOMY), ("līdzatbildīgā", LAW)}, [])


def test_facts_follow_the_newest_page_but_never_vanish_silently(path):
    """Komisiju maina un termiņu pagarina: der jaunākā lapa. Pazudis lauks var būt mainīta lapa (T12, T19)."""
    upsert_bill(path, "1/Lp15", "X", "Lp15")
    db = get_db(path)
    db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'Anna Liepa', 'JV')")
    db.commit()
    index = _build_name_index(path)

    def read(read_at, accept=False, **fields):
        facts, changes, problems = new_facts(db, "1/Lp15", facts_page(**fields), index, read_at, accept)
        write_facts(path, "1/Lp15", facts, index)
        row = db.execute("SELECT referent_id, (SELECT GROUP_CONCAT(name) FROM saeima_bill_committees), "
                         "(SELECT GROUP_CONCAT(due) FROM saeima_bill_deadlines), page_read_at FROM saeima_bills").fetchone()
        return tuple(row), len(changes), problems

    assert read("2026-12-01", committee=LAW, referent="Liepa Anna", due="10.01.2027") == ((1, LAW, "2027-01-10", "2026-12-01"), 4, [])
    changed = (1, ECONOMY, "2027-02-10", "2026-12-20")
    assert read("2026-12-20", committee=ECONOMY, referent="Liepa Anna", due="10.02.2027") == (changed, 2, [])
    assert read("2026-12-01", committee=LAW, due="10.01.2027") == (changed, 0, [])  # vecas sēdes mape
    row, changes, problems = read("2026-12-28")
    assert (row[:3], changes, len(problems)) == (changed[:3], 0, 3)
    assert read("2026-12-29", accept=True) == ((None, None, None, "2026-12-29"), 3, [])
    db.close()


def test_what_cannot_be_written_is_named(path):
    """Klusi izlaists lēmums vai iesniedzējs = lapa ir nepareiza, un neviens to nezina."""
    add_vote(path, "1/Lp15", "", "Pieņemts", DAY, "Grozījums X likumā", linked=False)
    db = get_db(path)
    db.execute("INSERT INTO tracked_politicians (id, name, party) VALUES (1, 'Anna Liepa', 'JV')")
    db.execute("UPDATE saeima_bills SET institutional_submitter = 'Ministru kabinets'")
    db.commit()
    index = _build_name_index(path)
    who = lambda names: missing_submitter(db, "1/Lp15", f"<a>Iesniedzēji: </a>{names}</div>", index)  # noqa: E731
    problems = [
        *missing_decisions(db, "1/Lp15", page(("1. lasījums", "03.12.2026", "Pieņemts")))[1],
        *missing_decisions(db, "1/Lp15", page(READ))[1],
        *who("Liepa Anna")[2],
        *who("Liepa Anna, Svešs Uldis")[2],
    ]
    db.close()
    assert problems == [
        "2026-12-03 1.lasījums «Pieņemts»: šīs dienas sēde DB nav ielādēta",
        "2026-12-17 1.lasījums «Pieņemts»: tajā dienā ir balsojums bez skaidra posma",
        "DB iesniedzējs Ministru kabinets, lapā Anna Liepa",
        "nesasaistīts iesniedzējs 'Uldis Svešs'",
    ]


def test_law_stored_as_unfinished_is_reported(path):
    """1484 un 1495/Lp14 (2026-12-28): steidzama likuma 2. lasījums DB bija «Pieņemts», un likums rādījās «procesā»."""
    law = page(("2. lasījums", "20.08.2026", "Likums"))
    returned = page(("3. lasījums", "20.08.2026", "Likums"), ("Izsludināts", "", ""), ("Prezidijs", "27.08.2026", "Nod. kom."))
    for nr, stage in (("1484/Lp14", "2.lasījums"), ("1019/Lp14", "3.lasījums")):
        append_bill_stage(path, upsert_bill(path, nr, "x", "Lp14"), stage, "Pieņemts", "2026-08-20")
    append_bill_stage(path, upsert_bill(path, "1019/Lp14", "x", "Lp14"), "otrreizēja caurlūkošana", "Nod. kom.", "2026-08-27")
    db = get_db(path)
    problems = [missing_decisions(db, nr, html)[1] for nr, html in (("1484/Lp14", law), ("1019/Lp14", returned))]
    db.close()
    assert problems == [["2026-08-20 2.lasījums: titania «Likums», mums likumprojekts ir «procesā»"], []]


def test_sync_replaces_a_submitter_only_when_every_name_is_known(path, tmp_path, monkeypatch, capsys):
    """`--fix-submitter` ar vienu nepazīstamu vārdu lapā izdzēsa visus iesniedzējus un ziņoja «piemērots»."""
    bill = upsert_bill(path, "1/Lp15", "Grozījums X likumā", "Lp15")
    db = get_db(path)
    db.executemany("INSERT INTO tracked_politicians (id, name, party) VALUES (?, ?, 'JV')", [(1, "Anna Liepa"), (2, "Vita Kalna")])
    db.execute("INSERT INTO saeima_bill_politicians (id, bill_id, politician_id, role, created_at) VALUES (7, ?, 2, 'submitter', '2026-04-27')", (bill,))
    db.execute("UPDATE saeima_bills SET summary = 'Apraksts.', topic = 'Mežsaimniecība'")
    db.commit()
    db.close()

    def run(names, rollback, *extra):
        (tmp_path / "1_Lp15_doc.html").write_text(page(("Iesniegts", "02.12.2026", "")) + f"<a>Iesniedzēji: </a>{names}</div>", encoding="utf-8")
        monkeypatch.setattr("sys.argv", ["sync", "--db", path, "--html", str(tmp_path), "--rollback", str(tmp_path / rollback),
                                         "--fix-submitter", "1/Lp15", *extra])
        code = sync.main()
        db = get_db(path)
        rows = [tuple(r) for r in db.execute("SELECT id, politician_id, created_at FROM saeima_bill_politicians")]
        db.close()
        return code, rows, "".join(capsys.readouterr())

    def facts():
        db = get_db(path)
        rows = [*db.execute("SELECT submitted_on, page_read_at IS NULL FROM saeima_bills").fetchall(),
                *db.execute("SELECT role, name FROM saeima_bill_committees").fetchall()]
        db.close()
        return [tuple(r) for r in rows]

    before = [(7, 2, "2026-04-27")]
    names = lambda who: f"{who}</div><font>Atbildīgā komisija: </font>Juridiskā komisija"  # noqa: E731
    nothing_read = facts()
    for extra in ([], ["--apply"]):
        code, rows, out = run(names("Liepa Anna, Svešs Uldis"), "a.sql", *extra)
        assert (code, rows) == (1, before) and "1/Lp15: iesniedzējs NAV aizstāts" in out, out
    assert facts() == [("2026-12-02", 0), ("atbildīgā", "Juridiskā komisija")]
    assert run("Liepa Anna", "a.sql")[0] == 2  # cits plāns ar to pašu failu
    run("Liepa Anna", "b.sql")
    assert [r[1] for r in run("Liepa Anna", "b.sql", "--apply")[1]] == [1]
    db = get_db(path)
    db.executescript((tmp_path / "b.sql").read_text(encoding="utf-8"))
    assert [tuple(r) for r in db.execute("SELECT id, politician_id, created_at FROM saeima_bill_politicians")] == before
    db.executescript((tmp_path / "a.sql").read_text(encoding="utf-8"))
    db.close()
    assert facts() == nothing_read
