"""Optional Modal STT. Only a single-process host may own this budget."""

import re
import sqlite3
import time
from contextlib import closing

import httpx

UNAVAILABLE = "클라우드 음성 설정을 확인하세요. 일반 게임은 이용할 수 있어요."
EXHAUSTED = "음성 인식 사용 한도에 도달했어요. 일반 게임은 이용할 수 있어요."


class Budget:
    """Reserve estimated seconds before dispatch, including cold start and idle tail.
    The provider budget is authoritative. This guard uses a separate 32-day window.
    """

    def __init__(self, path, hours, clock=time.time):
        self.path = path
        self.limit = hours * 3600
        self.clock = clock
        self.last = None
        self.denied = False
        if not 1 <= hours <= 25:
            raise ValueError
        with closing(sqlite3.connect(path)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS usage(day INTEGER PRIMARY KEY,seconds INTEGER NOT NULL)"
            )
        self.refresh()

    def refresh(self):
        day = int(self.clock()) // 86400
        with closing(sqlite3.connect(self.path)) as db:
            self.used = db.execute(
                "SELECT COALESCE(SUM(seconds),0) FROM usage WHERE day>?", (day - 32,)
            ).fetchone()[0]
        self.day = day
        self.denied = self.used >= self.limit

    def available(self):
        if self.day != int(self.clock()) // 86400:
            self.refresh()
        return not self.denied

    def reserve(self):
        now = int(self.clock())
        if not self.available():
            raise OSError
        if self.last is not None and now < self.last:
            raise OSError
        if self.last == now:
            return
        # Charge a new session after 60 s without requests, even after restarts.
        cost = 150 if self.last is None or now - self.last >= 60 else now - self.last
        if self.used + cost > self.limit:
            self.denied = True
            raise OSError
        with closing(sqlite3.connect(self.path, timeout=0.3)) as db, db:
            db.execute(
                "INSERT INTO usage VALUES(?,?) ON CONFLICT(day) DO UPDATE SET seconds=seconds+excluded.seconds",
                (self.day, cost),
            )
        self.last = now
        self.used += cost


class Cloud:
    def __init__(self, env, path="voice-budget.sqlite", transport=None):
        self.transport = transport
        self.url = env.get("MODAL_STT_URL", "")
        self.key = env.get("MODAL_PROXY_KEY", "")
        self.secret = env.get("MODAL_PROXY_SECRET", "")
        self.budget = None
        if (
            env.get("STT_MODE") != "MODAL"
            or env.get("MODAL_LIMITS_CONFIRMED") != "true"
            or not re.fullmatch(
                r"https://[a-z0-9][a-z0-9-]{1,62}\.modal\.run/?", self.url
            )
            or not all(
                re.fullmatch(r"[!-~]{1,512}", v) for v in (self.key, self.secret)
            )
        ):
            return
        try:
            self.budget = Budget(path, int(env.get("MODAL_MAX_HOURS", "25")))
        except (ValueError, sqlite3.Error):
            self.budget = None

    def problem(self):
        try:
            if not self.budget:
                return UNAVAILABLE
            return "" if self.budget.available() else EXHAUSTED
        except sqlite3.Error:
            return UNAVAILABLE


class Remote:
    def __init__(self, cloud):
        self.cloud = cloud
        self.client = None
        self.failed = False

    async def open(self):
        if self.cloud.problem() or self.client:
            raise OSError
        self.client = httpx.AsyncClient(
            transport=self.cloud.transport,
            trust_env=False,
            follow_redirects=False,
            timeout=65,
        )
        await self.request(b"")

    async def close(self):
        if self.client:
            await self.client.aclose()
            self.client = None

    async def __call__(self, pcm):
        if not 6400 <= len(pcm) <= 128000 or len(pcm) % 2:
            raise ValueError
        return await self.request(pcm)

    async def request(self, pcm):
        c = self.cloud
        if not self.client or self.failed or c.problem():
            self.failed = True
            raise OSError
        try:
            c.budget.reserve()
            async with self.client.stream(
                "POST",
                c.url,
                content=pcm,
                headers={
                    "Modal-Key": c.key,
                    "Modal-Secret": c.secret,
                    "Content-Type": "application/octet-stream",
                },
            ) as response:
                if (
                    response.status_code != 200
                    or response.headers.get("content-type", "").split(";")[0]
                    != "text/plain"
                ):
                    raise ValueError
                data = bytearray()
                async for part in response.aiter_bytes():
                    if len(data) + len(part) > 8192:
                        raise ValueError
                    data.extend(part)
                if not pcm and data != b"OK":
                    raise ValueError
                return data.decode()
        except (httpx.HTTPError, sqlite3.Error, ValueError, OSError):
            self.failed = True
            raise OSError("STT unavailable") from None


def report():
    import os
    from pathlib import Path

    path = Path(os.getenv("DSI_STATE_DIR", ".")) / "voice-budget.sqlite"
    if not path.is_file():
        print("클라우드 사용 기록 없음")
        return
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            "SELECT day,seconds FROM usage WHERE day>? ORDER BY day DESC",
            (int(time.time()) // 86400 - 32,),
        ).fetchall()
    print(
        "최근 32일 예약 합계 %.2f시간 (실제 청구액은 Modal에서 확인)"
        % (sum(s for _, s in rows) / 3600)
    )
    for day, seconds in rows:
        print(time.strftime("%Y-%m-%d UTC", time.gmtime(day * 86400)), seconds, "초")


if __name__ == "__main__":
    report()
