"""X kursors (`social_accounts.last_post_id`) nedrīkst klusi noklusināt kontu.

2026-12-09: satiksmes ministra kursors stāvēja pie 2018. gada tvīta, jo ID
salīdzināja kā tekstu — 18 ciparu «972…» ir «lielāks» par 19 ciparu «2130…».
Tā vecais tvīts izgāja kā jauns, kļuva par kursoru, un pēc tam visi īstie
jaunie tvīti tika izlaisti. Tajā pašā vakarā 81 tukša laika josla: kursoru
pārbīdīja atbildes, un pārielāde ar `since_id` vecākus tvītus vairs neredzēja.
"""
import pytest

from src import social as social_mod
from tests.test_social import tmp_social_db  # noqa: F401
from tests.test_x_context_e2e import FakeTweet, _docs, _install_pool, db  # noqa: F401

OLD18 = "972035648604471296"
NEW19 = "2126322827603149203"
NEWER19 = "2130603599910543512"


def _tw(tid, author="TestaPolitikis"):
    return FakeTweet(tid, author, f"Tvīts {tid}: budžeta grozījumus izskatīsim komisijā šonedēļ.")


@pytest.mark.parametrize("run", ["fetch_all_twitter", "fetch_twitter"])
@pytest.mark.parametrize(
    ("cursor", "tweets", "replies", "stored", "cursor_after"),
    [
        pytest.param(OLD18, [_tw(NEW19), _tw(OLD18)], [], {NEW19}, NEW19,
                     id="18-ciparu kursors neizlaiž jaunus tvītus"),
        pytest.param(NEW19, [_tw(OLD18)], [_tw(NEWER19)], {NEWER19}, NEW19,
                     id="vecs tvīts nav jauns un nekļūst par kursoru"),
        pytest.param(OLD18, [], [_tw(NEWER19)], {NEWER19}, OLD18,
                     id="atbildes kursoru nebīda, ja laika josla tukša"),
        pytest.param(None, [_tw(OLD18), _tw(NEW19)], [], {OLD18, NEW19}, NEW19,
                     id="kursors ir lielākais, ne pirmais"),
        pytest.param(NEW19, [_tw(NEWER19, "TestaPOLITIKIS")], [], {NEWER19}, NEWER19,
                     id="roktura lielie burti X adresē kursoru neaptur"),
    ],
)
def test_cursor_only_moves_forward_on_own_timeline(
        db, monkeypatch, run, cursor, tweets, replies, stored, cursor_after):  # noqa: F811
    db.execute("UPDATE social_accounts SET active = 0 WHERE handle != 'TestaPolitikis'")
    db.execute("UPDATE social_accounts SET last_post_id = ? WHERE handle = 'TestaPolitikis'", (cursor,))
    db.commit()
    acc_id = db.execute("SELECT id FROM social_accounts WHERE handle = 'TestaPolitikis'").fetchone()[0]
    _install_pool(monkeypatch, {("TestaPolitikis", "Tweets"): tweets,
                                ("TestaPolitikis", "Replies"): replies})

    if run == "fetch_all_twitter":
        social_mod.fetch_all_twitter()
    else:
        social_mod.fetch_twitter(acc_id)

    assert {u.rsplit("/", 1)[1] for u in _docs(db)} == stored
    row = db.execute("SELECT last_post_id, last_fetched FROM social_accounts WHERE id = ?",
                     (acc_id,)).fetchone()
    assert row["last_post_id"] == cursor_after
    assert row["last_fetched"], "konts ar jauniem ierakstiem netika atzīmēts kā ielādēts"
