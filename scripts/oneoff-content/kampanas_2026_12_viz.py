"""Vāks un grafiks «Kur nauda aizgāja» rakstam content/analizes/kampanas-izdevumi-2026.md
(datoram 1600 px, telefonam -mob 1080 px plats).

Skaitļi — `scripts/kampanas_analysis_numbers.py` (KNAB deklarācijas × CVK rezultāti), stils — tas
pats, kas `maf_2026_12_viz.py`. HTML iet uz .scratch/kampanas-viz/, PNG uz output/images/analizes/.
Palaišana: .venv/Scripts/python.exe scripts/oneoff-content/kampanas_2026_12_viz.py [--render]
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(HERE / "scripts"), str(HERE / "scripts" / "oneoff-content")]
from kampanas_analysis_numbers import load  # noqa: E402
from maf_2026_12_viz import BASE, LOGO, lv  # noqa: E402

SLUG = "kampanas-izdevumi-2026"
TITLE = "Cik kampaņas naudas iztērēts uz vienu balsi"
SUB = "Kampaņas izdevumi, dalīti ar saraksta balsu skaitu, 2026. gada Saeimas vēlēšanas"
SRC = "Avots: KNAB vēlēšanu deklarācijas (dati uz 25.12.2026.), CVK rezultāti"
NOTE = "Izdevumus deklarē partijas pašas"

CSS = """
.bar { position:relative; display:flex; align-items:center; block-size:100%; }
.bar i { display:block; flex:none; background:var(--ink); border-radius:0 2px 2px 0; }
.out .bar i, .key .o { background:var(--red); }
.key .y { background:var(--ink); }
.bar b { font-family:var(--serif); font-weight:700; white-space:nowrap; }
.r { text-align:end; }
.nm { font-weight:600; white-space:nowrap; }
.dim { color:var(--ink-2); }
"""
DESK = """
.v { inline-size:1600px; block-size:900px; padding:44px 72px 36px; display:grid; grid-template-rows:auto auto 1fr auto; overflow:clip; }
.brand { font-size:22px; } .brand svg { inline-size:28px; block-size:28px; }
.top { display:grid; grid-template-columns:1fr auto; column-gap:64px; align-items:end; margin-block-start:14px; }
h1 { font-size:54px; max-inline-size:900px; }
.stat .n { font-size:68px; }
.stat p { margin-block-start:8px; font-size:19px; }
.chart { margin-block-start:22px; border-block-start:1px solid var(--ink); padding-block-start:14px; }
.g { display:grid; grid-template-columns:400px 1fr 130px 110px 90px; column-gap:28px; align-items:center; }
.heads { font-size:16px; color:var(--muted); padding-block-end:8px; }
.key { font-size:16px; gap:24px; } .key i { inline-size:22px; block-size:12px; border-radius:0 2px 2px 0; }
.row { block-size:38px; border-block-start:1px solid var(--rule); font-size:19px; }
.bar { gap:12px; } .bar i { block-size:18px; } .bar b { font-size:21px; }
.v .src { display:flex; justify-content:space-between; gap:40px; font-size:13px; align-self:end; white-space:nowrap; }
"""
MOB = """
.m { inline-size:1080px; padding:60px 60px 52px; display:flex; flex-direction:column; }
.brand { font-size:34px; gap:14px; } .brand svg { inline-size:42px; block-size:42px; }
h1 { font-size:76px; margin-block-start:32px; }
.sub { margin-block-start:20px; font-size:32px; }
.keyrow { margin-block-start:28px; display:flex; justify-content:space-between; font-size:28px; color:var(--muted); }
.key { font-size:30px; gap:36px; } .key i { inline-size:36px; block-size:20px; border-radius:0 3px 3px 0; }
.rows { margin-block-start:18px; border-block-start:2px solid var(--ink); }
.mrow { padding-block:12px 14px; border-block-end:2px solid var(--rule); }
.mrow .t { display:flex; justify-content:space-between; gap:24px; align-items:baseline; }
.mrow .nm { font-size:35px; } .mrow .dim { font-size:28px; white-space:nowrap; }
.bar { gap:16px; margin-block-start:2px; } .bar i { block-size:28px; } .bar b { font-size:38px; }
.m .src { margin-block-start:32px; font-size:25px; line-height:1.45; }
"""

SPEND_TITLE = "Kur aizgāja 5,04 milj. €"
SPEND = """
.s { padding:44px 56px 40px; inline-size:1600px; }
.s h1 { font-size:50px; }
.s .rows { margin-block-start:26px; border-block-start:2px solid var(--ink); }
.s .srow { display:grid; grid-template-columns:480px 1fr 420px; column-gap:32px; align-items:center; block-size:74px; border-block-end:1px solid var(--rule); font-size:30px; }
.s .bar { gap:16px; } .s .bar i { block-size:32px; } .s .bar b { font-size:33px; }
.s .dim { font-size:28px; text-align:end; }
.s .src { margin-block-start:24px; font-size:22px; }
.s.p { inline-size:1080px; padding:52px 60px 48px; }
.s.p h1 { font-size:72px; }
.s.p .srow { grid-template-columns:1fr auto; block-size:auto; padding-block:14px 16px; border-block-end-width:2px; font-size:35px; row-gap:4px; }
.s.p .bar { grid-area:2 / 1 / 3 / 3; block-size:44px; } .s.p .bar i { block-size:28px; } .s.p .bar b { font-size:38px; }
.s.p .src { font-size:25px; line-height:1.45; }
"""
SPEND_ROWS = (
    ("Reklāma telpās un publiskās vietās", ("telpās un publiskās vietās",)), ("Reklāmas sagatavošana", ("reklāmas sagatavošana",)),
    ("Radio", ("radio",)), ("Pasts", ("pasts",)), ("Internets", ("internetā",)), ("Prese", ("presē",)),
    ("Televīzija", ("televīzijā",)),
    ("Pārējais", ("plānošana", "citi", "iespieddarbi", "algas", "īre", "labdarība, pabalsti, dāvinājumi")),
)


def spend_page(rows: list[dict], phone: bool) -> str:
    """Izdevumu veidi: joslas garums = summa, labajā malā daļa no visiem izdevumiem."""
    sums: dict[str, float] = {}
    for r in rows:
        for name, v in [*r["channels"], *r["other"].items()]:
            sums[name] = sums.get(name, 0) + v
    total = sum(r["expenses"] for r in rows)
    items = [(label, sum(sums.pop(k) for k in keys)) for label, keys in SPEND_ROWS]
    assert not sums and abs(sum(v for _, v in items) - total) < 1, sums
    top, width = max(v for _, v in items), 660 if phone else 330
    body = "".join(
        f'<div class="srow"><span class="nm">{label}</span><div class="bar">'
        f'<i style="inline-size:{v / top * width:.1f}px"></i><b class="num">{lv(v / total * 100)}&nbsp;%</b></div>'
        f'<span class="dim num">{lv(v)}&nbsp;€</span></div>' for label, v in items)
    # «Pārējais» ir atlikums, ne viens veids, tāpēc blāvāks.
    cut = body.rindex("inline-size:")
    body = body[:cut] + "background:var(--muted);" + body[cut:]
    return doc(f'<h1>{SPEND_TITLE}</h1><div class="rows">{body}</div><div class="src">{SRC.split(",")[0]}</div>',
               SPEND, "s p" if phone else "s")


def doc(body: str, css: str, cls: str) -> str:
    return (f'<!doctype html>\n<html lang="lv"><head><meta charset="utf-8"><title>{TITLE}</title>'
            f'<style>{BASE}{CSS}{css}</style></head><body class="{cls}">{body}</body></html>')


def pages() -> dict:
    rows, _ = load()
    total = sum(r["expenses"] for r in rows)
    top = rows[0]["per_vote"]
    key = ('<div class="key"><span><i class="y"></i>iekļuva Saeimā</span>'
           '<span><i class="o"></i>neiekļuva</span></div>')

    def bar(r: dict, width: int) -> str:
        return (f'<div class="bar"><i style="inline-size:{r["per_vote"] / top * width:.1f}px"></i>'
                f'<b class="num">{lv(r["per_vote"], 2)}&nbsp;€</b></div>')

    def cls(r: dict) -> str:
        return "" if r["seats"] else " out"

    desk = "".join(
        f'<div class="g row{cls(r)}"><div class="nm">{r["name"]}</div>{bar(r, 440)}'
        f'<div class="r num dim">{lv(r["expenses"])}&nbsp;€</div><div class="r num dim">{lv(r["votes"])}</div>'
        f'<div class="r num dim">{r["seats"] or "–"}</div></div>' for r in rows)
    mob = "".join(
        f'<div class="mrow{cls(r)}"><div class="t"><span class="nm">{r["name"]}</span>'
        f'<span class="dim num">{lv(r["expenses"])}&nbsp;€</span></div>{bar(r, 760)}</div>'
        for r in rows)
    stat = (f'<div class="stat"><div class="n num">{lv(total / 1e6, 2)}&nbsp;<small>milj.&nbsp;€</small></div>'
            f'<p>visi {len(rows)} saraksti kopā, 2026. gada Saeimas vēlēšanās</p></div>')
    return {
        "vaks": (doc(
            f'<div class="brand">{LOGO}atmina.lv</div><div class="top"><h1>{TITLE}</h1>{stat}</div>'
            f'<div class="chart"><div class="g heads">{key}<div>Uz vienu balsi</div>'
            f'<div class="r">Iztērēts</div><div class="r">Balsis</div><div class="r">Vietas</div></div>{desk}</div>'
            f'<div class="src"><span>{SRC}</span><span>{NOTE}</span></div>', DESK, "v"), 1600, 900),
        "vaks-mob": (doc(
            f'<div class="brand">{LOGO}atmina.lv</div><h1>{TITLE}</h1><p class="sub">{SUB}</p><div class="keyrow">{key}<span>iztērēts kopā</span></div>'
            f'<div class="rows">{mob}</div><div class="src">{SRC}. {NOTE}.</div>', MOB, "m"), 1080, None),
        "1-kur": (spend_page(rows, phone=False), 1600, None),
        "1-kur-mob": (spend_page(rows, phone=True), 1080, None),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args()
    out, img = HERE / ".scratch/kampanas-viz", HERE / "output/images/analizes"
    out.mkdir(parents=True, exist_ok=True)
    todo = pages()
    for k, (html, _, _) in todo.items():
        (out / f"{SLUG}-{k}.html").write_text(html, encoding="utf-8")
    if not a.render:
        return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="chrome")
        for k, (_, w, h) in todo.items():
            pg = br.new_page(viewport={"width": w, "height": h or 600})
            pg.goto((out / f"{SLUG}-{k}.html").resolve().as_uri(), wait_until="networkidle")
            fonts = pg.evaluate("document.fonts.ready.then(() => [...document.fonts].map(x => x.status))")
            if "error" in fonts:
                raise SystemExit(f"Fonts neielādējās: {k}")
            sw, sh = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
            if sw > w or (h and sh > h):
                raise SystemExit(f"{k}: saturs {sw}×{sh} pārsniedz {w}×{h}")
            pg.set_viewport_size({"width": w, "height": h or sh})
            pg.screenshot(path=str(img / f"{SLUG}-{k}.png"))
            print(k, w, h or sh)
        br.close()


if __name__ == "__main__":
    main()
