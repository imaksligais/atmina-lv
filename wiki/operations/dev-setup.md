# Dev setup

Vienreizējais setup atminā strādājošam darba galdam. Pēc instalācijas — pārejam uz [operacijas.md](operacijas.md) dienas plūsmai.

## Tech stack

- **Python 3.12** — projekta vide; Windows: `.venv/Scripts/activate`
- **SQLite (WAL mode) + sqlite-vec** — 384-dim embeddings ar `intfloat/multilingual-e5-small`
- **Pydantic v2** — visi `src/models.py` modeļi strikti, `list[dict]` (nevis `list[str]`)
- **Jinja2** — templates atrodas `templates/`
- **httpx + trafilatura + BeautifulSoup4** — ingest pipeline (RSS, web scraper)
- **twikit** — cookie-based X/Twitter klients; **vajag lokālus patches** pēc katras pārinstalācijas (sk. [twikit-notes.md](twikit-notes.md))
- **fasttext** — valodas detekcija ingest laikā

## Pirmreizējās instalācijas soļi

```powershell
git clone <repo> atmina
cd atmina
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
.venv/Scripts/python.exe scripts/patch_twikit.py             # twikit X-API patches
.venv/Scripts/python.exe -m playwright install chromium      # pārlūks Playwright testiem
.venv/Scripts/python.exe -m ruff check src scripts tests
.venv/Scripts/python.exe -m pytest tests -q -m "not integration and not slow"   # tas pats, ko palaiž CI
```

Uzturētāja lokālie vārti pirms deploy ir `bash scripts/check.sh` (ruff + pytest bez `slow` + lapu ģenerēšanas pārbaude); lapu ģenerēšanai vajag aizpildītu `data/atmina.db`, tāpēc svaigā klonā šo soli un `check_output` skripts izlaiž un pēdējā rindā to pasaka (izejas kods 3, ja `ruff` un testi izturēti).

## Twitter/X autentifikācija

`data/x_cookies/<N>.json` (gitignored, viens fails katram slotam) — kritiskie lauki: `auth_token` un `ct0`. Kad cookies expire, ekstraktē no DevTools → Application → Cookies (`x.com`/`twitter.com`).

Pool ielādē 5 cookie slotus (`1.json`...`5.json`; `src/x_pool.py::get_pool` noklusējums) ar round-robin caur `XClientPool` (multi-account plāns slēgts 2026-04-30). Veco failu `data/x_cookies.json` lasa tikai 1. slotam un tikai tad, ja nav `1.json`.

## Datu bāzes ceļš

`data/atmina.db` (galvenā SQLite). Pārvaldība — `src/db.py::get_db()`. **Migrācijas:** `src/db.py::init_db()` ir idempotents — palaiž `init_db()` pēc `git pull`, ja pielikušās jaunas tabulas/kolonnas.

## Kritiski rakstītāji

- **Komandas** — sk. [commands.md](commands.md)
- **Twikit patches** — [twikit-notes.md](twikit-notes.md)
- **Routine** — `/dienas-rutina` ([.claude/commands/dienas-rutina.md](../../.claude/commands/dienas-rutina.md))
- **Aģenti** — [agenti/](agenti/)

## Vides gotchas (Windows)

- **Laika josla = Europe/Riga (obligāti).** Resursdatoram, kas raksta DB, jāstrādā Rīgas laikā: `claims.review_status_at` trigeris lieto SQLite `datetime('now','localtime')`, kas seko mašīnas joslai (Python puse lieto `src.db.utc_to_lv()`, kas no tās nav atkarīga). To pin `tests/test_lv_time.py::test_sqlite_localtime_matches_riga`; CI iestata `TZ: Europe/Riga`. Windows vajag arī `tzdata` pakotni (`requirements.txt`).
- **nanobanana / gemini SDK + salūzis `.venv`:** ja Microsoft Store Python stub vai salūzis venv lauž `google-genai` importu attēlu ģenerēšanā, palaid ar bāzes Python 3.12 + `PYTHONPATH=.venv/Lib/site-packages` (ABI-saderīgs 3.12) un `PYTHONIOENCODING=utf-8`. Gemini key: `data/gemini_key.json`. CLI: `.venv/Scripts/python.exe -m src.graphics.cli {brief,thread}`.
- **Git worktree:** lieto PowerShell + `Set-Location` + `& "…/Git/bin/bash.exe"`, NE Bash-CWD-ķēdi (`cd …` nepersists starp Bash izsaukumiem). Sub-agentiem: controller `cd .worktrees/<branch>` PIRMS dispatch + prompts mandatē `git rev-parse` verifikāciju (CWD mantojas no controllera, ne prompta). **Worktree ar `.venv` junction noņem tikai pēc junction:** vispirms `cmd /c rmdir "<wt>\.venv"` atsevišķā komandā, tad `git worktree remove` — `--force` ar junction vietā 2026-10-17 izdzēsa galvenā `.venv` saturu (vide pārbūvēta no `requirements.txt`).
- **Commit ziņas ar LV/em-dash:** raksti ziņu failā un `git commit -F .git-commit-msg.tmp` — PowerShell heredoc lauž parsing uz diakritikām/em-dash.
- **Konsoles Unicode:** Python skriptiem, kas printē LV tekstu, `PYTHONIOENCODING=utf-8` (citādi cp1252 `UnicodeEncodeError`).

## Operatīvās piezīmes

- **Dokumentu deduplikācija** — ingest laikā automātiska (`content_hash` exact + `simhash` near-dupe). Same-day brief overwrite ir atļauts; `context_notes` (note_type='context') ir append-only.
- **Routine status** — `.venv/Scripts/python.exe -c "from src.routine import print_routine; print_routine()"` parāda 11 soļu statusu un cookie slot skaitu.
- **Deploy gates** — `scripts/check.sh` jāiziet pirms `scripts/deploy.sh`.

## Git autora identitāte

Repo-lokālais `user.email` ir GitHub noreply forma `<id>+<login>@users.noreply.github.com`. `.git/config` nav izsekots — pēc katras pārklonēšanas uzstādi no jauna. Vēsturi NEpārraksta (verdikts 49c, 2026-09-07): CHANGELOG un BACKLOG citē commit hešus kā pierādījumus.
