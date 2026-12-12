"""Vāks rakstam content/analizes/mediju-atbalsta-fonds-2026.md (1600×900 un -mob 1080 px plats).

Skaitļi pārrēķināti no `docs/audits/2026-12-02-maf/ligumi-2023-2026.csv` ar to pašu
Mežala rindu sasaisti kā `scripts/maf_analysis_numbers.py` (MEZALS). Summas ir līgumcenas
pie vadošā īstenotāja, ne izmaksātā nauda.
HTML iet uz <root>/.scratch/maf-viz/, PNG uz <root>/output/images/analizes/ (abi gitignorēti;
<root> = galvenā darba kopija, jo fonti ir tās output/atmina/assets/fonts/).
Palaišana: .venv/Scripts/python.exe scripts/oneoff-content/maf_2026_12_viz.py [--root E:/atmina] [--render]
"""
import argparse
import csv
import re
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HERE / "scripts"))
from maf_analysis_numbers import CSV, MEZALS, norm  # noqa: E402

SLUG = "mediju-atbalsta-fonds-2026"
F = "../../output/atmina/assets/fonts/"
NAMES = ["IR", "TVNet", "Rīgas Viļņi", "Delfi", "Radio SWH", "Santa",
         "«Komediantu ekspedīcija»", "«Nekā personīga»", "Lilita"]
X_MAX = 280_000
TICKS = (0, 100_000, 200_000)
SRC = "Avots: SIF noslēgto līgumu saraksti (Mediju atbalsta fonds, 2023–2026); M. Mežala ieraksts X 17.06.2026."
NOTE = "Summas: līgumcena pie vadošā īstenotāja"


def lv(x, d=0):
    return f"{x:,.{d}f}".replace(",", "\u00a0").replace(".", ",")


def data():
    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    for r in rows:
        r["sum"] = Decimal(r["liguma_summa_eur"])
        r["ent"] = norm(r["istenotajs"])
        r["prj"] = norm(r["projekts"])
    total = sum(r["sum"] for r in rows)
    r26 = [r for r in rows if r["gads"] == "2026"]
    out = []
    for name, (_, said, kind, key) in zip(NAMES, MEZALS):
        sif = sum(r["sum"] for r in r26 if key in (r["ent"] if kind == "ist" else r["prj"]))
        m = re.match(r"(apmēram|gandrīz|vairāk nekā)?\s*([\d ]+)$", said)
        qual, num = (m.group(1) or ""), int(m.group(2).replace(" ", ""))
        diff = abs(float(sif) - num) / num > 0.10
        out.append(dict(name=name, qual=qual, said=num, sif=float(sif), diff=diff))
    near = sum(not r["diff"] for r in out)
    # Raksts: «Septiņas summas ir tuvas līgumcenām, divas atšķiras»; 402 līgumi, 16,45 milj. €.
    assert (len(rows), near) == (402, 7), (len(rows), near)
    assert f"{total / 1_000_000:.2f}" == "16.45", total
    return len(rows), total, near, out


def pos(v):
    return f"{v / X_MAX * 100:.3f}%"


def track(r):
    lo, hi = sorted((r["said"], r["sif"]))
    seg = (f'<i class="seg" style="left:{pos(lo)};width:calc({pos(hi)} - {pos(lo)})"></i>'
           if r["diff"] else "")
    grid = "".join(f'<i class="tick" style="left:{pos(t)}"></i>' for t in TICKS)
    return (f'<div class="track">{grid}{seg}<i class="ring" style="left:{pos(r["said"])}"></i>'
            f'<i class="dot" style="left:{pos(r["sif"])}"></i></div>')


def said_txt(r):
    return f'{r["qual"] + " " if r["qual"] else ""}{lv(r["said"])}&nbsp;€'


LOGO = ('<svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="27" cy="27" r="17" fill="none" '
        'stroke="#2b2722" stroke-width="5.5"/><line x1="40.5" y1="40.5" x2="52" y2="52" '
        'stroke="#2b2722" stroke-width="5.5" stroke-linecap="round"/><circle cx="27" cy="27" r="6" '
        'fill="#EF5350"/></svg>')

