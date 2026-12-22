"""Rādītāja salīdzinājums ar gadu iepriekš un teikums lasītājam — bez LLM.

Visi rādītāji salīdzināti vienādi: ar to pašu periodu gadu iepriekš (mēnesis
pret mēnesi noķertu sezonu, ne tendenci). Mērvienību nosaka ``cfg["change"]``
(sk. ``src/csp/tables.py``). Vērtējuma («labi»/«slikti») te nav apzināti.
"""

from __future__ import annotations

import re

from src.csp.tables import _NB, _lv

_PERIOD = re.compile(r"(\d{4})(?:M(\d{2})|Q([1-4]))?")
_MONTHS = (
    "janvāris", "februāris", "marts", "aprīlis", "maijs", "jūnijs",
    "jūlijs", "augusts", "septembris", "oktobris", "novembris", "decembris",
)


def period_index(period: str) -> int:
    """Mēnešu skaits no 0. gada — kopīga laika ass M, Q un A periodiem.

    Nepazīstama perioda forma → ``ValueError`` ar pašu periodu (T12: CSP formāta
    maiņa jāredz uzreiz, ne kā nepareizs grafiks).
    """
    m = _PERIOD.fullmatch(period)
    if not m or (m[2] and not 1 <= int(m[2]) <= 12):
        raise ValueError(f"Nepazīstams CSP periods: {period!r}")
    return int(m[1]) * 12 + (int(m[2]) - 1 if m[2] else (int(m[3]) - 1) * 3 if m[3] else 0)


def year_ago(period: str) -> str:
    return f"{int(period[:4]) - 1}{period[4:]}"


def period_name(period: str, locative: bool = False) -> str:
    """«2026. gada novembris» / «2026. gada 3. ceturksnis» / «2025. gads»;
    ``locative`` — «… novembrī», «… ceturksnī», «… gadā»."""
    idx = period_index(period)
    year = period[:4]
    if "M" in period:
        if locative:
            from src.render._common.dates import _LV_MONTHS_LOC  # cikls, sk. tables._lv

            return f"{year}. gada {_LV_MONTHS_LOC[idx % 12]}"
        return f"{year}. gada {_MONTHS[idx % 12]}"
    if "Q" in period:
        return f"{year}. gada {period[-1]}. {'ceturksnī' if locative else 'ceturksnis'}"
    return f"{year}. {'gadā' if locative else 'gads'}"


