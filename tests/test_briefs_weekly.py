from src.db import init_db, get_db
from src.briefs import _weekly_movers


def _seed(db_path):
    init_db(db_path)
    db = get_db(db_path)
    db.execute("INSERT INTO parties (name, short_name, coalition_status) VALUES ('Test', 'T', 'coalition')")
    db.execute("INSERT INTO tracked_politicians (id, name, party, relationship_type) VALUES (1,'Aļģis','Test','tracked')")
    db.execute("INSERT INTO tracked_politicians (id, name, party, relationship_type) VALUES (2,'Bērziņš','Test','tracked')")
    # documents needed for FK on position claims
    for did in (10, 11, 12, 13, 20):
        db.execute(
            "INSERT INTO documents (id, platform, source_url, content, content_hash, scraped_at) "
            "VALUES (?, 'web', ?, 'x', ?, '2026-05-20')",
            (did, f"https://e.lv/{did}", f"hash{did}"),
        )
    # this week (2026-05-26..06-01): pid1=3 claims, pid2=1 claim
    db.execute("INSERT INTO claims (opponent_id, document_id, topic, stance, source_url, stated_at, claim_type) VALUES (1,10,'A','s','https://e.lv/10','2026-05-27','position')")
    db.execute("INSERT INTO claims (opponent_id, document_id, topic, stance, source_url, stated_at, claim_type) VALUES (1,11,'A','s','https://e.lv/11','2026-05-28','position')")
    db.execute("INSERT INTO claims (opponent_id, document_id, topic, stance, source_url, stated_at, claim_type) VALUES (1,12,'A','s','https://e.lv/12','2026-05-29','position')")
    db.execute("INSERT INTO claims (opponent_id, document_id, topic, stance, source_url, stated_at, claim_type) VALUES (2,13,'A','s','https://e.lv/13','2026-05-30','position')")
    # previous week (2026-05-19..25): pid1=1 claim (baseline), pid2=0 (no baseline)
    db.execute("INSERT INTO claims (opponent_id, document_id, topic, stance, source_url, stated_at, claim_type) VALUES (1,20,'A','s','https://e.lv/20','2026-05-20','position')")
    db.commit()
    return db


def test_weekly_movers_counts_and_deltas(tmp_path):
    db_path = str(tmp_path / "t.db")
    _seed(db_path)
    movers = _weekly_movers(db_path, "2026-05-26", "2026-06-01")
    by_name = {m["name"]: m for m in movers}
    # absolute counts this week
    assert by_name["Aļģis"]["count"] == 3
    assert by_name["Bērziņš"]["count"] == 1
    assert by_name["Aļģis"]["prev"] == 1
    assert by_name["Bērziņš"]["prev"] == 0
    # sorted by count desc
    assert movers[0]["name"] == "Aļģis"


def test_weekly_skeleton_has_new_sections(tmp_path):
    """Skeleta sadaļas secībā, kādā tās lasa src/weekly_page.py; veco formu sadaļu nav."""
    from src.briefs import generate_weekly_brief
    db_path = str(tmp_path / "t.db")
    _seed(db_path)
    md = generate_weekly_brief(db_path, week_start="2026-05-26")
    assert md.startswith("# Nedēļas pārskats — 2026-05-26 līdz 2026-06-01")
    assert "<!-- STORY_CANDIDATES" in md
    assert [ln[3:] for ln in md.splitlines() if ln.startswith("## ")] == [
        "Galvenais stāsts", "Vēl šonedēļ", "Īsumā", "Ko gaidīt", "Visvairāk runāja", "Vizuālais brief"]
    assert "| Aļģis | Test | 3 | 1 |" in md
    assert "<!-- WEEKLY_STATS:" in md
    assert "positions=4" in md          # 4 position claims seeded this week
    assert "WEEKLY_BLOC" not in md and "movers.svg" not in md


# ---------------------------------------------------------------------------
# 2026-09-06 — three skeleton additions (operatora lēmums pēc 10 nedēļu
# pārskatu mērījuma): Pārējās tēmas rinda, Pretrunas tikai ar apstiprinātu
# rindu, Dienu pārskati saites tikai uz publicētām dienas lapām.
# ---------------------------------------------------------------------------

