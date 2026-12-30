"""Discord voice test. All media stays on inherited anonymous pipes."""

import asyncio
import base64
import json
import struct
import sys
import time
from pathlib import Path
from uuid import uuid4

from backend.cloud import Remote
from backend.pipeline import Chunk, Local, Pipeline
from poc.sound import tone

ROOT = Path(__file__).resolve().parents[1]
NODE = (
    ROOT / ".node/node-v22.16.0-win-x64/node.exe" if sys.platform == "win32" else "node"
)
HEADER = struct.Struct("<BIdHI")


class Live:
    def __init__(self, actor):
        self.actor = actor
        self.roster = tuple(actor.game.players)
        self.reading = actor.game.reading
        self.cloud = getattr(actor, "cloud", None)
        self.worker = Remote(self.cloud) if self.cloud else Local()
        self.pipe = Pipeline(
            actor,
            None if self.cloud else self.worker,
            "discord",
            mode="CLOUD" if self.cloud else "LOCAL",
            cloud=self.worker if self.cloud else None,
            limit=12,
        )
        self.node = None
        self.tasks = []
        self.versions = []
        self.status = "connecting"
        self.closed = False
        self.sent = None
        self.sent_at = 0
        self.muted = set()
        self.sound_state = None
        self.sound_warning = False

    def write(self, data):
        self.node.stdin.write((json.dumps(data) + "\n").encode())

    async def open(self):
        if self.cloud and set(self.roster) != self.actor.cloud_consent:
            raise PermissionError
        await self.worker.open()
        if self.closed:
            raise OSError
        self.node = await asyncio.create_subprocess_exec(
            NODE,
            "room_voice.cjs",
            cwd=ROOT / "poc",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        if self.closed:
            raise OSError
        g = self.actor.game
        self.write(
            {
                "ids": self.roster,
                "mode": g.settings.mode,
                "reading": self.reading,
                "game": g.id,
                "location": self.actor.location,
            }
        )
        reply = await self.node.stdout.readexactly(2)
        if reply == b"NO":
            raise PermissionError
        if reply != b"OK":
            raise OSError
        for u in self.roster:
            self.pipe.consent(
                u, True, bool(self.cloud and u in self.actor.cloud_consent)
            )
        self.sound_state = self.counters()
        self.status = "ready"
        self.tasks = [asyncio.create_task(f()) for f in (self.read, self.consume)]

    def counters(self):
        g = self.actor.game
        return (
            g.phase,
            g.round_id,
            len(g.hits),
            sum(getattr(g, "correct", {}).values()),
        )

    def sound(self, name):
        pcm = base64.b64encode(tone(name)).decode("ascii")
        self.write({"sound": name, "mono": pcm})

    def sync(self):
        if self.closed or self.status == "connecting":
            return
        g = self.actor.game
        if (
            any(t.done() for t in self.tasks)
            or (
                self.worker.failed
                if self.cloud
                else self.worker.proc.returncode is not None
            )
            or self.node.returncode is not None
        ):
            raise OSError
        if self.sent and time.monotonic() - self.sent_at > 15:
            raise OSError
        if g.effects and self.sent is None:
            action, user = g.effects[0]
            if g.settings.mode != "survival":
                raise RuntimeError
            self.sent = (action, user)
            self.sent_at = time.monotonic()
            self.write({"effect": action, "seat": self.roster.index(user)})
        target = (
            [0 if u in g.out else len(g.versions[u]) for u in self.roster]
            if g.phase == "PLAYING"
            else []
        )
        if g.reading and g.party.stage == "read":
            target = [g.party.turn if u == g.party.reader else 0 for u in self.roster]
        if target != self.versions:
            if g.phase == "ROUND_SETTLING":
                self.write({"cutMs": int((time.time() - (g.now() - g.cut)) * 1000)})
            else:
                self.write(target)
            self.versions = target
            self.status = "listening" if target else "ready"
        state = self.counters()
        if self.sound_state:
            phase, rid, hits, correct = self.sound_state
            if rid == g.round_id:
                if state[2] > hits and g.settings.mode != "bet":
                    self.sound("hit")
                if state[3] > correct:
                    self.sound("guess")
            if phase != g.phase:
                if g.phase == "ROUND_PREPARING" and g.ordinal == 1:
                    self.sound("start")
                if g.phase == "PLAYING" and phase == "COUNTDOWN":
                    self.sound("round")
                if g.phase == "ROUND_RESULT":
                    self.sound("result")
        self.sound_state = state

    async def read(self):
        while True:
            stream = self.node.stdout
            seat, v, last, voiced, n = HEADER.unpack(
                await stream.readexactly(HEADER.size)
            )
            if seat == 253:
                if not self.closed:
                    self.actor.game.set_input_muted(
                        {user for i, user in enumerate(self.roster) if v & (1 << i)}
                    )
                continue
            if seat == 254:
                self.sound_warning = True
                continue
            if seat == 255:
                self.ack(v)
                continue
            if not 0 < n <= 768000 or n % 3840 or not 10 <= voiced <= n // 3840:
                raise OSError
            first = None
            if self.reading:
                first = struct.unpack("<d", await stream.readexactly(8))[0]
                if not 0 <= first <= last:
                    raise OSError
            raw = await stream.readexactly(n)
            self.accept(seat, v, last, voiced, raw, first)
            del raw

    def ack(self, index):
        g = self.actor.game
        if (
            not self.sent
            or not g.effects
            or g.effects[0] != self.sent
            or self.sent[1] != self.roster[index]
        ):
            raise OSError
        action, user = g.effects.pop(0)
        (self.muted.add if action == "mute" else self.muted.discard)(user)
        self.sent = None
        self.actor.sequence += 1

    def accept(self, seat, v, last, voiced, raw, first=None):
        import numpy as np

        g = self.actor.game
        if self.closed or seat >= len(self.roster):
            return
        user = self.roster[seat]
        if g.reading:
            if not g.party.accepts(g, user, v):
                return
        elif (
            g.phase not in ("PLAYING", "ROUND_SETTLING")
            or (g.phase == "PLAYING" and not self.versions)
            or not 1 <= v <= len(g.versions[user])
        ):
            return
        end = g.now() - max(0, time.time() - last / 1000)
        # Reading needs elapsed speech time, including pauses within a chunk.
        duration = (last - first) / 1000 + 0.02 if first is not None else voiced * 0.02
        start = max(g.start, end - duration)
        if start >= end:
            return
        mono = (
            np.frombuffer(raw, dtype="<i2")
            .reshape(-1, 6)
            .mean(axis=1)
            .astype("<i2")
            .tobytes()
        )
        self.pipe.submit(
            Chunk(
                self.actor.id,
                g.id,
                g.round_id,
                g.epoch,
                user,
                v,
                uuid4().hex,
                start,
                end,
                mono,
            ),
            "discord",
            False,
        )

    async def consume(self):
        while True:
            if self.pipe.queue:
                await self.pipe.step()
            else:
                await asyncio.sleep(0.025)

    def halt(self):
        self.closed = True
        self.pipe.queue.clear()
        self.pipe.permits.clear()
        for t in self.tasks:
            t.cancel()
        if self.node and self.node.returncode is None:
            if (
                self.actor.game.phase == "FINISHED"
                and self.status != "connecting"
                and not self.node.stdin.is_closing()
            ):
                try:
                    self.sound("finish")
                except (OSError, RuntimeError):
                    pass
            self.node.stdin.close()

    async def close(self):
        self.halt()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        if self.node:
            try:
                await asyncio.wait_for(self.node.wait(), 45)
            except TimeoutError:
                self.node.kill()
                await self.node.wait()
        await self.worker.close()
