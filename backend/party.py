"""Non-voice party games and the shared game catalog."""

from collections import Counter
from itertools import combinations
from unicodedata import normalize
from uuid import uuid4

from .liar_words import LIAR
from .poll_bank import BALANCE_GROUPS, PICK_GROUPS

TITLES = {
    "pronounce": "발음 게임",
    "say": "금칙어 게임",
    "liar": "라이어 게임",
    "pick": "지목 게임",
    "balance": "밸런스 게임",
    "teams": "팀 만들기",
    "ladder": "사다리타기",
    "wheel": "행운의 룰렛",
    "quiz": "스피드퀴즈",
}

PICTURES = (
    ("🐟 🥖", "붕어빵"),
    ("👀 ⛄", "눈사람"),
    ("🍎 🥧", "사과파이|애플파이"),
    ("🧀 🍔", "치즈버거"),
    ("🐔 🍗 🍺", "치맥"),
    ("🐷 🏦", "돼지저금통"),
    ("🌧️ 🌈", "무지개"),
    ("🌊 🐴", "해마|바다말"),
    ("🍯 🐝", "꿀벌"),
    ("🔥 🐔 🍜", "불닭볶음면|불닭"),
    ("🍓 🥛", "딸기우유"),
    ("🍌 🥛", "바나나우유"),
    ("🌻 ☀️", "해바라기"),
    ("🐙 ⚽", "타코야끼|타코야키|문어빵"),
    ("🍕 🍍", "하와이안피자|파인애플피자"),
    ("🧊 ☕", "아이스아메리카노|아아|아이스커피"),
    ("🧄 🍞", "마늘빵|갈릭브레드"),
    ("🍫 🥛", "초코우유|초콜릿우유"),
    ("🌳 🏠", "나무집|트리하우스"),
    ("💣 ⏰", "시한폭탄"),
)
LINES = (
    (
        "목적지에 도착했습니다. 경로 안내를 종료합니다.",
        "내비게이션|네비게이션|내비|네비",
    ),
    ("문이 닫힙니다. 올라갑니다.", "엘리베이터|승강기"),
    ("봉투 필요하세요? 포인트 적립하시겠어요?", "계산원|캐셔|점원|편의점알바"),
    ("머리는 어느 정도 길이로 잘라 드릴까요?", "미용사|헤어디자이너"),
    ("안전벨트를 매 주세요. 곧 이륙합니다.", "승무원|기장|객실승무원"),
    ("뜨거운 물에 넣고 3분만 기다려 줘. 뚜껑은 꼭 닫고!", "컵라면"),
    ("칙칙폭폭! 다음 역에서 내리실 분은 짐을 챙겨 주세요.", "기차|열차"),
    ("나는 비가 오면 활짝 펴지고, 맑으면 접혀 있어.", "우산"),
    ("하나, 둘, 셋! 웃어 주세요. 한 장 더 찍을게요.", "사진사|사진작가|포토그래퍼"),
    ("아 하고 입을 벌리세요. 충치부터 볼게요.", "치과의사|치과"),
    ("주문하신 음료 나왔습니다. 진동벨 반납해 주세요.", "바리스타|카페직원"),
    ("밤새 하늘을 돌며 굴뚝으로 선물을 배달하지.", "산타|산타클로스|산타할아버지"),
    ("주인님, 소원을 세 가지 말씀하세요. 램프 밖은 오랜만이군요.", "지니|램프의요정"),
    ("내 몸을 깎을수록 글씨가 더 잘 써진다니까!", "연필"),
    ("시계가 열두 시를 치기 전에 무도회를 떠나야 해요.", "신데렐라"),
    ("금도끼가 네 것이냐, 은도끼가 네 것이냐?", "산신령|산신"),
    ("할머니, 왜 이렇게 귀가 크세요?", "빨간모자|빨간망토"),
    ("거울아, 이 세상에서 누가 제일 예쁘니?", "왕비|새왕비|마녀|여왕"),
    ("매일 아침 울리면 다들 나를 끄고 5분만 더 자겠대.", "알람|알람시계|자명종"),
    ("내 등에 집을 지고 천천히 기어가. 비 오는 날이 좋아.", "달팽이"),
)


def canonical(value):
    return "".join(normalize("NFC", value).split()).casefold()


