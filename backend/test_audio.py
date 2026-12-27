import pytest

from poc.audio import Segmenter
from poc.voice_receiver import Receiver


@pytest.mark.parametrize("n", [3, 6, 10])
def test_separation_T25_T26(n):
    r = Receiver("ch")
    active = {str(i): ("game", "round", 1, 1) for i in range(1, n + 1)}
    r.allowed = set(active)
    seg = Segmenter(r, any)
    chunks = []
    for t in range(35):
        for user, stamp in active.items():
            frame = bytes([int(user), 0]) * 1920 if t < 10 else bytes(3840)
            r.receive(user, "ch", False, stamp, frame)
        r.receive("1", "ch", True, active["1"], bytes(2))
        if t == 9:
            seg.revoke("1")
        chunks.extend(seg.drain(active))
    assert len(chunks) == n - 1
    for user, stamp, uid, mono, ms in chunks:
        assert user != "1" and ms == 200 and len(mono) == 35 * 640
        assert mono[:6400] == bytes([int(user), 0]) * 3200
    assert not seg.streams


def test_version_boundary():
    r = Receiver("1")
    r.allowed = {"a"}
    seg = Segmenter(r, any)
    r.receive("a", "1", False, (1,), bytes([1]) * 3840)
    assert not list(seg.drain({"a": (1,)}))
    assert seg.streams
    assert not list(seg.drain({"a": (2,)}))
    assert not seg.streams
