# Operācijas — Indekss

_Atjaunots: 2026-12-21_

## Kur kas glabājas

| Kas | Kur |
|---|---|
| Noteikumi un lēmumi | `CLAUDE.md`; lēmumu žurnāls `wiki/CHANGELOG.md` (iepriekšējie mēneši: `CHANGELOG-arhivs-<mēnesis>.md`) |
| Kas tagad atvērts | jaunākais `docs/HANDOFF-*.md` → `BACKLOG.md` → `backlog/<tēma>.md`; noraidītais: `backlog/ne-darit.md` |
| Plāni | `docs/plans/` (tikai atvērtie), izpildītie `docs/plans/archive/` |
| Pierādījumi un mērījumi | `docs/audits/<datums>-<tēma>/`; pretrunu pāri: `docs/audits/pretrunu-pari.md` |
| DB labojumi | šī mēneša SQL pāris `data/`, vecāki `data/rollback/<mēnesis>/`; vienreizējs skripts `scripts/oneoff-db/`, satura skripts `scripts/oneoff-content/` |
| Pagaidu faili | `.scratch/` (pēc 14 dienām uz `D:/atmina-archive/`); nekas vienīgais eksemplārs tur nedrīkst palikt |
| Attēli, video, DB | `output/images/`, `videos/`, `data/atmina.db`: nav gitā, kopija reizi nedēļā `D:/atmina-backups/` |

## Rutīnas

| Rutīna                                | Biežums      | Apraksts                                                                     |
| ------------------------------------- | ------------ | ---------------------------------------------------------------------------- |
| [Dienas rutīna](../../.claude/commands/dienas-rutina.md) (`/dienas-rutina`) | Katru dienu  | 11 soļi ar apakšsoļiem 2b–2e: ingest → analīze → pretrunas → brief → featured image → publikācija → deploy |
| [Nedēļas rutīna](weekly-routine.md)   | Reizi nedēļā | `/deep-check` pretrunu medības, nedēļas pārskats, Saeimas sesijas, auditi |

## Prasmes (`.claude/commands/` + `.claude/workflows/`)

Claude Code prasmes ar iekodētiem guardrail — kanoniskā izpilde ir prasmes failā, ne atmiņā:

| Prasme | Fails | Kad |
|---|---|---|
| `/dienas-rutina` | `.claude/commands/dienas-rutina.md` | Dienas rutīnas orķestrācija (timing + publish-pause vārti) |
| `/deep-check` | `.claude/commands/deep-check.md` | Dziļā pretrunu medība politiķu kopai (0.80 + devils-advocate) |
| `/social-thread` | `.claude/commands/social-thread.md` | X pavediens + FB/Reddit posts par dienas vai nedēļas pārskatu (bloku formāts, DB tagi, citātu kartīte; sepia rezervē) |
| `/seed-entity` | `.claude/commands/seed-entity.md` | Jaunas entītijas (politiķis/partija/organizācija/CVK carrier) seedēšana — kolīziju priekšskats, neatkarīga partijas verifikācija, rollback pārī |
| `/audit-integrity` | `.claude/commands/audit-integrity.md` | Read-only DB integritātes pārbaude (matcher kolīzijas, x_handle diverģence, novecojušas review rindas — vecums no `review_status_at`, stale party, ministri bez balsojumu seguma, junction lomu inversija, `claim_vectors` novecošana, nekanoniskas brief un `position` tēmas u. c.; 18. pārbaude un 9b kopš 2026-09-07). Kopš 2026-09-30 pārbaudes ir kods `scripts/audit_integrity.py` (skaits — skripta reģistrā, testi `tests/test_audit_integrity.py`), prasme to palaiž un apraksta triāžu. Pilns uzskaitījums dzīvo skriptā un **šeit netiek dublēts**: līdz 2026-08-09 šī sūna sasala uz „10. čeks", kamēr failā jau bija 17. |
| `/saeima-ingest` | `.claude/commands/saeima-ingest.md` | Saeimas sesijas ielāde ar pilnīguma vārtiem; `audit <no> <līdz>` režīms agenda↔DB pilnīguma auditam pēc (vote_date, vote_time) |
| `historic-backfill` / `historic-contradictions` | `.claude/workflows/*.js` | Vēsturiskā korpusa backfill / pretrunu medība caur Workflow |

NB: `/social-thread` (pavediens no gatava pārskata) ≠ [Social agent](social-agent.md) (`src/social_agent` brainstorm→approve drafti caur Telegram) — divas dažādas plūsmas.

