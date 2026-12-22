"""Statistikas lapu aprēķins: ``src/csp/tables.py`` konfigurācija,
``src/csp/insights.py`` (salīdzinājums ar gadu iepriekš, teikums) un
``render_statistika`` pār mazu pagaidu ``csp.db``, ieskaitot bloku «Ko saka
politiķi» (``src/csp/positions.py``).

Kļūmes, ko šie testi noķer (dzīvajā lapā līdz 2026-12-19): procenti no
procentiem (inflācija 3,4 → 2,6 % kā «−23,5 %»), procenti no negatīva saldo,
mēneša vai ceturkšņa salīdzinājums bez sezonas, notikumi, kas pazūd starp
ceturkšņa punktiem.

**DB: pagaidu** (``tmp_path`` → ``<repo>/.pytest-tmp``). **Tīkls: nav.**
"""

from __future__ import annotations

import json
import re

import pytest
import yaml
from freezegun import freeze_time

from src.csp import db as csp_db
from src.csp import positions
from src.csp import sync as csp_sync
from src.csp.insights import compare, period_index, period_name, sentence, yoy_pct
from src.csp.tables import DASHBOARD_ORDER, FREQ_PERIODS_PER_YEAR, TABLES

NB = "\u00a0"
REQUIRED_KEYS = {
    "path", "label", "domain", "group", "freq", "unit", "history_years", "query",
    "value_indicator", "topics", "keywords", "breakdown", "change", "decimals",
    "format_value", "note",
}


# --- tables.py -------------------------------------------------------------


def test_dashboard_order_covers_every_table_and_keeps_groups_together():
    """Galds, kas ir ``TABLES``, bet nav ``DASHBOARD_ORDER``, tiek sinhronizēts
    un nekad neparādās; izjaukta grupa tabulā dotu to pašu virsrakstu divreiz."""
    assert len(DASHBOARD_ORDER) == len(set(DASHBOARD_ORDER)) == len(TABLES) == 10
    assert set(DASHBOARD_ORDER) == set(TABLES)
    groups = [TABLES[t]["group"] for t in DASHBOARD_ORDER]
    switches = sum(a != b for a, b in zip(groups, groups[1:], strict=False))
    assert switches == len(set(groups)) - 1


def test_every_table_is_complete_and_formats_any_value():
    for table_id, cfg in TABLES.items():
        missing = REQUIRED_KEYS - set(cfg)
        assert not missing, f"{table_id} trūkst: {sorted(missing)}"
        assert cfg["freq"] in FREQ_PERIODS_PER_YEAR, table_id
        for value in (-1234.5, 0.0, 0.1, 1_500_000.0):
            assert isinstance(cfg["format_value"](value), str), (table_id, value)


def test_percent_indicators_are_never_compared_in_percent():
    """Procenti no procentiem ir tieši tā kļūda, kas stāvēja dzīvajā lapā."""
    percent = [t for t, cfg in TABLES.items() if "%" in cfg["unit"]]
    assert len(percent) == 5
    assert {TABLES[t]["change"] for t in percent} == {"pp"}


def test_configured_topics_are_pinned_including_the_one_that_is_not_canonical():
    """Raksturojums, ne apstiprinājums.

    ``populate_metadata_and_topics`` raksta ``topic_links.topic`` NEIZEJOT caur
    ``src.topic_map.normalize_topic`` — atšķirībā no ``store_claim()``. 8 no 11
    ievadītajām tēmām normalizējas pašas uz sevi; ``'Demogrāfija'`` (IRS010m,
    IBE010) normalizētos uz ``'Sociālā politika'``, tāpēc DB glabājas forma,
    kas nesakrīt ar 35 kanonisko grupu konvenciju. Kopš 35. tēmas (2026-10-22)
    tāpat ``'Uzņēmējdarbība'`` (KRE020m) → ``'Ekonomika un uzņēmējdarbība'``;
    līdz tam tā gāja cauri nemainīta, kaut arī nebija kanoniska.
    Šodien tas nevienam nesāp,
    jo ``topic_links`` nav neviena lasītāja (grep pār ``src/``: 0), bet tas ir
    tieši tāda forma, kas sabojā tēmu grupēšanu, tiklīdz lasītājs parādās.
    """
    from src.topic_map import normalize_topic

    drifting = {
        (table_id, topic)
        for table_id, cfg in TABLES.items()
        for topic in cfg["topics"]
        if normalize_topic(topic) != topic
    }
    assert drifting == {
        ("IRS010m", "Demogrāfija"),
        ("IBE010", "Demogrāfija"),
        ("KRE020m", "Uzņēmējdarbība"),
    }
    assert normalize_topic("Demogrāfija") == "Sociālā politika"
    assert normalize_topic("Uzņēmējdarbība") == "Ekonomika un uzņēmējdarbība"


