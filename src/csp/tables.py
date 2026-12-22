"""Configuration for 10 CSP statistical tables.

Lasītājam rāda VIENU sēriju no katras tabulas: ``breakdown`` (``csp_data``
kolonna), ar ``derive="yoy_pct"`` — tās pārmaiņas pret to pašu periodu gadu
iepriekš. ``extra`` ir papildu sērijas no tās pašas CSP tabulas; ``sync`` tās
glabā zem to pašu ``breakdown``.

``change`` nosaka, kā salīdzina ar gadu iepriekš (``src/csp/insights.py``):
``pp`` — procentpunkti (vērtība pati ir procenti), ``points`` — punkti (saldo,
kas iet cauri nullei), ``pct`` — procenti, ``abs`` — skaits. Noklusējuma nav:
procenti no procentiem vai no negatīva saldo lasītāju maldina («−23,5 %»
inflācijai, kas nokrita no 3,4 % uz 2,6 %).
``decimals`` ir rādītās vērtības precizitāte; starpību rēķina no noapaļotajām
vērtībām, lai lasītājs to var pārrēķināt. ``scale``: vērtība × scale = skaits.
"""


def _lv(v: float, decimals: int = 0, sign: bool = False) -> str:
    """LV skaitlis caur mājas formatētāju ``_lv_number`` (NBSP tūkstošiem,
    decimālkomats, U+2212). Imports ir funkcijā: ``src.render`` importē šo
    moduli (statistika.py), tāpēc moduļa līmeņa imports veidotu ciklu."""
    from src.render._common.filters import _lv_number

    return _lv_number(v, decimals, sign=sign)


_NB = "\u00a0"