PICKS = (
    "분명 씻고 온다고 했는데 다른 게임 접속 알림이 뜰 사람은?",
    "친구 이별 상담하다가 상대방 입장도 이해된다고 할 사람은?",
    "배달 도착했다고 나갔다가 옆집이랑 메뉴를 바꿔 올 사람은?",
    "적한테 보낼 도발을 팀 채팅에 쓰고 혼자 뿌듯해할 사람은?",
    "소개팅에서 어색하다고 디코 친구를 불러낼 사람은?",
    "부캐로 몰래 들어와도 한숨 소리 한 번에 들킬 사람은?",
    "공포 게임에서 제일 크게 비명 지르고 의자 소리라고 우길 사람은?",
    "친구가 힘들다니까 일단 게임 켜라고 할 사람은?",
    "친구 결혼식 축사에 게임 전적을 넣을 사람은?",
    "마이크 끄고 욕한 뒤 다시 켜서 정중하게 피드백할 사람은?",
    "게임에서 먼저 죽고 훈수를 가장 많이 둘 사람은?",
    "마이크를 끄고 혼자 열심히 얘기하고 있을 사람은?",
    "오늘 접속 안 한다고 해 놓고 제일 오래 남을 사람은?",
    "팀원들이 다 웃는데 혼자 무슨 말인지 모를 사람은?",
    "새 게임을 사 놓고 캐릭터만 두 시간 꾸밀 사람은?",
    "단체 사진에서 혼자 눈을 감았을 사람은?",
    "단톡방 오타 하나로 새 유행어를 만들 사람은?",
    "길을 잃고도 자신 있게 앞장설 사람은?",
    "라면 한 입만 달라고 하고 절반을 먹을 사람은?",
    "휴대폰을 손에 들고 휴대폰을 찾을 사람은?",
    "내 흑역사를 가장 많이 기억할 사람은?",
    "복권에 당첨돼도 평소랑 똑같이 행동할 사람은?",
    "친구가 힘들다고 하면 말없이 달려올 사람은?",
    "방탈출에서 아무것도 안 건드리고 정답을 맞힐 사람은?",
    "새벽에 갑자기 바다 보러 가자고 할 사람은?",
    "게임 닉네임을 가장 자주 바꿀 것 같은 사람은?",
    "여행 가서 숙소 침대부터 차지할 사람은?",
    "모르는 노래도 아는 척 따라 부를 사람은?",
    "한 번 본 영상도 열 번 본 것처럼 설명할 사람은?",
    "나 대신 중요한 면접을 맡기고 싶은 사람은?",
    "무인도에 떨어져도 제일 잘 살아남을 사람은?",
    "새벽 세 시에 전화해도 바로 받을 사람은?",
    "좀비가 나타나면 가장 먼저 도망갈 사람은?",
    "비밀 작전을 맡기고 싶은 사람은?",
    "게임 한 판만 더 하자고 할 사람은?",
    "여행 계획을 분 단위로 짜올 사람은?",
    "갑자기 유명해질 것 같은 사람은?",
    "몰래 생일 파티를 준비해 줄 사람은?",
    "처음 보는 사람과 가장 빨리 친해질 사람은?",
    "외계인을 만나면 일단 셀카부터 찍을 사람은?",
)
PAIRS = (
    ("죽을 때마다 엄마 목소리로 또 죽었니", "킬할 때마다 내 목소리로 나 좀 치는데"),
    ("썸 타는 사람에게 내 디코 말투 공개", "디코 친구들에게 내 애교 말투 공개"),
    ("평생 내 훈수가 3초 늦게 전달됨", "평생 팀원 오더가 3초 뒤에 들림"),
    (
        "하루 동안 말할 때마다 내 속마음도 같이 송출",
        "한 달 동안 거짓말할 때마다 디코 입장음 재생",
    ),
    ("내 흑역사 영상에 친구들 실시간 해설", "친구들 앞에서 내가 직접 흑역사 영상 해설"),
    ("퇴근 후 팀장이 매일 듀오 초대", "출근할 때마다 팀장이 어제 내 패배 원인 분석"),
    (
        "잠수 탈 때마다 진짜 이유 자동 공지",
        "접속할 때마다 어제 마지막 검색어 자동 공지",
    ),
    ("친구가 내 전 애인과 매일 듀오", "전 애인이 우리 길드장으로 복귀"),
    ("내가 삐지면 닉네임 옆에 삐짐 표시", "내가 설레면 상대에게 알림 전송"),
    ("디코 친구들이 내 소개팅 답장 대신 쓰기", "부모님이 내 게임 채팅 대신 치기"),
    ("친구들이 내 검색 기록 보기", "부모님이 내 단톡방 보기"),
    ("매판 내가 MVP인데 패배", "매판 꼴찌인데 승리"),
    ("평생 핑 200으로 게임", "평생 화면 30프레임으로 게임"),
    ("내가 죽을 때마다 전원에게 리플레이 공개", "내가 틀린 훈수만 모아 매주 공개"),
    ("게임할 때 내 목소리에 에코", "한마디 할 때마다 자동 박수"),
    ("항상 상대 팀에 전 애인", "항상 우리 팀에 직장 상사"),
    ("평생 혼자만 게임하기", "평생 친구가 고른 게임만 하기"),
    ("목소리가 한 옥타브 높아지기", "말끝마다 효과음 붙기"),
    ("하루에 한 번 10초 되감기", "일 년에 한 번 하루 되감기"),
    ("평생 치킨만 포기", "평생 피자만 포기"),
    ("여행은 무조건 즉흥", "여행은 무조건 분 단위 계획"),
    ("친구의 생각이 다 들림", "친구가 내 생각을 다 들음"),
    ("손만 대면 완벽한 요리", "눕기만 하면 완벽한 숙면"),
    ("일주일 동안 휴대폰 없이 살기", "한 달 동안 배달 음식 없이 살기"),
    ("약속마다 1시간 일찍 도착", "약속마다 친구가 30분 지각"),
    ("말할 때마다 속마음 자막", "걸을 때마다 내 테마곡 재생"),
    ("매일 같은 옷 입고 자유롭게 외출", "매일 새 옷 입고 집에만 있기"),
    ("평생 내 생일에만 비", "평생 여행 첫날에만 비"),
    ("평생 음료는 물만 마시기", "평생 음식은 싱겁게 먹기"),
    ("10년 전으로 기억 갖고 가기", "10년 후 통장 잔액 미리 보기"),
    ("하루에 한 번 순간이동", "하루에 한 번 시간 정지"),
    ("평생 여름", "평생 겨울"),
    ("맛있는 집밥 무료", "원하는 배달 음식 반값"),
    ("과거의 나에게 문자 한 통", "미래의 나에게 질문 한 번"),
    ("영화 속 주인공 되기", "게임 속 주인공 되기"),
    ("매일 1시간 더 자기", "매일 1시간 일찍 퇴근하기"),
    ("동물과 대화하기", "모든 외국어 말하기"),
    ("평생 야식 금지", "평생 간식 금지"),
    ("무조건 30분 일찍 도착", "무조건 5분 지각"),
    ("항상 최고의 팀원 만나기", "항상 최고의 컨디션으로 게임하기"),
)


