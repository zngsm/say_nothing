"""A disposable, loopback-only room for one user. No Discord or audio I/O."""

from uuid import uuid4

from backend.actor import Actor
from backend.game import Game
from backend.party import TITLES


class Solo:
    def __init__(self, kind, count, clock, rng):
        if kind not in TITLES or not 2 <= count <= 10:
            raise ValueError
        self.actor = Actor(
            Game([str(i) for i in range(1, count + 1)], clock, rng, duo_test=True)
        )
        self.g = self.actor.game
        self.g.command("1", "game.select", {"kind": kind})
        self.stage = None
        self.due = 0
        self.step()

    def step(self):
        g = self.g
        # Simulated mutes never leave this object.
        g.effects.clear()
        self.actor.tick()
        g.effects.clear()
        now = g.clock()
        stage = (g.id, g.round_id, g.phase)
        if self.stage != stage:
            self.stage = stage
            self.due = now + 1
            if g.party and g.party.kind == "quiz":
                self.due = now + 9
            if g.phase == "PLAYING":
                self.due = now + 6
        if (
            g.phase == "WAITING"
            and g.party
            and g.party.kind == "liar"
            and len(g.players) < 3
        ):
            self.actor.roster("3", True)
        g.names = {
            u: "플레이어" if u == "1" else "가상 " + chr(63 + int(u)) for u in g.players
        }
        bots = g.players[1:]
        if g.reading and g.phase == "WAITING":
            g.ready.update(g.players)
        if not g.party and g.phase in ("WAITING", "ROUND_PREPARING"):
            for u in bots:
                if u in g.ready:
                    continue
                if g.phase == "WAITING":
                    g.command(u, "player.ready", {"ready": True})
                elif g.phase == "ROUND_PREPARING" and g.confirmed:
                    g.command(u, "word.submit", {"auto": True, "confirmed": True})
                self.actor.sequence += 1
        if now < self.due:
            return
        if g.phase == "PARTY":
            d = g.party
            if g.reading:
                if d.reader in bots:
                    if d.stage == "place":
                        g.command(
                            d.reader,
                            "party.place",
                            {"position": g.rng.randrange(len(d.cards) + 1)},
                        )
                    elif d.stage == "read":
                        d.resolve(g, len(d.cards) < 5)
                    else:
                        g.command(d.reader, "party.draw", {})
                    self.actor.sequence += 1
                return
            if d.public.get("guessing"):
                if d.liar in bots:
                    g.command(d.liar, "party.answer", {"value": "모르겠어요"})
                    self.actor.sequence += 1
            elif d.kind == "quiz":
                if "answer" not in d.public:
                    g.command(
                        g.rng.choice(bots), "party.answer", {"value": d.answers[0]}
                    )
                    self.actor.sequence += 1
            else:
                for u in bots:
                    if u not in d.votes:
                        choices = (
                            ["0", "1"]
                            if d.kind == "balance"
                            else [p for p in g.players if p != u]
                        )
                        g.command(u, "party.vote", {"value": g.rng.choice(choices)})
                        self.actor.sequence += 1
                        self.due = now + 0.65
                        break
        elif g.phase == "PLAYING":
            self.due = now + 8
            active = [u for u in bots if u not in g.out]
            if active:
                self.hit(g.rng.choice(active))

    def hit(self, u):
        g = self.g
        if g.phase != "PLAYING" or u not in g.players or u in g.out:
            raise ValueError
        current = g.versions[u][-1]
        now = g.now()
        start = max(g.start, current["start"], now - 0.5)
        if start >= now:
            raise ValueError
        g.speech_result(
            g.round_id,
            u,
            len(g.versions[u]),
            uuid4().hex,
            start,
            now,
            current["word"],
            epoch=g.epoch,
        )
        self.actor.sequence += 1
        g.effects.clear()

    def snapshot(self):
        self.step()
        state = self.actor.snapshot("1")
        for player in state["players"]:
            player["name"] = self.g.names[player["id"]]
        return state

    def send(self, cmd):
        self.step()
        kind = cmd["type"]
        g = self.g
        if kind == "game.transfer_host":
            raise ValueError
        if kind in ("demo.question", "demo.word"):
            return {
                "type": kind,
                "value": g.suggest(
                    "1", kind == "demo.question", cmd["payload"].get("question")
                ),
            }
        if (
            kind == "demo.read"
            and g.reading
            and g.phase == "PARTY"
            and g.party.stage == "read"
            and g.party.reader == "1"
        ):
            if cmd["round_id"] != g.round_id or cmd["game_id"] != g.id:
                raise ValueError
            g.party.resolve(g, cmd["payload"]["passed"] is True)
            self.actor.sequence += 1
            return self.snapshot()
        if kind == "demo.hit":
            if cmd["game_id"] != g.id or cmd["round_id"] != g.round_id:
                raise ValueError
            self.hit(cmd["payload"]["player_id"])
            return self.snapshot()
        return self.actor.send("1", cmd)
