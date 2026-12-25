"""Balsojumu lapas pārskatāmības slānis (plāns 2026-09-04; sēdes protokols 2026-12-24).

Sedz to, ko lasītājs redz, nevis to, kas kodā ir uzrakstīts:

* šablons — mēneša filtrs, «Frakcija dalījās», frakciju grupas;
* `assets/bmv1.js` — sēdes sadaļas, jautājumu grupēšana, atvērtā rinda un filtri
  tiek IZPILDĪTI node vidē pret sintētisku kompakto JSON, nevis meklēti ar grep.
  Grep pateiktu, ka funkcija eksistē; izpilde pasaka, ka tā strādā.

JS vārti krīt, ja `node` nav pieejams — klusa izlaišana nozīmētu, ka klienta
puse mēnešiem stāv nepārbaudīta (CLAUDE.md § vārti ar saucēju).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
from jinja2 import Environment

from src.render.votes import _faction_sort_key
from src.render._orchestrator import _make_env

_ROOT = Path(__file__).resolve().parents[1]
_TEMPLATE = Path("templates/balsojumi.html.j2")
_BMV1 = _ROOT / "assets" / "bmv1.js"


def test_faction_sort_key_puts_canonical_first_then_alphabetical():
    order = sorted(["Ārpus frakcijām", "ZZS", "AS", "S!", "JV"], key=_faction_sort_key)
    assert order[:3] == ["AS", "JV", "ZZS"]
    assert set(order[3:]) == {"S!", "Ārpus frakcijām"}


# ──────────────────────────────────────────────────────────────────
# Šablons
# ──────────────────────────────────────────────────────────────────

def _env() -> Environment:
    env = _make_env()
    env.globals["assets_version"] = "test"
    env.filters["lv_date"] = lambda s: s or ""
    env.filters["safe_url"] = lambda u: u or ""
    env.filters["safe_json"] = lambda v: v
    return env


def _render(**overrides) -> str:
    ctx = dict(
        votes=[],
        vote_topics=[],
        deputies=[
            {"name": "Anna Ābele", "faction": "JV"},
            {"name": "Bruno Bērzs", "faction": "JV"},
            {"name": "Cilda Cīrule", "faction": "ZZS"},
        ],
        vote_sessions=["2026-08-20", "2026-08-13", "2026-07-02"],
        vote_months=["2026-08", "2026-07"],
        session_alias={"2026-08-13": "2026-08-14"},
        split_factions=["JV", "ZZS"],
        metrics={"total": 8012},
    )
    ctx.update(overrides)
    return _env().get_template("balsojumi.html.j2").render(**ctx)


def test_month_filter_and_session_options_carry_month_scope():
    html = _render()
    assert 'id="month-select"' in html
    assert 'data-value="2026-08"' in html
    assert "2026. g. augusts" in html
    # Katrai sēdes opcijai jābūt data-month — bez tā sašaurināšana klusi neko nedara.
    session_opts = re.findall(r'data-value="(\d{4}-\d{2}-\d{2})"[^>]*', html)
    assert len(session_opts) == 3
    for d in ("2026-08-20", "2026-08-13", "2026-07-02"):
        assert f'data-value="{d}" data-month="{d[:7]}"' in html
    # Sēde, kas beidzās pēc pusnakts: vecā saite ?sede=2026-08-14 joprojām der.
    assert 'data-month="2026-08" data-alias="2026-08-14"' in html


def test_deputy_filter_has_faction_group_headers():
    html = _render()
    assert '<div class="multi-select-group" role="presentation" data-group="JV">JV</div>' in html
    assert 'data-group="ZZS">ZZS</div>' in html
    # Viens virsraksts uz frakciju, ne uz deputātu.
    assert html.count('class="multi-select-group"') == 2


def test_split_only_toggle_present():
    html = _render()
    assert 'id="vote-split-toggle"' in html
    assert re.findall(r'data-faction="([^"]+)"', html) == ["JV", "ZZS"]


def test_template_stays_free_of_inline_js():
    """Papildu vārti tieši šai lapai — sk. tests/test_no_inline_js.py."""
    raw = (_ROOT / _TEMPLATE).read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)", raw)
    assert not re.search(r"""\son[a-z]+\s*=\s*["']""", raw)


# ──────────────────────────────────────────────────────────────────
# assets/bmv1.js — izpildīts, nevis grepēts
# ──────────────────────────────────────────────────────────────────