def _seed_topics(db_path, topics):
    """Seed one politician with `count` claims per topic (topics: dict)."""
    init_db(db_path)
    db = get_db(db_path)
    db.execute("INSERT INTO parties (name, short_name, coalition_status) VALUES ('Test','T','coalition')")
    db.execute("INSERT INTO tracked_politicians (id, name, party, relationship_type) VALUES (1,'Aļģis','Test','tracked')")
    did = 100
    for topic, n in topics.items():
        for _ in range(n):
            db.execute("INSERT INTO documents (id, platform, source_url, content, content_hash, scraped_at) VALUES (?, 'web', ?, 'x', ?, '2026-05-27')",
                       (did, f"https://e.lv/{did}", f"h{did}"))
            db.execute("INSERT INTO claims (opponent_id, document_id, topic, stance, source_url, stated_at, claim_type) VALUES (1,?,?,'s',?,'2026-05-27','position')",
                       (did, topic, f"https://e.lv/{did}"))
            did += 1
    db.commit()
    return db










def test_weekly_day_links_only_for_published_dailies(tmp_path):
    from src.briefs import generate_weekly_brief
    db_path = str(tmp_path / "t.db")
    db = _seed_topics(db_path, {"A": 2})
    md = generate_weekly_brief(db_path, week_start="2026-05-26")
    assert "Dienu pārskati" not in md

    for d in ("2026-05-26", "2026-05-27", "2026-05-29"):
        db.execute("INSERT INTO context_notes (opponent_id, note_type, topic, content, created_at) "
                   "VALUES (NULL, 'daily_brief', ?, ?, ?)",
                   (f"dienas analīze {d}", f"# Dienas analīze — {d}\n\nx", f"{d} 23:00:00"))
    # only two of the three are approved for publishing
    db.execute("INSERT INTO publish_approvals (subject_key, approved_at) VALUES ('2026-05-26', 'x')")
    db.execute("INSERT INTO publish_approvals (subject_key, approved_at) VALUES ('2026-05-29', 'x')")
    db.commit()
    md = generate_weekly_brief(db_path, week_start="2026-05-26")
    lines = [ln for ln in md.splitlines() if ln.startswith("**Dienu pārskati")]
    assert len(lines) == 1, md
    assert "[O.](/blog/2026-05-26.html)" in lines[0]  # 2026-05-26 is a Tuesday
    assert "[Pk.](/blog/2026-05-29.html)" in lines[0]
    assert "2026-05-27" not in lines[0]


def test_weekly_votes_stat_excludes_attendance_registrations(tmp_path):
    """WEEKLY_STATS votes= counts cast-ballot events only. A sitting stores two
    «Deputātu klātbūtnes reģistrācija» rows (quorum checks, 0/0/0 totals) next to
    the real votes; counting them inflated the public stat card (2026-09-13:
    «16 balsojumi» for a day with 14 votes). Same class as Data Contract #4b —
    attendance is never a vote."""
    from src.briefs import generate_weekly_brief
    from src.saeima.schema import init_saeima_tables

    db_path = str(tmp_path / "t.db")
    db = _seed(db_path)
    init_saeima_tables(db_path)
    db = get_db(db_path)
    rows = [
        ("Par likumprojektu X (1/Lp14)", "2026-05-28", "10:00:00", 50, 20, 5),
        ("Deputātu klātbūtnes reģistrācija", "2026-05-28", "10:01:00", 0, 0, 0),
        ("Par likumprojektu Y (2/Lp14)", "2026-05-28", "10:05:00", 60, 10, 0),
        ("Deputātu klātbūtnes reģistrācija", "2026-05-28", "16:00:00", 0, 0, 0),
    ]
    for i, (motif, d, t, par, pret, att) in enumerate(rows, start=1):
        db.execute(
            "INSERT INTO saeima_votes (id, motif, vote_date, vote_time, total_par, "
            "total_pret, total_atturas, total_nebalso, url) VALUES (?,?,?,?,?,?,?,0,?)",
            (i, motif, d, t, par, pret, att, f"https://titania.saeima.lv/v{i}"),
        )
    db.commit()

    md = generate_weekly_brief(db_path=db_path, week_start="2026-05-26")
    assert "votes=2 " in md, md.split("\n")[8:14]


# ---------------------------------------------------------------------------
# 2026-09-27 — weekly_vote_breakdown, īsāka pretrunas šūna, pagājušās nedēļas
# «Skats uz priekšu». Divos no trim nedēļas pārskatiem frakciju sadalījums bija
# pārstāstīts ar roku un jālabo pēc publicēšanas (#625: «pret balsoja ZZS un
# LPV (27)», kad Pret=27 bija ZZS 9 + LPV 5 + AS 4 + ārpusfrakciju 9).
# ---------------------------------------------------------------------------