FAMILY = {}
for context, *actions in PICK_GROUPS:
    for action in actions:
        FAMILY[f"{context} {action} 사람은?"] = context
PICKS += tuple(FAMILY)
for context, *choices in BALANCE_GROUPS:
    for pair in combinations(choices, 2):
        FAMILY[pair] = context
PAIRS += tuple(q for q in FAMILY if isinstance(q, tuple))
LIAR_DECKS = {
    category: tuple(tuple(pair) for group in groups.values() for pair in group)
    for category, groups in LIAR.items()
}


# Editorial estimates for groups that require specific background knowledge.
SPECIALIST_GROUPS = {
    "과일칵테일",
    "한국사극",
    "육상필드",
    "채팅줄임말",
    "관현악",
    "오케스트라",
    "픽사",
    "지브리",
    "경쟁슈팅",
    "철도",
    "구움과자",
    "공항근무",
}
SPECIALIST = {
    tuple(pair)
    for groups in LIAR.values()
    for group, pairs in groups.items()
    if group in SPECIALIST_GROUPS
    for pair in pairs
}


def poll_deck(g, kind, rounds):
    bank = PICKS if kind == "pick" else PAIRS
    recent = g.recent.get(kind, [])
    avoid = {FAMILY.get(q, q) for q in recent[-20:]}
    recent = set(recent)
    groups = {}
    for question in bank:
        if question not in recent:
            groups.setdefault(FAMILY.get(question, question), []).append(question)
    # Pick distinct scenarios, weighted by the number of unused prompts.
    deck = []
    while len(deck) < rounds:
        keys = [key for key in groups if key not in avoid] or list(groups)
        key = g.rng.choices(keys, weights=[len(groups[k]) for k in keys])[0]
        deck.append(g.rng.choice(groups.pop(key)))
    return deck