def _vote(i, date_str, motif, result, *, doc_nr=None, summary=None, factions=None,
          tot=(50, 10, 5), kind=None):
    v = {
        "i": i, "vid": 1000 + i, "d": date_str, "t": "10:00", "m": motif,
        "r": result, "tp": "Valsts pārvalde", "tot": list(tot), "uni": False,
        "f": factions if factions is not None else [{"f": "JV", "p": 5, "n": 0, "a": 0, "x": 0}],
        "co": 0,   # _FIXTURE["coalitions"][0] — valdība balsojuma brīdī
    }
    if kind:
        v["k"] = kind   # votes_matrix.py::vote_kind
    if doc_nr:
        v["doc_nr"] = doc_nr
    if summary:
        v["s"] = summary
    return v


# 5 votes on 20.08 (2 accepted, 1 rejected, 2 other) + 2 on 13.08.
# Index 0 is the OLDEST — the compact array is chronological ASC.
_SPLIT_FB = [
    {"f": "JV", "p": 3, "n": 3, "a": 2, "x": 0},   # 3/8 = 37,5% → dalīts
    {"f": "ZZS", "p": 6, "n": 0, "a": 0, "x": 0},
]
_FIXTURE = {
    "meta": {
        "version": 1, "generated_at": "2026-09-04T12:00:00",
        "votes_total": 7,
        "encoding": "P=Par,N=Pret,A=Atturas,X=Nebalsoja,.=absent",
        "all_dates": ["2026-08-20", "2026-08-13"],
    },
    "votes": [
        _vote(0, "2026-08-13", "Grozījumi Sporta likumā (900/Lp14), 1.lasījums", "Pieņemts", doc_nr="900/Lp14"),
        _vote(1, "2026-08-13", "Deputātu klātbūtnes reģistrācija", None),
        _vote(2, "2026-08-20", "Grozījumi Izglītības likumā (1467/Lp14), 1.lasījums", "Pieņemts", doc_nr="1467/Lp14"),
        _vote(3, "2026-08-20", "Par priekšlikumu Nr.1. Grozījumi Izglītības likumā (1467/Lp14), 2.lasījums",
              "Noraidīts", doc_nr="1467/Lp14", kind="a",
              summary="Likumprojekts pirmajā lasījumā vienbalsīgi pieņemts (84 par).",
              factions=_SPLIT_FB),
        _vote(4, "2026-08-20", "Grozījumi Krimināllikumā (1502/Lp14), nodošana komisijām", "Nod. kom.", doc_nr="1502/Lp14", kind="r",
              factions=[{"f": "JV", "p": 5, "n": 0, "a": 0, "x": 0},
                        {"f": "ārpusfrakciju", "p": 5, "n": 4, "a": 0, "x": 0}]),
        _vote(5, "2026-08-20", "Grozījumi Notariāta likumā (1320/Lp14), 3.lasījums", "Likums", doc_nr="1320/Lp14", tot=(80, 0, 0)),
        _vote(6, "2026-08-20", "Grozījumi Šengenas likumā (1482/Lp14), 2.lasījums, steidzams", "Pieņemts", doc_nr="1482/Lp14",
              factions=[{"f": "ZZS", "p": 0, "n": 0, "a": 19, "x": 1}]),
    ],
    "coalitions": [["JV", "NA", "ZZS"]],
    "factions": [
        {"f": "JV", "c": "#3b82f6", "cs": "coalition", "m": [1]},
        {"f": "ZZS", "c": "#84cc16", "cs": "coalition", "m": [2]},
    ],
    "politicians": {
        "1": {"n": "Anna Ābele", "f": "JV", "s": "anna-abele", "pp": 1, "v": "PPPPPPP",
              "sum": [7, 0, 0, 0], "att": 100},
        "2": {"n": "Cilda Cīrule", "f": "ZZS", "s": "cilda-cirule", "pp": 1, "v": "..PPPPP",
              "sum": [5, 0, 0, 0], "att": 71},
    },
}

_DRIVER = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const data = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const calls = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));

// Minimāls pārlūka kontūrs. bmv1.js ielādes brīdī tikai reģistrē funkcijas;
// document/location tiek aiztikti vēlāk, un arhīva ceļš tos neizmanto.
global.window = global;
global.document = {
  getElementById: () => null,
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener: () => {},
};
global.location = { hash: '', search: '' };
global.fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve(data) });

// Kā pārlūkā: sgv1.js (defer) jau izpildīts, kad bmv1 zīmē kartītes pēc
// datu ielādes — no tā nāk kopīgais window.atminaLvDate.
eval(fs.readFileSync(process.argv[5], 'utf8'));
eval(src);

