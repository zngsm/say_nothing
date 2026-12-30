import asyncio
from dataclasses import replace
from types import SimpleNamespace

import pytest

from backend.actor import Actor
from backend.live import Live
from backend.pipeline import Chunk, Pipeline
from backend.pronunciation import CARDS
from backend.test_party import make


def start():
    g = make("pronounce", 3)
    with pytest.raises(ValueError):
        g.command("0", "game.start", {})
    g.ready.update(g.players)
    g.command("0", "game.start", {})
    return g


def hear(g, text, uid="a"):
    d = g.party
    d.consume(
        g,
        SimpleNamespace(
            start=g.now(),
            end=g.now(),
            user=d.reader,
            version=d.turn,
            round_id=g.round_id,
            uid=uid,
        ),
        text,
    )


def test_chain_and_penalty():
    g = start()
    d = g.party
    directions = set()
    for i in range(35):
        previous = d.cards.copy()
        u = d.reader
        assert u == str(i % 3)
        g.command(u, "party.draw", {})
        if previous:
            directions.add(d.side)
            g.command(
                u, "party.place", {"position": 0 if d.side == "left" else len(previous)}
            )
        assert (d.cards[1:] if d.side == "left" else d.cards[:-1]) == previous
        with pytest.raises(ValueError):
            g.command(u, "party.draw", {})
        hear(g, " ".join(d.cards))
        assert d.last["passed"] and not g.effects
    assert directions == {"left", "right"}
    g.command("2", "party.draw", {})
    g.command("2", "party.place", {"position": 1})
    hear(g, "아무거나")
    assert g.score["2"] == -1 and not d.cards and d.reader == "0"
    g.command("0", "game.stop", {})
    assert g.view("2")["ranks"]["2"] == 3
    g.command("0", "game.rematch", {})
    assert g.phase == "WAITING" and not g.ready and not g.party.cards


@pytest.mark.parametrize("card", list(CARDS))
def test_spellings(card):
    for variant in CARDS[card]:
        g = start()
        g.party.deck = [card]
        g.command("0", "party.draw", {})
        for i, ch in enumerate(variant):
            hear(g, ch, str(i))
        assert g.party.last["passed"]


def test_silence_and_partial():
    g = start()
    d = g.party
    d.deck = ["원리"]
    g.command("0", "party.draw", {})
    g.time = g.deadline
    assert g.tick() and d.stage == "retry" and g.score["0"] == 0
    g.command("0", "party.draw", {})
    assert d.cards == ["원리"]
    hear(g, "월")
    g.time = g.deadline
    assert g.tick() and g.score["0"] == -1


def test_audio_gate_and_split():
    g = start()
    actor = Actor(g)
    d = g.party
    d.deck = ["원리"]
    g.command("0", "party.draw", {})
    l = Live(actor)
    l.status = "ready"
    l.node = l.worker.proc = SimpleNamespace(returncode=None)
    writes = []
    l.write = writes.append
    l.sync()
    assert writes == [[1, 0, 0]]
    g.time = 3
    results = iter(["월", "리!"])

    async def local(_):
        return next(results)

    p = Pipeline(actor, local, "discord")
    c = Chunk(actor.id, g.id, g.round_id, g.epoch, "0", 1, "a", 1, 2, bytes(32000))
    assert not p.submit(c, "discord", False)
    for u in g.players:
        p.consent(u, True)
    assert not p.submit(replace(c, user="1"), "discord", False)
    assert not p.submit(replace(c, version=0), "discord", False)
    assert not p.submit(c, "discord", True)
    for chunk in [c, replace(c, uid="b", start=2, end=3)]:
        assert p.submit(chunk, "discord", False)
        asyncio.run(p.step())
    assert d.last["passed"] and d.reader == "1" and g.score["0"] == 0
    assert not p.submit(c, "discord", False)
    l.sync()
    assert writes[-1] == []
    assert "월" not in str(g.view("0"))


