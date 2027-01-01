"""Saeimas sēdes ielāde no lapu ievākšanas līdz pozīcijām, viss caur `main()`.

Kļūmes, ko ķer: balsojums, ko redz tikai viena darba kārtības forma vai tikai
`getTechDKP`, pazūd klusi (T8); balsojums tiek glabāts bez kopsavilkuma vai ar
nesasaistītu deputātu; nākamajā dienā tukša titania padara sēdi neielādējamu;
pārbalsojot tā pati saite rāda jauno balsojumu, un pirmais mēģinājums pazūd vai
dabū otrā iznākumu; pārtraukta glabāšana atstāj balsojumu bez pozīcijām vai posma;
otrs skrējiens dubulto rindas. Lēmums bez balsojuma (projekts nodots komisijai, prezidents
atdevis likumu) DB nenonāk, un atdotais paliek «kļuvis par likumu» (1030/Lp14, 2026-10).

Lapas ir sintētiskas, bet ar īstajām formām (34 argumentu `drawDKP_*`,
`addVotesLink`, `voteFullListByNames` ar U+FFFD atdalītāju).
"""

from __future__ import annotations

import json
import shutil
from urllib.parse import quote

import pytest

import scripts.ingest_saeima_session as ingest
from src.db import get_db, init_db
from src.saeima import append_bill_stage, init_saeima_bills, init_saeima_tables, upsert_bill
from src.saeima.convocation import base_url, bill_document_url
from src.saeima.topics import record_decision

BASE = base_url()
DAY = "2026-12-17"
UUID = "08ed4243-1a91-4a58-8865-a79021f151ad"
DEPUTIES = ["Anna Liepa", "Jānis Ozols", "Vita Kalna"]


def _hex(n: int) -> str:
    return f"{n:032X}"


def _guid(n: int) -> str:
    return f"00000000-0000-0000-0000-{n:012d}"


def _row(title, nr, unid, *, sub="", label="", voted=False, tech=False, fn="drawDKP_Pr") -> str:
    a = [""] * 34
    a[2], a[3], a[5], a[6] = quote(title), nr, unid, sub
    a[8] = f"<b>{label}</b>" if label else ""
    a[14], a[28], a[29] = "17.12.2026", "0#0#0" if voted else "", "1" if tech else "0"
    return f"{fn}(" + ",".join(f'"{x}"' for x in a) + ");"


def _vote_page(motif, time, ballots, date="17.12.2026") -> str:
    names = ",".join(
        f'"{i}.�{quote(d)}�JV�{b}"' for i, (d, b) in enumerate(zip(DEPUTIES, ballots, strict=True), 1))
    par, pret, att = (ballots.count(x) for x in ("Par", "Pret", "Atturas"))
    return (f'<div>par {par}, pret {pret}, atturas {att}</div><span>Datums: </span><b>{date} {time} </b>'
            f"<span>Balsošanas motīvs: </span><b>{motif}</b>"
            f"<script>var voteFullListByNames=[{names}];</script>")


REFERRAL = "Grozījumi Meža likumā (1/Lp15), nodošana komisijām"
AMENDMENT = "Par priekšlikumu Nr.1. Grozījumi Ceļu likumā (2/Lp15), 2.lasījums, steidzams"
READING = "Grozījumi Ceļu likumā (2/Lp15), 2.lasījums, steidzams"
REQUEST = "Deputātu pieprasījums satiksmes ministram (1/P15)"

T_REG, T_REF, T_AM1, T_AM, T_READ, T_REQ = "09:00:00", "09:10:00", "09:55:00", "10:00:00", "10:05:00", "11:00:00"
VOTE_PAGES = {
    1: _vote_page("Deputātu klātbūtnes reģistrācija", T_REG, ["Reģistrējies"] * 3),
    2: _vote_page(REFERRAL, T_REF, ["Par", "Par", "Nebalsoja"]),
    3: _vote_page(AMENDMENT, T_AM, ["Pret", "Par", "Pret"]),
    4: _vote_page(READING, T_READ, ["Par", "Par", "Atturas"]),
    5: _vote_page(REQUEST, T_REQ, ["Pret", "Pret", "Par"]),
}


