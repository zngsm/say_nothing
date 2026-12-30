"""Offline catalog and seeded party distribution checks. Run with python -m backend.quality_audit."""

from collections import Counter
from random import Random
from types import SimpleNamespace

from backend.game import QUESTIONS
from backend.party import LIAR, PAIRS, PICKS, Party
from backend.topics import related


def audit():
    rng = Random(20261229)
    pools = [len(related(q)) for q in QUESTIONS]
    print(
        "questions, min/max candidates, empty",
        len(pools),
        min(pools),
        max(pools),
        pools.count(0),
    )
    for q in [
        "좋아하는 스포츠는?",
        "게임에서 궁극기 언제 써?",
        "좋아하는 겨울 운동은?",
        "롤에서 어느 라인 가?",
        "좋아하는 동물은?",
        "제일 좋아하는 야식은?",
    ]:
        print(q, related(q)[:8])
    g = SimpleNamespace(recent={}, rng=rng, enter=lambda *args: None)
    for kind, bank in [("pick", PICKS), ("balance", PAIRS)]:
        assert len(set(bank)) == len(bank)
        assert len({frozenset(p) for p in PAIRS}) == len(PAIRS) and all(
            a != b for a, b in PAIRS
        )
        g.players = list(range(4))
        for rounds in [5, 10, 15, 20]:
            overlap = 0
            prev = set()
            for _ in range(1001):
                p = Party(kind)
                p.start(g, {"rounds": rounds})
                current = set()
                for i in range(rounds):
                    if i:
                        p.next_poll(g)
                    current.add(p.public["topic" if kind == "pick" else "options"])
                assert len(current) == rounds
                overlap += len(current & prev)
                prev = current
            assert overlap == 0
            print(kind, rounds, overlap / 1000)
    for kind in ["teams", "ladder", "wheel", "liar"]:
        worst = (0,)
        for n in range(3 if kind == "liar" else 2, 11):
            g.players = list(range(n))
            for k in range(2, n + 1) if kind == "teams" else [2]:
                hits = Counter()
                for _ in range(5000):
                    p = Party(kind)
                    p.start(g, {"teams": k, "variant": "blind"})
                    d = p.public
                    if kind == "teams":
                        teams = d["teams"]
                        assert sorted(u for team in teams for u in team) == g.players
                        sizes = list(map(len, teams))
                        assert max(sizes) - min(sizes) <= 1
                        hits.update(teams[0])
                    elif kind == "ladder":
                        slots = g.players.copy()
                        for i in d["steps"]:
                            slots[i], slots[i + 1] = slots[i + 1], slots[i]
                        assert slots == d["bottom"]
                        hits[slots[0]] += 1
                    elif kind == "wheel":
                        hits[d["winner"]] += 1
                    else:
                        hits[p.liar] += 1
                prob = (len(teams[0]) if kind == "teams" else 1) / n
                delta = max(abs(hits[i] / 5000 - prob) for i in g.players)
                worst = max(worst, (delta, n, k))
                assert delta < 5 * (prob * (1 - prob) / 5000) ** 0.5
        print(kind, worst)
    print(
        "bank sizes",
        len(PICKS),
        len(PAIRS),
        sum(len(v) for groups in LIAR.values() for v in groups.values()),
    )


if __name__ == "__main__":
    audit()
