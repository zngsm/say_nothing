const { Client, GatewayIntentBits: I, Routes } = require("discord.js");
const { DatabaseSync } = require("node:sqlite");
const { randomUUID } = require("node:crypto");
const { setTimeout: wait } = require("node:timers/promises");
const env = require("node:util").parseEnv(
  require("node:fs").readFileSync(".env", "utf8"),
);
const client = new Client({
  intents: [I.Guilds, I.GuildVoiceStates],
  rest: { retries: 0, timeout: 5000 },
});
const db = new DatabaseSync("mute.sqlite");
const key = randomUUID();
const channel = env.DISCORD_VOICE_CHANNEL_ID;
const guild = env.DISCORD_GUILD_ID;
function mark(state) {
  db.prepare(
    "UPDATE mute_operations SET state=?,updated=unixepoch() WHERE id=?",
  ).run(state, key);
}
async function run() {
  const name = process.argv[2];
  if (!name || process.argv[3] !== "--consented") throw Error();
  await client.login(env.DISCORD_BOT_TOKEN);
  if (!client.isReady())
    await new Promise((r) => client.once("clientReady", r));
  const g = client.guilds.cache.get(guild);
  const matches = [...g.voiceStates.cache.values()].filter(
    (v) => v.channelId === channel && v.member?.displayName === name,
  );
  if (matches.length !== 1) throw Error();
  const member = matches[0].member;
  if (
    !require("./moderation.cjs").eligible(member) ||
    !g.channels.cache
      .get(channel)
      .permissionsFor(g.members.me)
      .has("MuteMembers")
  )
    throw Error();
  const id = member.id;
  const current = async () => {
    const state = await client.rest.get(Routes.guildVoiceState(guild, id));
    if (state.channel_id !== channel || state.user_id !== id) throw Error();
    return state.mute;
  };
  let changed = false,
    seen = false,
    restoring = false;
  client.on("shardDisconnect", () => (changed = true));
  client.on("voiceStateUpdate", (a, b) => {
    if (b.guild.id !== guild || b.id !== id) return;
    if (b.channelId !== channel || a.channelId !== channel) changed = true;
    if (a.serverMute !== b.serverMute) {
      if (restoring && !b.serverMute) return;
      if (seen || !b.serverMute || restoring) changed = true;
      seen = true;
    }
  });
  if ((await current()) !== false || changed || seen) throw Error();
  db.prepare(
    "INSERT INTO mute_operations(id,guild,user,channel,game,prior_mute,state) VALUES(?,?,?,?,?,0,'PENDING_APPLY')",
  ).run(key, guild, id, channel, "probe-" + key);
  let applied = false,
    verified = false;
  try {
    await member.voice.setMute(true, "Voice test " + key);
    applied = true;
    mark("APPLIED");
    verified = (await current()) === true;
    console.log("mute confirmed", verified);
    if (verified) await wait(3000);
  } finally {
    mark("RESTORE_REQUIRED");
    for (let i = 0; i < 3; i++) {
      try {
        const muted = await current();
        if (muted === false && (!applied || restoring || changed)) {
          mark("RESTORED");
          break;
        }
        if (muted === true && applied && !changed) {
          restoring = true;
          mark("PENDING_RESTORE");
          await member.voice.setMute(false, "Restore voice test " + key);
          if ((await current()) === false) {
            mark("RESTORED");
            break;
          }
        }
      } catch {
        mark("RESTORE_REQUIRED");
      }
      await wait(500 * (i + 1));
    }
    const state = db
      .prepare("SELECT state FROM mute_operations WHERE id=?")
      .get(key).state;
    console.log("gateway", seen, "external change", changed, "ledger", state);
    if (state !== "RESTORED" || !verified || !restoring || changed)
      throw Error();
  }
}
run()
  .catch((e) => {
    console.log("check required", Number(e.code) || 0);
    process.exitCode = 1;
  })
  .finally(() => {
    db.close();
    client.destroy();
  });
