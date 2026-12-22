import asyncio
import hashlib
import json

import src.db as _db_mod
from src import x_scraper as _x_scraper
from src.db import insert_document, log_action
from src.x_scraper import fetch_user_tweets, fetch_user_replies, fetch_all_x_accounts, reset_replies_flag
from src.x_pool import reset_pool
from src import x_mentions
from src.x_mentions import fetch_mentions
from src.ingest_log import append_ingest_entry


def _get_account(account_id: int) -> dict | None:
    db = _db_mod.get_db()
    row = db.execute("SELECT * FROM social_accounts WHERE id = ?", (account_id,)).fetchone()
    db.close()
    return dict(row) if row else None


def _update_cursor(account_id: int, last_post_id: str | None = None) -> None:
    from src.db import now_lv
    db = _db_mod.get_db()
    db.execute(
        "UPDATE social_accounts SET last_fetched = ?, last_post_id = ? WHERE id = ?",
        (now_lv(), last_post_id, account_id),
    )
    db.commit()
    db.close()


def _next_cursor(posts: list[dict], current: str | None) -> str | None:
    """Jaunais `last_post_id`: lielākais no esošā un laika joslas ID.

    Atbildes neskaita: ja laika josla neielādējās (bloķēts slots), kursors
    atbildes ID dēļ pārlēktu pāri tvītiem, ko neviens nav redzējis (2026-12-09).
    """
    ids = [int(t["id"]) for t in posts if not t.get("from_replies")]
    if current:
        ids.append(int(current))
    return str(max(ids)) if ids else None


def _link_first_party_mentions(
    doc_id: int, text: str, author_pids: set[int],
    matches: list[tuple[int, str]] | None = None,
) -> list[int]:
    """Text-scan a stored FIRST-PARTY tweet for OTHER tracked politicians.

    Role is hard-coded ``'mentioned'`` — the matcher's own role (first match
    gets 'subject', see matcher.match_politicians) is deliberately DISCARDED.
    On a first-party document authorship is already settled by the handle
    match above; anyone else the author merely named is, by construction, not
    the speaker. Passing the matcher's role through would put non-speakers in
    the extractor's `role='subject'` queue.

    Why this lives here and not in ``link_politicians_to_documents``: that
    function's default branch selects documents with NO junction rows at all
    (``LEFT JOIN document_politicians ... WHERE dp.document_id IS NULL``), so a
    first-party tweet — which always leaves _store_tweets carrying its author
    junction — can never be offered to the text scan, on this run or any later
    one. Widening that selection would re-scan every already-linked document in
    the window on every ingest; a targeted call from the one place that knows
    the document is first-party is the smaller intervention. The relay branch
    is untouched: relay docs stay junction-free and the normal scan still picks
    them up (BACKLOG § Matcher, operator verdict 2026-08-17).

    ``author_pids`` are excluded, and so is anyone already linked to the
    document: ``document_politicians``' PK is (document_id, politician_id,
    role), so INSERT OR IGNORE would NOT stop a second row with a different
    role — the author would end up both 'subject' and 'mentioned'.

    ``matches`` lets the caller pass a match_politicians(text) result it
    already computed. Returns the politician ids newly linked.
    """
    from src.matcher import match_politicians

    if matches is None:
        matches = match_politicians(text)
    if not matches:
        return []

    db = _db_mod.get_db()
    try:
        already = {
            r["politician_id"]
            for r in db.execute(
                "SELECT politician_id FROM document_politicians WHERE document_id = ?",
                (doc_id,),
            ).fetchall()
        }
        added: list[int] = []
        for pid, _matcher_role in matches:
            if pid in author_pids or pid in already:
                continue
            # 0 = not suppressed (a link a human removed stays removed, D2).
            if not _db_mod.link_document_politicians(
                db, doc_id, [(pid, "mentioned")], source="social",
            ):
                added.append(pid)
        db.commit()
    finally:
        db.close()
    return added


