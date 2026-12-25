# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## VAD (declarations)

### [OPEN] VAD: 15. Saeimas «stājoties amatā» deklarācijas — Stērniniekam VID vēl nav publicēta

- **Rīcība (nākamā pārbaude ~2027-01-05):** `scripts/vad_resweep_dryrun.py --pids 257`. 2026-12-22 Jānim Stērniniekam (pid 257) VID meklēšana atdod 0 rindu; pēc uzvārda vien 40, neviena no Saeimas.
- **Ielādēts 2026-12-22:** pa vienai Saeimas deklarācijai pid 256, 278, 291, 293, 294, 298, 299 (`vad_declarations` id 4871–4877; `data/rollback_vad_load_15saeima_2026-12-22.sql`). Vietnē kopš 2026-12-22 (deploy `3f3dda3c`).
- **Neielādē:** Dārznieks NBS, Hiršs NBS, Ignatjevs policijā — vārdabrāļi. **Vajag avotu:** Āboliņš NBS 2010 (CV); Ozoliņš (pid 256) BKSB valdē 2009–2010. Pamatojums: `docs/audits/2026-10-17-vad-jaunie/verdicts_C.md`.
- Pēc izvēles: Dimants (pid 260) — vājākā sasaiste kohortā.

*Īpašnieks:* operators/kods.

### [OPERATOR] NVO maksājumi × VAD deklarācijas — 24 jauno pāru triāža gaida UR izrakstus

Atkārtotais salīdzinājums 2026-08-21: 162 pāri, 24 jauni (`data/NVO/vad_nvo_rejoin_2026-08-21.md`, NEKOMITĒT). Triāžas kontrakts (`data/NVO/vad_nvo_krustojumi_triaza_2026-08-12.md`) prasa UR izrakstus, bez tiem sesija apstātos pirmajā pārī. Atlikts 2026-09-07 (verdikts 52). *Īpašnieks:* operators.

