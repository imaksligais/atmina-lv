"""Izvēršana: pārlūka trijstūri un gadu taisnstūri nedrīkst atgriezties.

Īstais renderētājs, sešas lapas (saites.html partiju tabulas poga lieto to pašu bultiņas kārtulu), sintētiska DB (produkcijas DB nelasa).
Katrs summary, arī slēptajās profila cilnēs: kopīgs bultiņas paraksts abos
stāvokļos, nav otra marķiera, 44 px telefonā. Gadi = čipi, ritināma rinda.
DISCLOSURE_TEST_CSS ļauj pierādīt kļūmi ar veco CSS, nemainot darba koku.
"""
from __future__ import annotations

import functools
import os
import shutil
import threading
import urllib.parse
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
REPO = Path(__file__).resolve().parent.parent
PAGES = (
    "politiki/agnese-krasta.html", "blog/2026-10-22.html", "likumprojekti.html",
    "about.html", "analizes/kanans-visvanats-nopelni-2023.html", "analizes/vad-2026.html",
    "statistika/IBE010.html", "sintezes/pisa-2025-skaitli-publiskaja-telpa.html",
)
EXPECTED = {
    "profile-bio-more", "pp-chart-table", "pp-quote", "vad-year-more", "vad-section",
    "brief-row", "lpv1-month", "classless", "post-more",
    "claim-card", "post-toc-box", "stat-data-table-wrap", "fp-row", "fu-kind",
}


@pytest.fixture(scope="module")
def disclosure_site(tmp_path_factory):
    import src.render._orchestrator as orch
    from src.db import get_db
    from src.render._common import og_render
    from src.vad.schema import init_vad_tables
    from tests.test_multiselect_dropdown import _QuietHandler
    from tests.test_ui_basics_one_look import _seed
    from tests.test_vad_render import _insert_declaration

    base = tmp_path_factory.mktemp("disclosures")
    db_path = str(base / "fixture.db")
    _seed(db_path)
    init_vad_tables(db_path)
    db = get_db(db_path)
    # Šis ir sintētisks UI paraugs, ne apgalvojumi par īsto personu.
    db.execute("UPDATE tracked_politicians SET name='Agnese Krasta' WHERE id=1")
    db.execute("UPDATE claims SET quote='Sintētisks testa citāts.'")
    for number in (1289, 1290):
        db.execute("INSERT INTO saeima_bills(document_nr, bill_type, title, current_stage)"
                   " VALUES (?, 'Lp14', 'Grozījums Saeimas vēlēšanu likumā', '1.lasījums')",
                   (f"{number}/Lp14",))
    for year in range(2018, 2026):
        decl = _insert_declaration(db, 1, year, f"ui-{year}", submitted=f"{year+1}-03-27")
        db.execute("INSERT INTO vad_positions(declaration_id, position_title, entity_name)"
                   " VALUES (?, 'Deputāte', 'Testa iestāde')", (decl,))
        db.execute("INSERT INTO vad_income(declaration_id, source, income_type, amount, currency)"
                   " VALUES (?, 'Testa iestāde', 'Alga', 1000, 'EUR')", (decl,))
    db.execute("INSERT INTO context_notes(topic, note_type, content, created_at) VALUES"
               " ('2026-10-22', 'daily_brief', ?, '2026-10-22 17:00:00')", (
                   "# Dienas pārskats — 2026-10-22\n\n## Galvenās tēmas\n\n"
                   "### Budžets un finanses\n\n| Politiķis | Pozīcija |\n| --- | --- |\n"
                   "| Testa persona | Testa pozīcija |\n",))
    # Neapstiprināts pārskats netiek renderēts (src.briefs.is_brief_published).
    db.execute("INSERT INTO publish_approvals(subject_key, approved_at)"
               " VALUES ('2026-10-22', '2026-10-22 18:00:00')")
    db.commit()
    db.close()
    with pytest.MonkeyPatch.context() as mp:
        mp.chdir(REPO)
        mp.setattr(orch, "_download_chart_js", lambda *a, **k: None)
        mp.setattr(orch, "_download_annotation_plugin", lambda *a, **k: None)
        mp.setattr(og_render, "render_og_images", lambda jobs, root: 0)
        orch.generate_public_site(db_path=db_path, output_dir=str(base / "site"),
                                  only={"politiki", "blog", "bills", "static", "analizes", "sintezes", "statistika"})
    out = base / "site" / "atmina"
    shutil.copytree(REPO / "assets", out / "assets", dirs_exist_ok=True)
    if css := os.environ.get("DISCLOSURE_TEST_CSS"):
        shutil.copyfile(css, out / "assets/style.css")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(out)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


