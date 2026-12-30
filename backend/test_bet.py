import random

import pytest

from backend.actor import Settings
from backend.game import Game


def start():
    g = Game(["1", "2", "3"], lambda: g.time, random.Random(2), Settings("bet", 1, 60))
    g.time = 0
    for u in g.players:
        g.command(u, "player.ready", {"ready": True})
    g.command("1", "game.start", {})
    return g


def ready(g, word):
    for u in g.players:
        if g.target(u) == "1":
            g.command(u, "word.submit", {"confirmed": True, "word": word})
        else:
            g.command(u, "word.submit", {"confirmed": True, "auto": True})
    g.time += 3
    assert g.tick() and g.phase == "PLAYING"
    assert g.deadline is None
    g.time += 10


def speak(g, text, uid=1):
    g.speech_result(
        g.round_id, "1", len(g.versions["1"]), uid, g.start + 1, g.start + 2, text
    )


def advance(g, action):
    g.command("1", "game.next_round", {"action": action})
    g.time += 3
    assert g.tick() and g.phase == "ROUND_PREPARING"


def test_bet_carry_and_finish():
    g = start()
    ready(g, "축구")
    g.time += 86400
    assert not g.tick()
    for user, action in [("1", "bad"), ("2", "replace")]:
        with pytest.raises(ValueError):
            g.command(user, "game.next_round", {"action": action})
    with pytest.raises(ValueError):
        g.command("1", "word.guess", {"guess": "축구", "expected_word_version": 1})
    speak(g, "축구 축구는")
    speak(g, "축구 축구는")
    assert g.score["1"] == 98 and not g.effects
    for user in g.players:
        snap = g.view(user)
        assert not snap["hits"] and not snap["history"]
        assert all(p["score"] == 0 for p in snap["players"])
    advance(g, "accumulate")
    assert not g.view("1")["history"]
    setter = next(u for u in g.players if g.target(u) == "1")
    assert g.view(setter)["me"]["carried"] == ["축구"]
    with pytest.raises(ValueError):
        g.command(setter, "word.submit", {"word": "축구", "confirmed": True})
    ready(g, "야구")
    assert "word" not in next(p for p in g.view("1")["players"] if p["id"] == "1")
    speak(g, "축구 야구")
    assert g.score["1"] == 96
    advance(g, "replace")
    ready(g, "농구")
    g.command("1", "game.stop", {})
    speak(g, "농구 야구 축구")
    g.time += 3
    assert g.tick() and g.phase == "FINISHED"
    assert g.score["1"] == 92 and g.bet_results["1"]["hits"] == 5
    assert [r["1"]["hits"] for r in g.history] == [2, 2, 1]
    assert g.history[1]["1"]["counts"] == {"축구": 1, "야구": 1}
    assert g.view("1")["ranks"]["1"] == 3 and not g.effects


def test_bet_unlimited_and_pause():
    g = start()
    for _ in range(14):
        g.time += 60
        assert g.tick()
        g.time += 3
        assert g.tick()
        advance(g, "accumulate")
    ready(g, "야구")
    speak(g, "야구")
    event = next(iter(g.hits))
    with pytest.raises(ValueError):
        g.command("1", "violation.appeal", {"violation_id": event})
    g.command("1", "game.pause", {})
    g.command("1", "game.stop", {})
    assert len(g.history) == 15 and g.score["1"] == 99
    assert set(g.ranking().values()) == {1, 3}
    g.command("1", "game.rematch", {})
    assert not g.history and g.phase == "WAITING"


def test_bet_muted_pause_and_threshold():
    g = start()
    g.set_input_muted({"1", "3"})
    ready(g, "축구")
    assert g.view("1")["me"]["input_muted"]
    assert not g.view("2")["me"]["input_muted"]
    g.time += 590
    g.command("1", "game.pause", {})
    g.time += 700
    g.command("1", "game.resume", {})
    g.set_input_muted({"3"})
    g.time += 1200
    for n in range(4):
        a = g.start + 610 + n * 3
        g.speech_result(g.round_id, "1", 1, n, a, a + 3, "", epoch=g.epoch)
    g.command("1", "game.stop", {})
    g.time += 3
    g.tick()
    assert g.bet_results["1"]["eligible_seconds"] == 1200
    assert g.bet_results["3"]["eligible_seconds"] == 0
    assert g.score == {"1": 100, "2": 97, "3": 100}
    assert g.view("2")["ranks"]["2"] == 3


def test_bet_combines_short_rounds_once():
    g = start()
    for _ in range(3):
        ready(g, "축구")
        g.time += 90
        advance(g, "replace")
    g.command("1", "game.stop", {})
    assert set(g.score.values()) == {97}
    assert set(g.ranking().values()) == {1}


def test_bet_voice_mask_and_blind_sound():
    import asyncio
    from types import SimpleNamespace

    from backend.actor import Actor
    from backend.live import HEADER, Live

    g = start()
    ready(g, "축구")
    live = Live(Actor(g))
    live.status = "listening"
    live.versions = [1, 1, 1]
    live.worker.proc = SimpleNamespace(returncode=None)

    async def feed():
        stream = asyncio.StreamReader()
        live.node = SimpleNamespace(stdout=stream, returncode=None)
        stream.feed_data(HEADER.pack(253, 6, 0, 0, 0))
        stream.feed_eof()
        with pytest.raises(asyncio.IncompleteReadError):
            await live.read()

    asyncio.run(feed())
    assert g.input_muted == {"2", "3"}
    messages = []
    live.write = messages.append
    live.sound_state = live.counters()
    speak(g, "축구")
    live.sync()
    assert not messages and g.score["1"] == 99


def test_bet_negative_scores_and_tied_last():
    g = start()
    ready(g, "축구")
    assert set(g.score.values()) == {100}
    for u in ("1", "2"):
        word = g.versions[u][0]["word"]
        for n in range(101):
            g.speech_result(g.round_id, u, 1, n, g.start + 1, g.start + 2, word)
    g.command("1", "game.stop", {})
    g.time += 3
    assert g.tick()
    assert g.score == {"1": -1, "2": -1, "3": 100}
    assert g.ranking() == {"1": 2, "2": 2, "3": 1}
    assert g.bet_results["1"]["hits"] == 101
