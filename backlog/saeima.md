# BACKLOG tēmas fails

_Statusa tagi un uzturēšana: [`BACKLOG.md`](../BACKLOG.md). Noraidītais šajā tēmā: [`ne-darit.md`](ne-darit.md#saeima)._

## Saeima

### [DEFERRED] `saeima_votes.parent_vote_id` — priekšlikuma balsojuma sasaiste ar bāzes balsojumu

Priekšlikumu balsojumi jau ienāk caur agendas URL apvienību: `SELECT COUNT(*) FROM saeima_votes WHERE motif LIKE 'Par priekšlikumu Nr%'` → **2 560** (2026-12-22). Trūkst tikai sasaistes: kolonnas `parent_vote_id` nav. Vērtība — priekšlikumos redzama spriedze, ko vienprātīgs bāzes likuma balsojums slēpj.

*Trigeris:* pirmā publikācija, kurai vajag priekšlikumu ķēdi. *Rīcība:* kolonna + aizpildīšana pēc `document_nr` un lasījuma. *Īpašnieks:* operators. Pierādījumi: `docs/audits/2026-09-25-backlog-triaza/triage_avoti-saeima-ui.md`.

### [OPEN] Dienas no iesniegšanas līdz likumam pa komisijām (komisiju dati dzīvajā kopš 2026-12-29)

- **Ir DB:** atbildīgā komisija 494 dokumentiem, referents 491 (97 deputāti), 485 termiņi, iesniegšanas diena visiem 749. Lapās: filtrs, fakti un sadaļa «Komisijas» (`saeima.html`).
- **Termiņi** ir likumprojektu lapā («Vēl var ierosināt izmaiņas», CHANGELOG 2026-12-29 (4)); atsevišķu lapu operators nevēlas.
- **Rīcība:** 283 likumi, vidēji 113 dienas; starp tiem ir pārņemtie projekti, tāpēc vispirms izlem, no kuras dienas skaita, tad skice. Atsevišķas komisiju lapas noraidītas (CHANGELOG 2026-12-29 (5)). *Īpašnieks:* operators (izvēle).
- **Uzturēšana:** termiņus pārlasa reizi mēnesī (`wiki/operations/saeima-bills.md` § Trūkstošo papildināšana) un pirms `saeima.html` vai `likumprojekti.html` publicēšanas, ja lasījums vecāks par dažām dienām; komisiju sastāvu — pret saeima.lv ierakstiem «Līdz šobrīd» (`data/saeima15_amati.yaml`).

### [DEFERRED] Komisiju balsojumu ievilkšana — jauns datu avots (operatora lēmums 2026-08-20)

- **Problēma:** komisiju balsojumi nefiksējas nekur (piem., Čulkovas «pret» airBaltic likumprojektam Budžeta komisijā 19.08.) — tā nav retorika (`position` neder) un nav plenārsēde (`saeima_vote` neder).
- **Rīcība:** izpētīt avotus (komisiju protokoli/audio saeima.lv, mediju reportāžas) un datu modeli — jauna `claim_type` vērtība vai atsevišķa tabula ar savu provenance ķēdi; NEjaukt ar `saeima_vote` (inv. #4b ir plenārsēdes balsis). Dizains pirms koda, ar plāna dokumentu.
- **Trigeris (operators 2026-11-09):** pēc tam, kad strādā stenogrammu ieguve pa runātājiem (`backlog/avoti.md`); līdz tam atlikts.
- **Lēmuma īpašnieks:** operators (avota izvēle + apjoms).

### [OPEN] Komisiju priekšlikumu tabulas netiek ievāktas — deputātu iesniegtie grozījumi nav redzami

- **Problēma:** deputāta iesniegts likumprojekta priekšlikums ir viņa paša rīcība ar primāro avotu (titania priekšlikumu tabula), bet sistēma šīs tabulas neievāc vispār (`documents` ar `titania.saeima.lv` — 0 rindu līdz 2026-10-26). Plenārsēdē balsotie priekšlikumi ienāk kā `saeima_vote`; komisijā noraidītie nekur. Pierādījums: Kulberga priekšlikums Nr. 52 (56/Lp14, 3. lasījums, «Neatbalstīts») publiski parādījās X ierakstā 2026-10-25, DB tā nebija; ar roku pievienots doc #142937 + pozīcija #747525 (`data/rollback/2026-10/rollback_kulbergs_priekslikums_52_2026-10-26.sql`). 2026-10-26 pēc tam: Kulberga TUA priekšlikumi Nr. 61, 63, 64, 108 konsolidēti #747525, Nr. 67 + 156 (fiksētais nodoklis) — #747526; Nr. 150, 155 (gadu nomaiņa) apzināti neglabāti (`data/rollback/2026-10/rollback_kulbergs_priekslikumi_pakete_2026-10-26.sql`). Citu deputātu priekšlikumi šajā tabulā nav glabāti.
- **Rīcība:** izlemt avotu (titania `*_3.pdf` / `*_2.pdf` pēc `document_nr`) un formu: `position` ar iesniedzēju kā `opponent_id` (kā #747525) vai atsevišķa tabula. Uzmanies: PDF teksta izvilkumā ailes sajaucas — lēmumu («Atbalstīts»/«Neatbalstīts») sasaiste ar priekšlikuma numuru jāņem no ailes pozīcijām, ne no teksta secības; 189 lpp. tabulai matcher NEskrien (T1/T13).
- **Trigeris (operators 2026-11-09):** atlikts, līdz strādā stenogrammu ieguve; atsevišķu publisku atradumu līdz tam pievieno ar roku (kā #747525). **Īpašnieks:** operators (apjoms).

### [OPEN] Likumu lapas jāpārlasa, kad beidzas nolasītā redakcija — nākamā Būvniecības likums 08.01.2027.

- **Izdarīts 01.01.2027.:** 14 lapas, kuru redakcija beidzās 30. vai 31.12., pārrakstītas pēc jaunā teksta un neatkarīgi pārlasītas.
- **Nākamās:** Būvniecības likums (līdz 07.01.), Atkritumu apsaimniekošanas likums (31.01.), tad 31.03.: Civilprocesa, Izglītības, iedzīvotāju ienākuma nodoklis, VSAOI. Statuss `print_routine` nosauc lapas, kurām termiņš pagājis.
- **Ja pieņem 115/Lp15** (neapliekamais minimums paliek 550 eiro, atvieglojums par apgādājamo 300): uzreiz labo `par-iedzivotaju-ienakuma-nodokli`, kur tagad ir 570 un 250.
- **Rīcība:** `scripts/check_law_pages.py --fetch <lapa>` (1 context.dev kredīts); pazudis citāts parāda novecojušu teikumu, bet jāizlasa arī pārējie. Vairāk par 50 lapām — operatora «jā». *Īpašnieks:* sesija pēc datuma.

### [DEFERRED] 1 109 vecajiem 14. Saeimas likumprojektiem ir balsojumi, bet nav lapas

- **Problēma:** likumu lapās redzami tikai projekti, kam ir `saeima_bills` rinda; pirms 2026. gada pavasara skatītajiem tās nav (`SELECT COUNT(DISTINCT document_nr) FROM saeima_votes v WHERE document_nr GLOB '*/Lp*' AND NOT EXISTS (SELECT 1 FROM saeima_bills b WHERE b.document_nr = v.document_nr)` → 1 109). Tāpēc «Likumprojekti» likuma lapā nav pilna vēsture, un lapa to pasaka.
- **Rīcība:** nolasīt titania lapas (~2 200 pieprasījumu), izveidot rindas, posmus un aprakstus. *Trigeris:* operators grib pilnu likuma vēsturi. *Īpašnieks:* operators (apjoms).

### [OPEN] Dzīvās sēdes ceļš — pirmā pārbaude ar `ingest_saeima_session.py` 2027. gadā

Kodā labots, dzīvā sēdē nav redzēts (pēdējā sēde 17.12.2026.; ziemas sesija sākas 04.01., doks 187105, pirmās sēdes datums nav zināms). Pirmajā dzīvajā sēdē pārbaudīt:
- **vispirms pārģenerē manifestu** (`data/saeima_backfill_sessions.json` ir no 18.12.2026.); gadu mijas kļūda auditā izlabota 2027-01-01 (decembra sēde, kas turpinās janvārī);
- `audit_saeima_agenda_parity.py --tech` ar sēdes ID, kurā ir domuzīmes (17.11. krita ar exit 2), un `getTechDKP` ar `&actual=1` (10.12. un 17.12. atbildēja tukšu; `tech_dkp_url()` labots 21.12.);
- dzīvās lapas rezultāta etiķeti `Voting?ReadForm&parentID=` un iesniedzējus «pi»;
- **pārbalsotos balsojumus:** 17.12. dzīvā paritāte rādīja 162/162, bet `nr=` darba kārtībā bija 164. Paritāti vienmēr atkārto pret `nr=` darba kārtību, tiklīdz UUID ir zināms.

*Īpašnieks:* sesija pirmajā sēdē ar balsojumiem.

### [OPEN] Saeimas balsojumu tēmas — partijas pabeigtas 2026-11-11; atlikums ielādē

Visas partijas piemērotas (lēmums 2 746 no 2 750 dokumentiem; bez lēmuma tikai 4 budžeta likumi — operatora lēmums 2026-11-04). Dizains: [spec](../docs/superpowers/specs/2026-10-21-saeimas-balsojumu-temas-design.md); skaitļi un rollback: `data/saeima_topic_gold/BATCH_LOG.md`; precedenti: `RUBRIKA.md` turpat. Paliek:
- **Jev ielādē kļūdās nodokļu likumprojektiem** (33 no 110; vienas nozares PVN, akcīze, IIN atvieglojums → «Budžets un finanses») — bieži ar pārliecību ≥ 0,9. *Rīcība:* tādus ielādē likt `pending`, ne `auto`, un dot Jev anotācijas tekstu — operatora lēmums.
- **2609 un 6686** piesaistīti 2026-12-23 (698/Lp14, 1095/Lp14); to tēma palika «Valsts pārvalde», citiem abu likumprojektu balsojumiem ir cita.
- **35. tēmas sekas:** aliasi «Ekonomika»/«Inovācijas» ved uz jauno tēmu, tāpēc atkārtota ekstrakcija dokumentam ar «Budžets un finanses» pozīciju rada otru ierakstu (T2).
- 17 dokumentu `TUKŠS` kopsavilkumi ir patiesi — labot tikai ar iemeslu.

Tēmu partijas nelaid rutīnas dienā pirms pārskata: skelets grupē pēc tēmas; pēc partijas vajag pilnu renderu. *Īpašnieks:* koda darbs pēc operatora «jā».

