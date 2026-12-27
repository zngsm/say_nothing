import sqlite3
from uuid import uuid4


class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS mute_operations(
        id TEXT PRIMARY KEY,guild TEXT,user TEXT,channel TEXT,game TEXT,
        prior_mute INTEGER,state TEXT,created INTEGER DEFAULT(unixepoch()),updated INTEGER DEFAULT(unixepoch()));
        CREATE UNIQUE INDEX IF NOT EXISTS outstanding ON mute_operations(guild,user) WHERE state!='RESTORED';
        """)

    def mark(self, key, state):
        with self.db:
            self.db.execute(
                "UPDATE mute_operations SET state=?, updated=unixepoch() WHERE id=?",
                (state, key),
            )

    def pending(self):
        return self.db.execute(
            "SELECT id,guild,user,channel,game,state FROM mute_operations WHERE state!='RESTORED'"
        ).fetchall()

    def apply(self, port, guild, user, channel, game, mode):
        if mode != "survival":
            return
        if port.current(guild, user, channel) is not False:
            raise PermissionError
        key = uuid4().hex
        with self.db:
            self.db.execute(
                "INSERT INTO mute_operations(id,guild,user,channel,game,prior_mute,state) VALUES(?,?,?,?,?,0,'PENDING_APPLY')",
                (key, guild, user, channel, game),
            )
        try:
            port.set_mute(guild, user, channel, True, key)
        except Exception:
            self.mark(key, "RESTORE_REQUIRED")
            raise
        self.mark(key, "APPLIED")
        return key

    def recover(self, port, game, user=None):
        for key, g, u, c, owner, state in self.pending():
            if owner != game or (user is not None and user != u):
                continue
            try:
                muted = port.current(g, u, c)
                if muted is True and port.confirmed_owner(g, u, c, key) is True:
                    self.mark(key, "PENDING_RESTORE")
                    port.set_mute(g, u, c, False, key)
                    muted = port.current(g, u, c)
                self.mark(key, "RESTORED" if muted is False else "RESTORE_REQUIRED")
            except Exception:  # noqa: BLE001 - isolate adapter faults by operation
                self.mark(key, "RESTORE_REQUIRED")
        return not any(
            row[4] == game and (user is None or user == row[2])
            for row in self.pending()
        )
