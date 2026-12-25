# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Matcher / atribūcija

> Konsolidēts 2026-08-01 — kolīziju darbs bija izkaisīts pa trim sadaļām. Kodā ievieso vārtus tur `scripts/eval_matcher_collisions.py` (FP≤3, zelts≥1260); slēgtie per-gadījumi dzīvo CHANGELOG § 2026-08-01.

### [OPEN] Stale junction atlikums — 8 X rindas jāizlasa, 545 vecās X saites

- **Web pārmērīts 2026-12-25** ([mērījums](../docs/audits/2026-12-25-sarakstu-parbaude/README.md) § 4): 16 756 doki, 674 rindas, defekti 6 (5 jau `suspect_at`, 1 dzēsta). Pārējās nav defekti; nedzēst uz klasifikatora vārda (T19).
- **X:** izmērīts 2026-11-10 (`docs/audits/2026-11-10-merijumi/` § 1). Atlikums: izlasīt 8 DEFEKTI rindas; 545 vecajām saitēm `suspect_at` vai lasīt.

*Īpašnieks:* operators (lasīšana).

### [OPERATOR] Tvīti ar `@LapinsGirts` pirms 2026-11-21 — piesaistīt kā `mentioned`?

95 citu cilvēku ieraksti ielādēti, pirms viņam (pid 218) bija X konts, un tiem nav saites (kopš tā — 4 no 4). Viņa paša 12 tvīti piesaistīti 2026-12-22. Ekstrakcijas rindu tas nemaina; ieteikums — atstāt. *Īpašnieks:* operators.

Agrākais jautājums par releja kanāla autoriem bez pieminējumu pārejas: 4 849 dokos (2026-12-08) defekts nav parādījies ne reizi.

### [OPERATOR] Junction lomas apgrieztas pārstāstos — `mentioned` runātājs nesasniedz rindu

- **Klase:** `subject` piešķir pēc vārda klātbūtnes, ne runas akta; `reviewed_at` ir per-DOKUMENTS, tāpēc nepareizs `subject` aizver doku arī īstajam runātājam. Īpašnieks kodā: `src/roles.py`. Vispārīgais noteikums NAV ieviests (verdikts A1: labākais variants 93,9 % < 97 %); runātājus atgūst `quoted_speaker.recovery_survey`. Naratīvs: [`docs/audits/2026-10-01-backlog-narativi.md`](../docs/audits/2026-10-01-backlog-narativi.md).
- **Rīks:** `scripts/audit_junction_role_inversion.py` + `/audit-integrity` 15. pārbaude (bāzlīnija 2026-09-25, 90 d: `checked=2635 flagged=270`).
- **Atvērts — atgūšanas partijas** pa ≤12 pāriem no `pending_quoted_mentioned(db, days=90)`, atsevišķi no rutīnas. Mērķi: 76625, 121897, 126730 Rinkēvičs; 71412/71395/71371 Kulbergs; 72401 Rokpelnis + 6 līdziesniedzēji; 125775/125808/125829 Abu Meri; Pujāts (pid 246) 4 doki; 115440 Latkovskis; 80 politiķi, kurus 2026-09-23 pazemināja uz `mentioned`.
- **Atgūšanas aģentam** dod dokumenta ID un liec LASĪT, nekad satura kopsavilkumu. Biežākie tukšie: tas pats citāts citā avotā, neizsekots komentētājs, saturs bez nostājas.
- **Stenogrammu 657 `mentioned` runātāju pāri** (pirms 2026-10-21) — noklusējums: atstāt.

*Īpašnieks:* operators.

### [DEFERRED] Matcher neskenē `title` — plāna 2026-07-27 2. fāze (pilnvārda vārti, loma `mentioned`)

Plāns: `docs/plans/2026-07-27-matcher-koliziju-plans.md` § 5 7. solis; pārējais izpildīts. 2026-09-25: 23 pāri / 22 doki no 3 011 web dokiem, kur vārds ir tikai virsrakstā, nelasīti (doki 4909, 80022, 79087). **Autors virsraksta sākumā («Vārds Uzvārds: …») kopš 2026-12-24 tiek piesaistīts kā `subject`** (`src/matcher.py::_match_author_from_title`; no 93 šādiem virsrakstiem bez jebkādas saites bija 7, trīs jaunākos pirms tam piesaistīja ar roku). Vecos nepiesaista: der tikai doks 29457 (Valainis) un 70307 (Elksniņš, 2021). Atlikušais ir vārds citur virsrakstā. *Trigeris (operators 2026-11-09):* skaits aug virs ~23 pāriem mēnesī. *Īpašnieks:* operators.

### [OPEN] Citētā runātāja joslas atlikums — runātājs bez nominatīva blakus («pauda ministrs»)

`recovery_survey` nepamana runātāju, ja blakus nav uzvārda nominatīvā («pauda ministrs» — Smiltēns doc 131912, pievienots ar roku 2026-10-11). *Trigeris:* otrs gadījums rutīnā. *Īpašnieks:* operators. Bezpersonisko atribūciju veto noraidīts 2026-12-25 (`BACKLOG.md` § Ne-darīt).
