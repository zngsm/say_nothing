import random

import pytest

from backend.actor import Actor
from backend.game import Game
from backend.liar_words import LIAR
from backend.party import FAMILY, LIAR_DECKS, PAIRS, PICKS, SPECIALIST, ladder


def make(kind, count=4):
    g = Game(
        [str(i) for i in range(count)], lambda: g.time, random.Random(5), lobby=True
    )
    g.time = 0
    g.command("0", "game.select", {"kind": kind})
    return g


def test_liar_projection_and_ballot():
    g = make("liar")
    with pytest.raises(ValueError):
        g.command("1", "party.start", {})
    g.command("0", "party.start", {})
    liar = g.party.liar
    for u in g.players:
        assert ("word" in g.view(u)["party"]) == (u != liar)
        with pytest.raises(ValueError):
            g.command(u, "party.vote", {"value": u})
    with pytest.raises(ValueError):
        g.command("0", "game.select", {"kind": "say"})
    for i, u in enumerate(g.players):
        assert "counts" not in g.view("0")["party"]
        g.command(u, "party.vote", {"value": liar if u != liar else g.target(u)})
        with pytest.raises(ValueError):
            g.command(u, "party.vote", {"value": liar})
    assert g.view("0")["party"]["caught"]
    assert g.phase == "PARTY"
    g.command(liar, "party.answer", {"value": g.party.word})
    assert g.view("0")["party"]["guess_result"] == "correct"
    assert g.phase == "FINISHED"
    g.command("0", "game.select", {"kind": "say"})
    assert not g.party and not g.ready and len(g.players) == 4
    assert "party" not in g.view("0")


@pytest.mark.parametrize("kind", ["pick", "balance"])
def test_vote(kind):
    g = make(kind)
    g.command("0", "party.start", {})
    for u in g.players:
        assert "counts" not in g.view(u)["party"]
        g.command(u, "party.vote", {"value": "0"})
    assert g.view("3")["party"]["counts"] == {"0": 4}
    assert g.phase == "PARTY"
    g.command("0", "game.stop", {})
    assert len(g.view("0")["party"]["results"]) == 1
    g.command("0", "game.rematch", {})
    assert not g.party.votes and g.phase == "WAITING"


def test_draws_and_ladder_paths():
    for n in range(2, 11):
        for seed in range(20):
            steps, bottom = ladder(n, random.Random(seed))
            ids = list(range(n))
            for i in steps:
                ids[i], ids[i + 1] = ids[i + 1], ids[i]
            assert ids == bottom
        g = make("teams", n)
        g.command("0", "party.start", {"teams": min(3, n)})
        groups = g.view("0")["party"]["teams"]
        assert sorted(u for team in groups for u in team) == g.players
        assert max(map(len, groups)) - min(map(len, groups)) <= 1
        g.command("0", "game.select", {"kind": "wheel"})
        g.command("0", "party.start", {})
        assert g.view("1")["party"]["winner"] in g.players
        g.command("0", "game.select", {"kind": "ladder"})
        g.command("0", "party.start", {})
        assert len(g.view("1")["party"]["labels"]) == n


def test_switch_idempotent():
    g = make("teams")
    a = Actor(g)
    cmd = {
        "type": "game.select",
        "payload": {"kind": "balance"},
        "game_id": g.id,
        "round_id": g.round_id,
        "command_id": "test",
    }
    assert a.send("0", cmd) == a.send("0", cmd)
    with pytest.raises(ValueError):
        a.send("0", dict(cmd, command_id="late"))
    assert g.party.kind == "balance"


def test_quiz_first_correct_wins_and_timeout():
    g = make("quiz")
    a = Actor(g)
    g.command(g.host, "party.start", {})
    for i in range(10):
        state = g.view("0")["party"]
        assert state["number"] == i + 1 and "answer" not in state
        cmd = {
            "type": "party.answer",
            "payload": {"value": "오답"},
            "command_id": str(i),
            "game_id": g.id,
            "round_id": g.round_id,
        }
        if i == 0:
            g.time += 15
            a.tick()
            assert g.party.public["solved"] is None
        else:
            a.send("1", cmd)
            assert g.view("1")["party"]["missed"] and not g.view("0")["party"]["missed"]
            correct = dict(cmd, payload={"value": " ".join(g.party.answers[0])})
            a.send("2", correct)
            with pytest.raises(ValueError):
                a.send("3", correct)
        assert "answer" in g.view("2")["party"]
        g.time += 2
        a.tick()
        with pytest.raises(ValueError):
            a.send("0", cmd)
    assert g.phase == "FINISHED" and g.score["2"] == 9 and sum(g.score.values()) == 9


@pytest.mark.parametrize("kind", ["pick", "balance"])
def test_poll_series(kind):
    g = make(kind)
    g.command("0", "party.start", {"rounds": 20})
    questions = set()
    for i in range(20):
        snapshot = g.view("1")["party"]
        questions.add(snapshot.get("options", snapshot["topic"]))
        assert snapshot["number"] == i + 1 and "counts" not in snapshot
        for u in g.players:
            g.command(u, "party.vote", {"value": "1"})
        if i < 19:
            with pytest.raises(ValueError):
                g.command("1", "party.next", {})
            old = g.round_id
            if i % 2:
                g.command("0", "party.next", {})
            else:
                g.time += 6
                assert g.tick()
            assert old != g.round_id
    assert g.phase == "FINISHED" and len(questions) == 20
    assert len(g.view("1")["party"]["results"]) == 20