def _request_pages(n: int, nr: str) -> dict[str, str]:
    """Pieprasījuma lapas: grupa «Saeimas sēde I» nodod komisijai, «II» lemj, «III» ir tikai plānota. Burti ir entītijas."""
    url = bill_document_url(nr)
    row = lambda kind, *cells: f'<tr class="{kind}">' + "".join(f"<td{c}</td>" for c in cells) + "</tr>"  # noqa: E731
    return {
        url: f'dvRow_LPView("statuss","Nosaukums","{nr}","{_hex(900 + n)}","");',
        f"{url.split('/webSasaiste')[0]}/0/{_hex(900 + n)}?OpenDocument": '<table id="mainInfoTable">'
            + row("headRowCTtop", ">", *(f" colspan=3>Saeimas&nbsp;s&#275;de&nbsp;{x}" for x in ("I", "II", "III")))
            + row("headRowCT", ">Iesniegts", *([">Datums", ">Dok.&nbsp;nr.", ">Rezult&#257;ts"] * 3))
            + row("infoRowCT", ">10.12.2026", f">{TODAY}", ">54", ">Nodots Piepras&#299;jumu komisijai",
                  f">{TODAY}", ">54A", ">Noraid&#299;ts", ">07.01.2027", ">", ">&nbsp;")
            + "</table><font color=#900000>Atbild&#299;g&#257; komisija: </font>Piepras&#299;jumu komisija</div>",
    }


def _bill_pages(n: int, nr: str, submitter: str, *stages: tuple[str, str, str], tail: str = "", due: str = "") -> dict[str, str]:
    """Likumprojekta divas lapas; `stages` = (aile, datums, iznākums), `due` = pēdējās ailes termiņš."""
    url = bill_document_url(nr)
    deadline = f'<tr class="infoRowCT"><td>Termiņš</td>{"<td></td>" * (len(stages) - 1)}<td>{due}</td></tr>'
    cells = lambda label, i: f"<td>{label}</td>" + "".join(f"<td>{s[i]}</td>" for s in stages)  # noqa: E731
    return {
        url: f'dvRow_LPView("statuss","Nosaukums","{nr}","{_hex(900 + n)}","");',
        f"{url.split('/webSasaiste')[0]}/0/{_hex(900 + n)}?OpenDocument":
            f'<table id="mainInfoTable"><tr class="headRowCT">{cells("", 0)}</tr><tr class="infoRowCT">{cells("Datums", 1)}'
            f'</tr><tr class="infoRowCT">{cells("Rezultāts", 2)}</tr>{deadline}</table>{tail}'
            f"<font color=#900000>Iesniedzēji: </font>{submitter}</div>",
    }


TODAY = "17.12.2026"
BILL_PAGES = (
    _bill_pages(1, "1/Lp15", "Liepa Anna, Ozols Jānis", ("Iesniegts", "10.12.2026", ""), ("Nodošana komis.", TODAY, "Nod. kom."))
    | _bill_pages(2, "2/Lp15", "Ministru kabinets", ("Iesniegts", "10.12.2026", ""), ("2. lasījums", TODAY, "Likums"),
                  ("Izsludināts", "", ""))
    # Balsojuma nav: nodots komisijai bez balsošanas.
    | _bill_pages(3, "3/Lp15", "Valsts prezidents", ("Iesniegts", "10.12.2026", ""), ("Nodošana komis.", TODAY, "Nod. kom."),
                  ("2. lasījums", "", ""), due="<span>Priekšlikumi līdz</span><br>&nbsp;20.02.2027", tail=(
                      "<div><img src='x'>&nbsp;Atbildīgā komisija: <div style='x'>Budžeta un finanšu (nodokļu) komisija</div></div>"
                      "<div><font>Referents: </font>Kalna Vita&nbsp;&nbsp;"))
    | _request_pages(5, "1/P15")
    # Darba kārtībā nav: prezidents likumu atdevis; nodošanu komisijai titania te sauc par «Pieņemts».
    | _bill_pages(9, "9/Lp15", "Kalna Vita", ("Iesniegts", "03.12.2026", ""), ("3. lasījums", "10.12.2026", "Likums"), ("Izsludināts", "", ""),
                  ("Prezidijs", TODAY, "Pieņemts"), ("Saeimas sēde", "", ""))
)

FIRST_ATTEMPT = _vote_page(AMENDMENT, T_AM1, ["Par", "Par", "Pret"])  # pēc tam pārbalsots