def require(condition):
    if not condition:
        raise ValueError


def ladder(size, rng):
    # A shuffled destination order is uniform. Adjacent swaps draw its exact paths.
    target = list(range(size))
    rng.shuffle(target)
    slots = list(range(size))
    steps = []
    for _ in range(size):
        i = rng.randrange(size - 1)
        steps.append(i)
        slots[i], slots[i + 1] = slots[i + 1], slots[i]
    for i, dest in enumerate(target):
        j = slots.index(dest)
        while j > i:
            steps.append(j - 1)
            slots[j - 1], slots[j] = slots[j], slots[j - 1]
            j -= 1
    return steps, target


class Party:
    def __init__(self, kind):
        self.kind = kind
        self.public = {}
        self.votes = {}

    def start(self, g, p):
        ids = g.players.copy()
        rng = g.rng
        n = len(ids)
        require(n >= (3 if self.kind == "liar" else 2))
        rng.shuffle(ids)
        if self.kind == "quiz":
            self.deck = rng.sample(PICTURES, 5) + rng.sample(LINES, 5)
            rng.shuffle(self.deck)
            self.quiz_next(g)
            return
        if self.kind == "teams":
            count = p.get("teams", 2)
            require(type(count) is int and 2 <= count <= n)
            self.public = {"teams": [ids[i::count] for i in range(count)]}
        elif self.kind == "wheel":
            self.public = {"winner": ids[0]}
        elif self.kind == "ladder":
            labels = p.get("labels") or ["당첨"] + ["통과"] * (n - 1)
            require(
                isinstance(labels, list)
                and len(labels) == n
                and all(isinstance(v, str) and 0 < len(v.strip()) <= 24 for v in labels)
            )
            steps, bottom = ladder(n, rng)
            self.public = {"steps": steps, "labels": labels, "bottom": bottom}
        elif self.kind == "liar":
            category = p.get("category", "랜덤")
            variant = p.get("variant", "classic")
            require(variant in ("classic", "blind"))
            if category == "랜덤":
                category = rng.choice(list(LIAR))
            require(isinstance(category, str) and category in LIAR)
            self.liar = ids[0]
            recent = g.recent.setdefault(("liar", category), [])
            pairs = LIAR_DECKS[category]
            choices = [pair for pair in pairs if pair not in recent]
            if recent:
                fresh = [
                    pair for pair in choices if not set(pair).intersection(recent[-1])
                ]
                choices = fresh or choices
            if not recent or recent[-1] in SPECIALIST:
                choices = [q for q in choices if q not in SPECIALIST] or choices
            pair = rng.choice(choices)
            recent.append(pair)
            del recent[: -min(20, len(pairs) - 1)]
            self.word, self.other = rng.sample(pair, 2)
            self.public = {"topic": category, "variant": variant}
        elif self.kind in ("pick", "balance"):
            rounds = p.get("rounds", 10)
            require(type(rounds) is int and rounds in (5, 10, 15, 20))
            self.deck = poll_deck(g, self.kind, rounds)
            self.results = []
            self.next_poll(g)
            return
        else:
            raise ValueError
        if self.kind in ("teams", "ladder", "wheel"):
            self.public["draw_ids"] = g.players.copy()
        g.round_id = uuid4().hex
        g.enter(
            "FINISHED" if self.kind in ("teams", "ladder", "wheel") else "PARTY", None
        )

    def next_poll(self, g):
        require(self.kind in ("pick", "balance") and self.deck)
        self.votes = {}
        self.public = {
            "number": len(self.results) + 1,
            "total": len(self.results) + len(self.deck),
        }
        question = self.deck.pop()
        recent = g.recent.setdefault(self.kind, [])
        recent.append(question)
        del recent[:-60]
        if self.kind == "pick":
            self.public["topic"] = question
        else:
            self.public.update(
                topic=FAMILY.get(question, "둘 중 하나만 고른다면?"), options=question
            )
        g.round_id = uuid4().hex
        g.enter("PARTY", None)

    def finish_polls(self, g):
        self.public = {"results": list(self.results)}
        g.enter("FINISHED", None)

    def quiz_next(self, g):
        if not self.deck:
            self.public = {}
            g.enter("FINISHED", None)
            return
        prompt, answers = self.deck.pop()
        self.answers = answers.split("|")
        self.misses = set()
        self.public = {
            "prompt": prompt,
            "picture": (prompt, answers) in PICTURES,
            "number": 10 - len(self.deck),
        }
        g.round_id = uuid4().hex
        g.enter("PARTY", 15)

    def reveal(self, g, winner=None):
        if winner:
            g.score[winner] += 1
        self.public.update(answer=self.answers[0], solved=winner)
        g.enter("PARTY", 2)

    def finish_liar(self, g, outcome):
        self.public.pop("guessing", None)
        self.public.update(word=self.word, guess_result=outcome)
        if self.public["variant"] == "blind":
            self.public["odd_word"] = self.other
        g.enter("FINISHED", None)

    def tick(self, g):
        if self.kind == "liar":
            self.finish_liar(g, "timeout")
        elif self.kind in ("pick", "balance"):
            self.next_poll(g)
        elif "answer" in self.public:
            self.quiz_next(g)
        else:
            self.reveal(g)

    def vote(self, g, u, value):
        require(g.phase == "PARTY" and self.kind in ("pick", "balance", "liar"))
        require(u not in self.votes)
        if self.kind == "balance":
            require(value in ("0", "1"))
        else:
            require(value in g.players and (self.kind != "liar" or value != u))
        require("counts" not in self.public)
        self.votes[u] = value
        self.tally(g)

    def tally(self, g):
        if len(self.votes) == len(g.players):
            counts = Counter(self.votes.values())
            self.public["counts"] = dict(counts)
            if self.kind == "liar":
                top = [k for k, v in counts.items() if v == max(counts.values())]
                caught = top == [self.liar]
                self.public.update(liar=self.liar, caught=caught)
                if caught:
                    self.public["guessing"] = True
                    g.round_id = uuid4().hex
                    g.enter("PARTY", 30)
                else:
                    self.finish_liar(g, "escaped")
            else:
                self.results.append(self.public.copy())
                if self.deck:
                    g.enter("PARTY", 6)
                else:
                    self.finish_polls(g)

    def command(self, g, u, t, p):
        if t == "party.start":
            require(u == g.host and g.phase == "WAITING")
            self.start(g, p)
        elif t == "party.next":
            require(u == g.host and g.phase == "PARTY" and "counts" in self.public)
            self.next_poll(g)
        elif t == "party.vote":
            self.vote(g, u, p["value"])
        elif t == "party.answer" and self.kind == "liar":
            require(
                g.phase == "PARTY"
                and self.public.get("guessing")
                and u == self.liar
                and g.now() < g.deadline
            )
            guess = p.get("value")
            require(isinstance(guess, str) and 0 < len(guess.strip()) <= 50)
            self.finish_liar(
                g, "correct" if canonical(guess) == canonical(self.word) else "wrong"
            )
        elif t == "party.answer":
            require(
                self.kind == "quiz"
                and g.phase == "PARTY"
                and "answer" not in self.public
            )
            value = p["value"]
            require(isinstance(value, str) and 0 < len(value.strip()) <= 50)
            if canonical(value) in self.answers:
                self.reveal(g, u)
            else:
                self.misses.add(u)
        elif t == "game.stop":
            require(u == g.host and g.phase == "PARTY")
            if self.kind in ("pick", "balance") and self.results:
                self.finish_polls(g)
                return
            self.public = {"cancelled": True}
            g.enter("FINISHED", None)
        elif t == "game.rematch":
            require(u == g.host and g.phase == "FINISHED")
            g.reset()
            g.party = Party(self.kind)
        else:
            raise ValueError

    def view(self, g, u):
        data = dict(
            self.public, kind=self.kind, voted=u in self.votes, votes=len(self.votes)
        )
        if g.phase == "WAITING" and self.kind == "liar":
            data["categories"] = ["랜덤", *LIAR]
        if g.phase == "PARTY" and self.kind == "liar":
            if self.public.get("guessing"):
                return data
            if self.public["variant"] == "blind":
                data["word"] = self.other if u == self.liar else self.word
                return data
            data["role"] = "라이어" if u == self.liar else "시민"
            if u != self.liar:
                data["word"] = self.word
        if g.phase == "PARTY" and self.kind == "quiz":
            data["missed"] = u in self.misses
        return data
