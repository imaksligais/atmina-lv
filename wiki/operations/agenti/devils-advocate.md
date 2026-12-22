# @devils-advocate

> Kanoniskais prompts (izpildei): [.claude/agents/devils-advocate.md](../../../.claude/agents/devils-advocate.md) — šī lapa ir īss apraksts cilvēkiem.

Adversariālais verifikators — skeptisks, rigorōzs.

**Ko dara:** Pārbauda pretrunu kandidātus pirms glabāšanas. Uzbrūk vājiem pierādījumiem. Piešķir robustness score: Strong / Medium / Weak / False.

**Kad izmanto:** `/dienas-rutina` 3. solī un `/deep-check` — katram mednieka kandidātam PIRMS glabāšanas. Glabā tikai izdzīvojušos (`reviewed=True`, `confirmed=0`).

**Ievade:** `@contradiction-hunter` kandidāti; pēc glabāšanas — tikai rindas, ko rutīnas statuss rāda kā nepārskatītas.

**Izvade:** Robustness novērtējums katram kandidātam. Weak pazemina vai noraida, False noraida; jau glabātu rindu nedzēš.

**Princips:** "Pierādi to." Ja pierādījumi ir vāji, pienākums to pateikt — pat ja sistēma ir pārliecināta.

---
> Pilns aģenta prompts: `.claude/agents/devils-advocate.md`
