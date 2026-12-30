import secrets
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.playtest import site


def test_discord_room():
    base = "https://test.example"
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
    seat = 0
    missing = set()

    def reply(r):
        if r.url.path.endswith("token"):
            return httpx.Response(200, json={"access_token": secrets.token_urlsafe()})
        if r.url.path.endswith("@me"):
            return httpx.Response(
                200, json={"id": str(seat), "username": "test" + str(seat)}
            )
        return httpx.Response(
            200,
            json={"channel_id": "0" if r.url.path.split("/")[-1] in missing else "3"},
        )

    with TestClient(
        site(env, httpx.MockTransport(reply)), base_url=base, follow_redirects=False
    ) as c:
        assert c.post("/demo/session/1").status_code == 404
        cookies = []

        def command(ws, t, p):
            snap = ws.receive_json()
            ws.send_json(
                {
                    "type": t,
                    "payload": p,
                    "game_id": snap["game_id"],
                    "round_id": snap["round_id"],
                    "command_id": secrets.token_hex(),
                }
            )
            return ws.receive_json()["ok"]

        for seat in range(1, 12):
            c.cookies.clear()
            login = c.get("/auth/discord/login")
            state = parse_qs(urlsplit(login.headers["location"]).query)["state"][0]
            assert (
                c.get("/auth/discord/callback?code=mock&state=" + state).status_code
                == 303
            )
            cookies.append(dict(c.cookies))
            headers = {
                "origin": base,
                "x-csrf-token": c.get("/api/me").json()["csrf_token"],
            }
            assert c.post("/api/playtest/join").status_code == 403
            response = c.post("/api/playtest/join", headers=headers)
            if seat == 11:
                assert (
                    response.status_code == 409
                    and response.json()["detail"] == "room_full"
                )
                assert (
                    c.post("/api/playtest/join?resume=1", headers=headers).json()[
                        "detail"
                    ]
                    == "seat_missing"
                )
                break
            path = "wss://test.example/ws/rooms/" + response.json()["room"]
            with pytest.raises(WebSocketDisconnect), c.websocket_connect(path):
                pass
            with c.websocket_connect(path, headers={"origin": base}) as ws:
                assert command(ws, "player.ready", {"ready": True})
            if seat == 2:
                with c.websocket_connect(path, headers={"origin": base}) as ws:
                    assert not command(ws, "game.start", {})
        with (
            pytest.raises(WebSocketDisconnect),
            c.websocket_connect(path, headers={"origin": base}),
        ):
            pass
        c.cookies.clear()
        c.cookies.update(cookies[0])
        missing.add("2")
        with c.websocket_connect(path, headers={"origin": base}) as ws:
            assert not command(ws, "game.start", {})
        missing.clear()
        with c.websocket_connect(path, headers={"origin": base}) as ws:
            assert command(ws, "game.start", {})
            snap = ws.receive_json()
            assert snap["phase"] == "ROUND_PREPARING" and len(snap["players"]) == 10
            assert snap["me"]["target"] != "1" and all(
                "word" not in p for p in snap["players"]
            )

        def relogin():
            c.cookies.clear()
            login = c.get("/auth/discord/login")
            state = parse_qs(urlsplit(login.headers["location"]).query)["state"][0]
            assert (
                c.get("/auth/discord/callback?code=mock&state=" + state).status_code
                == 303
            )
            return {
                "origin": base,
                "x-csrf-token": c.get("/api/me").json()["csrf_token"],
            }

        seat = 2
        headers = relogin()
        assert (
            c.post("/api/playtest/join?resume=1", headers=headers).json()["room"]
            == snap["room_id"]
        )
        assert (
            c.post("/api/playtest/join?resume=1", headers={"origin": base}).status_code
            == 403
        )
        missing.add("2")
        assert c.post("/api/playtest/join?resume=1", headers=headers).status_code == 403
        missing.clear()
        seat = 11
        denied = c.post("/api/playtest/join", headers=relogin())
        assert denied.status_code == 409 and denied.json()["detail"] == "game_started"
        seat = 1
        headers = relogin()
        assert (
            c.post("/api/playtest/join", headers=headers).json()["room"]
            == snap["room_id"]
        )
        endpoint = "/api/playtest/" + snap["room_id"] + "/new/" + snap["game_id"]
        assert c.post(endpoint, headers=headers).status_code == 409
        with c.websocket_connect(path, headers={"origin": base}) as ws:
            resumed = ws.receive_json()
            assert (
                resumed["round_id"] == snap["round_id"] and resumed["me"] == snap["me"]
            )
            assert command(ws, "game.stop", {})
        seat = 2
        assert c.post(endpoint, headers=relogin()).status_code == 403
        seat = 1
        headers = relogin()
        fresh = c.post(endpoint, headers=headers).json()["room"]
        assert fresh != snap["room_id"]
        assert c.post(endpoint, headers=headers).status_code == 409
        seat = 11
        assert c.post("/api/playtest/join", headers=relogin()).json()["room"] == fresh
        with c.websocket_connect(
            "wss://test.example/ws/rooms/" + fresh, headers={"origin": base}
        ) as ws:
            new = ws.receive_json()
            assert new["phase"] == "WAITING" and new["host_id"] == "1"
            assert [p["id"] for p in new["players"]] == ["1", "11"]
