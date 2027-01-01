"""Saeimas stenogrammas pa runātājiem (plāns docs/plans/archive/2026-11-30-stenogrammas-pa-runatajiem.md).

Divi ieejas punkti, divi testi:
* `scripts/plan_transcripts.py` (`--show`/`--report --json`) — runu robežas un
  runātāju piesaiste. Krīt, ja rinda bez etiķetes, ar diviem iniciāļiem vai ar
  divvārdu uzvārdu NEsāk jaunu runu (teksts nonāktu iepriekšējam runātājam),
  ja bojāts pieteikums tiek kādam piesaistīts, ja starpsauciens paliek runā, vai
  ja divdomīga atslēga netiek izšķirta pēc vadītāja pieteikuma.
* `save_analysis` — tikai TĀ runātāja vārdi var pamatot pozīciju. Krīt, ja
  pareizs `support` ar cita runātāja `quote` tiek glabāts, ja jaukts iznākums
  (viena glabāta, otra atteikta) pāri zīmogo, vai ja `stated_at` nav sēdes diena.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from src.db import get_db, init_db

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]

TITLE = "Latvijas Republikas Saeimas 2026. gada 15. oktobra kārtējā sēde"
URL = "https://www.vestnesis.lv/ta/id/999001"
TRANSCRIPT = "\n".join([
    TITLE,
    "Sēdi vada Saeimas priekšsēdētāja.",
    "Sēdes vadītāja. Labrīt! Sākam sēdi.",
    'Darba kārtībā – likumprojekts "Grozījumi Civillikumā" (1234/Lp14).',
    "Lūdzu, ieslēdziet mikrofonu deputātam Andrejam Judinam.",
    "A. Judins (JV).",
    'Es aicinu atbalstīt grozījumus Civillikumā, jo tie aizsargā īrniekus. (Starpsauciens: "Nekad!") Komisija tos izskatīja rūpīgi.',
    "Sēdes vadītāja. Paldies. Vārds deputātam Edmundam Zivtiņam.",
    "E. Zivtiņš (LPV).",
    "Mēs šos grozījumus neatbalstīsim, jo tie sadārdzinās īri.",
    "Sēdes vadītāja. Paldies.",
    "D. M. Daugavietis. Paldies, kolēģi. Es atbalstu priekšlikumu par īres reģistru.",
    "Sēdes vadītāja. Vārds veselības ministram.",
    "H. Abu Meri (veselības ministrs).",
    "Ministrija atbalsta grozījumus un piedāvā papildu finansējumu slimnīcām.",
    "Sēdes vadītāja. Vārds deputātei Inesei Kalniņai.",
    "Inese Kalniņa (JV).",
    "Es atbalstu valsts budžeta grozījumus aizsardzībai.",
    "Sēdes vadītāja. Vārds deputātei Irmai Kalniņai.",
    "Irma Kalniņa (JV).",
    "Latvijai ir jābūt pie galda ar saviem nosacījumiem.",
    "Inese Kalniņa. Paldies, es papildināšu kolēģi.",
    "Sēdes vadītāja. Vārds Juridiskās komisijas vārdā deputātam Judinam.",
    "A. Judins Komisija piedāvā priekšlikumu termiņu 29. oktobri.",
    "I. Par valsts vērtspapīru programmas ekonomisko analīzi",
    "Sēdes vadītāja. Paldies. Sēde slēgta.",
])

JUDINS, ZIV_EDM, ZIV_EDU, DAUG, ABU, INESE, IRMA = 1, 2, 3, 4, 5, 6, 7
DOC, WEB = 10, 11


@pytest.fixture
def tdb(tmp_path, monkeypatch):
    import src.analyze as analyze_mod
    import src.db as db_mod
    import src.tools as tools_mod

    path = str(tmp_path / "t.db")
    init_db(path)
    for mod in (analyze_mod, tools_mod):
        monkeypatch.setattr(mod, "get_db", lambda: get_db(path))
    monkeypatch.setattr(db_mod, "DB_PATH", path)
    db = get_db(path)
    db.executemany(
        "INSERT INTO tracked_politicians (id, name, relationship_type, party) VALUES (?, ?, 'tracked', ?)",
        [(JUDINS, "Andrejs Judins", "Jaunā Vienotība"),
         (ZIV_EDM, "Edmunds Zivtiņš", "Latvija Pirmajā Vietā"),
         (ZIV_EDU, "Eduards Zivtiņš", "Latvija Pirmajā Vietā"),
         (DAUG, "Dāvis Mārtiņš Daugavietis", "Apvienotais saraksts"),
         (ABU, "Hosams Abu Meri", "Jaunā Vienotība"),
         (INESE, "Inese Kalniņa", "Jaunā Vienotība"),
         (IRMA, "Irma Kalniņa", "Jaunā Vienotība")])
    db.execute(
        "INSERT INTO documents (id, title, content, content_hash, source_url, platform, published_at, scraped_at) "
        "VALUES (?, ?, ?, 'h-tr', ?, 'vestnesis', '2026-10-23T00:00:00', '2026-10-23 08:00:00')",
        (DOC, TITLE, TRANSCRIPT, URL))
    db.execute(
        "INSERT INTO documents (id, title, content, content_hash, source_url, platform, scraped_at) "
        "VALUES (?, 'Raksts', 'Judins sacīja, ka Civillikuma grozījumi aizsargās īrniekus no patvaļas.', "
        "'h-web', 'https://www.lsm.lv/raksts/x1', 'web', '2026-10-15 12:00:00')", (WEB,))
    for pid in (JUDINS, ZIV_EDM, DAUG, ABU):
        db.execute("INSERT INTO document_politicians (document_id, politician_id, role) VALUES (?, ?, 'subject')",
                   (DOC, pid))
    db.execute("INSERT INTO document_politicians (document_id, politician_id, role) VALUES (?, ?, 'subject')",
               (WEB, JUDINS))
    db.commit()
    db.close()
    yield path


def _planner(path, *args):
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "plan_transcripts.py"), "--db", path, "--json", *args],
        capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


def _words(turns):
    return " ".join(p for t in turns for p in t["passages"])


def test_planner_splits_transcript_by_speaker(tdb):
    judins = _planner(tdb, "--show", str(DOC), str(JUDINS))
    assert [t["passages"] for t in judins["turns"]] == [[
        "Es aicinu atbalstīt grozījumus Civillikumā, jo tie aizsargā īrniekus.",
        "Komisija tos izskatīja rūpīgi."]], "interjection must split, not join, the passages"
    assert "Nekad" not in _words(judins["turns"])
    assert "termiņu 29. oktobri" not in _words(judins["turns"]), "malformed handover went to Judins"

    assert "neatbalstīsim" in _words(_planner(tdb, "--show", str(DOC), str(ZIV_EDM))["turns"])
    assert _planner(tdb, "--show", str(DOC), str(ZIV_EDU))["turns"] == []
    assert "īres reģistru" in _words(_planner(tdb, "--show", str(DOC), str(DAUG))["turns"])
    abu = _words(_planner(tdb, "--show", str(DOC), str(ABU))["turns"])
    assert "finansējumu slimnīcām" in abu
    assert "termiņu 29. oktobri" not in abu and "vērtspapīru" not in abu and "Kalniņ" not in abu
    # Vienādi iniciāļi → pilns vārds galvenē; arī forma bez etiķetes ir robeža.
    inese = _words(_planner(tdb, "--show", str(DOC), str(INESE))["turns"])
    irma = _words(_planner(tdb, "--show", str(DOC), str(IRMA))["turns"])
    assert "aizsardzībai" in inese and "papildināšu" in inese and "pie galda" not in inese
    assert "pie galda" in irma and "papildināšu" not in irma

    rep = _planner(tdb, "--report")
    doc = rep["docs"][str(DOC)]
    assert doc["headers"] == {"label": 5, "inline": 2, "malformed": 1}
    assert doc["assigned_turns"] == 7
    assert doc["unassigned"] == {"bojāts pieteikums": 1}
    assert doc["sitting_day"] == "2026-10-15"


def test_save_analysis_accepts_only_the_speakers_own_words(tdb):
    from src.analyze import save_analysis

    def save(pid, claims, empty=None):
        return save_analysis(pid=pid, analysis_date="2026-10-23", sentiment=0.0, topics=["t"],
                             quotes=[], brief="Testa pārskats ar garumzīmēm ā ē ī ū.", confidence=0.7,
                             claims=claims, empty_doc_ids=empty)

    def claim(doc, topic, stance, support, quote, stated_at=None):
        return {"document_id": doc, "topic": topic, "stance": stance, "support": [support],
                "quote": quote, "confidence": 0.7, "salience": 0.5, "stated_at": stated_at,
                "reasoning": "Runātāja paša vārdi stenogrammā ar garumzīmēm ā ē ī ū."}

    def stamped(pid, doc):
        db = get_db(tdb)
        row = db.execute("SELECT extracted_at FROM document_politicians WHERE document_id=? AND politician_id=?",
                         (doc, pid)).fetchone()
        db.close()
        return row["extracted_at"] is not None

    # Own words, publication date given → stored with the SITTING day.
    ok = save(ZIV_EDM, [claim(DOC, "Mājokļi", "Neatbalsta Civillikuma grozījumus, jo tie sadārdzinās īri.",
                              "Mēs šos grozījumus neatbalstīsim",
                              "Mēs šos grozījumus neatbalstīsim, jo tie sadārdzinās īri.", "2026-10-23")])
    assert ok["status"] == "success", ok
    db = get_db(tdb)
    assert db.execute("SELECT stated_at FROM claims WHERE id=?", (ok["claim_ids"][0],)).fetchone()[0] \
        == "2026-10-15 00:00:00"
    db.close()
    assert stamped(ZIV_EDM, DOC)

    # Own support, another speaker's quote → refused, pair stays pending.
    bad = save(JUDINS, [claim(DOC, "Tieslietas", "Atbalsta Civillikuma grozījumus īrnieku aizsardzībai.",
                              "Es aicinu atbalstīt grozījumus Civillikumā",
                              "Mēs šos grozījumus neatbalstīsim")])
    assert [f["type"] for f in bad["failures"]] == ["not_in_speaker_turns"], bad
    assert not stamped(JUDINS, DOC)

    # Mixed result for one speaker: one stored, one refused (chair text) → still pending.
    mixed = save(ABU, [
        claim(DOC, "Veselība", "Atbalsta grozījumus un papildu finansējumu slimnīcām.",
              "Ministrija atbalsta grozījumus", "Ministrija atbalsta grozījumus un piedāvā papildu finansējumu slimnīcām."),
        claim(DOC, "Budžets un finanses", "Aicina dot vārdu ministram.",
              "Vārds veselības ministram", "Vārds veselības ministram.")])
    assert len(mixed["claim_ids"]) == 1 and [f["type"] for f in mixed["failures"]] == ["not_in_speaker_turns"]
    assert not stamped(ABU, DOC)

    # Arī `stance_too_long` ir atteikums: jaukts iznākums pāri atstāj rindā.
    long_ = save(DAUG, [
        claim(DOC, "Mājokļi", "Atbalsta īres reģistru.", "Es atbalstu priekšlikumu par īres reģistru",
              "Es atbalstu priekšlikumu par īres reģistru."),
        claim(DOC, "Tieslietas", " ".join(["garš"] * 50) + " ā.", "Paldies, kolēģi. Es atbalstu", None)])
    assert len(long_["claim_ids"]) == 1 and [f["type"] for f in long_["failures"]] == ["stance_too_long"]
    assert not stamped(DAUG, DOC)

    # A web document keeps today's rule: mixed result still stamps.
    web = save(JUDINS, [
        claim(WEB, "Tieslietas", "Atbalsta Civillikuma grozījumus īrnieku aizsardzībai.",
              "Civillikuma grozījumi aizsargās īrniekus", None),
        claim(WEB, "Mājokļi", "Atbalsta īres reformu.", "šis teksts rakstā nav atrodams", None)])
    assert len(web["claim_ids"]) == 1 and [f["type"] for f in web["failures"]] == ["support_not_in_source"]
    assert stamped(JUDINS, WEB)


def test_routine_step_and_late_sitting_stays_out_of_the_day_brief(tdb, monkeypatch):
    """D fāze (2026-12-22). Krīt, ja jauna stenogramma rutīnas statusā nav redzama vai
    solis paliek zaļš, kamēr runātājs gaida; ja apstrādes dienas pārskatā (vai lapas
    saitē uz to) nonāk vecās sēdes pozīcija; ja kopā ar to pazūd preses pozīcija."""
    from src.briefs import brief_day_politician_ids, generate_daily_brief
    from src.routine import check_routine

    def step(day="2026-10-23"):
        return check_routine(day, db_path=tdb)["steps"]["transcripts"]

    first = step()
    # 4 gaida; Inesei un Irmai nav saites (--link-missing).
    assert first["status"] == "missing" and f"dok. {DOC}" in first["details"], first
    assert "gaida 4" in first["details"] and "bez saites 2" in first["details"], first

    db = get_db(tdb)
    db.execute("UPDATE document_politicians SET extracted_at='2026-10-23 15:00:00' WHERE document_id=? AND politician_id=?",
               (DOC, JUDINS))
    db.commit()
    assert step()["status"] == "partial"
    db.execute("UPDATE document_politicians SET extracted_at='2026-10-23 15:00:00' WHERE document_id=?", (DOC,))
    db.commit()
    assert step()["status"] == "partial", "speakers without a junction row are still unread"
    db.executemany("INSERT INTO document_politicians (document_id, politician_id, role, extracted_at) "
                   "VALUES (?, ?, 'subject', '2026-10-23 15:00:00')", [(DOC, INESE), (DOC, IRMA)])
    # Sēde 15.10., apstrādāta 20.10. — 7 dienu logā.
    db.executemany(
        "INSERT INTO claims (opponent_id, document_id, topic, stance, source_url, stated_at, created_at, confidence, salience) "
        "VALUES (?, ?, ?, ?, ?, '2026-10-15 00:00:00', '2026-10-20 16:00:00', 0.8, 0.9)",
        [(ZIV_EDM, DOC, "Tieslietas", "Tribīnē iebilst pret īres grozījumiem.", URL),
         (JUDINS, WEB, "Tieslietas", "Presē atbalsta īres grozījumus.", "https://www.lsm.lv/raksts/x1")])
    db.commit()
    assert step()["status"] == "n/a"

    brief = generate_daily_brief(tdb, "2026-10-20")
    assert "Presē atbalsta" in brief and "Tribīnē iebilst" not in brief
    assert "Tribīnē iebilst" in generate_daily_brief(tdb, "2026-10-15")
    assert brief_day_politician_ids(db)["2026-10-20"] == {JUDINS}

    # Sākumlapas 28 dienu līkne: sēdes runa pieder sēdes dienai, prese — ielādes dienai.
    from datetime import date

    from src.render import dashboard
    lines: list[list[int]] = []
    monkeypatch.setattr(dashboard, "today_lv", lambda: date(2026, 10, 22))
    monkeypatch.setattr(dashboard, "_sparkline_svg", lambda values, **k: lines.append(values) or "")
    dashboard._fetch_hero_v2_data(db)
    positions, _, active = lines
    for line in (positions, active):
        assert (line[-3], line[-8]) == (1, 1), "20.10. tikai prese, 15.10. tikai sēde"
    db.close()


def test_reporter_keeps_committee_voice_through_amendments_but_not_into_debate():
    """Ziņotājs lasa priekšlikumus pa vienam: bez atzīmes komisijas lēmumu glabātu kā viņa pozīciju."""
    from src.vestnesis import speaker_turns

    turns = speaker_turns("\n".join([
        "Sēdes vadītāja. Juridiskās komisijas vārdā – deputāts Andrejs Judins.",
        "A. Judins (JV).", "Pirmais priekšlikums. Atbalstīts.",
        "Sēdes vadītāja. Deputāti piekrīt.",
        "A. Judins. Otrais priekšlikums. Nav atbalstīts.",
        "Sēdes vadītāja. Deputāti piekrīt.",
        "A. Judins. Trešais priekšlikums. Atbalstīts.",
        "Sēdes vadītāja. Vārds deputātam Edmundam Zivtiņam.",
        "E. Zivtiņš (LPV).", "Mēs to neatbalstīsim.",
        "Sēdes vadītāja. Vārds deputātam Andrejam Judinam.",
        "A. Judins (JV).", "Es personīgi domāju citādi.",
    ]))
    assert [(t.surname, t.committee_voice) for t in turns] == [
        ("Judins", True), ("Judins", True), ("Judins", True), ("Zivtiņš", False), ("Judins", False)]
