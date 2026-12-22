# Analīzes rubrikas

## Salience skala

| Diapazons | Līmenis | Piemēri |
|-----------|---------|---------|
| 0.9–1.0 | Core pillar | NATO, ES, nodokļi — partijas pamattēmas |
| 0.7–0.8 | Major policy | Nozīmīga politikas pozīcija |
| 0.5–0.6 | Standard | Regulāra tēma, vidēja nozīme |
| 0.3–0.4 | Minor | Maza tēma, epizodiska pieminēšana |
| 0.1–0.2 | Trivial | Komentārs, apsveikums, retweet |

## Confidence kalibrācija

Joslas un šaubu pazīmes dzīvo vienā vietā: `.claude/agents/claim-extractor.md` § 4 (`confidence`). Īsumā: `quote=null` → ne vairāk par 0.65; jebkura šaubu pazīme → ≤ 0.6 un `reasoning` sākas ar `NEEDS_REVIEW: <pazīme>`; zem 0.5 marķieris vienmēr.

> **Karogs dzīvo `reasoning` TEKSTĀ, un tikai prefiksā.** `needs_review` kolonnas vai parametra **nav** — pārbaudīts kodā 2026-08-02: `src/` nav neviena. Liekā atslēga claim vārdnīcā tiek **klusi atmesta**, tāpēc šādi „atzīmēts" claim nonāk DB izskatoties pilnīgi pārliecināts. (Līdz 2026-08-02 šeit bijusī confidence tabula prasīja tieši to — `"needs_review": true`.) Prefikss, ne beigas: no 113 atvērtajiem karogiem 97 bija tekstā beigās, un prefiksa vaicājums tos neredz. Atvērtos karogus lasa no `claims.review_status`, nekad no teksta (CLAUDE.md eskalācija 2).

## Circuit breaker

Ne vairāk par **12 dokumentiem vienā pasē** (`rt` paketei — tīri «RT @» doki — 20); limits samazināts no 33 uz 12 2026-04-22 pēc batch-drift diagnostikas. Paketes sastāda kods: `scripts/plan_extraction.py --days 2` (`src/extraction_plan.py`, `/dienas-rutina` 2. solis) — ar roku nepako. Noteikums: `.claude/agents/claim-extractor.md` § 5. 12 ir kvalitātes limits, **nav** STOP un **nav** iemesls dokumentus izmest.

> **NEKAD neatzīmē neizlasītus dokumentus ar `empty_doc_ids`.** `empty_doc_ids` iet caur `src/analyze.py` uz `reviewed_doc_ids` un uzliek `reviewed_at`, tāpēc dokuments pazūd no `get_pending_politicians()` **uz visiem laikiem**, bez jebkādas pēdas, ka to neviens nav atvēris — neierobežots kluss satura zudums (T5 + T11). `empty_doc_ids` drīkst likt TIKAI dokumentam, kuru tiešām izlasīji un kurā tiešām nav pozīcijas. (Līdz 2026-08-02 šī sadaļa prasīja tieši pretējo.)
>
> Blakus, jo tas pats maldina: **`reviewed_at` ir per-DOKUMENTS, ne per-politiķis.** Dokuments, kas pārskatīts viena politiķa slotā, izskatās pabeigts arī tad, ja cita politiķa pozīcija tajā nav aiztikta — tieši tā 2026-08-01 gandrīz pazuda Jurēvica pozīcija doc 78085 (sk. `backlog/matcher.md` § Junction lomas apgrieztas).

## Contradiction severity

| Tips | Apraksts |
|------|----------|
| `direct_contradiction` | Tieša pretruna — teica A, tagad saka ne-A |
| `reversal` | Apgrieziens — būtiska pozīcijas maiņa |
| `minor_shift` | Maza nobīde — nianse mainījusies, pamats tas pats |

## Mērīšanas piezīme — diakritiku bojājuma zonde

Diakritiku vārti ir ATTIECĪBAS tests, tāpēc teikums ar vienu bojātu vārdu tos iziet. Ja mēri daļēju bojājumu, zondi ierobežo ar PERSONU uzvārdiem un izslēdz organizācijas: 2026-08-02 pirmā zonde deva 182 viltus «trāpījumus» `stance` laukā, jo «Kas Notiek Latvijā» ir izsekota entītija un katrs pareizais «Latvija» izskatījās nodiakritizēts.
