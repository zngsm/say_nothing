"""Authenticated channel rooms sharing one voice slot."""

import asyncio
import random
import sqlite3
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import anyio
import httpx
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend import membership
from backend.actor import Actor
from backend.cloud import Cloud
from backend.directory import Directory
from backend.game import Game
from backend.habits import Habits
from backend.live import Live
from backend.oauth import create_app
from backend.party import TITLES
from backend.recovery import reconcile

GRACE_SECONDS = 60
MAX_ROOMS = 10


def build():
    env = {}
    for line in Path(".env").read_text(encoding="utf-8-sig").splitlines() if Path(".env").exists() else ():
        key, _, value = line.partition("=")
        if key.startswith(
            ("DISCORD_", "PUBLIC_BASE_URL", "ENABLE_MOCK", "STT_MODE", "MODAL_")
        ):
            env[key] = value.strip().strip("'\"")
    import os
    env.update(os.environ)
    state = Path(os.getenv("DSI_STATE_DIR", "."))
    env["LEDGER"] = str(state / "mute.sqlite")
    if os.getenv("DSI_CLOUD_HOST") == "1" and env.get("STT_MODE") != "MODAL":
        env["STT_MODE"] = "OFF"
    return site(
        env,
        live_factory=Live,
        duo_test=os.getenv("DSI_DUO_TEST") == "1",
        habit_path=state / "habits.sqlite",
        budget_path=state / "voice-budget.sqlite",
        directory=Directory() if os.getenv("DSI_AUTO_CHANNEL") == "1" else None,
    )


def site(
    env,
    transport=None,
    live_factory=None,
    *,
    duo_test=False,
    habit_path=":memory:",
    directory=None,
    budget_path="voice-budget.sqlite",
):
    app = create_app(env, transport, directory=directory)
    cloud = None if env.get("STT_MODE", "LOCAL") == "LOCAL" else Cloud(env, budget_path)
    current = app.state.current
    rooms = {}
    gate = set()
    registry = asyncio.Lock()

    async def route(request, create=False):
        identity = current(request)
        location = identity["_location"]
        if request.headers.get("origin") != env["PUBLIC_BASE_URL"]:
            raise HTTPException(403)
        if create and request.headers.get("x-csrf-token") != identity["csrf_token"]:
            raise HTTPException(403)
        return await resolve(location, create)

    async def resolve(location, create):
        async with registry:
            if location not in rooms:
                if not create:
                    raise HTTPException(409, "room_missing")
                guild, channel = location
                if len(rooms) >= MAX_ROOMS:
                    for key, other in list(rooms.items()):
                        if other.vacant() and other.idle():
                            del rooms[key]
                            await other.context.__aexit__(None, None, None)
                            break
                    else:
                        raise HTTPException(409, "room_limit")
                params = dict(
                    env, DISCORD_GUILD_ID=guild, DISCORD_VOICE_CHANNEL_ID=channel
                )
                scope = channel_room(
                    params,
                    transport,
                    live_factory,
                    duo_test,
                    habit_path,
                    current,
                    gate,
                    directory,
                    cloud,
                )
                await scope.context.__aenter__()
                rooms[location] = scope
            scope = rooms[location]
            scope.touched = time.monotonic()
            return scope

    async def slash(name, uid, guild, channel):
        location = (guild, channel)
        if name not in ("게임", "금칙어", "상태", "종료") or not directory:
            raise ValueError
        if await directory.lookup(uid) != location:
            return "이 서버의 일반 음성 채널 한 곳에 접속해 주세요.", False
        busy = (
            "다른 게임이 음성 기능을 사용 중이에요." if gate else "음성 기능 사용 가능"
        )
        if cloud and cloud.problem():
            busy = cloud.problem()
        if location not in rooms and name not in ("게임", "금칙어"):
            return "이 채널에 게임이 없어요. " + busy, False
        try:
            scope = await resolve(location, name in ("게임", "금칙어"))
        except HTTPException:
            return "현재 게임방이 모두 사용 중이에요. 잠시 후 다시 시도하세요.", False
        return await scope.command(name, uid, busy)

    app.state.slash = slash

    async def expire():
        while True:
            await asyncio.sleep(30)
            async with registry:
                for key, scope in list(rooms.items()):
                    if time.monotonic() - scope.touched > 300 and scope.idle():
                        del rooms[key]
                        await scope.context.__aexit__(None, None, None)

    @asynccontextmanager
    async def lifespan(_):
        if live_factory is Live:
            await reconcile(
                env,
                transport,
                path=env.get("LEDGER", "mute.sqlite"),
                all_guilds=bool(directory),
            )
        if isinstance(directory, Directory):
            await directory.start(slash)
        task = asyncio.create_task(expire())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            for scope in rooms.values():
                await scope.context.__aexit__(None, None, None)
            if directory:
                await directory.close()

    app.router.lifespan_context = lifespan

    @app.post("/api/playtest/join")
    async def join(request: Request):
        resume = request.query_params.get("resume") == "1"
        if (
            resume
            and request.headers.get("x-csrf-token") != current(request)["csrf_token"]
        ):
            raise HTTPException(403)
        return await (await route(request, not resume)).join(request, resume)

    @app.post("/api/playtest/leave")
    async def leave(request: Request):
        return await (await route(request)).leave(request)

    @app.post("/api/playtest/{rid}/new/{game_id}")
    async def fresh(rid: str, game_id: str, request: Request):
        return await (await route(request)).fresh(rid, game_id, request)

    @app.websocket("/ws/rooms/{rid}")
    async def connect(ws: WebSocket, rid: str):
        try:
            scope = await route(ws)
        except HTTPException:
            await ws.close()
            return
        await scope.connect(ws, rid)

    @app.get("/")
    async def index():
        html = Path("frontend/dist/index.html").read_text(encoding="utf8")
        if duo_test:
            html = html.replace("<head>", '<head><meta name="duo-test" content="1">', 1)
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    app.mount("/assets", StaticFiles(directory="frontend/dist/assets", check_dir=False))
    return app