def _context_counts(tweets: list[dict]) -> dict:
    """``log_action`` details for the quote/reply context (2026-11-10).

    ``ctx_reply`` counts tweets that got a direct reply parent; with
    ``replies > 0`` and ``ctx_reply == 0`` over a week the block parsing has
    drifted. ``ctx_missing`` = a quote or reply parent the payload did not
    carry (retweets excluded, see ``x_scraper._quote_context``).
    """
    kinds = [{c.get("kind") for c in (t.get("context") or [])} for t in tweets]
    return {
        "ctx_quote": sum("quote" in k for k in kinds),
        "ctx_reply": sum("reply" in k for k in kinds),
        "ctx_missing": sum(bool(t.get("ctx_missing")) for t in tweets),
    }


def _store_tweets(tweets: list[dict], opponent_id: int) -> list[dict]:
    """Store tweet dicts as documents with embeddings. Returns stored tweets.

    Role + feed_type behavior (resolved once per call from social_accounts):
    - feed_type='relay' (institutional media accounts like LTV Ziņas): no
      fetch-owner politician_link inserted. link_politicians_to_documents later
      scans the text and assigns subject from mentions, matching the RSS pipeline.
    - feed_type='first_party' (default — politicians, commentators, individual
      journalists): per-tweet handle match. role='subject' iff the source_url's
      author handle matches one of the politician's registered handles.
      Otherwise twikit surfaced someone else's tweet via this timeline
      (quote-tweet/reply context): role='mentioned' ONLY if the text names
      the politician (registered @handle or a matcher name form), else no
      fetch-owner link at all (audit D5, operator decision 2026-10-14 — a
      reply thread is not a mention). The owner's own pure retweet
      ("RT @x: …") carries the OWNER's URL, so it takes the 'subject' branch.

    2026-07-24 fix: the tweet author is now resolved against ALL twitter
    accounts, not just the fetch account. When a tracked politician's OWN tweet
    surfaces via ANOTHER politician's feed (reply/mention context), the author
    still gets a 'subject' junction — the fetch owner remains 'mentioned'. This
    closes the doc-72542 hole where a cross-feed author's subject junction was
    permanently lost (insert_document is content_hash-idempotent, so a later
    own-timeline fetch could never add it). Author handles owned by a RELAY
    account never get 'subject' this way — the relay convention defers them to
    the text scan. Handle ownership does not expire, so inactive accounts count.

    2026-11-10: the replies path returns only the account's OWN tweets; a
    foreign reply parent / thread root / quoted tweet arrives as the tweet's
    ``context`` and is stored in ``documents.context_json`` — never in
    ``content``, so no junction, mention scan or embedding sees it (operator
    decision 2026-11-10: foreign parents are no longer documents). The
    "someone else's tweet" branch below still serves any foreign tweet the
    Tweets timeline surfaces.

    2026-08-18: first_party documents additionally get a text scan for OTHER
    tracked politicians, stored strictly as role='mentioned'
    (_link_first_party_mentions — see its docstring for why the scan cannot
    live in link_politicians_to_documents). Relay documents are unchanged.

    See wiki/CHANGELOG 2026-04-23 entries for the feed_type/role fixes.
    """
    from src.matcher import (
        _handle_in,
        extract_twitter_author_handle,
        is_project_account_retweet,
        is_project_account_url,
        match_politicians,
    )

    # Module-attribute access so test fixtures can monkeypatch _db_mod.get_db.
    db = _db_mod.get_db()
    try:
        all_accounts = db.execute(
            "SELECT opponent_id, handle, feed_type FROM social_accounts "
            "WHERE platform = 'twitter'",
        ).fetchall()
    finally:
        db.close()

    own_rows = [r for r in all_accounts if r["opponent_id"] == opponent_id]
    own_handles = {r["handle"].lower() for r in own_rows if r["handle"]}
    feed_type = (own_rows[0]["feed_type"] if own_rows else "first_party") or "first_party"
    # lowercased handle -> (opponent_id, feed_type) across every account.
    author_map: dict[str, tuple[int, str]] = {
        r["handle"].lower(): (r["opponent_id"], (r["feed_type"] or "first_party"))
        for r in all_accounts
        if r["handle"]
    }

    stored = []
    for tweet in tweets:
        text = tweet.get("text", "")
        if len(text) < 50:
            continue
        lang = tweet.get("lang")
        if lang not in ("lv", "ru", "en"):
            lang = "lv"
        source_url = tweet.get("source_url")

        # 2026-09-19: the project's own account is not a politician. Its
        # tweets surface here through the feeds of the people they tag
        # (reply / quote / thread context) and would otherwise be stored with
        # 'mentioned' junctions — see PROJECT_X_HANDLES in src/matcher.py.
        # 2026-10-14 (C8): a politician's retweet of the project account
        # arrives under the POLITICIAN's URL, so the URL guard above misses it.
        if is_project_account_url(source_url) or is_project_account_retweet(text):
            continue

        author_handle = extract_twitter_author_handle(source_url)
        matches = None

        if feed_type == "relay":
            # No fetch-owner link; text scan assigns mentions later.
            politician_links: list[tuple[int, str]] = []
        elif author_handle and author_handle in own_handles:
            politician_links = [(opponent_id, "subject")]
        else:
            # Someone else's tweet in the owner's timeline (reply / context):
            # the owner is linked only if the text names the owner (audit D5,
            # operator decision 2026-10-14).
            matches = match_politicians(text)
            low = text.lower()
            named = opponent_id in {pid for pid, _ in matches} or any(
                _handle_in(low, h) for h in own_handles
            )
            politician_links = [(opponent_id, "mentioned")] if named else []

        # Cross-feed author: if the tweet author is a DIFFERENT tracked
        # politician whose account is first_party, tag them 'subject' too.
        # Relay-owned author handles (org accounts) are skipped — the relay
        # convention defers them to the text scan.
        if author_handle:
            mapped = author_map.get(author_handle)
            if mapped and mapped[0] != opponent_id and mapped[1] == "first_party":
                politician_links.append((mapped[0], "subject"))

        context = tweet.get("context") or []
        doc_id = insert_document(
            content=text,
            politician_links=politician_links,
            source_id=None,
            platform="twitter",
            language=lang,
            source_url=source_url,
            published_at=tweet.get("created_at"),
            reply_count=tweet.get("reply_count"),
            retweet_count=tweet.get("retweet_count"),
            favorite_count=tweet.get("favorite_count"),
            context_json=json.dumps(context, ensure_ascii=False) if context else None,
        )
        if doc_id:
            # First-party documents leave here already carrying a junction, so
            # link_politicians_to_documents' unlinked-only selection will never
            # offer them to the text scan. Run it here instead, mentions only.
            if feed_type != "relay":
                _link_first_party_mentions(
                    doc_id, text, {pid for pid, _ in politician_links}, matches
                )
            stored.append(tweet)
    return stored


