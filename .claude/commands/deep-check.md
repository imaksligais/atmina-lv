---
name: deep-check
description: Deep contradiction hunt for a set of politicians — parallel @contradiction-hunter fan-out at 0.80, filtered through @devils-advocate. Stores survivors unpublished (confirmed=0) for operator review. Encodes the cherry-pick + false-positive guardrails.
argument-hint: "<politician names | 'recent' | topic scope>"
---

# Deep check — pretrunu padziļināta pārbaude

> **Pass/fail kritēriji pretrunām — [`wiki/operations/quality-bars.md`](../../wiki/operations/quality-bars.md). Izlasi PIRMS glabāšanas/publicēšanas, ne pēc.**

Run a high-recall, high-precision contradiction pass over the requested scope (`$ARGUMENTS`; default = politicians with claims in the last ~7 days).

## Why this shape

Embeddings cluster by **topic**, not by contradiction — so similarity threshold tuning has limits: **0.70 has no practical advantage over 0.80** (izmērīts 2026-05 deep-check pilotā). The signal comes from **fan-out + adversarial filtering**, not a lower threshold. Expect a low yield: roughly **1 publishable contradiction per ~2700 raw pairs**. Don't manufacture findings to hit a count.

**Measured 2026-07-25 — the threshold is inert, and the fan-out is what works.** Full pairwise matrices: 99.0–99.4 % of a politician's pairs clear 0.80 (Braže 99.4, Rinkēvičs 99.0, Kulbergs 99.1; corpus minimum 0.758). The cross-politician baseline is identical — two unrelated politicians' claims average 0.853 against each other, versus 0.845–0.857 within one politician. An absolute cosine cutoff therefore separates nothing at any value; raising it to ≥0.92 surfaces same-day restatements, not reversals. Keep 0.80 in the hunter call if you like, but **read it as a formality, not a filter**, and never let a report present "candidates at threshold 0.80" as if the number did work. The useful part is the relative kNN ranking within the politician's own claims plus chronological reading per topic. See `.claude/agents/contradiction-hunter.md` § threshold.

## Procedure

