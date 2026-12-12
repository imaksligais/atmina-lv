"""Vizuāļi rakstam content/analizes/kas-finanse-biedribas-2026.md (melnraksts).

Divas diagrammas (1600×900 un -mob 1080 px plats) un vāks (1600×900).
Skaitļi tikai no konstantēm zemāk; avoti — raksta tekstā:
  sektors: biedrību un nodibinājumu monitorings 2025, 25. un 26. attēls (VID dati);
  DOTS: fonda gada pārskati 2018–2025 (3. lpp.; 2017 no 2018. gada salīdzinājuma ailes).
HTML iet uz .scratch/kas-finanse-viz/, PNG uz output/images/analizes/ (melnraksta attēlus
render neiekopē deploy kokā, kamēr rakstam ir `draft: true`).
Palaišana: .venv/Scripts/python.exe scripts/oneoff-content/kas_finanse_biedribas_2026_viz.py [--render]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".scratch/kas-finanse-viz"
IMG = ROOT / "output/images/analizes"
SLUG = "kas-finanse-biedribas-2026"
F = "../../output/atmina/assets/fonts/"

# Monitorings 2025, 26. attēls, milj. € (2024. gads); kopsumma 699,0 (23. attēls).
SEKTORS_2024 = [
    ("Dotācijas un subsīdijas", 169.83),
    ("Citi ieņēmumi", 167.14),
    ("Saimnieciskā darbība", 136.82),
    ("Ziedojumi un dāvinājumi", 110.73),
    ("Biedru nauda un citas iemaksas", 61.61),
    ("ES, EEZ un citi ārvalstu fondi", 51.62),
    ("Mantojumi", 1.21),
]
KOPA_2024 = 699.0
ARV = "ES, EEZ un citi ārvalstu fondi"

# DOTS gada pārskati: (gads, ieņēmumi kopā, ES/EEZ/ārvalstu fondu rinda), €.
DOTS = [
    (2017, 651_253, 358_366), (2018, 452_566, 277_046), (2019, 886_917, 320_559),
    (2020, 441_264, 222_956), (2021, 660_215, 216_519), (2022, 397_235, 114_669),
    (2023, 1_103_090, 564_494), (2024, 827_005, 194_578), (2025, 981_676, 381_338),
]
OSF = {2021: "OSI 70&nbsp;000&nbsp;$", 2023: "FPOS 360&nbsp;000&nbsp;$"}

SRC1 = "Avots: biedrību un nodibinājumu monitorings 2025, 25.–26. attēls (VID dati)"
SRC2 = "Avots: fonda DOTS gada pārskati 2018–2025; ASV nodokļu deklarācijas 990-PF"


def lv(x, d=1):
    """Latviešu skaitlis: komats, nedalāma šaura atstarpe tūkstošos."""
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", " ")
    return s


def pct(x):
    return f"{lv(x)}&nbsp;%"


CSS = f"""
@font-face {{ font-family:'Source Serif 4'; src:url('{F}source-serif-4-normal-latin-ext.woff2') format('woff2'); font-weight:200 900; }}
@font-face {{ font-family:'Source Serif 4'; src:url('{F}source-serif-4-normal-latin.woff2') format('woff2'); font-weight:200 900; }}
@font-face {{ font-family:'JetBrains Mono'; src:url('{F}jetbrains-mono-500-latin-ext.woff2') format('woff2'); font-weight:500; }}
@font-face {{ font-family:'JetBrains Mono'; src:url('{F}jetbrains-mono-500-latin.woff2') format('woff2'); font-weight:500; }}

