import secrets
import threading
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.playtest import site


def test_channels_isolated_and_shared_gpu(monkeypatch):
    base = "https://voice.example"
    env = {
        "PUBLIC_BASE_URL": base,
        "DISCORD_REDIRECT_URI": base + "/auth/discord/callback",
        "ENABLE_MOCK": "false",
        "DISCORD_CLIENT_ID": "9",
        "DISCORD_CLIENT_SECRET": secrets.token_urlsafe(),
        "DISCORD_BOT_TOKEN": secrets.token_urlsafe(),
    }
    locations = {
        "1": ("11", "101"),
        "2": ("11", "101"),
        "3": ("12", "102"),
        "4": ("12", "102"),
        "5": ("11", "103"),
        "6": ("11", "103"),
    }
    opened = []
    transient = threading.Event()
    checked_again = threading.Event()

    class Directory:
        async def lookup(self, user):
            if user == "1" and transient.is_set():
                transient.clear()
                raise HTTPException(503)
            return locations.get(user)

        async def close(self):
            pass

    class Bridge:
        def __init__(self, actor):
            self.actor = actor
            self.status = "connecting"

        async def open(self):
            self.status = "ready"
            opened.append(self.actor.location)

        def sync(self):
            pass

        def halt(self):
            pass

        async def close(self):
            pass

    def respond(req):
        path = req.url.path
        if path.endswith("/token"):
            return httpx.Response(200, json={"access_token": secrets.token_urlsafe()})
        if path.endswith("/@me"):
            return httpx.Response(200, json={"id": user, "username": "player" + user})
        uid = path.split("/")[-1]
        if uid == "1" and watch.is_set():
            checked_again.set()
        guild, channel = locations[uid]
        if not path.endswith(f"/guilds/{guild}/voice-states/{uid}"):
            return httpx.Response(404)
        return httpx.Response(
            200,
            json={
                "channel_id": channel,
                "member": {"nick": None, "avatar": None},
                "mute": False,
            },
        )

    watch = threading.Event()
    app = site(
        env, httpx.MockTransport(respond), Bridge, directory=Directory(), duo_test=True
    )
    sessions, rooms = {}, {}
    with TestClient(app, base_url=base, follow_redirects=False) as c:

        def slash(name, uid="1", guild="11", channel="101"):
            return c.portal.call(app.state.slash, name, uid, guild, channel)

        assert slash("금칙어")[1]
        assert not slash("금칙어", "3")[1]
        assert "0명" in slash("상태")[0]
        for user in "0123456":
            c.cookies.clear()
            state = parse_qs(
                urlsplit(c.get("/auth/discord/login").headers["location"]).query
            )["state"][0]
            result = c.get("/auth/discord/callback?code=mock&state=" + state)
            if user == "0":
                assert result.status_code == 403
                continue
            assert result.status_code == 303
            profile = c.get("/api/me").json()
            assert "_location" not in profile
            headers = {"origin": base, "x-csrf-token": profile["csrf_token"]}
            result = c.post(
                "/api/playtest/join?game=teams"
                if user == "3"
                else "/api/playtest/join",
                headers=headers,
                json={"guild_id": "11", "channel_id": "101"},
            )
            sessions[user] = dict(c.cookies)
            assert result.status_code == 200
            rooms[user] = result.json()["room"]
        assert rooms["1"] == rooms["2"] and rooms["3"] == rooms["4"]
        assert len(set(rooms.values())) == 3
        monkeypatch.setattr("backend.playtest.MAX_ROOMS", 3)
        locations["7"] = ("11", "107")
        assert not slash("게임", "7", "11", "107")[1]
        assert slash("게임", "5", "11", "103")[1]
        assert rooms["5"] == rooms["6"] != rooms["1"]

        def socket(uid, rid=None):
            c.cookies.clear()
            c.cookies.update(sessions[uid])
            return c.websocket_connect(
                "wss://voice.example/ws/rooms/" + (rid or rooms[uid]),
                headers={"origin": base},
            )

        for uid in ("3", "5"):
            with pytest.raises(WebSocketDisconnect), socket(uid, rooms["1"]):
                pass

        def send(uid, event, **payload):
            with socket(uid) as ws:
                snap = ws.receive_json()
                assert {p["id"] for p in snap["players"]} == {
                    k for k, v in rooms.items() if v == rooms[uid]
                }
                ws.send_json(
                    {
                        "type": event,
                        "command_id": secrets.token_hex(),
                        "game_id": snap["game_id"],
                        "round_id": snap["round_id"],
                        "payload": payload,
                    }
                )
                return ws.receive_json()

        assert slash("게임")[1]
        with socket("1") as web:
            before = web.receive_json()
            watch.set()
            transient.set()
            assert checked_again.wait(6)
            for _ in range(7):
                after = web.receive_json()
            assert after["room_id"] == before["room_id"] and after["host_id"] == "1"
        with socket("4") as ws:
            assert ws.receive_json()["party"]["kind"] == "teams"
        assert not send("4", "game.select", kind="pick")["ok"]
        assert send("3", "game.select", kind="pick")["ok"]
        assert not send("3", "game.start")["ok"]
        assert send("3", "party.start")["ok"]
        assert send("3", "party.vote", value="4")["ok"]
        assert send("4", "party.vote", value="3")["ok"]
        assert not opened
        assert send("3", "game.stop")["ok"]
        assert send("3", "game.select", kind="say")["ok"]
        assert send("3", "game.settings", mode="bet")["ok"]
        for uid in "1234":
            send(
                uid,
                "voice.consent",
                consent_local=True,
                consent_mute=uid in "12",
                ready=True,
            )
        assert not send("2", "game.transfer_host", player_id="1")["ok"]
        assert not send("1", "game.transfer_host", player_id="3")["ok"]
        locations["2"] = ("11", "103")
        assert not send("1", "game.transfer_host", player_id="2")["ok"]
        locations["2"] = ("11", "101")
        assert send("1", "game.transfer_host", player_id="2")["ok"]
        assert not send("1", "game.start")["ok"]
        assert send("2", "game.start")["ok"]
        assert send("5", "game.select", kind="balance")["ok"]
        assert send("5", "party.start")["ok"]
        assert send("6", "party.vote", value="0")["ok"]
        with socket("5") as ws:
            snap = ws.receive_json()
            assert (
                snap["voice_busy"]
                and snap["party"]["votes"] == 1
                and snap["host_id"] == "5"
            )
        assert not send("3", "game.start")["ok"]
        assert opened == [("11", "101")]
        assert slash("금칙어")[1:] == (False, True)
        assert slash("게임")[1:] == (False, True)
        assert "방장만" in slash("종료")[0]
        assert "음성 채널" in slash("종료", "3")[0]
        assert "게임 중" in slash("상태")[0]
        assert "방장만" in slash("종료")[0]
        assert "종료했어요" in slash("종료", "2")[0]
        assert "없어요" in slash("종료", "2")[0]
        assert send("3", "game.start")["ok"]
        assert opened[-1] == ("12", "102")
        assert not send("3", "question.submit", text="", confirmed=True)["ok"]
        for uid in "34":
            assert send(uid, "word.submit", auto=True, confirmed=True)["ok"]
        with socket("3") as ws:
            for _ in range(12):
                snap = ws.receive_json()
                if snap["phase"] == "PLAYING":
                    break
            assert snap["phase"] == "PLAYING"
            assert "집계" in slash("종료", "3", "12", "102")[0]
            for _ in range(12):
                snap = ws.receive_json()
                if snap["phase"] == "FINISHED":
                    break
            assert snap["phase"] == "FINISHED"
            assert snap["history"][0]["3"]["hits"] == 0
            assert all(p["mute_status"] == "none" for p in snap["players"])
        assert send("3", "game.select", kind="pronounce")["ok"]
        assert not send("3", "party.start")["ok"]
        assert not send("3", "game.start")["ok"]
        for user_id in "34":
            assert any(
                row["ready"] and row["consent_local"] and row["id"] == user_id
                for row in send(
                    user_id, "voice.consent", consent_local=True, ready=True
                )["players"]
            )
        assert send("3", "game.start")["ok"]
        assert not send("4", "party.draw")["ok"]
        assert send("3", "party.draw")["ok"]
        assert not send("3", "demo.read", passed=True)["ok"]
        assert send("4", "voice.consent", consent_local=False)["phase"] == "FINISHED"
        with socket("3") as ws:
            assert ws.receive_json()["phase"] == "FINISHED"
        locations["4"] = ("12", "105")
        c.cookies.clear()
        c.cookies.update(sessions["4"])
        headers["x-csrf-token"] = c.get("/api/me").json()["csrf_token"]
        assert c.post("/api/playtest/join", headers=headers).status_code == 403
