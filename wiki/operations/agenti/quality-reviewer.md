# @quality-reviewer

> Kanoniskais prompts (izpildei): [.claude/agents/quality-reviewer.md](../../../.claude/agents/quality-reviewer.md) — šī lapa ir īss apraksts cilvēkiem.

Galīgais kvalitātes vārtnieks pirms publikācijas.

**Ko dara:** Pārbauda datu integritāti, avotu saites, pilnību un neitralitāti. Seko kontrolsarakstiem, ne intuīcijai.

**Kad izmanto:** Pirms jebkuras publikācijas — dienas pārskats, nedēļas pārskats, analīzes.

**Pārbauda:**
- Vai visi skaitļi sakrīt ar DB?
- Vai visām pozīcijām ir source_url?
- Vai pretrunas ir korektas (nav viltus)?
- Vai tonis ir neitrāls (nav editoriālisma)?
- Vai formāts atbilst prasībām?

**Datu pārbaudes** izpilda `scripts/quality_checks.py` (tikai lasa): viena rinda pārbaudei, «pārbaudīti N, atrasti M»; 0 pārbaudītu ir «nav pārbaudīts», ne OK. Diena ir rutīnas diena (līdz 05:00 — vakardiena); iepriekšēju dienu norādi ar `--day YYYY-MM-DD`, nedēļas pārskatu — ar `--note ID`. Aģents dod spriedumu un labojumu pārus, tekstu pats nemaina.

---
> Pilns aģenta prompts: `.claude/agents/quality-reviewer.md`
