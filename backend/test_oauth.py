import secrets
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.oauth import create_app


@pytest.mark.parametrize("channel", ["3", "4"])
def test_login(channel):
    base = "https://game.example"
    now = [1]
    env = {
        "PUBLIC_BASE_URL": base,
        "DISCORD_REDIRECT_URI": base + "/auth/discord/callback",
        "ENABLE_MOCK": "false",
        "DISCORD_GUILD_ID": "1",
        "DISCORD_VOICE_CHANNEL_ID": "3",
        "DISCORD_CLIENT_ID": "5",
        "DISCORD_CLIENT_SECRET": secrets.token_urlsafe(),
        "DISCORD_BOT_TOKEN": secrets.token_urlsafe(),
    }

    def reply(r):
        data = {
            "oauth2/token": {"access_token": secrets.token_urlsafe()},
            "users/@me": {"id": "2", "username": "player"},
            "guilds/1/voice-states/2": {"channel_id": channel},
            "guilds/1/members/2": {
                "nick": "서버별명",
                "avatar": "guildhash",
                "user": {"id": "2"},
            },
        }
        return httpx.Response(200, json=data[r.url.path.removeprefix("/api/v10/")])

    c = TestClient(
        create_app(env, httpx.MockTransport(reply), lambda: now[0]),
        base_url=base,
        follow_redirects=False,
    )
    assert c.get("/api/me").status_code == 401

    def login():
        r = c.get("/auth/discord/login")
        state = parse_qs(urlsplit(r.headers["location"]).query)["state"][0]
        return "/auth/discord/callback?code=mock&state=" + state

    stale = login()
    now[0] += 301
    expired = c.get(stale)
    assert expired.status_code == 403 and "쿠키" in expired.text
    path = login()
    result = c.get(path)
    assert result.status_code == (303 if channel == "3" else 403)
    assert c.get(path).status_code == 403
    if channel == "4":
        assert "discord.com/channels/1/3" in result.text
        assert c.get("/api/me").status_code == 401
        return
    headers = {"origin": base}
    me = c.get("/api/me").json()
    assert me["display_name"] == "서버별명"
    assert (
        me["avatar_url"]
        == "https://cdn.discordapp.com/guilds/1/users/2/avatars/guildhash.png?size=128"
    )
    assert c.post("/auth/logout", headers=headers).status_code == 403
    headers["x-csrf-token"] = c.get("/api/me").json()["csrf_token"]
    assert (
        c.post(
            "/auth/logout", headers={**headers, "origin": "https://other.example"}
        ).status_code
        == 403
    )
    assert c.post("/auth/logout", headers=headers).status_code == 303
    assert c.get("/api/me").status_code == 401


def test_probe_isolation(tmp_path, monkeypatch):
    from pathlib import Path

    from backend.login_probe import build

    monkeypatch.chdir(tmp_path)
    Path(".env").write_text(
        "PUBLIC_BASE_URL=https://game.example\nDISCORD_REDIRECT_URI=https://game.example/auth/discord/callback\nENABLE_MOCK=false"
    )
    Path("frontend").mkdir()
    Path("frontend/login.html").write_text("login")
    with TestClient(build(), base_url="https://game.example") as client:
        assert client.get("/").text == "login"
        assert client.get("/api/me").status_code == 401
        assert client.post("/demo/session/1").status_code == 404
        for path in (
            "/.env",
            "/docs",
            "/openapi.json",
            "/ws/rooms/demo",
            "/backend/oauth.py",
        ):
            assert client.get(path).status_code == 404
        assert client.get("/", headers={"host": "other.example"}).status_code == 400