# --- insights.py -----------------------------------------------------------


@pytest.mark.parametrize("table_id,before,now,expect", [
    ("PCI021m", 3.4, 2.6, f"\u22120,8{NB}procentpunkti"),
    ("NVA011m", 4.7, 4.6, f"\u22120,1{NB}procentpunkts"),
    ("NNI030", 33.0, 34.0, f"+1{NB}procentpunkts"),
    ("VFV050", 45.723, 46.172, f"+0,5{NB}procentpunkti"),   # 46,2 − 45,7, ne 0,449
    ("KRE020m", -7.9, -7.2, f"+0,7{NB}punkti"),
    ("DSV010m", 1806.0, 1878.0, f"+4,0{NB}%"),
    ("IRS010m", 1847.8, 1826.8, f"\u221221{NB}000{NB}cilvēku"),
    ("IBE010", -4236.0, -1291.0, f"+2{NB}945{NB}cilvēki"),
    ("PCI021m", 2.6, 2.6, "bez izmaiņām"),
])
def test_change_against_a_year_ago_uses_the_right_unit(table_id, before, now, expect):
    """Iepriekšējais mēnesis (99) apzināti cits: salīdzina ar gadu, ne ar to."""
    values = [("2025M11", before), ("2026M10", 99.0), ("2026M11", now)]
    assert compare(values, TABLES[table_id])["text"] == expect


def test_no_comparison_without_the_same_period_a_year_ago():
    assert compare([("2025M10", 1.0), ("2026M11", 2.0)], TABLES["PCI021m"]) is None


def test_yoy_pct_turns_gdp_levels_into_growth():
    levels = [("2024Q3", 100.0), ("2024Q4", 200.0), ("2025Q3", 102.0), ("2025Q4", 190.0)]
    assert yoy_pct(levels) == [("2025Q3", pytest.approx(2.0)), ("2025Q4", pytest.approx(-5.0))]


@pytest.mark.parametrize("period,nominative,locative", [
    ("2026M11", "2026. gada novembris", "2026. gada novembrī"),
    ("2026Q3", "2026. gada 3. ceturksnis", "2026. gada 3. ceturksnī"),
    ("2025", "2025. gads", "2025. gadā"),
])
def test_period_names(period, nominative, locative):
    assert period_name(period) == nominative
    assert period_name(period, locative=True) == locative


@pytest.mark.parametrize("period", ["2026-11", "2026M13", "2026Q5", "nezināms"])
def test_an_unknown_period_format_names_itself(period):
    """T12: CSP formāta maiņa jāredz uzreiz, ne kā nepareiza laika ass."""
    with pytest.raises(ValueError, match=re.escape(repr(period))):
        period_index(period)


@pytest.mark.parametrize("table_id,period,ago,before,now,expect", [
    ("PCI021m", "2026M11", "2025M11", 3.8, 3.5,
     f"2026. gada novembrī patēriņa cenas bija par 3,5{NB}% augstākas nekā pirms gada. "
     f"Gadu iepriekš inflācija bija 3,8{NB}%."),
    ("PCI021m", "2026M11", "2025M11", 0.0, -0.5,
     f"2026. gada novembrī patēriņa cenas bija par 0,5{NB}% zemākas nekā pirms gada. "
     f"Gadu iepriekš inflācija bija 0,0{NB}%."),
    ("ISP010c", "2026Q3", "2025Q3", -1.2, 2.2,
     f"2026. gada 3. ceturksnī ekonomika bija par 2,2{NB}% lielāka nekā pirms gada. "
     f"Gadu iepriekš kritums bija 1,2{NB}%."),
    ("NVA011m", "2026M11", "2025M11", 4.7, 4.6,
     f"2026. gada novembrī reģistrētais bezdarbs bija 4,6{NB}%, "
     f"par 0,1{NB}procentpunktu zemāks nekā pirms gada."),
    ("NVA011m", "2026M11", "2025M11", 4.6, 4.6,
     f"2026. gada novembrī reģistrētais bezdarbs bija 4,6{NB}%, tikpat, cik pirms gada."),
    ("IBE010", "2025", "2024", -4236.0, -1291.0,
     f"2025. gadā no Latvijas izbrauca par 1{NB}291{NB}cilvēku vairāk, nekā iebrauca. "
     f"Gadu iepriekš no Latvijas izbrauca par 4{NB}236{NB}cilvēkiem vairāk, nekā iebrauca."),
    ("IBE010", "2025", "2024", -3.0, 22028.0,
     f"2025. gadā Latvijā iebrauca par 22{NB}028{NB}cilvēkiem vairāk, nekā izbrauca. "
     f"Gadu iepriekš no Latvijas izbrauca par 3{NB}cilvēkiem vairāk, nekā iebrauca."),
])
def test_sentence_reads_as_latvian(table_id, period, ago, before, now, expect):
    assert sentence(table_id, [(ago, before), (period, now)], TABLES[table_id]) == expect


