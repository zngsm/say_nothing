import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import actor, app, origin


def test_demo_contract(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ENABLE_MOCK", "true")
    with TestClient(app, base_url=origin, client=("127.0.0.1", 12345)) as c:
        url = "/demo/session/1"
        assert c.post(url).status_code == 403
        headers = {"origin": origin}
        assert (
            c.post(url, headers={**headers, "x-forwarded-for": "127.0.0.1"}).status_code
            == 403
        )
        room = c.post(url, headers=headers).json()["room"]
        path = origin.replace("http", "ws") + "/ws/rooms/" + room
        with (
            pytest.raises(WebSocketDisconnect),
            c.websocket_connect(path, headers={"origin": "https://example.org"}),
        ):
            pass
        for _ in range(2):
            with c.websocket_connect(path, headers=headers) as ws:
                snap = ws.receive_json()
                assert (
                    snap["type"] == "room.snapshot"
                    and snap["me"] == {"id": "1"}
                    and snap["ranks"] == {}
                )
                assert "word" not in snap["players"][0]
                ws.send_json(
                    {
                        "type": "violation.detected",
                        "game_id": actor.game.id,
                        "round_id": None,
                        "command_id": "x",
                        "payload": {},
                    }
                )
                msg = ws.receive_json()
                assert msg["ok"] is False and actor.game.phase == "WAITING"
        monkeypatch.setenv("ENABLE_MOCK", "false")
        assert c.post(url, headers=headers).status_code == 403
