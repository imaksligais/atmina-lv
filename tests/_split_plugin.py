"""pytest spraudnis `scripts/run_tests.py` vajadzībām (ielādē ar ``-p tests._split_plugin``).

* ``ATMINA_SPLIT_LOG=<fails>`` — katra testa iznākums (vai, ar ``--collect-only``,
  savākto testu saraksts) JSON failā. No tā skripts pierāda, ka abas daļas kopā
  izpildīja visu kopu; pytest izejas kods 0 to nepierāda.
* ``ATMINA_NO_BROWSER=1`` — pārlūka palaišana krīt. Pārlūka failus skripts atrod
  pēc teksta; tests, kas pārlūku palaiž caur palīgmoduli, citādi nemanīts ietu
  paralēlajā daļā, un reizē strādātu divi pārlūki.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

_outcomes: dict[str, str] = {}


def pytest_configure(config):
    if os.environ.get("ATMINA_NO_BROWSER") != "1":
        return
    try:
        from playwright._impl._browser_type import BrowserType
    except ImportError:  # Playwright nav obligāts
        return

    async def _refuse(self, *args, **kwargs):
        raise RuntimeError(
            "Tests palaiž pārlūku ārpus pārlūka daļas. Ieraksti testa failā vārdu "
            "«playwright» (piem., komentārā), lai scripts/run_tests.py to laistu secīgi.")

    BrowserType.launch = _refuse
    BrowserType.launch_persistent_context = _refuse


def pytest_runtest_logreport(report):
    seen = _outcomes.get(report.nodeid)
    if report.failed or seen == "failed":
        _outcomes[report.nodeid] = "failed"
    elif report.skipped or seen == "skipped":
        _outcomes[report.nodeid] = "skipped"
    else:
        _outcomes[report.nodeid] = "passed"


def pytest_sessionfinish(session):
    target = os.environ.get("ATMINA_SPLIT_LOG")
    if not target or hasattr(session.config, "workerinput"):  # xdist darbinieks
        return
    if session.config.option.collectonly:
        data = {item.nodeid: "collected" for item in session.items}
    else:
        data = _outcomes
    Path(target).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
