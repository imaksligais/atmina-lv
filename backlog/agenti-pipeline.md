# BACKLOG tēmas fails

_Statusa tagi un uzturēšana: [`BACKLOG.md`](../BACKLOG.md). Noraidītais šajā tēmā: [`ne-darit.md`](ne-darit.md#repo-testi-un-aģenti)._

## Aģenti / pipeline

### [OPEN] Aģentu promptu optimizācija — 2026-12-21 kārta ieviesta; atlikums: pirmie īstie skrējieni

Princips (v4 mērījums, `docs/eval/claim-extractor-prompt-v4-2026-09-30.md`): ieguvumu dod noteikums kodā, ne īsāks teksts. Pilnie vecie teksti: `git show 259020c6b:.claude/agents/saeima-tracker.md` un citi tajā pašā commitā.

1. **Pirmie īstie skrējieni:** rutīna un attēls izdevās 2026-12-22; atlikusi Saeimas sēde ar jaunajiem promptiem. Ja prompts klūp, labo prompta teikumu, ne tikai iznākumu. Saeimas skripts: `backlog/saeima.md` § Dzīvās sēdes ceļš.
2. **Mednieku fakti:** 12 dienās 806 vienreizēji palīgskripti; plāns CLI ap `src/contradiction_check.py::_vote_facts` (balss, frakcijas sadalījums un ķēde tur jau ir; trūkst dokumenta teksta) būtu viens izsaukums.
3. **`quote_end_mismatch`** karogs paliek, ja žurnālista atribūcija sākas ar raidījuma vai pasākuma nosaukumu (18233, 548421).

*Īpašnieks:* operators.

### [DEFERRED] Tvnet maksas ievadi nav atšķirami pēc teksta (2026-11-10)

- **Paywall vārti ieviesti 2026-11-10** (`src.quality.paywall_marker`, CHANGELOG 2026-11-10 (1)). *Atlikums:* tvnet maksas ievadus pēc teksta atšķirt nevar (266 vecie `is_paywall` karogi bez redzama marķiera, 1 doks ar frāzi) — vajadzētu lapas HTML. *Trigeris:* pozīcija no tvnet maksas ievada, ko noķer `@stance-checker`.

*Īpašnieks:* operators. Rīks: `scripts/audit_quote_fidelity.py` (read-only).

### [OPEN] Medību pēdas @contradiction-hunter (07-25 adversārā pārbaude + 08-03 ekstrakcija)

Punkti 1, 7, Smiltēns no 8 un Dombravas 80/P14 pārbaudīti `/deep-check` 2026-12-15 — neviens nav pretruna (iemesli `logs` `contradiction_hunt`, `date='deep-check-2026-12-15'`); 2–5 un 9 izmesti ar 2026-11-09 verdiktu 22. Numuri paliek, jo uz tiem atsaucas verdikti.

6. **Šlesers Rail Baltica interešu leņķis** (2026-08-12) — pretruna 2019↔2026 atspēkota, bet paliek iespējams **interešu stāsts** (ģimenes tranzīta biznesa plāns 2019, doc 85794, pret #17916); nesējs būtu analīze/sintēze, ne pretrunu virsma.
8. **No handoffiem 10-04…10-10 (nav glabāts):** Čulkova par Rosļikova neatgriešanos pret #704157 — pozīcija nav izvilkta; Siliņa / 1380/Lp14 — vai JV atmeta savu 3 % priekšlikumu; sv#1739 (217/Lp14 Nr. 16) — vai tas ir DUS alkohola aizliegums, kas skar Bērziņa #532031.
10. **No 24.11. (nav glabāts, tikai pēda):** Šlesera 709/Lp14 saturs nav izlasīts. (Šuvajeva 742/Lp14 izlasīts 2026-12-22: pretrunas nav.)
11. **Smiltēns un Stambulas konvencija (2026-12-15):** Velps 06.09. (#709114) raksta, ka Smiltēns TV24 «Cīņa par Latviju» 06.09.2026. teicis, ka neatbalstīs denonsēšanu; 30.10.2025. viņš balsoja «Par» izstāšanos (#92471). Tas ir konkurenta atstāsts — vajag raidījuma ierakstu.

*Īpašnieks:* operators — kurš punkts iet `/deep-check`, kurš uz analīzi, kurš tiek izmests.

### [OPEN] `find_inversions` — tvērums ekstrakcijas rindā un audita 15. pārbaudē

Aklā zona (`mentioned` bez `subject`) izmērīta 2026-12-30 un slēgta: `BACKLOG.md` § Ne-darīt.

- **(b)** Joslā ar subjektu (raža 51 %, [D4](../docs/audits/2026-10-15-d4-atgusana/README.md)) nelasīti palika 60 tvītu un 76 «Vēstneša» pāri.
- **(e)** Rindā nonāk pāri, kur politiķis tikai `mentioned` (doki 131135, 131197, 131200, 131202) — `plan_extraction` tvērums.

*Īpašnieks:* koda darbs.

### [OPEN] Stance šūnas pārskata tabulās garas — divas trešdaļas pārsniedz 30 vārdus

- **Mērījums 2026-12-08:** 14 rutīnas dienās 967 no 1 447 pozīcijām (67 %), mediāna 34 vārdi; vairs neaug. Ekstraktorā ir >45 vārdu robeža (`stance_too_long`), īsāka robeža tur — NĒ (`BACKLOG.md` § Ne-darīt, 2026-08-22).
- **Rīcība (operators 2026-11-09):** risināt pārskata tabulā — īsāka šūna vai izvēršams teksts. *Īpašnieks:* koda darbs nākamajā UI kārtā.

### [OPEN] Pretrunu teksti — kartītes un virsraksts lapā (2026-12-10)
- **Izdarīts:** 10.12. astoņi un 23.12. desmit garākie (`scripts/fix_pretrunas_isi_2026-12-{10,23}.py`). Griesti: `quality-bars.md` § Pretruna. Virs griestiem palikušas 10, visas par dažiem vārdiem (≤74 / ≤60), un #84 ar Judina skaidrojumu (apzināti garš) — vairs nelabo.
- **Plāns un skice gatavi 30.12., gaida operatoru:** balsojuma puse ar iznākumu, frakcijas sadalījumu, pārējiem balsojumiem un to, ko priekšlikums paredzēja. [Plāns](../docs/plans/2026-12-30-balsojuma-kartite.md): kas jāizlemj, kolonnas DB un prasības būvei.

### [OPEN] Pretrunu meklēšana pēc 2026-11-13 — solījumu saraksts, stenogrammu pāri

Stāvoklis un solījumi: [`docs/audits/2026-11-13-pretrunu-faktu-parbaude/README.md`](../docs/audits/2026-11-13-pretrunu-faktu-parbaude/README.md).
- **Pāri, kas gaida stenogrammu vai citu faktu:** [`docs/audits/pretrunu-pari.md`](../docs/audits/pretrunu-pari.md); spriedumu iepriekš nenoteikt.
- **Solījumi, kas gaida balsojumu (17):** 2027. gada budžets (9), Stambulas konvencija (2), Šlesers 717657 un 753244, Jurēvics 615820 un 747518, Indriksone 704104; nekonkrēts — Šlesers 717744. Medības uz pārējiem politiķiem nepaplašina (13.11. kritērijs).
- **Slānis p 0,3–0,4:** 443 pāri, ~1,5 milj. tokenu, sagaidāmi 1–2 kandidāti — operatora lēmums.
- **Mazie:** Jev `in_shortlist` kopsavilkums kopā ar izdzīvojušajiem (08.12.: 779 kandidāti, 484 sarakstā; līdz tam mednieka tvērumu nešaurināt).

*Īpašnieks:* operators (slānis), pārējais — orķestrators.

### [OPEN] Puntulis: #615925 (2026-07-30) pret gaidāmo lēmumu par Nacionālā teātra direktoru (2026-12-01)

Jūlijā Puntulis apturēja projektu «līdz galīgā tiesas nolēmuma spēkā stāšanās brīdim» (#615925); par apsūdzēto teātra direktoru 02.12. saka, ka lēmumu nepieņems steigā (#758754; fons — doc 176482). Punkts bija handoffos 01.–05.12. un pēc tam izkrita. *Trigeris:* Kultūras ministrijas lēmums par direktora palikšanu amatā. *Rīcība:* pretrunu pārbaude #615925 pret jauno pozīciju caur `@contradiction-hunter` un `@devils-advocate`; līdz lēmumam pāra nav. *Īpašnieks:* orķestrators.

