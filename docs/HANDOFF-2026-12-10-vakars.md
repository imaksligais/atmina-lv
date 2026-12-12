# HANDOFF 2026-12-10 (vakars) — rutīna 10.12. pabeigta un publicēta

Agrākie atvērtie darbi: [`HANDOFF-2026-12-10.md`](HANDOFF-2026-12-10.md), [`HANDOFF-2026-12-09.md`](HANDOFF-2026-12-09.md).

## Izdarīts
- **Ielāde 5/5**; X pārlādēti 30 konti, ko pirmais skrējiens izlaida (+183 tvīti, `.scratch/ingest/refetch_x_2026-12-10.py`).
- **Saeima 10.12.:** 45 balsojumi (8735–8779), 3744 balsu pozīcijas, jautājumu sēdē 0 balsojumu. Kārtējā sēde turpināsies 17.12.
- **Ekstrakcija:** 164 pozīcijas (#767041–#767204), 61 runātājs; plāns un atgūšana tukši (paliek 4 Vēstneša pāri — ārpus rindas).
- **Pārbaude 2d:** vērtētas 164 no 164; 10 stance labojumi. **2c:** izvērtētas 22 no 30. Rollback `e74fbc6cd`.
- **5. solis:** spriedzes #830–#851 (22); priekšlikumi 15 pieņemti, 18 noraidīti. **6. solis:** piezīmes #931–#936. Abi pārbaudīti ar advisor.
- **3.–4. solis:** 8 mednieki, 165 pozīcijas, 38 no 38 balsotājiem (balsojumi lasīti tematiskā atlasē, ne visa vēsture); 99 noraidīti, no tiem 4 NESKAIDRS. Trīs pretrunas (#82 un #84 publicētas, #83 paliek `confirmed=0`), visas `minor_shift`, pēc `@devils-advocate`:
  - #82 Jurēvics, Kanana Višvanata pilsonība; #83 Staņēvičs, mācības Hārvardā; #84 Judins, īpašnieka piekrišana deklarējoties.
  - #84: vecā puse ir 12.02. tvīts, ielādēts šodien (dok. 179680, #767205, rollback `819c6f128`; 2d to nav vērtējis). `check_contradiction.py --id 84` rāda 3 KĻŪDAS: trīs citātu avoti (tvīti 2131002198301823406, 2129117721291796682 un 09.12. «Facebook» ieraksts) nav DB, un `--id` neredz `extra_sources`. Melnraksts ar avotiem: 0 kļūdu.
- **7.–9. solis:** pārskats #937, wiki sync, attēls `brief_images` 494. Kvalitātes pārbaude: 1. kārta BLOCKED, 4 atradumi (labojumi r1, `7a3a8f48b`); 2. kārta PASS, 0. `check.sh`: 4266 izturēti, 3 izlaisti.
- **Publicēts ar operatora «jā»:** pārskats #937, attēls 494, pretrunas #82 un #84; deploy **42689de4**, attēla varianti 4/4 = 200. `verify_host` pirmajā skrējienā tūlīt pēc deploy 8/9 (kritusī pārbaude nav pierakstīta), otrajā 9/9.
- **Pēc publicēšanas (operatora «jā»):** 8 pretrunu teksti saīsināti, 4 kartītes izlabotas; deploy **40ee3351**, `verify_host` 9/9.

## Nākamais (secībā)
0. No rīta pēc X kontu atbloķēšanas pārlādēt pieminējumus. Īsie teksti pārējām pretrunām: `backlog/agenti-pipeline.md` § Pretrunu teksti par gariem (organizācijas API kredīts beidzas 13.12.).
1. Pēc 79/Lp15 galīgā lasījuma (sēde 17.12.) un 10.12. stenogrammas pārskatīt: Siliņa #767191, Šuvajevs #767193 un Lūse #767187 ↔ balsojums 8739; Šlesers #710931 ↔ 8745 (LPV 8 par, 7 pret) un #758351 ↔ 8758; Kulbergs #763165 ↔ #767086 (vajag LMT dalībnieku sapulces protokolu).

## Operatoram izlemt
- **Pretrunas pārskatīt:** #13 (abas puses nav par vienu jautājumu) un #34 (`direct_contradiction` par stipru).
- Pretruna #83 (Staņēvičs): operators atstāja nepublicētu; der atgriezties, ja atrodas jautājums, uz kuru viņš 9.12. atbildēja.
- **X konti `2.json` un `3.json` joprojām bloķēti** (x.com/account/access). Pieminējumi: 119 atnesti, 9 saglabāti, 148 kļūdas.
- NEEDS_REVIEW paliek 8: #767061 (iekavu piebilde lasāma divējādi), #767109, #767111 (nav zināms, kuri balsojumi), #767113 (adresāti nenosaukti), #767134 (teiciens bez satura), #767136 («šīs» nenosaukts), #767138 (kuru rīcību slavē), #767183 (personiska aizstāvība, varbūt nav pozīcija). Vecākās — 09.12. handoff.
- `role`: Meņģelsone — TV24 atkal raksta «VM parlamentārā sekretāre»; Treija — labklājības ministres padomniece.

## Neizdarīts / defekti
- `check_contradiction.py --id` nevar pārbaudīt pretrunu, kuras citāts nāk no `extra_sources`: tie netiek glabāti.
- Spriedžu priekšlikums #921 (Kasems → Pūpols, filmas ieteikums) atstāts neizlemts.
- #555851 (Šlesers, «airBaltic») stance ir stingrāks par tvītu: avotā atteikuma glābt nav, tāpēc pāris ar #756314 atgriežas medībās. `saeima_votes` 7 piesaistīts 1142/Lp14, kopsavilkums ir par 1248/Lp14.
- `social_fetch_all` = `success`, kaut 30 konti netika ielādēti (otro dienu pēc kārtas; 09.12. handoff 3. punkts). `fetch_mentions` dod `RecursionError` HTTP noildzes ceļā (3 reizes).
- Kasema (202) kursors joprojām 30.04., lai gan viņš 10.12. raksta (redzams dokā 179324); Lipšānam (306) darbojas.
- `audit_saeima_agenda_parity.py --tech` iziet ar kodu 2 (`&actual=1` pie apakšpunktu pieprasījuma → tukša atbilde); paritāti 45/45 apliecina tikai apvalks `.scratch/saeima-2026-12-10/parity_wrap.py`.
- `data/saeima_backfill_sessions.json` mainīts un **nav komitēts**: 10.12. rindai nav UUID, «10 / 17» nav piesaistīts. Pārģenerēt, kad kalendārs rādīs `nr=`.
- Sešiem balsojumiem tēma atšķiras no dokumenta lēmuma (51, 61, 68, 71/Lp15, 30/Lm15 ×2) — vajag partiju ar rollback.
- #767143 bez citāta; LSM (doc 179136) ir burtisks: «"airBaltic" ir valsts nacionālā vērtība, kas jāatbalsta».
