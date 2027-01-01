"""Saeimas sasaukums — vienīgā vieta, kur dzīvo sasaukuma numurs.

Titania katram sasaukumam tur atsevišķu bāzi (`LIVS13`, `LIVS14`, …), un
dokumentu numuri nes sasaukuma sufiksu (`1315/Lp14`, `1/Lp15`). Pārslēgšana uz
nākamo sasaukumu ir `SAEIMA_CONVOCATION` maiņa + pārbaude pēc
`docs/plans/archive/2026-09-27-15-saeima-sasaukums.md` § Pārslēgšanas diena.
Numuru paterni jau tagad ir neatkarīgi no sasaukuma, jo pārejas laikā vienā
sēdē var parādīties abu sasaukumu numuri.

Modulis bez projekta iekšējām atkarībām: tas importē tikai standarta
bibliotēku, tāpēc to drīkst importēt gan `src.saeima`, gan `src.render`.
"""
from __future__ import annotations

import re

SAEIMA_CONVOCATION = 15

# Dokumenta numura sufikss jebkuram sasaukumam: Lp14, Lm15, P15 …
# Tieši divi cipari, un aiz tiem nav cipara (`/P140` nav paziņojums).
BILL_SUFFIX = r"(?:Lp|Lm|P)\d{2}(?!\d)"

_BILL_TYPE_RE = re.compile(r"(Lp|Lm|P)(\d{2})")
_BILL_NR_TAIL_RE = re.compile(rf"/({BILL_SUFFIX})$")
_KIND_LABELS = {"Lp": "Likumprojekts", "Lm": "Lēmuma projekts", "P": "Pieprasījums"}
_KIND_ORDER = {"Lp": 0, "Lm": 1, "P": 2}
_KIND_PLURALS = {"Lp": "Likumprojekti", "Lm": "Lēmumu projekti", "P": "Pieprasījumi"}


def bill_type_filter_label(bill_type: str, show_convocation: bool = False) -> str:
    """Filtra pogas teksts: «Likumprojekti». Ja tas pats veids sarakstā ir no
    vairākiem sasaukumiem (14. un 15. Saeimas pārejā), pieliek «(14. Saeima)».
    Nezināmu tipu atdod nemainītu."""
    m = _BILL_TYPE_RE.fullmatch(bill_type or "")
    if not m:
        return bill_type or ""
    label = _KIND_PLURALS[m.group(1)]
    return f"{label} ({int(m.group(2))}. Saeima)" if show_convocation else label


def base_url(convocation: int = SAEIMA_CONVOCATION) -> str:
    """Sasaukuma darba kārtību datubāzes adrese, piem. `…/LIVS14/SaeimaLIVS2_DK.nsf`."""
    return f"https://titania.saeima.lv/LIVS{convocation}/SaeimaLIVS2_DK.nsf"


def is_valid_bill_type(bill_type: str | None) -> bool:
    """`Lp`/`Lm`/`P` + divciparu sasaukums (`Lp14`, `P15`)."""
    return bool(bill_type) and _BILL_TYPE_RE.fullmatch(bill_type) is not None


def bill_type_from_nr(doc_nr: str | None) -> str | None:
    """`'1/Lp15'` → `'Lp15'`; neatpazīstams numurs → `None`."""
    m = _BILL_NR_TAIL_RE.search(doc_nr or "")
    return m.group(1) if m else None


def bill_kind(bill_type: str | None) -> tuple[str, int] | None:
    """`'Lp15'` → `('Likumprojekts', 15)`; neatpazīstams tips → `None`."""
    m = _BILL_TYPE_RE.fullmatch(bill_type or "")
    if not m:
        return None
    return _KIND_LABELS[m.group(1)], int(m.group(2))


def unfinished_in_saeima(bill_type: str | None, status: str | None) -> int | None:
    """Iepriekšējās Saeimas numurs, ja projekts tajā palika nepabeigts; citādi `None`.

    `current_status='procesā'` DB nozīmē tikai «nav gala lēmuma». Pēc Saeimas maiņas vecais
    numurs vairs nav «procesā»: ko jaunā Saeima turpina, tam ir jauns numurs (`CONTINUED_AS_SQL`).
    """
    kind = bill_kind(bill_type)
    if kind is None or status != "procesā" or kind[1] >= SAEIMA_CONVOCATION:
        return None
    return kind[1]


def bill_type_sort_key(bill_type: str) -> tuple[int, int, str]:
    """Jaunākais sasaukums pirmais, tad Lp → Lm → P; nezināmie beigās."""
    m = _BILL_TYPE_RE.fullmatch(bill_type or "")
    if not m:
        return (1, 0, bill_type or "")
    return (-int(m.group(2)), _KIND_ORDER[m.group(1)], "")


_DOC_NR_RE = re.compile(r"\d+/(Lp|Lm|P)(\d{2})")


def bill_document_url(document_nr: str | None) -> str | None:
    """titania dokumenta saite no numura: Lp → `saeimalivs{N}.nsf`, Lm/P →
    `saeimalivs_lmp.nsf` (abi `webSasaiste` skats; formas no `saeima_votes.document_url`,
    2026-10-20). Neatpazīstams numurs → `None`."""
    m = _DOC_NR_RE.fullmatch(document_nr or "")
    if not m:
        return None
    kind, n = m.group(1), int(m.group(2))
    db = f"saeimalivs{n}.nsf" if kind == "Lp" else "saeimalivs_lmp.nsf"
    return (f"https://titania.saeima.lv/LIVS{n}/{db}/webSasaiste"
            f"?OpenView&restricttocategory={document_nr}")
