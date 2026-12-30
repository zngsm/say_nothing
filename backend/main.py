"""Loopback-only demo. Never mount this app behind Funnel."""

import asyncio
import os
import random
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.actor import Actor
from backend.game import Game
from backend.solo import Solo

origin = "http://127.0.0.1:8765"


def enabled():
    return os.getenv("APP_ENV") == "development" and os.getenv("ENABLE_MOCK") == "true"


@asynccontextmanager
async def lifespan(app):
    if not enabled():
        raise RuntimeError("Local demo disabled")

    async def run_clock():
        while True:
            actor.tick()
            await asyncio.sleep(0.1)

    timer = asyncio.create_task(run_clock())
    try:
        yield
    finally:
        timer.cancel()
        await asyncio.gather(timer, return_exceptions=True)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
actor = Actor(Game(["1", "2", "3"], time.monotonic, random.SystemRandom()))
sessions = {}


def valid(req):
    return (
        enabled()
        and req.headers.get("origin") == origin
        and req.client.host == "127.0.0.1"
        and "x-forwarded-for" not in req.headers
    )


@app.post("/demo/session/{seat}")
async def session(seat: str, request: Request):
    if not valid(request) or seat not in actor.game.players:
        raise HTTPException(403)
    token = secrets.token_urlsafe()
    sessions[seat] = token
    res = JSONResponse({"room": actor.id})
    res.set_cookie("demo", token, httponly=True, samesite="strict", max_age=3600)
    return res


@app.websocket("/ws/rooms/{room}")
async def socket(ws: WebSocket, room: str):
    token = ws.cookies.get("demo")
    user = next((u for u, t in sessions.items() if t == token), None)
    if not valid(ws) or room != actor.id or not user:
        await ws.close()
        return
    await ws.accept()

    async def writer():
        while sessions.get(user) == token:
            actor.tick()
            await asyncio.wait_for(ws.send_json(actor.snapshot(user)), 2)
            await asyncio.sleep(0.25)
        await ws.close()

    async def reader():
        async for cmd in ws.iter_json():
            if sessions.get(user) != token:
                return
            try:
                if cmd["type"] in ("demo.word", "demo.question"):
                    msg = {
                        "type": cmd["type"],
                        "value": actor.game.suggest(
                            user,
                            cmd["type"] == "demo.question",
                            cmd.get("payload", {}).get("question"),
                        ),
                    }
                else:
                    msg = actor.send(user, cmd)
            except (TypeError, ValueError, KeyError, AttributeError):
                msg = {
                    "type": "command.ack",
                    "ok": False,
                    "error": {
                        "code": "INVALID_INPUT",
                        "message": "입력과 게임 단계를 확인하세요.",
                    },
                }
            await ws.send_json(msg)

    tasks = [asyncio.create_task(f()) for f in (reader, writer)]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@app.websocket("/demo/solo/{kind}/{count}")
async def solo_session(ws: WebSocket, kind: str, count: int):
    if not valid(ws):
        await ws.close()
        return
    try:
        room = Solo(kind, count, time.monotonic, random.SystemRandom())
    except ValueError:
        await ws.close()
        return
    await ws.accept()
    try:
        while True:
            await ws.send_json(room.snapshot())
            try:
                cmd = await asyncio.wait_for(ws.receive_json(), 0.25)
                await ws.send_json(room.send(cmd))
            except TimeoutError:
                continue
            except (TypeError, ValueError, KeyError, AttributeError):
                await ws.send_json(
                    {"error": {"message": "입력과 게임 단계를 확인하세요."}}
                )
    except WebSocketDisconnect:
        return


app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
