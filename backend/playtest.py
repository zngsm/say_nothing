"""Single-channel authenticated test. Both modes require unanimous opt-in."""

import asyncio
import random
import sqlite3
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
import httpx
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.actor import Actor
from backend.game import Game
from backend.habits import Habits
from backend.live import Live
from backend.oauth import create_app
from backend.recovery import reconcile


def build():
    env = {}
    for line in Path(".env").read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        if key.startswith(("DISCORD_", "PUBLIC_BASE_URL", "ENABLE_MOCK")):
            env[key] = value.strip().strip("'\"")
    import os

    return site(
        env,
        live_factory=Live,
        duo_test=os.getenv("DSI_DUO_TEST") == "1",
        habit_path="habits.sqlite",
    )


def site(
    env, transport=None, live_factory=None, *, duo_test=False, habit_path=":memory:"
):
    app = create_app(env, transport)
    current = app.state.current
    origin = env["PUBLIC_BASE_URL"]
    room = None
    profiles = {}
    avatars = {}
    present = set()
    limits = {}
    checked = {}
    lock = asyncio.Lock()
    consent = set()
    live = None
    failure = False
    closing = set()
    unresolved = set()
    warning = ""
    retry_at = 0
    habits = None

    def attach(actor, uid):
        if habits:
            actor.observe = habits.observe
            counts = habits.load(uid)
            if counts is not None:
                actor.game.habits[uid] = counts

    async def recover():
        nonlocal retry_at
        if live_factory is Live:
            result = await reconcile(env, transport)
            unresolved.clear()
            unresolved.update(result)
            retry_at = time.monotonic() + 30

    async def cleanup(old):
        try:
            await old.close()
        finally:
            if old.actor.game.settings.mode == "survival":
                await recover()
                if not unresolved:
                    old.actor.game.effects.clear()

    def disconnect():
        nonlocal live
        old, live = live, None
        if old:
            old.halt()
            task = asyncio.create_task(cleanup(old))
            closing.add(task)
            task.add_done_callback(closing.discard)

    def cancel_voice():
        disconnect()
        if room and room.game.phase == "PLAYING":
            room.game.command(room.game.host, "game.pause", {})
            room.sequence += 1
        elif (
            room
            and room.game.phase == "ROUND_SETTLING"
            and any(k == "mute" for k, _ in room.game.effects)
        ):
            # Never silently settle an unconfirmed elimination after losing Discord.
            room.game.command(room.game.host, "game.stop", {})
            room.sequence += 1

    def limit(uid):
        now = time.monotonic()
        q = limits.setdefault(uid, deque(maxlen=10))
        if len(q) == 10 and now - q[0] < 2:
            raise HTTPException(429)
        q.append(now)

    async def voice(uid):
        async with httpx.AsyncClient(
            transport=transport, trust_env=False, timeout=4
        ) as api:
            try:
                r = await api.get(
                    f"https://discord.com/api/v10/guilds/{env['DISCORD_GUILD_ID']}/voice-states/{uid}",
                    headers={"Authorization": "Bot " + env["DISCORD_BOT_TOKEN"]},
                )
                if r.status_code == 404:
                    return None
                r.raise_for_status()
                data = r.json()
                if data.get("channel_id") == env["DISCORD_VOICE_CHANNEL_ID"]:
                    return bool(data.get("mute", False))
            except (httpx.HTTPError, ValueError, AttributeError):
                raise HTTPException(503) from None
        return None

    def remove(uid):
        nonlocal room
        room.roster(uid, False)
        consent.discard(uid)
        profiles.pop(uid, None)
        avatars.pop(uid, None)
        room.game.names.pop(uid, None)
        room.game.habits.pop(uid, None)
        checked.pop(uid, None)
        present.discard(uid)
        if not room.game.players:
            room = None

    async def advance():
        nonlocal failure
        while True:
            await asyncio.sleep(0.1)
            if room:
                room.tick()
                if live and live.status != "connecting":
                    if room.game.phase in ("PAUSED", "FINISHED", "WAITING"):
                        disconnect()
                    else:
                        try:
                            live.sync()
                        except (OSError, RuntimeError, AttributeError):
                            failure = True
                            cancel_voice()
                if (
                    live_factory
                    and room.game.phase == "PLAYING"
                    and (not live or consent != set(profiles))
                ):
                    cancel_voice()
                if room.game.phase == "PLAYING" and present != set(profiles):
                    room.game.command(room.game.host, "game.pause", {})
                    room.sequence += 1

    async def monitor():
        while True:
            await asyncio.sleep(0.2)
            if unresolved and not live and not closing and time.monotonic() > retry_at:
                await recover()
                if room and not unresolved:
                    room.game.effects.clear()
            if room is None:
                continue
            for uid in list(profiles):
                if time.monotonic() - checked.get(uid, 0) < 12:
                    continue
                async with lock:
                    if uid not in profiles:
                        continue
                    try:
                        state = await voice(uid)
                    except HTTPException:
                        state = None
                    if uid not in profiles:
                        continue
                    checked[uid] = time.monotonic()
                    if state is not None:
                        present.add(uid)
                    else:
                        present.discard(uid)
                        consent.discard(uid)
                        if room.game.phase == "WAITING":
                            remove(uid)
                        elif room.game.phase == "PLAYING":
                            cancel_voice()

    @asynccontextmanager
    async def lifespan(_):
        nonlocal habits
        await recover()
        if live_factory:
            habits = Habits(habit_path, env["DISCORD_GUILD_ID"])
        tasks = [asyncio.create_task(f()) for f in (monitor, advance)]
        try:
            yield
        finally:
            disconnect()
            await asyncio.gather(*closing, return_exceptions=True)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if habits:
                habits.db.close()

    app.router.lifespan_context = lifespan

    def authorize(req):
        who = current(req)
        if (
            req.headers.get("origin") != origin
            or req.headers.get("x-csrf-token") != who["csrf_token"]
        ):
            raise HTTPException(403)
        limit(who["id"])
        return who

    @app.post("/api/playtest/join")
    async def join(request: Request):
        nonlocal room
        who = authorize(request)
        uid = who["id"]
        async with lock:
            if await voice(uid) is None:
                raise HTTPException(403)
            current(request)
            if not room:
                room = Actor(
                    Game(
                        [uid],
                        time.monotonic,
                        random.SystemRandom(),
                        lobby=True,
                        duo_test=duo_test,
                    )
                )
            elif uid not in profiles:
                try:
                    room.roster(uid, True)
                except ValueError:
                    raise HTTPException(409) from None
            if uid not in profiles:
                attach(room, uid)
            profiles[uid] = who["display_name"]
            avatars[uid] = who["avatar_url"]
            if room.game.phase == "WAITING":
                room.game.names = profiles.copy()
            present.add(uid)
            checked[uid] = time.monotonic()
            return {"room": room.id}

    @app.post("/api/playtest/leave")
    async def leave(request: Request):
        uid = authorize(request)["id"]
        async with lock:
            if uid not in profiles or room.game.phase != "WAITING":
                raise HTTPException(409)
            remove(uid)
        return {"ok": True}

    @app.post("/api/playtest/{rid}/new/{game_id}")
    async def fresh(rid: str, game_id: str, request: Request):
        nonlocal room
        who = authorize(request)
        uid = who["id"]
        async with lock:
            if not room or room.id != rid or room.game.id != game_id:
                raise HTTPException(409)
            if uid != room.game.host:
                raise HTTPException(403)
            if (
                room.game.phase != "FINISHED"
                or room.game.effects
                or closing
                or unresolved
            ):
                raise HTTPException(409)
            if await voice(uid) is None:
                raise HTTPException(403)
            current(request)
            if (
                room.game.id != game_id
                or room.game.phase != "FINISHED"
                or room.game.effects
            ):
                raise HTTPException(409)
            room = Actor(
                Game(
                    [uid],
                    time.monotonic,
                    random.SystemRandom(),
                    lobby=True,
                    duo_test=duo_test,
                )
            )
            consent.clear()
            profiles.clear()
            avatars.clear()
            attach(room, uid)
            profiles[uid] = who["display_name"]
            avatars[uid] = who["avatar_url"]
            room.game.names = profiles.copy()
            present.clear()
            present.add(uid)
            checked.clear()
            checked[uid] = time.monotonic()
            return {"room": room.id}

    @app.websocket("/ws/rooms/{rid}")
    async def connect(ws: WebSocket, rid: str):
        nonlocal live, failure
        actor = room
        try:
            uid = current(ws)["id"]
        except HTTPException:
            await ws.close()
            return

        def allowed():
            try:
                return (
                    actor is not None
                    and room is actor
                    and actor.id == rid
                    and uid in present
                    and current(ws)["id"] == uid
                    and ws.headers.get("origin") == origin
                )
            except HTTPException:
                return False

        if not allowed():
            await ws.close()
            return
        await ws.accept()

        async def push():
            while allowed():
                snap = actor.snapshot(uid)
                if habits:
                    snap["me"]["personalized"] = uid in actor.game.habits
                snap["cleanup"] = (
                    "manual" if unresolved else "restoring" if closing else "clear"
                )
                snap["warning"] = warning or (
                    "효과음 재생 실패" if getattr(live, "sound_warning", False) else ""
                )
                snap["voice"] = (
                    "disabled"
                    if not live_factory
                    else live.status
                    if live
                    else "failed"
                    if failure
                    else "idle"
                )
                for p in snap["players"]:
                    p.update(
                        mute_status="manual"
                        if p["id"] in unresolved
                        else "applied"
                        if live and p["id"] in getattr(live, "muted", set())
                        else "pending"
                        if any(u == p["id"] for _, u in actor.game.effects)
                        else "none",
                        name=profiles[p["id"]],
                        avatar_url=avatars[p["id"]],
                        connected=p["id"] in present,
                        consent_local=p["id"] in consent,
                    )
                await asyncio.wait_for(ws.send_json(snap), 2)
                await asyncio.sleep(0.5)

        async def pull():
            nonlocal live, failure, warning
            async for cmd in ws.iter_json():
                if not allowed():
                    return
                try:
                    kind = cmd["type"]
                    key = (uid, cmd["game_id"], cmd["command_id"])
                    if key in actor.acks:
                        await ws.send_json(actor.acks[key])
                        continue
                    if kind == "habit.preference":
                        limit(uid)
                        enabled = cmd["payload"]["enabled"]
                        g = actor.game
                        if (
                            not habits
                            or type(enabled) is not bool
                            or cmd["game_id"] != g.id
                            or cmd["round_id"] != g.round_id
                            or not isinstance(key[2], str)
                            or not 1 <= len(key[2]) <= 64
                            or (enabled and g.phase != "WAITING")
                        ):
                            raise ValueError
                        counts = habits.preference(uid, enabled)
                        if counts is None:
                            g.habits.pop(uid, None)
                        else:
                            g.habits[uid] = counts
                        actor.sequence += 1
                        actor.acks[key] = {
                            "type": "command.ack",
                            "command_id": key[2],
                            "ok": True,
                            "sequence": actor.sequence,
                        }
                        continue
                    if kind == "voice.consent":
                        flag = cmd["payload"]["consent_local"]
                        ready = cmd["payload"].get("ready", False)
                        g = actor.game
                        if (
                            type(flag) != bool
                            or type(ready) != bool
                            or (ready and (not flag or g.phase != "WAITING"))
                            or not live_factory
                            or cmd["game_id"] != g.id
                            or (
                                flag
                                and g.settings.mode == "survival"
                                and cmd["payload"].get("consent_mute") is not True
                            )
                            or (
                                flag
                                and g.settings.mode == "score"
                                and cmd["payload"].get("consent_mute") is True
                            )
                        ):
                            raise ValueError
                        if flag:
                            limit(uid)
                            if g.phase not in ("WAITING", "PAUSED"):
                                raise ValueError
                            consent.add(uid)
                            if ready:
                                g.ready.add(uid)
                        else:
                            consent.discard(uid)
                            g.ready.discard(uid)
                            cancel_voice()
                        actor.sequence += 1
                        actor.acks[key] = {
                            "type": "command.ack",
                            "command_id": key[2],
                            "ok": True,
                            "sequence": actor.sequence,
                        }
                        continue
                    limit(uid)
                    if kind == "game.rematch" and (closing or unresolved):
                        raise ValueError
                    if kind == "game.settings" and actor.game.phase != "WAITING":
                        raise ValueError
                    if live and live.status == "connecting" and kind != "game.stop":
                        raise ValueError
                    if kind in ("word.suggest", "question.suggest"):
                        msg = {
                            "type": kind,
                            "value": actor.game.suggest(
                                uid,
                                kind == "question.suggest",
                                cmd.get("payload", {}).get("question"),
                            ),
                        }
                    else:
                        if kind in ("game.start", "game.resume"):
                            if uid != actor.game.host:
                                raise ValueError
                            async with lock:
                                ids = list(actor.game.players)
                                if kind == "game.start" and (
                                    len(ids) < actor.game.min_players
                                    or actor.game.ready != set(ids)
                                ):
                                    raise ValueError
                                if (
                                    kind == "game.resume"
                                    and actor.game.phase != "PAUSED"
                                ):
                                    raise ValueError
                                states = await asyncio.gather(*(voice(i) for i in ids))
                                if (
                                    kind == "game.start"
                                    and actor.game.settings.mode == "survival"
                                    and any(states)
                                ):
                                    warning = "이미 서버 음소거된 참가자가 있어요. 기존 음소거는 관리자가 확인해야 합니다."
                                if (
                                    not allowed()
                                    or None in states
                                    or (
                                        kind == "game.start"
                                        and actor.game.settings.mode == "survival"
                                        and any(states)
                                    )
                                ):
                                    raise ValueError
                                present.update(ids)
                                g = actor.game
                                if live_factory:
                                    if (
                                        set(ids) != consent
                                        or live
                                        or closing
                                        or unresolved
                                        or cmd.get("game_id") != g.id
                                        or cmd.get("round_id") != g.round_id
                                        or not isinstance(cmd.get("command_id"), str)
                                        or not 1 <= len(cmd["command_id"]) <= 64
                                        or (uid, g.id, cmd["command_id"]) in actor.acks
                                        or (
                                            kind == "game.start"
                                            and g.phase != "WAITING"
                                        )
                                    ):
                                        raise ValueError
                                    failure = False
                                    warning = ""
                                    bridge = live_factory(actor)
                                    live = bridge
                                    committed = False
                                    try:
                                        await asyncio.wait_for(bridge.open(), 35)
                                        if (
                                            not allowed()
                                            or live is not bridge
                                            or consent != set(ids)
                                        ):
                                            raise ValueError
                                        msg = actor.send(uid, cmd)
                                        if (
                                            kind == "game.resume"
                                            and g.settings.mode == "survival"
                                        ):
                                            g.effects.extend(("mute", u) for u in g.out)
                                        committed = True
                                    except PermissionError:
                                        warning = "참가자의 음성 채널과 기존 음소거, 소유자 외 참가자의 역할 순서, 봇의 멤버 음소거 권한을 확인하세요."
                                        failure = True
                                        raise ValueError from None
                                    except (EOFError, OSError, RuntimeError):
                                        failure = True
                                        raise ValueError from None
                                    finally:
                                        if not committed:
                                            if live is bridge:
                                                live = None
                                            await bridge.close()
                                else:
                                    msg = actor.send(uid, cmd)
                        else:
                            previous_mode = actor.game.settings.mode
                            msg = actor.send(uid, cmd)
                            if kind in ("game.stop", "game.pause", "game.rematch"):
                                disconnect()
                                if (
                                    not closing
                                    and not unresolved
                                    and not live
                                    and kind == "game.stop"
                                ):
                                    actor.game.effects.clear()
                            if previous_mode != actor.game.settings.mode:
                                consent.clear()
                                actor.game.ready.clear()
                            if kind in ("game.stop", "game.rematch", "game.settings"):
                                warning = ""
                                failure = False
                            if kind == "game.rematch":
                                for absent in set(profiles) - present:
                                    remove(absent)
                except (
                    TypeError,
                    ValueError,
                    KeyError,
                    AttributeError,
                    HTTPException,
                    sqlite3.Error,
                ):
                    msg = {
                        "type": "command.ack",
                        "ok": False,
                        "error": {
                            "code": "INVALID_INPUT",
                            "message": "입력, 준비 상태와 음성 채널 연결을 확인하세요.",
                        },
                    }
                await ws.send_json(msg)

        tasks = [asyncio.create_task(f()) for f in (push, pull)]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            # The client can cancel its connection during the voice handshake.
            with anyio.CancelScope(shield=True):
                for t in tasks:
                    t.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                try:
                    await ws.close(code=4001 if actor is not room else 1000)
                except (RuntimeError, WebSocketDisconnect):
                    pass

    @app.get("/")
    async def index():
        html = Path("frontend/dist/index.html").read_text(encoding="utf8")
        if duo_test:
            html = html.replace("<head>", '<head><meta name="duo-test" content="1">', 1)
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    app.mount("/assets", StaticFiles(directory="frontend/dist/assets", check_dir=False))
    return app
