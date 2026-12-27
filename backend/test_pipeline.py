import asyncio
from dataclasses import replace

from backend.actor import Actor
from backend.pipeline import Chunk, Pipeline
from backend.test_game import play


def make(local):
    g = play()
    a = Actor(g)
    p = Pipeline(a, local, "channel", limit=2)
    c = Chunk(a.id, g.id, g.round_id, g.epoch, "1", 1, "u", 38, 39, bytes(32000))
    return g, p, c


def test_internal_boundary():
    async def recognize(data):
        return g.versions["1"][0]["word"]

    g, p, c = make(recognize)
    assert not p.submit(c, "channel", False)
    p.consent("1", True)
    assert not p.submit(c, "other", False)
    assert not p.submit(c, "channel", True)
    assert not p.submit(replace(c, epoch=9), "channel", False)
    assert p.submit(c, "channel", False)
    asyncio.run(p.step())
    assert g.score["1"] == 90 and not g.effects


def test_withdraw_during_recognition():
    async def scenario():
        started = asyncio.Event()

        async def wait(data):
            started.set()
            await asyncio.sleep(10)

        g, p, c = make(wait)
        p.consent("1", True)
        p.submit(c, "channel", False)
        p.submit(c, "channel", False)
        t = asyncio.create_task(p.step())
        await started.wait()
        p.consent("1", False)
        await t
        assert g.phase == "PAUSED" and not p.queue and not g.hits

    asyncio.run(scenario())


def test_backpressure():
    g, p, c = make(None)
    p.consent("1", True)
    for _ in range(3):
        p.submit(c, "channel", False)
    assert g.phase == "PAUSED" and not p.queue