def yoy_pct(values: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Katra perioda pārmaiņa procentos pret to pašu periodu gadu iepriekš."""
    by_period = dict(values)
    out = []
    for period, value in values:
        base = by_period.get(year_ago(period))
        if base:
            out.append((period, (value - base) / abs(base) * 100))
    return out


def _plain(v: float, decimals: int) -> str:
    """Starpības skaitlis bez zīmes un bez liekas «,0»: 0,3 · 1 · 21 000."""
    text = _lv(abs(v), decimals)
    return text[:-2] if text.endswith(",0") else text


def _is_one(number: str) -> bool:
    """LV vienskaitļa forma: 1, 21, 0,1 — bet ne 11."""
    digits = re.sub(r"[^\d,]", "", number)
    return digits.endswith("1") and ("," in digits or not digits.endswith("11"))


def compare(values: list[tuple[str, float]], cfg: dict) -> dict | None:
    """Pēdējā vērtība pret gadu iepriekš; ``None``, ja tāda perioda nav.

    ``sign`` −1/0/1; ``amount`` — «0,3 procentpunktiem», «4,0 %» (aiz «par»);
    ``text`` — tas pats tabulai ar zīmi: «−0,3 procentpunkti».
    """
    period, latest = values[-1]
    prev = dict(values).get(year_ago(period))
    if prev is None:
        return None
    dec, kind = cfg["decimals"], cfg["change"]
    if kind == "pct":
        if not prev:
            return None
        diff, dec = round((latest - prev) / abs(prev) * 100, 1), 1
    else:
        diff = round(round(latest, dec) - round(prev, dec), dec)
        if kind == "abs":
            diff, dec = round(diff * cfg.get("scale", 1)), 0
    sign = (diff > 0) - (diff < 0)
    number = _lv(abs(diff), 1) if kind == "pct" else _plain(diff, dec)
    one = _is_one(number)
    nominative, after_par = {
        "pct": ("%", "%"),
        "pp": (("procentpunkts", "procentpunktu") if one else ("procentpunkti", "procentpunktiem")),
        "points": (("punkts", "punktu") if one else ("punkti", "punktiem")),
        # 2 945 cilvēki, 1 291 cilvēks, bet 21 000 cilvēku (aiz apaļa skaitļa ģenitīvs).
        "abs": ("cilvēks" if one else "cilvēku" if number.endswith("0") else "cilvēki", ""),
    }[kind]
    mark = "+" if sign > 0 else "\u2212"
    return {
        "prev": prev, "diff": diff, "sign": sign,
        "amount": f"{number}{_NB}{after_par}".strip(),
        "text": f"{mark}{number}{_NB}{nominative}".strip() if sign else "bez izmaiņām",
    }


def _people(v: float) -> str:
    """«1 291 cilvēku» / «4 236 cilvēkiem» (aiz «par»)."""
    number = _lv(abs(v))
    return f"{number}{_NB}{'cilvēku' if _is_one(number) else 'cilvēkiem'}"


def _migration(v: float) -> str:
    if not v:
        return "iebrauca un izbrauca vienāds skaits cilvēku"
    verbs = ("Latvijā iebrauca", "izbrauca") if v > 0 else ("no Latvijas izbrauca", "iebrauca")
    return f"{verbs[0]} par {_people(v)} vairāk, nekā {verbs[1]}"


def _inflation(v: float) -> str:
    if not round(v, 1):
        return "patēriņa cenas bija tādas pašas kā pirms gada"
    return (f"patēriņa cenas bija par {_lv(abs(v), 1)}{_NB}% "
            f"{'augstākas' if v > 0 else 'zemākas'} nekā pirms gada")


def _growth(v: float) -> str:
    if not round(v, 1):
        return "ekonomika bija tikpat liela kā pirms gada"
    return (f"ekonomika bija par {_lv(abs(v), 1)}{_NB}% "
            f"{'lielāka' if v > 0 else 'mazāka'} nekā pirms gada")


def _growth_before(v: float) -> str:
    if not round(v, 1):
        return "izmaiņu nebija"
    return f"{'pieaugums' if v > 0 else 'kritums'} bija {_lv(abs(v), 1)}{_NB}%"


# tabula → (teikuma kodols «… bija {vērtība}», vārds pieaugumam, vārds kritumam)
_LEVEL = {
    "NVA011m": ("reģistrētais bezdarbs bija {v}", "augstāks", "zemāks"),
    "DSV010m": ("vidējā bruto alga bija {v}", "lielāka", "mazāka"),
    "IRS010m": ("Latvijā bija {v} iedzīvotāju", "vairāk", "mazāk"),
    "NNI030": ("Džini koeficients bija {v}", "augstāks", "zemāks"),
    "IKP010": ("IKP uz vienu iedzīvotāju bija {v}", "lielāks", "mazāks"),
    "VFV050": ("valsts parāds bija {v}", "lielāks", "mazāks"),
    "KRE020m": ("rūpniecības konfidences rādītājs bija {v}", "augstāks", "zemāks"),
}
# tabula → teikums, kur pati vērtība jau ir salīdzinājums; otrā daļa — gadu iepriekš
_OWN = {
    "PCI021m": (_inflation, lambda v: f"inflācija bija {_lv(v, 1)}{_NB}%"),
    "ISP010c": (_growth, _growth_before),
    "IBE010": (_migration, _migration),
}
# tabula → (pamatsērijas breakdown, teikums par to pašu periodu)
_ASIDE = {
    "IKP010": ("CP", lambda v: f"Kopā valsts IKP bija {_lv(v / 1_000_000, 1)}{_NB}mljrd.{_NB}€."),
    "VFV050": ("TOTAL", lambda v: f"Naudā tas bija {_lv(v / 1_000, 1)}{_NB}mljrd.{_NB}€."),
}


def aside_breakdown(table_id: str) -> str | None:
    return _ASIDE[table_id][0] if table_id in _ASIDE else None


def sentence(table_id: str, values: list[tuple[str, float]], cfg: dict,
             aside_values: dict[str, float] | None = None) -> str:
    """Viens divi teikumi: kas ir jaunākais skaitlis un kā tas mainījies gadā."""
    period, latest = values[-1]
    when = period_name(period, locative=True)
    change = compare(values, cfg)
    if table_id in _OWN:
        own, before = _OWN[table_id]
        text = f"{when} {own(latest)}."
        if change:
            text += f" Gadu iepriekš {before(change['prev'])}."
    else:
        core, more, less = _LEVEL[table_id]
        text = f"{when} {core.format(v=cfg['format_value'](latest))}"
        ago = "gadu iepriekš" if cfg["freq"] == "A" else "pirms gada"
        if change and change["sign"]:
            text += f", par {change['amount']} {more if change['sign'] > 0 else less} nekā {ago}"
        elif change:
            text += f", tikpat, cik {ago}"
        text += "."
    if table_id in _ASIDE and (aside_values or {}).get(period) is not None:
        text += f" {_ASIDE[table_id][1](aside_values[period])}"
    return text
