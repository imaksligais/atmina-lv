"""Phase 1A unit tests — saeima_bills schema, helpers, and backfill prep."""

import os
import sqlite3
import tempfile

import pytest

from src.db import init_db, get_db
from src.saeima import (
    init_saeima_bills,
    init_saeima_tables,
    _VALID_STAGE_NAMES,
    _canonicalize_stage_name,
    resolve_bill_from_motif,
    _reading_from_motif,
    _resolve_base_law_slug,
    upsert_bill,
    set_bill_summary,
    append_bill_stage,
    match_submitters_to_politicians,
    parse_agenda_snapshot,
    AgendaBill,
)


def _safe_unlink(path):
    try:
        os.unlink(path)
    except PermissionError:
        pass


@pytest.fixture
def empty_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
    init_saeima_tables(path)  # sessions, agenda_items, votes, individual_votes
    yield path
    _safe_unlink(path)


class TestSchema:
    def test_init_saeima_bills_creates_three_tables(self, empty_db):
        init_saeima_bills(empty_db)
        db = get_db(empty_db)
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name IN ('saeima_bills', 'saeima_bill_stages', 'saeima_bill_politicians')"
        ).fetchall()}
        db.close()
        assert tables == {"saeima_bills", "saeima_bill_stages", "saeima_bill_politicians"}

    def test_init_saeima_bills_adds_bill_id_to_votes(self, empty_db):
        init_saeima_bills(empty_db)
        db = get_db(empty_db)
        cols = [row[1] for row in db.execute("PRAGMA table_info(saeima_votes)").fetchall()]
        db.close()
        assert "bill_id" in cols

    def test_init_saeima_bills_creates_indexes(self, empty_db):
        init_saeima_bills(empty_db)
        db = get_db(empty_db)
        indexes = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='index' "
            "AND name IN ('idx_bills_document_nr', 'idx_bills_topic', 'idx_bills_status', "
            "'idx_bill_stages_bill_id', 'idx_bill_stages_vote_id', 'idx_bill_stages_kind', "
            "'idx_bill_politicians_bill_id', 'idx_bill_politicians_politician_id', "
            "'idx_saeima_votes_bill_id')"
        ).fetchall()}
        db.close()
        assert len(indexes) == 9

    def test_init_saeima_bills_idempotent(self, empty_db):
        init_saeima_bills(empty_db)
        init_saeima_bills(empty_db)  # second call should not raise
        db = get_db(empty_db)
        count = db.execute("SELECT COUNT(*) FROM saeima_bills").fetchone()[0]
        db.close()
        assert count == 0

    def test_stage_kind_default_is_vote(self, empty_db):
        init_saeima_bills(empty_db)
        db = get_db(empty_db)
        db.execute(
            "INSERT INTO saeima_bills (document_nr, bill_type, title) "
            "VALUES ('1/Lp14', 'Lp14', 'Test')"
        )
        bill_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.execute(
            "INSERT INTO saeima_bill_stages (bill_id, stage_name, stage_date) "
            "VALUES (?, 'iesniegts', '2026-01-01')",
            (bill_id,)
        )
        kind = db.execute(
            "SELECT stage_kind FROM saeima_bill_stages WHERE bill_id=?",
            (bill_id,)
        ).fetchone()[0]
        db.commit()
        db.close()
        assert kind == "vote"


class TestValidation:
    def test_valid_stage_names_includes_all_canonical(self):
        expected = {
            "iesniegts", "1.lasījums", "2.lasījums", "2.lasījums priekšlikums",
            "3.lasījums", "3.lasījums priekšlikums", "atgriezts komisijā",
            "atsaukts", "tiesneša_amats", "procesuāls", "Lm14 cits",
            "paziņojuma_balsojums", "atbilde", "nezināms",
            "otrreizēja caurlūkošana", "otrreizēja caurlūkošana priekšlikums",
        }
        assert _VALID_STAGE_NAMES == frozenset(expected)

    def test_canonicalize_stage_name_passes_canonical(self):
        assert _canonicalize_stage_name("1.lasījums") == "1.lasījums"
        assert _canonicalize_stage_name("tiesneša_amats") == "tiesneša_amats"

    def test_canonicalize_stage_name_strips_whitespace(self):
        assert _canonicalize_stage_name("  iesniegts ") == "iesniegts"

    def test_canonicalize_stage_name_rejects_unknown(self):
        with pytest.raises(ValueError, match="Unknown stage_name"):
            _canonicalize_stage_name("not_a_stage")

    def test_canonicalize_stage_name_rejects_empty(self):
        with pytest.raises(ValueError):
            _canonicalize_stage_name("")


class TestResolveBillFromMotif:
    @pytest.mark.parametrize("motif,expected", [
        # --- baseline positive cases ---
        ("Grozījumi Valsts aizsardzības finansēšanas likumā (1315/Lp14), 3.lasījums", "1315/Lp14"),
        ("Kapsētu likums (1032/Lp14), 3.lasījums", "1032/Lp14"),
        ("Par Madaras Šenbrūnas iecelšanu par tiesnesi (939/Lm14)", "939/Lm14"),
        ("Par dronu uzbrukumiem (125/P14)", "125/P14"),
        # --- optional-paren variants ---
        ("Par paziņojumu par dronu uzbrukumiem 127/P14", "127/P14"),       # unparenthesized P14
        ("Grozījumi Imigrācijas likumā (1315/Lp14)", "1315/Lp14"),          # parenthesized Lp14 (regression)
        ("Lēmums par tiesneša iecelšanu 952 / Lm14", "952/Lm14"),           # whitespace around slash
        ("Par paziņojumu (127/P14", "127/P14"),                             # asymmetric: opening paren only
        ("Par paziņojumu 127/P14)", "127/P14"),                             # asymmetric: closing paren only
        ("127/P14X", "127/P14"),                                            # trailing letter outside fixed alternation
        # --- negative cases ---
        ("motif bez document_nr", None),
        ("Lp14 in text but not parenthesized", None),
        ("Procedurāls bez doc_nr", None),
        ("abc127/P14", None),                                               # left-boundary: leading word chars block match
        ("about /P14 maybe", None),                                         # no digits before slash
    ])
    def test_extracts_document_nr(self, motif, expected):
        assert resolve_bill_from_motif(motif) == expected


