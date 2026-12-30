import asyncio
import secrets
import sqlite3

import httpx
import pytest

from backend.actor import Actor
from backend.cloud import Budget, Cloud, Remote
from backend.live import Live
from backend.test_game import play


def config():
    return {
        "STT_MODE": "MODAL",
        "MODAL_STT_URL": "https://test--korean.modal.run",
        "MODAL_PROXY_KEY": secrets.token_urlsafe(),
        "MODAL_PROXY_SECRET": secrets.token_urlsafe(),
        "MODAL_LIMITS_CONFIRMED": "true",
    }


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("MODAL_LIMITS_CONFIRMED", "false"),
        ("MODAL_PROXY_SECRET", ""),
        ("MODAL_MAX_HOURS", "26"),
        ("MODAL_STT_URL", "http://test.modal.run"),
        ("MODAL_STT_URL", "https://test.modal.run.invalid"),
        ("MODAL_STT_URL", "https://example.com@test.modal.run"),
        ("STT_MODE", "OFF"),
    ],
)
def test_fail_closed(tmp_path, key, value):
    settings = config()
    settings[key] = value
    assert Cloud(settings, tmp_path / "meter").problem()


def test_budget(tmp_path):
    path = tmp_path / "meter"
    now = 0
    meter = Budget(path, 1, lambda: now)
    meter.reserve()
    meter.reserve()
    assert meter.used == 150
    now = 15
    meter.reserve()
    assert meter.used == 165
    for _ in range(22):
        now += 61
        meter.reserve()
    with pytest.raises(OSError):
        Budget(path, 1, lambda: now).reserve()
    assert Budget(path, 1, lambda: now).used == 3465
    now += 32 * 86400
    assert Budget(path, 1, lambda: now).used == 0


def test_proxy(tmp_path):
    sent = []
    env = config()

    def respond(request):
        assert request.headers["Modal-Key"] == env["MODAL_PROXY_KEY"]
        assert request.headers["Modal-Secret"] == env["MODAL_PROXY_SECRET"]
        assert not request.url.query
        sent.append(len(request.content))
        return httpx.Response(200, text="OK" if not request.content else "테스트")

    budget = tmp_path / "meter"
    cloud = Cloud(env, budget, httpx.MockTransport(respond))

    async def check():
        actor = Actor(play())
        actor.cloud = cloud
        actor.cloud_consent = {"1"}
        with pytest.raises(PermissionError):
            await Live(actor).open()
        assert not sent
        worker = Remote(cloud)
        await worker.open()
        try:
            with pytest.raises(ValueError):
                await worker(bytes(6401))
            assert await worker(bytes(6400)) == "테스트"
            cloud.budget.denied = True
            with pytest.raises(OSError):
                await worker(bytes(6400))
        finally:
            await worker.close()

    asyncio.run(check())
    assert sent == [0, 6400]
    with sqlite3.connect(budget) as db:
        assert [i[1] for i in db.execute("PRAGMA table_info(usage)")] == [
            "day",
            "seconds",
        ]


def test_no_redirect_or_retry(tmp_path):
    sent = []

    def redirect(request):
        sent.append(request.url.host)
        return httpx.Response(307, headers={"location": "https://other.invalid"})

    async def run():
        worker = Remote(
            Cloud(config(), tmp_path / "meter", httpx.MockTransport(redirect))
        )
        with pytest.raises(OSError):
            await worker.open()
        await worker.close()

    asyncio.run(run())
    assert sent == ["test--korean.modal.run"]