*, *::before, *::after {{ box-sizing:border-box; min-width:0; margin:0; padding:0; }}
:root {{
  --paper: oklch(96.4% 0.015 90);
  --ink: oklch(22.4% 0.014 82);
  --ink-2: color-mix(in oklch, var(--ink) 78%, var(--paper));
  --muted: oklch(50.9% 0.035 88);
  --rule: oklch(83.7% 0.037 89);
  --night: oklch(27% 0.055 265);
  --red: oklch(50.2% 0.189 27);
  --bar: oklch(72% 0.02 88);
  --on-night: oklch(96% 0.015 90);
  --on-night-muted: color-mix(in oklch, var(--on-night) 66%, var(--night));
  --on-night-rule: color-mix(in oklch, var(--on-night) 20%, transparent);
  --serif: 'Source Serif 4', Georgia, serif;
  --mono: 'JetBrains Mono', ui-monospace, monospace;
  --sans: "Segoe UI", Roboto, sans-serif;
  font-synthesis: none; -webkit-font-smoothing: antialiased; text-wrap: pretty;
}}
body {{ background:var(--paper); color:var(--ink); font-family:var(--sans); }}
.num {{ font-variant-numeric: lining-nums tabular-nums; }}
.kick {{ font-family:var(--mono); font-weight:500; font-size:15px; letter-spacing:0.02em; }}
.src {{ color:var(--muted); font-family:var(--mono); font-size:13px; }}
.brand {{ display:flex; align-items:center; gap:10px; font-family:var(--serif); font-weight:700; font-size:22px; }}
.brand svg {{ flex:none; inline-size:28px; block-size:28px; }}
.brand .step {{ margin-inline-start:auto; font-family:var(--mono); font-weight:500; font-size:14px; color:var(--on-night-muted); }}
.sw {{ display:inline-block; inline-size:16px; block-size:16px; border-radius:3px; background:var(--c); flex:none; }}
.key {{ display:flex; flex-wrap:wrap; gap:8px 28px; font-size:17px; color:var(--ink-2); }}
.key span {{ display:inline-flex; align-items:center; gap:9px; }}