class TestReadingFromMotif:
    @pytest.mark.parametrize("motif,expected", [
        ("Grozījumi X (1315/Lp14), 1.lasījums", "1.lasījums"),
        ("Grozījumi X (1315/Lp14), 2.lasījums, steidzams", "2.lasījums"),
        ("Grozījumi X (1315/Lp14), 3.lasījums", "3.lasījums"),
        ("Grozījumi X (1315/Lp14), 2. lasījums, priekšlikums Nr.5", "2.lasījums priekšlikums"),
        ("Par Madaras Šenbrūnas iecelšanu par tiesnesi (939/Lm14)", "tiesneša_amats"),
        ("Par tiesneša X atbrīvošanu no amata (940/Lm14)", "tiesneša_amats"),
        ("Par termiņa pagarināšanu likumprojektam X (123/Lm14)", "procesuāls"),
        ("Par līdzatbildīgās komisijas noteikšanu (124/Lm14)", "procesuāls"),
        ("Par X paziņojumu (125/P14)", "paziņojuma_balsojums"),
        ("Par Air Baltic aizdevumu (953/Lm14)", "Lm14 cits"),
        ("Grozījumi Izglītības likumā (1278/Lp14), nodošana komisijām", "iesniegts"),
        ("Grozījumi X (777/Lp14), nodošana komisijai", "iesniegts"),
        # 2026-10-09: 1104/Lm14 — akuzatīvs ar vārdiem starpā krita uz «Lm14 cits»,
        # un pieņemta nodošana komisijai izskatītos pēc pieņemta lēmuma.
        ("Par nodošanu Izglītības, kultūras un zinātnes komisijai. Par vēstures "
         "prioritāru mācīšanu (1104/Lm14)", "iesniegts"),
        # 2026-10-20: Valsts prezidenta atdots likums (56/Lp14, 1019/Lp14) —
        # bez lasījuma numura krita uz «nezināms» un kļuva par current_stage.
        ("Imigrācijas likums (56/Lp14), otrreizēja caurlūkošana",
         "otrreizēja caurlūkošana"),
        ("Par priekšlikumu Nr.7. Imigrācijas likums (56/Lp14), otrreizēja caurlūkošana",
         "otrreizēja caurlūkošana priekšlikums"),
        ("motif bez atbilstības", "nezināms"),
    ])
    def test_classification(self, motif, expected):
        assert _reading_from_motif(motif) == expected

    # 2026-09-24 balsojumi 8293/8294/8258 un 09-17 8202/8208: 1. noteikums
    # atdeva '1.lasījums priekšlikums' (nav vārdnīcā → ValueError) vai
    # nekā neatpazina → posms 'nezināms'. Termiņa noteikšana, pārbalsošana
    # un darba kārtības pārkārtošana ir procedūra, ne lasījums.
    @pytest.mark.parametrize("motif", [
        "Par priekšlikumu iesniegšanas termiņu 1 diena. Grozījums Enerģētikas "
        "likumā (1553/Lp14), 1.lasījums, steidzams",
        "Par priekšlikumu iesniegšanas termiņu 25.06.2026. Grozījums Valsts "
        "civildienesta likumā (1413/Lp14), 1.lasījums, steidzams",
        "Par priekšlikumu iesniegšanas termiņa pagarināšanu likumprojekta X "
        "(Nr.56/Lp14) 3.lasījumam",
        'Par pārbalsošanas veikšanu likumprojektam "Grozījums Saeimas vēlēšanu '
        'likumā"(1546/Lp14)',
        "Par 62. darba kārtības punkta - likumprojekts “Grozījumi Dzelzceļa "
        "likumā” (1548/Lp14) izskatīšanu kā pirmo Saeimas sēdes darba kārtības punktu",
        "Par punkta Valsts pārvaldes un pašvaldības komisija lūdz grozīt sēdes "
        "darba kārtību un pārcelt 59. draba kārtības punktu (1505/Lp14)",
        # 2026-10-09: 1108/Lm14 — iekļaušana darba kārtībā ir procedūra, ne lēmums.
        "Par iekļaušanu nākamās sēdes darba kārtībā. Par Krievijas Federācijas un "
        "Baltkrievijas Republikas graudu ievešanas Latvijā aizliegumu (1108/Lm14)",
        "Par lēmuma projekta Par cilvēktiesību aizsardzību pandēmiju laikā "
        "(1120/Lm14) iekļaušanu Saeimas sēdes darba kārtībā",
    ])
    def test_procedural_votes_are_procesuals(self, motif):
        assert _reading_from_motif(motif) == "procesuāls"

    def test_every_classification_is_a_valid_stage(self):
        # Klasifikators nedrīkst atdot vārdu, ko append_bill_stage() noraida.
        motifs = [
            "Par priekšlikumu iesniegšanas termiņu 1 diena. X (1/Lp14), 1.lasījums",
            "Grozījumi X (1/Lp14), 1. lasījums, priekšlikums Nr.2",
        ]
        for m in motifs:
            assert _reading_from_motif(m) in _VALID_STAGE_NAMES, m

    def test_agenda_inclusion_keeps_its_reading(self):
        # Iekļaušana darba kārtībā paliek lasījuma posms (vēsturiskā klasifikācija).
        assert _reading_from_motif(
            "Par likumprojekta Grozījumi Imigrācijas likumā (1432/Lp14), "
            "1.lasījums iekļaušanu Saeimas sēdes darba kārtībā"
        ) == "1.lasījums"

    def test_priority_lasijum_wins_over_lm14(self):
        # Hypothetical motif containing both '3.lasījums' and '/Lm14' — rule 1 wins
        assert _reading_from_motif("Lēmuma X (501/Lm14), 3.lasījums") == "3.lasījums"