BASE = f"""
@font-face {{ font-family:'Source Serif 4'; src:url('{F}source-serif-4-normal-latin-ext.woff2') format('woff2'); font-weight:200 900; }}
@font-face {{ font-family:'Source Serif 4'; src:url('{F}source-serif-4-normal-latin.woff2') format('woff2'); font-weight:200 900; }}
@font-face {{ font-family:'JetBrains Mono'; src:url('{F}jetbrains-mono-500-latin-ext.woff2') format('woff2'); font-weight:500; }}
@font-face {{ font-family:'JetBrains Mono'; src:url('{F}jetbrains-mono-500-latin.woff2') format('woff2'); font-weight:500; }}
*, *::before, *::after {{ box-sizing:border-box; min-width:0; margin:0; padding:0; }}
:root {{
  --paper: oklch(96.4% 0.015 90); --ink: oklch(22.4% 0.014 82);
  --ink-2: color-mix(in oklch, var(--ink) 78%, var(--paper));
  --muted: oklch(50.9% 0.035 88); --rule: oklch(83.7% 0.037 89); --red: oklch(50.2% 0.189 27);
  --serif: 'Source Serif 4', Georgia, serif; --mono: 'JetBrains Mono', ui-monospace, monospace;
  --sans: "Segoe UI", Roboto, sans-serif;
  font-synthesis: none; -webkit-font-smoothing: antialiased; text-wrap: pretty;
}}
body {{ background:var(--paper); color:var(--ink); font-family:var(--sans); }}
.num {{ font-variant-numeric: lining-nums tabular-nums; }}
.brand {{ display:flex; align-items:center; gap:10px; font-family:var(--serif); font-weight:700; }}
.brand svg {{ flex:none; }}
h1 {{ font-family:var(--serif); font-weight:700; line-height:1.08; letter-spacing:-0.01em; text-wrap:balance; }}
h2 {{ font-family:var(--serif); font-weight:700; line-height:1.2; text-wrap:balance; }}
.stat .n {{ font-family:var(--serif); font-weight:600; line-height:0.95; letter-spacing:-0.02em; white-space:nowrap; }}
.stat .n small {{ font-size:0.42em; font-weight:600; letter-spacing:0; }}
.stat p {{ color:var(--ink-2); line-height:1.35; }}
.sub {{ color:var(--muted); line-height:1.35; }}
.key {{ display:flex; gap:28px; color:var(--ink-2); }}
.key span {{ display:inline-flex; align-items:center; gap:10px; }}
.track {{ position:relative; }}
.track i {{ position:absolute; top:50%; display:block; }}
.track .tick {{ inline-size:1px; block-size:100%; top:0; background:var(--rule); }}
.track .seg {{ background:var(--red); transform:translateY(-50%); }}
.track .ring, .key .ring {{ border-radius:50%; background:var(--paper); border-style:solid; border-color:var(--ink); }}
.track .dot, .key .dot {{ border-radius:50%; background:var(--ink); }}
.track .ring, .track .dot {{ transform:translate(-50%, -50%); }}
.key .seg {{ display:inline-block; background:var(--red); }}
.key i {{ display:inline-block; flex:none; }}
.src {{ color:var(--muted); font-family:var(--mono); }}
"""

