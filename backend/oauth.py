import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware


async def guild_profile(api, env, profile, state):
    uid, guild = profile["id"], env["DISCORD_GUILD_ID"]
    member = state.get("member")
    if not isinstance(member, dict) or not {"nick", "avatar"} <= member.keys():
        # Voice states can omit the member or include only a partial record.
        member = member if isinstance(member, dict) else {}
        try:
            response = await api.get(
                f"guilds/{guild}/members/{uid}",
                headers={"Authorization": "Bot " + env["DISCORD_BOT_TOKEN"]},
                timeout=3,
            )
            if response.is_success:
                data = response.json()
                if isinstance(data, dict):
                    member = {**member, **data}
        except (httpx.HTTPError, ValueError):
            pass
    if (member.get("user") or {}).get("id", uid) != uid:
        member = {}
    name = member.get("nick") or profile.get("global_name") or profile["username"]
    if member.get("avatar"):
        image = f"guilds/{guild}/users/{uid}/avatars/{member['avatar']}.png?size=128"
    elif profile.get("avatar"):
        image = f"avatars/{uid}/{profile['avatar']}.png?size=128"
    else:
        discriminator = int(profile.get("discriminator") or 0)
        index = discriminator % 5 if discriminator else (int(uid) >> 22) % 6
        image = f"embed/avatars/{index}.png"
    return name, f"https://cdn.discordapp.com/{image}"


def create_app(env, transport=None, clock=time.monotonic, *, directory=None):
    origin = env["PUBLIC_BASE_URL"]
    host = urlsplit(origin).hostname
    redirect = env["DISCORD_REDIRECT_URI"]
    if (
        not host
        or origin != "https://" + host
        or redirect != origin + "/auth/discord/callback"
        or env.get("ENABLE_MOCK") != "false"
    ):
        raise ValueError("Invalid OAuth configuration")
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[host])
    pending = {}
    sessions = {}
    cookie = {"secure": True, "httponly": True, "samesite": "lax", "path": "/"}

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/auth/discord/login")
    async def login():
        for store in (pending, sessions):
            for key in list(store):
                if store[key][0] <= clock():
                    del store[key]
            if len(store) >= 512:
                raise HTTPException(429)
        state = secrets.token_urlsafe()
        nonce = secrets.token_urlsafe()
        pending[state] = (clock() + 300, nonce)
        query = urlencode(
            {
                "client_id": env["DISCORD_CLIENT_ID"],
                "redirect_uri": redirect,
                "response_type": "code",
                "scope": "identify",
                "state": state,
            }
        )
        response = RedirectResponse(
            "https://discord.com/oauth2/authorize?" + query, 303
        )
        response.set_cookie("__Host-login", nonce, max_age=300, **cookie)
        return response

    @app.get("/auth/discord/callback")
    async def callback(request: Request):
        def retry(message, status=403, channel=False):
            link = ""
            if channel:
                guild, room = env["DISCORD_GUILD_ID"], env["DISCORD_VOICE_CHANNEL_ID"]
                if guild.isdecimal() and room.isdecimal():
                    link = f'<a href="https://discord.com/channels/{guild}/{room}" target="_blank" rel="noreferrer">Discord에서 지정 채널 열기</a>'
            return HTMLResponse(
                '<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                "<title>로그인 확인</title><style>body{background:#171426;color:white;font:18px/1.7 system-ui;max-width:480px;margin:15vh auto;padding:24px}a{display:block;color:white;background:#6442cb;padding:12px;border-radius:12px;text-align:center;margin:16px 0}</style>"
                f'<h1>로그인 확인</h1><p>{message}</p>{link}<a href="/auth/discord/login">다시 로그인</a></html>',
                status_code=status,
            )

        state = request.query_params.get("state")
        code = request.query_params.get("code")
        expires, nonce = pending.pop(state, (0, None))
        if (
            not code
            or not nonce
            or expires <= clock()
            or nonce != request.cookies.get("__Host-login")
        ):
            return retry(
                "로그인 요청이 만료됐거나 쿠키를 확인할 수 없습니다. 같은 브라우저에서 다시 로그인해 주세요."
            )
        try:
            async with httpx.AsyncClient(
                base_url="https://discord.com/api/v10/",
                transport=transport,
                trust_env=False,
            ) as api:
                token = await api.post(
                    "oauth2/token",
                    data={
                        "client_id": env["DISCORD_CLIENT_ID"],
                        "client_secret": env["DISCORD_CLIENT_SECRET"],
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": redirect,
                    },
                )
                token.raise_for_status()
                user = await api.get(
                    "users/@me",
                    headers={"Authorization": "Bearer " + token.json()["access_token"]},
                )
                user.raise_for_status()
                profile = user.json()
                uid = profile["id"]
                if not uid.isdecimal():
                    raise HTTPException(403)
                if directory:
                    try:
                        location = await directory.lookup(uid)
                    except HTTPException:
                        return retry(
                            "봇 연결을 확인 중입니다. 잠시 후 다시 시도해 주세요.", 503
                        )
                    if not location:
                        return retry(
                            "봇이 설치되어 있고 연결 권한이 있는 일반 음성 채널 한 곳에 들어간 후 다시 로그인해 주세요."
                        )
                else:
                    location = env["DISCORD_GUILD_ID"], env["DISCORD_VOICE_CHANNEL_ID"]
                guild, channel_id = location
                voice = await api.get(
                    f"guilds/{guild}/voice-states/{uid}",
                    headers={"Authorization": "Bot " + env["DISCORD_BOT_TOKEN"]},
                )
                if voice.status_code not in (200, 404):
                    return retry(
                        "Discord에서 음성 상태를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.",
                        503,
                    )
                if (
                    voice.status_code == 404
                    or voice.json().get("channel_id") != channel_id
                ):
                    return retry(
                        "로그인한 Discord 계정으로 지정된 음성 채널에 입장한 뒤 이 화면에서 다시 로그인해 주세요.",
                        channel=not directory,
                    )
                name, avatar_url = await guild_profile(
                    api, {**env, "DISCORD_GUILD_ID": guild}, profile, voice.json()
                )
                identity = {
                    "_location": location,
                    "id": uid,
                    "display_name": name,
                    "avatar_url": avatar_url,
                    "csrf_token": secrets.token_urlsafe(),
                }
        except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError):
            return retry("Discord 계정 인증에 실패했습니다. 다시 로그인해 주세요.", 401)
        key = secrets.token_urlsafe()
        sessions.pop(request.cookies.get("__Host-session"), None)
        sessions[key] = (clock() + 86400, identity)
        response = RedirectResponse("/", 303)
        response.delete_cookie("__Host-login", **cookie)
        response.set_cookie("__Host-session", key, max_age=86400, **cookie)
        return response

    def current(request):
        key = request.cookies.get("__Host-session")
        expires, identity = sessions.get(key, (0, None))
        if not identity or expires <= clock():
            raise HTTPException(401)
        return identity

    @app.get("/api/me")
    async def me(request: Request):
        return {k: v for k, v in current(request).items() if k != "_location"}

    @app.post("/auth/logout")
    async def logout(request: Request):
        user = current(request)
        if (
            request.headers.get("origin") != origin
            or request.headers.get("x-csrf-token") != user["csrf_token"]
        ):
            raise HTTPException(403)
        sessions.pop(request.cookies["__Host-session"], None)
        response = RedirectResponse("/", 303)
        response.delete_cookie("__Host-session", **cookie)
        return response

    app.state.current = current
    return app
