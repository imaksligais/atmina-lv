# claim-extractor — Saeimas sēdes stenogramma pa runātājiem

Plāns un mērījumi: `docs/plans/archive/2026-11-30-stenogrammas-pa-runatajiem.md`. Pakete ir doka ID un runātāju (pid) saraksts no `scripts/plan_transcripts.py`.

1. **Lasi tikai savu runātāju.** Katram pid: `.venv/Scripts/python.exe scripts/plan_transcripts.py --show DOC PID --json`. `passages` ir runātāja paša vārdi; `context` ir sēdes vadītāja bloks — tikai lai saprastu jautājumu, nekad citātam. 14. Saeimai `debate_index` dod `document_nr` un «Par/Pret».
2. **`support` un `quote` — katrs no viena `passages` fragmenta, burtiski, bez izlaidumiem («…»).** Kods to pārbauda (`not_in_speaker_turns`). Ko runātājs nolasa no cita («Citēju …: "…"»), nav viņa citāts un viņa pozīcija.
3. **Komisijas balss, zvērests, procedūra** — `sloti.md` § Komisijas balss.
4. **T2 (viena sēde = viens `source_url`).** Divas pozīcijas vienā tēmā saplūst. Vispirms likumīgi atšķir tēmu; citādi apvieno saderīgās vienā; nesaderīgu sadursmi glabā vienu un otru ziņo orķestratoram ar abiem fragmentiem un darba kārtības punktu.
5. **`stated_at`** kods liek pats = sēdes diena (`sitting_day()`); `document_nr` raksti `reasoning`.
6. **Katram pid sava `save_analysis`** — tukšie ar `empty_doc_ids=[DOC]`. Atteikums vai `silent_dedup` pāri atstāj rindā: izlabo un saglabā vēlreiz; glabāto skaitu salīdzini ar nodomāto. **Pēc `qualifier_dropped`** (stingrāk nekā `glabasana.md`; operators 2026-12-04): pārlasi VISU teikumu `passages`, no kura ņemta stance — ne tikai kodā nosaukto vārdu —, un atskaitē to citē burtiski kopā ar `claim_id` un `qualifiers`. «Nozīme nemainās» bez šī citāta neder; stance labo orķestrators.
7. **Dublikāti ar presi** — `datumi-dublikati.md` (logs aptver sēdes un publicēšanas dienu).
