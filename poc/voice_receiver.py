"""Post-decode mock boundary. No Discord connection."""

import asyncio
from collections import deque

from backend.korean import matches

__all__ = ["Receiver", "matches", "transcribe"]


class Receiver:
    def __init__(self, channel, limit=64):
        self.channel = channel
        self.queue = deque(maxlen=limit)
        self.allowed = set()
        self.paused = False

    def revoke(self, user):
        self.allowed.discard(user)
        self.queue = deque(
            (item for item in self.queue if item[0] != user), maxlen=self.queue.maxlen
        )

    def receive(self, user, channel, bot, epoch, pcm):
        if self.paused or bot or channel != self.channel or user not in self.allowed:
            return
        if len(self.queue) == self.queue.maxlen:
            self.paused = True
            self.queue.clear()
            return
        self.queue.append((user, epoch, pcm))


async def transcribe(mode, local, cloud, chunk, permitted, all_cloud, timeout=2):
    if not permitted():
        return
    if mode in ("LOCAL", "AUTO"):
        try:
            return await asyncio.wait_for(local(chunk), timeout)
        except (TimeoutError, OSError):
            if mode == "LOCAL":
                raise
    if mode in ("AUTO", "CLOUD") and permitted() and all_cloud() and cloud:
        return await asyncio.wait_for(cloud(chunk), timeout)
    raise RuntimeError("STT_UNAVAILABLE")
