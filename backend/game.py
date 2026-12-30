import re
from collections import Counter
from dataclasses import asdict
from unicodedata import normalize
from uuid import uuid4

from backend.actor import Settings
from backend.korean import matches, occurrences
from backend.party import TITLES, Party
from backend.pronunciation import Reading
from backend.topics import COMMON, PROMPTS, related

QUESTIONS = [
    "제일 좋아하는 스포츠는?",
    "이번 주에 가장 웃긴 일은?",
    "하루 동안 투명해진다면?",
    "최근 후회한 소비는?",
    "무인도에 가져갈 물건은?",
    "내일 갑자기 쉰다면?",
    "잊지 못하는 여행지는?",
    "다시 보고 싶은 작품은?",
    "평생 한 가지 메뉴만 먹는다면?",
    "최근에 새로 배운 것은?",
    "가장 자신 있는 요리는?",
    "어릴 때 꿈은?",
    "한 달 동안 살고 싶은 도시는?",
    *PROMPTS,
]


def check(ok):
    if not ok:
        raise ValueError


def clean(value):
    v = normalize("NFC", value.strip())
    check(re.fullmatch("[가-힣]{2,10}", v))
    return v


class Survival:
    initial, guess, bonus, penalty = 0, 0, 1, 0

    def hit(self, g, u):
        g.out.add(u)
        g.effects.append(("mute", u))
        if len(g.players) - len(g.out) <= 1 and g.phase == "PLAYING":
            g.settle()


class Score:
    initial, guess, bonus, penalty = 100, 5, 5, 10

    def hit(self, g, u):
        g.score[u] -= 10


class Bet:
    initial, bonus, penalty = 100, 0, 1

    def hit(self, g, u):
        g.score[u] -= self.penalty


DEFAULT_SETTINGS = Settings()