COLLECT = r"""(opened) => {
  const shape = (s, props) => props.map(p => s[p]).join('|');
  const chevron = ['inlineSize', 'blockSize', 'borderInlineEndWidth', 'borderInlineEndStyle',
    'borderInlineEndColor', 'borderBlockEndWidth', 'borderBlockEndStyle', 'borderBlockEndColor',
    'rotate', 'translate'];
  const result = [];
  // Mēra katru īsto kontroles elementu arī paneļos, kuri sākumā slēpti.
  for (const s of document.querySelectorAll('summary, .profile-bio-trigger')) {
    for (let p = s.parentElement; p; p = p.parentElement) {
      if (p.matches('details')) { p.removeAttribute('name'); p.open = true; }
      if (p.hidden) p.hidden = false;
      if (getComputedStyle(p).display === 'none') p.style.display = 'block';
    }
    const popover = s.matches('.profile-bio-trigger');
    const d = popover ? document.getElementById(s.getAttribute('popovertarget')) : s.parentElement;
    if (popover) {
      if (opened) d.showPopover({source: s});
      else d.hidePopover();
    } else d.open = opened;
    const cs = getComputedStyle(s), after = getComputedStyle(s, '::after');
    const before = getComputedStyle(s, '::before'), content = popover ? getComputedStyle(d) : getComputedStyle(d, '::details-content');
    const desktopToc = d.matches('.post-toc-box') && innerWidth > 600;
    result.push({family: d.classList[0] || 'classless',
      marker: cs.listStyleType, before: before.content,
      chevron: shape(after, chevron), content: after.content, display: after.display,
      height: s.getBoundingClientRect().height, desktopToc,
      collapsed: popover ? !d.matches(':popover-open') : content.blockSize === '0px', transition: content.transitionDuration});
  }
  return result;
}"""
CHIPS = r"""() => {
  const props = ['borderRadius', 'minBlockSize', 'height', 'fontSize', 'fontWeight',
    'paddingInlineStart', 'paddingBlockStart', 'borderTopWidth', 'color', 'backgroundColor', 'borderTopColor'];
  const shape = e => { const s = getComputedStyle(e); return props.map(p => s[p]).join('|'); };
  const rows = [...document.querySelectorAll('.vad-year-tabs')];
  const chips = [...document.querySelectorAll('.vad-year-tab')];
  const ref = document.createElement('button');
  ref.style.transition = 'none';
  ref.className = 'chip'; ref.textContent = '2025'; rows[0].after(ref);
  const idle = shape(ref); ref.classList.add('active'); const active = shape(ref); ref.remove();
  return {idle, active, chips: chips.map(e => ({shape: shape(e), active: e.classList.contains('active')})),
    rows: rows.map(r => ({wrap: getComputedStyle(r).flexWrap, overflow: getComputedStyle(r).overflowX,
      tops: [...r.children].map(e => Math.round(e.getBoundingClientRect().top)),
      scroll: r.scrollWidth, width: r.clientWidth}))};
}"""


