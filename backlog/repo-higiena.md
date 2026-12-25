# BACKLOG tēmas fails

_Sadalīts no `BACKLOG.md` 2026-08-19 — saturs nemainīts. Statusa tagi, uzturēšanas kontrakts un ienākšanas noteikumi: [`../BACKLOG.md`](../BACKLOG.md) preambula. „§ Ne-darīt" un „§ Atliktais pēc 2026-09-06 verdiktiem" (agrāk „§ Operatora verdikti") paliek galvenajā failā._

## Repo higiēna / kods

### [OPEN] Testu vide pēc 2026-10-29 iekāršanās labojuma — atlikušais (2026-10-29)

Iekāršanos novērsa testu `socketpair` aizvietotājs (`tests/_socketpair_shim.py`) un 3 darbinieki (CHANGELOG 2026-10-29). Atlikušais:
- **`embed_text` autouse aizstājējs testos** — katrs xdist darbinieks ielādē iegulšanas modeli (≈2 GB); aizstājējs ļautu atkal vairāk darbinieku. *Pirms:* atrast testus, kam vajag īsto modeli.
- **Ražošanas kodam tā pati vaina:** jebkurš jauns asyncio cikls (`src/render/_common/og_render.py` caur `sync_playwright()`, `src/ingest.py`, `src/x_pool.py`, `src/social*.py`) var iekārties uz pazudušu loopback savienojumu. Labojums ražošanā = tas pats aizvietotājs, uzstādīts ieejas punktos; vispirms operatora draivera eksperiments (`docs/arhivs/handoffs/HANDOFF-2026-10-29.md` § Testi un vide).
- `pytest-timeout` / `pytest-rerunfailures` — **operators 2026-10-29 atteica** (jaunas atkarības); atgriezties tikai, ja iekāršanās atkārtojas ar aizvietotāju.
- `Page.goto` noildzes testos izlabotas 2026-11-06 (`tests/_browser_env.py`, CHANGELOG). Īstais savienojumu zudums datorā paliek; WAIT vērtības nepalielina. Ja pytest brīdinājumos atkal parādās «Page.goto atkārtots», mēri ar `.scratch/testdiag/goto_variants.py` metodi.

*Īpašnieks:* koda darbs (pirmie divi), operators (draiveris).

### [DEFERRED] «Kurš un kas redzams vietnē» — noteikums bez īpašnieka; paplašināt `src/scope.py` (2026-10-11)

1. solis izdarīts 2026-12-22: `PUBLIC_OPPONENT_WHERE` un sargs `tests/test_inactive_politician_invisible.py` (visa vietne baits baitā vienāda ar neaktīvu politiķi un bez viņa). **2. solis — noteikums vienā vietā ap 20 failos — operators 2026-12-22: pagaidām nē** ([plāns](../docs/plans/2026-12-22-redzamibas-noteikums.md)).
- Ārpus sarga: ja neaktīvs kļūst politiķis ar publicētu pretrunu, tās lapa paliek (uz to saista pārskati), bet saite uz profilu būs mirusi — `check_output` to pieķers; tad izlem, ko lapā rādīt.

*Trigeris:* sargs nokrīt vai parādās jauna `relationship_type` vērtība. *Īpašnieks:* koda darbs.

### [FIX] Koda sīkumi, kas nav steidzami (2026-10-11 … 2026-12-08)

- `src/briefs.py` nedēļas loga kortežs būvēts divreiz, divi pretrunu skaita palīgi dala SQL.
- Vārtu aklās zonas: promptu vārts neķer `strftime('%Y-%m-%d', col) = ?` un `substr(col,1,10) = ?`; `tests/test_timestamp_timezone_gate.py` neredz `:vārds` parametrus, daļu `BETWEEN`, `sql +=` un komatu JOIN; audita 3. vārti dec. → jan. iziet ar 2 un maldinošu padomu; garumzīmju vārti noraidīja pareizu īsu teikumu bez garumzīmēm (#11270); `search_index.py` ~160 `parties` vaicājumam nav aizsarga.
- `check.sh` 10-19 divreiz atstāja `.git/index.lock` — ja atkārtojas, meklēt, kurš tests sauc `git`.

*Trigeris:* nākamā koda sesija šajos failos. Pierādījumi: [`docs/audits/2026-10-11-arhitekturas-parskats.md`](../docs/audits/2026-10-11-arhitekturas-parskats.md) § 9. *Īpašnieks:* koda darbs.

### [OPEN] Svaigā klonā `check.sh` krīt bez `data/atmina.db` (2026-10-11)

Dokumentācija to godīgi pasaka (README, CONTRIBUTING, dev-setup), un līdzautora vārti ir `ruff` + `pytest`. *Rīcība:* ja DB nav, `check.sh` rendera un `check_output` soļus izlaiž ar skaļu paziņojumu (~6 rindas). *Trigeris:* pirmais ārējais līdzautors. *Īpašnieks:* koda darbs.

### [OPEN] 2026-11-07 koda pārskata atlikums — drošība, atkarības, mirušais kods (2026-11-07)

Pilns saraksts ar `file:line`: [`docs/audits/2026-11-07-koda-parskats/README.md`](../docs/audits/2026-11-07-koda-parskats/README.md). Atlikušais:
- **KNAB partiju finanses:** dati atjaunoti 25.12.2026. ([audits](../docs/audits/2026-12-25-finanses.md)). Atlicis: partiju lapās summa parādās tikai tām partijām, kuru nosaukums KNAB sakrīt burtiski (`src/render/parties.py`, ZZS un LZP). *Īpašnieks:* operators.
- **Mirušais kods:** (11 nelasītie `KNOWN_KEYS` vārdi izņemti 2026-12-25) matcher uzvārdu rezerves ceļš, KNAB HTML ceļš, `og-image.png`, lieki DB indeksi.
- **`requirements.lock`** neapraksta venv (102 no 217 neatbilda), neviens to nelasa — ģenerēt kā soli vai dzēst.
- `src/social_agent` paliek: to importē trīs `scripts/oneoff-content/` skripti un `tests/test_contradiction_labels.py`.

*Trigeris:* nākamā koda sesija.

### [OPERATOR] Atbalsta lapa — skaitļi atjaunojami ar roku, divi teksti jāsaskaņo (2026-12-11)

- Saņemtā summa un mēnesis stāv `templates/_support_facts.html.j2` un paši nemainās (lapā oktobris un novembris) — decembra summa janvāra sākumā.
- Patreon «About» min «serverus un datu glabāšanu», bet mitināšana ir bez maksas; `docs/data-policy.md` § 4 un § 12 jāsaskaņo ar «Par mums».
- PVN: gala summa Patreon apmaksas solī nav redzēta, tāpēc lapā «var pieskaitīt».
- Klikšķus uz atbalsta pogu nekas neskaita; ja vajag — `data-umami-event` un teikums privātuma sadaļā.

Pārskats: [`docs/audits/2026-12-10-fable-parskats/README.md`](../docs/audits/2026-12-10-fable-parskats/README.md). *Īpašnieks:* operators.

### [OPERATOR] DMARC `p=quarantine` → `p=reject` (atļauts kopš 2026-11-03)

`_dmarc.atmina.lv` 2026-12-08 atbild ar `p=quarantine` (2. solis 2026-10-20). *Trigeris:* tīri pārskati kopš 2. soļa. *Rīcība:* izskatīt DMARC pārskatus, tad panelī pāriet uz `p=reject` ([cloudflare-security.md](../wiki/operations/cloudflare-security.md) § 3). *Īpašnieks:* operators.

### [OPERATOR] Ārējā DB kopija nekad nav atstājusi šo datoru — vajag mērķi ārpus tā (2026-12-08)

*Pierādījums:* `logs` 2026-12-08 — 14 no 14 `db_backup` rindām ir `dest_kind: local`, jaunākā 2026-12-08 (`SELECT COUNT(*), MAX(timestamp) FROM logs WHERE action='db_backup'`); `wiki/operations/db-snapshots.md` § Ārējā kopija kopiju ārpus datora sauc par atvērtu darbu, bet ieraksta te nebija. **Operators 2026-12-21: pagaidām paliek `D:/atmina-backups`** (atsevišķs fizisks disks tajā pašā datorā; sedz diska bojājumu, ne datora zudumu); jautājumu neatkārtot bez jauna iemesla. *Trigeris:* datora zudums (zādzība, ugunsgrēks, barošanas bloks) = zaudēta DB un visas tās kopijas vienlaikus. *Rīcība:* operators izvēlas galamērķi ārpus šī datora; `scripts/backup_db.py` jau atbalsta `BACKUP_DEST=ssh:<alias>:<mape>` (bez tā — `local:<mape>`), tātad vajag tikai SSH mērķi un `.env.backup` ierakstu. *Īpašnieks:* operators.
