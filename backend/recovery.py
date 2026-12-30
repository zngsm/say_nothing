"""After a restart only the latest documented mute change can establish ownership."""

import httpx

from backend.ledger import Ledger


def owned(entries, uid, bot, key):
    for item in entries:
        if item.get("target_id") != uid:
            continue
        if not item.get("changes"):
            return False
        for change in item["changes"]:
            if change.get("key") == "mute":
                return (
                    item.get("user_id") == bot
                    and item.get("reason") == "Game " + key
                    and change.get("new_value") is True
                )
    return False


async def reconcile(
    env, transport=None, path="mute.sqlite", *, all_guilds=False, channel=None
):
    ledger = Ledger(path)
    try:
        pending = ledger.pending()
        if not pending:
            return set()
        async with httpx.AsyncClient(
            base_url="https://discord.com/api/v10/",
            headers={"Authorization": "Bot " + env["DISCORD_BOT_TOKEN"]},
            transport=transport,
            timeout=4,
            trust_env=False,
        ) as api:
            for key, g, u, c, _, _state in pending:
                if (not all_guilds and g != env["DISCORD_GUILD_ID"]) or (
                    channel is not None and c != channel
                ):
                    continue
                ledger.mark(key, "RESTORE_REQUIRED")
                try:
                    url = f"guilds/{g}/voice-states/{u}"
                    state = (await api.get(url)).raise_for_status().json()
                    if state.get("channel_id") != c:
                        continue
                    if state.get("mute") is True:
                        entries = (
                            (
                                await api.get(
                                    f"guilds/{g}/audit-logs?action_type=24&limit=100"
                                )
                            )
                            .raise_for_status()
                            .json()["audit_log_entries"]
                        )
                        if not owned(entries, u, env["DISCORD_CLIENT_ID"], key):
                            continue
                        again = (await api.get(url)).raise_for_status().json()
                        if (
                            again.get("channel_id") != c
                            or again.get("mute") is not True
                        ):
                            continue
                        ledger.mark(key, "PENDING_RESTORE")
                        (
                            await api.patch(
                                f"guilds/{g}/members/{u}",
                                json={"mute": False},
                                headers={"X-Audit-Log-Reason": "Recovery-" + key},
                            )
                        ).raise_for_status()
                        state = (await api.get(url)).raise_for_status().json()
                    if state.get("mute") is False:
                        ledger.mark(key, "RESTORED")
                except (
                    httpx.HTTPError,
                    KeyError,
                    ValueError,
                    TypeError,
                    AttributeError,
                ):
                    ledger.mark(key, "RESTORE_REQUIRED")
        return {
            row[2]
            for row in ledger.pending()
            if (all_guilds or row[1] == env["DISCORD_GUILD_ID"])
            and (channel is None or row[3] == channel)
        }
    finally:
        ledger.db.close()
