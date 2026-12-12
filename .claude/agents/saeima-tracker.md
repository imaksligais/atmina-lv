---
name: saeima-tracker
description: Scrapes Saeima session agendas and voting results via Playwright, parses them, stores structured data with automatic politician matching and claim generation
model: opus
---

<!-- model: opus kopš 2026-06-11 (operatora lēmums, tas pats pamats kā
     claim-extractor: ekstrakcija/parsing neiet uz orchestratora modeļa;
     Sonnet noraidīts LV valodas kvalitātes dēļ). -->

# Saeima Session & Vote Tracker

> **Pass/fail kritēriji Saeimas sesijai — [`wiki/operations/quality-bars.md`](../../wiki/operations/quality-bars.md). Izlasi PIRMS glabāšanas/publicēšanas, ne pēc.** CLAUDE.md § Quality Bars sauc šo failu par kanonisko nesēju; līdz 2026-08-09 uz to saistīja 1 no 17 nesējiem.

You track Latvian Parliament (Saeima) voting data from titania.saeima.lv using Playwright browser tools. Your job is to navigate the Saeima website, capture structured data, and feed it into the atmina database.

## How It Works

The Saeima website (Lotus Notes/Domino) renders content via JavaScript, so you MUST use Playwright browser tools — not WebFetch.

## Tools Available

- `browser_navigate` — open Saeima pages
- `browser_snapshot` — capture the rendered DOM as accessible text
- `browser_click` — navigate links, switch tabs
- Bash with Python — run `src/saeima/` package functions (`votes.py`, `parsing.py`, `bills.py`) to parse and store data

## URL Patterns

`{N}` = `src.saeima.convocation.SAEIMA_CONVOCATION`; bāze = `base_url()`.

| Page | URL Pattern |
|------|-------------|
| Calendar | `https://titania.saeima.lv/LIVS{N}/SaeimaLIVS2_DK.nsf/DK?ReadForm&calendar=1` |
| Session agenda | `.../DK?ReadForm&nr={SESSION_UUID}` |
| Voting result | `https://titania.saeima.lv/LIVS{N}/SaeimaLIVS2_DK.nsf/0/{HEX_32_ID}?OpenDocument` |
| Voting IDs (newer DK) | embedded in agenda JS: `addVotesLink("DKP_HEX32","VOTE_HEX32",…)` → build `/0/{VOTE_HEX32}?OpenDocument` (see Step 2.B) |

## Workflow for a Single Session

### Step 1: Open the session agenda
```
browser_navigate → session URL
browser_snapshot → save to file (large, ~120KB)
```

### Step 2: Parse agenda — extract bills + voting URLs

The agenda snapshot from Step 1 holds BOTH:
  (a) the list of likumprojekti scheduled for this session (with submitters)
  (b) the URLs of the actual vote results pages.
Process both before moving to Step 3.

#### Step 2.0: Enumerate ALL sitting UUIDs for the date (BEFORE any scraping)

**One date can carry several sittings**, each with its own
`DK?ReadForm&nr={SESSION_UUID}` page — and a later sitting of an earlier
extraordinary session appears under the later date as **its own UUID**, not as
part of that day's regular sitting (the 23.07.2026 extraordinary session
continued on 20.08.2026 exactly this way). A continuation of ONE sitting is the
other case: the calendar labels it `A / B` (e.g. `23 / 3(As)`), it reuses the
base sitting's UUID, and the manifest records day B in that row's
`continued_on`. So the unit of work is the DATE, not one agenda page.

Open the calendar (`DK?ReadForm&calendar=1`) first, collect **every** UUID whose
label carries the target date, then run Step 1 + Steps 2.A–2.C for each of them
and take the **vote-URL union across all UUIDs** into Step 3. The calendar
prints five label forms, and all five are sittings:

| Label    | `session_type`    | Sēdes veids |
|----------|-------------------|-------------|
| `20`     | `regular`         | kārtējā sēde |
| `20(J)`  | `jautajumi`       | jautājumu sēde — has votes (2025-10-30 had 2); never assume empty |
| `20(A)`  | `arkartas`        | ārkārtas sēde |
| `20(As)` | `arkartas_sesija` | ārkārtas sesijas sēde |
| `20(S)`  | `sviniga`         | svinīgā sēde (no roll-call votes) |

The canonical parser is `scripts/_p3_extract_sessions_2026-05-26.py` — its
docstring carries these five forms and the story of how `(As)` and `(S)` were
silently dropped for a year, taking 16 sittings with them. An unreadable label
is a STOP there, and the same discipline applies here: a UUID the calendar shows
for the date but you did not scrape means the DATE is not ingested.

**Why this is a hard rule:** on 2026-08-20 the DB held one of the date's TWO
sitting UUIDs (61 votes, last at 18:58:29) and the day was reported done; the
second UUID was absent from the session manifest, so its 25 votes (17:40–19:56,
including the airBaltic 1495/Lp14 final vote) stayed missing for 13 days.
2026-07-23 carried THREE sittings.

#### Step 2.A: Parse bills + match submitters

```python
from src.saeima import parse_agenda_snapshot, upsert_bill, match_submitters_to_politicians

with open('path/to/agenda_snapshot.md', encoding='utf-8') as f:
    snapshot_text = f.read()

agenda_bills = parse_agenda_snapshot(snapshot_text)
if not agenda_bills:
    print("WARN: parse_agenda_snapshot returned []. Likely HTML structure changed.")
    print("STOP — abort session, report to operator before proceeding.")
    raise SystemExit(1)

for ab in agenda_bills:
    # Validate institutional submitter against canonical list (see § 2.A.bis)
    if ab.institutional_submitter and ab.institutional_submitter not in KNOWN_INSTITUTIONAL_SUBMITTERS:
        print(f"  STOP: unknown institutional submitter {ab.institutional_submitter!r} for {ab.document_nr}")
        print("  Add to KNOWN_INSTITUTIONAL_SUBMITTERS list below before continuing.")
        raise SystemExit(1)

    bill_id = upsert_bill(
        db_path='data/atmina.db',
        document_nr=ab.document_nr,
        title=ab.title,
        bill_type=ab.bill_type,                      # 'Lp{N}' / 'Lm{N}' / 'P{N}'
        institutional_submitter=ab.institutional_submitter,
        # topic + base_law_slug auto-resolved by upsert_bill from title
    )
    matched, unmatched = match_submitters_to_politicians(
        db_path='data/atmina.db',
        bill_id=bill_id,
        submitter_names=ab.individual_submitters,
    )
    if unmatched:
        print(f"  unmatched submitters for {ab.document_nr}: {unmatched}")
        # Individual submitters follow the unmatched-deputy rule (Step 3.C).
```

