"""Likumu lapas: katram teikumam pants, un citāts tiešām ir pantā.

Kļūme (līdz 28.12.2026.): 33 lapas bez avotiem, tajās likums, kas vairs nav spēkā, nepareizi
pieņemšanas datumi un izdomāti skaitļi. Pilnā pārbaude pret nolasīto likumu ir
`scripts/check_law_pages.py`; te ir tās pašas funkcijas un forma, kas strādā bez tīkla.
"""

from pathlib import Path

import pytest

from src.saeima.law_pages import HEADER_RE, _EVIDENCE, _LINK, check_page, numbers_in, parse_law_html, statements

LAWS = Path(__file__).resolve().parent.parent / "wiki" / "laws"
PAGES = sorted(p for p in LAWS.glob("*.md") if p.stem != "likumi")

LIKUMI_LV = """<title>Ostu likums</title><div id="doc_id">57435</div><a href='/ta/id/57435-ostu-likums'>LV</a>
<div id="ver_date">{"selected":{"value":"x","content":"&lt;font&gt;01.12.2026.-31.12.2026.&lt;\\/font&gt; Spēkā esošā"},"data":[]}</div>
<span><font class='fclg2'>Pieņemts: </font>22.06.1994.</span><span><font class='fclg2'>Stājas spēkā: </font>26.07.1994.</span>
<div class='TV213' data-num="3" data-pfx='p'><a name='p3'></a><a name='p-412558'></a><p class='TVP'><B>3.pants.</B> (1) Ostas
teritoriju nosaka <B>Ministru kabinets</B>.</p><p>(2) Nodeva ir <SUP>1</SUP>)&nbsp;līdz simt četrdesmit euro.</p>
<p class='labojumu_pamats'>(Ar grozījumiem, kas izdarīti 2020. gadā)</p></div>
<div class='TV213' data-num="3_1" data-pfx='p'><a name='p3_1'></a><p>3.<SUP>1</SUP> pants. Padomi ieceļ uz trim gadiem.</p></div>
<div class='TV213' data-num="7" data-pfx='pn'><a name='pn7'></a><p>7. Padome darbu sāk vēlāk.</p></div>
<div class='TV213' data-num="8" data-pfx='pn'><a name='pn8'></a><p>8. Līdz tam darbojas valde.</p></div>"""

U = "https://likumi.lv/ta/id/57435-ostu-likums"
PAGE = f"""# Ostu likums

**Pieņemts:** 22.06.1994. (spēkā no 26.07.1994.)
**Redakcija:** spēkā no 01.12.2026. līdz 31.12.2026.; nolasīta 28.12.2026.
**Likumi.lv:** {U}

## Par ko ir šis likums
Likums nosaka ostu robežas ([3. pants]({U}#p3)). <!-- p3: Ostas teritoriju nosaka Ministru kabinets -->

## Galvenās normas
- **Robežas.** Tās nosaka valdība ([3. pants]({U}#p3)). <!-- p3: teritoriju nosaka Ministru kabinets -->
- **Nodeva.** Tā ir līdz 140 euro ([3. pants]({U}#p3)). <!-- p3: Ostas teritoriju […] līdz simt četrdesmit euro -->
- **Padome.** To ieceļ uz 3 gadiem ([3.¹ pants]({U}#p3_1)). <!-- p3_1: Padomi ieceļ uz trim gadiem -->
- **Pāreja.** Līdz tam strādā valde (pārejas noteikumu [7.]({U}#pn7) un [8. punkts]({U}#pn8)). <!-- pn7: Padome darbu sāk vēlāk --> <!-- pn8: Līdz tam darbojas valde -->

<!-- BILLS-SYNC-AUTO -->
tabula bez avota
<!-- /BILLS-SYNC-AUTO -->
"""


