"""Seat transitions committed synchronously on the room loop."""

from uuid import uuid4

from backend.party import Party
from backend.pronunciation import Reading


def boundary(g):
    if g.reading:
        return g.party.reader
    if g.party:
        return g.party.public.get("number")
    return g.ordinal


def eligible(g, entry):
    if g.phase == "WAITING":
        return True
    if entry["game"] != g.id:
        return False
    if g.reading:
        return (
            g.phase == "PARTY"
            and g.party.stage == "draw"
            and entry["at"] != boundary(g)
        )
    if g.party:
        return (
            g.phase == "PARTY"
            and g.party.kind in ("pick", "balance")
            and entry["at"] != boundary(g)
            and "counts" not in g.party.public
        )
    if g.settings.mode == "bet":
        return entry["approved"] and g.phase in ("PLAYING", "PAUSED", "ROUND_PREPARING")
    return g.phase == "ROUND_PREPARING" and entry["at"] != g.ordinal


def add(g, u):
    # Validate the word pool before changing any seat.
    instant = not g.party and g.phase in ("PLAYING", "PAUSED")
    if instant:
        used = {v["word"] for words in g.versions.values() for v in words}
        pool = g.weighted_pool(u, "", used)
        if not pool:
            return False
    if g.phase == "ROUND_PREPARING":
        g.round_id = uuid4().hex
        setter = g.order[-1]
        g.ready.discard(setter)
        g.drafts.pop(setter, None)
    g.players.append(u)
    g.order.append(u)
    g.departed.pop(u, None)
    g.score.setdefault(u, 0 if g.party or g.phase == "WAITING" else g.mode.initial)
    if not g.party and g.phase != "WAITING":
        g.previous[u] = set()
        g.carried[u] = []
        g.opening[u] = g.score[u]
        g.attempts[u] = 3
        g.correct[u] = g.cool[u] = g.recognized[u] = 0
        g.speech[u] = []
        g.versions[u] = []
        if instant:
            now = g.now()
            g.versions[u] = [
                {
                    "word": g.rng.choice(pool),
                    "start": now,
                    "end": float("inf"),
                    "hit": False,
                }
            ]
            g.excluded[u] = now - g.start
            g.last_unmute[u] = now
    return True


def depart(g, u, name, online):
    party = g.party
    summary = {}
    if (
        not party
        and len(g.players) <= g.min_players
        and g.phase not in ("WAITING", "FINISHED")
        and g.settings.mode in ("score", "bet")
    ):
        if g.settings.mode == "bet":
            if g.phase in ("PLAYING", "PAUSED", "ROUND_SETTLING"):
                if g.phase != "ROUND_SETTLING":
                    g.cut = g.now()
                g.record_round()
            g.enter("FINISHED", None)
        summary = {
            i: {
                "name": g.names.get(i, g.departed.get(i, i)),
                "score": score,
                **g.bet_results.get(i, {}),
            }
            for i, score in g.score.items()
        }
    index = g.players.index(u)
    setter = g.order[g.order.index(u) - 1]
    g.players.remove(u)
    g.order.remove(u)
    g.ready.discard(u)
    if not g.players:
        return
    if g.host == u:
        g.host = next((i for i in g.players if i in online), g.players[0])
    if g.phase == "WAITING":
        g.score.pop(u)
        return
    g.departed[u] = name
    if g.phase == "FINISHED" and not summary:
        return
    minimum = (3 if party.kind == "liar" else 2) if party else g.min_players
    if len(g.players) < minimum or (party and party.kind == "liar" and party.liar == u):
        g.reset()
        g.previous_scores = summary
        if party:
            g.party = Reading() if party.kind == "pronounce" else Party(party.kind)
        return
    if g.reading:
        if party.reader == u:
            if party.stage in ("read", "retry") and party.position is not None:
                party.cards.pop(party.position)
            party.reader = g.players[index % len(g.players)]
            party.stage = "draw"
            party.pending = party.side = party.position = None
            g.round_id = uuid4().hex
            g.enter("PARTY", None)
        return
    if party:
        if party.kind in ("liar", "pick", "balance") and "counts" not in party.public:
            party.votes = {
                k: v
                for k, v in party.votes.items()
                if k != u and (party.kind == "balance" or v != u)
            }
            party.tally(g)
        return
    if g.phase == "ROUND_PREPARING":
        g.round_id = uuid4().hex
        g.ready.discard(setter)
        g.drafts.pop(setter, None)
        g.drafts.pop(u, None)
        g.carried.pop(u, None)
    if g.settings.mode == "bet" and g.phase in ("PLAYING", "PAUSED", "ROUND_SETTLING"):
        end = g.cut if g.phase == "ROUND_SETTLING" else g.now()
        stats = g.partials.setdefault(
            u, {"seconds": 0, "eligible_seconds": 0, "hits": 0}
        )
        stats["seconds"] += g.spoken(u)
        stats["eligible_seconds"] += max(
            0, g.muted_since.pop(u, end) - g.start - g.excluded[u]
        )
        stats["hits"] += g.count(u)
    if g.settings.mode == "bet":
        g.hits = {k: h for k, h in g.hits.items() if h["player"] != u}
    for hit in g.hits.values():
        if hit["player"] == u and hit["status"] == "pending":
            hit["status"] = "rejected"
    g.input_muted.discard(u)
    g.out.discard(u)
    g.versions.pop(u, None)
    if g.phase == "PLAYING" and len(g.players) - len(g.out) <= 1:
        g.settle()