def channel_room(
    env,
    transport,
    live_factory,
    duo_test,
    habit_path,
    current,
    gate,
    directory,
    cloud=None,
):
    location = env["DISCORD_GUILD_ID"], env["DISCORD_VOICE_CHANNEL_ID"]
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
        actor.location = location
        actor.cloud = cloud
        # In cloud rooms the roster is admitted only with both explicit permissions.
        actor.cloud_consent = consent if cloud else set()
        if habits:
            actor.observe = habits.observe
            counts = habits.load(uid)
            if counts is not None:
                actor.game.habits[uid] = counts

    async def recover():
        nonlocal retry_at
        if live_factory is Live:
            result = await reconcile(
                env,
                transport,
                path=env.get("LEDGER", "mute.sqlite"),
                channel=location[1],
            )
            unresolved.clear()
            unresolved.update(result)
            retry_at = time.monotonic() + 30

    async def cleanup(old, survival):
        try:
            await old.close()
        finally:
            try:
                if survival:
                    await recover()
                    if not unresolved:
                        old.actor.game.effects.clear()
            finally:
                gate.discard(old)

    def disconnect():
        nonlocal live
        old, live = live, None
        if old:
            old.halt()
            task = asyncio.create_task(
                cleanup(old, old.actor.game.settings.mode == "survival")
            )
            closing.add(task)
            task.add_done_callback(closing.discard)

    def cancel_voice():
        disconnect()
        if room and room.game.reading and room.game.phase == "PARTY":
            room.game.command(room.game.host, "game.stop", {})
            room.sequence += 1
        elif room and room.game.phase == "PLAYING":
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

    queue = {}
    seen = {}
    away = {}
    blocked = set()
    rebuilding = False
    unfreeze = False

    def rebind():
        nonlocal rebuilding, unfreeze
        g = room.game
        if not live and not rebuilding:
            return
        disconnect()
        rebuilding = g.phase not in ("WAITING", "FINISHED")
        if not rebuilding:
            unfreeze = False
        elif g.phase == "PLAYING":
            g.command(g.host, "game.pause", {})
            unfreeze = True
        elif (
            g.phase in ("ROUND_PREPARING", "COUNTDOWN", "ROUND_RESULT")
            and g.hold is None
        ):
            g.hold = g.now()
        elif g.reading and g.party.stage == "read":
            g.party.stage = "retry"
            g.enter("PARTY", None)

    async def reopen():
        nonlocal live, rebuilding, unfreeze, failure, warning
        g = room.game
        if g.phase in ("WAITING", "FINISHED"):
            rebuilding = unfreeze = False
            return
        if (
            closing
            or unresolved
            or gate
            or set(profiles) != present
            or consent != present
        ):
            return
        ids = list(g.players)
        bridge = None
        try:
            states = await asyncio.gather(*(voice(i) for i in ids))
            if None in states:
                for i, state in zip(ids, states, strict=True):
                    if state is None:
                        present.discard(i)
                        away.setdefault(i, time.monotonic())
                return
            if (
                gate
                or not rebuilding
                or consent != set(ids)
                or g.phase in ("WAITING", "FINISHED")
            ):
                return
            if cloud and cloud.problem():
                raise OSError
            bridge = live_factory(room)
            gate.add(bridge)
            live = bridge
            await asyncio.wait_for(bridge.open(), 105 if cloud else 35)
            if (
                live is not bridge
                or consent != set(ids)
                or g.phase in ("WAITING", "FINISHED")
            ):
                raise ValueError
            if unfreeze:
                g.command(g.host, "game.resume", {})
                if g.settings.mode == "survival" and len(g.players) - len(g.out) <= 1:
                    g.settle()
            if g.settings.mode == "survival":
                g.effects.extend(
                    ("mute", u)
                    for u in g.out
                    if g.phase in ("PLAYING", "ROUND_SETTLING")
                )
            warning = ""
            failure = False
        except (ValueError, HTTPException, OSError, RuntimeError, EOFError):
            failure = True
            warning = (
                "참가자 변경 후 음성 재연결에 실패했어요. 채널과 권한을 확인하세요."
            )
            cancel_voice()
        finally:
            if bridge or failure:
                if g.hold is not None:
                    g.offset = g.clock() - g.hold
                    g.hold = None
                rebuilding = unfreeze = False
                room.sequence += 1

    def remove(uid):
        nonlocal room, rebuilding, unfreeze, warning
        g = room.game
        before = g.id
        online = {i for i in present if time.monotonic() - seen.get(i, 0) < 2}
        invalid = g.phase == "PARTY" and g.party.kind == "liar" and g.party.liar == uid
        membership.depart(g, uid, profiles[uid], online or present)
        room.sequence += 1
        consent.discard(uid)
        profiles.pop(uid, None)
        avatars.pop(uid, None)
        g.names.pop(uid, None)
        g.habits.pop(uid, None)
        checked.pop(uid, None)
        seen.pop(uid, None)
        away.pop(uid, None)
        present.discard(uid)
        if not g.players:
            disconnect()
            rebuilding = unfreeze = False
            queue.clear()
            blocked.clear()
            room = None
            return
        if before != g.id:
            blocked.clear()
            warning = (
                "라이어가 나가 이번 판은 무효예요."
                if invalid
                else "최소 인원 미달로 대기실로 돌아왔어요."
            )
            consent.clear()
        rebind()

    async def promote():
        g = room.game
        for uid, entry in list(queue.items()):
            if time.monotonic() - entry["seen"] >= GRACE_SECONDS:
                del queue[uid]
                continue
            if (
                len(profiles) >= 10
                or not membership.eligible(g, entry)
                or time.monotonic() - entry["seen"] > 8
            ):
                continue
            if time.monotonic() < entry.get("retry", 0):
                continue
            entry["retry"] = time.monotonic() + 3
            try:
                state = await voice(uid)
            except HTTPException:
                continue
            if (
                state is None
                or not membership.eligible(g, entry)
                or (
                    state
                    and not g.party
                    and g.settings.mode == "survival"
                    and g.phase != "WAITING"
                )
            ):
                continue
            g.names[uid] = entry["name"]
            if not membership.add(g, uid):
                g.names.pop(uid, None)
                continue
            profiles[uid] = entry["name"]
            avatars[uid] = entry["avatar"]
            present.add(uid)
            checked[uid] = entry["seen"]
            seen[uid] = time.monotonic()
            attach(room, uid)
            if g.phase != "WAITING" and (not g.party or g.reading):
                consent.add(uid)
            del queue[uid]
            room.sequence += 1
            rebind()

    async def advance():
        nonlocal failure, warning
        next_retry = 0
        while True:
            await asyncio.sleep(0.1)
            if room and not lock.locked():
                for uid in list(profiles):
                    if (
                        time.monotonic() - min(seen[uid], away.get(uid, seen[uid]))
                        >= GRACE_SECONDS
                    ):
                        remove(uid)
                if not room:
                    continue
                if not rebuilding:
                    room.tick()
                if queue:
                    async with lock:
                        await promote()
                if rebuilding:
                    async with lock:
                        await reopen()
                    continue
                if live and live.status != "connecting":
                    if room.game.phase in ("PAUSED", "FINISHED", "WAITING"):
                        disconnect()
                    else:
                        try:
                            live.sync()
                        except (OSError, RuntimeError, AttributeError):
                            # The gateway may close the roster-bound receiver before
                            # the directory records a departure. Recheck everyone.
                            if cloud and (
                                cloud.problem()
                                or getattr(
                                    getattr(live, "worker", None), "failed", False
                                )
                            ):
                                warning = (
                                    cloud.problem()
                                    or "클라우드 음성 연결이 중단됐어요."
                                )
                                failure = True
                                cancel_voice()
                                continue
                            if time.monotonic() >= next_retry:
                                next_retry = time.monotonic() + 30
                                rebind()
                                continue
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
                if time.monotonic() - checked.get(uid, 0) < (2 if directory else 12):
                    continue
                async with lock:
                    if uid not in profiles:
                        continue
                    try:
                        if directory:
                            try:
                                state = (
                                    False
                                    if await directory.lookup(uid) == location
                                    else None
                                )
                            except HTTPException as exc:
                                # A gateway restart alone does not establish a voice departure.
                                if exc.status_code != 503:
                                    raise
                                state = await voice(uid)
                        else:
                            state = await voice(uid)
                    except HTTPException:
                        state = None
                    if uid not in profiles:
                        continue
                    checked[uid] = time.monotonic()
                    if state is not None:
                        present.add(uid)
                        away.pop(uid, None)
                    else:
                        present.discard(uid)
                        away.setdefault(uid, time.monotonic())
                        if live:
                            rebind()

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

    def authorize(req):
        who = current(req)
        if (
            req.headers.get("origin") != origin
            or req.headers.get("x-csrf-token") != who["csrf_token"]
        ):
            raise HTTPException(403)
        limit(who["id"])
        return who

    async def join(request: Request, resume=False):
        nonlocal room
        who = authorize(request)
        uid = who["id"]
        selected = request.query_params.get("game", "say")
        if selected not in TITLES:
            raise HTTPException(400)
        async with lock:
            if room and (room.game.id, uid) in blocked:
                raise HTTPException(409, "removed")
            if resume and (not room or (uid not in profiles and uid not in queue)):
                raise HTTPException(409, "seat_missing")
            if await voice(uid) is None:
                raise HTTPException(403, "wrong_channel")
            current(request)
            ticket = request.query_params.get("queue")
            if ticket and (not room or ticket != room.game.id):
                raise HTTPException(409, "seat_missing")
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
                if selected != "say":
                    room.game.command(uid, "game.select", {"kind": selected})
            elif uid not in profiles:
                g = room.game
                if g.phase != "WAITING" or uid in queue:
                    kind = g.party.kind if g.party else "say"
                    active = g.phase not in ("FINISHED", "WAITING")
                    needs = active and (g.reading or not g.party)
                    if ticket and uid not in queue:
                        if len(queue) + len(profiles) >= 10:
                            raise HTTPException(409, "room_full")
                        if needs and (
                            request.query_params.get("consent") != g.settings.mode
                            or (cloud and request.query_params.get("cloud") != "1")
                        ):
                            raise HTTPException(403, "consent_required")
                        queue[uid] = {
                            "game": g.id,
                            "at": membership.boundary(g),
                            "name": who["display_name"],
                            "avatar": who["avatar_url"],
                            "approved": False,
                        }
                        room.sequence += 1
                    if uid in queue:
                        queue[uid]["seen"] = time.monotonic()
                    offer = {
                        "game": g.id,
                        "title": TITLES[kind],
                        **({"cloud": True} if cloud else {}),
                        "kind": kind,
                        "mode": g.settings.mode,
                        "active": active,
                        "count": len(profiles),
                        "queued": uid in queue,
                        "full": len(profiles) + len(queue) >= 10,
                        "number": g.party.turn if g.reading else membership.boundary(g),
                        "total": g.party.public.get("total")
                        if g.party and not g.reading
                        else g.settings.total_rounds
                        if not g.party and g.settings.mode != "bet"
                        else None,
                    }
                    return JSONResponse(
                        {
                            "detail": "game_started" if active else "room_finished",
                            "offer": offer,
                        },
                        409,
                    )
                if len(room.game.players) + len(queue) >= 10:
                    raise HTTPException(409, "room_full")
                room.roster(uid, True)
            if uid not in profiles or uid not in present:
                room.game.habits.pop(uid, None)
                attach(room, uid)
            profiles[uid] = who["display_name"]
            avatars[uid] = who["avatar_url"]
            if room.game.phase == "WAITING":
                room.game.names = profiles.copy()
            present.add(uid)
            checked[uid] = time.monotonic()
            seen.setdefault(uid, time.monotonic())
            away.pop(uid, None)
            return {"room": room.id}

    async def leave(request: Request):
        uid = authorize(request)["id"]
        async with lock:
            if uid in queue:
                del queue[uid]
                return {"ok": True}
            if uid not in profiles:
                raise HTTPException(409)
            remove(uid)
        return {"ok": True}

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
            seen.clear()
            seen[uid] = time.monotonic()
            blocked.clear()
            away.clear()
            queue.clear()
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
            seen.setdefault(uid, time.monotonic())
            away.pop(uid, None)
            return {"room": room.id}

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
        seen[uid] = time.monotonic()

        async def push():
            while allowed():
                scope.touched = time.monotonic()
                seen[uid] = time.monotonic()
                snap = actor.snapshot(uid)
                snap["queue"] = [
                    {"id": i, "name": e["name"], "approved": e["approved"]}
                    for i, e in queue.items()
                ]
                snap["rebuilding"] = rebuilding
                snap["cloud"] = bool(cloud)
                snap["voice_block"] = cloud.problem() if cloud else ""
                snap["voice_busy"] = bool(gate and not live and not closing)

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
                        connected=p["id"] in present
                        and time.monotonic() - seen[p["id"]] < 2,
                        grace=max(
                            0,
                            round(
                                GRACE_SECONDS
                                - time.monotonic()
                                + min(seen[p["id"]], away.get(p["id"], seen[p["id"]]))
                            ),
                        ),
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
                    if kind in ("roster.kick", "roster.approve"):
                        limit(uid)
                        async with lock:
                            g = actor.game
                            target = cmd["payload"]["player_id"]
                            if (
                                not allowed()
                                or uid != g.host
                                or target == uid
                                or cmd["game_id"] != g.id
                                or cmd["round_id"] != g.round_id
                                or not isinstance(key[2], str)
                                or not 1 <= len(key[2]) <= 64
                            ):
                                raise ValueError
                            if kind == "roster.approve":
                                if (
                                    target not in queue
                                    or await voice(target) is None
                                    or not allowed()
                                ):
                                    raise ValueError
                                queue[target]["approved"] = True
                                await promote()
                            else:
                                if target in queue:
                                    del queue[target]
                                elif target in profiles:
                                    remove(target)
                                else:
                                    raise ValueError
                                blocked.add((g.id, target))
                            actor.sequence += 1
                            actor.acks[key] = {
                                "type": "command.ack",
                                "command_id": key[2],
                                "ok": True,
                                "sequence": actor.sequence,
                            }
                        await ws.send_json(actor.acks[key])
                        continue
                    if rebuilding and kind not in (
                        "game.stop",
                        "game.transfer_host",
                        "voice.consent",
                    ):
                        raise ValueError
                    if actor.game.reading and kind not in (
                        "game.select",
                        "game.transfer_host",
                        "game.stop",
                        "game.rematch",
                        "voice.consent",
                        "party.draw",
                        "party.place",
                        "game.start",
                    ):
                        raise ValueError
                    if (
                        actor.game.party
                        and not actor.game.reading
                        and kind
                        not in (
                            "game.select",
                            "game.transfer_host",
                            "game.stop",
                            "game.rematch",
                            "party.start",
                            "party.vote",
                            "party.next",
                            "party.answer",
                        )
                    ):
                        raise ValueError
                    if kind in ("game.select", "party.start"):
                        limit(uid)
                        async with lock:
                            if (
                                not allowed()
                                or uid != actor.game.host
                                or live
                                or closing
                                or unresolved
                                or (kind == "party.start" and present != set(profiles))
                            ):
                                raise ValueError
                            msg = actor.send(uid, cmd)
                            consent.clear()
                            if kind == "game.select":
                                blocked.clear()
                                await promote()
                            warning, failure = "", False
                        await ws.send_json(msg)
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
                            or (
                                flag
                                and cloud
                                and cmd["payload"].get("consent_cloud") is not True
                            )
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
                                and g.settings.mode != "survival"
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
                        if kind == "game.transfer_host":
                            target = cmd["payload"]["player_id"]
                            async with lock:
                                if (
                                    uid != actor.game.host
                                    or target not in present
                                    or target == uid
                                ):
                                    raise ValueError
                                states = await asyncio.gather(voice(uid), voice(target))
                                if (
                                    None in states
                                    or not allowed()
                                    or target not in present
                                ):
                                    raise ValueError
                                msg = actor.send(uid, cmd)
                        elif kind in ("game.start", "game.resume"):
                            if uid != actor.game.host:
                                raise ValueError
                            async with lock:
                                ids = list(actor.game.players)
                                if kind == "game.start" and (
                                    len(ids)
                                    < (
                                        2
                                        if actor.game.reading
                                        else actor.game.min_players
                                    )
                                    or actor.game.ready != set(ids)
                                    or (actor.game.reading and not live_factory)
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
                                    if cloud and cloud.problem():
                                        raise ValueError
                                    if gate:
                                        warning = "다른 채널에서 음성 게임이 진행 중이에요. 종료 후 다시 시도하세요."
                                        raise ValueError
                                    bridge = live_factory(actor)
                                    gate.add(bridge)
                                    live = bridge
                                    committed = False
                                    try:
                                        await asyncio.wait_for(
                                            bridge.open(), 105 if cloud else 35
                                        )
                                        if (
                                            not allowed()
                                            or live is not bridge
                                            or consent != set(ids)
                                            or set(actor.game.players) != set(ids)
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
                                        warning = "참가자의 음성 채널과 기존 음소거, 봇의 멤버 음소거 권한을 확인하세요."
                                        failure = True
                                        raise ValueError from None
                                    except (EOFError, OSError, RuntimeError):
                                        failure = True
                                        raise ValueError from None
                                    finally:
                                        if not committed and live is bridge:
                                            disconnect()
                                else:
                                    msg = actor.send(uid, cmd)
                        else:
                            previous_mode = actor.game.settings.mode
                            msg = actor.send(uid, cmd)
                            if (
                                kind in ("game.stop", "game.pause", "game.rematch")
                                and actor.game.phase != "ROUND_SETTLING"
                            ):
                                disconnect()
                                if (
                                    not closing
                                    and not unresolved
                                    and not live
                                    and kind == "game.stop"
                                ):
                                    actor.game.effects.clear()
                            if kind == "game.rematch":
                                blocked.clear()
                            if previous_mode != actor.game.settings.mode:
                                consent.clear()
                                actor.game.ready.clear()
                            if kind in ("game.stop", "game.rematch", "game.settings"):
                                warning = ""
                                failure = False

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

    async def command(name, uid, busy):
        nonlocal warning, failure
        async with lock:
            game = room.game if room else None
            if name == "종료":
                if not game or uid != game.host:
                    return "현재 방장만 종료할 수 있어요.", False
                if (
                    await voice(uid) is None
                    or not room
                    or game is not room.game
                    or game.host != uid
                ):
                    return "방장과 음성 채널을 다시 확인해 주세요.", False
                if game.phase in ("WAITING", "FINISHED"):
                    return "진행 중인 게임이 없어요.", False
                game.command(uid, "game.stop", {})
                room.sequence += 1
                if game.party:
                    return "게임을 종료했어요. 웹에서 다음 게임을 선택하세요.", False
                if game.phase == "ROUND_SETTLING":
                    return (
                        "마지막 발화까지 집계 중이에요. 웹에서 결과를 확인해 주세요.",
                        False,
                    )
                disconnect()
                if not closing and not unresolved:
                    game.effects.clear()
                warning, failure = "", False
                return (
                    "게임을 종료했어요. 음성 연결과 음소거 복구 상태를 확인해 주세요.",
                    False,
                )
            phase = game.phase if game else "WAITING"
            label = {
                "WAITING": "대기 중",
                "FINISHED": "종료",
                "PAUSED": "일시정지",
            }.get(phase, "게임 중")
            if live:
                busy = "이 방에서 음성 기능 사용 중"
            if game and game.party:
                busy = TITLES[game.party.kind] + " · " + busy
            message = f"{label} · 참가자 {len(profiles)}명 · {busy}"
            invite = name in ("게임", "금칙어")
            if invite and (phase != "WAITING" or len(profiles) >= 10):
                if uid in profiles:
                    return message, False, True
                if len(profiles) + len(queue) < 10:
                    return message + " · 웹에서 다음 참여를 신청하세요.", True
                return message + " · 자리가 가득 찼어요.", False
            return message, invite

    scope = SimpleNamespace(
        command=command,
        join=join,
        leave=leave,
        fresh=fresh,
        connect=connect,
        context=lifespan(None),
        vacant=lambda: not profiles,
        idle=lambda: not (live or closing or unresolved or lock.locked()),
    )
    return scope
