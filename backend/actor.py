"""One synchronous commit per turn, called on one asyncio loop."""

from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True)
class Settings:
    mode: str = "survival"
    total_rounds: int = 5
    round_seconds: int = 180

    def __post_init__(self):
        if (
            self.mode not in ("score", "survival", "bet")
            or type(self.total_rounds) != int
            or not 1 <= self.total_rounds <= 10
            or type(self.round_seconds) != int
            or not 60 <= self.round_seconds <= 600
        ):
            raise ValueError


class Rooms:
    def __init__(self):
        self.by_channel = {}

    def reserve(self, guild, room, channel=None):
        key = (guild, channel)
        if key in self.by_channel:
            raise ValueError
        self.by_channel[key] = room


class Actor:
    def __init__(self, game):
        self.game = game
        self.observe = None
        self.location = None
        self.sequence = 0
        self.acks = {}
        self.id = uuid4().hex

    def tick(self):
        if self.game.tick():
            self.sequence += 1

    def roster(self, user, joining):
        g = self.game
        if g.phase != "WAITING" or joining == (user in g.players):
            raise ValueError
        if joining:
            if len(g.players) >= 10:
                raise ValueError
            g.players.append(user)
            g.score[user] = 0
        else:
            g.players.remove(user)
            g.ready.discard(user)
            g.score.pop(user)
            if g.players and user == g.host:
                g.host = g.players[0]
        g.order = g.players.copy()
        self.sequence += 1

    def send(self, user, cmd):
        self.tick()
        g = self.game
        key = user, cmd["game_id"], cmd["command_id"]
        if (
            user not in g.players
            or not isinstance(key[2], str)
            or not 1 <= len(key[2]) <= 64
        ):
            raise ValueError
        if key in self.acks:
            return self.acks[key]
        if cmd["game_id"] != g.id or cmd["round_id"] != g.round_id:
            raise ValueError
        g.command(user, cmd["type"], cmd["payload"])
        self.sequence += 1
        ack = {
            "type": "command.ack",
            "command_id": key[2],
            "ok": True,
            "sequence": self.sequence,
        }
        self.acks[key] = ack
        return ack

    def snapshot(self, user):
        return dict(
            type="room.snapshot",
            room_id=self.id,
            sequence=self.sequence,
            **self.game.view(user),
        )