def _titania() -> dict[str, str]:
    """URL → lapa sēdes dienā. Reģistrācija ir tikai dzīvajā formā, priekšlikums tikai `getTechDKP`."""
    def rows(unid):
        return "\n".join([
            _row("Grozījumi Meža likumā", "1/Lp15", unid(2), sub="Deput&#257;ti Anna Liepa, J&#257;nis Ozols",
                 label="Nod. kom.", voted=True),
            _row("Grozījumi Ceļu likumā", "2/Lp15", unid(4), sub="Ministru kabinets", label="Likums",
                 voted=True, tech=True),
            _row("Deputātu pieprasījums satiksmes ministram", "1/P15", unid(5), sub="Deput&#257;ti Vita Kalna",
                 label="Noraid&#299;ts", voted=True),
            _row("Par valsts budžetu", "3/Lp15", unid(9), sub="Valsts Prezidents"),
        ])
    links = "\n".join(f'addVotesLink("{_hex(n)}","{_hex(100 + n)}","0","0","0");' for n in (2, 4, 5))
    amendment = _row("Par priekšlikumu Nr.1", "", _guid(3), voted=True)
    pages = {
        f"{BASE}/DK?ReadForm&calendar=1":
            f'dCC("1","2026","12","10 / 17","1","5","{UUID}"); dCC("2","2026","12","10","1","5","{_guid(77)}");',
        f"{BASE}/DK?ReadForm&nr={UUID}": rows(_hex) + links,
        f"{BASE}/DK?ReadForm&actual=1":
            f'var actualXML_DkId="{UUID}";' + rows(_guid)
            + _row("Deputātu klātbūtnes reģistrācija", "", _guid(1), voted=True, fn="drawDKP_UT"),
        f"{BASE}/getTechDKP?OpenAgent&dkp={_hex(4)}&tLevel=1": amendment,
        f"{BASE}/getTechDKP?OpenAgent&dkp={_guid(4)}&tLevel=1&actual=1": amendment,
    }
    for n, page in VOTE_PAGES.items():
        pages[f"{BASE}/Voting?ReadForm&parentID={_guid(n)}"] = page
        pages[f"{BASE}/0/{_hex(100 + n)}?OpenDocument"] = page
    return pages | BILL_PAGES


def _archived() -> dict[str, str]:
    """Nākamā diena: dzīvas sēdes nav, dzīvās saites ir tukšas, `nr=` lapā viss."""
    pages = {url: page for url, page in _titania().items() if "actual=1" not in url and "parentID=" not in url}
    pages[f"{BASE}/DK?ReadForm&actual=1"] = 'var actualXML_DkId="";'
    pages[f"{BASE}/getTechDKP?OpenAgent&dkp={_hex(4)}&tLevel=1"] = (
        _row("Par priekšlikumu Nr.1", "", _hex(3), voted=True)
        + "".join(f'addVotesLink("{_hex(3)}","{_hex(n)}","0","0","0");' for n in (103, 203)))  # titania: jaunākais pirmais
    pages[f"{BASE}/0/{_hex(203)}?OpenDocument"] = FIRST_ATTEMPT
    return pages


ONLY = " Šis balsojums izšķīra tikai "
SUMMARIES = {
    f"{DAY} {T_REF}": {"summary": "Mežu īpašnieki varētu cirst kokus bez papildu atļaujas." + ONLY
                       + "to, vai projektu nodot izskatīšanai komisijā."},
    f"{DAY} {T_AM}": {"summary": "Priekšlikumu Nr. 1 iesniedza opozīcija: ātruma ierobežojums ciematos būtu 30 km/h."
                      + ONLY + "šo priekšlikumu."},
    f"{DAY} {T_READ}": {"summary": "Autovadītājiem par ātruma pārsniegšanu ciematos būs lielāks naudas sods."},
    f"{DAY} {T_REQ}": {"summary": "Deputātu pieprasījums satiksmes ministram skaidrot ceļu remonta kavēšanos."
                       " Saeima to noraidīja (1:2)."},
    "3/Lp15": {"summary": "Valdībai katru mēnesi būtu jāpublicē, kā izlietots valsts budžets."},  # balsojuma nebija
}


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = str(tmp_path / "saeima.db")
    monkeypatch.setattr("src.db.DB_PATH", path)
    monkeypatch.setattr(ingest, "ensure_embeddings_live", lambda: None)
    monkeypatch.setattr(ingest, "RETRY_PAUSE", 0)
    init_db(path)
    init_saeima_tables(path)
    init_saeima_bills(path)
    db = get_db(path)
    db.executemany("INSERT INTO tracked_politicians (id, name, party) VALUES (?, ?, 'JV')",
                   list(enumerate(DEPUTIES, 1)))
    db.commit()
    db.close()
    law = upsert_bill(path, "9/Lp15", "Grozījumi Ostu likumā", "Lp15")
    append_bill_stage(path, law, "3.lasījums", "Likums", "2026-12-10")
    db = get_db(path)
    record_decision(db, "1/Lp15", "Mežsaimniecība", method="human", model=None, confidence=1, input_hash="")
    db.close()
    return path


