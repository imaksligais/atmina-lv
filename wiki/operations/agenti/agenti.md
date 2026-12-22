# Aģenti — Indekss

_Atjaunots: 2026-12-21_

Specializēti Claude Code subagenti atmina platformai. Katrs aģents pilda vienu šauri definētu lomu dienas, nedēļas vai notikumu rutīnās.

**Kā aktivizēt:** rakstā `@agent-name` (piem., `@claim-extractor`) vai izsauc caur Task tool ar `subagent_type="claim-extractor"`.

**Pilnie prompti:** `.claude/agents/<name>.md` (versija kontrolēti — canonical execution path; visi 12 aģentu prompti ir repo). Šeit — īsi cilvēkiem lasāmi apraksti.

## Saraksts

| Aģents | Loma | Kad izmanto |
|---|---|---|
| [@claim-extractor](claim-extractor.md) | Pozīciju ekstrakcija no dokumentiem | Dienas rutīnas solī pēc dokumentu ielādes |
| @stance-checker (`.claude/agents/stance-checker.md`) | Neatkarīga dienas pozīciju pārbaude pret avotu (tikai lasa, iesaka labojumus) | Dienas rutīnā pēc ekstrakcijas, pirms pretrunām (`/dienas-rutina` solis 2d; pastāvīgs kopš 2026-11-09) |
| [@contradiction-hunter](contradiction-hunter.md) | Retorika↔balsojums un pozīciju maiņas detektēšana | Katru dienu (`/dienas-rutina` 3. solis), `/deep-check`, pēc Saeimas sesijas |
| [@devils-advocate](devils-advocate.md) | Adversariālā pretrunu un claim verifikācija | `/dienas-rutina` 3. solī un `/deep-check`: katrs mednieka kandidāts PIRMS glabāšanas |
| [@quality-reviewer](quality-reviewer.md) | Galīgā kvalitātes pārbaude pirms publikācijas | Pirms jebkuras publikācijas (dienas, nedēļas, analīzes) |
| [@brief-writer](brief-writer.md) | Neitrāli dienas pārskati | Pēc analīzes un pretrunu pārbaudes |
| [@weekly-brief-writer](weekly-brief-writer.md) | Neitrāli nedēļas pārskati (proza-vadīti) | Nedēļas rutīnā, pēc analīzes un pretrunu pārbaudes |
| [@graphics-designer](graphics-designer.md) | Featured-image ģenerēšana ar cilvēka apstiprinājumu | Pēc `@brief-writer`, vienlaikus ar `@quality-reviewer`, ja pārskatā ir `## Vizuālais brief` bloks |
| [@mentions-monitor](mentions-monitor.md) | X/Twitter pieminējumu monitors | Pēc pieprasījuma; dienas rutīna to nesauc (ielādi dara `scripts/morning_ingest.py`) |
| [@saeima-tracker](saeima-tracker.md) | Saeimas sēžu un balsojumu izsekošana | Sēdes dienā caur `/saeima-ingest` pirms pozīciju analīzes; nedēļas rutīnā |
| [@video-extractor](video-extractor.md) | Pozīciju ekstrakcija no video debašu transkriptiem | Pēc `.venv/Scripts/python.exe -m src.video_ingest finalize <slug>` (ceļš pārbaudīts ar vienu E2E testu 2026-07-22, produkcijā nekad nav izmantots — 0 `platform='video'` dokumentu; sk. CLAUDE.md Data Contract #13) |
| [@outlet-researcher](outlet-researcher.md) | Mediju caurskatāmības faktu izpēte (avotots `outlets:` ieraksts) | Pēc pieprasījuma, aizpildot/atjauninot mediji `facts:` (viens medijs reizē) |

## Plūsma dienas rutīnā

```
ingest → @claim-extractor → @stance-checker → @contradiction-hunter → @devils-advocate → @brief-writer → @quality-reviewer + @graphics-designer (vienlaikus) → operatora «jā» → publicēšana
```

## Plūsma nedēļas rutīnā

```
@saeima-tracker → @claim-extractor → @contradiction-hunter → @devils-advocate → @weekly-brief-writer → @quality-reviewer
```

## Pēc pieprasījuma (ārpus rutīnām)

- `@outlet-researcher` — viens medijs reizē, kad jāaizpilda/jāatjaunina mediju
  caurskatāmības fakti (`sources.yaml` `outlets:` → `/mediji` lapas). Cilvēks
  pārskata YAML diff pirms commit; nav daemon, nav DB rakstīšanas.

## Vispārīgie noteikumi

- **Anti-sycophancy** — visi aģenti pretojas spiedienam radīt vairāk rezultātu nekā dati pamato. "Es nevaru noteikt" ir derīga atbilde.
- **Circuit breaker** — katram aģentam ir savi limiti (claim-extractor: ne vairāk par 12 dokiem vienā pasē, `rt` paketei 20 — `.claude/agents/claim-extractor.md` § 5; contradiction-hunter: 5 politiķi sesijā). Nepārkāpt. Paketes sastāda `scripts/plan_extraction.py --days 2` (`/dienas-rutina` 2. solis) — ar roku nepako. Viena politiķa dokumenti nekad nenonāk divos vienlaicīgos aģentos (garāku rindu kods sadala secīgās kārtās — dublikātu risks; `src/extraction_plan.py`).
- **Source URL obligāts** — claims bez `source_url` tiek silenti izlaisti. Skat. CLAUDE.md Data Contracts.
- **Deduplication enforced at DB layer** — `store_claim()` ir idempotents uz `(opponent_id, source_url, topic)`. Atkārtoti izsaukumi neradīs duplicates, bet aģentiem joprojām jāizvairās no liekiem zvaniem.

## Canonical prompts

`.claude/agents/*.md` ir binding — tur aģents faktiski dzīvo un to prompt lasa Claude Code izpildes laikā. Šajā `wiki/operations/agenti/` direktorijā esošie faili ir human-readable paraugs, lomu un plūsmu apraksts. Ja tie drift no `.claude/agents`, **`.claude/agents` uzvar**.

## Sub-agent failure modes

Iezīmēt zināmas sub-aģentu kļūdu kategorijas, lai operators varētu tās ātri atpazīt un nepārstāstīt kā reālus atklājumus.

### False prompt-injection report (2026-05-04)

**Simptoms:** sub-aģents atskaitēs piemin "embedded prompt-injection attempt" vai "fake `<system-reminder>` blocks" kā atklājumu dokumenta saturā. Operators pārstāsta lietotājam.

**Cēlonis:** harness automatizēti ievada *tool-result* līmeņa system-reminders (piem., "task tools haven't been used recently") sub-aģenta kontekstā. Sub-aģents tos sajauc ar dokumenta saturu un kļūdaini secina, ka dokuments satur injekciju.

**2026-05-04 incidents:** `@claim-extractor` sub-aģents pid=74 Burovam ziņoja "embedded prompt-injection attempt (fake `<system-reminder>` blocks instructing MCP/skill use)". Faktiski dokumenta saturs bija 27 vārdu 4. maija sveiciens bez nekā aizdomīga; visu dienas dokumentu skenēšana pret 8 injection-rakstiem (`system-reminder`, `<system`, `ignore previous`, u.c.) atgrieza 0 hits.

**Mitigācija:**
1. **Verify before report.** Pirms eskalē sub-aģenta atklājumu kā security-sākotnējs incidents, paskaties uz dokumenta `content` lauku tieši (Read tool vai DB query). Ja saturs neatbilst aprakstam, sub-aģents kļūdījies.
2. **Avoid "user-facing security claims" in summaries.** Ja sub-aģenta paustā rezultāts ir piezīme par injekciju, izolē to kā tehnisko anomāliju, ne kā konfirmētu uzbrukumu.
3. **Adversariāla verifikācija.** `@devils-advocate` rīcībā ir verifikāciju protokols — gala atbildība filtrēt false security claims pirms publikācijas.
