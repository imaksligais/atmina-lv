"""A locked or suspended X account must not cost the politician their timeline.

Measured 2026-12-09: two of five pool accounts (cookie files 2.json, 3.json)
were locked by X (`AccountLocked`, error 326). `fetch_user_tweets` returned []
on the first lookup error instead of trying the next slot, so every handle that
round-robin put on a locked slot lost its timeline — 81 of 181 accounts — while
`social_fetch_all` still logged `success`.
"""
from __future__ import annotations

import asyncio
from datetime import datetime

from twikit.errors import AccountLocked, AccountSuspended

import src.x_scraper as xs
from src.x_pool import XClientPool


class FakeUser:
    id = "42"
    screen_name = "deputats"
    statuses_count = 10


class FakeTweet:
    def __init__(self, tid):
        self.id = tid
        self.full_text = self.text = f"Tvīts {tid} par budžetu."
        self.user = FakeUser()
        self.lang = "lv"
        self.created_at_datetime = datetime(2026, 12, 9, 12, 0, 0)
        self.reply_count = self.retweet_count = self.favorite_count = 0
        self.retweeted_tweet = None


class DeadClient:
    def __init__(self, exc):
        self.exc = exc

    async def get_user_by_screen_name(self, handle):
        raise self.exc


class GoodClient:
    async def get_user_by_screen_name(self, handle):
        return FakeUser()

    async def get_user_tweets(self, user_id, tweet_type, count):
        return [FakeTweet("101"), FakeTweet("100")]


def _pool(clients):
    pool = XClientPool(slot_count=len(clients))
    pool._clients = dict(enumerate(clients))
    return pool


def test_locked_and_suspended_slots_fall_through_to_a_working_one(monkeypatch):
    pool = _pool([
        DeadClient(AccountLocked("Your account is locked.")),
        DeadClient(AccountSuspended('status: 429, message: "Rate limit exceeded"')),
        GoodClient(),
    ])

    async def fake_get_pool():
        return pool

    monkeypatch.setattr(xs, "get_pool", fake_get_pool)

    tweets = asyncio.run(xs.fetch_user_tweets("deputats"))

    assert len(tweets) == 2, f"expected 2 tweets from the working slot, got {len(tweets)}"
    # The dead slots are parked, so the next handle does not hit them again.
    assert pool.get_next_slot() == 2


def test_fetch_by_ids_moves_past_a_suspended_slot(monkeypatch):
    """2026-12-24: the first slot was the suspended account and all 27 ids came back empty."""
    class Dead:
        async def get_tweets_by_ids(self, ids):
            raise AccountSuspended("Your account is suspended")

    class Good:
        async def get_tweets_by_ids(self, ids):
            return [FakeTweet(i) for i in ids]

    pool = _pool([Dead(), Good()])

    async def fake_pool():
        return pool

    monkeypatch.setattr(xs, "get_pool", fake_pool)
    assert set(asyncio.run(xs.fetch_tweets_by_ids(["100", "101"]))) == {"100", "101"}
