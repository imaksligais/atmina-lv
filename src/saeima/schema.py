"""Saeima DDL — table init for sessions, votes, individual votes, agenda items, bills,
activity (deputy positions, debate speeches, questions).

F4.2 izvilkts no src/saeima.py. Divas idempotentas funkcijas, kas izveido visu
Saeimas datu modeli (sessions / agenda_items / votes / individual_votes /
bills / bill_stages / bill_politicians + indeksi). Atdalītas tāpēc, ka Phase 1A
bills atveda jaunu init pasi, ko ne visi vēsturiskie skripti vēlas izsaukt
kopā ar vote-only setup-u.

Saskaņā ar F2 (schema.sql carve-out) loģiku — Saeimas DDL paliek Python pusē,
ne `src/schema.sql`, jo `init_saeima_bills` satur `ALTER TABLE ADD COLUMN IF
NOT EXISTS` pattern, ko sqlite < 3.35 neatbalsta. Tas pats arguments kā vec0
virtual tables un brief_images columns, sk. wiki/CHANGELOG 2026-04-29 § Fāze 2.
"""

from src.db import get_db


def init_saeima_tables(db_path: str | None = None) -> None:
    """Create Saeima-specific tables if they don't exist."""
    db = get_db(db_path)
    db.executescript("""
        -- Laika zona: created_at = UTC (shēmas noklusējums).
        CREATE TABLE IF NOT EXISTS saeima_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            date TEXT,
            title TEXT,
            url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Laika zona: created_at = UTC (shēmas noklusējums).
        CREATE TABLE IF NOT EXISTS saeima_agenda_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_db_id INTEGER REFERENCES saeima_sessions(id),
            item_number INTEGER,
            title TEXT NOT NULL,
            document_nr TEXT,
            document_nrs TEXT,
            commission TEXT,
            submitter TEXT,
            result TEXT,
            vote_summary TEXT,
            document_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Laika zona: created_at = LV (raksta now_lv() — src/saeima/votes.py::store_vote).
        -- vote_date/vote_time ir sēdes laiks no titania, ne ieraksta laiks.
        CREATE TABLE IF NOT EXISTS saeima_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agenda_item_id INTEGER REFERENCES saeima_agenda_items(id),
            motif TEXT NOT NULL,
            vote_date TEXT,
            vote_time TEXT,
            total_par INTEGER DEFAULT 0,
            total_pret INTEGER DEFAULT 0,
            total_atturas INTEGER DEFAULT 0,
            total_nebalso INTEGER DEFAULT 0,
            result TEXT,
            -- Provenance of `result` (2026-08-18). Domēns:
            --   'agenda_label' = BURTISKA avota etiķete — darba kārtības punkta
            --                    `drawDKP_*(...)` 9. arguments (`<b>…</b>`), vai
            --                    renderētās balsojuma lapas etiķete. Citāts, ne
            --                    mūsu secinājums.
            --   'computed'     = aprēķināts no skaitļiem (klātesošo vairākums;
            --                    `total_nebalso` NAV saucējā).
            --   NULL           = izcelsme nezināma vai apgalvojuma nav vispār.
            -- Kāpēc: līdz šim `result` bija jauktas izcelsmes lauks bez kolonnas,
            -- kas to šķirtu, tāpēc neviena vērtība nebija citējama kā avota vārds
            -- (BACKLOG § Saeima). Vēsturiskās rindas paliek NULL — izcelsmi
            -- neuzminam.
            result_source TEXT
                CHECK (result_source IN ('agenda_label', 'computed')),
            url TEXT UNIQUE,
            summary TEXT,
            document_nr TEXT,
            document_url TEXT,
            topic TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Laika zona: created_at = LV (raksta now_lv() — src/saeima/votes.py::store_vote).
        CREATE TABLE IF NOT EXISTS saeima_individual_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vote_id INTEGER REFERENCES saeima_votes(id),
            deputy_name TEXT NOT NULL,
            faction TEXT,
            vote TEXT NOT NULL,
            politician_id INTEGER REFERENCES tracked_politicians(id),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Saeimas aktivitāte (2026-10-06, docs/plans/archive/2026-10-06-saeimas-aktivitate.md).
        -- Raksta TIKAI src/saeima/activity.py. politician_id NULL = deputāts nav
        -- precīzi saskaņots (rinda tik un tā glabājas; vārds iet `failures`).

        -- Laika zona: created_at = UTC (shēmas noklusējums).
        -- date_from/date_to = ISO datums no titania profila; date_to NULL = amats
        -- turpinās. level: 2 frakcija, 3 komisija, 4 Prezidijs, 5 apakškomisija,
        -- 6 delegācija, 10 mandāts, 11 izmeklēšanas komisija (DG* neglabā).
        CREATE TABLE IF NOT EXISTS saeima_deputy_positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            convocation INTEGER NOT NULL,
            politician_id INTEGER REFERENCES tracked_politicians(id),
            deputy_unid TEXT NOT NULL,
            deputy_name TEXT NOT NULL,
            level TEXT NOT NULL,
            body TEXT NOT NULL,
            position TEXT NOT NULL,
            date_from TEXT NOT NULL,
            date_to TEXT,
            source_url TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(convocation, deputy_unid, level, body, position, date_from)
        );

        -- Laika zona: created_at = UTC (shēmas noklusējums).
        -- faction TIKAI caur src.saeima.votes.normalize_faction() (T6 2. secinājums).
        -- document_nr TEXT bez bill_id (Data Contract #12).
        -- session_date = ISO sēdes datums (`DKDATE` no blakus `-dkp.xml`) — sēdes
        -- pirmā diena; turpinājuma sēdē runa var būt vēlākā dienā (CONTINUE_DATES).
        CREATE TABLE IF NOT EXISTS saeima_debate_speeches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            convocation INTEGER NOT NULL,
            session_name TEXT,
            session_date TEXT,
            dkp_id TEXT NOT NULL,
            dkp_seq TEXT,
            document_nr TEXT,
            item_title TEXT,
            speaker_order INTEGER NOT NULL,
            politician_id INTEGER REFERENCES tracked_politicians(id),
            speaker_name TEXT NOT NULL,
            faction TEXT,
            duration_sec INTEGER,
            info TEXT,
            opinion TEXT,
            source_url TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(session_name, dkp_id, speaker_order)
        );

        -- Laika zona: created_at = UTC (shēmas noklusējums).
        -- submitted_date = ISO datums no titania.
        CREATE TABLE IF NOT EXISTS saeima_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            convocation INTEGER NOT NULL,
            doc_nr TEXT UNIQUE NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('jautajums', 'pieprasijums')),
            title TEXT,
            status TEXT,
            submitted_date TEXT,
            result TEXT,
            unid TEXT,
            source_url TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Laika zona: created_at = UTC (shēmas noklusējums).
        CREATE TABLE IF NOT EXISTS saeima_question_politicians (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL REFERENCES saeima_questions(id),
            politician_id INTEGER NOT NULL REFERENCES tracked_politicians(id),
            role TEXT NOT NULL CHECK (role IN ('submitter', 'addressee')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(question_id, politician_id, role)
        );

        CREATE INDEX IF NOT EXISTS idx_deputy_positions_politician
            ON saeima_deputy_positions(politician_id);
        CREATE INDEX IF NOT EXISTS idx_debate_speeches_politician
            ON saeima_debate_speeches(politician_id);
        CREATE INDEX IF NOT EXISTS idx_debate_speeches_document_nr
            ON saeima_debate_speeches(document_nr);
        CREATE INDEX IF NOT EXISTS idx_question_politicians_question
            ON saeima_question_politicians(question_id);
        CREATE INDEX IF NOT EXISTS idx_question_politicians_politician
            ON saeima_question_politicians(politician_id);

        CREATE INDEX IF NOT EXISTS idx_saeima_sessions_date
            ON saeima_sessions(date);
        CREATE INDEX IF NOT EXISTS idx_saeima_votes_date
            ON saeima_votes(vote_date);
        CREATE INDEX IF NOT EXISTS idx_saeima_indiv_politician
            ON saeima_individual_votes(politician_id);
        CREATE INDEX IF NOT EXISTS idx_saeima_indiv_vote_id
            ON saeima_individual_votes(vote_id);

        -- Laika zona: decided_at/created_at = UTC (datetime('now')); applied_at = UTC
        -- ar milisekundēm (strftime('%Y-%m-%d %H:%M:%f','now'), raksta src/saeima/topics.py).
        -- Spec 2026-10-21: tikai pievieno; aktuālais lēmums = lielākais id
        -- dokumentam ar review_status != 'rejected'.
        CREATE TABLE IF NOT EXISTS saeima_document_topics (
            id INTEGER PRIMARY KEY,
            document_key TEXT NOT NULL,
            document_nr_raw TEXT,
            topic TEXT NOT NULL,
            method TEXT NOT NULL CHECK (method IN ('keyword','jev','claude','human')),
            model TEXT,
            confidence REAL,
            input_hash TEXT NOT NULL,
            rubric_version TEXT NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'auto'
                CHECK (review_status IN ('auto','pending','confirmed','rejected')),
            decided_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_sdt_key ON saeima_document_topics(document_key, id);

        -- 'abandoned' = iesaldēta, nekad nepiemērota (piem., neizdevās rollback fails).
        -- CREATE TABLE IF NOT EXISTS esošai tabulai CHECK NEMAINA; 2026-10-22 ražošanas
        -- DB šīs tabulas vēl nav, tāpēc DDL labojums ir drošs. Vēlāk — ar migrāciju.
        CREATE TABLE IF NOT EXISTS vote_topic_batches (
            batch_id TEXT PRIMARY KEY,
            status TEXT NOT NULL CHECK (status IN
                ('planned','snapshotted','applied','rolled_back','abandoned')),
            rollback_file TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            applied_at TEXT
        );
        CREATE TABLE IF NOT EXISTS vote_topic_batch_members (
            batch_id TEXT NOT NULL REFERENCES vote_topic_batches(batch_id),
            document_key TEXT NOT NULL,
            vote_id INTEGER NOT NULL,
            PRIMARY KEY (batch_id, vote_id)
        );
        CREATE TABLE IF NOT EXISTS vote_topic_snapshot (
            batch_id TEXT NOT NULL,
            table_name TEXT NOT NULL CHECK (table_name IN ('saeima_votes','claims')),
            row_id INTEGER NOT NULL,
            old_topic TEXT,
            new_topic TEXT NOT NULL,
            PRIMARY KEY (batch_id, table_name, row_id)
        );
        -- Pārklāšanās meklēšana pa partijām (rollback secības sargs).
        CREATE INDEX IF NOT EXISTS idx_vts_row ON vote_topic_snapshot(table_name, row_id);

        -- `saeima_bills.topic` seko lēmumiem (plāns 2026-10-21, 10. uzd.). Atsevišķas
        -- tabulas, jo vote_topic_snapshot CHECK (table_name) ražošanas DB jau ir
        -- izveidots un ar CREATE IF NOT EXISTS nav paplašināms. Snapshot = tikai
        -- maināmās rindas. created_at = UTC; applied_at = UTC ar milisekundēm.
        CREATE TABLE IF NOT EXISTS bill_topic_syncs (
            sync_id TEXT PRIMARY KEY,
            status TEXT NOT NULL CHECK (status IN
                ('snapshotted','applied','rolled_back','abandoned')),
            rollback_file TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            applied_at TEXT
        );
        CREATE TABLE IF NOT EXISTS bill_topic_snapshot (
            sync_id TEXT NOT NULL REFERENCES bill_topic_syncs(sync_id),
            bill_id INTEGER NOT NULL,
            document_nr TEXT NOT NULL,
            old_topic TEXT,
            new_topic TEXT NOT NULL,
            PRIMARY KEY (sync_id, bill_id)
        );
    """)

    # Migrācija 2026-08-18 — result_source esošām DB (CREATE TABLE IF NOT EXISTS
    # augstāk neskar jau izveidotu tabulu). Tas pats PRAGMA-nosacītais paterns kā
    # `bill_id` zemāk / `negative_patterns` src/db.py. CHECK ierobežojums brauc
    # līdzi ADD COLUMN, tāpēc domēns ir vienāds gan svaigā, gan migrētā DB.
    cols = [row[1] for row in db.execute("PRAGMA table_info(saeima_votes)").fetchall()]
    if "result_source" not in cols:
        db.execute(
            "ALTER TABLE saeima_votes ADD COLUMN result_source TEXT "
            "CHECK (result_source IN ('agenda_label', 'computed'))"
        )

    db.commit()
    db.close()


