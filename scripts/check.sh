#!/usr/bin/env bash
# Phase 0 safety net — every refactor phase must end with this green.
# Steps:
#   1. ruff lint (config in pyproject.toml; ignores documented there)
#   2. pytest -q (excludes `slow` by default — see CHECK_PYTEST_MARKERS below;
#      pre-existing failures listed in docs/refactor/baseline-2026-04-29.md are
#      tolerated, NEW failures fail)
#   3. generate_public_site() smoke — confirms templates + DB read path
#      stay wired after any module split
#   4. check_output.py — validates the tree step 3 wrote
#
# Without data/atmina.db (a fresh clone: the database is not distributed) steps
# 3 and 4 are skipped: the last line says so and the exit code is 3, never 0.
#
# Usage: bash scripts/check.sh
# Windows: activate the venv first: .venv/Scripts/activate
set -e

# Pēdējā rinda VIENMĒR nosauc iznākumu — arī tad, kad izejas kods pazūd.
#
# Kāpēc: konveijera izejas kods ir PĒDĒJĀS komandas kods, tāpēc
# `bash scripts/check.sh 2>&1 | tail -20` atgriež `tail` nulli arī tad, kad
# pytest ir kritis. `wiki/operations/commands.md` par to brīdina kopš
# 2026-08-16 — un 2026-08-27 tas notika VĒLREIZ, ar to pašu sekām: sarkans
# pytest tika nolasīts kā "exit 0". Piezīme, kas nokrita divreiz, ir vārts,
# kas paļaujas uz cilvēka atmiņu; šis trap to pārvērš izvadā.
#
# Pēc šī: `| tail` loga pēdējā rinda ir vai nu "==> all checks passed", vai
# "==> CHECK FAILED (exit N)" (bez datubāzes — "==> ruff un testi izturēti; IZLAISTS …", kods 3). Nav jāsaskaņo ar izejas kodu, ko caurule apēd.
_check_exit_banner() {
    local rc=$?
    if [ "$rc" -ne 0 ] && [ -z "${SKIPPED_NO_DB:-}" ]; then
        echo ""
        echo "==> CHECK FAILED (exit $rc) — skaties augstāk, kurš solis krita."
        echo "    NB: ja sauci šo caur konveijeru, \$? rāda konveijera pēdējo komandu, ne šo kodu."
    fi
    return "$rc"
}
trap _check_exit_banner EXIT

# LV diakritika skriptu izvadē nogāž uz cp1252 Windows konsoles (UnicodeEncodeError
# jau check_output.py printēšanā); piespied UTF-8 stdio visiem soļiem zemāk.
# WSL→Windows interop pārsūta TIKAI WSLENV uzskaitītos mainīgos, tāpēc bez 2. rindas
# export nesasniedz .venv/Scripts/python.exe (mērīts 2026-08-21: cp1252 → utf-8).
export PYTHONIOENCODING=utf-8
export WSLENV="${WSLENV:+${WSLENV}:}PYTHONIOENCODING"

# Resolve python: prefer local .venv, walk up parent dirs to support
# git-worktree workflows (refactor-plan-2026-04-29.md F1+ runs check.sh
# from .worktrees/<branch>/ where .venv lives in the master worktree).
# Falls back to POSIX layout, then bare PATH python.
PY=""
dir="$(pwd)"
while [ -n "$dir" ]; do
    if [ -x "$dir/.venv/Scripts/python.exe" ]; then
        PY="$dir/.venv/Scripts/python.exe"; break
    elif [ -x "$dir/.venv/bin/python" ]; then
        PY="$dir/.venv/bin/python"; break
    fi
    parent="$(dirname "$dir")"
    [ "$parent" = "$dir" ] && break
    dir="$parent"
done
[ -z "$PY" ] && PY="python"

# Skatās PIRMS testiem, lai lēmumu nemaina fails, ko kāds solis izveido pa ceļam.
HAVE_DB=1
[ -f data/atmina.db ] || HAVE_DB=0

