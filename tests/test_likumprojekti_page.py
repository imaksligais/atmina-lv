"""likumprojekti.html — likumprojektu saraksts rindās pa mēnešiem.

Kļūmes, ko ķer: (1) meklēšana bez garumzīmēm neatrada neko; (2) lapa rādīja
iekšējos kodus (Lp14, «tiesneša_amats»); (3) filtri nefiltrēja vai nebija
redzams, cik palika; (4) skice (28.12.2026.) sajauca dokumentus ar
likumprojektiem, «atsaukts» un «turpināts ar jaunu numuru» rādīja kā «nav
turpināts», bet dokumentam bez sēdes datuma lika mūsu ielādes dienu. Renderē
caur īsto _fetch_bills() + render_bills_index() un atver Chromium."""

import functools
import shutil
import threading
from datetime import date, datetime, time, timedelta
from http.server import ThreadingHTTPServer
from zoneinfo import ZoneInfo

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from src.db import get_db
from src.render._common import _lv_plural
from src.render.bills import _fetch_bills, _until, render_bills_index
from tests.test_generate_bills import db_with_bills  # noqa: F401 — fixture
from tests.test_multiselect_dropdown import _QuietHandler
from tests.test_profile_topic_deeplink import _env


def _serve(out):
    handler = functools.partial(_QuietHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _visible_nrs(page):
    return page.eval_on_selector_all(
        "#bills-grid li",
        "els => els.filter(e => e.checkVisibility())"
        ".map(e => e.querySelector('small').firstChild.textContent.split(',')[0].trim())")


def _pick(page, root, value):
    page.click(f"#{root} .multi-select-trigger")
    page.click(f'#{root} [data-value="{value}"]')
    page.keyboard.press("Escape")


# numurs, nosaukums, posms, statuss, turpina, diena Saeimā
EXTRA = [
    ("1/Lp15", "Grozījumi Testa likumā (Saeimas kārtības ruļļa 39.p. kārtībā)", "1.lasījums", "procesā", "92/Lp14", "2026-12-03"),
    ("90/Lp14", "Grozījumi Testa likumā", "1.lasījums", "procesā", None, "2026-05-07"),
    ("91/Lp14", "Grozījumi Testa likumā", "1.lasījums", "procesā", None, "2026-05-07"),
    ("92/Lp14", "Grozījumi Testa likumā", "1.lasījums", "procesā", None, "2026-05-08"),
    ("93/Lp14", "Atsaukts likums", "atsaukts", "atsaukts", None, "2026-05-08"),
    ("94/Lp14", "Iekļauts likums", "1.lasījums", "iekļauts", None, "2026-05-08"),
    ("95/Lm14", "Par mācību priekšmetu", "procesuāls", "noraidīts", None, "2026-05-08"),
    ("2/Lp15", "Jauns likums", None, "procesā", None, None),
    ("4/Lp15", "Prezidenta atdots likums", "otrreizēja caurlūkošana", "procesā", None, "2026-04-25"),
    ("3/Lp15", "Atsākts un slēgts", "iesniegts", "nav izskatāms", "91/Lp14", "2026-05-08"),
]


def test_until_dative():
    assert _until(date(2027, 1, 4)) == "pirmdienai, 4. janvārim"
    assert [_until(date(2027, m, 1)).split()[-1] for m in range(1, 13)] == [
        "janvārim", "februārim", "martam", "aprīlim", "maijam", "jūnijam", "jūlijam", "augustam",
        "septembrim", "oktobrim", "novembrim", "decembrim"]


def test_bills_page(db_with_bills, tmp_path):  # noqa: F811
    out = tmp_path / "site"
    out.mkdir()
    db = get_db(db_with_bills)
    rows = EXTRA + [(f"{n}/Lm14", f"Lēmums {n}", "tiesneša_amats", "pieņemts", None, "2026-12-01") for n in range(200, 225)]
    for nr, title, stage, status, old, day in rows:
        cur = db.execute(
            "INSERT INTO saeima_bills (document_nr, bill_type, title, current_stage, current_status, continues_nr,"
            " first_seen_at, last_updated_at) VALUES (?,?,?,?,?,?,'2026-12-20','2026-12-20')",
            (nr, nr.split("/")[1], title, stage, status, old))
        if day:
            db.execute("INSERT INTO saeima_bill_stages (bill_id, stage_name, stage_result, stage_date) VALUES (?,?,'x',?)",
                       (cur.lastrowid, stage, day))
    db.execute("INSERT INTO saeima_votes (motif, vote_date) VALUES ('Par iekļaušanu nākamās Saeimas sēdes darba kārtībā. X (95/Lm14)', '2026-05-08')")
    db.execute("UPDATE saeima_bill_stages SET vote_id=(SELECT MAX(id) FROM saeima_votes)"
               " WHERE bill_id=(SELECT id FROM saeima_bills WHERE document_nr='95/Lm14')")
    # Komisija un termiņi. Rādāms ir 1/Lp15 un 2/Lp15 3. lasījums: 90/Lp14 palika vecajā Saeimā, 2/Lp15 pirmais termiņš ir pagājis,
    # 1098/Lp14 jau noraidīts.
    due = datetime.now() + timedelta(days=30)
    old = datetime.now() - timedelta(days=3)
    for nr, committee, day in (("1/Lp15", "Juridiskā komisija", due), ("90/Lp14", "Juridiskā komisija", due),
                               ("2/Lp15", "Ārlietu komisija", old), ("1098/Lp14", "Budžeta un finanšu (nodokļu) komisija", due)):
        bill = db.execute("SELECT id FROM saeima_bills WHERE document_nr=?", (nr,)).fetchone()[0]
        db.execute("INSERT INTO saeima_bill_committees (bill_id, role, name) VALUES (?, 'atbildīgā', ?)", (bill, committee))
        db.execute("INSERT INTO saeima_bill_deadlines (bill_id, stage_name, due) VALUES (?, '2.lasījums', ?)", (bill, f"{day:%Y-%m-%d}"))
    next_due = due + timedelta(days=9)
    db.execute("INSERT INTO saeima_bill_deadlines (bill_id, stage_name, due) SELECT id, '3.lasījums', ?"
               " FROM saeima_bills WHERE document_nr='2/Lp15'", (f"{next_due:%Y-%m-%d}",))
    db.execute("INSERT INTO saeima_bill_deadlines (bill_id, stage_name, due) SELECT id, current_stage, ?"
               " FROM saeima_bills WHERE document_nr='4/Lp15'", (f"{due:%Y-%m-%d} 14:00",))
    db.execute("INSERT INTO saeima_bill_committees (bill_id, role, name) SELECT id, 'līdzatbildīgā', 'Juridiskā komisija'"
               " FROM saeima_bills WHERE document_nr='2/Lp15'")
    bills = _fetch_bills(db)
    db.close()
    env = _env()
    env.filters["lv_plural"] = _lv_plural
    render_bills_index(env, bills, out)
    shutil.copytree("assets", out / "assets", dirs_exist_ok=True)
    n = len(bills)
    # 1315 un 1098 (fikstūra), 1/Lp15, 90, 91, 93, 2/Lp15; 92 skaitīts kā 1/Lp15, 3/Lp15 kā 91, 94 citā likumā.
    lp = 8  # arī 4/Lp15

    html = (out / "likumprojekti.html").read_text(encoding="utf-8")
    types = [("Lp15", "Likumprojekti (15. Saeima)"), ("Lp14", "Likumprojekti (14. Saeima)"),
             ("Lm14", "Lēmumu projekti"), ("P14", "Pieprasījumi")]
    at = [html.index(f'data-value="{code}"') for code, _ in types]
    assert at == sorted(at)
    assert all(f"<span>{label}</span>" in html for _, label in types)
    assert "tiesneša_amats" not in html and "39.p." not in html
    note = html[html.index("lkv1-note"):][:400]
    assert f"Sarakstā ir {n} dokumenti: {lp} likumprojekti kvadrātos, vēl 3 numuri " in note, note

    server, base = _serve(out)
    try:
        with sync_api.sync_playwright() as pw:
            try:
                browser = pw.chromium.launch()
            except Exception as exc:  # pragma: no cover
                pytest.skip(f"Chromium nav pieejams: {exc}")
            page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{base}/likumprojekti.html")

            def count(docs, squares):
                text = page.inner_text("#bills-count")
                want = f"Sarakstā {docs} no {n} dokumentiem. Kvadrātos {squares} no {lp} likumprojektiem."
                assert text == want, text
                lit = page.locator(".lpv1-group .lkv1-sq:not(.is-out)").count()
                assert lit == squares, lit
            count(n, lp)

            # Mēneši pēc dienas Saeimā; bez datuma — beigās, ne mūsu ielādes mēnesī.
            heads = page.locator(".lpv1-month h2").all_inner_texts()
            assert heads == ["2026. gada decembris", "2026. gada maijs", "2026. gada aprīlis", "Bez sēdes datuma"], heads
            assert page.locator(".lpv1-month[open]").count() == 1
            # Garam mēnesim pirmās 20 rindas, pārējās ar pogu.
            assert len(_visible_nrs(page)) == 20
            page.click("text=Rādīt vēl 6")
            assert len(_visible_nrs(page)) == 26

            states = dict(page.eval_on_selector_all(
                "#bills-grid li", "els => els.map(e => [e.querySelector('small').firstChild.textContent.trim(),"
                " e.querySelector('.lkv1-state').textContent.trim()])"))
            assert states["92/Lp14"] == "Turpināts kā 1/Lp15"
            assert states["1/Lp15, iepriekš 92/Lp14"] == "Pieņemts 1. lasījumā"
            assert states["90/Lp14"] == "Nav turpināts"
            assert states["93/Lp14"] == "Atsaukts"
            assert states["94/Lp14"] == "Iekļauts citā likumprojektā"
            assert states["95/Lm14"] == "Nav iekļauts darba kārtībā"  # nav noraidīts pēc būtības
            assert states["2/Lp15"] == "Iesniegts"

            # Meklēšana bez garumzīmēm atver mēnesi, kurā ir atradums.
            page.fill("#bill-search", "aizsardzibas likuma")
            assert _visible_nrs(page) == ["1315/Lp14"]
            count(1, 1)
            page.fill("#bill-search", "92/lp14")  # redzams arī kā «iepriekš 92/Lp14»
            assert sorted(_visible_nrs(page)) == ["1/Lp15", "92/Lp14"]
            page.fill("#bill-search", "zzzz-nav-tada")
            count(0, 0)
            assert page.is_visible("#bills-empty-state")
            page.click("#bills-clear")
            assert page.input_value("#bill-search") == ""
            count(n, lp)
            assert page.locator(".lpv1-month[open]").count() == 1, "mēneši pēc filtra nav kā pirms tā"

            # Statuss. Iepriekšējās Saeimas nepabeigtie nav «procesā».
            _pick(page, "bill-status-select", "procesā")
            assert sorted(_visible_nrs(page)) == ["1/Lp15", "2/Lp15", "4/Lp15"]
            count(3, 3)
            page.click("#bills-clear")
            assert page.inner_text("#bill-status-trigger span >> nth=0") == "Visi statusi"

            # Veids: lēmumiem kvadrātu nav.
            _pick(page, "bill-type-select", "P14")
            assert _visible_nrs(page) == ["127/P14"]
            assert page.inner_text("#bill-type-trigger span >> nth=0") == "Pieprasījumi"
            count(1, 0)
            page.click("#bills-clear")

            # Komisija: tikai atbildīgā (2/Lp15 Juridiskā ir līdzatbildīgā); kopā ar statusu paliek šīs Saeimas.
            names = page.locator("#bill-committee-select [data-value]").evaluate_all("els => els.map(e => e.dataset.value)")
            assert names == ["Ārlietu komisija", "Budžeta un finanšu (nodokļu) komisija", "Juridiskā komisija"]
            _pick(page, "bill-committee-select", "Juridiskā komisija")
            assert sorted(_visible_nrs(page)) == ["1/Lp15", "90/Lp14"]
            count(2, 2)
            _pick(page, "bill-status-select", "procesā")
            assert _visible_nrs(page) == ["1/Lp15"]
            page.click("#bills-clear")
            assert page.inner_text("#bill-committee-trigger span >> nth=0") == "Visas komisijas"

            # Termiņš, kamēr tas nav pagājis; pēc tam to paslēpj arī lapa, kas uzbūvēta agrāk.
            assert page.locator(".lpv1-due:not([hidden])").all_text_contents() == [
                f"Priekšlikumi līdz {due:%d.%m.%Y}", f"Priekšlikumi līdz {due:%d.%m.%Y} plkst. 14:00",
                f"Priekšlikumi līdz {next_due:%d.%m.%Y}"]
            later = browser.new_page()
            later.clock.set_fixed_time(datetime.combine(due.date(), time(13), ZoneInfo("Europe/Riga")))
            later.goto(f"{base}/likumprojekti.html")
            assert later.inner_text("#bills-open-text") == "3 likumprojekti"
            later.clock.set_fixed_time(datetime.combine(due.date(), time(15), ZoneInfo("Europe/Riga")))
            later.click("#bills-open")  # cilne atvērta kopš plkst. 13:00
            assert _visible_nrs(later) == ["1/Lp15", "2/Lp15"]
            later.reload()
            live = later.locator(".lpv1-due:not([hidden])").all_text_contents()
            assert live == [f"Priekšlikumi līdz {d:%d.%m.%Y}" for d in (due, next_due)], "pēdējā dienā spēkā; plkst. 14:00 jau pagājis"
            later.clock.set_fixed_time(due + timedelta(days=1))
            later.reload()
            assert later.inner_text("#bills-open-text") == "1 likumprojekts"
            later.clock.set_fixed_time(next_due + timedelta(days=1))
            later.reload()
            assert later.locator(".lpv1-due:not([hidden])").count() == 0
            assert not later.is_visible("#bills-open")
            later.close()

            # «Vēl var ierosināt izmaiņas»: tikai spēkā esošie termiņi, grupās pēc datuma; otrs klikšķis visu atliek vietā.
            order = _visible_nrs(page)
            assert page.inner_text("#bills-open-text") == "3 likumprojekti"
            assert not page.is_visible("#bills-open-note")
            page.click("#bills-open")
            assert _visible_nrs(page) == ["1/Lp15", "4/Lp15", "2/Lp15"]
            assert page.locator(".lpv1-month h2:visible").all_inner_texts() == [f"Līdz {_until(d.date())}" for d in (due, next_due)]
            assert page.locator(".lpv1-month-n:visible").all_inner_texts() == ["2", "1"]
            assert page.is_visible("#bills-open-note")
            assert page.locator(".lpv1-com:visible").all_text_contents() == ["Atbildīgā: Juridiskā komisija", "Atbildīgā: Ārlietu komisija"]
            assert page.locator(".lpv1-due:visible").all_text_contents() == [f"Priekšlikumi līdz {due:%d.%m.%Y} plkst. 14:00"]
            count(3, 3)
            _pick(page, "bill-committee-select", "Juridiskā komisija")  # filtri strādā kopā
            assert _visible_nrs(page) == ["1/Lp15"]
            page.click("#bills-open")
            assert sorted(_visible_nrs(page)) == ["1/Lp15", "90/Lp14"]
            page.click("#bills-open")
            page.click("#bills-clear")
            count(n, lp)
            assert _visible_nrs(page) == order

            # Kvadrātu grupa ir filtrs; otrs klikšķis izvēli noņem.
            group = '.lpv1-group[data-bucket="palika"]'
            assert page.inner_text(f"{group} .lpv1-name") == "Nav turpināti"
            page.click(group)
            assert page.get_attribute(group, "aria-pressed") == "true"
            # 3/Lp15 rindā arī ir «Nav turpināts», kaut kvadrāts ir vecajam numuram (Astra, 29.12.2026.).
            assert sorted(_visible_nrs(page)) == ["3/Lp15", "90/Lp14", "91/Lp14"]
            count(3, 2)
            page.click(group)
            assert page.get_attribute(group, "aria-pressed") == "false"
            count(n, lp)

            # Biežāk grozītie likumi: arī numurs, kas kvadrātos nav skaitīts.
            _pick(page, "bill-law-select", "Testa likums")
            assert sorted(_visible_nrs(page)) == ["1/Lp15", "90/Lp14", "91/Lp14", "92/Lp14"]
            count(4, 3)

            # Sadaļas galva: šī lapa ir virsraksts, saite ved uz likumiem.
            assert page.locator("h1").all_inner_texts() == ["Likumprojekti"]
            assert page.inner_text('nav.likumi-tabs a[href="likumi.html"]') == "Likumi"
            assert errors == [], errors
            browser.close()
    finally:
        server.shutdown()