def _state(path) -> dict:
    """Viss, ko ielāde drīkst mainīt."""
    db = get_db(path)
    try:
        q = lambda sql: [tuple(r) for r in db.execute(sql)]  # noqa: E731
        return {
            "votes": q("SELECT v.vote_time, v.document_nr, v.result, v.result_source, b.document_nr, s.stage_name,"
                       " s.stage_result FROM saeima_votes v LEFT JOIN saeima_bills b ON b.id = v.bill_id"
                       " LEFT JOIN saeima_bill_stages s ON s.vote_id = v.id ORDER BY v.vote_time, s.id"),
            "claims": q("SELECT v.vote_time, c.opponent_id, c.stance FROM claims c JOIN saeima_votes v"
                        " ON v.url = c.source_url ORDER BY 1, 2"),
            "ballots": q("SELECT COUNT(*) FROM saeima_individual_votes")[0][0],
            "bills": q("SELECT document_nr, institutional_submitter, current_stage, current_status,"
                       " (SELECT COUNT(*) FROM saeima_bill_politicians p WHERE p.bill_id = b.id)"
                       " FROM saeima_bills b ORDER BY document_nr"),
            "texts": q("SELECT document_nr, summary, topic FROM saeima_bills WHERE bill_type = 'Lp15' ORDER BY 1"),
            "decisions": q("SELECT b.document_nr, s.stage_name, s.stage_result, s.stage_date FROM saeima_bill_stages s"
                           " JOIN saeima_bills b ON b.id = s.bill_id WHERE s.stage_kind = 'decision' ORDER BY 1"),
            "facts": q("SELECT b.document_nr, b.submitted_on, b.referent, b.referent_id, c.name, d.stage_name, d.due"
                       " FROM saeima_bills b LEFT JOIN saeima_bill_committees c ON c.bill_id = b.id"
                       " LEFT JOIN saeima_bill_deadlines d ON d.bill_id = b.id"
                       " WHERE b.page_read_at IS NOT NULL ORDER BY 1"),
        }
    finally:
        db.close()


