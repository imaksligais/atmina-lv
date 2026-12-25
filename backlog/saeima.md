# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Saeima

### [DEFERRED] `saeima_votes.parent_vote_id` — priekšlikuma balsojuma sasaiste ar bāzes balsojumu

Priekšlikumu balsojumi jau ienāk caur agendas URL apvienību: `SELECT COUNT(*) FROM saeima_votes WHERE motif LIKE 'Par priekšlikumu Nr%'` → **2 560** (2026-12-22). Trūkst tikai sasaistes: kolonnas `parent_vote_id` nav. Vērtība — priekšlikumos redzama spriedze, ko vienprātīgs bāzes likuma balsojums slēpj.

*Trigeris:* pirmā publikācija, kurai vajag priekšlikumu ķēdi. *Rīcība:* kolonna + aizpildīšana pēc `document_nr` un lasījuma. *Īpašnieks:* operators. Pierādījumi: `docs/audits/2026-09-25-backlog-triaza/triage_avoti-saeima-ui.md`.

### [DEFERRED] Komisiju balsojumu ievilkšana — jauns datu avots (operatora lēmums 2026-08-20)

- **Problēma:** komisiju balsojumi nefiksējas nekur (piem., Čulkovas «pret» airBaltic likumprojektam Budžeta komisijā 19.08.) — tā nav retorika (`position` neder) un nav plenārsēde (`saeima_vote` neder).
- **Rīcība:** izpētīt avotus (komisiju protokoli/audio saeima.lv, mediju reportāžas) un datu modeli — jauna `claim_type` vērtība vai atsevišķa tabula ar savu provenance ķēdi; NEjaukt ar `saeima_vote` (inv. #4b ir plenārsēdes balsis). Dizains pirms koda, ar plāna dokumentu.
- **Trigeris (operators 2026-11-09):** pēc tam, kad strādā stenogrammu ieguve pa runātājiem (`backlog/avoti.md`); līdz tam atlikts.
- **Lēmuma īpašnieks:** operators (avota izvēle + apjoms).

### [OPEN] Komisiju priekšlikumu tabulas netiek ievāktas — deputātu iesniegtie grozījumi nav redzami

- **Problēma:** deputāta iesniegts likumprojekta priekšlikums ir viņa paša rīcība ar primāro avotu (titania priekšlikumu tabula), bet sistēma šīs tabulas neievāc vispār (`documents` ar `titania.saeima.lv` — 0 rindu līdz 2026-10-26). Plenārsēdē balsotie priekšlikumi ienāk kā `saeima_vote`; komisijā noraidītie nekur. Pierādījums: Kulberga priekšlikums Nr. 52 (56/Lp14, 3. lasījums, «Neatbalstīts») publiski parādījās X ierakstā 2026-10-25, DB tā nebija; ar roku pievienots doc #142937 + pozīcija #747525 (`data/rollback_kulbergs_priekslikums_52_2026-10-26.sql`). 2026-10-26 pēc tam: Kulberga TUA priekšlikumi Nr. 61, 63, 64, 108 konsolidēti #747525, Nr. 67 + 156 (fiksētais nodoklis) — #747526; Nr. 150, 155 (gadu nomaiņa) apzināti neglabāti (`data/rollback_kulbergs_priekslikumi_pakete_2026-10-26.sql`). Citu deputātu priekšlikumi šajā tabulā nav glabāti.
- **Rīcība:** izlemt avotu (titania `*_3.pdf` / `*_2.pdf` pēc `document_nr`) un formu: `position` ar iesniedzēju kā `opponent_id` (kā #747525) vai atsevišķa tabula. Uzmanies: PDF teksta izvilkumā ailes sajaucas — lēmumu («Atbalstīts»/«Neatbalstīts») sasaiste ar priekšlikuma numuru jāņem no ailes pozīcijām, ne no teksta secības; 189 lpp. tabulai matcher NEskrien (T1/T13).
- **Trigeris (operators 2026-11-09):** atlikts, līdz strādā stenogrammu ieguve; atsevišķu publisku atradumu līdz tam pievieno ar roku (kā #747525). **Īpašnieks:** operators (apjoms).

### [OPEN] Dzīvās sēdes ceļš — pirmā pārbaude ar `ingest_saeima_session.py` 2027. gadā

Kodā labots, dzīvā sēdē nav redzēts (pēdējā sēde 17.12.2026.). Pirmajā dzīvajā sēdē pārbaudīt:
- `audit_saeima_agenda_parity.py --tech` ar sēdes ID, kurā ir domuzīmes (17.11. krita ar exit 2), un `getTechDKP` ar `&actual=1` (10.12. un 17.12. atbildēja tukšu; `tech_dkp_url()` labots 21.12.);
- dzīvās lapas rezultāta etiķeti `Voting?ReadForm&parentID=` un iesniedzējus «pi»;
- **pārbalsotos balsojumus:** 17.12. dzīvā paritāte rādīja 162/162, bet `nr=` darba kārtībā bija 164. Paritāti vienmēr atkārto pret `nr=` darba kārtību, tiklīdz UUID ir zināms.

*Īpašnieks:* sesija pirmajā sēdē ar balsojumiem.

### [OPEN] Saeimas balsojumu tēmas — partijas pabeigtas 2026-11-11; atlikums ielādē

Visas partijas piemērotas (lēmums 2 746 no 2 750 dokumentiem; bez lēmuma tikai 4 budžeta likumi — operatora lēmums 2026-11-04). Dizains: [spec](../docs/superpowers/specs/2026-10-21-saeimas-balsojumu-temas-design.md); skaitļi un rollback: `data/saeima_topic_gold/BATCH_LOG.md`; precedenti: `RUBRIKA.md` turpat. Paliek:
- **Jev ielādē kļūdās nodokļu likumprojektiem** (33 no 110; vienas nozares PVN, akcīze, IIN atvieglojums → «Budžets un finanses») un Kārtības rullim (267, 975/Lp14), bieži ar pārliecību ≥ 0,9. *Rīcība:* tādus ielādē likt `pending`, ne `auto`, un dot Jev anotācijas tekstu — operatora lēmums.
- **2609 un 6686** piesaistīti 2026-12-23 (698/Lp14, 1095/Lp14); to tēma palika «Valsts pārvalde», citiem abu likumprojektu balsojumiem ir cita.
- **35. tēmas sekas:** aliasi «Ekonomika»/«Inovācijas» ved uz jauno tēmu, tāpēc atkārtota ekstrakcija dokumentam ar «Budžets un finanses» pozīciju rada otru ierakstu (T2).
- 17 dokumentu `TUKŠS` kopsavilkumi ir patiesi — labot tikai ar iemeslu.

Tēmu partijas nelaid rutīnas dienā pirms pārskata: skelets grupē pēc tēmas; pēc partijas vajag pilnu renderu. *Īpašnieks:* koda darbs pēc operatora «jā».

