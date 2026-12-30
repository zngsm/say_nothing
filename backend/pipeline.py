"""One serial consumer per room. Only the internal voice adapter may enqueue."""

import asyncio
import struct
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from poc.voice_receiver import transcribe


class Local:
    def __init__(self, gpu=True):
        self.gpu = gpu
        self.proc = None
        self.lock = asyncio.Lock()

    async def open(self):
        if self.proc:
            raise RuntimeError("Already running")
        self.proc = await asyncio.create_subprocess_exec(
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "stt-worker/local.py"),
            *(["--gpu"] if self.gpu else []),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            if await asyncio.wait_for(self.proc.stdout.readexactly(2), 45) != b"OK":
                raise OSError
        except BaseException:
            await self.close()
            raise

    async def close(self):
        p, self.proc = self.proc, None
        if p:
            if p.returncode is None:
                p.kill()
            await p.wait()

    async def __call__(self, pcm):
        async with self.lock:
            p = self.proc
            if not p or p.returncode is not None:
                raise OSError
            try:
                p.stdin.write(struct.pack("<I", len(pcm)) + pcm)
                await p.stdin.drain()
                n = struct.unpack("<I", await p.stdout.readexactly(4))[0]
                if n > 8192:
                    raise OSError
                return (await p.stdout.readexactly(n)).decode()
            except BaseException:
                # A cancelled read must not become the next player's result.
                await self.close()
                raise


@dataclass(frozen=True)
class Chunk:
    room: str
    game: str
    round_id: str
    epoch: int
    user: str
    version: int
    uid: str
    start: float
    end: float
    pcm: bytes = field(repr=False)


class Pipeline:
    def __init__(self, actor, local, channel, mode="LOCAL", cloud=None, limit=24):
        self.actor, self.local, self.channel = actor, local, channel
        self.mode, self.cloud = mode, cloud
        self.permits = {}
        self.queue = deque(maxlen=limit)
        self.active = None
        self.dropped = 0

    def pause(self):
        self.dropped += len(self.queue)
        self.queue.clear()
        g = self.actor.game
        if g.phase == "PLAYING":
            g.command(g.host, "game.pause", {})
            self.actor.sequence += 1

    def consent(self, user, local, cloud=False):
        if user not in self.actor.game.players:
            raise ValueError
        if user in self.permits and (not local or (self.permits[user] and not cloud)):
            self.permits.pop(user)
            self.pause()
            if self.active:
                self.active.cancel()
        if local is True:
            self.permits[user] = cloud is True

    def allowed(self, c):
        g = self.actor.game
        return (
            c.room == self.actor.id
            and c.game == g.id
            and c.round_id == g.round_id
            and c.epoch == g.epoch
            and c.user in self.permits
            and c.user not in g.out
            and (
                g.party.accepts(g, c.user, c.version)
                if g.reading
                else (
                    g.phase in ("PLAYING", "ROUND_SETTLING")
                    and 1 <= c.version <= len(g.versions[c.user])
                    and (
                        g.phase == "PLAYING"
                        or (c.end <= g.cut and g.now() < g.deadline)
                    )
                )
            )
        )

    def submit(self, c, channel, bot):
        self.actor.tick()
        g = self.actor.game
        if bot or channel != self.channel or not self.allowed(c):
            return False
        if (
            not 6400 <= len(c.pcm) <= 128000
            or len(c.pcm) % 2
            or not g.start <= c.start < c.end <= g.now()
        ):
            return False
        if len(self.queue) == self.queue.maxlen:
            self.pause()
            return False
        self.queue.append(c)
        return True

    async def step(self):
        if self.active or not self.queue:
            return
        c = self.queue.popleft()
        self.actor.tick()
        if not self.allowed(c):
            return
        g = self.actor.game
        self.active = asyncio.create_task(
            transcribe(
                self.mode,
                self.local,
                self.cloud,
                c.pcm,
                lambda: self.allowed(c),
                lambda: all(self.permits.get(u, False) for u in g.players),
                timeout=70 if self.mode == "CLOUD" else 2,
            )
        )
        try:
            text = await self.active
            self.actor.tick()
            if text is not None and self.allowed(c):
                if g.reading:
                    g.party.consume(g, c, text)
                    self.actor.sequence += 1
                    return
                before = len(g.seen)
                g.speech_result(
                    c.round_id,
                    c.user,
                    c.version,
                    c.uid,
                    c.start,
                    c.end,
                    text,
                    epoch=c.epoch,
                )
                if self.actor.observe and len(g.seen) > before:
                    self.actor.observe(c.user, g.habits.get(c.user), text)
                self.actor.sequence += 1
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise
        except (OSError, EOFError, RuntimeError, ValueError):
            self.pause()
        finally:
            self.active = None