@pytest.mark.parametrize("old, new, error", [
    ("", "", None),
    ("līdz 140 euro", "līdz 150 euro", "skaitļa 150 citātā nav"),
    ("Padomi ieceļ uz trim gadiem -->", "Padomi ievēlē uz trim gadiem -->", "#p3_1 tekstā nav"),
    (f"([3.¹ pants]({U}#p3_1)). <!-- p3_1: Padomi ieceļ uz trim gadiem -->", "uz mūžu.", "nav saites uz avotu"),
    (f"[3.¹ pants]({U}#p3_1)", f"[4. pants]({U}#p3_1)", "«4. pants» ved uz #p3_1"),
    (f"[8. punkts]({U}#pn8)", f"[8. pants]({U}#pn8)", "«8. pants» ved uz #pn8"),
    ("strādā valde", "strādā valde ([5/Lp15](/likumprojekti/5-lp15.html))", "likumprojekti ['5/Lp15'] ≠ citāti []"),
    (f"[3.¹ pants]({U}#p3_1)", f"[3.¹ punkts]({U}#p3_1)", "«3.¹ punkts» ved uz #p3_1"),
    ("(pārejas noteikumu [7.]", "([7.]", "«7.» ved uz #pn7"),
    (f"{U}#p3_1", f"{U}#p9", "saite uz neesošu vietu"),
    ("22.06.1994.", "22.07.1994.", "pieņemts/spēkā"),
    ("līdz 31.12.2026.;", "līdz 31.01.2027.;", "redakcija"),
    ("**Redakcija:**", "**Pārskatīts:**", "galvenē trūkst"),
])
def test_check_page_finds_what_the_law_does_not_say(old, new, error):
    errors, n = check_page(PAGE.replace(old, new, 1) if old else PAGE, parse_law_html(LIKUMI_LV))
    if error is None:
        assert errors == [] and n == {"apgalvojumi": 5, "saites": 6, "citāti": 6, "skaitļi": 2, "citāti no likumprojektiem": 0}
    else:
        assert any(error in e for e in errors), errors


def test_repealed_law_is_an_error():
    law = parse_law_html(LIKUMI_LV + "<span>zaudējis spēku</span>")
    assert "likums ir zaudējis spēku" in check_page(PAGE, law)[0]


@pytest.mark.parametrize("text, numbers", [
    ("no trīsdesmit pieciem līdz simt četrdesmit", {"30", "5", "35", "100", "40", "140"}),
    ("2,75 procenti un 1 002 485 euro", {"2.75", "1002485"}),
    ("pirms tam otrādi, vien trīspadsmit", {"13"}),
])
def test_numbers_in(text, numbers):
    assert numbers_in(text) == numbers


def test_every_law_page_names_its_source():
    """Forma visām lapām; vai citāts ir likumā, pārbauda skripts pret nolasīto tekstu."""
    bad, seen = [], 0
    for p in PAGES:
        md = p.read_text(encoding="utf-8")
        bad += [f"{p.stem}: galvenē nav «{k}»" for k, rx in HEADER_RE.items() if not rx.search(md)]
        for st in statements(md):
            seen += 1
            links = {h.partition("#")[2] if h.startswith("http") else label for label, h in _LINK.findall(_EVIDENCE.sub("", st))}
            if not links or links != {a for a, _ in _EVIDENCE.findall(st)}:
                bad.append(f"{p.stem}: «{st[:60]}» bez panta vai citāta")
    assert len(PAGES) >= 46 and seen > 400
    assert not bad, bad[:10]


def test_expired_redaction_is_named_with_denominator(tmp_path):
    """2027-01-01 novecoja 14 lapas reizē; bez šīs rindas to pamana tikai tas, kas atceras datumu."""
    from datetime import date

    from src.saeima.law_pages import expired_line

    head = "**Redakcija:** spēkā no 01.12.2026.{}; nolasīta 28.12.2026.\n"
    for slug, end in (("beigusies", " līdz 31.12.2026."), ("vel-speka", " līdz 01.01.2027."), ("bez-beigam", "")):
        (tmp_path / f"{slug}.md").write_text(head.format(end), encoding="utf-8")
    (tmp_path / "likumi.md").write_text("# Likumi\n", encoding="utf-8")
    assert "beigusies 1 no 3 — beigusies;" in expired_line(tmp_path, date(2027, 1, 1))
    assert expired_line(tmp_path, date(2026, 12, 31)).endswith("visām (3)")