class Game:
    def __init__(
        self,
        players,
        clock,
        rng,
        settings=DEFAULT_SETTINGS,
        *,
        lobby=False,
        duo_test=False,
    ):
        self.min_players = 2 if duo_test else 3
        self.players = list(players)
        self.names = {}
        self.habits = {}
        self.recent = {}
        check(
            (1 if lobby else self.min_players) <= len(players) <= 10
            and len(set(players)) == len(players)
        )
        self.host = players[0]
        self.clock, self.rng, self.settings = clock, rng, settings
        self.reset()

    def reset(self):
        self.party = None
        self.id = uuid4().hex
        self.round_id = None
        self.phase = "WAITING"
        self.ready = set()
        self.order = self.players.copy()
        self.ordinal = 0
        self.history = []
        self.departed = {}
        self.previous_scores = {}
        self.partials = {}
        self.input_muted = set()
        self.bet_results = {}
        self.deadline = None
        self.effects = []
        self.out = set()
        self.score = dict.fromkeys(self.players, 0)
        self.questions = [q for q in QUESTIONS if q not in self.recent.get("say", [])]
        self.last = {}
        self.hits = {}
        self.versions = {}
        self.hold = None
        self.offset = 0
        self.epoch = 0

    @property
    def reading(self):
        return isinstance(self.party, Reading)

    def now(self):
        if self.hold is not None:
            return self.hold
        return self.frozen if self.phase == "PAUSED" else self.clock() - self.offset

    def enter(self, phase, duration):
        now = self.now()
        if phase == "FINISHED" and self.settings.mode == "bet":
            for u in self.score:
                partial = self.partials.get(u, {})
                eligible = partial.get("eligible_seconds", 0) + sum(
                    r[u]["eligible_seconds"] for r in self.history if u in r
                )
                spoken = partial.get("seconds", 0) + sum(
                    r[u]["seconds"] for r in self.history if u in r
                )
                penalty = (
                    3 if eligible >= 300 and spoken + 1e-6 < eligible * 0.01 else 0
                )
                self.bet_results[u] = {
                    "eligible_seconds": eligible,
                    "seconds": spoken,
                    "hits": partial.get("hits", 0)
                    + sum(r[u]["hits"] for r in self.history if u in r),
                    "silence_penalty": penalty,
                }
                self.score[u] -= penalty
        self.phase = phase
        self.deadline = now + duration if duration else None

    def set_input_muted(self, users):
        if self.settings.mode != "bet":
            return
        if self.phase in ("PLAYING", "PAUSED"):
            now = self.now()
            for u in self.input_muted - users:
                self.excluded[u] += now - self.muted_since.pop(u)
                self.last_unmute[u] = now
            for u in users - self.input_muted:
                self.muted_since[u] = now
        self.input_muted = users.copy()

    def prepare(self, accumulate=False):
        self.next_action = None
        self.previous = {
            u: {v["word"] for v in self.versions.get(u, [])} for u in self.players
        }
        self.carried = {
            u: [v["word"] for v in self.versions[u]] if accumulate else []
            for u in self.players
        }
        self.ordinal += 1
        self.round_id = uuid4().hex
        self.rng.shuffle(self.order)
        self.ready.clear()
        self.drafts = {}
        self.question = ""
        self.confirmed = self.settings.mode == "bet"
        self.out.clear()
        self.hits = {}
        self.versions = {u: [] for u in self.players}
        self.attempts = dict.fromkeys(self.players, 3)
        self.correct = dict.fromkeys(self.players, 0)
        self.feedback = {}
        self.opening = self.score.copy()
        self.cool = dict.fromkeys(self.players, 0)
        self.speech = {u: [] for u in self.players}
        self.recognized = dict.fromkeys(self.players, 0)
        self.seen = set()
        self.used = set()
        self.enter("ROUND_PREPARING", 60 if self.confirmed else None)

    def target(self, u):
        return self.order[(self.order.index(u) + 1) % len(self.order)]

    def candidates(self, target, topic, excluded):
        own = self.names.get(target)
        topical = [w for w in related(topic) if w != own and w not in excluded]
        if topical:
            return topical
        names = [n for n in self.names.values() if re.fullmatch("[가-힣]{2,10}", n)]
        return [
            w for w in dict.fromkeys(COMMON + names) if w != own and w not in excluded
        ]

    def weighted_pool(self, target, topic, excluded):
        counts = self.habits.get(target) or {}
        blocked = excluded | {self.names.get(target)}
        learned = [w for w, n in counts.items() if n >= 3 and w not in blocked]
        if not learned:
            return self.candidates(target, topic, excluded)
        titles = {"누나", "형님", "언니", "오빠"}
        names = {n for n in self.names.values() if re.fullmatch("[가-힣]{2,10}", n)}
        groups = [
            (40, learned),
            (30, [w for w in related(topic) if w not in blocked]),
            (20, [w for w in COMMON if w not in blocked | titles | names]),
            (10, sorted((names | titles) - blocked)),
        ]
        available = [(weight, pool) for weight, pool in groups if pool]
        pick = self.rng.randrange(sum(weight for weight, _ in available))
        for weight, pool in available:
            if pick < weight:
                if pool is learned:
                    return [w for w in learned for _ in range(min(counts[w], 30))]
                return pool
            pick -= weight

    def suggest(self, u, question=False, preview=None):
        check(
            self.phase == "ROUND_PREPARING"
            and u in self.players
            and (
                (question and u == self.host and not self.confirmed)
                or (not question and self.confirmed)
            )
        )
        key = u, question
        check(preview is None)
        pool = (
            self.questions
            if question
            else self.weighted_pool(
                self.target(u),
                self.question,
                {self.last.get(key)} | set(self.carried[self.target(u)]),
            )
        )
        check(bool(pool))
        choice = self.rng.choice([x for x in pool if x != self.last.get(key)] or pool)
        self.last[key] = choice
        return choice

    def assign(self, u, word=None):
        old = self.versions[u]
        if not word or word in self.used:
            pool = self.weighted_pool(u, self.question, self.used)
            if not pool:
                self.frozen = self.now()
                self.phase = "PAUSED"
                self.exhausted = True
                return
            word = self.rng.choice(pool)
        self.used.add(word)
        if old:
            old[-1]["end"] = self.now()
        old.append(
            {"word": word, "start": self.now() + 3, "end": float("inf"), "hit": False}
        )

    def lock(self):
        self.exhausted = False
        if self.settings.mode == "bet":
            reserved = {word for words in self.carried.values() for word in words}
            choices = {}
            for setter in self.order:
                choice = self.drafts.get(setter)
                if choice and choice not in reserved:
                    choices[setter] = choice
                    reserved.add(choice)
            for setter in self.order:
                target = self.target(setter)
                words = self.carried[target].copy()
                choice = choices.get(setter)
                if not choice:
                    pool = self.weighted_pool(
                        target, "", reserved | self.previous[target]
                    )
                    if not pool and not words:
                        pool = self.weighted_pool(target, "", reserved)
                    choice = self.rng.choice(pool) if pool else None
                if choice:
                    reserved.add(choice)
                    words.append(choice)
                self.versions[target] = [
                    {
                        "word": w,
                        "start": self.now() + 3,
                        "end": float("inf"),
                        "hit": False,
                    }
                    for w in words
                ]
            self.enter("COUNTDOWN", 3)
            return
        if not self.question:
            self.question = self.suggest(self.host, True)
        if self.question in self.questions:
            self.questions.remove(self.question)
            recent = self.recent.setdefault("say", [])
            recent.append(self.question)
            del recent[:-30]
        # Reserve explicit choices before filling empty seats or duplicates.
        assigned = set()
        for u in self.order:
            word = self.drafts.get(u)
            if word and word not in self.used:
                self.assign(self.target(u), word)
                assigned.add(u)
        for u in self.order:
            if u not in assigned:
                self.assign(self.target(u))
        self.enter("COUNTDOWN", 3)

    def settle(self):
        self.cut = self.now()
        self.enter("ROUND_SETTLING", 3)

    def publish_question(self):
        if not self.question:
            self.question = self.suggest(self.host, True)
        self.confirmed = True

        self.deadline = self.now() + 60

    def tick(self):
        if (
            self.phase == "PAUSED"
            or self.deadline is None
            or self.now() < self.deadline
        ):
            return False
        if self.phase == "PARTY":
            self.party.tick(self)
        elif self.phase == "ROUND_PREPARING":
            self.lock()
        elif self.phase == "COUNTDOWN":
            self.start = self.now()
            self.excluded = dict.fromkeys(self.players, 0)
            self.last_unmute = dict.fromkeys(self.players, self.start)
            self.muted_since = dict.fromkeys(self.input_muted, self.start)
            self.enter(
                "PLAYING",
                None if self.settings.mode == "bet" else self.settings.round_seconds,
            )
        elif self.phase == "PLAYING":
            self.settle()
            self.cut = self.start + self.settings.round_seconds
            self.deadline = self.cut + 3
        elif self.phase == "ROUND_SETTLING":
            # Do not award survivors until every pending mute is acknowledged.
            if any(action == "mute" for action, _ in self.effects):
                return False
            pending = [h for h in self.hits.values() if h["status"] == "pending"]
            if pending and self.now() < self.cut + 33:
                return False
            for h in pending:
                h["status"] = "rejected"
            self.record_round()
            if self.settings.mode == "bet":
                if self.next_action == "finish":
                    self.enter("FINISHED", None)
                else:
                    self.prepare(self.next_action == "accumulate")
            else:
                self.restore()
                self.enter("ROUND_RESULT", 15)
        elif self.phase == "ROUND_RESULT":
            if self.effects:
                return False
            if self.ordinal == self.settings.total_rounds:
                self.enter("FINISHED", None)
            else:
                self.prepare()
        return True

    def record_round(self):
        for u in self.players:
            if self.spoken(u) >= (self.cut - self.start) * 0.05 and not self.count(u):
                self.score[u] += self.mode.bonus
        self.history.append(
            {
                u: {
                    "words": [a["word"] for a in self.versions[u]],
                    "score": self.score[u],
                    "hits": self.count(u),
                    "seconds": self.spoken(u),
                    "correct": self.correct[u],
                    "delta": self.score[u] - self.opening[u],
                    "survived": u not in self.out,
                    "participated": self.spoken(u) >= (self.cut - self.start) * 0.05,
                }
                for u in self.players
            }
        )
        if self.settings.mode == "bet":
            for u in self.players:
                eligible = max(
                    0, self.muted_since.get(u, self.cut) - self.start - self.excluded[u]
                )
                self.history[-1][u].update(
                    eligible_seconds=eligible,
                    participated=self.spoken(u) >= eligible * 0.01,
                )
                self.history[-1][u]["counts"] = dict(
                    Counter(
                        hit["word"]
                        for hit in self.hits.values()
                        if hit["player"] == u and hit["status"] != "approved"
                    )
                )

    def restore(self):
        for u in self.out:
            if ("restore", u) not in self.effects:
                self.effects.append(("restore", u))

    def count(self, u):
        return sum(
            h["player"] == u and h["status"] != "approved" for h in self.hits.values()
        )

    def spoken(self, u):
        end = total = 0
        for a, b in sorted(self.speech[u]):
            total += max(0, b - max(end, a))
            end = max(end, b)
        return total

    def speech_result(self, rid, u, v, uid, a, b, text, epoch=0):
        self.tick()
        if epoch != self.epoch or u not in self.players:
            return
        if (
            self.phase not in ("PLAYING", "ROUND_SETTLING")
            or rid != self.round_id
            or u in self.out
            or (u, uid) in self.seen
        ):
            return
        if not 1 <= v <= len(self.versions[u]):
            return
        x = self.versions[u][v - 1]
        limit = self.now() if self.phase == "PLAYING" else self.cut
        if self.phase == "ROUND_SETTLING" and self.now() >= self.deadline:
            return
        if not self.start <= a < b <= min(limit, x["end"]):
            return
        self.seen.add((u, uid))
        self.speech[u].append((a, b))
        if text.strip():
            self.recognized[u] += 1
        if self.settings.mode == "bet":
            for word in occurrences(
                (w["word"] for w in self.versions[u] if a >= w["start"]), text
            ):
                self.hits[uuid4().hex] = {"player": u, "word": word, "status": "active"}
                self.mode.hit(self, u)
            return
        if a < x["start"] or x["hit"] or not matches(x["word"], text):
            return
        x["hit"] = True
        self.hits[uuid4().hex] = {"player": u, "word": x["word"], "status": "active"}
        self.mode.hit(self, u)
        if isinstance(self.mode, Score) and v == len(self.versions[u]):
            self.assign(u)

    @property
    def delegate(self):
        return next((player for player in self.players if player != self.host), None)

    def command(self, u, t, p):
        check(u in self.players)
        phase = self.phase
        host = u == self.host
        if t.startswith("game.") or t == "question.submit":
            check(host)
        if t == "game.select":
            check(phase in ("WAITING", "FINISHED") and not self.effects)
            kind = p["kind"]
            check(kind in TITLES)
            self.settings = Settings()
            self.reset()
            if kind == "pronounce":
                self.settings = Settings(mode="score")
                self.party = Reading()
            elif kind != "say":
                self.party = Party(kind)
        elif self.party and t != "game.transfer_host":
            self.party.command(self, u, t, p)
        elif t == "game.transfer_host":
            target = p["player_id"]
            check(target in self.players and target != u)
            self.host = target
        elif t == "game.next_round":
            check(self.settings.mode == "bet" and phase == "PLAYING")
            check(p["action"] in ("replace", "accumulate"))
            self.next_action = p["action"]
            self.settle()
        elif t == "game.stop":
            check(phase not in ("WAITING", "FINISHED"))
            if self.settings.mode == "bet":
                self.next_action = "finish"
                if phase == "PLAYING":
                    self.settle()
                    return
                if phase == "ROUND_SETTLING":
                    return
                if phase == "PAUSED":
                    self.cut = self.now()
                    self.record_round()
            self.restore()
            self.enter("FINISHED", None)
        elif t == "game.rematch":
            check(phase == "FINISHED" and not self.effects)
            self.reset()
        elif phase == "WAITING":
            if t == "player.ready":
                check(type(p["ready"]) == bool)
                (self.ready.add if p["ready"] else self.ready.discard)(u)
            elif t == "game.settings":
                self.settings = Settings(**p)
            else:
                check(
                    t == "game.start"
                    and self.min_players <= len(self.players) <= 10
                    and self.ready == set(self.players)
                )
                self.mode = {"score": Score, "survival": Survival, "bet": Bet}[
                    self.settings.mode
                ]()
                self.previous_scores = {}
                self.score = dict.fromkeys(self.players, self.mode.initial)
                self.prepare()
        elif phase == "ROUND_PREPARING":
            check(type(p["confirmed"]) == bool)
            if t == "word.submit":
                check(self.confirmed and "question" not in p)
                if p.get("auto") is True and not p.get("word"):
                    self.drafts.pop(u, None)
                else:
                    word = clean(p["word"])
                    check(word != self.names.get(self.target(u)))
                    check(word not in self.carried[self.target(u)])
                    self.drafts[u] = word
                (self.ready.add if p["confirmed"] else self.ready.discard)(u)
            else:
                check(
                    t == "question.submit"
                    and not self.confirmed
                    and isinstance(p["text"], str)
                )
                q = p["text"].strip()
                check(len(q) <= 200)
                self.question = q
                if p["confirmed"]:
                    self.publish_question()
            if len(self.ready) == len(self.players) and (
                self.confirmed or self.settings.mode == "bet"
            ):
                self.lock()
        elif t == "game.resume":
            check(phase == "PAUSED" and not self.exhausted and not self.effects)
            self.offset = self.clock() - self.frozen
            self.phase = "PLAYING"
        elif t == "game.pause":
            check(phase == "PLAYING")
            self.epoch += 1
            self.frozen = self.now()
            self.phase = "PAUSED"
        elif t == "word.guess":
            check(self.settings.mode != "bet")
            check(
                phase == "PLAYING"
                and u not in self.out
                and self.attempts[u]
                and self.cool[u] <= self.now()
            )
            check(
                type(p["expected_word_version"]) is int
                and p["expected_word_version"] == len(self.versions[u])
            )
            guess = clean(p["guess"])
            self.cool[u] = self.now() + 5
            self.attempts[u] -= 1
            self.feedback[u] = guess == self.versions[u][-1]["word"]
            if self.feedback[u]:
                self.correct[u] += 1
                self.score[u] += self.mode.guess
                self.assign(u)
        else:
            check(phase in ("PLAYING", "ROUND_SETTLING"))
            check(self.settings.mode != "bet")
            h = self.hits[p["violation_id"]]
            who = h["player"]
            check(who in self.players)
            if t == "violation.appeal":
                check(who == u and h["status"] == "active")
                h["status"] = "pending"
            else:
                check(
                    t == "violation.resolve"
                    and h["status"] == "pending"
                    and type(p["approved"]) == bool
                )
                check(u == (self.delegate if who == self.host else self.host))
                h["status"] = "approved" if p["approved"] else "rejected"
                if p["approved"]:
                    self.score[who] += self.mode.penalty
                    if who in self.out:
                        self.effects.append(("restore", who))
                        self.out.remove(who)
                        if (
                            phase == "ROUND_SETTLING"
                            and len(self.players) - len(self.out) > 1
                            and self.cut < self.start + self.settings.round_seconds
                        ):
                            self.offset += self.now() - self.cut
                            self.phase = "PLAYING"
                            self.deadline = self.start + self.settings.round_seconds
                        self.assign(who)

    def ranking(self):
        def key(u):
            return (
                -self.score[u],
                sum(r[u]["hits"] for r in self.history if u in r)
                if self.settings.mode == "score"
                else 0,
            )

        ordered = sorted(
            self.score if self.settings.mode == "bet" else self.players, key=key
        )
        values = [key(u) for u in ordered]
        return {u: values.index(key(u)) + 1 for u in ordered}

    def view(self, u):
        check(u in self.players)
        prep = self.phase == "ROUND_PREPARING"
        show = self.phase in ("COUNTDOWN", "PLAYING", "PAUSED", "ROUND_SETTLING")
        rows = []
        for i in self.order:
            row = {
                "id": i,
                "score": self.score[i],
                "ready": i in self.ready,
                "alive": i not in self.out,
            }
            if self.settings.mode == "bet":
                if self.phase == "FINISHED":
                    row.update(self.bet_results[i])
                else:
                    row["score"] = 0
            if show and i != u:
                row["word"] = (
                    " · ".join(v["word"] for v in self.versions[i])
                    if self.settings.mode == "bet"
                    else self.versions[i][-1]["word"]
                )
            rows.append(row)
        me = {"id": u}
        if prep:
            me.update(target=self.target(u), draft=self.drafts.get(u, ""))
            if u == self.host:
                me.update(question=self.question, confirmed=self.confirmed)
        if show:
            me.update(
                version=len(self.versions[u]),
                attempts=self.attempts[u],
                cooldown=max(0, self.cool[u] - self.now()),
                last_correct=self.feedback.get(u),
                processed_chunks=len(self.speech[u]),
                recognized_chunks=self.recognized[u],
                quiet=self.phase == "PLAYING"
                and u not in self.out
                and self.now() - max((b for _, b in self.speech[u]), default=self.start)
                >= 30,
            )
            if self.settings.mode == "bet":
                me["input_muted"] = (
                    self.phase in ("PLAYING", "COUNTDOWN") and u in self.input_muted
                )
                me["quiet"] = (
                    self.phase == "PLAYING"
                    and u not in self.input_muted
                    and self.now()
                    - max(
                        self.last_unmute[u],
                        max((b for _, b in self.speech[u]), default=self.start),
                    )
                    >= 180
                )
        if self.settings.mode == "bet" and self.phase == "FINISHED":
            hits, history = {}, self.history.copy()
        elif self.settings.mode == "bet":
            history = []
            hits = {}
            if prep:
                me["carried"] = self.carried[self.target(u)].copy()
        else:
            hits, history = self.hits.copy(), self.history.copy()
        return {
            **({"party": self.party.view(self, u)} if self.party else {}),
            "game_id": self.id,
            "round_id": self.round_id,
            "phase": self.phase,
            "ordinal": self.ordinal,
            "remaining": max(0, (self.deadline or 0) - self.now()),
            "settings": asdict(self.settings),
            "host_id": self.host,
            "question": self.question if show or (prep and self.confirmed) else "",
            "players": rows,
            "me": me,
            "hits": hits,
            "history": history,
            "ranks": self.ranking() if self.phase == "FINISHED" else {},
            "previous_scores": self.previous_scores,
            "departed": {
                i: {
                    "name": name,
                    **(
                        {"score": self.score[i], **self.bet_results.get(i, {})}
                        if self.phase == "FINISHED" or self.settings.mode != "bet"
                        else {}
                    ),
                }
                for i, name in self.departed.items()
            },
            "delegate": self.delegate,
        }