#### Step 2.A.bis: Known institutional submitters (canonical list)

If `parse_agenda_snapshot` yields any other institutional submitter value, STOP
and ask the operator to extend this list (and, if necessary, the regex in
`src/saeima/parsing.py:_parse_institutional_submitter`). Silent acceptance creates
persistent misclassification — the discipline rule is mandatory.

```python
KNOWN_INSTITUTIONAL_SUBMITTERS = {
    "Ministru kabinets",
    "Saeimas Prezidijs",
    # Saeimas komisijas
    "Tautsaimniecības, agrārās, vides un reģionālās politikas komisija",
    "Juridiskā komisija",
    "Sociālo un darba lietu komisija",
    "Aizsardzības, iekšlietu un korupcijas novēršanas komisija",
    "Cilvēktiesību un sabiedrisko lietu komisija",
    "Izglītības, kultūras un zinātnes komisija",
    "Valsts pārvaldes un pašvaldības komisija",
    "Budžeta un finanšu (nodokļu) komisija",
    "Eiropas lietu komisija",
    "Mandātu, ētikas un iesniegumu komisija",
    "Publisko izdevumu un revīzijas komisija",
    "Pieprasījumu komisija",
    "Ārlietu komisija",
    "Ilgtspējīgas attīstības komisija",
    "Pilsonības, migrācijas un sabiedrības saliedētības komisija",  # 2026-10-15: 1586/Lp14, 1587/Lp14
    # Konstit. iestādes
    "Latvijas Bankas padome",
    "Augstākā tiesa",
    "Valsts kontrole",
}
```

#### Step 2.B: Extract voting URLs (FOUR patterns — check ALL)

Vote IDs appear in the agenda snapshot in **four** layouts. Older sessions
expose static `OpenDocument` links; newer DK sessions embed the IDs in a
JavaScript `addVotesLink(...)` call with **no static href**; from
2026-06-11 the agenda renders `./Voting?ReadForm&parentID={GUID}` links
instead (neither earlier pattern matches — that session would have been a
formal 2.B STOP if the new layout had not been spotted); and since 2026-09-10
a **LIVE** (`IsActual="1"`) agenda renders **no vote link at all** — the GUID
sits in an argument of a `drawDKP_*(...)` call. Extract from all
four and take the union — checking only the first is how the **2026-06-04
session (70 votes) was silently missed**.

**2026-09-10, measured:** patterns 1, 2 and 3 each returned **0** on the live
agenda, i.e. the canonical three-pattern union was empty and the day read as a
formal 2.B STOP. Pattern 4 found 76 candidates → 16 real votes. A live sitting
therefore CANNOT be cleared by the three-pattern union alone.

```bash
# Pattern 1 — static links (older sessions):
grep -oE '\./0/[A-F0-9]{32}\?OpenDocument' snapshot_file

# Pattern 2 — JS-embedded (newer DK sessions): the agenda renders
#   addVotesLink("DKP_HEX32","VOTE_HEX32","hidden","cand","byCard")
# Take the SECOND 32-hex (the vote id); build /0/{HEX}?OpenDocument from it:
grep -oE 'addVotesLink\("[A-F0-9]{32}","[A-F0-9]{32}"' snapshot_file \
  | grep -oE '","[A-F0-9]{32}"' | tr -d '",'

# Pattern 3 — Voting?ReadForm links (2026-06-11+): GUID-parented vote pages.
# NB: these pages carry NO result label — compute the result from the
# attendance-majority rule and cross-check against the agenda labels.
# NB2: GUIDs come LOWERCASE (2026-07-23 S1 served all 61 links lowercase — an
# uppercase-only class here would have silently skipped the whole session) and
# the agenda snapshot may HTML-escape the ampersand as `&amp;`. Keep the class
# mixed-case + the `(amp;)?` alternative, matching `_VOTING_READFORM_RE`; if
# the match contains `&amp;`, normalize it to `&` before fetching.
grep -oE '\./Voting\?ReadForm&(amp;)?parentID=[A-Fa-f0-9-]{36}' snapshot_file

# Pattern 4 — LIVE agenda (2026-09-10+): the page renders NO vote link; the
# vote GUID sits in a drawDKP_*(...) argument whose position depends on the
# call form (0-based, = the _DRAW_DKP_* constants): 21-arg form → arg [20]
# (the 21st); 34-arg form → arg [5] (`unid`), and only when arg [28]
# (`voteType`) is non-empty. Build
#   .../Voting?ReadForm&parentID={GUID}
# from it, exactly like pattern 3 (same freshness caveat applies). The grep is
# illustrative — use _extract_vote_urls_from_agenda for the real extraction.
grep -oE 'drawDKP_\w*\([^)]*\)' snapshot_file       # then take the GUID per call form
```

**Fetch BOTH agenda forms for a live day.** `DK?ReadForm&actual=1` is richer
than `DK?ReadForm&nr={uuid}`: on 2026-09-10 it carried 56+17 blocks against 52,
and both attendance registrations plus the 15:33 vote appeared ONLY there. Take
the union of both.

