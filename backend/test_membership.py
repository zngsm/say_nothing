import random
import secrets
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend import membership as m
from backend import playtest
from backend.game import Game
from backend.test_game import hit, play


def party(kind):
    g = Game(list("1234"), lambda: 0, random.Random(8))
    g.command("1", "game.select", {"kind": kind})
    if g.reading:
        g.ready = set(g.players)
        g.command("1", "game.start", {})
    else:
        g.command("1", "party.start", {})
    return g


def ticket(g):
    return {"at": m.boundary(g), "game": g.id, "approved": False}


@pytest.mark.parametrize("kind", ["wheel", "teams", "ladder", "liar"])
def test_wait_next_game(kind):
    g = party(kind)
    entry = ticket(g)
    assert not m.eligible(g, entry)
    if kind == "liar":
        m.depart(g, g.party.liar, "이탈", set())
        assert g.phase == "WAITING" and "word" not in g.view(g.host)["party"]
    else:
        g.command(g.host, "game.rematch", {})
    assert m.eligible(g, entry)
    assert m.add(g, "5")
    g.command(g.host, "party.start", {})
    assert "5" in g.players


@pytest.mark.parametrize("kind", ["balance", "pick"])
def test_poll(kind):
    g = party(kind)
    entry = ticket(g)
    d = g.party
    for u in "123":
        d.vote(g, u, "0" if kind == "balance" else "4")
    m.depart(g, "4", "이탈", set())
    if kind == "pick":
        assert not d.votes
        for u in "123":
            d.vote(g, u, "2")
    assert len(d.results) == 1 and not m.eligible(g, entry)
    g.command(g.host, "party.next", {})
    assert m.eligible(g, entry)
    m.add(g, "5")
    assert g.view("5")["party"]["votes"] == 0


def test_read():
    g = party("pronounce")
    entry = ticket(g)
    g.command("1", "party.draw", {})
    assert not m.eligible(g, entry)
    m.depart(g, "1", "이탈", {"3"})
    assert g.host == "3" and g.party.reader == "2" and not g.party.cards
    assert m.eligible(g, entry)
    m.add(g, "5")
    g.command("2", "party.draw", {})
    g.party.resolve(g, True)
    assert g.party.reader == "3"


@pytest.mark.parametrize("mode", ["score", "survival"])
def test_round(mode):
    g = play(mode)
    entry = ticket(g)
    assert not m.eligible(g, entry)
    g.cut = g.now()
    g.record_round()
    g.prepare()
    assert m.eligible(g, entry)
    assert m.add(g, "4")
    assert set(map(g.target, g.players)) == set(g.players)
    g.lock()
    g.time += 3
    g.tick()
    hit(g, "1", a=g.time, b=g.time + 1)
    score = g.score["1"]
    m.depart(g, "1", "이탈", set())
    g.command(g.host, "game.stop", {})
    snap = g.view("4")
    assert snap["departed"]["1"]["score"] == score
    assert "4" in snap["ranks"]


def test_bet():
    g = play("bet")
    hit(g)
    entry = ticket(g)
    assert not m.eligible(g, entry)
    entry["approved"] = True
    g.time = 350
    assert m.eligible(g, entry) and m.add(g, "4")
    assert "word" not in next(i for i in g.view("4")["players"] if i["id"] == "4")
    m.depart(g, "1", "이탈", set())
    assert g.view("4")["departed"]["1"] == {"name": "이탈"}
    g.time += 5
    g.command(g.host, "game.stop", {})
    g.time += 4
    g.tick()
    assert g.bet_results["4"]["eligible_seconds"] == 5
    assert g.bet_results["1"]["hits"] == 1
    assert g.score["1"] == 99


