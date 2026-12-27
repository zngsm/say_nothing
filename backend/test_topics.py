import pytest

from backend.game import QUESTIONS, clean
from backend.test_game import begin, hit
from backend.topics import COMMON, TOPICS, related


def test_word_catalog_and_questions():
    assert all(related(q) for q in QUESTIONS)
    assert all(clean(w) == w for w in COMMON)
    for _, words in TOPICS:
        assert all(clean(w) == w for w in words.split())
    assert {"아니", "진짜", "근데", "뭐래", "누나", "형님"} <= set(COMMON)


def test_host_auto_and_replacement_match_custom_question():
    g = begin()
    q = "다 같이 좋아하는 스포츠 하나만 고른다면?"
    pool = set(related(q))
    assert {"축구", "야구"} <= pool and "감자" not in pool
    auto = {"auto": True, "confirmed": True}
    g.command("1", "word.submit", dict(auto, question=q))
    assert g.suggest("1") in pool
    assert not g.view("2")["question"]
    assert g.suggest("2") in COMMON
    for u in ("2", "3"):
        g.command(u, "word.submit", auto)
    assert g.phase == "COUNTDOWN" and g.used <= pool
    g.time = 3
    g.tick()
    g.time = 40
    hit(g)
    assert len(g.used) == 4 and g.used <= pool


def test_names_and_private_drafts():
    g = begin()
    target = g.target("1")
    g.names = {"1": "민수", target: "지수", g.target(target): "abc123"}
    words = g.candidates(target, "엉뚱한 상상", set())
    assert "민수" in words and "지수" not in words and "abc123" not in words
    with pytest.raises(ValueError):
        g.command(
            "1", "word.submit", {"word": "지수", "confirmed": True, "question": "운동"}
        )
    assert not g.confirmed
    with pytest.raises(ValueError):
        g.command(
            "2", "word.submit", {"auto": True, "confirmed": True, "question": "운동"}
        )
    g.command("1", "word.submit", {"word": "민수", "confirmed": True})
    g.lock()
    assert g.versions[target][0]["word"] == "민수"


def test_auto_never_takes_manual_word():
    g = begin(n=10)
    g.question = "스포츠"
    u = g.order[-1]
    g.drafts[u] = "축구"
    g.lock()
    assert len(g.used) == 10 and g.versions[g.target(u)][0]["word"] == "축구"
    assert set(g.candidates("1", "스포츠", set(related("스포츠")))) <= set(COMMON)