def init_saeima_bills(db_path: str | None = None) -> None:
    """Create Saeima Bills tracker tables (Phase 1A schema).

    Creates saeima_bills, saeima_bill_stages, saeima_bill_politicians tables
    plus indexes. Adds bill_id column to saeima_votes if not present.

    Idempotent: safe to call multiple times. Distinct from init_saeima_tables()
    so existing code that initializes vote-only tables continues to work.

    See docs/superpowers/specs/2026-04-22-saeima-bills-design.md § 3.1.
    """
    db = get_db(db_path)

    # Add bill_id column to saeima_votes if not present
    cols = [row[1] for row in db.execute("PRAGMA table_info(saeima_votes)").fetchall()]
    if "bill_id" not in cols:
        db.execute(
            "ALTER TABLE saeima_votes ADD COLUMN bill_id INTEGER REFERENCES saeima_bills(id)"
        )

    db.executescript("""
        -- Laika zona: created_at = UTC (shēmas noklusējums), BET last_updated_at = LV —
        -- to raksta append_bill_stage() ar now_lv() (src/saeima/bills.py).
        -- Divas kolonnas, divas zonas, viena tabula.
        CREATE TABLE IF NOT EXISTS saeima_bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_nr TEXT UNIQUE NOT NULL,
            bill_type TEXT NOT NULL,
            title TEXT NOT NULL,
            summary TEXT,
            topic TEXT,
            base_law_slug TEXT,
            continues_nr TEXT,  -- iepriekšējās Saeimas numurs, ko šis projekts turpina (titania)
            institutional_submitter TEXT,
            current_stage TEXT,
            current_status TEXT,
            first_seen_at TIMESTAMP,
            last_updated_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            submitted_on TEXT,    -- iesniegšanas diena (titania); tāpat visi lauki zemāk
            referent TEXT,        -- «Vārds Uzvārds»
            referent_id INTEGER,  -- tracked_politicians.id; NULL = referenta nav vai vārds nav sasaistīts
            page_read_at TEXT     -- LV laiks, kad titania lapa nolasīta; NULL = nav, tāpēc tukšs lauks neko nenozīmē
        );

        -- Kas lapā stāv TAGAD (komisiju maina ar lēmumu, termiņu pagarina); vēsturi neglabā.
        -- Raksta tikai src/saeima/bill_sync.py::write_facts().
        CREATE TABLE IF NOT EXISTS saeima_bill_committees (
            bill_id INTEGER NOT NULL REFERENCES saeima_bills(id),
            name TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('atbildīgā', 'līdzatbildīgā')),
            PRIMARY KEY (bill_id, role, name)
        );
        CREATE TABLE IF NOT EXISTS saeima_bill_deadlines (
            bill_id INTEGER NOT NULL REFERENCES saeima_bills(id),
            stage_name TEXT NOT NULL,  -- lasījums, kuram gaida priekšlikumus
            due TEXT NOT NULL,         -- LV: YYYY-MM-DD vai YYYY-MM-DD HH:MM
            PRIMARY KEY (bill_id, stage_name)
        );

        -- Laika zona: created_at = UTC (shēmas noklusējums) — append_bill_stage() to
        -- NEpadod, kaut dažas rindas zemāk raksta LV saeima_bills.last_updated_at.
        CREATE TABLE IF NOT EXISTS saeima_bill_stages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id INTEGER NOT NULL REFERENCES saeima_bills(id),
            stage_name TEXT NOT NULL,
            stage_result TEXT,
            stage_date TEXT,
            vote_id INTEGER REFERENCES saeima_votes(id),
            session_id INTEGER REFERENCES saeima_sessions(id),
            amendment_nr TEXT,
            stage_kind TEXT NOT NULL DEFAULT 'vote',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Laika zona: created_at = UTC (shēmas noklusējums).
        CREATE TABLE IF NOT EXISTS saeima_bill_politicians (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id INTEGER NOT NULL REFERENCES saeima_bills(id),
            politician_id INTEGER NOT NULL REFERENCES tracked_politicians(id),
            role TEXT NOT NULL,
            amendment_nr TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(bill_id, politician_id, role, amendment_nr)
        );

        CREATE INDEX IF NOT EXISTS idx_bills_document_nr ON saeima_bills(document_nr);
        CREATE INDEX IF NOT EXISTS idx_bills_topic ON saeima_bills(topic);
        CREATE INDEX IF NOT EXISTS idx_bills_status ON saeima_bills(current_status);
        CREATE INDEX IF NOT EXISTS idx_bills_base_law_slug ON saeima_bills(base_law_slug);
        CREATE INDEX IF NOT EXISTS idx_bill_stages_bill_id ON saeima_bill_stages(bill_id);
        CREATE INDEX IF NOT EXISTS idx_bill_stages_vote_id ON saeima_bill_stages(vote_id);
        CREATE INDEX IF NOT EXISTS idx_bill_stages_kind ON saeima_bill_stages(stage_kind);
        CREATE INDEX IF NOT EXISTS idx_bill_politicians_bill_id ON saeima_bill_politicians(bill_id);
        CREATE INDEX IF NOT EXISTS idx_bill_politicians_politician_id ON saeima_bill_politicians(politician_id);
        CREATE INDEX IF NOT EXISTS idx_saeima_votes_bill_id ON saeima_votes(bill_id);
    """)
    # Migrācija 2026-12-28 — esošām DB (CREATE TABLE IF NOT EXISTS tabulu neskar).
    cols = [row[1] for row in db.execute("PRAGMA table_info(saeima_bills)").fetchall()]
    if "continues_nr" not in cols:
        db.execute("ALTER TABLE saeima_bills ADD COLUMN continues_nr TEXT")
    # Migrācija 2026-12-29; atgriež data/rollback/2026-12/rollback_komisijas_shema_2026-12-29.sql.
    for name, kind in (("submitted_on", "TEXT"), ("referent", "TEXT"), ("referent_id", "INTEGER"), ("page_read_at", "TEXT")):
        if name not in cols:
            db.execute(f"ALTER TABLE saeima_bills ADD COLUMN {name} {kind}")

    db.commit()
    db.close()