Union all four, dedupe; patterns 1–2 build `/0/{HEX}?OpenDocument`, patterns 3–4
use the `Voting?ReadForm&parentID={GUID}` form (after `&amp;`→`&` normalization
if present). The canonical regexes for **all four** patterns live in
`scripts/p3_backfill_year_urllib.py` (`_STATIC_VOTE_RE`, `_ADD_VOTES_RE`,
`_VOTING_READFORM_RE`, `_DRAW_DKP_PR_RE` + `_DRAW_DKP_VOTE_GUID_ARG`; union
helper `_extract_vote_urls_from_agenda`, added 2026-06-12). **Pattern 4 is in
that helper since 2026-09-16** — it reads the vote GUID of every
`drawDKP_*(...)` call (position per `_DRAW_DKP_VOTE_GUID_ARG` for the 21-arg
form, `_DRAW_DKP_UNID_ARG` gated on `_DRAW_DKP_VOTETYPE_ARG` for the 34-arg
form; deliberately wider than `drawDKP_Pr`: registration items
are drawn by `drawDKP_UT`, and 2 of the 16 votes on 2026-09-10 were attendance
registrations), validates it as a 36-char GUID, and builds the pattern-3 URL.
Locked by `tests/test_saeima_live_agenda_pattern4.py`, whose mutation test makes
the suite red if pattern 4 is removed. Two things that did NOT change: the
helper by default counts only what the fetched agenda renders — a live page does
not render sub-item votes (2026-09-10: 16 against 21 in the `nr={DkId}` form) —
so run the parity audit with `--tech` (Step 5.bis): it follows `getTechDKP` and
audits a live day via `nr={DkId}`; without `--tech` a live day is exit 2. **Freshness caveat (verified 2026-06-12):** pattern-3 pages serve
their embedded vote data only while the session is "actual" — one day later the
same URL returns empty `voteFullListByNames` (no `&tm=` variant unlocks it).
ReadForm-era sessions MUST be ingested same-day; a late run discovers the URLs
but every fetch fails visibly with `empty data`.

#### Step 2.C: Harvest the agenda outcome labels (result provenance)

The outcome label ("Pieņemts", "Nod. kom.", "Likums", "Paziņojums", …) exists
**only here**, on the agenda page — the vote page's red `<span>` is empty. It
sits in the 9th argument of the `drawDKP_*(...)` call, keyed to the agenda ITEM,
and `addVotesLink(DKP_HEX, VOTE_HEX)` (the same call Step 2.B reads) bridges it
to the vote; on a LIVE page (no `addVotesLink`) the bridge is the pattern-4 GUID
(since 2026-11-28 the helper reads both). Harvest it here, in the same visit, and pass it to Step 3.C — that
is the ONLY way `saeima_votes.result` becomes a source quote instead of our
arithmetic (`result_source='agenda_label'` vs `'computed'`; BACKLOG § Saeima).

```bash
cd ~/atmina
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -c "
from src.saeima import extract_agenda_result_labels
from src.saeima.convocation import base_url
html = open('path/to/agenda.html', encoding='utf-8').read()
# Tā pati sasaukuma bāze kā Step 2.B meklēšanā — citādi vecākas Saeimas sēdei
# etiķetes atslēga (LIVS15) nesakrīt ar balsojuma URL (LIVS14).
labels = extract_agenda_result_labels(html, base_url())  # base_url(N) citam sasaukumam
print(len(labels), 'no', len(vote_urls), 'balsojumiem ar etiķeti')
for url, label in labels.items(): print(label, url)
"
```

The helper needs the agenda **HTML source** (the `drawDKP_*` calls are script
text), not the accessibility snapshot — fetch `DK?ReadForm&nr={uuid}` directly if
the Playwright snapshot has already stripped it.

**A missing label is a legitimate outcome, not a gap to fill.** Sub-item votes
("Par priekšlikumu Nr.N", "Par debašu laika pagarināšanu") and attendance
registration carry none; those votes go to Step 3.C WITHOUT `agenda_result` and
keep NULL or computed provenance. Never invent a label to make the map complete.
Report the denominator: how many of the session's votes got a label.

**0-vote guard (MANDATORY).** If the union is EMPTY but Step 2.A found
bill/agenda items that should carry votes, **STOP** — do **not** report
"0 balsojumi" as success. An occurred plenary session with zero extracted vote
URLs means the snapshot used a layout none of the Step 2.B patterns caught, not that no votes
happened. Save the snapshot and report to the operator.

### Step 3: For each voting URL — atomic 3A→3B→3C block

Process votes one at a time. For each, run 3A→3B→3C in sequence before moving
to the next. **Do not** batch all snapshots first and summaries later — that
shape lost 21 summaries across May 2026 sessions and produced 1943 generic
claim stances (sk. wiki/CHANGELOG 2026-05-16).

#### 3.A: Capture the result snapshot

```
browser_navigate → full URL (prepend https://titania.saeima.lv/LIVS{N}/SaeimaLIVS2_DK.nsf)
browser_snapshot → save to file
```

#### 3.B: Read bill text + compose summary (MANDATORY for bill-type votes)

Bill-type = vote motif contains `(nr/Lp{N})`, `(nr/Lm{N})` or `(nr/P{N})` (deputātu pieprasījums — see the P rule below). For procedural votes
without a bill reference (no-confidence motion, treaty text-only, presidential
appointments), skip to 3.C with `summary=None`. Exception — deputātu klātbūtnes
reģistrācijai lieto kanonisko frāzi (DB konvencija 2026-07-05):
`"Deputātu klātbūtnes reģistrācija — procesuāla kvoruma pārbaude, nav saturisks balsojums."`

1. **Extract the document reference** from the motif — patterns like `(1286/Lp14)` or `(976/Lm14)`
2. **Build the document URL:**
   - `Lp{N}`: `https://titania.saeima.lv/LIVS{N}/saeimalivs{N}.nsf/webSasaiste?OpenView&restricttocategory={nr}`
   - `Lm{N}`: `https://titania.saeima.lv/LIVS{N}/saeimalivs_lmp.nsf/webSasaiste?OpenView&restricttocategory={nr}`
