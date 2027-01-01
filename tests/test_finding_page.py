"""«Atraduma» lapa rindās (src/render/finding_page.py; operators 2026-12-27).

Kļūmes, ko šie testi ķer: atruna vai avots klusi pazūd, saliekot rakstu rindās;
nepilns marķējums aiziet lapā; saite uz sadaļu atver lapu, bet rinda paliek ciet.
"""
from __future__ import annotations

import functools
import re
import shutil
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from src.render import analyses

REPO = Path(__file__).resolve().parent.parent
BODY = """\
**Avoti:** reģistrs | **Dati uz:** 2026. gada 1. novembri

## Nauda

<!-- FAKTS: līdz 416 000 € | izmaksāti -->

Centram izmaksāts [reģistrā](https://www.lsm.lv/a) redzamais ([pārskats](https://titania.saeima.lv/b), 3. lpp.), bet ne viss (pēc [atbildes](https://www.lsm.lv/c) — plāns).

Pilnais stāsts.

**Atruna.** Plāns nav maksājums.

Atrunas turpinājums.

<details class="post-more" markdown="1">
<summary>Sīkāk un avoti</summary>

Dziļais teksts, sk. «Nauda».

</details>

## Vadība

<!-- FAKTS: | 2025. gada decembris -->

Vadītāja nomainījās.

Kāpēc, nezinām.

## Laika līnija

<ol class="post-timeline">
<li class="tl-in tl-key"><span class="tl-date"><time datetime="2025-04-02">2025. gada 2. aprīlis</time></span><span class="tl-tag">MK</span><span class="tl-text">Dibināts.</span></li>
<li class="tl-in"><span class="tl-date"><time datetime="2025-08">2025. gada augusts</time></span><span class="tl-tag">MK</span><span class="tl-text">Sīks notikums.</span></li>
</ol>

## Vienkāršiem vārdiem

Kopsavilkums.

Saīsinājumi: MK – Ministru kabinets.

## Ko mēs neapgalvojam

- Neapgalvojam pārkāpumu.
- Atruna 2.
- Atruna 3.
- Atruna 4.
- Atruna 5.

## Metode

Saskaitījām.

## Labojumi un papildinājumi

- 2026-12-20 | labots | Rakstījām divreiz, bija četras.
- 2026-12-26 | saites | Saite salabota.
- 2026-12-20 | papildināts | Pievienota sadaļa.
"""


def _render(tmp_path, monkeypatch, body: str = BODY) -> Path:
    from src.render._common import og_render
    from src.render._orchestrator import _make_env

    src = tmp_path / "saturs"
    src.mkdir()
    (src / "a1.md").write_text(
        "---\ntitle: Vai a1?\ndate: 2026-11-02\ndescription: Apraksts\nkind: atradums\n---\n\n" + body,
        encoding="utf-8")
    monkeypatch.setattr(og_render, "render_og_images", lambda jobs, root: 0)
    out = tmp_path / "site"
    analyses.render_analyses(_make_env(), out, analyses._load_analyses(articles_dir=src))
    return out / "analizes" / "a1.html"


def test_rows_show_the_answer_and_nothing_disappears(tmp_path, monkeypatch):
    soup = BeautifulSoup(_render(tmp_path, monkeypatch).read_text(encoding="utf-8"), "html.parser")
    page = soup.select_one(".fp")

    rows = page.select(".fp-row")
    assert [r.h2["id"] for r in rows] == ["nauda", "vadiba"]
    head = rows[0].summary
    assert "416 000 €" in head.get_text() and "redzamais, bet ne viss (pēc atbildes — plāns)." in head.get_text()
    # Saite vadīklā nav sasniedzama ar tastatūru, tāpēc abi avoti ir aiz tās.
    assert not head.find("a") and head.h2.parent is head
    assert {a["href"] for a in rows[0].select(".fp-src a")} == {
        "https://www.lsm.lv/a", "https://www.lsm.lv/c", "https://titania.saeima.lv/b"}
    pair = rows[0].select_one(".fp-pair")
    assert "Atrunas turpinājums." in pair.get_text()
    assert rows[0].select_one(".post-more a")["href"] == "#nauda"

    # Kopsavilkums un galvenā atruna ir pirms rindām un nav aizverami.
    text = page.get_text()
    assert text.index("Kopsavilkums.") < text.index("Neapgalvojam pārkāpumu.") < text.index("416 000")
    assert not page.select_one(".fp-main-cav").find_parent("details")
    # Saīsinājumi ir aizvērti, lai pirmā rinda telefonā paliktu tuvu augšai.
    assert "Ministru kabinets" in page.select_one(":scope > details.fp-rest").get_text()
    assert "Saīsinājumi" not in page.select_one(".fp-plain").get_text()
    caveats = page.select_one(".fp-cav")
    assert [li.get_text() for li in caveats.select("li")] == [
        "Neapgalvojam pārkāpumu.", "Atruna 2.", "Atruna 3.", "Atruna 4.", "Atruna 5."]
    assert len(caveats.select("details li")) == 2
    for kept in ("Pilnais stāsts.", "Dziļais teksts", "Sīks notikums.", "Saskaitījām.", "2026. gada 1. novembri"):
        assert text.count(kept) == 1, kept

    groups = [(d.select_one(".fu-h strong").get_text(), d.has_attr("open"), len(d.select("li")))
              for d in soup.select(".fu-kind")]
    assert groups == [("Labojumi", True, 1), ("Papildinājumi", False, 1), ("Saites un izkārtojums", False, 1)]
    assert soup.find(id="labojumi")
    # Saites remonts nav satura izmaiņa, tāpēc galvā ir 20.12., ne 26.12.
    assert soup.select_one(".art-upd").get_text() == "Labots un papildināts 20.12.2026."