# --- render_statistika pār pagaidu csp.db -----------------------------------


@pytest.fixture
def small_site(tmp_path, monkeypatch):
    """Trīs rādītāji; pārējie septiņi bez datiem."""
    from src.render._orchestrator import _make_env
    from src.render.statistika import render_statistika

    conn = csp_db.init_db(str(tmp_path / "csp.db"))
    csp_sync.populate_metadata_and_topics(conn)

    def put(table_id, breakdown, values):
        csp_sync.upsert_rows(conn, table_id, TABLES[table_id]["freq"], [
            {"period": p, "value": v, "breakdown": breakdown} for p, v in values])

    put("DSV010m", "GRS", [("2025M11", 1800.0), ("2026M11", 1890.0)])
    put("DSV010m", "NET", [("2025M11", 1300.0), ("2026M11", 1400.0)])
    put("VFV050", "TOTAL", [("2024", 18796.0), ("2025", 20153.0)])
    put("VFV050", "GD_PC_GDP", [("2024", 45.7), ("2025", 46.2)])
    put("IRS010m", "_total_", [("2008M07", 2190.0), ("2008M10", 2180.0), ("2009M01", 2160.0)])
    conn.close()
    events = tmp_path / "events.yaml"
    events.write_text('events:\n  - {date: "2008-09-15", label: "Krīze starp punktiem", category: crisis}\n',
                      encoding="utf-8")
    claims, verdicts = _position_cases()
    monkeypatch.setattr(positions, "VERDICTS_PATH", tmp_path / "verdicts.yaml")
    positions.VERDICTS_PATH.write_text(yaml.safe_dump(verdicts, allow_unicode=True), encoding="utf-8")
    site = tmp_path / "atmina"
    with freeze_time("2026-12-19 12:00:00"):
        render_statistika(_make_env(), site, claims, tmp_path / "csp.db", events)
    return site


def _position_cases():
    """Valsts parādam lapā drīkst nonākt tikai piecas jaunākās «rāda»."""
    claims, verdicts = [], {"VFV050": {}, "DSV010m": {}}

    def add(table, who, day, stance, rada=True, reviewed=None, **extra):
        cid = len(claims) + 1
        claims.append({
            "id": cid, "opponent_id": who, "politician_name": f"Politiķis {who}", "slug": f"p{who}",
            "party": "Partija", "relationship_type": "tracked", "speaker_id": None,
            "review_status": None, "source_url": f"https://example.com/{cid}",
            "source_domain": "example.com", "date_iso": day, "stance": stance, **extra})
        if rada is not None:
            verdicts[table][cid] = {"rada": rada, "hash": positions.stance_hash(reviewed or stance),
                                    "iemesls": "tests"}

    debt = "Uzskata, ka valsts parāds jāsamazina"
    add("VFV050", 1, "2026-12-01", f"{debt} (rāda: 1)")
    add("VFV050", 1, "2026-11-01", f"{debt} (vecāka no tā paša politiķa)")
    add("VFV050", 2, "2026-12-03", f"{debt} (rāda: 2)")
    add("VFV050", 3, "2026-06-01", f"{debt} (rāda: 3)")
    add("VFV050", 9, "2026-05-01", f"{debt} (rāda: 4)")
    add("VFV050", 10, "2026-04-01", f"{debt} (rāda: 5)")
    add("VFV050", 11, "2026-03-01", f"{debt} (sestā)")
    add("VFV050", 12, "2026-12-14", f"{debt} (gaida pārbaudi)", review_status="needs_review")
    add("VFV050", 13, "2026-12-15", f"{debt} (teicis cits)", speaker_id=99)
    add("VFV050", 4, "2026-12-10", f"{debt} (noraidīta)", rada=False)
    add("VFV050", 5, "2026-12-11", f"{debt} (nepārskatīta)", rada=None)
    add("VFV050", 6, "2026-12-12", f"{debt} (pēc pārskatīšanas labota)", reviewed=debt)
    add("VFV050", 7, "2025-12-01", f"{debt} (vecāka par gadu)")
    add("VFV050", 8, "2026-12-13", f"{debt} (iestāde)", relationship_type="organization")
    # Divas apstiprinātas: par maz, algas lapā bloka nav.
    add("DSV010m", 1, "2026-12-01", "Vērtē, ka vidējā alga aug")
    add("DSV010m", 2, "2026-12-01", "Vērtē, ka vidējā alga ir zema")
    return claims, verdicts