def _seed_votes(db_path, votes, ballots):
    """votes: (id, motif, date, time, par, pret, att, document_nr);
    ballots: (vote_id, faction, vote, count)."""
    from src.saeima.schema import init_saeima_tables
    init_db(db_path)
    init_saeima_tables(db_path)
    db = get_db(db_path)
    db.execute("INSERT INTO parties (name, short_name, coalition_status) VALUES ('Jaunā Vienotība','JV','coalition')")
    db.execute("INSERT INTO parties (name, short_name, coalition_status) VALUES ('Latvija Pirmajā Vietā','LPV','opposition')")
    for vid, motif, d, t, par, pret, att, doc in votes:
        db.execute(
            "INSERT INTO saeima_votes (id, motif, vote_date, vote_time, total_par, total_pret, "
            "total_atturas, total_nebalso, result, url, document_nr) VALUES (?,?,?,?,?,?,?,0,'Pieņemts',?,?)",
            (vid, motif, d, t, par, pret, att, f"https://titania.saeima.lv/v{vid}", doc),
        )
    n = 0
    for vid, faction, vote, count in ballots:
        for _ in range(count):
            n += 1
            db.execute("INSERT INTO saeima_individual_votes (vote_id, deputy_name, faction, vote) VALUES (?,?,?,?)",
                       (vid, f"Deputāts {n}", faction, vote))
    db.commit()
    db.close()


def _vote_block(out, vote_id):
    """Lines of one vote entry: the '- #id' line plus its indented lines."""
    lines = out.splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.startswith(f"- #{vote_id} "))
    block = [lines[i]]
    for ln in lines[i + 1:]:
        if not ln.startswith("  "):
            break
        block.append(ln)
    return block


def test_breakdown_names_the_no_faction_bucket(tmp_path):
    """#625 failure: deputies without a faction (NULL AND '') vanished from the
    faction split (the render query filters `faction IS NOT NULL AND != ''`), so
    «Pret 27» was attributed to two factions. They must appear as ONE named
    «ārpusfrakciju» bucket with both storage forms summed."""
    from src.briefs import weekly_vote_breakdown
    db_path = str(tmp_path / "t.db")
    _seed_votes(db_path,
                [(1, "Par likumprojektu X (1/Lp14)", "2026-09-24", "10:00:00", 3, 5, 0, "1/Lp14")],
                [(1, "JV", "Par", 3), (1, "LPV", "Pret", 1), (1, None, "Pret", 2), (1, "", "Pret", 2)])
    out = weekly_vote_breakdown(db_path, week_start="2026-09-21")
    factions = _vote_block(out, 1)[-1]
    assert "ārpusfrakciju 0/4/0/0" in factions, out
    assert "JV 3/0/0/0" in factions and "LPV 0/1/0/0" in factions
    assert factions.index("JV") < factions.index("LPV") < factions.index("ārpusfrakciju")
    assert "NESAKRĪT" not in out
    assert "Pārbaudīti balsojumi: 1 " in out


def test_breakdown_excludes_registration_by_prefix_only(tmp_path):
    """A '%reģistrācij%' filter would drop real votes such as «Civilstāvokļa
    aktu reģistrācijas likums»; only the «Deputātu klātbūtnes reģistrācija»
    quorum check (prefix) is not a vote."""
    from src.briefs import weekly_vote_breakdown
    db_path = str(tmp_path / "t.db")
    _seed_votes(db_path,
                [(1, "Deputātu klātbūtnes reģistrācija", "2026-09-24", "09:00:00", 0, 0, 0, None),
                 (2, "Grozījumi Civilstāvokļa aktu reģistrācijas likumā (7/Lp14), 2.lasījums",
                  "2026-09-24", "10:00:00", 2, 0, 0, "7/Lp14")],
                [(1, "JV", "Reģistrējies", 3), (2, "JV", "Par", 2)])
    out = weekly_vote_breakdown(db_path, week_start="2026-09-21")
    assert "Deputātu klātbūtnes reģistrācija" not in out
    assert "- #1 " not in out
    assert "Civilstāvokļa aktu reģistrācijas likumā" in out
    assert "Pārbaudīti balsojumi: 1 " in out