def test_sitting_is_captured_once_and_stored_completely_or_not_at_all(db_path, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "sede"
    summaries = folder / "summaries.json"
    titania = _titania()
    monkeypatch.setattr(ingest, "_fetch", lambda url: titania[url])
    empty = _state(db_path)

    def store(*extra, sitting=folder) -> tuple[int, str]:
        capsys.readouterr()
        code = ingest.main(["store", "--dir", str(sitting), "--db", db_path, *extra])
        return code, capsys.readouterr().out

    def write(entries):
        summaries.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")

    # Datums, kura kalendārā nav, ir STOP, ne tukša diena.
    assert ingest.main(["fetch", "--date", "2026-12-16", "--dir", str(folder)]) == 2
    assert not folder.exists()

    # Viena balsojuma lapa neatveras: ievākšana ir nepilnīga, un glabāšana to nepieņem.
    broken = f"{BASE}/Voting?ReadForm&parentID={_guid(4)}"
    page = titania.pop(broken)
    amendment = f"{BASE}/Voting?ReadForm&parentID={_guid(3)}"
    titania[amendment] = FIRST_ATTEMPT
    assert ingest.main(["fetch", "--date", DAY, "--dir", str(folder)]) == 2
    write(SUMMARIES)
    code, out = store("--apply")
    assert code == 1 and "skrējiens ir nepilnīgs" in out
    assert _state(db_path) == empty
    titania[broken] = page
    titania[amendment] = VOTE_PAGES[3]

    assert ingest.main(["fetch", "--date", DAY, "--dir", str(folder)]) == 0

    # Nākamajā dienā titania neatdod neko; tālāk strādā tikai saglabātais.
    titania.clear()

    # Katrs trūkstošais kopsavilkums, arī pieprasījuma, aptur visu.
    summaries.unlink()
    code, out = store("--apply")
    assert code == 1
    assert "bez kopsavilkuma: 4 no 5" in out and "(1/P15)" in out
    write({k: v for k, v in SUMMARIES.items() if T_REQ not in k})
    code, out = store("--apply")
    assert code == 1 and "bez kopsavilkuma: 1 no 5" in out
    assert _state(db_path) == empty
    write(SUMMARIES)

    # Nesasaistīts deputāts aptur visu.
    db = get_db(db_path)
    db.execute("UPDATE tracked_politicians SET name = 'Vita Cita' WHERE id = 3")
    db.commit()
    code, out = store("--apply")
    assert code == 1 and "nesasaistīts deputāts 'Vita Kalna'" in out
    assert _state(db_path) == empty
    db.execute("UPDATE tracked_politicians SET name = 'Vita Kalna' WHERE id = 3")
    db.commit()
    db.close()

    # Bez --apply: tikai pārbaude. Projektam bez balsojuma aprakstu raksta aģents.
    write({k: v for k, v in SUMMARIES.items() if k != "3/Lp15"})
    assert "NEPABEIGTS 3/Lp15: nav apraksta" in store()[1]
    write(SUMMARIES)
    code, out = store()
    assert "STOP: 0" in out and "nav apraksta" not in out, out
    assert "balsojumi: 5" in out
    assert f"3/Lp15: {DAY} iesniegts «Nod. kom.»" in out and "1/Lp15:" not in out  # pēdējam ir balsojums
    assert _state(db_path) == empty

    # Pārbalsotā pirmais mēģinājums vēl nav glabājams: tā saite jau rāda jauno balsojumu.
    code, out = store("--apply")
    assert code == 1 and f"NEPABEIGTS {DAY} {T_AM1}: pārbalsots" in out and out.count("NEPABEIGTS") == 1, out
    done = _state(db_path)
    assert done["votes"] == [
        (T_REG, None, None, None, None, None, None),
        (T_REF, "1/Lp15", "Nod. kom.", "agenda_label", "1/Lp15", "iesniegts", "Nod. kom."),
        (T_AM, "2/Lp15", "Noraidīts", "computed", "2/Lp15", "2.lasījums priekšlikums", "Noraidīts"),
        (T_READ, "2/Lp15", "Likums", "agenda_label", "2/Lp15", "2.lasījums", "Likums"),
        (T_REQ, "1/P15", "Noraidīts", "agenda_label", "1/P15", "paziņojuma_balsojums", "Noraidīts"),
    ]
    assert [(t, pid) for t, pid, _ in done["claims"]] == [
        (t, pid) for t in (T_REF, T_AM, T_READ, T_REQ) for pid in (1, 2, 3)]
    assert done["claims"][-1][2].startswith("Atbalsta: ")
    assert done["ballots"] == 15
    assert done["bills"] == [
        ("1/Lp15", None, "iesniegts", "procesā", 2),
        ("1/P15", None, "paziņojuma_balsojums", "noraidīts", 1),
        ("2/Lp15", "Ministru kabinets", "2.lasījums", "pieņemts", 0),
        ("3/Lp15", "Valsts prezidents", "iesniegts", "procesā", 0),
        ("9/Lp15", None, "otrreizēja caurlūkošana", "procesā", 1),
    ]
    # Projekta apraksts ir satura balsojuma teksts bez «Šis balsojums izšķīra …»; tēma — tikai izlemta.
    assert done["texts"] == [
        ("1/Lp15", "Mežu īpašnieki varētu cirst kokus bez papildu atļaujas.", "Mežsaimniecība"),
        ("2/Lp15", "Autovadītājiem par ātruma pārsniegšanu ciematos būs lielāks naudas sods.", None),
        ("3/Lp15", SUMMARIES["3/Lp15"]["summary"], None),
        ("9/Lp15", None, None),  # nav šīs sēdes darba kārtībā
    ]
    # Komisija, referents un termiņš no lapas; aile bez satura paliek tukša.
    assert done["facts"] == [
        ("1/Lp15", "2026-12-10", None, None, None, None, None),
        ("1/P15", "2026-12-10", None, None, "Pieprasījumu komisija", None, None),
        ("2/Lp15", "2026-12-10", None, None, None, None, None),
        ("3/Lp15", "2026-12-10", "Vita Kalna", 3, "Budžeta un finanšu (nodokļu) komisija", "2.lasījums", "2027-02-20"),
        ("9/Lp15", "2026-12-03", None, None, None, None, None),
    ]
    # Pieprasījums: nodots komisijai bez balsojuma, tajā pašā dienā noraidīts ar balsojumu; plānotā III sēde nav lēmums.
    assert done["decisions"] == [("1/P15", "iesniegts", "Nod. kom.", DAY),
                                 ("3/Lp15", "iesniegts", "Nod. kom.", DAY),
                                 ("9/Lp15", "otrreizēja caurlūkošana", "Nod. kom.", DAY)]

    store("--apply")
    assert _state(db_path) == done

    # Pārbalso balsojumu, kas jau ir DB ar to pašu dzīvo saiti: jaunais gaida savu saiti.
    later = tmp_path / "velak"
    shutil.copytree(folder, later)
    titania.update(_titania())
    titania[amendment] = _vote_page(AMENDMENT, "10:02:00", ["Par", "Par", "Par"])
    assert ingest.main(["fetch", "--date", DAY, "--dir", str(later)]) == 0
    code, out = store("--apply", sitting=later)
    assert code == 1 and f"NEPABEIGTS {DAY} 10:02:00: pārbalsots" in out, out
    assert _state(db_path) == done
    titania.clear()

    # Pārtraukta glabāšana: balsojums ir, daļas pozīciju un posma nav.
    db = get_db(db_path)
    db.execute("DELETE FROM claims WHERE opponent_id = 2 AND source_url ="
               " (SELECT url FROM saeima_votes WHERE vote_time = ?)", (T_READ,))
    db.execute("DELETE FROM saeima_bill_stages WHERE vote_id ="
               " (SELECT id FROM saeima_votes WHERE vote_time = ?)", (T_READ,))
    db.commit()
    db.close()
    code, out = store()
    assert code == 1 and "nepilni balsojumi 1 | bez posma vai dokumenta saites 1" in out, out
    assert _state(db_path) != done
    store("--apply")
    assert _state(db_path) == done

    # Nākamajā dienā darba kārtībā abiem mēģinājumiem ir pastāvīgā saite.
    titania.update(_archived())
    assert ingest.main(["fetch", "--date", DAY, "--dir", str(folder)]) == 0
    first = {"summary": SUMMARIES[f"{DAY} {T_AM}"]["summary"]}
    write(SUMMARIES | {f"{DAY} {T_AM1}": first})
    code, out = store("--apply")
    assert code == 1 and f"pārbalsots {T_AM}" in out
    assert _state(db_path) == done
    write(SUMMARIES | {f"{DAY} {T_AM1}": first | {"result": "none", "reason": "pārbalsots"}})
    code, out = store("--apply")
    assert code == 0, out
    final = _state(db_path)
    attempt = (T_AM1, "2/Lp15", None, None, "2/Lp15", "2.lasījums priekšlikums", None)
    assert sorted(final["votes"], key=lambda r: r[0]) == sorted([*done["votes"], attempt], key=lambda r: r[0])
    assert len(final["claims"]) == len(done["claims"]) + 3
    assert final["bills"] == done["bills"]
    assert store("--apply")[0] == 0
    code, out = store()
    assert code == 0 and "DB balsojumi 6, mapē 6, trūkst 0" in out
    assert _state(db_path) == final


def test_vote_no_run_could_read_is_reported_and_other_dates_do_not_hide_it(db_path, tmp_path, monkeypatch, capsys):
    """Nepilnīgu skrējienu nedrīkst aizsegt vēlāks tīrs skrējiens, arī citam datumam."""
    folder = tmp_path / "sede"
    titania = _titania()
    monkeypatch.setattr(ingest, "_fetch", lambda url: titania[url])
    other = f"{BASE}/0/{_hex(150)}?OpenDocument"
    other_day = {
        f"{BASE}/DK?ReadForm&nr={_guid(77)}":
            _row("Deputātu klātbūtnes reģistrācija", "", _hex(50), voted=True, fn="drawDKP_UT")
            + f'addVotesLink("{_hex(50)}","{_hex(150)}","0","0","0");',
        other: _vote_page("Deputātu klātbūtnes reģistrācija", T_REG, ["Reģistrējies"] * 3, date="10.12.2026"),
    }

    def store() -> tuple[int, str]:
        capsys.readouterr()
        code = ingest.main(["store", "--dir", str(folder), "--db", db_path])
        return code, capsys.readouterr().out

    del titania[f"{BASE}/Voting?ReadForm&parentID={_guid(1)}"]  # reģistrācija ir tikai dzīvajā lapā
    assert ingest.main(["fetch", "--date", DAY, "--dir", str(folder)]) == 2
    summaries = folder / "summaries.json"
    summaries.write_text(json.dumps(SUMMARIES), encoding="utf-8")

    titania = _archived() | other_day
    assert ingest.main(["fetch", "--date", "2026-12-10", "--dir", str(folder)]) == 0
    code, out = store()
    assert code == 1 and f"{DAY}: pēdējais ievākšanas skrējiens ir nepilnīgs" in out

    assert ingest.main(["fetch", "--date", DAY, "--dir", str(folder)]) == 0
    first = SUMMARIES[f"{DAY} {T_AM}"] | {"result": "none", "reason": "pārbalsots"}
    summaries.write_text(json.dumps(SUMMARIES | {f"{DAY} {T_AM1}": first}), encoding="utf-8")
    code, out = store()
    assert code == 1 and "STOP: 0" in out and "Jālabo ar roku: 1" in out, out
    assert "nav nolasīts nevienā skrējienā (actual) | Deputātu klātbūtnes reģistrācija" in out

    # Nepazīts iesnieguma lēmuma vārds apgrieztu pozīcijas, tāpēc to nepieņem.
    summaries.write_text(json.dumps({f"{DAY} {T_REF}": {"summary": "x", "petition_decision": "noraidīts"}}),
                         encoding="utf-8")
    assert "`petition_decision` drīkst būt tikai" in store()[1]


def test_bill_page_that_did_not_open_is_named(db_path, tmp_path, monkeypatch, capsys):
    """Atdotā likuma (9/Lp15, nav darba kārtībā) lapa neatvērās: bez ziņas likums paliktu «pieņemts», un neviens to
    nezinātu. Tāpat 3/Lp15, kam ir tikai agrāka lapa bez lēmuma. 77/Lp15 ir tikai darba kārtības tekstā, un
    2/Lp15 lapā ir iznākums, ko nepazīstam."""
    folder = tmp_path / "sede"
    titania = _titania() | _bill_pages(77, "77/Lp15", "Ministru kabinets", ("Nodošana komis.", TODAY, "Nod. kom."))
    titania |= _bill_pages(2, "2/Lp15", "Ministru kabinets", ("Nodošana komis.", TODAY, "Atlikts"))
    titania[f"{BASE}/DK?ReadForm&nr={UUID}"] += "<!-- 77/Lp15 -->"
    early = _bill_pages(3, "3/Lp15", "Valsts prezidents", ("Nodošana komis.", "", ""))
    monkeypatch.setattr(ingest, "_fetch", lambda url: (titania | early)[url])
    assert ingest.main(["fetch", "--date", DAY, "--dir", str(folder)]) == 0
    for url in [*early, *_bill_pages(9, "9/Lp15", "Kalna Vita")]:
        del titania[url]
    early.clear()
    assert ingest.main(["fetch", "--date", DAY, "--dir", str(folder)]) == 0
    (folder / "summaries.json").write_text(json.dumps(SUMMARIES, ensure_ascii=False), encoding="utf-8")
    capsys.readouterr()
    for extra in ([], ["--apply"]):
        assert ingest.main(["store", "--dir", str(folder), "--db", db_path, *extra]) == 1
        named = {line.split(":")[0] for line in capsys.readouterr().out.splitlines() if line.startswith("NEPABEIGTS") and "/Lp15" in line}
        assert named == {f"NEPABEIGTS {nr}/Lp15" for nr in (2, 3, 9, 77)}