DESK = """
.v { inline-size:1600px; block-size:900px; padding:50px 72px 40px; display:grid; grid-template-rows:auto auto 1fr auto; overflow:clip; }
.brand { font-size:22px; } .brand svg { inline-size:28px; block-size:28px; }
.top { display:grid; grid-template-columns:1fr 380px; column-gap:64px; align-items:end; margin-block-start:18px; }
h1 { font-size:52px; }
.stat .n { font-size:72px; }
.stat p { margin-block-start:10px; font-size:19px; }
.chart { margin-block-start:28px; border-block-start:1px solid var(--ink); padding-block-start:18px; }
h2 { font-size:28px; }
.sub { margin-block-start:6px; font-size:18px; }
.grid { display:grid; grid-template-columns:270px 1fr 200px 128px; column-gap:32px; }
.heads { margin-block-start:18px; padding-block-end:8px; align-items:center; font-size:16px; color:var(--muted); }
.heads .r { text-align:end; }
.key { font-size:16px; }
.key .ring { inline-size:16px; block-size:16px; border-width:2.5px; }
.key .dot { inline-size:9px; block-size:9px; }
.key .seg { inline-size:26px; block-size:3px; }
.row { block-size:42px; align-items:center; border-block-start:1px solid var(--rule); font-size:19px; }
.row .nm { font-weight:600; white-space:nowrap; }
.row .said { color:var(--ink-2); font-size:17px; }
.row .sif { text-align:end; font-weight:600; }
.row .track { block-size:100%; }
.track .seg { block-size:3px; }
.track .ring { inline-size:18px; block-size:18px; border-width:2.5px; }
.track .dot { inline-size:9px; block-size:9px; }
.axis { block-size:26px; border-block-start:1px solid var(--rule); }
.axis .track span { position:absolute; top:6px; transform:translateX(-50%); font-family:var(--mono); font-size:13px; color:var(--muted); white-space:nowrap; }
.axis .track span:first-child { transform:none; }
.v .src { display:flex; justify-content:space-between; gap:40px; font-size:13px; align-self:end; white-space:nowrap; }
"""

MOB = """
.m { inline-size:1080px; padding:60px 60px 52px; display:flex; flex-direction:column; }
.brand { font-size:34px; gap:14px; } .brand svg { inline-size:42px; block-size:42px; }
h1 { font-size:64px; margin-block-start:32px; }
.stat { margin-block-start:36px; }
.stat .n { font-size:108px; }
.stat p { margin-block-start:14px; font-size:34px; }
.chart { margin-block-start:44px; border-block-start:2px solid var(--ink); padding-block-start:28px; }
h2 { font-size:42px; }
.sub { margin-block-start:10px; font-size:30px; }
.key { margin-block-start:24px; font-size:29px; flex-wrap:wrap; gap:12px 34px; }
.key .ring { inline-size:28px; block-size:28px; border-width:4px; }
.key .dot { inline-size:14px; block-size:14px; }
.key .seg { inline-size:44px; block-size:5px; }
.mhead { margin-block-start:18px; text-align:end; font-size:27px; color:var(--muted); padding-block-end:6px; }
.mrow { padding-block:12px 10px; border-block-start:2px solid var(--rule); display:grid; grid-template-columns:1fr 410px; column-gap:24px; row-gap:2px; align-items:center; }
.mrow .nm { font-size:36px; font-weight:600; }
.mrow .sif { font-size:36px; font-weight:600; text-align:end; }
.mrow .track { block-size:42px; }
.mrow .said { font-size:28px; color:var(--ink-2); text-align:end; white-space:nowrap; }
.track .seg { block-size:5px; }
.track .ring { inline-size:30px; block-size:30px; border-width:4px; }
.track .dot { inline-size:15px; block-size:15px; }
.maxis { border-block-start:2px solid var(--rule); block-size:44px; display:grid; grid-template-columns:1fr 410px; column-gap:24px; }
.maxis .track span { position:absolute; top:10px; transform:translateX(-50%); font-family:var(--mono); font-size:24px; color:var(--muted); white-space:nowrap; }
.maxis .track span:first-child { transform:none; }
.m .src { margin-block-start:32px; font-size:25px; line-height:1.45; }
"""


def doc(title, body, css, cls):
    return (f'<!doctype html>\n<!-- Ģenerēts ar scripts/oneoff-content/maf_2026_12_viz.py -->\n'
            f'<html lang="lv"><head><meta charset="utf-8"><title>{title}</title>'
            f'<style>{BASE}{css}</style></head><body class="{cls}">{body}</body></html>')