**Reddit postu raksta `/social-thread` § Reddit** (melnraksti `docs/social/*-reddit*.md`); divi noteikumi zemāk prasmē nav iekodēti, tie jāpārmanto katram jaunam melnrakstam:

- **Daudzskaitļa pirmā persona** — „sekojam", „pierakstām", „neesam atraduši", nevis vienskaitlis (operatora lēmums 2026-08-04). Līdz tam pieci melnraksti sākās ar „Sekoju… pierakstu", un trīs no tiem tā arī tika publicēti; `2026-08-01` failā reģistrs bija pierakstīts kā „pirmajā personā". Vienskaitlis personalizē projektu, kas ir tieši pretēji anonimitātes noteikumam — atmiņa publicējas anonīmi, tāpēc balsij jābūt projekta, ne cilvēka.
- **Biežums** — ne biežāk kā reizi ~2 nedēļās un tikai ar konkrētu, pārbaudāmu atradumu, nevis dienas vai nedēļas kopsavilkumu. Šis noteikums līdz šim dzīvoja tikai atsevišķu melnrakstu iekšienē un tāpēc tika pārkāpts: no 2026-08-02 līdz 08-04 izgāja **četri posti trijās dienās** (08-02 divi, 08-03 viens, 08-04 viens). Divas pēdējās reizes iebildums tika izteikts un operatora apzināti pārsvītrots — tas ir operatora lēmums, ne noteikuma atcelšana. Pirms jauna posta pārbaudi publicēto melnrakstu statusa rindas. Statusa rindā (`docs/social/`, `docs/tweet_bank/`) lieto vienu no trim formām: «POSTĒTS — operators, <datums>», «ARHIVĒTS — NETIKA postēts (operatora lēmums <datums>: <iemesls>)» vai «AIZSTĀTS ar `<fails>`».

## Repozitoriji

Projektam ir **divi** repo:

- **`imaksligais/atmina`** (privāts) — darba repo ar pilnu vēsturi. Šeit strādā, komitē, deployo.
- **`imaksligais/atmina-lv`** (publisks) — atvērtā koda spogulis, AGPL-3.0. Pārbūvēts no privātā `master` HEAD; **kopš 2026-11-11 katrs sync ir jauns commits virs iepriekšējiem** (parasts push, bez force-push), tāpēc izmaiņas redzamas sync pa sync. Privāto commitu vēsture spogulī nav.

Publiskais spogulis **izslēdz** redakcionālos melnrakstus un iekšējos dokumentus (`docs/tweet_bank`, `docs/social`, `docs/funding`, `wiki/dailies`, `wiki/log-ingest`, `data/*.sql` u.c.); renderēšanas izejviela (`wiki/persons|laws|synthesis|topics|parties`, `CLAUDE.md`, `wiki/CHANGELOG.md`) **paliek** — bez tās publiskā CI krīt. Sync = pārbūvē koku no privātā HEAD ar izslēgumiem → viens jauns noreply commits → `git push origin main` (bez `--force`). Pilnā soli-pa-solim recepte: maintainera piezīme privātajā repo (`docs/funding/repo-sync.md`).

## Rokasgrāmatas