def test_breakdown_non_ballot_value_is_cits_not_nebalsoja(tmp_path):
    """Data Contract #4b: an attendance state ('Reģistrējies') scattered inside a
    real vote is not a ballot. Folding it into nebalsoja (the render query's
    `NOT IN (Par,Pret,Atturas)` bucket) would invent non-voters."""
    from src.briefs import weekly_vote_breakdown
    db_path = str(tmp_path / "t.db")
    _seed_votes(db_path,
                [(1, "Par likumprojektu X (1/Lp14)", "2026-09-24", "10:00:00", 2, 0, 0, "1/Lp14")],
                [(1, "JV", "Par", 2), (1, "JV", "Nebalsoja", 1), (1, "JV", "Reģistrējies", 2)])
    out = weekly_vote_breakdown(db_path, week_start="2026-09-21")
    assert "JV 2/0/0/1 (cits: 2)" in _vote_block(out, 1)[-1], out


def test_breakdown_warns_when_individual_rows_do_not_add_up(tmp_path):
    """A breakdown built from incomplete per-deputy rows must say so on the vote
    and in the header denominator; a complete one must not cry wolf."""
    from src.briefs import weekly_vote_breakdown
    db_path = str(tmp_path / "t.db")
    _seed_votes(db_path,
                [(1, "Par likumprojektu X (1/Lp14)", "2026-09-24", "10:00:00", 3, 1, 0, "1/Lp14"),
                 (2, "Par likumprojektu Y (2/Lp14)", "2026-09-24", "11:00:00", 2, 0, 1, "2/Lp14")],
                # vote 1: one Par row missing (2 of 3); vote 2 complete
                [(1, "JV", "Par", 2), (1, "LPV", "Pret", 1),
                 (2, "JV", "Par", 2), (2, "LPV", "Atturas", 1)])
    out = weekly_vote_breakdown(db_path, week_start="2026-09-21")
    assert "  ⚠ NESAKRĪT: individuālie Par 2 ≠ kopā 3" in _vote_block(out, 1)
    assert not any("NESAKRĪT" in ln for ln in _vote_block(out, 2))
    assert ("Pārbaudīti balsojumi: 2 (bez klātbūtnes reģistrācijām); "
            "individuālās balsis nesakrīt ar kopsummām: 1.") in out


def test_breakdown_groups_document_chain_in_time_order(tmp_path):
    """T14: a procedural chain (committee referral → reading) shares one
    document_nr. It must be read whole, so its votes sit under one heading in
    time order even when another bill's vote falls between them."""
    from src.briefs import weekly_vote_breakdown
    db_path = str(tmp_path / "t.db")
    _seed_votes(db_path,
                [(3, "Likumprojekts A (5/Lp14), 1.lasījums", "2026-09-24", "12:00:00", 1, 0, 0, "5/Lp14"),
                 (2, "Cits likums (6/Lp14)", "2026-09-24", "11:00:00", 1, 0, 0, "6/Lp14"),
                 (1, "Likumprojekts A (5/Lp14), nodošana komisijām", "2026-09-24", "10:00:00", 1, 0, 0, "5/Lp14"),
                 (4, "Par Saeimas paziņojumu", "2026-09-25", "09:00:00", 1, 0, 0, None)],
                [(1, "JV", "Par", 1), (2, "JV", "Par", 1), (3, "JV", "Par", 1), (4, "JV", "Par", 1)])
    out = weekly_vote_breakdown(db_path, week_start="2026-09-21")
    headings = [ln for ln in out.splitlines() if ln.startswith("## ")]
    assert headings == ["## 5/Lp14", "## 6/Lp14",
                        "## Bez dokumenta numura: Par Saeimas paziņojumu"], out
    chain = out.split("## 5/Lp14", 1)[1].split("## 6/Lp14", 1)[0]
    assert chain.index("- #1 ") < chain.index("- #3 ")
    assert "- #2 " not in chain


def test_weekly_skeleton_points_to_breakdown_only_when_votes(tmp_path):
    """The pointer tells the writer where faction numbers come from; it names
    the concrete week and is absent in a week without votes."""
    from src.briefs import generate_weekly_brief
    db_path = str(tmp_path / "t.db")
    _seed_votes(db_path,
                [(1, "Par likumprojektu X (1/Lp14)", "2026-09-24", "10:00:00", 1, 0, 0, "1/Lp14")],
                [(1, "JV", "Par", 1)])
    md = generate_weekly_brief(db_path, week_start="2026-09-21")
    assert 'weekly_vote_breakdown(week_start="2026-09-21")' in md
    md = generate_weekly_brief(db_path, week_start="2026-09-28")
    assert "weekly_vote_breakdown" not in md


