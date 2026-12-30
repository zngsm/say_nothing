import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import app, origin


def test_solo_is_local_and_isolated(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ENABLE_MOCK", "true")
    with TestClient(app, base_url=origin, client=("127.0.0.1", 12345)) as client:
        path = origin.replace("http", "ws") + "/demo/solo/teams/2"

        def connect(**headers):
            return client.websocket_connect(path, headers={"origin": origin, **headers})

        for headers in (
            {"origin": "https://example.org"},
            {"x-forwarded-for": "127.0.0.1"},
        ):
            with pytest.raises(WebSocketDisconnect), connect(**headers):
                pass
        with connect() as first, connect() as second:
            initial = first.receive_json()
            other = second.receive_json()
            assert initial["room_id"] != other["room_id"]
            assert initial["players"][1]["name"] == "가상 A"
        monkeypatch.setenv("ENABLE_MOCK", "false")
        with pytest.raises(WebSocketDisconnect), connect():
            pass
