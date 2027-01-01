---
name: saeima-ingest
description: Guarded Saeima session ingest via @saeima-tracker with a hard completeness gate, plus an `audit <range>` mode that diffs agenda↔DB by (vote_date, vote_time) across past sessions. Encodes the full vote-URL pattern union, 0-votes-STOP, and atomic-summary guardrails.
argument-hint: "<session date> | audit <from-date> <to-date>"
---

# Saeima ingest — sesijas ielāde ar pilnīguma vārtiem

Resolve `$ARGUMENTS`: a single date → **ingest mode**; `audit <from> <to>` → **audit mode**.

## Why this shape

Saeima is the only structural claims source — rhetoric-vs-action contradictions depend on it — and its failure mode is silent: 70 votes were lost on 2026-06-04, 25 on 2026-08-20, and 1943 stances were generic because summaries were skipped (2026-05-16). `scripts/ingest_saeima_session.py` now turns each of those into a STOP. This skill dispatches the agent and repeats the gates independently.

## Procedure — ingest mode

1. **Dispatch `@saeima-tracker`** for the session date. The procedure is canonical in `.claude/agents/saeima-tracker.md` — do not paraphrase it in the brief. The live pages are empty the next day, so capture (`fetch`) must run on the sitting day even if the summaries come later.
2. **Completeness gate** — run it yourself after the agent returns; ANY failure = the session is NOT ingested, regardless of what the agent reported:
   - a. **Folder against DB:** `.venv/Scripts/python.exe scripts/ingest_saeima_session.py store --dir .scratch/saeima-YYYY-MM-DD` (without `--apply` it writes nothing). Expect «STOP: 0», exit code 0 and one gate line per date (exit 1 with «STOP: 0» = only «Jālabo ar roku» lines; settle or name each), with denominators: votes in DB / in folder, claims = cast ballots, bill and stage links, `bill_votes_missing_summary()`, `petition_votes_polarity()`, `votes_summary_readability()`. If the line is missing, some votes are not stored yet. The line «likumprojektu lapas N, lēmumi tajās M» covers what was decided without a vote, submitters and bill descriptions; N must include every bill on the agenda. Read «Piezīmes» too: they name every place where the DB differs from titania.
   - a2. **Returned laws have their number:** `SELECT id FROM saeima_votes WHERE vote_date = :SESSION_DATE AND motif LIKE '%otrreizēj%caurlūkošan%' AND document_nr IS NULL` — STOP on any row. The gates above cannot see a vote without `document_nr`; fix `document_nr`/`document_url` with a paired rollback, then `append_bill_stage(…, "otrreizēja caurlūkošana", …)` (precedent: votes 7, 183).
   - b. **Summaries make sense:** the gates see only form. Read three summaries in a row (rule: agent 3.B item 5, plus grammar); if one is unclear without the law text, return it to the agent.
   - c. **Whole-table ballot check:** `.venv/Scripts/python.exe scripts/audit_integrity.py --only 14`; print `checked=` / `flagged=`, STOP on any `flagged` other than 0 (below 1.0 = partial write, re-run `store --apply`; 2.0 = double load). A flag from an earlier date is still a STOP — name it.
   - d. **Balsojumu tēmas:** `.venv/Scripts/python.exe scripts/vote_topics.py status`; ieraksti atskaitē `pending` skaitu un katru `pending` dokumentu izšķir pret avotu ar `scripts/vote_topics.py decide <atslēga> <tēma>` (balsojumu tēmu tas nemaina — to dara partija). Pēc `decide` palaid `store --apply` vēlreiz: likumprojekta lapa savu tēmu saņem tikai no izlemta lēmuma. `pending` nav ielādes kļūme.
3. **Next day:** `fetch` for the same date and folder, then `store` again — the archived agenda can hold votes the live page did not show (agent Step 5.bis) — and `scripts/fix_parentid_vote_urls.py --write` for the temporary links (commit the two SQL files it writes, then apply the `fix` one; the script never changes the DB and does not cover `contradiction_sources.url` — check that `SELECT COUNT(*) FROM contradiction_sources WHERE url LIKE '%parentID=%'` is 0). Then the independent check: the parity audit below for the date, expected «trūkst 0» — it takes its sittings from the manifest, not from `fetch`.
4. **Report** the gate lines, the `pending` topics and everything under «Jālabo ar roku», then stop. Render + deploy stay with the operator (`--only` narrow render per `wiki/operations/commands.md`).

## Procedure — audit mode

For each calendar session in `<from>..<to>`: fetch the agenda, extract the vote-URL union with `scripts/p3_backfill_year_urllib.py::_extract_vote_urls_from_agenda(agenda_html, base=base_url(<the sitting's convocation>))` (all Step 2.B patterns; do not re-implement them; `src/saeima/convocation.py::base_url` defaults to the CURRENT convocation, so a 14th-Saeima agenda needs `base_url(14)`, as `scripts/audit_saeima_agenda_parity.py` does), fetch each vote's `(vote_date, vote_time)` header, and diff against `saeima_votes` **by `(vote_date, vote_time)` — never by URL** (re-archived UNIDs make URL comparison lie). Output one row per session: agenda votes / DB votes / missing list. The operator picks which sessions to re-ingest (ingest mode per session). Run it in date-range waves, not all four years at once.

`scripts/audit_saeima_agenda_parity.py --year YYYY --dates YYYY-MM-DD --tech` does this for archived and live sittings and needs a fresh manifest: capture the calendar (`DK?ReadForm&calendar=1`), then `.venv/Scripts/python.exe scripts/_p3_extract_sessions_2026-05-26.py --snapshot .playwright-mcp/<calendar snapshot>.yml`; without `--snapshot` it takes the newest `page-*.yml`, which may be another page. Check its `Turpinājumi: piesaistīti N, neparsēti M` line. A continued sitting (`A / B`) keeps the base sitting's UUID; the manifest records the later date in `continued_on`. Exit 2 = the audit could not run, never a pass. Exit 1 may also mean `parentID=` links older than 7 days: run `scripts/fix_parentid_vote_urls.py --write`, commit its two SQL files and apply the `fix` one.

## Guardrails

- **0 votes at a session that had agenda items = STOP + report** — a scraping-pattern error, never an empty day (T8).
- Unmatched deputy or unknown institutional submitter = STOP; the operator decides (`/seed-entity`, `name_forms`, `KNOWN_INSTITUTIONAL_SUBMITTERS` in `src/saeima/bills.py`). Never add either automatically.
- `saeima_votes.bill_id` / `saeima_bills.current_stage` change only via `append_bill_stage()` (inv #12).
- Re-running `store --apply` is safe: it adds what is missing and never changes stored values. A corrected summary needs a paired summary + stance script.
- Audit mode is read-only.