def test_contradiction_excerpt_long_summary_is_cut_and_linked():
    """Contradiction #53 put 213 words, incl. its [Konteksts: …] block, into one
    table cell. The weekly cell is a ≤50-word preview + link; a newline or raw
    `|` inside it would split or shift the markdown table row."""
    from src.briefs import contradiction_excerpt
    lead = " ".join(f"vārds{i}" for i in range(70))
    summary = (f"vārds| {lead}\nun jaunu rindu [Konteksts: garš skaidrojums]"
               "\n\nOtrā rindkopa.")
    cell = contradiction_excerpt(summary, 53)
    text, link = cell.rsplit(" [pilnā pretruna]", 1)
    assert link == "(/pretrunas/53.html)"
    assert "Konteksts" not in cell and "Otrā rindkopa" not in cell
    assert "\n" not in cell and "|" not in cell
    assert text.endswith("…")
    assert len(text.split()) <= 50
    assert text.startswith("vārds/ vārds0 vārds1")


def test_contradiction_excerpt_short_summary_untouched():
    """A summary under the cap passes through whole — no «…» invented."""
    from src.briefs import contradiction_excerpt
    cell = contradiction_excerpt("Vispirms par, tad pret. [Konteksts: x]", 7)
    assert cell == "Vispirms par, tad pret. [pilnā pretruna](/pretrunas/7.html)"




def test_weekly_skeleton_carries_previous_forward_look(tmp_path):
    """A forward-look bullet is a promise to the reader; next week must check it.
    The previous brief is found by its SUBJECT topic, not created_at; its
    bullets become `[followup]` candidates, and a `-->` in a bullet must not
    close the candidates comment early."""
    from src.briefs import generate_weekly_brief
    db_path = str(tmp_path / "t.db")
    db = _seed_topics(db_path, {"A": 2})
    md = generate_weekly_brief(db_path, week_start="2026-05-26")
    assert "[followup]" not in md

    prev = ("# Nedēļas analīze — 2026-05-19 līdz 2026-05-25\n\n## Nedēļas stāsts\n\n- nav šis\n\n"
            "## Skats uz priekšu\n\n- Otrdien, 26. maijā, Saeimas sēde --> x.\n"
            "- Ceturtdien, 28. maijā, komisijas termiņš.\n\n"
            "**Dienu pārskati:** [P.](/blog/2026-05-19.html)\n\n## Vizuālais brief\n\n- **Tēma:** y\n")
    # created_at is the NEXT week's first day — the lookup must still find it.
    db.execute("INSERT INTO context_notes (opponent_id, note_type, topic, content, created_at) "
               "VALUES (NULL, 'weekly_brief', 'nedēļas analīze 2026-05-19 līdz 2026-05-25', ?, "
               "'2026-05-26 01:10:00')", (prev,))
    db.commit()
    md = generate_weekly_brief(db_path, week_start="2026-05-26")
    start = md.index("<!-- STORY_CANDIDATES (")
    end = md.index("\n-->\n", start)
    comment = md[start:end]
    assert "-->" not in comment              # the comment closes only on its own line
    assert "- [followup] - Otrdien, 26. maijā, Saeimas sēde —> x." in comment
    assert "- [followup] - Ceturtdien, 28. maijā, komisijas termiņš." in comment
    assert "nav šis" not in comment and "Tēma" not in comment
    assert "Dienu pārskati" not in comment


def test_length_report_counts_what_the_reader_reads():
    """Fails if source labels, URLs or comments count as story words, or a decimal
    or hyphenated word is split (09.11.: writer 754, reviewer 618, one brief)."""
    from src.weekly_page import length_report, parse_weekly_page

    page = parse_weekly_page(
        "# Nedēļas pārskats — 2026-11-09 līdz 2026-11-15\n\n## Galvenais stāsts\n\n"
        "Pirmais teikums ([lsm.lv](https://lsm.lv/a)). Otrais teikums.\n\n"
        "<!-- BALSOJUMS: 1 | Šo te neskaita. -->\n\n"
        "Otrdien, 10. novembrī, vice-premjers prasa 3,5 miljardus ([leta.lv](https://leta.lv/x)).\n\n"
        "## Vēl šonedēļ\n\n### Virsrakstu neskaita\n\n[Visa pretruna](/pretrunas/1.html) te.\n")
    assert [(what, n) for what, n, _, _ in length_report(page, "Virsraksts")] == [
        ("virsraksts, zīmes", 10), ("ievads, teikumi", 2), ("ievads, vārdi", 4),
        ("Galvenais stāsts, vārdi bez ievada", 7), ("Virsrakstu neskaita, vārdi", 3)]
