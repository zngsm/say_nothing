const { Client, GatewayIntentBits: I } = require("discord.js");
const { joinVoiceChannel, entersState } = require("@discordjs/voice");
const Opus = require("opusscript");
const live = process.argv.includes("--local-stt");
const frames = [[], []], timers = [], ends = [];
function flush(i) {
  clearTimeout(timers[i]);
  const data = Buffer.concat(frames[i]);
  frames[i] = [];
  if (data.length < 38400) return;
  const h = Buffer.alloc(13);
  h[0] = i;
  h.writeUInt32LE(data.length,1);
  h.writeDoubleLE(ends[i],5);
  if (process.stdout.writableLength > 3000000) return stop("overload");
  process.stdout.write(Buffer.concat([h,data]));
}
if(live) console.log=console.error;
const env = require("node:util").parseEnv(
  require("fs").readFileSync("../.env", "utf8"),
);
const client = new Client({ intents: [I.Guilds, I.GuildVoiceStates] });
let vc,
  done = false;
function stop(reason) {
  if (done) return;
  done = true;
  timers.forEach(clearTimeout);
  console.log(reason);
  try {
    vc?.destroy();
  } catch {}
  client.destroy();
  setTimeout(() => process.exit(reason === "complete" ? 0 : 1), 300);
}
process.on("uncaughtException", (e) => stop("error " + e.name));
process.on("unhandledRejection", (e) => stop("rejection " + e?.name));
setTimeout(() => stop("timeout"), 65000);
async function main() {
  await client.login(env.DISCORD_BOT_TOKEN);
  if (!client.isReady())
    await new Promise((r) => client.once("clientReady", r));
  const guild = client.guilds.cache.get(env.DISCORD_GUILD_ID);
  const channelId = env.DISCORD_VOICE_CHANNEL_ID;
  const members = () =>
    [...guild.voiceStates.cache.values()].filter(
      (v) => v.channelId === channelId && v.id !== client.user.id,
    );
  const people = members();
  console.log("participants", people.length);
  if (people.length !== 2 || people.some((v) => !v.member || v.member.user.bot))
    return stop("roster");
  const ids = people.map((v) => v.id);
  client.on("voiceStateUpdate", () => {
    if (members().length !== 2 || members().some((v) => !ids.includes(v.id)))
      stop("membership changed");
  });
  vc = joinVoiceChannel({
    channelId,
    guildId: guild.id,
    adapterCreator: guild.voiceAdapterCreator,
    selfDeaf: false,
    selfMute: true,
    daveEncryption: true,
  });
  vc.on("error", (e) => stop("voice " + e.name));
  await entersState(vc, "ready", 18000);
  const version = () => vc.state.networking?.state.dave?.protocolVersion;
  console.log("DAVE", version());
  if (!version()) return stop("no DAVE");
  await new Promise((r) => setTimeout(r, 2000));
  const counts = [0, 0],
    last = [0, 0];
  let overlap = 0;
  ids.forEach((id, i) => {
    const decoder = new Opus(48000, 2, Opus.Application.AUDIO);
    const stream = vc.receiver.subscribe(id);
    stream.on("error", () => stop("stream error"));
    stream.on("data", (packet) => {
      if (done || !version()) return;
      const pcm = decoder.decode(packet);
      let peak = 0;
      for (let j = 0; j < pcm.length; j += 2)
        peak = Math.max(peak, Math.abs(pcm.readInt16LE(j)));
      if(live && (peak>=400 || frames[i].length)){
        frames[i].push(pcm);
        if(peak>=400){
          ends[i]=Date.now();
          clearTimeout(timers[i]);
          timers[i]=setTimeout(()=>flush(i),500);
        }
        if(frames[i].length>=200)flush(i);
      }
      if (peak < 400) return;
      counts[i]++;
      last[i] = Date.now();
      if (i === 1 && last[1] - last[0] < 50) overlap++;
    });
  });
  console.log("ready");
  setTimeout(() => {
    if(live) frames.forEach((_,i)=>flush(i));
    console.log({ counts, overlap });
    stop("complete");
  }, live ? 45000 : 30000);
}
main();