| Fails | Apraksts |
|---|---|
| [Komandas](commands.md) | CLI/REPL komandu atskaites punkts (verifikācija, deploy, ingest, diagnostika) |
| [Dev setup](dev-setup.md) | Tech stack + pirmreizējās instalācijas soļi + autentifikācija |
| [Rubrikas](rubrics.md) | Salience, confidence, severity skalas — kalibrācijas tabulas |
| [Kvalitātes latiņas](quality-bars.md) | Pārbaudāmi pass/fail kritēriji katram nodevumam (claim, pretruna, pārskati, deploy, seed, Saeima) |
| [Avotu framing](source-framing.md) | Mediju avotu perspektīvu profili (LETA, LSM, NRA, Delfi, TVNet) |
| [KNAB ceļvedis](knab-guide.md) | KNAB finansu skrēpera komandas un tabulas |
| [Satura pipeline](content-pipeline.md) | Statiskās lapas ģenerēšana, content/ direktorija, frontmatter |
| [Deploy](deploy.md) | `output/atmina/` publicēšana uz Cloudflare Workers (`wrangler`, pilns koks; kopš 2026-09-16) + politiķa deaktivācijas checklist |
| [DB momentuzņēmumi](db-snapshots.md) | `data/` DB kopiju glabāšanas (retention) noteikumi — kuras paturēt, kuras dzēst |
| [Cloudflare drošība](cloudflare-security.md) | Security Insights triāža (15 ieraksti, 2026-09-16) + ārējā drošības testa triāža (7 atradumi, 2026-10-20) — SPF/DMARC paneļa soļi, `security.txt`, Bot Fight Mode izmēģinājuma procedūra, „ko nekad" saraksts |
| [UI konvencijas](ui-conventions.md) | Tēmu/chrome/layout noteikumi + Playwright verifikācijas slazdi (light default, --party-color, curated re-freeze) |
| [Profila bildes](profile-photos.md) | Profila avatāru pievienošana, JPEG-konversija, narrow render + `--no-delete` deploy |
| [Seedēšana](seeding.md) | Jaunu politiķu/institūciju pievienošana — `organization` slots, partijas-piederības verifikācija |
| [Social agent](social-agent.md) | Tvītu draftu aģents — Telegram-apstiprinātā publicēšana uz @atminaLV |
| [Saeima bills](saeima-bills.md) | Likumprojektu posmu modelis, `append_bill_stage()`, `base_law_slug` saistība |
| [Wiki rīki](wiki-tools.md) | Analīzes funkciju API reference |
| [twikit patches](twikit-notes.md) | X/Twitter lib patches — reinstall kārtība, symptomi |
| [Video setup](video-setup.md) | Video ingest: uzstādīšana (ffmpeg, HF token, pyannote) un 4 fāžu plūsma |
| [atmina ops](atmina-ops.md) | Operatora dashboard `.venv/Scripts/python.exe serve.py` — paneļi, troubleshooting, env mainīgie |
| [Portabilitāte](portability.md) | Ja izpildītājs NAV Claude Code — kā lasīt skills/aģentu promptus, kas iekodēts kodā vs konvencijā, LV vārtu brīdinājums, dry-run pirmajam braucienam |
| [Devin CLI (SWE-2)](devin.md) | Ārējs apakšaģents koda uzdevumiem — `--prompt-file` (ne `-p "$(cat)"`), tiesību režīmu tabula, DB momentuzņēmums pirms `dangerous`, un kāpēc aģenta atskaites skaitļi jāpārmēra pašam |

## Aģenti

Saraksts ar lomām, plūsmām un noteikumiem: [[operations/agenti/agenti|Aģenti — Indekss]].

## Ārpus rutīnas: ingest pa soļiem un atsevišķs tvīts

- **Ingest pa soļiem (tikai atkļūdošanai).** Parasti — `scripts/morning_ingest.py` (izejas kods 0/1, `KOPSAVILKUMS N/5`). Ja soļi jāpalaiž atsevišķi: `ingest_all()` → `fetch_all_twitter()` → `fetch_all_mentions()` (pēc Twitter — ātruma limiti). **Apstāšanās pēc otrā izsaukuma neatstāj pēdas** `logs` tabulā, un diena izskatās pēc «pieminējumu nebija» (2026-07-22, 07-28, 07-31) — izpildi visus trīs un pārbaudi ingest žurnālu.
- **Operators iedod atsevišķu tvīta URL.** `insert_document(..., platform='twitter')`; ja autors ir sekots politiķis (`social_accounts.handle`) — parastā `save_analysis` plūsma; ja relay vai nesekots — `link_politicians_to_documents(days=7)` piešķir `subject` lomu, tad analīze. Beigās šaurs renders `--only=politiki,dashboard,static`.

## Latvijas Vēstnesis