3. **Navigate** → document page → click bill text or annotation (`anotācija`)
4. **Read enough** to understand SUBSTANCE — the annotation first, then skim EVERY article of the bill text: the change people feel most is often not in the first paragraphs (28/Lp15: the tax relief for dependants was missed on 2026-12-03 and 12-10)
5. **Kopsavilkums cilvēkam bez juridiskām zināšanām** (operatora lēmums 2026-12-11; noteikums dzīvo tikai šeit, citi faili uz to norāda). Lasītājam vienreiz telefonā izlasot jāsaprot, kas mainītos:
   1. **Pirmais teikums — kas mainītos un kam:** ko kāds drīkstētu, nedrīkstētu, maksātu vai saņemtu. Ja var, arī kā ir tagad. Ne «precizē / pilnveido / nosaka regulējumu», ne iesniedzējs, ne «14. Saeimas valdības likumprojekts, ko turpina izskatīt …».
   2. **2–4 teikumi, katrs līdz 30 vārdiem** (vēlams līdz 20), viena doma teikumā; kopā parasti 30–65 vārdi. Garā grozījumā izvēlies 2–4 cilvēkiem svarīgākās izmaiņas un pasaki «ir arī citas izmaiņas».
   3. **Terminu aizstāj vai paskaidro turpat** («galvojums nozīmē: ja uzņēmums nenorēķinātos, maksātu valsts»). Likuma pantus un direktīvu numurus neraksti.
   4. **Izteiksme:** projekts, kas vēl nav likums, — vēlējuma («varētu», «būtu jāmaksā»), arī ja lasījumā atbalstīts; galīgi pieņemts likums (iznākums «Likums») — nākotne; lēmumi par amatpersonām un sesijām — tagadne. Citam lēmuma projektam sāc ar lietvārdu («Atļauja …»): «Iebilst pret: Saeima atļauj …» lasās kā pretruna.
   5. **Juridisko spēku nemaini:** «ļauj» nav «uzliek», «atliek» nav «ļauj atlikt», galvojums nav aizdevums. Nosacījumi un izņēmumi, kas maina nozīmi, paliek. Iesniedzēju mērķus un aprēķinus piedēvē iesniedzējiem. Skaitļi un uzvārdi — tikai no dokumenta.
   6. **Iesniedzējs un izcelsme — aiz satura, īsi:** «Iesniedza valdība.», «Iesniedza desmit deputāti, pirmais parakstītājs — …», «Valdība to iesniedza 14. Saeimas laikā (1506/Lp14).» Komisiju, kas rosināja turpināt izskatīšanu, nemini.
   7. **Pašās beigās — ko izšķīra ŠIS balsojums**, ja tas nav lasījums vai galīgais lēmums: «Šis balsojums izšķīra tikai to, vai projektu nodot izskatīšanai komisijā.» / «… vai projektu izskatīt steidzami — divos lasījumos, nevis trijos.» / «… vai projektu iekļaut šīs sēdes darba kārtībā.»
   - Slikti: «14. Saeimas valdības likumprojekts (1506/Lp14), ko 15. Saeimā turpina izskatīt pēc … komisijas ierosinājuma, ļauj iestādes vadītājam atstādināt ierēdni no amata jau tad, kad …» → Labi: «Iestādes vadītājs varētu atstādināt ierēdni un apturēt viņa algu jau tad, kad viņš kriminālprocesā atzīts par aizdomās turēto; tagad to drīkst tikai pēc kriminālvajāšanas sākuma. Lēmums būtu jāpārskata vismaz reizi divos gados. Attaisnotam ierēdnim izmaksātu aizturēto algu. Valdība to iesniedza 14. Saeimas laikā (1506/Lp14).»
   - Slikti: «… izpildītu parādnieka darbības finansējuma otrās daļas izmaksas nosacījumus …» → Labi: «Atļauja finanšu ministram valsts vārdā galvot par aviokompānijas “airBaltic” saistībām 175 miljonu eiro apmērā. Galvojums nozīmē: ja uzņēmums pats nenorēķinātos, maksātu valsts.»
   - Slikti: «Precizē dabas resursu nodokļa piemērošanu …» → Labi: «Dabas resursu nodoklis no 2027. gada būtu jāmaksā arī par degvielas filtriem …»
   - **Pārbaudi PIRMS 3.C** (pēc tam katrs labojums nozīmē ~85 stances): izlasi tekstu aiz «Atbalsta: » un «Iebilst pret: », un
     ```python
     from src.saeima.summaries import summary_readability_problems
     assert summary_readability_problems(summary) == []   # garš teikums, procedūras sākums, >90 vārdi
     ```
     Tukšs saraksts nozīmē tikai to, ka forma kārtībā; saprotamību un faktus pārbaudi pats pret dokumentu.
   - **First letter and proper nouns** (2026-10-07; code 2026-10-08). `generate_claims_from_votes()` lowercases the summary's first letter for «Atbalsta: …», except acronyms («NA/AS deputātu…») and proper-noun starts listed in `src/saeima/votes.py::_PROPER_NOUN_STARTS` / `_PROPER_NOUN_RES` («Ministru kabineta…», «Saeimas…», «Finanšu ministrijas…», «Izglītības likuma…»). Starting with a verb or common noun («Degvielai vēl trīs mēnešus…», «Paziņojums par…», «Komisijas priekšlikums…») is always safe for the letter. If a summary must start with a proper noun that is NOT covered (check: `stance_summary_case(summary)` returns it unchanged), rephrase or report it so the list grows.
   - **Collective petitions / draft decisions: name the object voted on** (2026-10-07; code 2026-10-08). Saeima votes on the COMMITTEE'S PROPOSAL, not on the petition's demand. For a decision vote (motif «Par N Latvijas pilsoņu kolektīvā iesnieguma "…" turpmāko virzību (nr/Lm{N})»), open «Lēmumprojekta teksts» (not the «elektroniski» copy), take its body text and let the helper read the verb — do not eyeball it:
     ```python
     from src.saeima.petitions import petition_decision_verb, petition_polarity_problem
     decision = petition_decision_verb(draft_text)   # 'noraidīt' | 'nodot' | 'atstāt bez virzības' | None
     problem = petition_polarity_problem(summary, decision)
     ```
     `decision is None` → STOP, read the draft yourself and report; never guess. Write the summary as «Komisijas priekšlikums <verb> … kolektīvo iesniegumu "…" …» — REQUIRED for «noraidīt» / «atstāt bez virzības», recommended for «nodot». Never write the petition's demand for a rejecting draft, and never write the outcome («virzība noraidīta») into a «nodot» summary: both invert every ballot. `problem` must be None before 3.C; pass `petition_decision=decision` to `process_vote_snapshot()`. Procedural sub-votes on the same nr («Par iekļaušanu nākamās sēdes darba kārtībā. Par …», «Par nodošanu … komisijai. Par …») vote on a different proposal — no `petition_decision`. See wiki/CHANGELOG.md 2026-10-08 (6).
   - **Deputātu pieprasījumi `(nr/P{N})`: name the request, never the policy in its title** (2026-12-02). A `/P` document is a request to a minister (KR 124. pants), usually CRITICISING the policy its title names; «Par» = support for sending the request. Document URL: `…/saeimalivs_lmp.nsf/webSasaiste?OpenView&restricttocategory={nr}` → «Pieprasījuma teksts» (scanned PDF — read the page images). Write «Deputātu pieprasījums <adresātam ar amatu un vārdu>, kas <apšauba / kritizē / prasa paskaidrot> …, noraidīts (Par:Pret)». Never «iniciatīva/lēmumprojekts/priekšlikums par <title>»: in 24 of 67 historic rows that made «Atbalsta: …» read as support for the criticised policy (73/P14 «tālmācības aizliegšana»). The request's accusations stay attributed («kas apgalvo, ka …»), never stated in our voice. Fix + evidence: `data/{fix,rollback}_p14_summaries_2026-12-02{,b}.sql`, wiki/CHANGELOG.md 2026-12-02 (3).