@pytest.mark.parametrize(
    "card,spoken,reason",
    [
        ("원리", "워, 원리", "mismatch"),
        ("원리", "월 월리", "repeat"),
        ("원리", "월리 월리", "repeat"),
        ("경찰청 창살", "경찰 경찰청 창살", "repeat"),
        ("경찰청 창살", "경찰청 창 창살", "repeat"),
        ("경찰청 창살", "경찰청 찰상", "mismatch"),
        ("단단한 단추", "단단한 단추", None),
        ("새 삽 세 자루", "세 삽 새 자루", None),
        ("원리", "월리", None),
    ],
)
def test_reading_rhythm(card, spoken, reason):
    g = start()
    g.party.deck = [card]
    g.command("0", "party.draw", {})
    hear(g, spoken)
    assert g.party.last.get("reason") == reason
    assert g.party.last["passed"] == (reason is None)
    assert g.score["0"] == (-1 if reason else 0)


@pytest.mark.parametrize(
    "between,delay,passed",
    [(False, 1.49, True), (False, 1.5, False), (True, 2.9, True), (True, 3, False)],
)
def test_pauses(between, delay, passed):
    g = start()
    d = g.party
    g.command("0", "party.draw", {})
    d.cards = ["원리", "신라"]
    hear(g, "월리" if between else "월")
    g.time = delay
    hear(g, "실라" if between else "리 실라", "b")
    assert d.last["passed"] == passed
    if not passed:
        assert d.last["reason"] == "pause"
        assert d.last["card"] == (2 if between else 1)


def test_audio_time_not_processing_delay(monkeypatch):
    import struct

    from backend.live import HEADER

    g = start()
    g.command("0", "party.draw", {})
    l = Live(Actor(g))
    l.pipe.consent("0", True)
    g.time = 8
    monkeypatch.setattr("backend.live.time.time", lambda: 100)

    async def send():
        stream = asyncio.StreamReader()
        l.node = SimpleNamespace(stdout=stream)
        stream.feed_data(
            HEADER.pack(0, 1, 99000, 12, 3840 * 50)
            + struct.pack("<d", 98020)
            + bytes(3840 * 50)
        )
        stream.feed_eof()
        with pytest.raises(asyncio.IncompleteReadError):
            await l.read()

    asyncio.run(send())
    assert len(l.pipe.queue) == 1
    assert l.pipe.queue[0].start == 6 and l.pipe.queue[0].end == 7


def test_shuffled_deck():
    assert len(CARDS) == len({card.replace(" ", "") for card in CARDS}) == 300
    g = start()
    d = g.party
    drawn = []
    for _ in CARDS:
        g.command(d.reader, "party.draw", {})
        drawn.append(d.cards[0])
        d.resolve(g, False)
    assert set(drawn) == set(CARDS)
    assert drawn != list(CARDS)
    g.command(d.reader, "party.draw", {})
    assert len(d.deck) == 299


@pytest.mark.parametrize("pos", [0, 1, 2])
def test_place_anywhere(pos):
    g = start()
    d = g.party
    d.cards = ["원리", "신라"]
    d.deck = ["국물"]
    g.command("0", "party.draw", {})
    assert d.stage == "place" and g.deadline is None and not d.accepts(g, "0", d.turn)
    assert g.view("1")["party"]["pending"] == "국물"
    for uid, cmd, payload in [
        ("0", "party.draw", {}),
        ("1", "party.place", {"position": 1}),
        *(("0", "party.place", {"position": i}) for i in (-1, 3, None, True, 1.2)),
    ]:
        with pytest.raises(ValueError):
            g.command(uid, cmd, payload)
    assert d.cards == ["원리", "신라"]
    g.command("0", "party.place", {"position": pos})
    expected = ["원리", "신라"]
    expected.insert(pos, "국물")
    assert d.cards == expected and d.position == pos and d.pending is None
    with pytest.raises(ValueError):
        g.command("0", "party.place", {"position": 0})
    hear(g, " ".join(expected))
    assert d.last["passed"]