def fetch_twitter(account_id: int) -> list[dict]:
    """Fetch tweets for a social account via twikit."""
    account = _get_account(account_id)
    if not account:
        raise ValueError(f"Social account {account_id} not found")

    handle = account["handle"]
    since_id = account.get("last_post_id")

    # One loop for both requests: each new loop makes get_pool() rebuild its
    # clients (src/x_pool.py), and a rebuild costs a transaction-key bootstrap.
    async def _fetch() -> tuple[list[dict], list[dict]]:
        known_users: dict = {}
        return (
            await fetch_user_tweets(
                handle, since_id=since_id, limit=20, known_users=known_users),
            await fetch_user_replies(handle, limit=10, known_users=known_users),
        )

    try:
        tweets, replies = asyncio.run(_fetch())
    except Exception as e:
        log_action(
            "social_fetch",
            opponent_id=account["opponent_id"],
            status="failure",
            error_message=f"X scraper error: {e}",
        )
        raise

    all_posts = tweets + replies
    stored = _store_tweets(all_posts, account["opponent_id"])

    if all_posts:
        _update_cursor(account_id, _next_cursor(all_posts, since_id))

    log_action(
        "social_fetch",
        opponent_id=account["opponent_id"],
        status="success",
        details={"platform": "twitter", "tweets": len(tweets), "replies": len(replies),
                 "stored": len(stored), **_context_counts(all_posts),
                 "foreign_parents_skipped": _x_scraper.last_replies_foreign_skipped,
                 "replies_before_floor": _x_scraper.last_replies_before_floor},
    )
    return all_posts


