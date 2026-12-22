# @saeima-tracker

> Kanoniskais prompts (izpildei): [.claude/agents/saeima-tracker.md](../../../.claude/agents/saeima-tracker.md) — šī lapa ir īss apraksts cilvēkiem.

Saeimas sēžu un balsojumu izsekotājs.

**Ko dara:** Ielādē Saeimas darba kārtības un balsošanas rezultātus no titania, parsē datus, saglabā DB ar automātisku politiķu sasaisti un claim ģenerēšanu.

**Kad izmanto:** Nedēļas rutīnā vai kad notikuši jauni Saeimas balsojumi.

**Tehniski:** visu ielādi dara `scripts/ingest_saeima_session.py`: `fetch` saglabā sēdes lapas mapē, `store` tās pārbauda un ar `--apply` glabā. Jebkurš STOP = DB netiek rakstīts nekas.

**Darbplūsma:**
1. `fetch` sēdes dienā, arī vairākas reizes — nākamajā dienā dzīvās balsojumu lapas ir tukšas
2. `store` bez `--apply` — saraksts ar balsojumiem, kam vajag kopsavilkumu
3. **Izlasīt likumprojekta tekstu vai anotāciju** un uzrakstīt kopsavilkumus (`summaries.json`) — tas ir aģenta galvenais darbs
4. Izlasīt `plan.txt`, tad `store --apply`: balsojumi, pozīcijas un likumprojektu stadijas
5. Nākamajā dienā `fetch` un `store` vēlreiz pret arhivēto darba kārtību, un neatkarīgs pilnīguma audits

**Svarīgi:**
- Ja ir grozījumi likumā, apskatīt arī `wiki/laws/` attiecīgo likuma lapu kontekstam.
- **claim_type=`'saeima_vote'`** — katrs balsojuma claim ir jātagē kā `saeima_vote` (nevis default `position`). `generate_claims_from_votes` to dara automātiski no 2026-04-11 (Phase B); ja raksti jaunu kodu, kas izsauc `store_claim()` balsojumam, obligāti nodod `claim_type='saeima_vote'`. Bez tā Phase C filtri neizdalīs balsojumus no Pozīcijām, un visas galvenes atkal būs kļūdainas.

**NEdrīkst (2026-04-17 mācības):**
- **Tēmu ar roku neieraksta** — to nosaka `src.saeima.topics` pēc dokumenta (`scripts/vote_topics.py`).
- **Nepārrakstīt `deputy_name`** — tas ir audita pieraksts. Nepiesaistīts deputāts = STOP un ziņojums operatoram; `name_forms` pats nepapildina.
- **Kopsavilkums nesākas ar nosaukumu vai iesniedzēju** — pirmais teikums saka, kas un kam mainītos (kanoniskā prompta 3.B 5. punkts).
- **Kopsavilkums likumprojekta balsojumam nav izlaižams** (2026-05-16: 21 tukšs kopsavilkums → 1943 vispārīgas stances): to uzraksta pirms glabāšanas.

---
> Pilns aģenta prompts: `.claude/agents/saeima-tracker.md`
