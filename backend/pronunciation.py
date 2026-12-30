"""Turn-based reading. Keep only positions in the expected forms between STT chunks."""

import re
from unicodedata import normalize
from uuid import uuid4

from backend.reading_cards import EXTRA_CARDS

# Alternate spellings the recognizer may emit for the same spoken card.
CARDS = {
    "경찰청 창살": ("경찰청창살", "경찰청창쌀"),
    "철창살": ("철창살", "철창쌀"),
    "원리": ("원리", "월리"),
    "논리": ("논리", "놀리"),
    "신라": ("신라", "실라"),
    "난로": ("난로", "날로"),
    "국물": ("국물", "궁물"),
    "종로": ("종로", "종노"),
    "설날": ("설날", "설랄"),
    "간장 공장": ("간장공장",),
    "공장장": ("공장장",),
    "콩깍지": ("콩깍지", "콩깍찌"),
    "깐 콩깍지": ("깐콩깍지", "깐콩깍찌"),
    "안 깐 콩": ("안깐콩",),
    "팥죽": ("팥죽", "팓쭉"),
    "찹쌀떡": ("찹쌀떡",),
    "찰떡 찹쌀": ("찰떡찹쌀",),
    "작은 별": ("작은별", "자근별"),
    "큰 그림": ("큰그림",),
    "새우 싸움": ("새우싸움",),
    "쌍창살": ("쌍창살", "쌍창쌀"),
    "상상 속": ("상상속",),
    "서울 숲": ("서울숲", "서울숩"),
    "청송 사과": ("청송사과",),
    "앞집 팥죽": ("앞집팥죽", "압찝팓쭉"),
    "뒷집 잣죽": ("뒷집잣죽", "뒤찝잗쭉"),
    "단단한 단추": ("단단한단추",),
    "저기 저 접시": ("저기저접시", "저기저접씨"),
    "새 삽 세 자루": ("새삽세자루",),
    "초코칩 쿠키": ("초코칩쿠키",),
}


for entry in EXTRA_CARDS:
    label, *alternatives = entry.split("|")
    CARDS[label] = (label.replace(" ", ""), *alternatives)

# Gameplay thresholds, not clinical measures. Longer breaths are OK between cards.
WORD_PAUSE = 1.5
CARD_PAUSE = 3.0


def sound(char):
    # Allow common ㅐ/ㅔ transcription swaps without accepting an unrelated syllable.
    code = ord(char) - 0xAC00
    if 0 <= code < 11172 and code // 28 % 21 == 5:
        return chr(ord(char) - 4 * 28)
    return char


