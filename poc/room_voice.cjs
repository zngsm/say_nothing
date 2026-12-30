// Only subscribe to an explicitly consented roster received on the parent pipe.
const { Client, GatewayIntentBits: I, Routes } = require("discord.js");
const Moderation = require("./moderation.cjs");
const SoundQueue = require("./sounds.cjs");
let sounds,
  finish = false;
const { joinVoiceChannel, entersState } = require("@discordjs/voice");
const Opus = require("opusscript");
const Framer = require("./frames.cjs");
const framers = [];
const env = require("node:util").parseEnv(
  require("fs").readFileSync("../.env", "utf8"),
);
const client = new Client({
  intents: [I.Guilds, I.GuildVoiceStates],
  rest: { timeout: 4000, retries: 0 },
});
let moderation,
  config,
  pending = Promise.resolve();
const lines = require("node:readline").createInterface({
  input: process.stdin,
});
let vc,
  ids,
  versions = [],
  buffers = [],
  closing = false;
async function stop() {
  if (closing) return;
  closing = true;
  await pending.catch(() => {});
  if (moderation) await moderation.shutdown().catch(() => {});
  if (finish) await new Promise((r) => setTimeout(r, 1700));
  try {
    vc?.destroy();
  } catch {}
  client.destroy();
  process.exit(1);
}
process.on("uncaughtException", stop);
process.on("unhandledRejection", stop);
lines.on("close", stop);
function reset(i) {
  clearTimeout(buffers[i]?.timer);
  buffers[i] = { frames: [], times: [], speech: [] };
}
function flush(i, continuous = false) {
  const b = buffers[i];
  reset(i);
  if (continuous && !config.reading) {
    const next = buffers[i];
    next.frames = Framer.carry(b.frames);
    if (next.frames.length) next.times = b.times.slice(-next.frames.length);
    next.timer = setTimeout(() => {
      if (!next.speech.length) reset(i);
    }, 500);
  }
  if (closing || !versions[i] || b.speech.length < 10) return;
  const raw = Buffer.concat(b.frames);
  // Reading turns use the first audible timestamp as well as the last.
  const h = Buffer.alloc(config.reading ? 27 : 19);
  if (config.reading) h.writeDoubleLE(b.speech[0], 19);
  h.writeUInt8(i, 0);
  h.writeUInt32LE(versions[i], 1);
  h.writeDoubleLE(b.speech.at(-1), 5);
  h.writeUInt16LE(b.speech.length, 13);
  h.writeUInt32LE(raw.length, 15);
  if (process.stdout.writableLength > 3000000) return stop();
  process.stdout.write(Buffer.concat([h, raw]));
}
async function start() {
  const minimum = config.reading || process.env.DSI_DUO_TEST === "1" ? 2 : 3;
  if (ids.length < minimum || ids.length > 10 || new Set(ids).size !== ids.length)
    return stop();
  await client.login(env.DISCORD_BOT_TOKEN);
  if (!client.isReady())
    await new Promise((r) => client.once("clientReady", r));
  const [guildId, channelId] = config.location ?? [env.DISCORD_GUILD_ID, env.DISCORD_VOICE_CHANNEL_ID];
  const guild = client.guilds.cache.get(guildId);
  if (!guild || !guild.channels.cache.has(channelId)) return stop();
  const valid = () =>
    ids.every((id) => {
      const v = guild.voiceStates.cache.get(id);
      return v?.channelId === channelId && v.member && !v.member.user.bot;
    });
  if (!valid()) return stop();
  if (config.mode === "survival") {
    const port = {
      can(id) {
        const v = guild.voiceStates.cache.get(id);
        return (
          !closing &&
          v?.channelId === channelId &&
          v.serverMute === false &&
          Moderation.eligible(v.member) &&
          guild.channels.cache
            .get(channelId)
            .permissionsFor(guild.members.me)
            .has("MuteMembers")
        );
      },
      async current(id) {
        const s = await client.rest.get(Routes.guildVoiceState(guild.id, id));
        if (s.channel_id !== channelId || s.user_id !== id) throw Error();
        return s.mute;
      },
      async set(id, muted, key) {
        if (muted && !this.can(id)) throw Error();
        await client.rest.patch(Routes.guildMember(guild.id, id), {
          body: { mute: muted },
          reason: "Game " + key,
        });
      },
    };
    if (!ids.every((id) => port.can(id))) {
      process.stdout.write("NO");
      return stop();
    }
    moderation = new Moderation(
      require("node:path").join(process.env.DSI_STATE_DIR || "..", "mute.sqlite"),
      port,
      guild.id,
      channelId,
      config.game,
      ids,
    );
  }
  client.on("voiceStateUpdate", (a, b) => {
    if (b.guild.id !== guild.id) return;
    moderation?.changed(b.id, a, b);
    if (moderation?.owned.get(b.id)?.ambiguous) void stop();
    if (!valid()) stop();
  });
  client.on("shardDisconnect", () => {
    if (moderation)
      for (const op of moderation.owned.values()) op.ambiguous = true;
    void stop();
  });
  vc = joinVoiceChannel({
    channelId,
    guildId: guild.id,
    adapterCreator: guild.voiceAdapterCreator,
    selfDeaf: false,
    selfMute: false,
    daveEncryption: true,
  });
  vc.on("error", stop);
  await entersState(vc, "ready", 18000);
  await new Promise((r) => setTimeout(r, 2000));
  const encrypted = () => vc.state.networking?.state.dave?.protocolVersion > 0;
  if (!encrypted() || !valid()) return stop();
  vc.on("stateChange", (_, s) => {
    if (s.status !== "ready") stop();
  });
  ids.forEach((id, i) => {
    reset(i);
    framers[i] = new Framer();
    const decoder = new Opus(48000, 2, Opus.Application.AUDIO);
    const stream = vc.receiver.subscribe(id);
    stream.on("error", stop);
    stream.on("data", (packet) => {
      if (closing || !versions[i] || moderation?.owned.has(id)) return;
      if (!encrypted() || !valid()) return stop();
      framers[i].push(decoder.decode(packet), frame);
    });
    function frame(pcm) {
      const b = buffers[i];
      const now = Date.now();
      b.times.push(now);
      if (Framer.audible(pcm)) {
        b.speech.push(now);
        clearTimeout(b.timer);
        b.timer = setTimeout(() => flush(i), config.reading ? 800 : 500);
      }
      b.frames.push(Buffer.from(pcm));
      if (!b.speech.length && b.frames.length > 15) {
        b.frames.shift();
        b.times.shift();
      }
      if (b.frames.length >= 200) flush(i, true);
    }
  });
  sounds = new SoundQueue(vc, () => {
    const h = Buffer.alloc(19);
    h[0] = 254;
    process.stdout.write(h);
  });
  process.stdout.write("OK");
  if (config.mode === "bet") {
    function reportMuted() {
      const mask = ids.reduce((bits, id, seat) => {
        const state = guild.voiceStates.cache.get(id);
        return state?.selfMute || state?.serverMute || state?.suppress
          ? bits | (1 << seat) : bits;
      }, 0);
      const header = Buffer.alloc(19);
      header[0] = 253;
      header.writeUInt32LE(mask, 1);
      process.stdout.write(header);
    }
    reportMuted();
    client.on("voiceStateUpdate", (_, state) => {
      if (!closing && state.guild.id === guild.id && ids.includes(state.id))
        reportMuted();
    });
  }
}
lines.on("line", (line) => {
  const data = JSON.parse(line);
  if (!ids) {
    config = data;
    ids = data.ids;
    start();
    return;
  }
  if (closing) return;
  if (data.sound) {
    finish = data.sound === "finish";
    sounds.enqueue(data.sound, Buffer.from(data.mono, "base64"));
    return;
  }
  if (data.effect) {
    pending = pending.then(async () => {
      if (closing || !moderation) return;
      const id = ids[data.seat];
      if (data.effect === "mute") await moderation.apply(id);
      else if (data.effect === "restore") await moderation.restore(id);
      else throw Error();
      const ack = Buffer.alloc(19);
      ack[0] = 255;
      ack.writeUInt32LE(data.seat, 1);
      process.stdout.write(ack);
    });
    pending.catch(() => void stop());
    return;
  }
  if (Number.isFinite(data.cutMs)) {
    ids.forEach((_, i) => {
      if (versions[i]) {
        Framer.trimAt(buffers[i], data.cutMs);
        flush(i);
      }
      framers[i] = new Framer();
    });
    versions = [];
    return;
  }
  ids.forEach((_, i) => {
    if (!data.length && versions[i]) flush(i);
    if (versions[i] !== data[i]) {
      reset(i);
      framers[i] = new Framer();
    }
  });
  versions = data;
});