/* 1600×900: tumšais panelis + papīrs */
.d {{ inline-size:1600px; block-size:900px; display:grid; grid-template-columns:540px 1fr; overflow:clip; }}
.lead {{ background:var(--night); color:var(--on-night); padding:46px 50px 40px; display:flex; flex-direction:column; gap:22px; }}
.lead .kick {{ color:color-mix(in oklch, var(--red), white 42%); }}
.lead h1 {{ font-family:var(--serif); font-weight:700; font-size:46px; line-height:1.08; letter-spacing:-0.01em; text-wrap:balance; }}
.lead .dek {{ font-size:19px; line-height:1.5; color:var(--on-night-muted); max-inline-size:40ch; }}
.big {{ margin-block-start:auto; border-block-start:1px solid var(--on-night-rule); padding-block-start:22px; }}
.big .v {{ font-family:var(--serif); font-weight:600; font-size:96px; line-height:0.95; letter-spacing:-0.02em; }}
.big p {{ margin-block-start:14px; font-size:19px; line-height:1.45; color:var(--on-night-muted); max-inline-size:38ch; }}
.big p b {{ color:var(--on-night); font-weight:600; }}
.body {{ padding:48px 56px 34px; display:flex; flex-direction:column; gap:26px; }}
.body h2 {{ font-family:var(--serif); font-size:30px; font-weight:700; line-height:1.15; }}
.body h2 small {{ display:block; font-family:var(--sans); font-size:18px; font-weight:400; color:var(--muted); margin-block-start:6px; }}
.foot {{ margin-block-start:auto; display:grid; gap:14px; }}
.foot p {{ font-family:var(--serif); font-size:19px; line-height:1.4; color:var(--ink-2); max-inline-size:62ch; }}
"""

LOGO = ('<svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="27" cy="27" r="17" fill="none" stroke="#f7f3e8" stroke-width="5.5"/>'
        '<line x1="40.5" y1="40.5" x2="52" y2="52" stroke="#f7f3e8" stroke-width="5.5" stroke-linecap="round"/>'
        '<circle cx="27" cy="27" r="6" fill="#EF5350"/></svg>')
LOGO_INK = LOGO.replace("#f7f3e8", "#2b2722")


def doc(title, body, css="", cls="d"):
    return (f'<!doctype html>\n<!-- Ģenerēts ar scripts/oneoff-content/kas_finanse_biedribas_2026_viz.py -->\n'
            f'<html lang="lv"><head><meta charset="utf-8"><title>{title}</title><style>{CSS}{css}</style></head>'
            f'<body class="{cls}">{body}</body></html>')


def lead(n, kick, h1, dek, big):
    return (f'<section class="lead"><div class="brand">{LOGO}atmina.lv<span class="step">{n} / 2</span></div>'
            f'<div class="kick">{kick}</div><h1>{h1}</h1><p class="dek">{dek}</p><div class="big">{big}</div></section>')


KICK = "Atradums · biedrību finansējums"
NOTE1 = ("Rindas pēc naudas izcelsmes daļēji pārklājas: ES nauda var būt gan dotācijās, "
         "gan ārvalstu fondos, un ziedojumi var nākt arī no ārzemēm.")

# ---------------- 1. avoti (desktop) ----------------
mx = max(v for _, v in SEKTORS_2024)
rows = "".join(
    f'<div class="r{" hi" if n == ARV else ""}"><span class="n">{n}</span>'
    f'<span class="t"><i style="inline-size:{v / mx * 100:.2f}%"></i></span>'
    f'<span class="v num">{lv(v)}</span><span class="p num">{pct(v / KOPA_2024 * 100)}</span></div>'
    for n, v in SEKTORS_2024)
css1 = """
.bars { display:grid; grid-template-columns:330px 1fr 88px 88px; column-gap:18px; }
.bars .hd { display:contents; }
.bars .hd span { font-family:var(--mono); font-size:14px; color:var(--muted); padding-block-end:10px; border-block-end:1px solid var(--rule); }
.bars .hd span:nth-child(n+3) { text-align:end; }
.r { display:contents; }
.r > span { padding-block:15px; border-block-end:1px solid var(--rule); display:flex; align-items:center; font-size:20px; }
.r .n { color:var(--ink-2); }
.r .v, .r .p { justify-content:flex-end; font-family:var(--serif); font-size:22px; }
.r .p { color:var(--muted); }
.r .t i { display:block; block-size:22px; background:var(--bar); border-radius:0 4px 4px 0; }
.r.hi .n { color:var(--ink); font-weight:600; }
.r.hi .t i { background:var(--red); }
.r.hi .v, .r.hi .p { color:var(--red); font-weight:600; }
"""
p1 = doc("No kurienes nāk biedrību nauda",
         lead(1, KICK, "No kurienes nāk biedrību nauda",
              "Latvijas biedrību un nodibinājumu ieņēmumi 2024. gadā pēc gada pārskatu rindām.",
              '<div class="v num">3,0&nbsp;%</div>'
              '<p>biedrību un nodibinājumu 2024. gadā uzrādīja <b>ieņēmumus no ES un citiem ārvalstu fondiem</b>.</p>')
         + f'<section class="body"><h2>Ieņēmumi pēc avota, 2024<small>Kopā {lv(KOPA_2024)} milj. €</small></h2>'
           f'<div class="bars"><div class="hd"><span>Rinda</span><span></span><span>milj. €</span><span>daļa</span></div>{rows}</div>'
           f'<div class="foot"><p>{NOTE1}</p><div class="src">{SRC1}</div></div></section>',
         css1)

# ---------------- 2. DOTS (desktop) ----------------
H = 470  # diagrammas augstums px
MAXD = 1_200_000
cols = ""
for y, tot, arv in DOTS:
    cols += (f'<div class="c"><span class="tot num">{lv(tot / 1e6, 2)}</span>'
             f'<div class="stack" style="block-size:{tot / MAXD * H:.1f}px">'
             f'<i class="o" style="flex:{tot - arv}"></i><i class="a" style="flex:{arv}"></i></div>'
             f'<span class="y num">{y}</span><span class="osf">{OSF.get(y, "")}</span></div>')
css2 = f"""
.chart {{ display:grid; grid-template-columns:repeat({len(DOTS)}, 1fr); column-gap:18px; align-items:end;
         border-block-end:1px solid var(--ink-2); padding-block-end:0; block-size:{H + 40}px; }}