class TestResolveBaseLawSlug:
    """Kļūme (28.12.2026.): nosaukumu meklēja kā teksta gabalu. Pie Meža likuma stāvēja tiesneses
    Mežales atbrīvošana, pie Izglītības likuma — Vispārējās izglītības likuma grozījumi, bet
    Satversmes lapa rādīja 0 likumprojektu. 30 no 109 saitēm bija nepareizas, 11 trūka."""

    LAWS = {
        "satversme": "Latvijas Republikas Satversme",
        "par-piesarnojumu": 'Likums "Par piesārņojumu"',
        "selija": 'Militārā poligona "Sēlija" izveides likums',
        "izglitibas-likums": "Izglītības likums",
        "imigracijas-likums": "Imigrācijas likums",
        "meza-likums": "Meža likums",
    }

    @pytest.mark.parametrize("title,want", [
        ("Grozījumi Izglītības likumā", "izglitibas-likums"),
        ("Grozījums Izglītības likumā (Saeimas kārtības ruļļa 39.p. kārtībā)", "izglitibas-likums"),
        ("Grozījumi likumā “Par piesārņojumu”", "par-piesarnojumu"),
        ("Grozījumi Militārā poligona “Sēlija” izveides likumā", "selija"),
        ("Grozījumi Latvijas Republikas Satversmē", "satversme"),
        ("Imigrācijas likums", "imigracijas-likums"),
        ("Grozījumi Vispārējās izglītības likumā", None),
        ("Dabas stihiju izraisītu meža postījumu seku likvidēšanas likums", None),
        ("Par Latgales apgabaltiesas tiesneses Ludmilas Mežales atbrīvošanu no tiesneša amata", None),
        ("Grozījumi Satversmes tiesas likumā", None),
    ])
    def test_bill_belongs_only_to_the_law_it_amends(self, title, want):
        assert _resolve_base_law_slug(title, self.LAWS) == want


@pytest.fixture
def bills_db(empty_db):
    """DB with bills schema initialized + a known politician.

    Reuses the `empty_db` fixture which already calls init_saeima_tables.
    Adds init_saeima_bills + one politician row.
    """
    init_saeima_bills(empty_db)
    db = get_db(empty_db)
    db.execute(
        "INSERT INTO tracked_politicians (id, name, party) VALUES "
        "(1, 'Test Deputāts', 'JV')"
    )
    db.commit()
    db.close()
    return empty_db


class TestUpsertBill:
    def test_inserts_new_bill(self, bills_db):
        bid = upsert_bill(bills_db, "1315/Lp14", "Grozījumi X likumā", "Lp14")
        assert bid > 0
        db = get_db(bills_db)
        row = db.execute("SELECT * FROM saeima_bills WHERE id=?", (bid,)).fetchone()
        db.close()
        assert row["document_nr"] == "1315/Lp14"
        assert row["bill_type"] == "Lp14"

    def test_idempotent_on_document_nr(self, bills_db):
        bid1 = upsert_bill(bills_db, "1315/Lp14", "Title v1", "Lp14")
        bid2 = upsert_bill(bills_db, "1315/Lp14", "Title v2", "Lp14")
        assert bid1 == bid2
        db = get_db(bills_db)
        count = db.execute(
            "SELECT COUNT(*) FROM saeima_bills WHERE document_nr=?", ("1315/Lp14",)
        ).fetchone()[0]
        title = db.execute(
            "SELECT title FROM saeima_bills WHERE document_nr=?", ("1315/Lp14",)
        ).fetchone()[0]
        db.close()
        assert count == 1
        assert title == "Title v2"

    def test_validates_bill_type(self, bills_db):
        with pytest.raises(ValueError, match="bill_type"):
            upsert_bill(bills_db, "1/Xx99", "Bad", "Xx99")

    def test_accepts_p14(self, bills_db):
        bid = upsert_bill(bills_db, "127/P14", "Par dronu uzbrukumiem", "P14")
        db = get_db(bills_db)
        bt = db.execute("SELECT bill_type FROM saeima_bills WHERE id=?", (bid,)).fetchone()[0]
        db.close()
        assert bt == "P14"


class TestSetBillSummary:
    """Kļūme, ko ķer: kopsavilkums ar balsojuma iznākumu nonāk likumprojekta
    lapā, vai ieraksts pārbīda sarakstu (last_updated_at kārtošana)."""

    def test_writes_only_summary_and_refuses_outcomes(self, bills_db):
        upsert_bill(bills_db, "1315/Lp14", "Grozījumi X likumā", "Lp14")
        db = get_db(bills_db)
        db.execute("UPDATE saeima_bills SET last_updated_at='2026-01-01 00:00:00'")
        db.commit()
        db.close()

        good = ("Pārņem direktīvu 2024/1233 par atļaujām; izmaksas (10–12 milj. EUR). "
                "Nosaka, ka balsu skaitīšana notiek manuāli.")
        set_bill_summary(bills_db, "1315/Lp14", good)
        db = get_db(bills_db)
        row = db.execute("SELECT summary, last_updated_at FROM saeima_bills").fetchone()
        db.close()
        assert row["summary"] == good
        assert row["last_updated_at"] == "2026-01-01 00:00:00"

        for bad in (
            "",
            "   ",
            "Pirmais teikums.\nOtrais teikums.",
            "Grozījumi X likumā (2. lasījums, steidzams); precizē kārtību.",
            "Precizē kārtību; pieņemts par likumu.",
            "Precizē kārtību — vienprātīgi pieņemts (82/0/0).",
            "Precizē kārtību; atbalstīti 1.lasījumā 53:13:7.",
            "Iniciatīva grozīt PVN likumu noraidīta.",
            "Pieņemts ar 80 balsīm.",
            "Precizē kārtību. Pieņemts 3., galīgajā lasījumā (80–0).",
        ):
            with pytest.raises(ValueError):
                set_bill_summary(bills_db, "1315/Lp14", bad)
        with pytest.raises(ValueError, match="nav atrasts"):
            set_bill_summary(bills_db, "9999/Lp14", good)


