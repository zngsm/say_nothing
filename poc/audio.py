"""Offline PCM framing probe. Assumes decoded 20 ms stereo PCM16 LE frames."""

from array import array
from dataclasses import dataclass, field
from uuid import uuid4


def mono16(frame):
    if len(frame) != 3840:
        raise ValueError
    samples = array("h", frame)
    return array(
        "h", (sum(samples[i : i + 6]) // 6 for i in range(0, len(samples), 6))
    ).tobytes()


@dataclass
class Buffer:
    stamp: tuple
    frames: list = field(default_factory=list)
    silence: int = 0
    voiced: int = 0


class Segmenter:
    def __init__(self, receiver, vad):
        self.receiver = receiver
        self.vad = vad
        self.streams = {}

    def revoke(self, u):
        self.receiver.revoke(u)
        self.streams.pop(u, None)

    def drain(self, active):
        """active maps eligible speakers to (game, round, epoch, word version)."""
        r = self.receiver
        for user, state in list(self.streams.items()):
            if r.paused or user not in r.allowed or active.get(user) != state.stamp:
                self.streams.pop(user)
        while r.queue:
            user, stamp, pcm = r.queue.popleft()
            if r.paused or user not in r.allowed or active.get(user) != stamp:
                continue
            state = self.streams.setdefault(user, Buffer(stamp))
            mono = mono16(pcm)
            if self.vad(mono):
                state.silence = 0
                state.voiced += 1
            elif not state.frames:
                continue
            else:
                state.silence += 1
            state.frames.append(mono)
            if state.silence >= 25 or len(state.frames) >= 200:
                self.streams.pop(user)
                if state.voiced >= 10:
                    yield (
                        user,
                        stamp,
                        uuid4().hex,
                        b"".join(state.frames),
                        state.voiced * 20,
                    )