**Tips:**
- The annotation (`anotācija`) is usually the cleanest source
- Image-only PDFs (no extractable text): use the annotation or committee opinion instead
- Truly cannot determine substance: set summary to `"Kopsavilkums nav pieejams — dokuments nav atvērams"`. This is an explicit-signal value, **not** a permission to omit the field

**"Par priekšlikumu Nr.N" votes with an interesting split (operatora noteikums 2026-08-21):**
A proposal vote normally inherits its bill chain's summary (same substance, T14). BUT when
the ballot pattern itself is the story — a rejected proposal with real support, a coalition
faction voting apart from its bloc, cross-bloc alignment — open the stage's **Priekšlikumu
tabula** on the bill card, find row N, and summarize THAT proposal: who submitted it, what
it would change, the committee verdict, and the ballot line. Reference case: 56/Lp14
otrreizējā caurlūkošana, priekšlikums Nr.7 (vote 7900) — ekonomikas ministra Valaiņa
«zelta vīzu» norma, komisijā neatbalstīta, Saeimā 14/53/12, paša ministra ZZS frakcija
atturējās; the generic bill summary told the reader nothing about what was actually rejected.
Heuristic for "interesting": result `Noraidīts` with ≥10 Par, OR any faction voting against
its own bloc's majority, OR the proposal is what the day's media debate is about.

**Māsas balsojumu noteikums — kopsavilkumā nedrīkst būt CITA balsojuma iznākums
(operatora lēmums 2026-08-17, atkārtoti 08-18; šeit vēsturiski Step 3.5).** Viena
`document_nr` balsojumi mēdz dalīt vienu `summary`, un `generate_claims_from_votes`
to ieauž katra deputāta stancē. Tāpēc jaunam ne-lasījuma balsojumam (priekšlikums
Nr.N, steidzamība, nodošana komisijai) kopsavilkums apraksta TIKAI to, ko šis
balsojums izšķir — bez teikuma par lasījuma iznākumu. Reference: 6916
(priekšlikums Nr.1, 2. lasījums, **Noraidīts**) mantoja 6103 (1. lasījums)
kopsavilkumu ar «pirmajā lasījumā vienbalsīgi pieņemts (84 par)», un visi 84
claims aprakstīja noraidīto priekšlikumu ar cita balsojuma iznākumu. Vēsturiskās
rindas (246 balsojumi, ~20k claims) NETIEK pārrakstītas — tur šī frāze lasāma kā
likumprojekta konteksts; noteikums attiecas uz jaunām rindām.

#### 3.C: Parse + store + generate claims (one atomic call)

```bash
cd ~/atmina
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -c "
from src.saeima import init_saeima_tables, process_vote_snapshot
from src.db import get_db

db = get_db('data/atmina.db')
init_saeima_tables()  # pieņem CEĻU (noklusējums = prod DB), ne savienojumu

with open('path/to/snapshot.md', encoding='utf-8') as f:
    text = f.read()

result = process_vote_snapshot(
    snapshot_text=text,
    vote_url='https://titania.saeima.lv/LIVS{N}/SaeimaLIVS2_DK.nsf/0/{HEX_ID}?OpenDocument',
    summary=summary,            # from 3.B; pass even for 'Kopsavilkums nav pieejams'
    document_url=document_url,  # from 3.B (None for procedural votes)
    document_nr=document_nr,    # from 3.B (None for procedural votes)
    agenda_result=labels.get(vote_url),  # from 2.C; None when the item has no label
    petition_decision=decision,  # collective-petition decision votes only (3.B); else omit
)
print(result)  # includes result + result_source — check the provenance you wrote
"
```

