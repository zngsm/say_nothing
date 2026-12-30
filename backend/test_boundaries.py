import pytest

from backend.actor import Actor, Settings
from backend.test_game import begin, hit, play


@pytest.mark.parametrize(
    "patch",
    [
        {"total_rounds": 0},
        {"round_seconds": 59},
        {"round_seconds": 601},
        {"mode": "other"},
        {"total_rounds": True},
    ],
)
def test_settings(patch):
    with pytest.raises(ValueError):
        Settings(**patch)


def test_T03_T05_T06():
    g = begin()
    with pytest.raises(ValueError):
        g.command("1", "word.submit", {"word": "치킨", "confirmed": True})
    with pytest.raises(ValueError):
        g.suggest("2")
    g.command("1", "question.submit", {"text": "오늘은?", "confirmed": False})
    assert "question" not in g.view("2")["me"] and not g.view("2")["question"]
    g.command("1", "question.submit", {"text": "오늘은?", "confirmed": True})
    g.command("1", "word.submit", {"word": "치킨", "confirmed": False})
    g.command("1", "word.submit", {"word": "게임", "confirmed": False})
    assert g.view("1")["me"]["draft"] == "게임"
    a = Actor(g)
    g.time = 60
    with pytest.raises(ValueError):
        a.send(
            "1",
            {
                "game_id": g.id,
                "round_id": g.round_id,
                "type": "word.submit",
                "command_id": "late",
                "payload": {"word": "사과", "confirmed": True},
            },
        )
    assert (
        a.sequence == 1
        and g.question == "오늘은?"
        and g.versions[g.target("1")][0]["word"] == "게임"
    )


def test_T12_T15_T17():
    g = play()
    for i in range(3):
        g.command("2", "word.guess", {"guess": "오답", "expected_word_version": 1})
        g.time += 5
    with pytest.raises(ValueError):
        g.command("2", "word.guess", {"guess": "오답", "expected_word_version": 1})
    g.time = 94
    hit(g, "1", 1, 92, 94)
    assert not g.hits
    hit(g, "1", 1, 92, 93)
    assert g.score["1"] == 90
    g.time = 96
    hit(g, "2", 1, 92, 93)
    assert g.score["2"] == 100 and not g.tick()


def test_T18_T32():
    g = play()
    hit(g)
    vid = next(iter(g.hits))
    g.command("1", "violation.appeal", {"violation_id": vid})
    g.time = 93
    g.tick()
    g.time = 96
    assert not g.tick()
    g.time = 126
    assert g.tick() and g.hits[vid]["status"] == "rejected"
    old = g.round_id
    g.time = 141
    g.tick()
    g.command("1", "game.rematch", {})
    g.speech_result(old, "1", 1, "x", 34, 40, "")
    assert not g.hits and not g.history


@pytest.mark.parametrize("mode", ["survival", "score"])
@pytest.mark.parametrize("n", [3, 6, 10])
def test_10_rounds(n, mode):
    g = begin(mode, n)
    # Start a new game with ten rounds, using only the host settings command.
    g.command("1", "game.stop", {})
    g.command("1", "game.rematch", {})
    g.command(
        "1", "game.settings", {"mode": mode, "total_rounds": 10, "round_seconds": 60}
    )
    for u in g.players:
        g.command(u, "player.ready", {"ready": True})
    g.command("1", "game.start", {})
    questions = set()
    for i in range(10):
        g.command("1", "question.submit", {"text": "", "confirmed": True})
        for step in (60, 3, 60, 3, 15):
            g.time += step
            assert g.tick()
            if g.phase == "COUNTDOWN":
                questions.add(g.question)
    assert len(questions) == len(g.history) == 10 and g.phase == "FINISHED"
