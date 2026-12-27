"""Read-only Discord checks. Never echo credentials or response bodies."""

from pathlib import Path

import httpx


def check():
    env = {}
    for line in Path(".env").read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        env[key.strip()] = value.strip().strip("'\"")
    guild = env["DISCORD_GUILD_ID"]
    channel = env["DISCORD_VOICE_CHANNEL_ID"]
    if not guild.isdecimal() or not channel.isdecimal():
        return "Invalid IDs"
    with httpx.Client(
        base_url="https://discord.com/api/v10/",
        trust_env=False,
        headers={"Authorization": "Bot " + env["DISCORD_BOT_TOKEN"]},
    ) as client:

        def get(path):
            response = client.get(path)
            response.raise_for_status()
            return response.json()

        bot = get("users/@me")
        if not bot.get("bot") or bot["id"] != env["DISCORD_CLIENT_ID"]:
            return "Application mismatch"
        print("Bot PASS")
        ch = get("channels/" + channel)
        if ch.get("guild_id") != guild or ch["type"] != 2:
            return "Wrong guild or channel type"
        print("Voice channel PASS")
        roles = get(f"guilds/{guild}/members/{bot['id']}")["roles"]
        bits = 0
        for role in get(f"guilds/{guild}/roles"):
            if role["id"] in [guild, *roles]:
                bits |= int(role["permissions"])
        if bits & 8:
            return "Administrator granted - review"
        for ids in ([guild], roles, [bot["id"]]):
            deny = allow = 0
            for entry in ch["permission_overwrites"]:
                if entry["id"] in ids:
                    deny |= int(entry["deny"])
                    allow |= int(entry["allow"])
            bits = (bits & ~deny) | allow
        missing = [
            name
            for bit, name in [
                (10, "view"),
                (11, "send"),
                (20, "connect"),
                (21, "speak"),
                (22, "mute"),
            ]
            if not bits & (1 << bit)
        ]
        return "Missing " + ",".join(missing) if missing else "Permission bits PASS"


if __name__ == "__main__":
    try:
        print(check())
    except httpx.HTTPStatusError as exc:
        print("Discord HTTP", exc.response.status_code)
    except (httpx.HTTPError, OSError, ValueError, KeyError) as exc:
        print(type(exc).__name__)