echo "==> ruff check"
"$PY" -m ruff check src scripts tests

# Default excludes `slow` — the only two such tests fetch live KNAB pages, so
# without this a third-party site being down fails OUR publish gate (and costs
# ~64s of ~260s every run). CI already does this right. Full run:
# CHECK_PYTEST_MARKERS="" bash scripts/check.sh  (see weekly-routine.md)
# Testi iet divās daļās reizē (2026-12-22): pārlūka testi secīgi vienā procesā,
# pārējie ar 2 xdist darbiniekiem — 7–8 min, secīgi 20–25. Kopā 3 procesi, jo
# katrs tur ~1–2 GB un vairāk beidzas ar «os error 1455». Dalījums, kopskaita
# pārbaude un CHECK_PYTEST_WORKERS (0 = viss secīgi): scripts/run_tests.py.
# Pamests pytest koks no pārtraukta skrējiena nogāž šo ar `EEE` / access
# violation (2026-11-11) — aptur to pirms sākuma. Sīkāk: kill_stale_pytest.sh.
echo "==> pamestie pytest procesi"
bash "$(dirname "$0")/kill_stale_pytest.sh" "$PY"

"$PY" scripts/run_tests.py

if [ "$HAVE_DB" -eq 0 ]; then
    echo ""
    echo "!!! NAV data/atmina.db — lapu ģenerēšana un check_output NETIEK PALAISTI."
    echo "!!! Svaigā klonā tas ir gaidīts. Pirms publicēšanas ar šo iznākumu NEPIETIEK."
    echo ""
    echo "==> ruff un testi izturēti; IZLAISTS: lapu ģenerēšana un check_output (nav data/atmina.db)"
    SKIPPED_NO_DB=1
    exit 3  # ne 0: «&& deploy» un fona darba paziņojums rindu virs šīs neredz
fi

# Narrow render smoke — confirms templates + DB read path + REAL output/ write
# stay wired. Defaults to the dashboard+blog domains (the most refactor-fragile
# shared-data paths); pytest's char-baseline fixture already full-renders every
# domain into tmp, so this only needs to exercise the live output dir.
# Override the scope with CHECK_RENDER_ONLY (comma list, or "all" for a full
# render). See src.render KNOWN_DOMAINS for valid names.
# `static` is in the default because it alone emits sitemap.xml: without it a
# new brief page lands in blog/ while the sitemap stays from the last static
# render, and check_output below fails "emitēta lapa nav sitemap" on every new
# brief day (2026-09-22). ~5 s.
# `politiki,bills` are in the default for the opposite direction (2026-11-23):
# `static` writes a sitemap <loc> for EVERY profile and bill in the DB, so on a
# day with a new politician or a new bill the narrow smoke left those pages
# unrendered and check_output failed "<loc> uz neesošu lapu" — a false alarm
# here (the routine renders them before deploy; deploy.sh preflight is the real
# gate and is unchanged). Measured: 48 s -> 95 s. Proven by removing one profile
# page: old scope 63 gaps, new scope clean.
SMOKE_DEFAULT="dashboard,blog,static,politiki,bills"
echo "==> generate_public_site smoke (only=${CHECK_RENDER_ONLY:-$SMOKE_DEFAULT})"
"$PY" - "${CHECK_RENDER_ONLY:-$SMOKE_DEFAULT}" <<'PYSMOKE'
import sys
from src.render import generate_public_site
spec = sys.argv[1]
only = None if spec in ("all", "full", "*") else {d for d in spec.split(",") if d}
generate_public_site(only=only)
PYSMOKE

# Validate what the render just WROTE. Until 2026-08-01 nothing did: check.sh
# rendered the tree and never read a byte back, so broken refs shipped silently
# and --no-delete meant they stayed on the server forever. First run found 63.
echo "==> check_output (built tree references + sitemap)"
"$PY" scripts/check_output.py

echo "==> all checks passed"