def _cells(site):
    bs4 = pytest.importorskip("bs4")
    soup = bs4.BeautifulSoup((site / "statistika.html").read_text(encoding="utf-8"), "html.parser")
    return {r.select_one("a").text: (r.select_one(".stat-tbl-value").text, r.select_one(".stat-tbl-change").text)
            for r in soup.select(".stat-row")}


def test_overview_shows_only_the_configured_series(small_site):
    """Neto alga un parāds eiro ir tajā pašā ``table_id``; sajauktas sērijas
    dotu GRS↔NET starpību laika izmaiņas vietā."""
    assert _cells(small_site) == {
        "Vidējā bruto alga": (f"1{NB}890{NB}€", f"+5,0{NB}%"),
        "Valsts parāds": (f"46,2{NB}% no IKP", f"+0,5{NB}procentpunkti"),
        "Iedzīvotāju skaits": (f"2{NB}160{NB}000", "—"),
    }


def test_chart_axis_is_even_and_keeps_events_between_points(small_site):
    """Iedzīvotāju skaits līdz 2011. gadam ir pa ceturkšņiem: ass agrāk saspieda
    šos gadus, un 2008. gada septembra notikums pazuda."""
    html = (small_site / "statistika" / "IRS010m.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r'id="stat-detail">(.*?)</script>', html, re.S)[1])
    assert len(data["periods"]) == 7 and data["values"].count(None) == 4
    assert data["events"] == [{"period": "2008M09", "text": "Krīze starp punktiem",
                               "category": "crisis", "y": 2190000.0}]


def test_politician_block_shows_only_reviewed_positions(small_site):
    """Vārdu likums viens pats rādīja arī pozīcijas, kas nav par rādītāju;
    nepārskatīta vai pēc pārskatīšanas labota pozīcija lapā nonākt nedrīkst."""
    bs4 = pytest.importorskip("bs4")

    def page(table_id):
        html = (small_site / "statistika" / f"{table_id}.html").read_text(encoding="utf-8")
        return bs4.BeautifulSoup(html, "html.parser")

    rows = page("VFV050").select(".stat-position")
    assert [re.search(r"\((.*)\)", r.select_one(".stat-position-text").text)[1] for r in rows] == [
        "rāda: 2", "rāda: 1", "rāda: 3", "rāda: 4", "rāda: 5"]
    first = rows[0]
    assert first.time.text == "03.12.2026"
    assert [a["href"] for a in first.select("a")] == ["../politiki/p2.html", "https://example.com/3"]
    assert "Partija" in first.select_one(".stat-position-who").text
    for table_id in ("DSV010m", "IRS010m"):
        assert not page(table_id).select(".stat-positions"), table_id


def test_review_script_writes_all_decisions_or_none(tmp_path, monkeypatch, capsys):
    """Kļūdains vai dublēts ieraksts nedrīkst klusi pazust starp pareizajiem, un
    «jā» nedrīkst attiekties uz tekstu, kas mainīts pēc izvērtēšanas."""
    from scripts import statistika_pozicijas as review
    from src.db import init_db

    claims, _ = _position_cases()
    monkeypatch.setattr(review, "_fetch_claims", lambda db: claims)
    store = tmp_path / "verdicts.yaml"
    store.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(positions, "VERDICTS_PATH", store)
    db = tmp_path / "x.db"
    init_db(str(db))
    decisions = tmp_path / "lemumi.yaml"

    def apply(text):
        decisions.write_text(text, encoding="utf-8")
        with freeze_time("2026-12-19 12:00:00"):
            return review.main(["--db", str(db), "--apply", str(decisions)])

    h = {c["id"]: positions.stance_hash(c["stance"]) for c in claims}
    good = f'VFV050:\n  1: [jā, "{h[1]}", "par parādu"]\n  4: [nē, "{h[4]}", "par citu"]\n'
    for bad, named in ((f'  999: [jā, "{h[1]}", "nav tādas"]', "VFV050 999"),
                       (f'  2: [varbūt, "{h[2]}", "?"]', "VFV050 2"),
                       ('  3: [jā, "00000000", "vecs teksts"]', "VFV050 3"),
                       (f'  1: [nē, "{h[1]}", "dublēts"]', "atkārtojas: 1")):
        assert apply(f"{good}{bad}\n") == 1
        assert named in capsys.readouterr().err
        assert store.read_text(encoding="utf-8") == "{}"

    assert apply(good) == 0
    saved = positions.load_verdicts()["VFV050"]
    assert {i: v["rada"] for i, v in saved.items()} == {1: True, 4: False}
    assert f"  3 {h[3]} ·" in capsys.readouterr().out
