"""Optional local counters. Only fixed vocabulary entries can be persisted."""

import sqlite3

from backend.korean import habit_matches
from backend.topics import COMMON, TOPICS

VOCAB = frozenset(COMMON).union(*(words.split() for _, words in TOPICS))


class Habits:
    def __init__(self, path, guild):
        self.guild = guild
        self.db = sqlite3.connect(path, timeout=0.05)
        self.db.executescript("""
            PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS preferences(
                guild TEXT, user TEXT, PRIMARY KEY(guild,user));
            CREATE TABLE IF NOT EXISTS counts(
                guild TEXT, user TEXT, word TEXT, n INTEGER,
                PRIMARY KEY(guild,user,word));
        """)

    def load(self, user):
        key = self.guild, user
        if not self.db.execute(
            "SELECT 1 FROM preferences WHERE guild=? AND user=?", key
        ).fetchone():
            return None
        return {
            w: n
            for w, n in self.db.execute(
                "SELECT word,n FROM counts WHERE guild=? AND user=?", key
            )
            if w in VOCAB
        }

    def preference(self, user, enabled):
        key = self.guild, user
        with self.db:
            if enabled:
                self.db.execute("INSERT OR IGNORE INTO preferences VALUES (?,?)", key)
            else:
                self.db.execute("DELETE FROM preferences WHERE guild=? AND user=?", key)
                self.db.execute("DELETE FROM counts WHERE guild=? AND user=?", key)
        return self.load(user)

    def observe(self, user, counts, text):
        if counts is None or not text:
            return
        words = [w for w in VOCAB if habit_matches(w, text)]
        if not words:
            return
        try:
            with self.db:
                self.db.executemany(
                    """INSERT INTO counts VALUES (?,?,?,1)
                    ON CONFLICT(guild,user,word) DO UPDATE SET n=n+1""",
                    [(self.guild, user, w) for w in words],
                )
        except sqlite3.Error:
            # Missing a sample must never disrupt voice moderation.
            return
        for w in words:
            counts[w] = counts.get(w, 0) + 1