1. **Scope** — resolve `$ARGUMENTS` to a politician set. For each, pull the full claim history (`search_similar_claims`, `claim_type_filter=['position']`) — **for rhetoric-vs-rhetoric only**.
   - **Jev īsais saraksts pirmais (kopš 2026-09-18; zelta tests — CHANGELOG 2026-09-18 (2)).** Katram politiķim palaid `.venv/Scripts/python.exe scripts/jev_contradiction_shortlist.py <id>` (θ noklusēti 0,3 no `src/contradiction_candidates.py::DEFAULT_THRESHOLD`) un iedod hunter sub-aģentam izdruku. Pāri ar p ≥ θ dilstoši ir LASĪŠANAS SECĪBA ar izmērītu pilnīgumu (apstiprinātie zelta pāri kandidātos 16/18 pie θ=0,3; kandidātu paliek 6,7 % — pilots 21 zelta + 1 000 nejauši pāri), ne verdikts — hunter joprojām lasa abus claim ID, `@devils-advocate` joprojām uzbrūk, `confirmed=0` paliek. Divas robežas, ko saraksts NEsedz: (1) pāri ārpus top-k kaimiņiem (k=40 → 21/23 zelta; #4 un #37 ārpus) un divi zināmie zelta pāri zem sliekšņa (#17 — 0,28, #36 — nosacījums ir tikai pretrunas kopsavilkumā, ne pozīcijās) — korpusam līdz dažiem simtiem pozīciju hunter joprojām izlasa hronoloģiju pa tēmām (kā līdz šim); (2) retorika-pret-balsojumu — Jev to neredz, strukturālais SQL (T9) paliek vienīgais ceļš. Skripta denominatoru rinda (pozīcijas / bez datuma izlaistas / kandidātu pāri / virs θ / nepieejami / cena) iet ziņojumā. Cena ≈ 5 centi uz ~2 000 pāriem (lielākiem korpusiem 10–20 centi); atbildes kešojas `data/jev_cache.db`.
   - **Rhetoric-vs-action is STRUCTURAL, not embedding-based.** Do NOT treat an empty kNN result as "no vote mismatches" — an empty result is evidence of nothing here. The vote side comes from `@contradiction-hunter`'s structured SQL pass (keyword-matched `saeima_votes` + `saeima_individual_votes` joins + mandatory faction check); make sure each hunter sub-agent actually runs that pass, it is the only path to rhetoric-vs-`saeima_vote` candidates.
     - `saeima_vote` rows have no vectors (not embedded since 2026-08-21, old ones removed 2026-12-10), so kNN never returns a vote. Even with vectors it would not help: embeddings cluster by topic and cannot separate "atbalstu reformu" from "balsoja PRET reformu" (T9).
   - **`stale-pol`** scope — active politicians with ≥5 position claims whose contradiction check has never found anything OR is >60 days stale: `from src.coverage import stale_pol_politicians; stale_pol_politicians()` (ņem db_path STRING vai None → noklusētā DB; NEpadod sqlite3.Connection). Proxy for "last checked" = `MAX(contradictions.detected_at)` per politician (NULL = never found one), so it **overcounts** politicians checked-but-clean (yield is ~1/2700, so most never store a contradiction). This is the periodic coverage-hygiene target, parallel to the `recent` daily scope. It is **broad** (~79 as of 2026-06-08) — run in waves of 4-5 (highest position-claim count first), never all at once.
   - **Closed and waiting pairs:** read `docs/audits/pretrunu-pari.md` first and give each hunter the lines about their politicians. A closed pair reopens only on a new fact; a pair settled in this run moves to «Slēgti» there, never into the handoff.

2. **Fan out `@contradiction-hunter`** — run it as **~4 parallel sub-agents** across the politician set (clean contexts, wide coverage). Each returns structured contradiction *candidates* at threshold **0.80**. The Hunter is prone to **cherry-picking** historic reversals out of context — treat its output as candidates, never as verified.

   **Before dispatch, prepare the vote shortlist** for every deputy: `.venv/Scripts/python.exe scripts/vote_candidates.py <pid> --claims <pozīciju id> --top 40` — reading order for rhetoric-vs-vote (`contradiction-hunter.md` Step 1). Run it yourself, one at a time; hunters must not run it in parallel. Give each hunter its group name and a `.scratch/hunt-<darbs>-<datums>/` folder for `rejected-<grupa>.json`.

   **Model pin — pass it explicitly.** The `model: opus` frontmatter pin does **not** reach a plain `agentType: 'general-purpose'` call, and sub-agents must never inherit a Mythos-tier session model (CLAUDE.md § Standing Decisions, 2026-07-21). Dispatching via `Workflow`/`agent()` → pass `model: 'opus'` and `effort: 'medium'` on every call (the three `.claude/workflows/*.js` files already do); dispatching a named project agent via `Agent` → the frontmatter pin covers you.
3. **Filter through `@devils-advocate`** — every candidate goes to `@devils-advocate`, which attacks it to strip false positives: procedural/whip context, journalist paraphrase mistaken for a stance, and combinable (non-contradictory) positions. A coalition-discipline vote (>80 % of the faction voted the same way) is not stripped: its severity is capped at `minor_shift` with the faction vote in `[Konteksts: …]`, unless the politician openly opposed their party on this issue; reject it only when the speaker has no words of their own on the same issue (`wiki/operations/quality-bars.md` § Pretruna). Only survivors proceed.
   **Faktu pārbaude pirms glabāšanas:** `.venv/Scripts/python.exe scripts/check_contradiction.py --draft <fails>` katram kandidātam; `KĻŪDA` aptur, faktu lapu lasa `@devils-advocate` (`quality-bars.md` § Pretruna).
4. **Store survivors** — `src.tools.store_contradiction(..., reviewed=True, headline=…)` (severity ∈ `direct_contradiction` / `reversal` / `minor_shift`; `speaker_scope` defaults `first_party`). **Defaults to `confirmed=0` — UNPUBLISHED.** The operator manually `UPDATE confirmed=1` per contradiction to publish; do not auto-confirm.
5. **Trace** — also at zero findings: `src.routine.log_hunt_trace(claim_ids=…, politician_ids=…, found=…, day='deep-check-YYYY-MM-DD', rejected_dir=…, groups=[…])`. Without `day=` it would mark the daily routine's step 3 as done. Put a pid in `politician_ids` only if the hunter's report has its vote numbers.

## Guardrails

- LV-style on every stored summary (no anglicisms; check grammar — `feedback_check_grammar_stylistics`).
- Attribution: if a synthesis later names "X un Y kritizē Z", each named politician needs ≥1 backing claim about Z — bucket co-occurrence is NOT proof (`feedback_synthesis_attribution`).
- Render the contradictions domain narrowly when publishing: `python -m src.render --only=pretrunas` then `deploy.sh --no-delete` (full-tree Cloudflare deploy; the flag is a no-op).