.c {{ display:flex; flex-direction:column; align-items:stretch; gap:8px; position:relative; }}
.c .tot {{ font-family:var(--serif); font-size:19px; text-align:center; color:var(--ink-2); }}
.stack {{ display:flex; flex-direction:column; gap:2px; }}
.stack i {{ display:block; background:var(--bar); }}
.stack .o {{ border-radius:4px 4px 0 0; }}
.stack .a {{ background:var(--red); }}
.c .y, .c .osf {{ position:absolute; inset-inline:0; text-align:center; }}
.c .y {{ inset-block-start:calc(100% + 10px); font-family:var(--mono); font-size:15px; color:var(--ink-2); }}
.c .osf {{ inset-block-start:calc(100% + 36px); font-size:15px; font-weight:600; color:var(--ink); white-space:nowrap; }}
.gap {{ block-size:52px; }}
"""
p2 = doc("Fonds DOTS: ieņēmumi 2017–2025",
         lead(2, KICK, "Fonds DOTS: ieņēmumi 2017–2025",
              "DOTS ir agrākais «Sorosa fonds – Latvija» ar jaunu nosaukumu. Pārskatos ārvalstu fondu nauda nav sadalīta pa devējiem.",
              '<div class="v num">0,4–1,1</div><p><b>milj. € gadā.</b> Fonda ieņēmumi no visiem avotiem 2017.–2025. gadā.</p>')
         + '<section class="body"><h2>Ieņēmumi gadā, milj. €<small>Zem gadiem: Open Society maksājumi fondam DOTS pēc ASV nodokļu deklarācijām</small></h2>'
           '<div class="key"><span><i class="sw" style="--c:var(--red)"></i>ES, EEZ un citi ārvalstu fondi</span>'
           '<span><i class="sw" style="--c:var(--bar)"></i>Pārējie ieņēmumi</span></div>'
           f'<div class="chart">{cols}</div><div class="gap"></div>'
           f'<div class="foot"><div class="src">{SRC2}</div></div></section>',
         css2)

# ---------------- mobilās versijas (1080 px plats) ----------------
MCSS = """
.m { inline-size:1080px; padding:64px 60px 56px; display:flex; flex-direction:column; gap:44px; }
.mbrand { display:flex; align-items:center; gap:16px; font-family:var(--serif); font-weight:700; font-size:40px; }
.mbrand svg { inline-size:48px; block-size:48px; }
.mbrand .step { margin-inline-start:auto; font-family:var(--mono); font-weight:500; font-size:28px; color:var(--muted); }
.m h2 { font-family:var(--serif); font-size:64px; line-height:1.08; font-weight:700; text-wrap:balance; }
.m h2 small { display:block; font-family:var(--sans); font-size:40px; font-weight:400; color:var(--muted); margin-block-start:14px; line-height:1.3; }
.m .note { font-family:var(--serif); font-size:40px; line-height:1.35; color:var(--ink-2); }
.m .src { font-size:26px; line-height:1.4; }
.m .key { font-size:40px; gap:16px 40px; }
.m .key .sw { inline-size:36px; block-size:36px; border-radius:6px; }
"""
mrows = "".join(
    f'<div class="mr{" hi" if n == ARV else ""}"><div class="l"><span>{n}</span>'
    f'<b class="num">{lv(v)}</b></div><div class="t"><i style="inline-size:{v / mx * 100:.2f}%"></i></div>'
    f'<div class="pp num">{pct(v / KOPA_2024 * 100)}</div></div>'
    for n, v in SEKTORS_2024)
mcss1 = """
.mbars { display:grid; }
.mr { padding-block:26px; border-block-end:2px solid var(--rule); display:grid; grid-template-columns:1fr auto; gap:14px 24px; }
.mr .l { grid-column:1 / -1; display:flex; justify-content:space-between; gap:24px; font-size:40px; color:var(--ink-2); line-height:1.25; }
.mr .l b { font-family:var(--serif); font-weight:600; color:var(--ink); }
.mr .t { align-self:center; }
.mr .t i { display:block; block-size:34px; background:var(--bar); border-radius:0 6px 6px 0; }
.mr .pp { font-family:var(--serif); font-size:40px; color:var(--muted); inline-size:180px; text-align:end; }
.mr.hi .l span, .mr.hi .l b, .mr.hi .pp { color:var(--red); font-weight:600; }
.mr.hi .t i { background:var(--red); }
"""
p1m = doc("No kurienes nāk biedrību nauda",
          f'<div class="mbrand">{LOGO_INK}atmina.lv<span class="step">1 / 2</span></div>'
          f'<h2>No kurienes nāk biedrību nauda<small>Ieņēmumi 2024. gadā, milj. €. Kopā {lv(KOPA_2024)} milj. €.</small></h2>'
          f'<div class="mbars">{mrows}</div><p class="note">{NOTE1}</p><div class="src">{SRC1}</div>',
          MCSS + mcss1, cls="m")

MH = 820
mcols = ""
for y, tot, arv in DOTS:
    mcols += (f'<div class="mc"><span class="tot num">{lv(tot / 1e6, 2)}</span>'
              f'<div class="stack" style="block-size:{tot / MAXD * MH:.1f}px">'
              f'<i class="o" style="flex:{tot - arv}"></i><i class="a" style="flex:{arv}"></i></div>'
              f'<span class="y num">{str(y)[2:]}</span></div>')
mcss2 = f"""
.mchart {{ display:grid; grid-template-columns:repeat({len(DOTS)}, 1fr); column-gap:14px; align-items:end;
          border-block-end:2px solid var(--ink-2); block-size:{MH + 60}px; }}