_FETCH_PRIORITY = {
    # Active politicians: same priority — 'tracked' is the unified
    # post-2026-04-11 value, legacy values kept for forked dev DBs.
    "tracked": 1,
    "opponent": 1,
    "coalition_partner": 1,
    "potential_ally": 1,
    # Audience / context accounts: lower priority.
    "neutral": 2,
    "influencer": 3,
    "journalist": 3,
    "organization": 3,
    "inactive": 9,
}


def _prioritize_accounts(accounts: list[dict]) -> list[dict]:
    """Sort accounts by political importance (MMN first, then opponents, etc.)."""
    db = _db_mod.get_db()
    pid_priority = {}
    for row in db.execute("SELECT id, relationship_type FROM tracked_politicians").fetchall():
        pid_priority[row["id"]] = _FETCH_PRIORITY.get(row["relationship_type"] or "", 7)
    db.close()
    return sorted(accounts, key=lambda a: pid_priority.get(a["opponent_id"], 7))


def fetch_all_twitter() -> dict[int, list[dict]]:
    """Fetch tweets for all active Twitter accounts. Preserve partial batches before failing."""
    return _fetch_profiles(retry=False)


def retry_failed_profiles() -> dict[int, list[dict]]:
    """Explicit, current routine day only. Never fall back to a full fetch."""
    return _fetch_profiles(retry=True)


def _fetch_profiles(*, retry: bool) -> dict[int, list[dict]]:
    from src.briefs import current_routine_day, routine_day_window

    db = _db_mod.get_db()
    try:
        accounts = db.execute(
            "SELECT id, opponent_id, handle, last_post_id FROM social_accounts "
            "WHERE platform = 'twitter' AND active = TRUE"
        ).fetchall()
        total = len(accounts)
        roster = sorted((a["id"], a["opponent_id"], a["handle"]) for a in accounts)
        roster_hash = hashlib.sha256(json.dumps(roster).encode("utf-8")).hexdigest()
        window = routine_day_window(current_routine_day())
        if retry:
            last = _db_mod.latest_profile_report(db, window)
            if not last or last["status"] not in ("failure", "partial"):
                raise ValueError("Šajā rutīnas dienā nav atkārtoti ielādējamu X profilu.")
            previous = json.loads(last["details"] or "{}")
            handles = set(previous.get("failed_handles", []))
            accounts = [a for a in accounts if a["handle"] in handles]
            if not handles or {a["handle"] for a in accounts} != handles or previous.get("roster") != roster_hash:
                raise ValueError("Trūkst kļūmju saraksta vai X kontu saraksts ir mainījies.")
    finally:
        db.close()

    if not accounts:
        log_action("social_fetch_all", status="skipped", error_message="No active Twitter accounts")
        raise RuntimeError("Nav aktīvu X profilu.")

    reset_replies_flag()
    account_dicts = _prioritize_accounts([dict(a) for a in accounts])
    details = {"accounts": len(accounts), "total": total, "retry": retry, "roster": roster_hash}
    if retry:
        details["base_id"] = last["id"]
    pending = {a["handle"] for a in account_dicts}
    total_stored = 0
    try:
        results = asyncio.run(fetch_all_x_accounts(account_dicts))
        pending = {a["handle"] for a in account_dicts if a["opponent_id"] in results}
        pending.update(results.failed_handles)
        for opponent_id, tweets in results.items():
            total_stored += len(_store_tweets(tweets, opponent_id))
            for acc in account_dicts:
                if acc["opponent_id"] != opponent_id:
                    continue
                own_path = f"/{acc['handle']}/".lower()
                own = [t for t in tweets if own_path in t.get("source_url", "").lower()]
                if own:
                    _update_cursor(acc["id"], _next_cursor(own, acc["last_post_id"]))
                if acc["handle"] not in results.failed_handles:
                    pending.discard(acc["handle"])
        if retry:
            # Relay posts enter the extraction queue only after the backstop.
            from src.matcher import link_politicians_to_documents
            link_politicians_to_documents(days=2)
    except Exception as exc:
        # A failed backstop needs another pass even if all tweets were stored.
        log_action("social_fetch_all", status="failure", error_message=str(exc),
                   details={**details, "stored": total_stored,
                            "failed_handles": sorted(pending or {a["handle"] for a in accounts})})
        raise

    if retry:
        db = _db_mod.get_db()
        try:
            latest = _db_mod.latest_profile_report(db, routine_day_window(current_routine_day()))
            if not latest or latest["id"] != details["base_id"]:
                raise RuntimeError("Atkārtojuma laikā mainījās rutīnas diena vai X profilu atskaite.")
        finally:
            db.close()
    all_fetched = [t for tweets in results.values() for t in tweets]
    failed = results.failed_handles
    status = "success" if not failed else "partial" if len(failed) < total or all_fetched else "failure"
    coverage = f"X profili pilnībā pārbaudīti: {total - len(failed)}/{total}"
    print(coverage)
    log_action(
        "social_fetch_all", status=status,
        details={**details, "stored": total_stored, "failed_handles": failed,
                 "fetched": len(all_fetched), **_context_counts(all_fetched),
                 "foreign_parents_skipped": _x_scraper.last_batch_foreign_skipped,
                 "replies_before_floor": _x_scraper.last_batch_before_floor},
    )
    append_ingest_entry(
        source_name="X/Twitter",
        source_tier=0,
        documents_added=total_stored,
        documents_skipped=len(all_fetched) - total_stored,
        status=status,
        extra=coverage,
    )
    if failed:
        raise RuntimeError(f"{coverage}. Nepilnīgi pārbaudīti: " + ", ".join(failed))
    return results


