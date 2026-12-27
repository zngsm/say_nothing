"""Conservative token matching for recognized speech, never for typed guesses."""

import re
from unicodedata import normalize

# Whole tails only. Substring matching also catches compounds such as 게임기.
TAIL = re.compile(
    r"(?:"
    r"(?:이?라니까|이?라던데|이?라더라|이?라구|이?라던가|이?라는데|이?라니|이?라면서|이?래서|이?랬어|이었지|였지|이?거야|인가봐|이었나|였나|이기도|이겠지|이군|이구나|이니|이었잖아|였잖아|이에여|예여|에다가|한테서|이라고는|이라고도|이라는게)"
    r"|"
    r"(?:은|는|이|가|을|를|도|만|과|와|의|랑|이랑|하고|에|에서|에게|한테|으로|로|부터|까지|보다|처럼|밖에|조차|마저|마다|라도|이라도|이나|나|이든|든|따위)"
    r"|(?:이랑|랑|하고|과|와|에서|에|에게|한테|으로|로|부터|까지|보다|처럼|만|에도|으로도)(?:은|는|도|만|이|을|를)"
    r"|(?:이?라고|이?라서|이?라면|이?라는|이?란|이?라도|이?래|이?잖아|이?거든|이?네|이?죠|이?지|이?야|이?다|이?냐|이?냐고|인데|인가|일까|이면|이니까|이든지|이었어|였어|이었는데|였는데|이에요|예요|입니다|입니까)"
    r")?요?"
)


def matches(word, text):
    word = normalize("NFC", word)
    if not re.fullmatch("[가-힣]{2,10}", word):
        return False
    for token in re.findall(r"\w+", normalize("NFC", text)):
        if token.startswith(word) and TAIL.fullmatch(token[len(word) :]):
            return True
    return False
