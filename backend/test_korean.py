from unicodedata import normalize

import pytest

from backend.korean import habit_matches, matches, occurrences
from backend.test_game import play


@pytest.mark.parametrize(
    "tail",
    [
        "은요",
        "이랑은",
        "이라고",
        "이라고요",
        "이잖아요",
        "입니다",
        "이야",
        "인데요",
        "이랑도",
        "만을",
        "으로는",
        "도",
        "이니까",
        "에서도",
    ],
)
def test_suffix(tail):
    assert matches("치킨", normalize("NFD", "치킨" + tail + "?"))


@pytest.mark.parametrize(
    "word,token",
    [
        ("치킨", "치킨집"),
        ("치킨", "치킨집이랑은"),
        ("게임", "게임기를"),
        ("게임", "보드게임이야"),
        ("사과", "사과나무"),
        ("근데", "그런데"),
        ("진짜", "진작"),
    ],
)
def test_compounds_do_not_expand_habit_learning(word, token):
    assert not habit_matches(word, token)
    assert matches(word, token) == (word in token)


def test_private_counters_and_hit():
    g = play()
    word = g.versions["1"][0]["word"]
    for i, text in enumerate(["", word + "이라고요", word + "이라고요"]):
        g.speech_result(g.round_id, "1", 1, str(i), 35 + i, 36 + i, text)
    assert g.score["1"] == 90
    assert g.view("1")["me"]["processed_chunks"] == 3
    assert g.view("1")["me"]["recognized_chunks"] == 2
    assert g.view("2")["me"]["recognized_chunks"] == 0
    assert all("recognized_chunks" not in p for p in g.view("2")["players"])


@pytest.mark.parametrize(
    "tail", ["이라니까", "이라는데", "이구나", "이라고도", "이었지", "이라고는"]
)
def test_conversation_tails(tail):
    assert matches("치킨", "치킨" + tail)
    assert matches("치킨", "치킨집" + tail)
    assert not habit_matches("치킨", "치킨집" + tail)


def test_compound_hits():
    assert not matches("궁", "궁금해")
    assert not matches("게임", "게 임")
    assert matches("게임", normalize("NFD", "엔드게임이야"))
    assert matches("중국", "중국사람")
    assert list(
        occurrences(
            ["게임", "게임기", "중국", "궁"], "엔드게임기 중국사람 게임게임 궁전"
        )
    ) == ["게임기", "중국", "게임", "게임"]
    assert list(occurrences(["중국", "국사람"], "중국사람")) == ["국사람"]


@pytest.mark.parametrize("mode", ["score", "survival", "bet"])
@pytest.mark.parametrize("word,text", [("게임", "엔드게임"), ("중국", "중국사람")])
def test_real_examples(mode, word, text):
    g = play(mode)
    g.versions["1"][0]["word"] = word
    g.speech_result(g.round_id, "1", 1, "compound", 34, 39, text)
    assert [h["word"] for h in g.hits.values()] == [word]
