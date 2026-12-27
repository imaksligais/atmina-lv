"""`saeima_votes.result` vārdnīca nav binārā — UI lasītāji to nedrīkst pieņemt.

Konteksts: korpusā līdz 2026-08-18 `result` bija {`Pieņemts`, `Noraidīts`, NULL}.
Operatora verdikts 2026-08-18 (BACKLOG § Saeima) paplašināja vārdnīcu ar burtisko
avota etiķeti `Nod. kom.` (nodots komisijām; rindas 1435, 905, 956, 6192) —
apzināti NEkartējot to uz `Pieņemts`.

Abas publiskās virsmas, kas rāda `result`, līdz tam bija binārs if/else, kur
"viss, kas nav Pieņemts" krita uz `badge-red`. Sarkana nozīmīte uz `Nod. kom.`
apgalvotu noraidījumu, kāda nav — tas ir tieši tā klase, kas jau vienreiz
uzrakstīja "None" sarkanā (labots 2026-08-17). Šie testi piesien trešo zaru.

Virsmas: `templates/index.html.j2` (jaunāko balsojumu tabula) — šeit; kopš 2026-12-27
rezultāts tur ir teksts bez krāsas, tāpēc neviena etiķete nevar izskatīties pēc
noraidījuma. `assets/bmv1.js` saraksta kartītes iznākums (`resultClass()`) — izpildīts
node vidē `tests/test_balsojumi_readability.py::test_unknown_result_never_renders_a_red_badge`.
"""

import re
from pathlib import Path

import pytest
from jinja2 import Environment

_INDEX = Path("templates/index.html.j2")


def _result_cell_source() -> str:
    """Izvelk īsto `result` <td> no index.html.j2 — testam jālasa tas, ko raksta."""
    for line in _INDEX.read_text(encoding="utf-8").splitlines():
        if "v.result" in line and "<td>" in line:
            return line.strip()
    pytest.fail("index.html.j2 vairs nesatur v.result šūnu — vai virsma pārcelta?")


def _render_cell(result_value):
    env = Environment(autoescape=True)
    return env.from_string(_result_cell_source()).render(v={"result": result_value})


@pytest.mark.parametrize(("result", "shown"), [
    ("Pieņemts", "Pieņemts"), ("Noraidīts", "Noraidīts"), ("Nod. kom.", "Nod. kom."), (None, "—")])
def test_result_is_shown_literally_and_without_a_verdict_colour(result, shown):
    html = _render_cell(result)
    assert re.sub(r"<[^>]+>", "", html).strip() == shown
    assert "badge" not in html