.mc {{ display:flex; flex-direction:column; gap:10px; position:relative; }}
.mc .tot {{ font-family:var(--serif); font-size:30px; text-align:center; color:var(--ink-2); }}
.stack {{ display:flex; flex-direction:column; gap:3px; }}
.stack i {{ display:block; background:var(--bar); }}
.stack .o {{ border-radius:6px 6px 0 0; }}
.stack .a {{ background:var(--red); }}
.mc .y {{ position:absolute; inset-inline:0; inset-block-start:calc(100% + 14px); text-align:center; font-family:var(--mono); font-size:30px; color:var(--ink-2); }}
.mosf {{ margin-block-start:40px; display:grid; grid-template-columns:auto 1fr auto; gap:14px 28px; font-size:40px; line-height:1.3; }}
.mosf b {{ font-family:var(--mono); font-weight:500; color:var(--ink-2); }}
.mosf i {{ font-style:normal; font-family:var(--serif); font-weight:600; text-align:end; }}
"""
p2m = doc("Fonds DOTS: ieņēmumi 2017–2025",
          f'<div class="mbrand">{LOGO_INK}atmina.lv<span class="step">2 / 2</span></div>'
          '<h2>Fonds DOTS: ieņēmumi 2017–2025<small>Milj. € gadā. Zem stabiņiem gada pēdējie divi cipari.</small></h2>'
          '<div class="key"><span><i class="sw" style="--c:var(--red)"></i>ES, EEZ un citi ārvalstu fondi</span>'
          '<span><i class="sw" style="--c:var(--bar)"></i>Pārējie ieņēmumi</span></div>'
          f'<div class="mchart">{mcols}</div>'
          '<div class="mosf"><b>2021</b><span>Open Society Institute</span><i class="num">70&nbsp;000&nbsp;$</i>'
          '<b>2023</b><span>Foundation to Promote Open Society</span><i class="num">360&nbsp;000&nbsp;$</i></div>'
          '<p class="note">Open Society maksājumi ir ASV nodokļu deklarācijās. DOTS pārskatos tie nav atdalīti no citiem ārvalstu fondiem.</p>'
          f'<div class="src">{SRC2}</div>',
          MCSS + mcss2, cls="m")

# ---------------- vāks (1600×900) ----------------
seg = "".join(
    f'<i class="{"hi" if n in (ARV, "Dotācijas un subsīdijas") else ""}{" arv" if n == ARV else ""}" style="flex:{v}"></i>'
    for n, v in SEKTORS_2024)
SHORT = {"Dotācijas un subsīdijas": "dotācijas", "Citi ieņēmumi": "citi", "Saimnieciskā darbība": "saimn. darbība",
         "Ziedojumi un dāvinājumi": "ziedojumi", "Biedru nauda un citas iemaksas": "biedru nauda", ARV: "ārvalstu fondi", "Mantojumi": ""}
seglbl = "".join(
    f'<span class="{"arv" if n == ARV else ""}" style="flex:{v}">' + (f'<b class="num">{pct(v / KOPA_2024 * 100)}</b>{SHORT[n]}' if SHORT[n] else '') + '</span>'
    for n, v in SEKTORS_2024)
mlist = "".join(
    f'<i class="{"hi" if n == "Dotācijas un subsīdijas" else ""}{" arv" if n == ARV else ""}"></i>'
    f'<span class="{"arv-t" if n == ARV else ""}">{n}</span><b class="num{" arv-t" if n == ARV else ""}">{pct(v / KOPA_2024 * 100)}</b>'
    for n, v in SEKTORS_2024)
cssv = """
.v0 { inline-size:1600px; block-size:900px; display:grid; grid-template-rows:auto 1fr auto; padding:56px 72px 48px; overflow:clip; }
.v0 .brand { color:var(--ink); }
.v0 h1 { font-family:var(--serif); font-weight:700; font-size:58px; line-height:1.08; margin-block-start:34px; max-inline-size:32ch; text-wrap:balance; }
.pair { display:grid; grid-template-columns:1fr 1fr 430px; column-gap:56px; align-items:end; align-self:center; }
.pair .n { font-family:var(--serif); font-weight:600; font-size:150px; line-height:0.9; letter-spacing:-0.02em; }
.pair p { margin-block-start:18px; font-size:24px; line-height:1.35; color:var(--ink-2); max-inline-size:20ch; }
.pair .arv .n, .pair .arv p b { color:var(--red); }
.pair p b { font-weight:600; color:var(--ink); }
.dots { border:1px solid var(--rule); padding:26px 28px; align-self:end; }
.dots .n { font-size:96px; }
.dots p { max-inline-size:none; font-size:22px; }
.share { margin-block-start:34px; grid-column:1 / 3; }
.share .bar { display:flex; gap:3px; block-size:28px; }
.share .bar i { background:var(--bar); }
.share .bar i:first-child { border-radius:4px 0 0 4px; }
.share .bar i:last-child { border-radius:0 4px 4px 0; }
.share .bar i.hi { background:var(--ink-2); }
.share .bar i.arv { background:var(--red); }
.seglbl { display:flex; gap:3px; margin-block-start:10px; }
.seglbl span { font-size:15px; line-height:1.25; color:var(--ink-2); overflow-wrap:anywhere; }
.seglbl span b { display:block; font-weight:600; color:var(--ink); }
.seglbl span.arv b, .seglbl span.arv { color:var(--red); }
.share .lbl { margin-block-start:14px; font-family:var(--mono); font-size:15px; color:var(--muted); }
.v0 .src { display:flex; justify-content:space-between; }
"""
p0 = doc("Kas finansē Latvijas biedrības",
         f'<div><div class="brand">{LOGO_INK}atmina.lv</div>'
         '<h1>Kas finansē Latvijas biedrības un nodibinājumus</h1></div>'
         '<div class="pair">'
         f'<div><div class="n num">{pct(169.83 / KOPA_2024 * 100)}</div><p><b>Dotācijas un subsīdijas</b> 2024. gadā</p></div>'
         f'<div class="arv"><div class="n num">{pct(51.62 / KOPA_2024 * 100)}</div><p><b>ES, EEZ un citi ārvalstu fondi</b> 2024. gadā</p></div>'
         '<div class="dots"><div class="n num">91&nbsp;%</div><p>no valsts maksājumiem fondam DOTS (2024. g.–15.07.2026.) saistīti ar festivālu LAMPA</p></div>'
         f'<div class="share"><div class="bar">{seg}</div><div class="seglbl">{seglbl}</div><div class="lbl">Visi ieņēmumi 2024. gadā: {lv(KOPA_2024)} milj. €</div></div>'
         '</div>'
         f'<div class="src"><span>{SRC1}</span><span>Valsts kancelejas tabula, 2026. g. septembris</span></div>',
         cssv, cls="v0")

cssv_m = """
.m h1 { font-family:var(--serif); font-weight:700; font-size:72px; line-height:1.08; text-wrap:balance; }
.mv { display:grid; gap:36px; }
.mv .n { font-family:var(--serif); font-weight:600; font-size:170px; line-height:0.9; letter-spacing:-0.02em; }
.mv p { margin-block-start:14px; font-size:42px; line-height:1.3; color:var(--ink-2); }
.mv p b { font-weight:600; color:var(--ink); }
.mv .arv .n, .mv .arv p b { color:var(--red); }
.mshare .bar { display:flex; gap:4px; block-size:40px; }
.mshare .bar i { background:var(--bar); }
.mshare .bar i:first-child { border-radius:6px 0 0 6px; }
.mshare .bar i:last-child { border-radius:0 6px 6px 0; }
.mshare .bar i.hi { background:var(--ink-2); }
.mshare .bar i.arv { background:var(--red); }
.mlist { display:grid; grid-template-columns:auto 1fr auto; gap:10px 18px; align-items:center; margin-block-start:24px; font-size:32px; color:var(--ink-2); }
.mlist i { inline-size:28px; block-size:28px; border-radius:5px; background:var(--bar); }
.mlist i.hi { background:var(--ink-2); } .mlist i.arv { background:var(--red); }
.mlist b { font-family:var(--serif); font-weight:600; text-align:end; color:var(--ink); }
.mlist .arv-t, .mlist b.arv-t { color:var(--red); }
.mshare .lbl { margin-block-start:16px; font-family:var(--mono); font-size:28px; color:var(--muted); line-height:1.4; }
.mdots { border:2px solid var(--rule); padding:36px 40px; }
.mdots .n { font-family:var(--serif); font-weight:600; font-size:120px; line-height:0.95; }
.mdots p { margin-block-start:14px; font-size:40px; line-height:1.3; color:var(--ink-2); }
"""
p0m = doc("Kas finansē Latvijas biedrības",
          f'<div class="mbrand">{LOGO_INK}atmina.lv</div>'
          '<h1>Kas finansē Latvijas biedrības un nodibinājumus</h1>'
          '<div class="mv">'
          f'<div><div class="n num">{pct(169.83 / KOPA_2024 * 100)}</div><p><b>Dotācijas un subsīdijas</b> 2024. gadā</p></div>'
          f'<div class="arv"><div class="n num">{pct(51.62 / KOPA_2024 * 100)}</div><p><b>ES, EEZ un citi ārvalstu fondi</b> 2024. gadā</p></div>'
          f'<div class="mshare"><div class="bar">{seg}</div><div class="mlist">{mlist}</div><div class="lbl">Visi ieņēmumi 2024. gadā: {lv(KOPA_2024)} milj. €</div></div>'
          '</div>'
          '<div class="mdots"><div class="n num">91&nbsp;%</div><p>no valsts maksājumiem fondam DOTS (2024. g.–15.07.2026.) saistīti ar festivālu LAMPA</p></div>'
          f'<div class="src">{SRC1}; Valsts kancelejas tabula, 2026. g. septembris</div>',
          MCSS + cssv_m, cls="m")

PAGES = {
    "vaks": (p0, 1600, 900),
    "vaks-mob": (p0m, 1080, None),
    "1-avoti": (p1, 1600, 900),
    "1-avoti-mob": (p1m, 1080, None),
    "2-dots": (p2, 1600, 900),
    "2-dots-mob": (p2m, 1080, None),
}

OUT.mkdir(parents=True, exist_ok=True)
for k, (html, _, _) in PAGES.items():
    (OUT / f"{k}.html").write_text(html, encoding="utf-8")

if __name__ == "__main__" and "--render" in sys.argv:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="chrome")
        for k, (_, w, h) in PAGES.items():
            f = OUT / f"{k}.html"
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
            png = IMG / f"{SLUG}-{k}.png"
            png.parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(png), full_page=False)
            print(f"  {png} ({w}×{h})")
            pg.close()
        br.close()