Promulgētie tiesību akti (MK noteikumi, rīkojumi, Satversmes tiesas nolēmumi) no oficiālā [vestnesis.lv](https://www.vestnesis.lv) JL laidiena. RSS dod tikai title+link, body lasāms tikai no `/ta/id/<N>` caur trafilatura, tāpēc `ingest_all()` to neaiztiek (sources.yaml tier 3); skriptu palaiž `scripts/morning_ingest.py` kā vienu no pieciem soļiem, ar roku — tikai atkļūdošanai.

```bash
.venv/Scripts/python.exe scripts/ingest_vestnesis.py [--limit N] [--dry-run] [--max-age-days D]
```

Idempotent: act_id dedup pirms detail-page fetch + content_hash dedup uz insert. Drošs daudzkārtējs palaidumam vienā dienā. Auto raksta `wiki/log-ingest/<gads-mēnesis>.md` ar parakstītāju + politiķu skaitu uz katru aktu.

**Politiķu junction:** patiesais matching notiek caur `match_politicians(body)` — skripts pievieno `documents` rindas ar pilnu junction, tieši kā parastais ingest. Parakstītāju regex (Ministru prezidents, ministri, Valsts prezidents) ekstraktē `I. Uzvārds` formu, bet tā ir tikai indikatīva — junction logika neatkarīga.


## Veci neizskatīti pāri (rutīnas solis 2b, kopš 2026-10-05)

Dienas rinda (`plan_extraction.py --days 2`) redz tikai `scraped_at` logu; pāris (pid, doc), ko logā neapstrādā, izkrīt uz visiem laikiem. Solis **«2b. Veci neizskatīti pāri»** (`src/routine.py::stale_extraction_pairs`) skaita `subject` pārus ar `extracted_at IS NULL`, bez claim, rindas tvērumā, vecākus par vakardienas rutīnas dienas sākumu. Virs `STALE_PAIRS_MAX` (20) rutīna nav pabeigta. Vēstnesis — atsevišķa rinda, tikai informācijai.

- **Iztukšošana:** `.venv/Scripts/python.exe scripts/plan_stale_sweep.py [--include-vestnesis]` → plāns `docs/audits/<datums>-stale-sweep/plan.json` (vienības pa **≤12 dokiem**; >12 dokiem → secīgi gabali); gabala sarakstu izdrukā `scripts/sweep_unit.py <atslēga> <vienība> <gabals> --plan <ceļš>`.
- **Aģenti:** tikai **Opus @claim-extractor**, katram gabalam viens izsaukums ar brīfu [stale-sweep-brief.md](stale-sweep-brief.md).
- **Vēstneša paraksta pāri:** `scripts/stamp_vestnesis_signatures.py` (dry-run → `--write-rollback` → commit → `--apply`) atzīmē tikai paraksta pārus rutīnas aktos (`src/vestnesis_stamp.py`; raksta tikai `extracted_at`, nekad `reviewed_at`).

## Saeimas aktivitāte (nedēļas cikls, kopš 2026-10-06)

Trīs oficiāli avoti papildus balsojumiem; profila Saeimas cilnē bloki «Amati Saeimā», «Uzstāšanās debatēs», «Jautājumi un pieprasījumi». Plāns, lēmumi un zināmie robi: `docs/plans/archive/2026-10-06-saeimas-aktivitate.md`.

| Avots | Tabula | Ko dod |
|---|---|---|
| titania `Saeima{N}_DepWeb_Public` | `saeima_deputy_positions` | frakcija, komisijas, apakškomisijas, Prezidijs, izmeklēšanas komisijas, delegācijas ar datumiem (draudzības grupas NEglabā) |
| data.gov.lv `saeimas-sedes` `-deb` + `-dkp` (CC0) | `saeima_debate_speeches` | kurš runāja par kuru dokumentu, cik ilgi; priekšlikumu runām numurs no vecākpunkta |
| titania `SaeimaLIVS_LmP` | `saeima_questions` + `saeima_question_politicians` | deputātu jautājumi un pieprasījumi, iesniedzēji, adresāti, iznākums (bez atbilžu PDF) |

```bash
.venv/Scripts/python.exe -m scripts.ingest_saeima_activity --what all [--dry-run]
```

- **Exit 1** = STOP (<90 deputātu sarakstā, 0 jautājumu, 0 `-deb` failu) vai avota kļūme — lasi `failure:` rindas. `unmatched:` (parlamentārie sekretāri, bijušie ministri) NAV kļūda; vārdus saskaņo tikai precīzi (T1), `name_forms` automātiski NEpapildina.
- **Nedēļas skrējiens** izlaiž zināmas sēdes, kas vecākas par 30 dienām (`files_skipped_known`); pilns skrējiens ~24 MB.
- **Nekad** nemaina `tracked_politicians.role` (T6) — amatu tabula ir patiesības avots, `role` labo operators ar rollback. Debašu `opinion` NAV nostāja.
- **Sasaukuma maiņa:** seko `SAEIMA_CONVOCATION` — sk. `docs/plans/archive/2026-09-27-15-saeima-sasaukums.md` § Pārslēgšanas diena, 7. solis.

## VID amatpersonu deklarācijas (manuāla, mēneša cikls)

Palaiž reizi mēnesī. Komandas, deklarācijas identitātes noteikums un vārdabrāļu pārbaude pirms ielādes: [vad-declarations.md](vad-declarations.md).

## Video ingest (manuāla plūsma)

Latviešu video debašu un interviju pārveide pozīcijās; produkcijā nekad nav izmantota. Uzstādīšana, 4 fāzes un zināmā diarizācijas robeža: [video-setup.md](video-setup.md).

## Retrofetch backlog

Robi politiķu publiskajā retorikā pirms izsekošanas sākuma. P2 un P3 ir pabeigti ([CHANGELOG arhīvs](../CHANGELOG-arhivs.md) 2026-05-26 un 2026-05-27); atvērts ir tikai P4.

- **P4 — politiķi, kuru izsekošana sākta nesen, un «tumšās zonas» deputāti** (balsojumi ir, bet nav ne analīžu, ne pozīciju, ne X plūsmas, tāpēc pretruna nevar rasties). Konkrētos vārdus izdrukā `scripts/coverage_report.py` ([commands.md](commands.md) § Pārklājuma audits).
- **No balsojumu korpusa nevar secināt, ka kaut kā nav bijis.** «X nekad nav balsojis par Y» no DB nav pierādāms, un apgalvojumu par frakcijas balsojumu vēsturi pārbauda pret darba kārtību, ne tikai pret DB. Skaitli par korpusa pilnīgumu raksti tikai kopā ar datumu un vaicājumu.

### Automatizētā plūsma (`historic-contradictions` workflow)

Viens Workflow izpilda visu ciklu (atrašana → ingest → claims → pretrunas) paralēli nelielai politiķu kopai.

- **Palaišana:** Workflow rīks → `historic-contradictions`, `args = { politicians: ["Vārds Uzvārds", …], since: "2020-01-01", until: "2022-12-31", perPolitician: 12, seedUrls?: {vārds: [url, …]} }`. Katrs politiķis iet neatkarīgi caur discover → ingest → extract → contradict.
- **Avots:** tikai WebSearch discovery (atmina pati arhīvu/meklēšanas ingestu nelieto). `seedUrls` pievieno zināmus URL bez meklēšanas.
- **Atsevišķu URL ingest (manuāli):** `.venv/Scripts/python.exe scripts/ingest_url.py --manifest <items.jsonl>` (rindas `{"url": "...", "politician_id": N}`) vai `--url <URL> --politician-id N`. Iestata vēsturisko `published_at`, dedup pret esošajiem dokumentiem, linkē politiķus. Idempotents, drošs atkārtotai palaišanai. **Ierobežojums: šis ceļš nekad nepārlādē jau esošu URL** — `ingest_one()` uz sakritības atgriež `already_present`, pat nenolasot lapu. Dokumentu pārlādē ar `src.db.insert_document()` un svaigi nolasītu tekstu: tas atjauno rindu uz vietas (sekas — CLAUDE.md § Schema invariants par `scraped_at`). Vispirms izmēri, vai pārlāde kaut ko dod: salīdzini svaigā teksta garumu ar glabāto (2026-08-16 trim nra.lv kandidātiem starpība bija 0 zīmju).
- **Vēsturiskā precizitāte:** claims `stated_at` = raksta `published_at` (NE šodiena) — citādi claim tiek datēts uz ielādes brīdi un pozīciju-maiņas-laikā pretrunu signāls sabrūk.
- **Iznākums:** pretrunu survivors → `confirmed=0` (nepublicēti). Operators pārskata, `UPDATE confirmed=1` paturamos, tad šaurs render: `.venv/Scripts/python.exe -m src.render --only=pretrunas` → `deploy.sh --no-delete`. Workflow pati nerenderē un nedeploy — tas paliek operatoram.
- **Raža mainās:** ministriem/frakciju vadītājiem ir bagāta vēsturiskā pārklāšanās; X-only / oportūnistiskiem kritiķiem bieži nav. "0 rakstu" ir derīgs iznākums — neizdomā atradumus (ROI ~1/2700).

## Saeima skrāpēšana — klusās kļūdas

Balsojumu URL paterni (četri; ņem savienojumu): `scripts/p3_backfill_year_urllib.py::_page_vote_urls`. «0 balsojumu = STOP» un nesasaistītie deputāti: [saeima-tracker.md](../../.claude/agents/saeima-tracker.md) § Failure modes; manifesta svaigums: [saeima-ingest.md](../../.claude/commands/saeima-ingest.md) § audit mode; CLAUDE.md T8.
