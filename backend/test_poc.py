import asyncio

import pytest

from backend.ledger import Ledger
from poc.voice_receiver import Receiver, matches, transcribe


@pytest.mark.parametrize(
    "word,yes,no",
    [
        ("치킨", "치킨을", "치킨집"),
        ("게임", "게임이", "게임기"),
        ("진짜", "진짜로?", "진작"),
        ("근데", "근데", "그런데"),
    ],
)
def test_T23(word, yes, no):
    assert matches(word, yes) and not matches(word, no)


def test_T24():
    calls = []

    async def broken(chunk):
        raise TimeoutError

    async def remote(chunk):
        calls.append(1)

    for mode in ("LOCAL", "AUTO", "CLOUD"):
        with pytest.raises(RuntimeError if mode != "LOCAL" else TimeoutError):
            asyncio.run(
                transcribe(mode, broken, remote, None, lambda: True, lambda: False)
            )
    assert not calls
    asyncio.run(transcribe("AUTO", broken, remote, None, lambda: True, lambda: True))
    assert calls == [1]


def test_T25_T26_T30():
    r = Receiver("1", 2)
    r.allowed = {"a", "b"}
    for u in ("a", "b", "c"):
        r.receive(u, "1", False, 1, bytes(4))
    r.receive("a", "1", True, 1, bytes(4))
    r.revoke("a")
    assert list(r.queue) == [("b", 1, bytes(4))]
    for _ in range(2):
        r.receive("b", "1", False, 1, bytes(4))
    assert r.paused and not r.queue


@pytest.mark.parametrize("crash", [True, False])
def test_T27_T28(tmp_path, crash):
    path = tmp_path / "m.sqlite"
    db = Ledger(path)

    class Port:
        muted = True
        owner = None

        def current(self, *args):
            return self.muted

        def confirmed_owner(self, g, u, c, k):
            return self.owner == k

        def set_mute(self, g, u, c, value, key):
            assert db.pending()[0][-1] == (
                "PENDING_APPLY" if value else "PENDING_RESTORE"
            )
            self.muted = value
            if crash and value:
                raise SystemExit

    p = Port()
    args = (p, "1", "2", "3", "game")
    with pytest.raises(PermissionError):
        db.apply(*args, "survival")
    db.apply(*args, "score")
    assert not db.pending()
    p.muted = False
    if crash:
        with pytest.raises(SystemExit):
            db.apply(*args, "survival")
    else:
        db.apply(*args, "survival")
    db.db.close()
    db = Ledger(path)
    assert not db.recover(p, "game") and p.muted
    p.owner = db.pending()[0][0]
    assert db.recover(p, "game") and not p.muted
    db.db.close()