def test_blind_liar():
    g = make("liar")
    for bad in [{"category": "없는 주제"}, {"variant": "bad"}]:
        with pytest.raises(ValueError):
            g.command("0", "party.start", bad)
    g.command("0", "party.start", {"category": "과일", "variant": "blind"})
    odd = g.party.liar
    for uid in g.players:
        view = g.view(uid)["party"]
        assert view["topic"] == "과일"
        assert not ({"role", "liar", "odd_word"} & view.keys())
        assert view["word"] == (g.party.other if uid == odd else g.party.word)
        assert g.party.other != g.party.word
        g.command(uid, "party.vote", {"value": odd if uid != odd else g.target(uid)})
    assert "word" not in g.view(odd)["party"]
    g.command(odd, "party.answer", {"value": g.party.other})
    result = g.view("1")["party"]
    assert result["guess_result"] == "wrong"
    assert result["odd_word"] == g.party.other and result["caught"]


def test_curated_pairs():
    assert len(LIAR) >= 30
    winter = LIAR["스포츠"]["동계 스포츠"]
    assert ["스키", "피겨스케이팅"] in winter
    assert ["스노우보드", "봅슬레이"] in winter
    assert ["피아니스트", "드러머"] in LIAR["직업"]["음악가"]
    for groups in LIAR.values():
        assert len(groups) >= 2
        seen = set()
        for pairs in groups.values():
            assert pairs
            for a, b in pairs:
                assert a.strip() and b.strip() and a != b
                key = frozenset((a, b))
                assert key not in seen
                seen.add(key)
        assert len(seen) >= 8


@pytest.mark.parametrize("category", [*LIAR, "랜덤"])
@pytest.mark.parametrize("variant", ["classic", "blind"])
def test_liar_topic_privacy(category, variant):
    g = make("liar")
    assert g.view("0")["party"]["categories"] == ["랜덤", *LIAR]
    g.command("0", "party.start", {"category": category, "variant": variant})
    topic = g.party.public["topic"]
    assert category in (topic, "랜덤")
    assert any(
        {g.party.word, g.party.other} == set(pair)
        for pairs in LIAR[topic].values()
        for pair in pairs
    )
    for uid in g.players:
        view = g.view(uid)["party"]
        assert view["topic"] == topic
        assert set(view) <= {
            "kind",
            "topic",
            "variant",
            "voted",
            "votes",
            "word",
            "role",
        }
        if variant == "blind":
            assert "role" not in view
            assert view["word"] == (
                g.party.other if uid == g.party.liar else g.party.word
            )
        else:
            assert ("word" in view) == (uid != g.party.liar)


@pytest.mark.parametrize("kind", ["pick", "balance"])
def test_recent_history_survives_rematch(kind):
    assert len(set(PICKS)) >= 300 and len(set(map(frozenset, PAIRS))) >= 500
    g = make(kind)
    seen = set()
    for _ in range(4):
        g.command("0", "party.start", {"rounds": 20})
        assert len(g.recent[kind]) == min(60, len(seen) + 1)
        contexts = set()
        for i in range(20):
            q = g.recent[kind][-1]
            assert q not in seen
            seen.add(q)
            family = FAMILY.get(q, q)
            assert family not in contexts
            contexts.add(family)
            for uid in g.players:
                g.command(uid, "party.vote", {"value": "1"})
            if i < 19:
                g.command("0", "party.next", {})
        g.command("0", "game.rematch", {})
    assert not make(kind).recent


def test_liar_recent_pairs():
    assert sum(map(len, LIAR_DECKS.values())) >= 1000
    g = make("liar")
    for category, pairs in LIAR_DECKS.items():
        previous = []
        for _ in range(25):
            g.command("0", "party.start", {"category": category, "variant": "blind"})
            pair = g.recent["liar", category][-1]
            assert pair not in previous[-min(20, len(pairs) - 1) :]
            if not previous:
                assert pair not in SPECIALIST
            previous.append(pair)
            g.command("0", "game.stop", {})
            g.command("0", "game.rematch", {})


@pytest.mark.parametrize("variant", ["classic", "blind"])
@pytest.mark.parametrize("outcome", ["correct", "wrong", "timeout", "escaped", "tie"])
def test_last_guess(variant, outcome):
    g = make("liar", 3)
    g.command("0", "party.start", {"variant": variant})
    d = g.party
    a, b = [u for u in g.players if u != d.liar]
    old = g.round_id
    for u, v in [
        (d.liar, a),
        (a, b if outcome == "tie" else d.liar),
        (b, a if outcome == "escaped" else d.liar),
    ]:
        g.command(u, "party.vote", {"value": v})
    if outcome not in ("escaped", "tie"):
        assert old != g.round_id and g.phase == "PARTY"
        for u in g.players:
            view = g.view(u)["party"]
            assert view["guessing"] and "word" not in view and "odd_word" not in view
        for user, guess in [(a, d.word), (d.liar, " "), (d.liar, "가" * 51)]:
            with pytest.raises(ValueError):
                g.command(user, "party.answer", {"value": guess})
        if outcome == "timeout":
            g.time = 30
            assert g.tick()
        else:
            g.command(
                d.liar,
                "party.answer",
                {"value": " ".join(d.word) if outcome == "correct" else "틀린답"},
            )
    assert g.phase == "FINISHED"
    assert g.view(a)["party"]["guess_result"] == (
        "escaped" if outcome == "tie" else outcome
    )
    with pytest.raises(ValueError):
        g.command(d.liar, "party.answer", {"value": d.word})
