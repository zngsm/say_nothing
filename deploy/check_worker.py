"""Offline ASGI checks. No GPU, credentials, audio files or deployment."""

import asyncio

from fastapi import Request
from modal_stt import app, handle


async def check():
    assert app.name == "zasmine-korean-stt"
    for length, status in [
        (0, 200),
        (6399, 400),
        (6400, 200),
        (6401, 400),
        (128000, 200),
        (128002, 413),
    ]:

        async def receive(size=length):
            return {"type": "http.request", "body": bytes(size)}

        req = Request(
            {
                "type": "http",
                "headers": [(b"content-type", b"application/octet-stream")],
            },
            receive,
        )
        result = await handle(req, lambda raw: "OK" if not raw else "")
        assert result.status_code == status
        if status == 200:
            assert result.headers["cache-control"] == "no-store"
    print("Modal app definition and six mock requests passed")


if __name__ == "__main__":
    asyncio.run(check())