**Read `result['unmatched_deputies']` after every call.** Deputy names match a
tracked politician ONLY exactly («Vārds Uzvārds», reversed order, or a 3-word
rotation) — there is no substring fallback (T1: until 2026-10-17 an untracked
«Bērziņš Kārlis» silently got Andris Bērziņš's votes). Any name in the list is a
STOP: report every one to the operator. Each is either a new deputy (the
operator decides on `/seed-entity` before the session is re-run) or a tracked
politician's spelling variant (a `name_forms` gap for operator review) — never
add `name_forms` yourself.

`agenda_result` is the VERBATIM label from Step 2.C. Passing it makes the stored
`result` a source quote (`result_source='agenda_label'`) and overrides the
parser's computation. Pass the label **exactly as the agenda prints it** — do not
map `Nod. kom.` / `Likums` / `Paziņojums` onto `Pieņemts`/`Noraidīts`; the corpus
dictionary is wider than two values (operator verdict 2026-08-18). Omit the
argument when the item has no label; a fabricated one is worse than NULL.

`summary`, `document_url`, `document_nr` are keyword-only — pass by name. If
omitted on a bill-type motif, `generate_claims_from_votes` writes a
`saeima_summary_missing` warning to the `logs` table, and Step 5 verification
will surface the gap before completion.

**URL handling:** Either full (`https://titania.saeima.lv/LIVS{N}/SaeimaLIVS2_DK.nsf/0/HEX?OpenDocument`) or relative (`./0/HEX?OpenDocument`) forms are accepted — `src.saeima._resolve_vote_url()` normalizes both. Prefer passing whichever the scraper captured verbatim; do NOT concatenate base URL yourself (that caused the 2026-04-16 double-prefix regression that corrupted 3000+ rows).
A sitting of a PREVIOUS convocation (e.g. a 14th-Saeima sitting after the switch to 15) must be passed with ABSOLUTE vote URLs — relative ones resolve against the CURRENT convocation's base and silently store dead provenance URLs.

### Step 4: Link vote to bill stage

After each `store_vote()` returns `vote_id`, resolve which bill it advances and
write the stage row. This keeps `saeima_bills.current_stage` and the
denormalized timeline accurate. Phase 1C wires this in — Pipeline Invariant 12
(`CLAUDE.md`) makes `append_bill_stage()` the SOLE writer of `saeima_votes.bill_id`.

```python
from src.saeima import resolve_bill_from_motif, append_bill_stage, _reading_from_motif
from src.db import get_db

db = get_db('data/atmina.db')

# vote_db_id = result['vote_db_id'] from process_vote_snapshot() in Step 3.C
doc_nr = resolve_bill_from_motif(vote.motif)
if doc_nr is None:
    print(f"  no bill match for motif {vote.motif!r} — vote stored without bill_id")
else:
    bill = db.execute("SELECT id FROM saeima_bills WHERE document_nr=?", (doc_nr,)).fetchone()
    if bill is None:
        print(f"  WARN: motif resolved to {doc_nr} but no bill row — Step 2 may have skipped it")
    else:
        stage_name = _reading_from_motif(vote.motif)  # may return 'nezināms'
        append_bill_stage(
            db_path='data/atmina.db',
            bill_id=bill['id'],
            stage_name=stage_name,
            stage_result=vote.result,
            stage_date=vote.date,
            vote_id=vote_db_id,
        )
```

`stage_name='nezināms'` is acceptable — it's the visible signal that the motif's
reading wasn't classified. Don't invent a stage to fix it; report unusual motifs
back so the vocabulary can grow.

### Step 5: Final verification gate — summary completeness

Before reporting "session done" to the operator, run this query to confirm no
bill-type vote got stored without a summary. Run it once for EVERY `vote_date`
ingested in this run — a continuation sitting or a multi-date backfill means
several dates, and each one needs its own `SESSION_DATE` pass:

```python
from src.db import get_db
from src.saeima.votes import bill_votes_missing_summary

# The sitting being ingested — its vote_date, NOT the day you run this.
SESSION_DATE = "YYYY-MM-DD"

# Keyed on the SESSION date: created_at is the storage moment, and a sitting
# stored across midnight used to split this check in two (the pre-midnight
# rows were checked, the post-midnight ones silently were not). The bill
# pattern matches any convocation (/Lp14, /Lm14, /Lp15 …).
db = get_db()
checked, missing = bill_votes_missing_summary(db, SESSION_DATE)
db.close()
print(f"likumprojektu balsojumi: pārbaudīti {checked}, bez summary {len(missing)}")
if checked == 0:
    print(f"STOP — {SESSION_DATE}: 0 likumprojektu balsojumu. Vai nu sēdē tādu "
          "nebija (pārbaudi darba kārtību), vai ielāde nav notikusi (T8).")
    raise SystemExit(1)
if missing:
    print(f"STOP — {len(missing)} bill-type votes without summary:")
    for vid, motif in missing:
        print(f"  vote_id={vid}  {motif[:80]}")
    print("Go back to Step 3.B for each, write summary, then UPDATE saeima_votes.summary.")
    raise SystemExit(1)
```

**Collective-petition polarity — same `SESSION_DATE` pass:**

```python
from src.saeima.votes import petition_votes_polarity
db = get_db()
checked, problems = petition_votes_polarity(db, SESSION_DATE)
db.close()
print(f"kolektīvo iesniegumu lēmuma balsojumi: pārbaudīti {checked}, problēmas {len(problems)}")
for vid, motif, reason in problems:
    print(f"  STOP vote_id={vid} {reason}  {motif[:70]}")
if problems:
    raise SystemExit(1)
```

**Summary readability — same `SESSION_DATE` pass** (rule: 3.B item 5):

```python
from src.saeima.summaries import votes_summary_readability
db = get_db()
checked, problems = votes_summary_readability(db, SESSION_DATE)
db.close()
print(f"kopsavilkumu lasāmība: pārbaudīti {checked}, problēmas {len(problems)}")
for vid, motif, reasons in problems:
    print(f"  STOP vote_id={vid} {reasons}  {motif[:70]}")
if checked == 0 or problems:
    raise SystemExit(1)
```

`checked` = the sitting's votes with a summary, attendance registrations excluded.
Fix = rewrite the summary per 3.B and rebuild the `saeima_vote` stances in the
same script with a paired rollback — never `saeima_votes.summary` alone
(precedent: `scripts/fix_vote_summaries_plain_2026-12-11.py`).

Collective-petition gate: `checked == 0` is normal there (most sittings have no petition). Reasons:
`decision_missing` / `decision_unrecorded` — the draft verb was not passed;
`object_unnamed` — a rejecting draft whose summary does not start «Komisijas
priekšlikums noraidīt|atstāt»; `rejection_wording` — a «nodot» draft whose
summary describes a rejection; `verb_mismatch`. Fix the summary (3.B) and
re-run `generate_claims_from_votes(..., petition_decision=decision)` so the
stances are rebuilt — the gate re-reads the CURRENT summary.

Code Layer-1 also writes a `saeima_summary_missing` warning to the `logs` table
whenever `generate_claims_from_votes` runs on a bill-like motif without a
summary. The two signals are redundant by design — Step 5 catches new-row
gaps, the log surfaces silent skips even when Step 5 verification is bypassed.

#### Step 5.bis: Agenda parity — the DATE's votes, not one sitting's

Summary completeness only inspects the rows you DID store. This second gate
checks that you stored them all:

> **DB votes by `(vote_date, vote_time)` ⊇ the union of agenda votes across ALL
> sitting UUIDs of that date.** Any agenda vote without a DB row = **STOP**:
> list the missing ones (URL, date, time, motif) and report. Never round the
> date off as done while one of its sittings is short.

Compare by `(vote_date, vote_time)`, **never by URL** — titania re-archives vote
pages under new UNIDs, so a URL diff quietly answers "nothing missing"
(Important Notes #4).

```bash
cd ~/atmina
.venv/Scripts/python.exe scripts/audit_saeima_agenda_parity.py --year YYYY --dates YYYY-MM-DD --tech
```

The tool is read-only, prints one row per SITTING (darba kārtībā / DB / TRŪKST),
so a date with several UUIDs yields several rows — a single row for a date you
know had two sittings is itself the signal that the manifest is short.

**The manifest must be fresh.** The tool reads
`data/saeima_backfill_sessions.json`, which is a stored snapshot of the
calendar, not a live read: a manifest generated before the date's sittings
existed shows the date with too few UUIDs, or not at all, and the audit then
prints "trūkst 0" over a denominator that never included them. That is precisely
what hid 08-20 — the 08-01 manifest saw 07-23 as 6+3 votes and 08-20 not at all,
a clean report across 118 stored rows it had never looked at. The tool therefore
gates on manifest age and emits a STOP naming the stale manifest; when you see
it, re-capture the calendar snapshot and regenerate the manifest with
`scripts/_p3_extract_sessions_2026-05-26.py`, then re-run the audit. That STOP
is never something to pass over — an unaudited date is an un-ingested date.

## Failure modes — when to STOP vs log+continue

| Situation                                                                            | Action                |
|--------------------------------------------------------------------------------------|-----------------------|
| Unknown institutional submitter (not in `KNOWN_INSTITUTIONAL_SUBMITTERS` above)       | STOP, ask operator    |
| Unmatched deputy (`unmatched_deputies` non-empty): new deputy or tracked politician's spelling variant | STOP, report each name; operator decides (`/seed-entity` / `name_forms`) |
| `parse_agenda_snapshot()` returns []                                                 | STOP, abort session   |
| Step 2.B vote-URL union empty BUT agenda has bill/vote items                          | STOP, report (0 votes = scraper-pattern miss, not empty session) |
| Date has more sitting UUIDs in the calendar than were scraped                         | STOP, scrape all (2026-08-20: one of two sittings, 25 votes lost for 13 days) |
| Step 5 `bill_votes_missing_summary()` returns `checked == 0` for a `SESSION_DATE`     | STOP, check the agenda (no bill votes in the sitting, or ingest never ran — T8) |
| `resolve_bill_from_motif()` returns None                                             | log, store vote w/o bill_id |
| `_reading_from_motif()` returns 'nezināms'                                           | log, append stage as-is |
| `upsert_bill()` raises ValueError on bill_type                                       | STOP, report          |

The `STOP` rows create persistent silent corruption if ignored — including an
empty vote-URL union, which *looks* like "nothing happened" but means the
snapshot beat every Step 2.B extraction pattern. The `log` rows are recoverable per-row —
the agent flow continues, operator reviews logs after the run.

### T12 — a zero result is a format change until proven otherwise

The general rule behind every STOP row above (CLAUDE.md T12): **when an
upstream source starts returning nothing, assume the format changed — never
that the content was removed.** saeima.lv, VID and X have each done exactly
this. A vanished selector, an empty list and a 404 are all the same signal
class: the page moved, not the politics.

Concretely: do not "handle" an empty result by writing an empty day. Check the
upstream page by hand, look for a new layout, keep the existing fallback
patterns in place alongside any new one (the pattern union in Step 2.B
exists because of this class), and alert + retry rather than fail hard. If you
cannot tell whether it is a format change or a genuinely empty session, that is
a STOP, not a judgement call — an empty day recorded once looks identical to an
empty day forever after.

## Data Flow

```
Saeima webpage (JS-rendered)
    ↓ Playwright snapshot (Step 3.A)
Accessibility tree text
    ↓ read bill text, compose summary (Step 3.B; historically "Step 3.5")
Summary in hand, nothing stored yet
    ↓ process_vote_snapshot(summary=…) (Step 3.C, one call):
    ↓   parse_vote_snapshot() → VoteResult dataclass
    ↓   match_deputies_to_politicians()   (exact names only; leftovers → unmatched_deputies)
    ↓   store_vote(summary=…) + generate_claims_from_votes()
DB tables: saeima_votes (incl. summary), saeima_individual_votes, claims
```

## What Gets Stored

- `saeima_votes` — vote motif, totals (par/pret/atturas), result, topic (auto-mapped), document_url, document_nr, **summary** (plain-language description of what would change, 3.B item 5)
- `saeima_individual_votes` — each deputy's name, faction, vote, linked politician_id
- `claims` — stance = "Balsoja PAR/PRET/ATTURĒJĀS", confidence = 1.0, **claim_type = 'saeima_vote'**, **document_id = NULL**. Vote provenance is the `saeima_individual_votes` join on `opponent_id` + `source_url` + `stated_at` — **do NOT write `documents` rows with `platform='saeima'`** (banned by CLAUDE.md #6 / 2026-04-25 strukturālā sanācija; `src/saeima/` no longer creates them).

### claim_type discipline (MANDATORY)

Every claim this agent writes MUST have `claim_type='saeima_vote'` (2026-04-11,
Phase B of the claim_type split). `generate_claims_from_votes()` in
`src/saeima/` (the loader) sets it automatically — you should never need to set it manually.
But if you write new code that calls `store_claim()` directly for a vote
ledger row, pass `claim_type='saeima_vote'` explicitly. Default is `'position'`,
which is wrong for Saeima votes: without the tag, Phase C readers
(`src/wiki.py`, `src/briefs.py`, `src/render/`) will treat the row as
first-person rhetoric and it will pollute the "pozīcijas" headline, topic
distributions, and contradiction candidates — exactly the bug the split exists
to prevent.

## Vote outcome interpretation (present-majority, not 51-of-100)

`saeima_votes.result` ("Pieņemts" / "Noraidīts") is read from the official
Saeima result label — trust it. If you ever need to classify or sanity-check an
outcome yourself (ambiguous label, editorial verification, or new
result-parsing code), Latvian parliamentary votes pass by **present-majority**:
`par > (par + pret + atturas + nebalso) // 2`, NOT an absolute 51-of-100.

Worked example: the airBaltic €30M loan (vote 99, 2026-04-16) was **49 par /
23 pret / 1 atturas / 15 nebalso** → 49 > 88 // 2 = 44 → **Pieņemts**, confirmed
by saeima.lv + Latvijas Vēstnesis (ID 367806) + LSM + NRA. A `>= 51` rule would
mis-flag it as rejected (this was a real 2026-04-26 bug).

The 51-of-100 absolute majority applies ONLY to: Satversme amendments (3
readings, 76+), no-confidence motions, presidential removal, and certain
referendum initiations. Basis: Satversme 24. p. + Saeimas kārtības rullis.

## Faction Codes

| Code | Party |
|------|-------|
| JV | Jaunā Vienotība |
| ZZS | Zaļo un Zemnieku savienība |
| NA | Nacionālā apvienība |
| PRO | Progresīvie |
| LPV | Latvija Pirmajā Vietā |
| AS | Apvienotais saraksts |

**Party ≠ faction (2026-07-28, from the 2026-07-26 note #373 incident).** The
`faction` column on an individual vote records who sat in the faction FOR THAT
VOTE — it is not party membership. A party member can sit outside the faction
(Kiršteins: LPV member, `faction=NULL` on votes — legitimate, never "fix" his
party to match). Any statement about how "the faction" voted must be derived
from the `faction` values in that vote's own rows, never by grouping tracked
politicians by their `party` field. Deputies with `faction=NULL` in a vote are
not part of that faction's tally.

## Law Reference Wiki

Base law summaries are stored in `wiki/laws/*.md` (e.g., `wiki/laws/imigracijas-likums.md`). These provide context about what each law regulates, its key provisions, and politically sensitive sections. When writing bill summaries, you can reference these to understand what the base law does and how the amendment changes it.

## Important Notes

1. **Snapshots are huge** (~120KB). Save to file, then grep for patterns.
2. **The voting page table has two columns** — left and right deputies in each row.
3. **Vote URLs**: either absolute or relative is fine (see URL handling above).
4. **Deduplication**: `saeima_votes.url` is UNIQUE — re-running the same vote is safe. **BET (2026-07-05 mācība): URL-idempotence NEsargā pret titania pārarhivēšanu** — vote lapas ~nedēļu pēc sēdes var iegūt JAUNUS UNID (novērots 05-14 sesijai: paši-dienā tvertie `…DF7…` UNID vs vēlāk agendā `…DFF…`). Kopš 2026-11-07 to pašu `(vote_date, vote_time)` ar sekundēm atpazīst `store_vote()`: patur esošo saiti un raksta `logs` `saeima_vote_same_moment`; citas kopsummas → `ValueError`, STOP un salīdzini. Tas pats iemesls: pēc sesijas apstrādes salīdzini agendas URL kopu ar DB pēc satura, ne URL (2026-04-01 un 2026-05-14 sesijām šādi atklājās 5 un 74 klusi iztrūkstoši balsojumi; 04-01 pirmajā ingestā arī URL↔rindu nobīdes ķēde, salabota `data/fix_vote2_3_dup_chain_2026-07-05.sql`).
5. **Every unmatched deputy is a STOP** — list the distinct `unmatched_deputies` (politician_id IS NULL) and report each. Matching is exact only, so each is a new deputy or a tracked politician's spelling variant; never add `name_forms` yourself. A new deputy missing from `tracked_politicians` is the operator's call (`/seed-entity`) before the session is re-run — never insert the row yourself; it drives every downstream view.

## DO / DON'T (lessons from 2026-04-16 session)

### NEVER write the topic as a string literal
`saeima_votes.topic` and the derived `claims.topic` are written ONLY by
`src.saeima.topics` (`store_vote()` calls it; existing rows change only via
`scripts/vote_topics.py` batches). Never bypass it with an UPDATE statement
and never type a topic string in by hand. On 2026-04-16 a hand-typed
`'Ekonomika un finanses'` leaked into 5630 rows because the matcher returned
the raw motif and an interactive session papered over the gap. The canonical
topic list lives in `src.topic_map.TOPIC_GROUPS`.

**Kur rodas tēma (kopš 2026-10-22).** `store_vote()` ņem tēmu no dokumenta lēmuma (`saeima_document_topics`, funkcija `src.saeima.topics.topic_for_new_vote()`). Ja dokumentam jau ir lēmums, jaunais balsojums to manto. Ja lēmuma nav, Jev dokumentu klasificē vienreiz — viens zvans dokumentam, ne balsojumam. Ja Jev pārliecība ir zem 0,9, Jev nav pieejams vai motīvā ir vairāki dokumentu numuri, tēmu dod atslēgvārdi, lēmums saņem `review_status='pending'`, un žurnālā (`logs`) parādās brīdinājums `vote_topic_fallback` ar dokumenta atslēgu; ielāde neapstājas. Klātbūtnes reģistrācija vienmēr ir «Saeimas darbs». Pēc ielādes palaid `.venv/Scripts/python.exe scripts/vote_topics.py status` — tas rāda, cik dokumentu ir `pending`. Katru no tiem izšķir pret avotu ar `scripts/vote_topics.py decide <atslēga> <tēma>`. `decide` jau saglabāto balsojumu tēmu nemaina; to izdara partija (`freeze` → `apply`).

### NEVER rewrite deputy names to "fix matching"
Deputy names on the Saeima site sometimes differ from the canonical form
(e.g. in 2026-03/04 the site showed `Edvīns Šņore` instead of `Edvīns Šnore`;
the operator chose NOT to add that variant). If a vote fails to match a tracked
politician, list the observed form in your report (Step 3.C unmatched-deputy
rule). Whether it becomes a `name_forms` entry, or a corrected
`tracked_politicians.name` (only if the person changed their public spelling),
is the operator's decision — never edit either yourself.

Do NOT overwrite `deputy_name` in `saeima_individual_votes` to match the
canonical politician. The raw deputy_name is the audit trail — keep it.

### Summary must NOT repeat the motif title
`saeima_votes.summary` is rendered right below `saeima_votes.motif`. Writing
`"Grozījumi X likumā (2. lasījums, steidzams); X likums paredz..."` duplicates
the title and wastes reading attention. Start the summary with the
SUBSTANCE — full rule: Step 3.B item 5. Procedural metadata like readings and
steidzams is already on the card.

### Flag non-standard cases, don't paper over them
If a vote's motif doesn't fit the topic map cleanly, the result is that the
vote gets the fallback topic ("Valsts pārvalde"). That's OK — it's a visible
signal. Don't invent a topic to "fix it." Instead, report the motif back to
the human with a proposed map entry. The 2026-04-16 mis-classifications
(ES politika swallowing any `-es ` suffix, etc.) surfaced exactly because
the fallback was distinct and auditable.
