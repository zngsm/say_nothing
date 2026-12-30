import pytest

from backend.game import QUESTIONS, clean
from backend.test_game import begin, hit
from backend.topics import COMMON, EXACT, PACKS, TOPICS, related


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
    g.command("1", "question.submit", {"text": q, "confirmed": True})
    g.command("1", "word.submit", auto)
    assert g.suggest("1") in pool
    assert g.view("2")["question"] == q
    assert g.suggest("2") in pool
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
    g.command("1", "question.submit", {"text": "오늘은?", "confirmed": True})
    with pytest.raises(ValueError):
        g.command("1", "word.submit", {"word": "지수", "confirmed": True})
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


def test_prompt_quality():
    assert len(set(QUESTIONS)) == len(QUESTIONS) >= 150
    assert len(EXACT) == sum(len(qs) for _, _, qs in PACKS)
    for _, words, questions in PACKS:
        pool = words.split()
        assert len(set(pool)) == len(pool) >= 12
        assert all(clean(w) == w for w in pool)
        for q in questions:
            assert related(q) == pool


@pytest.mark.parametrize(
    "question,expected,excluded",
    [
        ("좋아하는 겨울 운동은?", "스키", "축구"),
        ("동계 올림픽 종목", "피겨스케이팅", "야구"),
        ("롤 할 때 주로 무슨 라인 가세요?", "미드", "친구"),
        ("LoL 포지션", "정글", "랭크"),
        ("게임에서 궁극기 언제 써?", "궁썼어", "궁"),
        ("축구 경기에서 좋아하는 선수는?", "손흥민", "농구"),
        ("제일 좋아하는 야식은?", "족발", "김치"),
    ],
)
def test_specific_prompt_replacement(question, expected, excluded):
    pool = set(related(question))
    assert expected in pool and excluded not in pool
    g = begin(n=10)
    g.question = question
    g.lock()
    assert len(g.used) == 10 and g.used <= pool
    g.time = 3
    g.tick()
    g.time = 40
    hit(g)
    assert len(g.used) == 11 and g.used <= pool


def test_default_question_history():
    g = begin()
    g.question = QUESTIONS[0]
    g.lock()
    g.reset()
    assert QUESTIONS[0] not in g.questions
    assert QUESTIONS[0] in begin().questions


@pytest.mark.parametrize("draft", ["", "겨울 스포츠는?"])
def test_question_publication(draft):
    g = begin()
    g.command("1", "question.submit", {"text": draft, "confirmed": False})
    assert g.view("2")["question"] == ""
    g.time = 86400
    assert g.deadline is None and not g.tick()
    g.command("1", "question.submit", {"text": draft, "confirmed": True})
    assert g.view("2")["question"] == (draft or g.question) != ""
    with pytest.raises(ValueError):
        g.command("1", "question.submit", {"text": "몰래 교체", "confirmed": True})
    assert g.view("2")["remaining"] == 60
    g.time += 59.99
    assert not g.tick()
    g.time = 86460
    assert g.tick() and g.phase == "COUNTDOWN"