@pytest.mark.parametrize("cloud", [False, True])
def test_management_contract(monkeypatch, tmp_path, cloud):
    base = "https://seat.example"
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
    if cloud:
        env.update(
            STT_MODE="MODAL",
            MODAL_STT_URL="https://example--korean.modal.run",
            MODAL_PROXY_KEY=secrets.token_urlsafe(),
            MODAL_PROXY_SECRET=secrets.token_urlsafe(),
            MODAL_LIMITS_CONFIRMED="true",
        )
    opened = []
    missing = set()

    class Bridge:
        def __init__(self, actor):
            self.actor = actor
            self.status = "connecting"

        async def open(self):
            opened.append(list(self.actor.game.players))
            self.status = "ready"

        def sync(self):
            if missing:
                raise OSError

        def halt(self):
            pass

        async def close(self):
            pass

    def reply(r):
        if r.url.path.endswith("token"):
            return httpx.Response(200, json={"access_token": secrets.token_urlsafe()})
        if r.url.path.endswith("@me"):
            return httpx.Response(200, json={"id": user, "username": "test" + user})
        if r.url.path.split("/")[-1] in missing:
            return httpx.Response(404)
        return httpx.Response(200, json={"channel_id": "3"})

    app = playtest.site(
        env,
        httpx.MockTransport(reply),
        Bridge,
        duo_test=True,
        habit_path=tmp_path / "habits.db",
        budget_path=tmp_path / "test-budget.db",
    )
    with TestClient(app, base_url=base, follow_redirects=False) as c:
        sessions = {}
        for user in "1234":
            c.cookies.clear()
            state = parse_qs(
                urlsplit(c.get("/auth/discord/login").headers["location"]).query
            )["state"][0]
            assert (
                c.get("/auth/discord/callback?code=mock&state=" + state).status_code
                == 303
            )
            sessions[user] = dict(c.cookies)

        def auth(u):
            c.cookies.clear()
            c.cookies.update(sessions[u])
            return {
                "origin": base,
                "x-csrf-token": c.get("/api/me").json()["csrf_token"],
            }

        def post(u, url="join"):
            return c.post("/api/playtest/" + url, headers=auth(u)).json()

        rid = post("1")["room"]
        assert post("2")["room"] == rid

        def socket(u):
            return c.websocket_connect(
                "wss://seat.example/ws/rooms/" + rid, headers=auth(u)
            )

        def send(u, t, **data):
            with socket(u) as ws:
                snap = ws.receive_json()
                ws.send_json(
                    {
                        "type": t,
                        "game_id": snap["game_id"],
                        "round_id": snap["round_id"],
                        "command_id": secrets.token_hex(),
                        "payload": data,
                    }
                )
                for _ in range(10):
                    ack = ws.receive_json()
                    if "ok" in ack:
                        return ack["ok"]
            raise AssertionError

        assert send("1", "game.settings", mode="bet")
        if cloud:
            assert not send("1", "voice.consent", consent_local=True, ready=True)
        for u in "12":
            with socket(u) as ws:
                snap = ws.receive_json()
                ws.send_json(
                    {
                        "type": "voice.consent",
                        "game_id": snap["game_id"],
                        "round_id": None,
                        "command_id": secrets.token_hex(),
                        "payload": {
                            "consent_local": True,
                            "consent_cloud": cloud,
                            "ready": True,
                        },
                    }
                )
                assert any(
                    p["ready"] and p["id"] == u for p in ws.receive_json()["players"]
                )
        assert send("1", "game.start")
        for u in "12":
            assert send(u, "word.submit", auto=True, confirmed=True)
        with socket("1") as ws:
            for _ in range(12):
                if ws.receive_json()["phase"] == "PLAYING":
                    break
            else:
                pytest.fail("countdown did not finish")
        offer = post("3")["offer"]
        if cloud:
            assert offer.pop("cloud") is True
        assert set(offer) == {
            "game",
            "title",
            "kind",
            "mode",
            "active",
            "count",
            "queued",
            "full",
            "number",
            "total",
        }
        url = "join?queue=" + offer["game"]
        assert post("3", url)["detail"] == "consent_required"
        if cloud:
            assert post("3", url + "&consent=bet")["detail"] == "consent_required"
            url += "&cloud=1"
        assert post("3", url + "&consent=bet")["offer"]["queued"]
        with pytest.raises(WebSocketDisconnect), socket("3"):
            pass
        assert not send("2", "roster.approve", player_id="3")
        assert send("1", "roster.approve", player_id="3")
        assert post("3", "join?resume=1")["room"] == rid
        with socket("3") as ws:
            for _ in range(8):
                snap = ws.receive_json()
                if not snap["rebuilding"]:
                    break
            assert opened == [list("12"), list("123")]
            assert not snap["queue"] and snap["phase"] == "PLAYING"
            assert "word" not in next(p for p in snap["players"] if p["id"] == "3")
            assert snap["me"]["version"] == 1
            missing.add("1")
            for _ in range(6):
                snap = ws.receive_json()
                if (
                    snap["rebuilding"]
                    and not next(p for p in snap["players"] if p["id"] == "1")[
                        "connected"
                    ]
                ):
                    break
            assert snap["rebuilding"] and len(snap["players"]) == 3
            missing.clear()
            assert post("1", "join?resume=1")["room"] == rid
            for _ in range(6):
                snap = ws.receive_json()
                if not snap["rebuilding"]:
                    break
            assert not snap["rebuilding"] and opened[-1] == list("123")
        assert post("1", "leave")["ok"]
        with socket("2") as ws:
            assert ws.receive_json()["host_id"] == "2"
        assert send("2", "roster.kick", player_id="3")
        assert post("3")["detail"] == "removed"
        with socket("2") as ws:
            assert ws.receive_json()["phase"] == "WAITING"
            assert post("4")["room"] == rid
            assert post("4", "join?resume=1")["room"] == rid
            monkeypatch.setattr(playtest, "GRACE_SECONDS", 1)
            time.sleep(1.4)
            assert post("4", "join?resume=1")["detail"] == "seat_missing"
            assert post("2", "join?resume=1")["room"] == rid


@pytest.mark.parametrize("mode", ["score", "bet"])
def test_short_room_keeps_scores(mode):
    g = play(mode)
    hit(g)
    score = g.score["1"]
    m.depart(g, "1", "이탈", set())
    assert g.phase == "WAITING" and g.host == "2"
    assert g.view("2")["previous_scores"]["1"]["score"] == score
    assert not g.versions


def test_bet_departed_still_ranked():
    g = play("bet")
    m.add(g, "4")
    hit(g)
    m.depart(g, "1", "이탈", set())
    g.command("2", "game.stop", {})
    g.time += 4
    g.tick()
    snap = g.view("2")
    assert snap["departed"]["1"]["score"] == 99
    assert snap["ranks"]["1"] == 4