TABLES: dict[str, dict] = {
    "NVA011m": {
        "path": "EMP/NBBA/NVA/NVA011m",
        "label": "Reģistrētais bezdarbs",
        "domain": "social",
        "group": "Cenas, darbs un ienākumi",
        "freq": "M",
        "unit": "%",
        "history_years": 25,
        "query": [
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["NVA011m"]}},
        ],
        "value_indicator": "EliminatedValue",
        # CSP restructured this table in 2024 — current only has 2024+.
        # Archive holds 2008-2023 under a different path/content code.
        "archive": {
            "path": "EMP/NBBA/A_NBBA/NVA010m",
            "query": [
                {"code": "ContentsCode", "selection": {"filter": "item", "values": ["NVA010m"]}},
            ],
        },
        "topics": ["Darbs un nodarbinātība"],
        "keywords": ["bezdarbs", "darbs", "nodarbinātība", "bezdarbnieki", "darba tirgus"],
        "breakdown": "_total_",
        "change": "pp",
        "decimals": 1,
        "format_value": lambda v: f"{_lv(v, 1)}{_NB}%",
        "note": "Reģistrēto bezdarbnieku daļa no ekonomiski aktīvajiem iedzīvotājiem mēneša beigās.",
    },
    "PCI021m": {
        "path": "VEK/PC/PCI/PCI021m",
        "label": "Inflācija",
        "domain": "prices",
        "group": "Cenas, darbs un ienākumi",
        "freq": "M",
        "unit": "%",
        "history_years": 25,
        "query": [
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["PCI021m6"]}},
        ],
        "value_indicator": "EliminatedValue",
        "topics": ["Degviela un enerģētika", "Budžets un finanses"],
        "keywords": ["inflācija", "cenas", "dārdzība", "patēriņš", "pārtikas cenas"],
        "breakdown": "_total_",
        "change": "pp",
        "decimals": 1,
        "format_value": lambda v: f"{_lv(v, 1)}{_NB}%",
        "note": "Patēriņa cenu pārmaiņas pret to pašu mēnesi gadu iepriekš.",
    },
    "DSV010m": {
        "path": "EMP/DS/DSV/DSV010m",
        "label": "Vidējā bruto alga",
        "domain": "economy",
        "group": "Cenas, darbs un ienākumi",
        "freq": "M",
        "unit": "EUR",
        "history_years": 25,
        "query": [
            {"code": "GRS_NET", "selection": {"filter": "item", "values": ["GRS"]}},
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["DSV010m"]}},
        ],
        "value_indicator": "EliminatedValue",
        "topics": ["Darbs un nodarbinātība"],
        "keywords": ["alga", "algas", "atalgojums", "samaksa", "darba alga"],
        "breakdown": "GRS",
        "change": "pct",
        "decimals": 0,
        "format_value": lambda v: f"{_lv(v)}{_NB}€",
        "note": "Mēneša vidējā darba samaksa pirms nodokļiem. Cenu kāpums nav atskaitīts.",
    },
    "IRS010m": {
        "path": "POP/IR/IRS/IRS010m",
        "label": "Iedzīvotāju skaits",
        "domain": "state",
        "group": "Iedzīvotāji",
        "freq": "M",
        "unit": "tūkst.",
        "history_years": 20,
        "query": [
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["IRS010m"]}},
        ],
        "value_indicator": "EliminatedValue",
        "topics": ["Demogrāfija"],
        "keywords": ["iedzīvotāji", "demogrāfija", "populācija", "iedzīvotāju skaits"],
        "breakdown": "_total_",
        "change": "abs",
        "decimals": 1,
        "scale": 1_000,
        "format_value": lambda v: _lv(v * 1_000),
        "note": "Iedzīvotāju skaits mēneša sākumā, noapaļots līdz simtiem. Jaunākie dati ir provizoriski.",
    },
    "NNI030": {
        "path": "POP/NN/NNI/NNI030",
        "label": "Ienākumu nevienlīdzība",
        "domain": "social",
        "group": "Cenas, darbs un ienākumi",
        "freq": "A",
        "unit": "%",
        "history_years": 25,
        "query": [
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["NNI030"]}},
        ],
        "value_indicator": "EliminatedValue",
        "topics": ["Sociālā politika"],
        "keywords": ["nevienlīdzība", "džini", "nabadzība", "ienākumu nevienlīdzība"],
        "breakdown": "_total_",
        "change": "pp",
        "decimals": 1,
        "format_value": lambda v: f"{_lv(v, 1)}{_NB}%",
        "note": "Džini koeficients. 0 % nozīmē, ka visiem ir vienādi ienākumi, "
                "100 % — ka visus ienākumus saņem viens cilvēks. Jaunākā gada dati ir provizoriski.",
    },
    "IKP010": {
        "path": "VEK/IK/IKP/IKP010",
        "label": "IKP uz vienu iedzīvotāju",
        "domain": "economy",
        "group": "Ekonomika",
        "freq": "A",
        "unit": "EUR",
        "history_years": 30,
        # Pamatsērija: IKP kopā, tūkst. eiro (teikumam detaļu lapā).
        "query": [
            {"code": "PRICES", "selection": {"filter": "item", "values": ["CP"]}},
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["IKP010"]}},
        ],
        "extra": [{
            "breakdown": "per_capita",
            "query": [
                {"code": "PRICES", "selection": {"filter": "item", "values": ["CP"]}},
                {"code": "ContentsCode", "selection": {"filter": "item", "values": ["IKP0101"]}},
            ],
        }],
        "value_indicator": "EliminatedValue",
        "topics": ["Budžets un finanses"],
        "keywords": ["IKP", "ekonomika", "iekšzemes kopprodukts", "ekonomiskā izaugsme"],
        "breakdown": "per_capita",
        "change": "pct",
        "decimals": 0,
        "format_value": lambda v: f"{_lv(v)}{_NB}€",
        "note": "Faktiskajās cenās, tāpēc pieaugumā ir arī cenu kāpums.",
    },
    "ISP010c": {
        "path": "VEK/IS/ISP/ISP010c",
        "label": "IKP pieaugums",
        "domain": "economy",
        "group": "Ekonomika",
        "freq": "Q",
        "unit": "%",
        "history_years": 30,
        "query": [
            {"code": "PRICES", "selection": {"filter": "item", "values": ["CLV2020"]}},
            {"code": "SESON", "selection": {"filter": "item", "values": ["NSA"]}},
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["ISP010c"]}},
        ],
        "value_indicator": "EliminatedValue",
        "topics": ["Budžets un finanses"],
        "keywords": ["IKP", "ceturksnis", "ekonomiskā izaugsme"],
        "breakdown": "CLV2020",
        "derive": "yoy_pct",
        "change": "pp",
        "decimals": 1,
        "format_value": lambda v: f"{_lv(v, 1, sign=True)}{_NB}%",
        "note": "Ceturkšņa IKP pret to pašu ceturksni gadu iepriekš, 2020. gada "
                "salīdzināmajās cenās. Cenu kāpums ir atskaitīts.",
    },
    "VFV050": {
        "path": "VEK/VF/VFV/VFV050",
        "label": "Valsts parāds",
        "domain": "state",
        "group": "Ekonomika",
        "freq": "A",
        "unit": "% no IKP",
        "history_years": 30,
        # Pamatsērija: parāds milj. eiro (teikumam detaļu lapā).
        "query": [
            {"code": "INDICATOR", "selection": {"filter": "item", "values": ["TOTAL"]}},
            {"code": "SECTOR", "selection": {"filter": "item", "values": ["S13"]}},
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["VFV050"]}},
        ],
        "extra": [{
            "breakdown": "GD_PC_GDP",
            "query": [
                {"code": "INDICATOR", "selection": {"filter": "item", "values": ["GD_PC_GDP"]}},
                {"code": "SECTOR", "selection": {"filter": "item", "values": ["S13"]}},
                {"code": "ContentsCode", "selection": {"filter": "item", "values": ["VFV050"]}},
            ],
        }],
        "value_indicator": "EliminatedValue",
        "topics": ["Budžets un finanses"],
        "keywords": ["parāds", "valsts parāds", "budžets", "deficīts", "aizņēmumi"],
        "breakdown": "GD_PC_GDP",
        "change": "pp",
        "decimals": 1,
        "format_value": lambda v: f"{_lv(v, 1)}{_NB}% no IKP",
        "note": "Vispārējās valdības parāds gada beigās, ieskaitot pašvaldības.",
    },
    "KRE020m": {
        "path": "VEK/KR/KRE/KRE020m",
        "label": "Rūpniecības konfidence",
        "domain": "economy",
        "group": "Ekonomika",
        "freq": "M",
        "unit": "punkti",
        "history_years": 20,
        "query": [
            {"code": "VAL", "selection": {"filter": "item", "values": ["NSA"]}},
            {"code": "INDICATOR", "selection": {"filter": "item", "values": ["CI_IND"]}},
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["KRE020m"]}},
        ],
        "value_indicator": "EliminatedValue",
        "topics": ["Uzņēmējdarbība"],
        "keywords": ["uzņēmēji", "konfidence", "bizness", "uzņēmējdarbība", "ekonomiskais sentiments"],
        "breakdown": "NSA",
        "change": "points",
        "decimals": 1,
        "format_value": lambda v: _lv(v, 1, sign=True),
        "note": "Rūpniecības uzņēmumu noskaņojums. Ja rādītājs ir zem nulles, pesimistisku "
                "atbilžu ir vairāk nekā optimistisku.",
    },
    "IBE010": {
        "path": "POP/IB/IBE/IBE010",
        "label": "Migrācijas saldo",
        "domain": "social",
        "group": "Iedzīvotāji",
        "freq": "A",
        "unit": "cilvēki",
        "history_years": 25,
        "query": [
            {"code": "INDICATOR", "selection": {"filter": "item", "values": ["MIGR_NET"]}},
            {"code": "COUNTRY_GROUP", "selection": {"filter": "item", "values": ["TOTAL"]}},
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["IBE010"]}},
        ],
        "value_indicator": "EliminatedValue",
        "topics": ["Demogrāfija"],
        "keywords": ["migrācija", "emigrācija", "imigrācija", "izceļošana"],
        "breakdown": "MIGR_NET",
        "change": "abs",
        "decimals": 0,
        "format_value": lambda v: _lv(v, sign=True),
        "note": "Iebraukušie mīnus izbraukušie gada laikā. Kopš 2023. gada skaitļi aprēķināti "
                "ar jaunu metodi un nav pilnībā salīdzināmi ar agrākiem.",
    },
}

# Periods per year by frequency — used to convert history_years to API "top N"
FREQ_PERIODS_PER_YEAR = {"M": 12, "Q": 4, "A": 1}

# Rindu secība pārskata tabulā; vienas grupas ("group") rindas stāv blakus.
DASHBOARD_ORDER = [
    "PCI021m",   # Inflācija
    "DSV010m",   # Algas
    "NVA011m",   # Bezdarbs
    "NNI030",    # Džini
    "ISP010c",   # IKP pieaugums (ceturksnis)
    "IKP010",    # IKP uz iedzīvotāju (gads)
    "VFV050",    # Valsts parāds
    "KRE020m",   # Rūpniecības konfidence
    "IRS010m",   # Iedzīvotāji
    "IBE010",    # Migrācija
]