class Reading:
    kind = "pronounce"

    def __init__(self):
        self.cards = []
        self.deck = []
        self.stage = "waiting"
        self.turn = 0
        self.reader = None
        self.last = None
        self.side = None
        self.pending = None
        self.position = None

    def command(self, g, u, t, p):
        if (
            t == "game.start"
            and u == g.host
            and g.phase == "WAITING"
            and len(g.players) >= 2
            and g.ready == set(g.players)
        ):
            self.reader = g.players[0]
            self.stage = "draw"
            g.round_id = uuid4().hex
            g.enter("PARTY", None)
        elif (
            t in ("party.draw", "party.place")
            and g.phase == "PARTY"
            and u == self.reader
        ):
            if t == "party.place":
                pos = p.get("position")
                if (
                    self.stage != "place"
                    or type(pos) is not int
                    or not 0 <= pos <= len(self.cards)
                ):
                    raise ValueError
                self.position = pos
                self.side = (
                    "left"
                    if pos == 0
                    else "right"
                    if pos == len(self.cards)
                    else "middle"
                )
                self.cards.insert(pos, self.pending)
                self.pending = None
            elif self.stage == "draw":
                if not self.deck:
                    self.deck = g.rng.sample(list(CARDS), len(CARDS))
                self.last = None
                if self.cards:
                    self.pending = self.deck.pop()
                    self.side = g.rng.choice(("left", "right"))
                    self.stage = "place"
                    g.round_id = uuid4().hex
                    g.enter("PARTY", None)
                    return
                self.position = 0
                self.cards.append(self.deck.pop())
            elif self.stage != "retry":
                raise ValueError
            self.stage = "read"
            self.turn += 1
            self.last = None
            self.progress = 0
            self.last_end = None
            self.offsets = None
            self.seen = set()
            g.round_id = uuid4().hex
            g.start = g.now()
            g.enter("PARTY", 12 + 4 * len(self.cards))
        elif t == "game.stop" and u == g.host and g.phase == "PARTY":
            self.stage = "done"
            g.enter("FINISHED", None)
        elif t == "game.rematch" and u == g.host and g.phase == "FINISHED":
            g.reset()
            g.party = Reading()
        else:
            raise ValueError

    def accepts(self, g, user, version):
        return (
            g.phase == "PARTY"
            and self.stage == "read"
            and self.reader == user
            and self.turn == version
            and g.now() < g.deadline
        )

    def consume(self, g, c, text):
        if (
            not self.accepts(g, c.user, c.version)
            or c.round_id != g.round_id
            or c.uid in self.seen
        ):
            return
        self.seen.add(c.uid)
        syllables = re.sub(r"[\W_]+", "", normalize("NFC", text))
        if not syllables:
            return
        if self.last_end is not None:
            gap = c.start - self.last_end
            if gap >= (WORD_PAUSE if self.offsets else CARD_PAUSE):
                self.resolve(g, False, "pause")
                return
        self.last_end = c.end
        # Keep offsets for matching alternatives, never the transcript.
        for i, char in enumerate(syllables):
            forms = CARDS[self.cards[self.progress]]
            if self.offsets is None:
                self.offsets = {(j, 0) for j in range(len(forms))}
            previous = self.offsets
            self.offsets = {
                (j, k + 1) for j, k in previous if sound(forms[j][k]) == sound(char)
            }
            if not self.offsets:
                repeat = any(
                    k and sound(char) in (sound(forms[j][k - 1]), sound(forms[j][0]))
                    for j, k in previous
                )
                if self.progress:
                    prior = CARDS[self.cards[self.progress - 1]]
                    repeat = repeat or any(
                        sound(char) in (sound(w[-1]), sound(w[0])) for w in prior
                    )
                self.resolve(g, False, "repeat" if repeat else "mismatch")
                return
            if any(k == len(forms[j]) for j, k in self.offsets):
                self.progress += 1
                self.offsets = None
                if self.progress == len(self.cards):
                    extra = syllables[i + 1 :]
                    repeated = any(
                        extra and (w.startswith(extra) or w.endswith(extra))
                        for w in forms
                    )
                    self.resolve(g, not extra, "repeat" if repeated else "mismatch")
                    return

    def resolve(self, g, passed, reason="mismatch"):
        self.last = {"player": self.reader, "passed": passed, "length": len(self.cards)}
        if not passed:
            self.last["reason"] = reason
            self.last["card"] = min(len(self.cards), self.progress + 1)
            g.score[self.reader] -= 1
            self.cards.clear()
        self.reader = g.players[(g.players.index(self.reader) + 1) % len(g.players)]
        self.stage = "draw"
        self.side = None
        self.pending = None
        self.position = None
        g.round_id = uuid4().hex
        g.enter("PARTY", None)

    def tick(self, g):
        if self.progress or self.offsets is not None:
            self.resolve(g, False, "incomplete")
        else:
            self.stage = "retry"
            g.enter("PARTY", None)

    def view(self, g, u):
        return {
            "kind": self.kind,
            "stage": self.stage,
            "reader": self.reader,
            "cards": self.cards.copy(),
            "side": self.side,
            "pending": self.pending,
            "position": self.position,
            "last": self.last,
            "progress": self.progress if self.stage == "read" else 0,
            "voted": False,
            "votes": 0,
        }
