import random

import pytest

from backend.actor import Actor, Rooms, Settings
from backend.game import Game


def begin(mode="score", n=3, seed=1, *, duo_test=False):
    g = Game(
        list(map(str, range(1, n + 1))),
        lambda: g.time,
        random.Random(seed),
        Settings(mode, 1, 60),
        duo_test=duo_test,
    )
    g.time = 0
    for u in g.players:
        g.command(u, "player.ready", {"ready": True})
    g.command("1", "game.start", {})
    return g


def ready_at_30(g):
    if not g.confirmed:
        g.command(g.host, "question.submit", {"text": "", "confirmed": True})
    g.time = 30
    for u in g.players:
        g.command(u, "word.submit", {"auto": True, "confirmed": True})
    assert g.phase == "COUNTDOWN"


def play(mode="score"):
    g = begin(mode)
    ready_at_30(g)
    g.time = 33
    assert g.tick()
    g.time = 40
    return g


def hit(g, u="1", v=1, a=34, b=39):
    g.speech_result(g.round_id, u, v, (u, v), a, b, g.versions[u][v - 1]["word"])


@pytest.mark.parametrize("n", [3, 6, 10])
def test_T02_06_T20(n):
    for seed in range(15):
        g = begin(n=n, seed=seed)
        assert set(map(g.target, g.players)) == set(g.players)
        g.command("1", "question.submit", {"text": "오늘은?", "confirmed": True})
        for u in g.players:
            assert u != g.target(u) and g.suggest(u) != g.suggest(u)
            g.command(u, "word.submit", {"word": "피자", "confirmed": True})
        with pytest.raises(ValueError):
            g.command("2", "question.submit", {"text": "", "confirmed": True})
        with pytest.raises(ValueError):
            g.command("1", "question.submit", {"text": "", "confirmed": True})
        assert g.phase == "COUNTDOWN" and not g.tick() and len(g.used) == n
        for u in g.players:
            s = g.view(u)
            assert s["question"] and all(
                ("word" in p) == (p["id"] != u) for p in s["players"]
            )


@pytest.mark.parametrize("mode", ["score", "survival"])
def test_T07_18(mode):
    g = play(mode)
    actor = Actor(g)
    cmd = {
        "command_id": "x",
        "game_id": g.id,
        "round_id": g.round_id,
        "type": "word.guess",
        "payload": {"guess": g.versions["1"][0]["word"], "expected_word_version": 1},
    }
    assert actor.send("1", cmd) == actor.send("1", cmd)
    assert g.attempts["1"] == 2
    cmd.update(command_id="y")
    cmd["payload"]["expected_word_version"] = 2
    with pytest.raises(ValueError):
        actor.send("1", cmd)
    hit(g)
    hit(g)
    assert len(g.hits) == 1 and len(g.versions["1"]) == 2
    assert g.score["1"] == (95 if mode == "score" else 0)
    assert g.effects == ([("mute", "1")] if mode == "survival" else [])
    p = {"violation_id": next(iter(g.hits))}
    g.command("1", "violation.appeal", p)
    p["approved"] = True
    g.command("2", "violation.resolve", p)
    with pytest.raises(ValueError):
        g.command("2", "violation.resolve", p)
    assert not g.out
    g.effects.clear()
    g.time = 93
    g.tick()
    hit(g, "2")
    g.time = 96
    if mode == "survival":
        assert not g.tick()
        g.effects.clear()
    assert g.tick() and not g.tick()
    assert g.score["1"] == (110 if mode == "score" else 1)
    g.time = 111
    if mode == "survival":
        assert not g.tick()
    g.effects.clear()
    assert g.tick() and g.phase == "FINISHED"
    g.command("1", "game.rematch", {})
    assert not g.history and not g.ready


def test_T08_T15():
    g = play("survival")
    for u in g.players:
        hit(g, u)
    assert g.phase == "ROUND_SETTLING" and len(g.out) == 3
    g.time = 43
    assert not g.tick()
    g.effects.clear()
    g.tick()
    assert g.phase == "ROUND_RESULT"
    assert not any(g.score.values())


def test_T10_T13_T17():
    g = play()
    hit(g)
    g.time = 48
    hit(g, v=2, a=41, b=45)
    assert g.score["1"] == 90
    g.speech_result(g.round_id, "1", 2, "new", 44, 47, g.versions["1"][1]["word"])
    assert g.score["1"] == 80 and g.spoken("1") == 11 and not g.effects


def test_T01_T21_T29():
    for n in [2, 11]:
        with pytest.raises(ValueError):
            begin(n=n)
    g = play()
    with pytest.raises(ValueError):
        g.view("4")
    with pytest.raises(ValueError):
        g.command("2", "game.pause", {})
    rooms = Rooms()
    rooms.reserve("1", g)
    rooms.reserve("1", g, "other")
    with pytest.raises(ValueError):
        rooms.reserve("1", g)


def test_duo_requires_test_flag_and_two_players():
    with pytest.raises(ValueError):
        begin(n=2)
    with pytest.raises(ValueError):
        begin(n=1, duo_test=True)


def test_host_transfer_and_delegate():
    g = play()
    g.command("1", "game.transfer_host", {"player_id": "2"})
    assert g.view("2")["delegate"] == "1"
    with pytest.raises(ValueError):
        g.command("1", "game.stop", {})
    g.command("2", "game.pause", {})
    g.command("2", "game.transfer_host", {"player_id": "3"})
    g.command("3", "game.stop", {})
    g.command("3", "game.transfer_host", {"player_id": "2"})
    g.command("2", "game.rematch", {})
    actor = Actor(g)
    actor.roster("3", False)
    assert g.host == "2"
    actor.roster("2", False)
    assert g.host == "1"
