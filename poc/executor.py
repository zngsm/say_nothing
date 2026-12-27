"""Offline adapter harness. Never retries ambiguous writes."""

import sqlite3

from backend.ledger import Ledger


class Effects:
    def __init__(self, ledger: Ledger, port, guild, channel):
        self.ledger, self.port, self.guild, self.channel = ledger, port, guild, channel

    def flush(self, game):
        while game.effects:
            action, user = game.effects[0]
            if game.settings.mode != "survival":
                raise ValueError
            try:
                if action == "mute":
                    # A stop or reversal supersedes an unsent apply. Restore still
                    # reconciles an earlier interrupted request against the ledger.
                    if ("restore", user) in game.effects:
                        game.effects.pop(0)
                        continue
                    self.ledger.apply(
                        self.port, self.guild, user, self.channel, game.id, "survival"
                    )
                elif action == "restore":
                    if not self.ledger.recover(self.port, game.id, user):
                        raise OSError("RESTORE_REQUIRED")
                else:
                    raise ValueError
            except (OSError, sqlite3.Error):
                if game.phase == "PLAYING":
                    game.command(game.host, "game.pause", {})
                return False
            game.effects.pop(0)
        return True
