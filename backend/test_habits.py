import asyncio
from dataclasses import replace

import pytest

from backend.habits import Habits
from backend.test_game import begin
from backend.test_pipeline import make
from backend.topics import related


def test_opt_in_dedup_restart_and_delete(tmp_path):
    path = tmp_path / "stats.sqlite"
    store = Habits(path, "g")

    async def recognize(_):
        return "근데 근데 임의문자열"

    g, pipe, c = make(recognize)
    pipe.actor.observe = store.observe
    pipe.consent("1", True)

    async def feed(uid):
        assert pipe.submit(replace(c, uid=uid), "channel", False)
        await pipe.step()

    try:
        asyncio.run(feed("a"))
        assert store.load("1") is None
        g.habits["1"] = store.preference("1", True)
        for uid in ["b", "b", "c", "d"]:
            asyncio.run(feed(uid))
        assert store.load("1") == {"근데": 3}
        assert store.load("2") is None
        assert "임의문자열" not in str(list(store.db.iterdump()))
        assert "habits" not in g.view("2")
    finally:
        store.db.close()
    other = Habits(path, "other")
    assert other.load("1") is None
    other.db.close()
    store = Habits(path, "g")
    assert store.load("1") == {"근데": 3}
    assert store.preference("1", False) is None
    assert not store.db.execute("SELECT * FROM counts").fetchall()
    store.db.close()


def test_weights_preview_and_fallback(monkeypatch):
    g = begin()
    target = g.target("1")
    g.habits[target] = {"근데": 7, "아니": 2}
    q = "스포츠"
    with pytest.raises(ValueError):
        g.suggest("2", preview=q)
    for pick in [0, 39, 40, 69, 70, 89, 90, 99]:
        monkeypatch.setattr(g.rng, "randrange", lambda limit, n=pick: n)
        pool = set(g.weighted_pool(target, q, set()))
        if pick < 40:
            assert pool == {"근데"}
        elif pick < 70:
            assert pool == set(related(q))
        elif pick < 90:
            assert "아니" in pool and "누나" not in pool
        else:
            assert pool == {"누나", "형님", "언니", "오빠"}
    monkeypatch.setattr(g.rng, "randrange", lambda limit: 0)
    g.command("1", "question.submit", {"text": q, "confirmed": True})
    assert g.suggest("1") == "근데"
    assert g.suggest("1") in related(q)
    assert g.question == q
    g.lock()
    assert g.versions[target][0]["word"] == "근데"
    g.assign(target)
    assert g.versions[target][-1]["word"] in related(q)


def test_unconfirmed_draft_can_change_before_ready():
    g = begin()
    g.command("1", "question.submit", {"text": "영화", "confirmed": True})
    for u in ("2", "3"):
        g.command(u, "word.submit", {"auto": True, "confirmed": True})
    g.command("1", "word.submit", {"word": "근데", "confirmed": False})
    assert g.phase == "ROUND_PREPARING" and g.confirmed
    assert g.view("1")["me"]["draft"] == "근데"
    assert g.view("2")["me"]["draft"] == ""
    g.command("1", "word.submit", {"auto": True, "confirmed": True})
    assert g.phase == "COUNTDOWN" and g.used <= set(related("영화"))
