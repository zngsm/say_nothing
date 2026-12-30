"""Offline cross-layer acceptance checks. No Discord, model, or external I/O."""

import asyncio

import pytest

from backend.actor import Actor
from backend.ledger import Ledger
from backend.pipeline import Chunk, Pipeline
from backend.test_game import begin, ready_at_30
from backend.test_integration import FakePort
from poc.executor import Effects


@pytest.mark.parametrize("mode", ["score", "survival"])
def test_simultaneous_hits_are_scoped_to_speaker(mode):
    game = begin(mode, 2, duo_test=True)
    actor = Actor(game)
    ready_at_30(game)
    for game.time in (33, 40):
        actor.tick()
    words = {u: game.versions[u][0]["word"] for u in game.players}

    async def recognize(pcm):
        return words[str(pcm[0])]

    async def exercise():
        pipe = Pipeline(actor, recognize, "voice")
        for u in game.players:
            pipe.consent(u, True)
            c = Chunk(
                actor.id,
                game.id,
                game.round_id,
                game.epoch,
                u,
                1,
                "same-id",
                39,
                40,
                bytes([int(u)]) * 32000,
            )
            assert pipe.submit(c, "voice", False)
        await pipe.step()
        game.time += 0.5
        await pipe.step()

    asyncio.run(exercise())
    assert {h["player"] for h in game.hits.values()} == set(game.players)
    if mode == "survival":
        assert game.out == set(game.players)
        assert list(game.effects) == [("mute", u) for u in game.players]
    else:
        assert set(game.score.values()) == {90}
        assert not game.effects


@pytest.mark.parametrize("mode", ["score", "survival"])
@pytest.mark.parametrize("n", [2, 3, 6, 10])
def test_round_through_audio_queue_and_restore(mode, n, tmp_path):
    game = begin(mode, n, duo_test=n == 2)
    actor = Actor(game)
    port = FakePort()
    ledger = Ledger(tmp_path / "round.sqlite")
    effects = Effects(ledger, port, "guild", "voice")
    ready_at_30(game)
    game.time=33
    actor.tick()
    assert game.phase == "PLAYING"
    game.time = 40
    expected = {u: game.versions[u][0]["word"] for u in game.players}
    survivor = game.players[-1]

    async def recognize(pcm):
        user = str(pcm[0])
        return expected[user] if user != survivor else ""

    async def exercise():
        pipe = Pipeline(actor, recognize, "voice")
        for u in game.players:
            pipe.consent(u, True)
            chunk = Chunk(
                actor.id,
                game.id,
                game.round_id,
                game.epoch,
                u,
                1,
                "utt-" + u,
                36,
                40,
                bytes([int(u)]) * 128000,
            )
            assert pipe.submit(chunk, "voice", False)
        for _ in game.players:
            await pipe.step()
            assert effects.flush(game)

    try:
        asyncio.run(exercise())
        assert len(game.hits) == n - 1
        for u in game.players:
            rows = actor.snapshot(u)["players"]
            assert "word" not in next(p for p in rows if p["id"] == u)
        if mode == "survival":
            assert set(port.owned) == game.out == set(game.players[:-1])
            assert game.phase == "ROUND_SETTLING"
        else:
            assert not port.writes and not game.out
            for u in game.players[:-1]:
                assert game.score[u] == 90
                assert game.versions[u][-1]["word"] != expected[u]
            game.time = 93
            actor.tick()
        game.time += 3
        actor.tick()
        assert game.phase == "ROUND_RESULT"
        assert game.score[survivor] == (1 if mode == "survival" else 105)
        assert effects.flush(game)
        assert not ledger.pending() and not port.owned
        assert len(port.writes) == (2 * (n - 1) if mode == "survival" else 0)
        game.time += 15
        actor.tick()
        assert game.phase == "FINISHED"
        assert game.ranking()[survivor] == 1
    finally:
        ledger.db.close()


def test_cutoff_sent_once_and_remaining_pre_cut_audio_accepted(monkeypatch):
    from types import SimpleNamespace

    from backend.live import Live

    g = begin("survival", 2, duo_test=True)
    actor = Actor(g)
    ready_at_30(g)
    for g.time in (33, 40):
        actor.tick()
    live = Live(actor)
    live.node = live.worker.proc = SimpleNamespace(returncode=None)
    live.status = "listening"
    live.versions = [1, 1]
    live.pipe.consent("2", True)
    messages = []
    live.write = messages.append
    g.speech_result(g.round_id, "1", 1, "first", 39, 40, g.versions["1"][0]["word"])
    g.time += 0.125
    monkeypatch.setattr("backend.live.time.time", lambda: 100.125)
    live.sync()
    live.sync()
    assert messages == [{"effect": "mute", "seat": 0}, {"cutMs": 100000}]
    live.accept(1, 1, 100000, 10, bytes(3840 * 10))
    live.accept(1, 1, 100020, 10, bytes(3840 * 10))
    assert len(live.pipe.queue) == 1
    assert live.pipe.queue[0].end == g.cut