(async () => {
  const out = [];
  for (const c of calls) {
    const r = await new Promise((res, rej) => {
      window.balsojumiArchiveRender(
        'recent.json', 'full.json', c.filters, c.opts,
        (r) => res(r), (m) => rej(new Error(m)),
      );
    });
    // Slinkie bloki: tas, ko blv1.js ieliek <details> pirmajā atvēršanā.
    r.tracked = {}; r.detail = {}; r.sitting = {}; r.find = window.balsojumiFindDeputies(c.find || '');
    const vids = html => [...html.matchAll(/<details class="bv-row[^>]*data-vid="(\d+)"[^>]*?(?: data-rest="([\d,]+)")?>/g)];
    const add = html => vids(html).forEach(m => {
      r.detail[m[1]] = window.balsojumiDetail(m[1], m[2] ? m[2].split(',') : [], c.filters);
      r.tracked[m[1]] = window.balsojumiTrackedHtml(Number(m[1]));
      add(r.detail[m[1]]);
    });
    for (const m of r.html.matchAll(/<details class="bv-sitting is-closed" data-date="([^"]+)"/g)) {
      r.sitting[m[1]] = window.balsojumiSitting(m[1], c.filters);
      add(r.sitting[m[1]]);
    }
    add(r.html);
    out.push(r);
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e && e.stack || String(e)); process.exit(1); });
"""


def _run_archive(calls: list[dict], data: dict | None = None) -> list[dict]:
    """Izpilda assets/bmv1.js::balsojumiArchiveRender node vidē."""
    node = shutil.which("node")
    if not node:
        pytest.fail(
            "node nav pieejams — klienta puses vārti nedrīkst klusi izlaisties; "
            "uzstādi Node.js vai palaid šo testu vidē, kur tas ir."
        )
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        (tmp / "driver.js").write_text(_DRIVER, encoding="utf-8")
        (tmp / "data.json").write_text(json.dumps(data or _FIXTURE, ensure_ascii=False), encoding="utf-8")
        (tmp / "calls.json").write_text(json.dumps(calls, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run(
            [node, str(tmp / "driver.js"), str(_BMV1), str(tmp / "data.json"), str(tmp / "calls.json"),
             str(_ROOT / "assets" / "sgv1.js")],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
    assert proc.returncode == 0, f"node kļūda:\n{proc.stderr}"
    return json.loads(proc.stdout)


def _one(filters=None, opts=None, data=None, **call) -> dict:
    return _run_archive([{"filters": filters or {}, "opts": opts or {"offset": 0}, **call}], data)[0]


def _vids(html: str) -> list[int]:
    return [int(v) for v in re.findall(r'<details class="bv-row[^>]*data-vid="(\d+)"', html)]


def _row(html: str, vid: int) -> str:
    """Vienas rindas <summary> (bez satura, ko ieliek atverot)."""
    return html.split(f'id="vote-{vid}"')[1].split("</summary>")[0]


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_newest_sitting_is_open_and_grouped_by_outcome():
    """Lasītāja uzdevums «kas pēdējā sēdē tika izlemts»: jaunākā sēde atvērta, viena
    rinda uz jautājumu, sadaļas pēc iznākuma; vecākās — aizvērtas rindas."""
    res = _one()
    assert (res["total"], res["units"], res["shown"], res["sectioned"]) == (7, 2, 2, True)
    html = res["html"]
    sections = {h: _vids(body) for h, body in
                re.findall(r'<section class="bv-sec"[^>]*>.*?<h3>(.*?)</h3>(.*?)</section>', html, re.S)}
    # 1003 (priekšlikums) ir 1002 rindas iekšienē, ne atsevišķs jautājums.
    # Likumos vispirms dalītais (50:15), tad vienprātīgais (80:0).
    assert sections == {"Pieņemti likumi": [1006, 1005], "Virzās tālāk": [1002, 1004]}
    assert 'data-rest="1003"' in html and "vēl 1 balsojums<" in _row(html, 1002)
    assert "4 jautājumi, 5 balsojumi" in html
    assert re.findall(r'<details class="bv-sitting is-closed" data-date="([^"]+)"', html) == ["2026-08-13"]
    assert _vids(res["sitting"]["2026-08-13"]) == [1000, 1001]
    # Saucējs: katrs no 7 balsojumiem ir sasniedzams tieši vienā rindā.
    assert sorted(int(v) for v in res["detail"]) == list(range(1000, 1007))


def test_sitting_past_midnight_is_one_sitting():
    """17.12.2026. sēde beidzās 00:10 — agrāk pēdējie 2 balsojumi stāvēja kā jauna diena."""
    data = json.loads(json.dumps(_FIXTURE))
    data["votes"][6].update(d="2026-08-21", t="00:10", sd="2026-08-20")
    res = _one(data=data)
    assert "4 jautājumi, 5 balsojumi" in res["html"]
    for day in ("2026-08-20", "2026-08-21"):
        assert _one({"sessions": [day]}, data=data)["total"] == (5 if day.endswith("20") else 1)


def test_results_group_by_sitting_without_repeating_the_date():
    """Satura filtrs → jautājumi pēc kārtas; lapas robeža sēdes vidū virsrakstu nedublē."""
    dates = lambda r: re.findall(r'bv-sitting-head is-result" data-date="([^"]+)"', r["html"])  # noqa: E731
    page1 = _one({"q": "Grozījumi"}, {"limit": 2, "offset": 0})
    page2 = _one({"q": "Grozījumi"}, {"limit": 2, "offset": 2})
    page3 = _one({"q": "Grozījumi"}, {"limit": 2, "offset": 4})
    assert page1["sectioned"] is False and page1["units"] == 5 and page1["total"] == 6
    assert [dates(p) for p in (page1, page2, page3)] == [["2026-08-20"], [], ["2026-08-13"]]
    assert _vids(page1["html"]) + _vids(page2["html"]) + _vids(page3["html"]) == [1006, 1005, 1004, 1002, 1000]


def test_headline_is_the_plain_sentence_and_law_name_stays():
    data = json.loads(json.dumps(_FIXTURE))
    s = "Nodeva būtu 5 % gadā. Iesniedza valdība."
    data["votes"][0].update(s=s, h=len("Nodeva būtu 5 % gadā."))
    data["votes"][3].update(h=None)
    res = _one({"q": "Sporta"}, data=data)
    row = _row(res["html"], 1000)
    assert '<span class="bv-title">Nodeva būtu 5\u00a0% gadā</span>' in row
    assert ">Grozījumi Sporta likumā<" in row and ">900/Lp14<" in row and ">1. lasījums<" in row
    # Virsrakstā jau pateikto atvērtā rinda neatkārto; oficiālais motīvs tur ir.
    detail = res["detail"]["1000"]
    assert '<p class="vote-summary">Iesniedza valdība.</p>' in detail
    assert "Grozījumi Sporta likumā (900/Lp14), 1.lasījums" in detail
    # Mantots kopsavilkums (bez `h`) nav priekšlikuma virsraksts, un tas ir nosaukts.
    amendment = _one({"q": "priekšlikumu"}, data=data)
    assert '<span class="bv-title">Priekšlikums Nr. 1</span>' in amendment["html"]
    assert "Šis teksts apraksta visu dokumentu" in amendment["detail"]["1003"]
    assert "Šis teksts" not in detail


@pytest.mark.parametrize("motif, result, section", [
    ("Grozījumi likumā (1/Lp14), 3.lasījums", "Pieņemts", "law"),
    ("Grozījumi likumā (1/Lp14), 2.lasījums, steidzams", "Pieņemts", "law"),
    ("Grozījumi likumā (1/Lp14), 2.lasījums", "Pieņemts", "on"),
    ("Grozījumi likumā (1/Lp14), 1.lasījums, steidzams", "Pieņemts", "on"),
    # Starptautiskiem līgumiem pietiek ar diviem lasījumiem.
    ("Par Latvijas un Ruandas nolīgumu par gaisa satiksmi (1/Lp14), 2.lasījums", "Pieņemts", "law"),
    ("Grozījumi Izglītības likumā (1/Lp14), otrreizēja caurlūkošana", "Pieņemts", "law"),
    ("Grozījumi likumā (1/Lp14), 3.lasījums", "Noraidīts", "no"),
])
def test_section_says_whether_the_law_was_adopted(motif, result, section):
    data = json.loads(json.dumps(_FIXTURE))
    data["votes"][6].update(m=motif, r=result, doc_nr="1/Lp14")
    html = _one(data=data)["html"]
    assert 1006 in _vids(html.split(f'data-sec="{section}"')[1].split("</section>")[0])


def test_votes_without_a_document_stay_separate():
    res = _one({"q": "klātbūtnes"})
    assert res["total"] == 1 and _vids(res["html"]) == [1001]
    assert "vote-chain-link" not in res["detail"]["1001"]
    assert 'class="vote-chain-link" data-doc-nr="1467/Lp14"' in _one({"q": "1467"})["detail"]["1002"]


def test_search_ignores_diacritics_on_both_sides():
    """Lasītājs bieži raksta bez garumzīmēm: «izglitiba» → 0 bija 10-16 defekts.
    Arī otrādi — garumzīme vaicājumā atrod to pašu."""
    assert _one(filters={"q": "izglitibas"})["total"] == 2
    assert _one(filters={"q": "IZGLĪTĪBAS"})["total"] == 2
    assert _one(filters={"q": "sengenas"})["total"] == 1
    assert _one(filters={"q": "kriminallikuma"})["total"] == 1


def test_document_number_search_is_exact():
    """«Visi šī dokumenta balsojumi» par 5/Lp15 rādīja arī 75/Lp15 un 115/Lp15 (55, ne 37)."""
    data = json.loads(json.dumps(_FIXTURE))
    data["votes"][0].update(doc_nr="7/Lp14", m="Grozījumi (7/Lp14), 1.lasījums")   # citi: 1467/Lp14
    assert _vids(_one({"q": "7/Lp14"}, data=data)["html"]) == [1000]
    assert _one({"q": "1467/Lp14"}, data=data)["total"] == 2


def test_search_offers_the_deputy_whose_name_was_typed():
    """Vārds meklētājā agrāk deva 0 balsojumu, lai gan lauks sola «pēc vārda»."""
    assert _one(find="abele")["find"] == ["Anna Ābele"]
    assert _one(find="cilda cir")["find"] == ["Cilda Cīrule"]
    assert _one(find="likums")["find"] == [] and _one(find="an")["find"] == []


def test_split_filter_and_row_marker_agree():
    """Viena definīcija (factionIsSplit): filtrs, rindas «dalījās …» un frakciju tabula."""
    res = _one({"splitOnly": True})
    assert res["total"] == 1, "tikai priekšlikuma balsojumam JV ir 3/3/2"
    assert ">dalījās JV<" in _row(res["html"], 1003)
    everything = _one()
    marked = [int(v) for v, d in everything["detail"].items() if "vote-faction-split" in d.split("bv-rest")[0]]
    assert marked == [1003]
    assert _one({"splitOnly": True, "factions": ["JV"]})["total"] == 1
    assert _one({"splitOnly": True, "factions": ["ZZS"]})["total"] == 0
    # Kas nebalsoja, nav balsojis citādi: 4 par + 4 nebalsoja nav dalījums.
    data = json.loads(json.dumps(_FIXTURE))
    data["votes"][6]["f"] = [{"f": "ZZS", "p": 4, "n": 0, "a": 0, "x": 4}]
    assert _one({"splitOnly": True}, data=data)["total"] == 1


def test_month_and_session_filters():
    assert _one({"months": ["2026-08"]})["total"] == 7
    assert _one({"months": ["2026-07"]})["total"] == 0
    picked = _one({"months": ["2026-08"], "sessions": ["2026-08-13"]})
    assert picked["total"] == 2 and "is-closed" not in picked["html"], "izvēlēta sēde ir atvērta"


def test_unknown_result_never_renders_a_red_badge():
    """`Nod. kom.` / `Likums` nedrīkst izskatīties pēc noraidījuma; tukšs iznākums ir nosaukts."""
    for q, label in (("Krimināllikumā", "Nodots komisijām"), ("Notariāta", "Pieņemts likums"),
                     ("klātbūtnes", "Iznākums nav norādīts")):
        assert f'<span class="bv-result is-other">{label}</span>' in _one({"q": q})["html"], q
    assert '<span class="bv-result is-fail">Noraidīts</span>' in _one({"q": "priekšlikumu"})["html"]


def test_open_row_loses_no_data():
    """Pusloks, frakciju tabula un deputātu saraksts nes katru balsi: katras frakcijas
    katrs skaits, tieši 100 vietas pareizajās klasēs, visi deputāti."""
    res = _one()
    detail = res["detail"]["1003"]   # JV 3/3/2/0 (dalījās), ZZS 6/0/0/0; tot 50/10/5
    table = detail.split('<table class="bv-factions">')[1].split("</table>")[0]
    rows = {f: re.findall(r"<td[^>]*>([^<]*)</td>", body) for f, body in
            re.findall(r'<tr data-faction="([^"]+)">(.*?)</tr>', table, re.S)}
    assert _text(table.split("</thead>")[0]) == "Par Pret Atturas", "tukšu kolonnu nerāda"
    assert rows == {"JV": ["3", "3", "2"], "ZZS": ["6", "–", "–"]}
    assert _text(table.split("<tfoot>")[1]) == "Kopā 50 10 5"
    counts = {c: detail.count(f'class="vote-seat {c}"') for c in ("vs-p", "vs-n", "vs-a", "vs-x", "vs-e")}
    assert counts == {"vs-p": 50, "vs-n": 10, "vs-a": 5, "vs-x": 0, "vs-e": 35}
    assert 'aria-label="Par 50, pret 10, atturas 5, nebalsoja 0, bez ieraksta 35"' in detail
    assert "tāpēc «atturas» to aptur tāpat kā «pret»" in detail
    assert "nepierāda, ka deputāts sēdē nebija" in detail
    assert "20.08.2026, 10:00" in detail
    # ZZS 19 atturas + 1 nebalsoja (95 %) — abi skaitļi, nekad «20 atturas».
    zzs = res["detail"]["1006"].split('data-faction="ZZS"')[1].split("</tr>")[0]
    assert re.findall(r"<td[^>]*>([^<]*)</td>", zzs) == ["–", "–", "19", "1"]
    # Deputāti bez frakcijas — sava grupa, nekad «dalījās».
    other = res["detail"]["1004"].split("Ārpus frakcijām")[1]
    assert _text(other.split("</tbody>")[0]).endswith("5 4 –") and "vote-faction-split" not in other
    # Deputātu saraksts: 0. balsojumā Cildai ieraksta nav, 3. — ir abas.
    assert _text(res["tracked"]["1000"].split("<tbody>")[1]) == "Anna Ābele JV Par"
    assert _text(res["tracked"]["1003"].split("<tbody>")[1]) == "Anna Ābele JV Par Cilda Cīrule ZZS Par"
    assert 'href="politiki/anna-abele.html"' in res["tracked"]["1000"]


def test_deputy_view_shows_ballot_on_every_row():
    """«Kā balsoja mans deputāts»: balss pie katras rindas, kopsavilkums un «citādi nekā
    frakcija» pēc tā paša noteikuma, kas profilā (faction_alignment_data)."""
    res = _one({"deputies": ["Anna Ābele"]})
    assert res["sectioned"] is True and res["total"] == 7
    for vid in _vids(res["html"]):
        assert '<span class="bv-my"><span class="bv-ballot vc-p">Par</span>' in _row(res["html"], vid), vid
    assert "7 par" in _text(res["deputy"]) and "0 pret" in _text(res["deputy"])
    # 1003: Anna «par», pārējie JV 2 par pret 5 ne-par → citādi. Pārējos JV ir vienprātīga.
    assert 'aria-pressed="false">Citādi nekā pārējie frakcijā <span class="chip-n">1</span>' in res["deputy"]
    only = _one({"deputies": ["Anna Ābele"], "differs": True})
    assert _vids(only["html"]) == [1003] and "citādi nekā pārējie frakcijā" in only["html"]
    assert 'aria-pressed="true"' in only["deputy"] and "7 par" in _text(only["deputy"])

    # Sadaļu nosaka viss jautājums: Bez ieraksta lēmuma balsojumā likums paliek
    # «Pieņemti likumi», un pie tā stāv «nav ieraksta».
    data = json.loads(json.dumps(_FIXTURE))
    data["votes"][3].update(doc_nr="1482/Lp14")          # priekšlikums pie Šengenas likuma
    data["politicians"]["2"]["v"] = "...P..."
    res = _one({"deputies": ["Cilda Cīrule"]}, data=data)
    assert res["total"] == 1 and _vids(res["html"]) == [1006]
    assert "Pieņemti likumi" in res["html"] and ">nav ieraksta<" in _row(res["html"], 1006)

    # Bez ieraksta: viens deputāts šādus balsojumus izlaiž, blakus citam — nosaukts.
    assert _one({"deputies": ["Cilda Cīrule"], "q": "Sporta"})["total"] == 0
    two = _one({"deputies": ["Anna Ābele", "Cilda Cīrule"], "q": "Sporta"})
    chosen = two["html"].split('class="bv-chosen"')[1].split("</summary>")[0]
    assert "Anna Ābele Par" in _text(chosen) and "Cilda Cīrule nav ieraksta" in _text(chosen)
    assert "nepiedalījās" not in two["html"].lower() and two["deputy"] == ""
