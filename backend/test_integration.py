from importlib import import_module

import pytest

from backend.ledger import Ledger
from backend.test_game import hit, play
from poc.executor import Effects
from poc.sound import tone


class FakePort:
    def __init__(self):
        self.owned = {}
        self.writes = []
        self.denied = False

    def current(self, g, u, c):
        if self.denied:
            raise PermissionError
        return u in self.owned

    def set_mute(self, g, u, c, value, key):
        self.writes.append((u, value))
        if value:
            self.owned[u] = key
        else:
            del self.owned[u]

    def confirmed_owner(self, g, u, c, key):
        return self.owned.get(u) == key


def test_T07_T09_T18(tmp_path):
    g = play("survival")
    port = FakePort()
    executor = Effects(Ledger(tmp_path / "ledger.sqlite"), port, "guild", "channel")
    for u in ["1", "2"]:
        hit(g, u)
        assert executor.flush(g)
    p = {"violation_id": next(iter(g.hits))}
    g.command("1", "violation.appeal", p)
    g.command("2", "violation.resolve", {**p, "approved": True})
    assert g.phase == "PLAYING" and executor.flush(g)
    assert set(port.owned) == {"2"}
    g.command("1", "game.stop", {})
    assert executor.flush(g) and not port.owned
    assert port.writes == [("1", True), ("2", True), ("1", False), ("2", False)]
    executor.ledger.db.close()


def test_T27_T14(tmp_path):
    g = play("survival")
    port = FakePort()
    port.denied = True
    executor = Effects(Ledger(tmp_path / "ledger.sqlite"), port, "guild", "channel")
    hit(g)
    assert not executor.flush(g)
    assert not port.writes and g.phase == "PAUSED"
    port.denied = False
    assert executor.flush(g)
    g.command("1", "game.resume", {})
    hit(g, "2")
    assert g.out == {"1"}
    executor.ledger.db.close()


def test_mock_aggregate():
    b = import_module("stt-worker.benchmark").Benchmark()
    assert b.report()["recall"] is None
    for pair in [(True, True), (False, True), (False, False), (True, False)]:
        b.observe(*pair, 500)
    r = b.report()
    assert r["recall"] == r["precision"] == r["fpr"] == 0.5 and r["p95_ms"] == 500
    assert len(tone("hit")) == 28800


def test_T16():
    g = play()
    for i in range(11):
        hit(g, "1", i + 1, g.time - 1, g.time)
        g.time += 4
    assert g.score["1"] == -10 and g.ranking() == {"1": 3, "2": 1, "3": 1}


def test_T28_restore_crash(tmp_path):
    path = tmp_path / "recover.sqlite"

    class CrashPort(FakePort):
        def set_mute(self, g, u, c, value, key):
            super().set_mute(g, u, c, value, key)
            if not value:
                raise SystemExit

    port = CrashPort()
    ledger = Ledger(path)
    ledger.apply(port, "guild", "1", "channel", "game", "survival")
    with pytest.raises(SystemExit):
        ledger.recover(port, "game")
    assert ledger.pending()[0][-1] == "PENDING_RESTORE"
    ledger.db.close()
    reopened = Ledger(path)
    assert reopened.recover(port, "game") and port.writes == [("1", True), ("1", False)]
    reopened.db.close()