@pytest.mark.parametrize(("old", "new", "message"), [
    ("<!-- FAKTS: | 2025. gada decembris -->\n\n", "", "trūkst <!-- FAKTS"),
    ("Vadītāja nomainījās.\n\nKāpēc, nezinām.\n", "- Saraksts.\n", "atbildes rindkopai"),
    ("416 000 € | izmaksāti", "416 000 € |", "nav paraksta"),
    ("tl-in tl-key", "tl-in", "tl-key"),
    ("| labots |", "| izlabots |", "labots/papildināts/saites"),
    ("## Labojumi un papildinājumi", "## Labojumi", "Labojumi un papildinājumi"),
    ("## Nauda\n", "Palicis bez sadaļas.\n\n## Nauda\n", "pirms pirmās sadaļas"),
    ("Kopsavilkums.\n", "Kopsavilkums.\n\n## Vadība\n\nVēlreiz.\n", "divas sadaļas"),
])
def test_incomplete_markup_stops_render(tmp_path, monkeypatch, old, new, message):
    assert BODY.count(old) == 1
    with pytest.raises(ValueError, match=message):
        _render(tmp_path, monkeypatch, BODY.replace(old, new))


def test_links_open_rows_and_find_reaches_hidden_events(tmp_path, monkeypatch):
    sync_api = pytest.importorskip("playwright.sync_api")
    from tests.test_multiselect_dropdown import _QuietHandler

    root = _render(tmp_path, monkeypatch).parent.parent
    shutil.copytree(REPO / "assets", root / "assets", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("*.mp4", "photos", "og", "sources"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with sync_api.sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
            page.goto(f"{base}/analizes/a1.html#vadiba")
            rows = page.locator(".fp-row")
            assert [rows.nth(i).evaluate("e => e.open") for i in range(2)] == [False, True]
            nav = page.locator(".nav").bounding_box()
            assert page.locator("#vadiba").bounding_box()["y"] >= nav["y"] + nav["height"]

            event = page.locator(".post-timeline > li").nth(1)
            assert event.get_attribute("hidden") == "until-found"
            page.click(".fp-more")
            assert event.get_attribute("hidden") is None and not page.locator(".fp-more").is_visible()

            page.click(".fp-toggle")
            assert page.locator(".fp-facts details:not([open])").count() == 0
            assert page.locator(".fp-toggle").inner_text() == "Aizvērt visu"

            plain = browser.new_context(java_script_enabled=False).new_page()
            plain.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
            plain.goto(f"{base}/analizes/a1.html")
            assert plain.get_by_text("Sīks notikums.").is_visible()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


def test_article_paragraphs_and_bullets_do_not_start_with_a_date():
    """«- 28. maijā …» Markdown nolasa kā numurētu sarakstu, un lapā datums kļūst par «1. maijā»."""
    files = [*(REPO / "wiki/synthesis").glob("*.md"), *(REPO / "content/analizes").glob("*.md")]
    assert len(files) > 20
    bad = [f"{f.name}:{n}" for f in files for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
           if re.match(r"(\s*[-*] )?\d+\. [a-zāčēģīķļņšūž]", line)]
    assert not bad, f"rinda sākas ar datumu: {bad[:10]}"