class TestAppendBillStage:
    def test_appends_stage_and_updates_current(self, bills_db):
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        sid = append_bill_stage(bills_db, bid, "1.lasījums", "pieņemts", "2026-04-01")
        assert sid > 0
        db = get_db(bills_db)
        bill = db.execute(
            "SELECT current_stage, current_status FROM saeima_bills WHERE id=?",
            (bid,)
        ).fetchone()
        db.close()
        assert bill["current_stage"] == "1.lasījums"
        # 1.lasījums + pieņemts → still 'procesā' (final: 3.lasījums/«Likums»/viena balsojuma lēmums — derive_bill_denorm)
        assert bill["current_status"] == "procesā"

    def test_validates_stage_name(self, bills_db):
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        with pytest.raises(ValueError, match="Unknown stage_name"):
            append_bill_stage(bills_db, bid, "bogus_stage", "pieņemts", "2026-04-01")

    def test_status_mapping_case_insensitive(self, bills_db):
        """stage_result is stored capitalized ('Pieņemts'/'Noraidīts') by the parser;
        the denorm logic must compare case-insensitively or the final-status mapping
        silently fails (regression discovered post-merge backfill)."""
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "3.lasījums", "Pieņemts", "2026-04-01")
        db = get_db(bills_db)
        status = db.execute(
            "SELECT current_status FROM saeima_bills WHERE id=?", (bid,)
        ).fetchone()[0]
        db.close()
        assert status == "pieņemts"

    def test_status_mapping_noraidits_capitalized(self, bills_db):
        bid = upsert_bill(bills_db, "2/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "1.lasījums", "Noraidīts", "2026-04-01")
        db = get_db(bills_db)
        status = db.execute(
            "SELECT current_status FROM saeima_bills WHERE id=?", (bid,)
        ).fetchone()[0]
        db.close()
        assert status == "noraidīts"

    def test_rejected_agenda_inclusion_does_not_reject_bill(self, bills_db):
        """17/Lp15 (2026-11-26): noraidīta tikai iekļaušana sēdes darba kārtībā
        (37/21/26) — likumprojekts nav noraidīts, lapa rādīja «noraidīts»."""
        bid = upsert_bill(bills_db, "17/Lp15", "Test", "Lp15")
        db = get_db(bills_db)
        vid = db.execute(
            "INSERT INTO saeima_votes (motif, vote_date, result, document_nr) VALUES (?, ?, ?, ?)",
            ("Par likumprojekta Grozījumi Naftas produktu cenu pieauguma ierobežošanas likumā "
             "(17/Lp15), nodošana komisijām iekļaušanu Saeimas sēdes darba kārtībā",
             "2026-11-26", "Noraidīts", "17/Lp15")).lastrowid
        db.commit()
        db.close()
        append_bill_stage(bills_db, bid, "iesniegts", "Noraidīts", "2026-11-26", vote_id=vid)
        assert self._current(bills_db, bid) == ("iesniegts", "procesā")
        # Lēmuma projektam atteikta iekļaušana = noraidīts (operators 2026-10, 1083/Lm14).
        lm = upsert_bill(bills_db, "1083/Lm14", "Test", "Lm14")
        db = get_db(bills_db)
        vid = db.execute(
            "INSERT INTO saeima_votes (motif, vote_date, result, document_nr) VALUES (?, ?, ?, ?)",
            ("Par iekļaušanu nākamās Saeimas sēdes darba kārtībā. Par veselības mācības ieviešanu "
             "(1083/Lm14)", "2026-06-18", "Noraidīts", "1083/Lm14")).lastrowid
        db.commit()
        db.close()
        append_bill_stage(bills_db, lm, "procesuāls", "Noraidīts", "2026-06-18", vote_id=vid)
        assert self._current(bills_db, lm) == ("procesuāls", "noraidīts")

    def test_second_review_final_vote_and_rejected_amendment(self, bills_db):
        """Otrreizēja caurlūkošana (2026-10-20): galīgais balsojums ar «Pieņemts»
        ir likums; noraidīts priekšlikums likumprojektu NEnoraida (1019/Lp14 —
        galīgais balsojums DB vēl nav, priekšlikums ir jaunākais posms)."""
        def status(bid):
            db = get_db(bills_db)
            row = db.execute("SELECT current_stage, current_status FROM saeima_bills "
                             "WHERE id=?", (bid,)).fetchone()
            db.close()
            return tuple(row)
        a = upsert_bill(bills_db, "1084/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, a, "3.lasījums", "Pieņemts", "2025-12-04")
        append_bill_stage(bills_db, a, "otrreizēja caurlūkošana", "Pieņemts", "2026-01-22")
        append_bill_stage(bills_db, a, "otrreizēja caurlūkošana priekšlikums",
                          "Noraidīts", "2026-01-22")
        assert status(a) == ("otrreizēja caurlūkošana", "pieņemts")
        b = upsert_bill(bills_db, "1019/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, b, "3.lasījums", "Pieņemts", "2026-01-15")
        append_bill_stage(bills_db, b, "otrreizēja caurlūkošana priekšlikums",
                          "Noraidīts", "2026-05-14")
        assert status(b) == ("otrreizēja caurlūkošana priekšlikums", "procesā")

    def test_current_stage_follows_latest_by_date(self, bills_db):
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "1.lasījums", "pieņemts", "2026-03-01")
        append_bill_stage(bills_db, bid, "2.lasījums", "pieņemts", "2026-04-01")
        append_bill_stage(bills_db, bid, "3.lasījums", "pieņemts", "2026-05-01")
        db = get_db(bills_db)
        cs = db.execute(
            "SELECT current_stage FROM saeima_bills WHERE id=?", (bid,)
        ).fetchone()[0]
        db.close()
        assert cs == "3.lasījums"

    def _current(self, db_path, bid):
        db = get_db(db_path)
        row = db.execute(
            "SELECT current_stage, current_status FROM saeima_bills WHERE id=?",
            (bid,),
        ).fetchone()
        db.close()
        return row["current_stage"], row["current_status"]

    def test_procedural_stage_does_not_become_current(self, bills_db):
        """Operatora lēmums 2026-09-28: 1546/Lp14 — noraidīts 1. lasījumā,
        tad noraidīta pārbalsošana (procesuāls) → current_stage bija
        procedūras posms, ne lasījums. Procedūra lasījumu neaizstāj."""
        bid = upsert_bill(bills_db, "1546/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "1.lasījums", "Noraidīts", "2026-09-24")
        append_bill_stage(bills_db, bid, "procesuāls", "Noraidīts", "2026-09-24")
        assert self._current(bills_db, bid) == ("1.lasījums", "noraidīts")

    def test_procedural_later_date_does_not_override_reading(self, bills_db):
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "2.lasījums", "Pieņemts", "2026-09-17")
        append_bill_stage(bills_db, bid, "procesuāls", "Pieņemts", "2026-09-24")
        assert self._current(bills_db, bid) == ("2.lasījums", "procesā")

    def test_late_loaded_proposal_does_not_override_same_day_reading(self, bills_db):
        """2026-10-09: 1030/Lp14 — likums pieņemts 3. lasījumā 10-08; vēlāk ielādēts
        tās pašas dienas priekšlikuma balsojums (Noraidīts) dabūja lielāku id un
        kļuva par current_stage → pieņemts likums izskatītos «noraidīts».
        Priekšlikums tajā pašā dienā lasījumu neaizstāj."""
        bid = upsert_bill(bills_db, "1030/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "3.lasījums", "Pieņemts", "2026-10-08")
        append_bill_stage(bills_db, bid, "3.lasījums priekšlikums", "Noraidīts", "2026-10-08")
        assert self._current(bills_db, bid) == ("3.lasījums", "pieņemts")

    def test_likums_result_marks_adopted_in_any_reading(self, bills_db):
        """2026-10-09: Saeimas iznākums «Likums» = likums pieņemts galīgajā
        lasījumā. Steidzamam likumprojektam tas ir 2. lasījums (1380/Lp14) —
        65 pieņemti likumi rādījās «procesā»."""
        bid = upsert_bill(bills_db, "1380/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "1.lasījums", "Pieņemts", "2026-09-10")
        append_bill_stage(bills_db, bid, "2.lasījums", "Likums", "2026-09-24")
        assert self._current(bills_db, bid) == ("2.lasījums", "pieņemts")

    def test_same_day_later_reading_wins_over_higher_id(self, bills_db):
        """2026-10-19: steidzamam likumprojektam 1. un 2. lasījums vienā dienā;
        1. lasījuma rinda ielādēta vēlāk (lielāks id) un aizsedza galīgo 2. —
        13 pieņemti likumi rādījās «procesā» (1161/Lp14)."""
        bid = upsert_bill(bills_db, "1161/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "2.lasījums", "Likums", "2025-12-11")
        append_bill_stage(bills_db, bid, "1.lasījums", "Pieņemts", "2025-12-11")
        assert self._current(bills_db, bid) == ("2.lasījums", "pieņemts")

    def test_judge_decision_pieņemts_is_final(self, bills_db):
        """2026-10-09: tiesneša iecelšana/atbrīvošana ir viens balsojums bez
        lasījumiem — «Pieņemts» ir galīgs (33 lēmumi rādījās «procesā»)."""
        bid = upsert_bill(bills_db, "939/Lm14", "Test", "Lm14")
        append_bill_stage(bills_db, bid, "tiesneša_amats", "Pieņemts", "2026-06-11")
        assert self._current(bills_db, bid) == ("tiesneša_amats", "pieņemts")

    def test_decision_pieņemts_is_final_but_referral_is_not(self, bills_db):
        """2026-10-09: lēmuma projekts ir viens balsojums — «Pieņemts» galīgs
        (953/Lm14 airBaltic aizdevums). Bet «Par nodošanu … komisijai»
        (1104/Lm14) ir procedūra: pēc tās lēmums vēl `procesā`."""
        bid = upsert_bill(bills_db, "953/Lm14", "Test", "Lm14")
        append_bill_stage(bills_db, bid, "Lm14 cits", "Pieņemts", "2026-06-11")
        assert self._current(bills_db, bid) == ("Lm14 cits", "pieņemts")
        bid = upsert_bill(bills_db, "1104/Lm14", "Test", "Lm14")
        append_bill_stage(bills_db, bid, "procesuāls", "Noraidīts", "2026-09-10")
        append_bill_stage(bills_db, bid, "iesniegts", "Pieņemts", "2026-09-10")
        assert self._current(bills_db, bid) == ("iesniegts", "procesā")

    def test_only_procedural_stages_still_set_current(self, bills_db):
        # Ja lasījuma posma vēl nav, procedūras posms ir labāks par NULL.
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "procesuāls", "Pieņemts", "2026-09-24")
        assert self._current(bills_db, bid) == ("procesuāls", "procesā")

    def _vote(self, db_path, motif, result="Pieņemts"):
        db = get_db(db_path)
        vid = db.execute("INSERT INTO saeima_votes (motif, vote_date, result) "
                         "VALUES (?, '2026-09-10', ?)", (motif, result)).lastrowid
        db.commit()
        db.close()
        return vid

    def test_pazinojums_result_is_adopted_decision(self, bills_db):
        """2026-10-20: «Paziņojums» ir Saeimas iznākuma vārds pieņemtam lēmumam
        (titania 1112/Lm14) — 21 lēmums (tiesneši, LB vadība) rādījās «procesā»."""
        bid = upsert_bill(bills_db, "1112/Lm14", "Test", "Lm14")
        append_bill_stage(bills_db, bid, "tiesneša_amats", "Paziņojums", "2026-09-17")
        assert self._current(bills_db, bid) == ("tiesneša_amats", "pieņemts")

    def test_procedural_decision_final_unless_it_only_routes(self, bills_db):
        """2026-10-20: deputāta atsaukšana no komisijas (981/Lm14) ir galīgs
        lēmums; «Par iekļaušanu … darba kārtībā» (1104/Lm14 tips) — nav.
        Lp `procesuāls` netiek skarts (test_only_procedural_stages_still_set_current)."""
        bid = upsert_bill(bills_db, "981/Lm14", "Test", "Lm14")
        vid = self._vote(bills_db, "Par Saeimas deputātes Lienes Gāteres atsaukšanu "
                                   "no Aizsardzības komisijas (981/Lm14)")
        append_bill_stage(bills_db, bid, "procesuāls", "Pieņemts", "2026-05-14", vote_id=vid)
        assert self._current(bills_db, bid) == ("procesuāls", "pieņemts")
        bid = upsert_bill(bills_db, "1104/Lm14", "Test", "Lm14")
        vid = self._vote(bills_db, "Par iekļaušanu nākamās kārtējās sēdes darba kārtībā. "
                                   "Par vēstures prioritāru mācīšanu (1104/Lm14)")
        append_bill_stage(bills_db, bid, "procesuāls", "Pieņemts", "2026-09-10", vote_id=vid)
        assert self._current(bills_db, bid) == ("procesuāls", "procesā")

    @pytest.mark.parametrize("nr,bt,stage", [
        ("128/P14", "P14", "paziņojuma_balsojums"),   # pieprasījums pieņemts
        ("997/Lm14", "Lm14", "nezināms"),             # uzticība Ministru kabinetam
    ])
    def test_other_single_vote_kinds_final_outside_lp(self, bills_db, nr, bt, stage):
        bid = upsert_bill(bills_db, nr, "Test", bt)
        append_bill_stage(bills_db, bid, stage, "Pieņemts", "2026-05-14")
        assert self._current(bills_db, bid) == (stage, "pieņemts")

    def test_decision_stage_without_vote(self, bills_db):
        """2026-10-20: Saeimas lēmums bez balsojuma (titania «Izskatīts»,
        988/Lm14) ir `stage_kind='decision'`; ar vote_id tas tiek atteikts."""
        bid = upsert_bill(bills_db, "988/Lm14", "Test", "Lm14")
        with pytest.raises(ValueError, match="vote_id"):
            append_bill_stage(bills_db, bid, "Lm14 cits", "Izskatīts", "2026-05-21",
                              vote_id=self._vote(bills_db, "x"), stage_kind="decision")
        append_bill_stage(bills_db, bid, "Lm14 cits", "Izskatīts", "2026-05-21",
                          stage_kind="decision")
        assert self._current(bills_db, bid) == ("Lm14 cits", "pieņemts")

    def test_shared_vote_keeps_its_bill_and_needs_number_in_motif(self, bills_db):
        """2026-10-20: viens balsojums, divi dokumenti (1056/Lm14 ↔ 1352/Lp14).
        Lm gūst posmu, balsojums paliek pie Lp; bez numura motīvā — atteikt."""
        lp = upsert_bill(bills_db, "1352/Lp14", "Test", "Lp14")
        lm = upsert_bill(bills_db, "1056/Lm14", "Test", "Lm14")
        other = upsert_bill(bills_db, "1057/Lm14", "Test", "Lm14")
        vid = self._vote(bills_db, "Par priekšlikumu iesniegšanas termiņa pagarināšanu "
                                   "likumprojektam (Nr.1352/Lp14) (1056/Lm14)")
        append_bill_stage(bills_db, lp, "procesuāls", "Pieņemts", "2026-06-11", vote_id=vid)
        with pytest.raises(ValueError, match="motīvā"):
            append_bill_stage(bills_db, other, "procesuāls", "Pieņemts", "2026-06-11",
                              vote_id=vid, keep_vote_bill_id=True)
        append_bill_stage(bills_db, lm, "procesuāls", "Pieņemts", "2026-06-11",
                          vote_id=vid, keep_vote_bill_id=True)
        assert self._current(bills_db, lm) == ("procesuāls", "pieņemts")
        db = get_db(bills_db)
        assert db.execute("SELECT bill_id FROM saeima_votes WHERE id=?", (vid,)).fetchone()[0] == lp
        db.close()

    def test_withdrawn_result_marks_atsaukts(self, bills_db):
        """2026-10-20: titania iznākums «Atsaukts…» (132/P14 — paraksta atsaukšana)
        → statuss «atsaukts»."""
        bid = upsert_bill(bills_db, "132/P14", "Test", "P14")
        append_bill_stage(bills_db, bid, "atsaukts", "Atsaukts:E.Tavars atsauc parakstu",
                          "2026-05-25", stage_kind="decision")
        assert self._current(bills_db, bid) == ("atsaukts", "atsaukts")

    @pytest.mark.parametrize("stage,result,status", [
        ("3.lasījums", "Iekļauts 1189/Lp14", "iekļauts"),
        ("1.lasījums", "Nav izskatāms", "nav izskatāms"),
    ])
    def test_bill_closed_without_its_own_vote(self, bills_db, stage, result, status):
        """Kļūme (28.12.2026.): 1257/Lp14 lapā bija «palicis 14. Saeimā», kaut tas iekļauts
        pieņemtā likumā, un 14 neizskatāmie likumprojekti bija «procesā»."""
        bid = upsert_bill(bills_db, "1257/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, stage, result, "2026-06-18", stage_kind="decision")
        assert self._current(bills_db, bid) == (stage, status)

    def test_atomic_writes_vote_bill_id(self, bills_db):
        """CLAUDE.md invariant #12: append_bill_stage is the SOLE writer to
        saeima_votes.bill_id. When vote_id is supplied, the vote's bill_id
        is bound to the parent bill atomically (same transaction as the stage
        row + bill UPDATE). Pre-2026-05-16 the function wrote stages and
        bills.current_stage but silently skipped saeima_votes.bill_id, forcing
        @saeima-tracker to manually fix up after every run."""
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        db = get_db(bills_db)
        cur = db.execute(
            "INSERT INTO saeima_votes (motif, vote_date, result) "
            "VALUES ('Par testa balsojumu', '2026-04-01', 'Pieņemts')"
        )
        vote_id = cur.lastrowid
        db.commit()
        # Pre-condition: vote.bill_id is NULL (just inserted, no binding yet)
        pre = db.execute(
            "SELECT bill_id FROM saeima_votes WHERE id=?", (vote_id,)
        ).fetchone()["bill_id"]
        db.close()
        assert pre is None

        append_bill_stage(
            bills_db, bid, "1.lasījums", "pieņemts", "2026-04-01",
            vote_id=vote_id,
        )

        db = get_db(bills_db)
        post = db.execute(
            "SELECT bill_id FROM saeima_votes WHERE id=?", (vote_id,)
        ).fetchone()["bill_id"]
        db.close()
        assert post == bid

    def test_skips_vote_bill_id_when_vote_id_none(self, bills_db):
        """No vote_id supplied (e.g. a debate/commission stage) → no UPDATE
        on saeima_votes. Verify by inserting an unrelated vote row and
        confirming its bill_id stays NULL after a no-vote-id stage append."""
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        db = get_db(bills_db)
        cur = db.execute(
            "INSERT INTO saeima_votes (motif, vote_date) "
            "VALUES ('Cits balsojums', '2026-04-01')"
        )
        unrelated_vote = cur.lastrowid
        db.commit()
        db.close()

        append_bill_stage(
            bills_db, bid, "1.lasījums", "pieņemts", "2026-04-01",
            # vote_id intentionally None
        )

        db = get_db(bills_db)
        bid_col = db.execute(
            "SELECT bill_id FROM saeima_votes WHERE id=?", (unrelated_vote,)
        ).fetchone()["bill_id"]
        db.close()
        assert bid_col is None  # not touched

    def test_atomic_rollback_on_invalid_stage(self, bills_db):
        bid = upsert_bill(bills_db, "1/Lp14", "Test", "Lp14")
        append_bill_stage(bills_db, bid, "1.lasījums", "pieņemts", "2026-03-01")
        with pytest.raises(ValueError):
            append_bill_stage(bills_db, bid, "bogus", "pieņemts", "2026-04-01")
        db = get_db(bills_db)
        cs = db.execute(
            "SELECT current_stage FROM saeima_bills WHERE id=?", (bid,)
        ).fetchone()[0]
        rows = db.execute(
            "SELECT COUNT(*) FROM saeima_bill_stages WHERE bill_id=?", (bid,)
        ).fetchone()[0]
        db.close()
        assert cs == "1.lasījums"
        assert rows == 1  # bogus row not persisted


@pytest.fixture
def submitter_db(bills_db):
    """Adds 3 known politicians with name_forms to bills_db."""
    db = get_db(bills_db)
    db.executemany(
        "INSERT INTO tracked_politicians (id, name, party, name_forms) VALUES (?, ?, ?, ?)",
        [
            (10, "Maija Armaņeva", "PRO", '["Maija Armaņeva", "Armaņeva"]'),
            (11, "Andris Šuvajevs", "PRO", '["Andris Šuvajevs", "Šuvajevs"]'),
            (12, "Krišjānis Feldmans", "JV", '["Krišjānis Feldmans", "Feldmans"]'),
        ],
    )
    db.commit()
    db.close()
    return bills_db


class TestMatchSubmitters:
    def test_matches_known_deputies(self, submitter_db):
        bid = upsert_bill(submitter_db, "9/Lp14", "Test", "Lp14")
        matched, unmatched = match_submitters_to_politicians(
            submitter_db, bid, ["Maija Armaņeva", "Andris Šuvajevs", "Feldmans Krišjānis"]
        )
        assert matched == 3
        assert unmatched == []
        db = get_db(submitter_db)
        rows = db.execute(
            "SELECT politician_id, role FROM saeima_bill_politicians WHERE bill_id=?",
            (bid,),
        ).fetchall()
        db.close()
        assert len(rows) == 3
        assert {r["politician_id"] for r in rows} == {10, 11, 12}
        assert all(r["role"] == "submitter" for r in rows)

    def test_reports_unmatched(self, submitter_db):
        bid = upsert_bill(submitter_db, "9/Lp14", "Test", "Lp14")
        matched, unmatched = match_submitters_to_politicians(
            submitter_db, bid, ["Maija Armaņeva", "Nezināms Deputāts"]
        )
        assert matched == 1
        assert unmatched == ["Nezināms Deputāts"]

    def test_namesake_and_bare_surname_stay_unmatched(self, submitter_db):
        # T1: an untracked namesake («Andris Feldmans») or a bare surname must
        # not inherit a tracked politician's bill (pre-2026-10-17 `in` fallback).
        bid = upsert_bill(submitter_db, "9/Lp14", "Test", "Lp14")
        matched, unmatched = match_submitters_to_politicians(
            submitter_db, bid, ["Andris Feldmans", "Feldmans"]
        )
        assert matched == 0
        assert unmatched == ["Andris Feldmans", "Feldmans"]

    def test_idempotent_via_explicit_check(self, submitter_db):
        # Idempotency comes from SELECT-before-INSERT (not from UNIQUE constraint).
        # SQLite UNIQUE with NULL amendment_nr treats each NULL as distinct, so
        # the constraint alone wouldn't prevent duplicate (bill_id, politician_id, role) rows.
        bid = upsert_bill(submitter_db, "9/Lp14", "Test", "Lp14")
        match_submitters_to_politicians(submitter_db, bid, ["Maija Armaņeva"])
        match_submitters_to_politicians(submitter_db, bid, ["Maija Armaņeva"])
        db = get_db(submitter_db)
        count = db.execute(
            "SELECT COUNT(*) FROM saeima_bill_politicians WHERE bill_id=?", (bid,)
        ).fetchone()[0]
        db.close()
        assert count == 1  # UNIQUE(bill_id, politician_id, role, amendment_nr) wins


class TestParseAgendaSynthetic:
    def test_extracts_lp14_bill_with_individual_submitters(self):
        snapshot = """
        [some agenda noise]
        Likumprojekts Grozījumi Imigrācijas likumā (1234/Lp14)
        Iesniedzēji: Deputāti Maija Armaņeva, Andris Šuvajevs
        [more noise]
        """
        bills = parse_agenda_snapshot(snapshot)
        assert len(bills) == 1
        b = bills[0]
        assert b.document_nr == "1234/Lp14"
        assert b.bill_type == "Lp14"
        assert "Imigrācijas" in b.title
        assert "Maija Armaņeva" in b.individual_submitters
        assert "Andris Šuvajevs" in b.individual_submitters
        assert b.institutional_submitter is None

    def test_last_submitter_drops_dkp_link_text(self):
        # Accessibility-tree cell (snapshot 2026-10-15): the «DKP izskatīšanas
        # gaita» link text and ref tail follow the last name.
        snapshot = (
            '- cell "2. Lēmuma projekts Par citas cirtes regulējumu (1136/Lm14) '
            '(Dok. Nr. 5505) Noraidīts Deputāti Jana Simanovska, Andris Sprūds '
            'DKP izskatīšanas gaita" [ref=f1e320]:'
        )
        b = parse_agenda_snapshot(snapshot)[0]
        assert b.individual_submitters == ["Jana Simanovska", "Andris Sprūds"]
        # 2026-04 snapshots: the ref tail is glued to the name, no link text.
        glued = snapshot.replace(' DKP izskatīšanas gaita"', '"')
        assert parse_agenda_snapshot(glued)[0].individual_submitters == [
            "Jana Simanovska", "Andris Sprūds"]

    def test_lowercase_deputati_in_title_is_not_a_submitter(self):
        """Īsta 20.11.2026. darba kārtība: mandātu lēmumprojektu nosaukumā ir
        «… ievēlētie deputāti pilda …», un 500 zīmju logs to nogrieza līdz «pi»,
        «pilda M» (backlog/saeima.md (g)). Iesniedzēju etiķete ir «Deputāti»
        ar lielo burtu, kam seko vārds."""
        from pathlib import Path
        text = (Path(__file__).parent / "fixtures" / "saeima_snapshots"
                / "agenda_2026-11-20.yml").read_text(encoding="utf-8")
        by_nr = {b.document_nr: b.individual_submitters for b in parse_agenda_snapshot(text)}
        assert [nr for nr in ("16/Lm15", "22/Lm15", "23/Lm15", "24/Lm15") if by_nr[nr]] == []
        assert len(by_nr["13/Lm15"]) == 10 and by_nr["13/Lm15"][0] == "Edvards Smiltēns"

    def test_title_quotes_unescaped(self):
        # Accessibility-tree cells are YAML strings: an inner quote arrives as
        # \" and was stored verbatim in 14 titles (132/P14; 2026-10-20).
        snapshot = (
            '- cell "1. Likumprojekts Grozījumi likumā “Par atsavināšanu '
            '\\"Rail Baltica\\" izbūvei” (1315/Lp14) Deputāti Jana Simanovska" [ref=f1]:'
        )
        assert parse_agenda_snapshot(snapshot)[0].title == (
            'Grozījumi likumā “Par atsavināšanu "Rail Baltica" izbūvei”')

    def test_extracts_lm14_with_institutional_submitter(self):
        snapshot = """
        Lēmuma projekts Par Air Baltic aizdevumu (953/Lm14)
        Iesniedzējs: Ministru kabinets
        """
        bills = parse_agenda_snapshot(snapshot)
        assert len(bills) == 1
        b = bills[0]
        assert b.document_nr == "953/Lm14"
        assert b.bill_type == "Lm14"
        assert b.institutional_submitter == "Ministru kabinets"
        assert b.individual_submitters == []

    def test_extracts_p14_bill(self):
        snapshot = """
        Paziņojums Par dronu uzbrukumiem (125/P14)
        Iesniedzēji: Deputāti Imants Parādnieks
        """
        bills = parse_agenda_snapshot(snapshot)
        assert len(bills) == 1
        assert bills[0].bill_type == "P14"

    def test_skips_unknown_document_nr_suffix(self):
        snapshot = "Some doc (999/Xx99)\nIesniedzējs: Test"
        bills = parse_agenda_snapshot(snapshot)
        assert bills == []


def test_mk_bill_followed_by_deputy_bill_does_not_inherit_deputies():
    """Regression: parse_agenda_snapshot's 500-char lookahead window must NOT
    cross into the next bill's text. 2026-04-27 live smoke caught 4 MK bills
    incorrectly receiving the deputy submitters of the following bill.
    """
    from src.saeima import parse_agenda_snapshot

    # MK bill (1320) immediately followed by a deputy-submitted bill (1322).
    # MK bill window must NOT pick up "Deputāti A, B, C" from 1322.
    snapshot = (
        "Likumprojekts Grozījumi Notariāta likumā (1320/Lp14)\n"
        "Iesniedzējs: Ministru kabinets\n"
        "Likumprojekts Grozījumi Valsts fondēto pensiju likumā (1322/Lp14)\n"
        "Deputāti Nauris Puntulis, Ilze Indriksone, Artūrs Butāns\n"
    )

    bills = parse_agenda_snapshot(snapshot)
    assert len(bills) == 2
    bill_1320 = next(b for b in bills if b.document_nr == "1320/Lp14")
    bill_1322 = next(b for b in bills if b.document_nr == "1322/Lp14")

    # 1320 (MK) should NOT have any individual submitters.
    assert bill_1320.institutional_submitter == "Ministru kabinets"
    assert bill_1320.individual_submitters == [], (
        f"MK bill 1320 leaked submitters from 1322: {bill_1320.individual_submitters!r}"
    )
    # 1322 (deputies) should still have its own list intact.
    assert bill_1322.institutional_submitter is None
    assert "Nauris Puntulis" in bill_1322.individual_submitters
    assert len(bill_1322.individual_submitters) == 3