def test_disclosures_and_declaration_years_share_one_look(disclosure_site):
    bad, total = [], 0
    with sync_api.sync_playwright() as pw:
        browser = pw.chromium.launch()
        for theme in ("light", "dark"):
            for width in (390, 1280):
                ctx = browser.new_context(viewport={"width": width, "height": 900},
                                          color_scheme=theme, reduced_motion="reduce")
                ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(disclosure_site)
                          else r.abort())
                page = ctx.new_page()
                families, signatures = set(), {False: set(), True: set()}
                for path in PAGES:
                    page.goto(f"{disclosure_site}/{path}")
                    page.evaluate("t => document.documentElement.setAttribute('data-theme', t)", theme)
                    assert page.locator("summary").count(), f"{path}: saucējs 0"
                    for opened in (False, True):
                        found = page.evaluate(COLLECT, opened)
                        total += len(found)
                        for item in found:
                            family = item["family"]
                            families.add(family)
                            if item["marker"] != "none" or item["before"] not in ("none", "normal"):
                                bad.append(f"{path}/{family}: marķieris {item['marker']}, pirms {item['before']}")
                            if item["desktopToc"]:
                                if item["display"] != "none" or item["collapsed"]:
                                    bad.append("datora satura rādītājs nav pastāvīgi redzams bez bultiņas")
                                continue
                            signatures[opened].add(item["chevron"])
                            if item["content"] != '\"\"' or item["display"] == "none":
                                bad.append(f"{path}/{family}: nav bultiņas")
                            geometry = item["chevron"].split("|")
                            if (not geometry[0].endswith("px") or float(geometry[0][:-2]) <= 0
                                    or geometry[2:4] != ["2px", "solid"]
                                    or geometry[5:7] != ["2px", "solid"]):
                                bad.append(f"{path}/{family}: bultiņai nav redzamu malu")
                            if width == 390 and item["height"] < 44:
                                bad.append(f"{path}/{family}: {item['height']} px < 44 px")
                            if not opened and not item["collapsed"]:
                                bad.append(f"{path}/{family}: saturs nav aizvērts")
                            assert item["transition"] == "0s", "reduce režīmā saturs animējas"
                    if path.startswith("politiki/"):
                        chips = page.evaluate(CHIPS)
                        assert len(chips["chips"]) == 8
                        for chip in chips["chips"]:
                            if chip["shape"] != chips["active" if chip["active"] else "idle"]:
                                bad.append(f"{theme}/{width}: gada poga {chip['shape']} ≠ čips "
                                           f"{chips['active' if chip['active'] else 'idle']}")
                        if width == 390:
                            assert chips["rows"][0]["scroll"] > chips["rows"][0]["width"]
                            for row in chips["rows"]:
                                if row["wrap"] != "nowrap" or row["overflow"] != "auto" or len(set(row["tops"])) != 1:
                                    bad.append("gadu čipi nav vienā ritināmā rindā")
                        # Saglabātais JS āķis pārslēdz arī agrāko deklarāciju.
                        last = page.locator(".vad-year-tab").last
                        decl_id = last.get_attribute("data-decl-id")
                        last.click()
                        assert "active" in last.get_attribute("class")
                        assert page.locator(f"#vad-decl-{decl_id}").is_visible()
                print(f"\n{theme}/{width}: {len(families)} saimes; bultiņu paraksti "
                      f"{len(signatures[False])}/{len(signatures[True])}")
                assert EXPECTED <= families, f"nav pārbaudītas: {EXPECTED - families}"
                if any(len(values) != 1 for values in signatures.values()):
                    bad.append(f"{theme}/{width}: atšķirīgas bultiņas {signatures}")
                assert signatures[False] != signatures[True], "bultiņa neatspoguļo atvēršanu"
                ctx.close()
        browser.close()
    print(f"\nPārbaudīti {total} summary stāvokļi")
    assert not bad, "\n".join(sorted(set(bad)))


def test_contact_page_starts_with_error_report_and_about_columns_end_together(disclosure_site):
    """Kājene ved uz «Kontakti» ziņot par kļūdu: poga ir pirmajā ekrānā un vēstule jau iesākta.

    Ķer arī: adresi nogriež 200 % tekstā; «Par mums» sleja beidzas agrāk nekā blakus sleja;
    atvērtā rindā atbilde aizsedz rindu, un to vairs nevar aizvērt.
    """
    with sync_api.sync_playwright() as pw:
        for size, width in ((16, 390), (32, 390), (16, 1280)):
            browser = pw.chromium.launch(args=[f"--blink-settings=defaultFontSize={size}"])
            ctx = browser.new_context(viewport={"width": width, "height": 844}, reduced_motion="reduce")
            ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(disclosure_site)
                      else r.abort())
            page = ctx.new_page()
            for path in ("kontakti.html", "about.html"):
                page.goto(f"{disclosure_site}/{path}")
                wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
                assert wide <= 0, f"{path}, {width} px, {size} px burti: par {wide} px platāka"
                if path == "kontakti.html" and size == 16:
                    button = page.get_by_role("link", name="Ziņot par kļūdu")
                    box = button.bounding_box()
                    assert box["y"] + box["height"] <= 844, "ziņošanas poga nav pirmajā ekrānā"
                    href = urllib.parse.unquote(button.get_attribute("href"))
                    assert href.startswith("mailto:redakcija@atmina.lv?subject=Kļūda atmina.lv&body=")
                    assert "Saite uz ierakstu:" in href and "Kas nav pareizi:" in href
            if width == 1280:
                ends = page.evaluate("""() => [...document.querySelectorAll('.pg-sec.pg-two')]
                    .filter(e => !e.querySelector('.pg-ledger'))
                    .map(e => [...e.children].map(c => Math.round(c.getBoundingClientRect().bottom)))""")
                assert len(ends) == 2 and all(abs(a - b) <= 2 for a, b in ends), ends
                row = page.locator(".pg-more details").first
                hint, answer = row.locator(".pg-hint"), row.locator(".pg-answer p")
                hint.scroll_into_view_if_needed()  # citādi klikšķis ritina un mērījumi nav salīdzināmi
                spot = hint.bounding_box()
                hint.click()
                assert answer.is_visible() and not hint.is_visible()
                assert abs(answer.bounding_box()["y"] - spot["y"]) <= 6, "atbilde nestājas mājiena vietā"
                summary = row.locator("summary").bounding_box()
                page.mouse.click(summary["x"] + summary["width"] - 6, summary["y"] + summary["height"] / 2)
                assert not row.evaluate("d => d.open"), "atvērtu rindu nevar aizvērt ar bultiņu"
            browser.close()
