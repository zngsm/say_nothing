"""Trusted gateway IPC. Only the gateway can supply a slash command identity."""

import asyncio
import json

from fastapi import HTTPException

from backend.live import NODE, ROOT


class Directory:
    def __init__(self):
        self.proc = None
        self.lock = asyncio.Lock()
        self.tasks = set()
        self.reader = self.reply = self.handler = self.supervisor = None

    async def start(self, handler):
        self.handler = handler
        await self.lookup("0")
        self.supervisor = asyncio.create_task(self.watch())

    async def watch(self):
        while True:
            await asyncio.sleep(15)
            if not self.proc or self.proc.returncode is not None:
                try:
                    await self.lookup("0")
                except HTTPException:
                    pass

    async def close(self):
        tasks = list(self.tasks)
        if self.supervisor:
            tasks.append(self.supervisor)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self.stop()

    async def stop(self):
        proc, self.proc = self.proc, None
        if proc and proc.returncode is None:
            proc.stdin.close()
            try:
                await asyncio.wait_for(proc.wait(), 5)
            except TimeoutError:
                proc.kill()
                await proc.wait()
        if self.reader:
            await asyncio.gather(self.reader, return_exceptions=True)

    async def dispatch(self, proc, event):
        try:
            result = await self.handler(*event["args"])
        except (HTTPException, OSError, ValueError, KeyError, RuntimeError):
            result = None
        if proc is self.proc and proc.returncode is None:
            proc.stdin.write((json.dumps([event["id"], result]) + "\n").encode())

    async def read(self, proc):
        try:
            while line := await proc.stdout.readline():
                data = json.loads(line)
                if isinstance(data, dict) and self.handler:
                    if len(self.tasks) < 32:
                        task = asyncio.create_task(self.dispatch(proc, data))
                        self.tasks.add(task)
                        task.add_done_callback(self.tasks.discard)
                elif self.reply and not self.reply.done():
                    self.reply.set_result(data)
        finally:
            if self.reply and not self.reply.done():
                self.reply.set_exception(OSError())

    async def lookup(self, uid):
        if not uid.isascii() or not uid.isdecimal():
            raise HTTPException(403)
        async with self.lock:
            try:
                if not self.proc or self.proc.returncode is not None:
                    await self.stop()
                    self.proc = await asyncio.create_subprocess_exec(
                        NODE,
                        "directory.cjs",
                        cwd=ROOT / "poc",
                        stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.DEVNULL,
                    )
                    if (
                        await asyncio.wait_for(self.proc.stdout.readline(), 25)
                        != b"ready\n"
                    ):
                        raise OSError
                    self.reader = asyncio.create_task(self.read(self.proc))
                self.reply = asyncio.get_running_loop().create_future()
                self.proc.stdin.write((uid + "\n").encode())
                rows = await asyncio.wait_for(self.reply, 3)
                if not isinstance(rows, list):
                    raise OSError
                if len(rows) != 1:
                    return None
                guild, channel = rows[0]
                if not guild.isdecimal() or not channel.isdecimal():
                    raise ValueError
                return guild, channel
            except asyncio.CancelledError:
                await self.stop()
                raise
            except (OSError, ValueError, AttributeError, TypeError):
                await self.stop()
                raise HTTPException(503) from None
