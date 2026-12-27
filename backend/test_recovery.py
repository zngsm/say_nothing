import asyncio
from types import SimpleNamespace

import httpx
import pytest

from backend.actor import Actor
from backend.ledger import Ledger
from backend.live import Live
from backend.recovery import reconcile
from backend.test_game import hit, play


@pytest.mark.parametrize("owner", ["bot", "moderator", None])
def test_restart_ownership(tmp_path, owner):
    path = tmp_path / "m.sqlite"
    db = Ledger(path)
    with db.db:
        db.db.execute(
            "INSERT INTO mute_operations(id,guild,user,channel,game,prior_mute,state) VALUES('k','g','u','c','game',0,'PENDING_APPLY')"
        )
    db.db.close()
    writes = []

    def respond(r):
        if r.method == "PATCH":
            assert r.url.path.endswith("/members/u")
            assert r.content == b'{"mute":false}'
            writes.append(1)
            return httpx.Response(204)
        if r.url.path.endswith("audit-logs"):
            if not owner:
                return httpx.Response(403)
            return httpx.Response(
                200,
                json={
                    "audit_log_entries": [
                        {
                            "user_id": owner,
                            "target_id": "u",
                            "reason": "Game k",
                            "changes": [{"key": "mute", "new_value": True}],
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"mute": not writes, "channel_id": "c"})

    env = {"DISCORD_GUILD_ID": "g", "DISCORD_CLIENT_ID": "bot", "DISCORD_BOT_TOKEN": ""}
    waiting = asyncio.run(reconcile(env, httpx.MockTransport(respond), path))
    assert waiting == (set() if owner == "bot" else {"u"})
    assert len(writes) == int(owner == "bot")


@pytest.mark.parametrize("mode", ["score", "survival"])
def test_bridge_effects(mode):
    g = play(mode)
    b = Live(Actor(g))
    b.status = "ready"
    b.node = b.worker.proc = SimpleNamespace(returncode=None)
    sent = []
    b.write = sent.append
    hit(g)
    b.sync()
    ops = [v for v in sent if isinstance(v, dict)]
    if mode == "score":
        assert ops == []
        return
    assert ops == [{"effect": "mute", "seat": 0}]
    assert b.versions[0] == 0
    with pytest.raises(OSError):
        b.ack(2)
    b.ack(0)
    assert b.muted == {"1"} and not g.effects
    g.time = 93
    g.tick()
    g.time = 96
    g.tick()
    b.sync()
    assert b.sent == ("restore", "1")
    b.ack(0)
    assert not b.muted and not g.effects