def fetch_all_mentions(*, require_complete: bool = False) -> list[dict]:
    """Fetch X/Twitter mentions for all active tracked politicians.

    Builds handle_to_pid mapping from social_accounts, calls fetch_mentions(),
    stores results as documents with platform='x_mention' and politician junction links.

    Returns stored mentions. The routine requires a successful step and raises
    after recording incomplete results, without undoing stored mentions.
    """
    db = _db_mod.get_db()
    accounts = db.execute(
        "SELECT opponent_id, handle FROM social_accounts WHERE platform = 'twitter' AND active = TRUE"
    ).fetchall()
    db.close()

    if not accounts:
        log_action("mentions_fetch", status="skipped", error_message="No active Twitter accounts")
        append_ingest_entry(source_name="X/Mentions", status="skipped", error="Nav aktīvu X kontu")
        if require_complete:
            raise RuntimeError("Nav aktīvu X kontu")
        return []

    # Build handle -> politician_id mapping
    handle_to_pid = {a["handle"]: a["opponent_id"] for a in accounts}

    # Reset client before search — after fetch_all_twitter() the client's
    # transaction state can become stale, causing SearchTimeline 404 errors
    reset_pool()

    try:
        mentions, query_errors = asyncio.run(fetch_mentions(handle_to_pid))
    except Exception as e:
        log_action(
            "mentions_fetch",
            status="failure",
            error_message=f"Mentions fetch error: {e}",
            details={"strategy": x_mentions.last_run_strategy},
        )
        append_ingest_entry(source_name="X/Mentions", status="failure",
                            error="X pieminējumu ielāde pārtrūka")
        raise

    strategy = x_mentions.last_run_strategy
    raw_n = len(mentions)

    # 2026-09-25: the project's own account (@AtminaLV) tags the people it
    # summarises, so its threads come back through this path as "mentions" —
    # the third write path the 2026-09-19 guard missed (PROJECT_X_HANDLES in
    # src/matcher.py). Drop them before counting, so a run that only saw our
    # own thread is not reported as a silent drop.
    # 2026-10-14 (C8): a retweet of our thread carries the retweeter's URL.
    from src.matcher import is_project_account_retweet, is_project_account_url
    mentions = [
        m for m in mentions
        if not is_project_account_url(m.get("source_url"))
        and not is_project_account_retweet(m.get("text"))
    ]

    # Store each mention as a document
    stored = []
    for mention in mentions:
        text = mention.get("text", "")
        if len(text) < 30:  # lower threshold than regular tweets — mentions can be short
            continue

        lang = mention.get("lang")
        if lang not in ("lv", "ru", "en"):
            lang = "lv"

        # Build junction links: author as subject + all mention targets
        politician_links = []
        if mention.get("opponent_id"):
            politician_links.append((mention["opponent_id"], "subject"))
        for target_pid in mention["mention_target_ids"]:
            politician_links.append((target_pid, "mention_target"))

        if politician_links:
            doc_id = insert_document(
                content=text,
                politician_links=politician_links,
                source_id=None,
                platform="x_mention",
                language=lang,
                source_url=mention.get("source_url"),
                published_at=mention.get("created_at"),
                reply_count=mention.get("reply_count"),
                retweet_count=mention.get("retweet_count"),
                favorite_count=mention.get("favorite_count"),
            )
            if doc_id:
                stored.append({**mention, "doc_id": doc_id})

    # „Atnesu daudz, saglabāju nulli" NAV panākums — tā ir klusa nomešana, un
    # tieši tā 2026-08-01 izmeklēšanā izrādījās 5 nulles dienas no 25. Cēlonis:
    # `timeline` stratēģija skenē izsekoto politiķu PAŠU taimlīnes, bet tos pašus
    # tvītus `fetch_all_twitter()` jau ir saglabājis dažas minūtes agrāk, tāpēc
    # katrs trāpa `insert_document()` content_hash dublikāta zarā un atgriež
    # None. Mērīts: 07-15 fetched 262 / stored 0, 07-20 fetched 258 / stored 0 —
    # abi ar errors 0 un statusu „success", un 0 mention_target junction rindām.
    fetched_n, stored_n = len(mentions), len(stored)
    error_msg = None
    if not raw_n and not query_errors:
        status = "failure"
        error_msg = (f"X pieminējumi ({strategy}): tukša atbilde pirms filtrēšanas "
                     f"(kontu skaits — {len(handle_to_pid)}). Pārbaudi avotu.")
    elif fetched_n and not stored_n:
        status = "failure"
        error_msg = (
            f"{fetched_n} pieminējumi atnesti, 0 saglabāti (stratēģija: {strategy}) — "
            "klusa nomešana; ja stratēģija ir 'timeline', tie visdrīzāk ir jau "
            "ievāktie izsekoto politiķu tvīti, kurus content_hash dedup noraida"
        )
    elif query_errors:
        # Errors can include retries or batches. Account count is not a denominator.
        status = "partial" if stored_n else "failure"
        error_msg = (f"X pieminējumi ({strategy}): kļūdu skaits {query_errors}, "
                     f"iegūti {fetched_n}, saglabāti {stored_n}")
    else:
        status = "success"

    # `timeline` nav līdzvērtīga `search`: tā redz TIKAI izsekoto autoru
    # savstarpējos pieminējumus, ne publisko sarunu par politiķiem. Pārslēgšanās
    # uz to notiek klusi (pūla veselības fallback), tāpēc seguma sašaurinājumam
    # jābūt redzamam pašam par sevi, arī tad, kad kaut kas tika saglabāts.
    coverage_note = None
    if strategy == "timeline":
        if status == "success" and x_mentions._resolve_strategy(None) == "search":
            status = "partial"  # automatic fallback missed the requested public search
        coverage_note = (
            "stratēģija timeline — šaurs segums: tikai izsekoto autoru savstarpējie "
            "pieminējumi, publiskā saruna par politiķiem netiek meklēta"
        )

    log_action(
        "mentions_fetch",
        status=status,
        error_message=error_msg or coverage_note,
        details={"fetched": fetched_n, "stored": stored_n, "errors": query_errors,
                 "strategy": strategy},
    )

    # `status` bija iekodēts cieti kā "success", tāpēc wiki ingest žurnāls rādīja
    # zaļu X/Mentions rindu arī dienās, kad saglabāti 0 dokumenti — operatora
    # galvenā virsma melo tieši tad, kad tai vajadzētu brīdināt.
    append_ingest_entry(
        source_name="X/Mentions",
        source_tier=0,
        documents_added=stored_n,
        documents_skipped=fetched_n - stored_n,
        status=status,
        error=error_msg,
        extra=coverage_note,
    )
    if require_complete and status != "success":
        raise RuntimeError(error_msg or coverage_note)
    return stored
