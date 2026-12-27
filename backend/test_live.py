import secrets
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.playtest import site


@pytest.mark.parametrize("mode", ["score", "survival"])
def test_unanimous_voice_start_and_revoke(mode):
    base = "https://voice.example"
    env = {
        "PUBLIC_BASE_URL": base,
        "DISCORD_REDIRECT_URI": base + "/auth/discord/callback",
        "ENABLE_MOCK": "false",
        "DISCORD_GUILD_ID": "1",
        "DISCORD_VOICE_CHANNEL_ID": "2",
        "DISCORD_CLIENT_ID": "5",
        "DISCORD_CLIENT_SECRET": secrets.token_urlsafe(),
        "DISCORD_BOT_TOKEN": secrets.token_urlsafe(),
    }
    events = []

    class Bridge:
        def __init__(self, actor):
            self.actor = actor
            self.status = "connecting"

        async def open(self):
            events.append("open")
            self.status = "ready"

        def halt(self):
            events.append("halt")

        def sync(self):
            pass

        async def close(self):
            pass

    def respond(request):
        if "/members/" in request.url.path:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "access_token": secrets.token_urlsafe(),
                "id": str(seat),
                "username": "user" + str(seat),
                "avatar": "abc" if seat == 2 else None,
                "member": {
                    1: {"nick": "단풍", "avatar": None},
                    2: {"nick": "초록이"},
                    3: {"nick": None, "avatar": "serverpic"},
                }[seat],
                "channel_id": "2",
                "mute": False,
            },
        )

    cookies = {}
    with TestClient(
        site(env, httpx.MockTransport(respond), Bridge),
        base_url=base,
        follow_redirects=False,
    ) as c:
        for seat in range(1, 4):
            c.cookies.clear()
            state = parse_qs(
                urlsplit(c.get("/auth/discord/login").headers["location"]).query
            )["state"][0]
            assert (
                c.get("/auth/discord/callback?code=test&state=" + state).status_code
                == 303
            )
            room = c.post(
                "/api/playtest/join",
                headers={
                    "origin": base,
                    "x-csrf-token": c.get("/api/me").json()["csrf_token"],
                },
            ).json()["room"]
            cookies[seat] = dict(c.cookies)

        def send(u, kind=None, **payload):
            c.cookies.clear()
            c.cookies.update(cookies[u])
            with c.websocket_connect(
                "wss://voice.example/ws/rooms/" + room, headers={"origin": base}
            ) as ws:
                snap = ws.receive_json()
                if kind is None:
                    return snap
                ws.send_json(
                    {
                        "type": kind,
                        "game_id": snap["game_id"],
                        "round_id": snap["round_id"],
                        "command_id": secrets.token_hex(),
                        "payload": payload,
                    }
                )
                return ws.receive_json()

        snapshot = send(2)
        assert snapshot["me"]["personalized"] is False
        assert [p["name"] for p in snapshot["players"]] == ["단풍", "초록이", "user3"]
        assert (
            snapshot["players"][2]["avatar_url"]
            == "https://cdn.discordapp.com/guilds/1/users/3/avatars/serverpic.png?size=128"
        )
        assert (
            snapshot["players"][1]["avatar_url"]
            == "https://cdn.discordapp.com/avatars/2/abc.png?size=128"
        )
        assert (
            snapshot["players"][0]["avatar_url"]
            == "https://cdn.discordapp.com/embed/avatars/0.png"
        )
        assert send(2, "habit.preference", enabled=True)["me"]["personalized"]
        assert not send(3)["me"]["personalized"]
        assert all("personalized" not in p for p in send(3)["players"])
        assert send(1, "game.settings", mode=mode, round_seconds=60, total_rounds=1)[
            "ok"
        ]
        for seat in range(1, 4):
            if seat != 3:
                player = send(
                    seat,
                    "voice.consent",
                    consent_local=True,
                    consent_mute=mode == "survival",
                    ready=True,
                )["players"][seat - 1]
                assert player["consent_local"] and player["ready"]
        assert send(1, "game.settings", mode=mode, round_seconds=120, total_rounds=2)[
            "ok"
        ]
        assert send(3, "player.ready", ready=True)["ok"]
        assert not send(1, "game.start")["ok"] and not events
        if mode == "survival":
            assert not send(3, "voice.consent", consent_local=True)["ok"]
        send(3, "voice.consent", consent_local=True, consent_mute=mode == "survival")
        assert send(1, "game.start")["ok"] and events == ["open"]
        assert not send(2, "habit.preference", enabled=False)["me"]["personalized"]
        result = send(2, "voice.consent", consent_local=False)
        assert events == ["open", "halt"] and result["voice"] == "idle"
        assert send(1, "game.stop")["ok"]
        assert send(1, "game.rematch")["ok"]
        players = send(1)["players"]
        assert [p["consent_local"] for p in players] == [True, False, True]
        assert not any(p["ready"] for p in players)
        other = "score" if mode == "survival" else "survival"
        assert send(1, "game.settings", mode=other, round_seconds=60, total_rounds=1)[
            "ok"
        ]
        assert not any(p["consent_local"] for p in send(1)["players"])
