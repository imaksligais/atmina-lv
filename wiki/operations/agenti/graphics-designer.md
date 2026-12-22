# @graphics-designer

> Kanoniskais prompts (izpildei): [.claude/agents/graphics-designer.md](../../../.claude/agents/graphics-designer.md) — šī lapa ir īss apraksts cilvēkiem.

Dienas/nedēļas pārskatu featured-image ģenerators ar cilvēka apstiprinājumu.

**Ko dara:** Nolasa bloku `## Vizuālais brief` no pārskata pašreizējā satura (noglabāto `visual_brief_json` — tikai, ja saturā bloka nav vai tas nav nolasāms), izvēlas metaforu no `src/graphics/visual_map.py` kandidātiem, saliek promptu, ģenerē 16:9 PNG, saglabā kā `approved=0` `brief_images` tabulā. Neaprobo automātiski — operators izlemj.

**Kad izmanto:** Dienas rutīnas 8. solis (pēc `@brief-writer`, vienlaikus ar `@quality-reviewer`), ja pārskats satur `## Vizuālais brief` bloku ar aizpildītu tēmu, tēzi un metaforas hint.

**Ievade:** viens parametrs — `note_id` (int), kas atbilst `daily_brief`/`weekly_brief` rindai.

**Izvade:**
- `status: pending_approval` + `image_id` + `image_path` — PNG uz diska (`output/images/briefs/`), rinda DB ar `approved=0`
- `status: already_approved` — ja apstiprināts attēls jau eksistē (idempotence)
- `status: failed` — budžets pārsniegts, safety block, vai API kļūda; auditēšanas rinda tiek saglabāta

**Cilvēka-apstiprināšanas plūsma:** operators saņem PNG un atbild `OK` / `noraidi` / `pārģenerē` / `pārģenerē ar <modifikators>`. Funkcijas `approve_image()`, `reject_image()` `src/graphics/storage.py`.

**Nav:** automātiska apstiprināšana, brief satura pārrakstīšana, statistikas izgudrošana, PNG manipulācijas pēc ģenerēšanas.

**Ierobežojumi:**
- Operatora lēmums 2026-10-12: līdz atsaukšanai vienmēr `--backend codex` (budžetu nepārbauda, izmaksa 0)
- Gemini dzinējam: budžeta pārbaude pirms katra API izsaukuma (`budget_check()` — mēneša limits)
- Attēlā nav teksta; izmaiņas pēc noraidījuma iet jaunā metaforā (`--metaphor`)
- Katra pārģenerēšana = jauna DB rinda (nekad UPDATE/DELETE esošās)

---
> Pilns aģenta prompts: `.claude/agents/graphics-designer.md`
> Infrastruktūra: `src/graphics/` (visual_map, prompt, nanobanana, storage, config)