def pages():
    n, total, near, rows = data()
    title = "Mediju atbalsta fonda līgumi 2023.–2026. gadā"
    stat = (f'<div class="stat"><div class="n num">{lv(total / 1_000_000, 2)}&nbsp;<small>milj.&nbsp;€</small></div>'
            f'<p>{n} līgumi divās programmās. Līgumcenas, nevis izmaksātā nauda.</p></div>')
    h2 = f"{near} no {len(rows)} Māra Mežala nosauktajām summām ir tuvas SIF līgumcenām"
    sub = "Ieraksts X 17.06.2026., salīdzināts ar SIF noslēgtajiem 2026. gada līgumiem"
    key = ('<div class="key"><span><i class="ring"></i>Mežals</span><span><i class="dot"></i>SIF līgumi</span>'
           '<span><i class="seg"></i>atšķiras</span></div>')
    ticks = "".join(f'<span style="left:{pos(t)}">{lv(t)}{"&nbsp;€" if t else ""}</span>' for t in TICKS)

    drows = "".join(
        f'<div class="grid row"><div class="nm">{r["name"]}</div>{track(r)}'
        f'<div class="said">{said_txt(r)}</div><div class="sif num">{lv(r["sif"])}&nbsp;€</div></div>'
        for r in rows)
    desk = doc(title,
               f'<div class="brand">{LOGO}atmina.lv</div>'
               f'<div class="top"><h1>{title}</h1>{stat}</div>'
               f'<div class="chart"><h2>{h2}</h2><p class="sub">{sub}</p>'
               f'<div class="grid heads"><div></div>{key}<div>Mežals rakstīja</div><div class="r">SIF līgumi</div></div>'
               f'{drows}<div class="grid axis"><div></div><div class="track">{ticks}</div></div></div>'
               f'<div class="src"><span>{SRC}</span><span>{NOTE}</span></div>',
               DESK, "v")

    mrows = "".join(
        f'<div class="mrow"><div class="nm">{r["name"]}</div><div class="sif num">{lv(r["sif"])}&nbsp;€</div>'
        f'{track(r)}<div class="said">Mežals: {said_txt(r)}</div></div>'
        for r in rows)
    mob = doc(title,
              f'<div class="brand">{LOGO}atmina.lv</div><h1>{title}</h1>{stat}'
              f'<div class="chart"><h2>{h2}</h2><p class="sub">{sub}</p>{key}'
              f'<div class="mrows"><div class="mhead">SIF līgumi</div>{mrows}<div class="maxis"><div class="track">{ticks}</div>'
              f'</div></div></div>'
              f'<div class="src">{SRC} {NOTE}.</div>',
              MOB, "m")
    return {"vaks": (desk, 1600, 900), "vaks-mob": (mob, 1080, None)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=HERE)
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args()
    out, img = a.root / ".scratch/maf-viz", a.root / "output/images/analizes"
    out.mkdir(parents=True, exist_ok=True)
    pg_map = pages()
    for k, (html, _, _) in pg_map.items():
        (out / f"{SLUG}-{k}.html").write_text(html, encoding="utf-8")
    if not a.render:
        return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="chrome")
        for k, (_, w, h) in pg_map.items():
            f = out / f"{SLUG}-{k}.html"
            pg = br.new_page(viewport={"width": w, "height": h or 1000})
            pg.goto(f.resolve().as_uri(), wait_until="networkidle")
            pg.evaluate("document.fonts.ready.then(() => true)")
            fonts = pg.evaluate("[...document.fonts].map(x => x.family + ':' + x.status)")
            if any(x.endswith(":error") for x in fonts):
                raise SystemExit(f"Fonts neielādējās {k}: {sorted(set(fonts))}")
            sw, sh = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
            if h is None:
                h = sh
                pg.set_viewport_size({"width": w, "height": h})
            elif sh > h or sw > w:
                print(f"  BRĪDINĀJUMS: {k} saturs {sw}×{sh} pārsniedz {w}×{h}")
            png = img / f"{SLUG}-{k}.png"
            png.parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(png), full_page=False)
            print(f"  {png} ({w}×{h})")
            pg.close()
        br.close()


if __name__ == "__main__":
    main()
