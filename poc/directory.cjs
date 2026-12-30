// Gateway metadata only. Never subscribe to audio here.
const {Client, GatewayIntentBits, ChannelType} = require("discord.js");
const {createInterface} = require("node:readline");
const {parseEnv} = require("node:util");
const env = parseEnv(require("node:fs").readFileSync("../.env","utf8"));
const client = new Client({intents:[GatewayIntentBits.Guilds,GatewayIntentBits.GuildVoiceStates]});
const lines = createInterface({input:process.stdin});
function stop(){client.destroy(); process.exit(1)}
process.on("uncaughtException",stop);
process.on("unhandledRejection",stop);
lines.on("close",stop);
const commands = require("./commands.cjs");
const guide = require("../frontend/rules.json");
const help = [
  "## 🎲 ZASMINE · 쟈스민 게임센터\n금칙어 게임, 라이어·바보라이어, 지목, 밸런스, 발음 게임, 팀 만들기, 사다리타기, 행운의 룰렛을 즐겨 보세요.",
  "**처음 시작하기**\n1. 친구들과 같은 일반 음성 채널에서 **/게임**을 입력하세요.\n2. 각자 **게임 참여하기** → 게임 선택 → Discord 로그인 순서로 진행하세요. 대기실 입장 순서로 첫 사람이 방장이 돼요.\n3. 모두 모이면 방장이 **시작**을 누르세요. 금칙어와 발음 게임은 모두 음성 인식에 동의하고 **준비**해야 해요. 게임을 마친 뒤 방장이 다른 게임으로 바꿀 수 있어요.",
  "**/금칙어 · 첫 라운드**",
  guide.common,
  ...Object.values(guide.modes).map(m=> "**"+m.title+"**\n• "+m.rules.join("\n• ")),
  guide.timed,
  "**진행과 종료**\n**/상태**로 진행 상황을 확인하세요. 방장은 웹에서 방장을 넘기거나 **/종료**로 게임을 끝낼 수 있어요. 내기 결과는 종료 후 웹에서 확인하세요.",
  "웹을 닫아도 음성 인식은 계속돼요. 멈추려면 웹에서 동의를 철회하거나 음성 채널을 나가세요. 원음과 전체 대화문은 저장하지 않아요."
].join("\n\n");
const pending = new Map();
async function interact(i){
  if(!i.isChatInputCommand() || !i.inGuild() || !Object.hasOwn(commands,i.commandName)) return;
  await i.deferReply({flags:64});
  if(i.commandName==="도움말" || i.commandName==="도움")
    return i.editReply(help);
  const voice=i.guild?.voiceStates.cache.get(i.user.id)?.channel;
  if(voice?.type!==ChannelType.GuildVoice)
    return i.editReply("이 서버의 일반 음성 채널에 먼저 들어가 주세요.");
  const result=await new Promise(resolve=>{
    const timer=setTimeout(()=>{pending.delete(i.id);resolve(null)},20000);
    pending.set(i.id,r=>{clearTimeout(timer);resolve(r)});
    process.stdout.write(JSON.stringify({id:i.id,args:[i.commandName,i.user.id,i.guildId,voice.id]})+"\n");
  });
  if(!result)return i.editReply("처리 결과를 확인하지 못했어요. /상태로 확인해 주세요.");
  const [message,invite,resume]=result;
  if(resume)return i.editReply({content:message,allowedMentions:{parse:[]},
    components:[{type:1,components:[{type:2,style:5,label:"내 자리로 돌아가기",url:env.PUBLIC_BASE_URL}]}]});
  if(!invite)return i.editReply(message);
  await i.editReply("참여 버튼을 공유하고 있어요.");
  try {
    await i.followUp({
      content:(i.commandName==="게임"?"🎲 **쟈스민 게임센터**":"🎉 **DON'T SAY IT!**")+"\n"+message+"\n같은 음성 채널에서 참여해 주세요. 첫 웹 참가자가 방장이 됩니다.",
      allowedMentions:{parse:[]},
      components:[{type:1,components:[{type:2,style:5,label:"게임 참여하기",url:env.PUBLIC_BASE_URL}]}]
    });
    await i.editReply("참여 버튼을 공유했어요.");
  } catch {
    await i.editReply("참여 버튼 공유를 확인하지 못했어요.");
  }
}
client.once("clientReady",()=>{
  require("./guild_commands.cjs").registerGuilds(client);
  lines.on("line",uid=>{
    if(uid.startsWith("[")){
      const [id,result]=JSON.parse(uid);
      pending.get(id)?.(result);
      pending.delete(id);
      return;
    }
    if (!client.isReady()) return process.stdout.write("null\n");
    const locations=[];
    for (const guild of client.guilds.cache.values()){
      if(!guild.available)continue;
      const channel=guild.voiceStates.cache.get(uid)?.channel;
      if(channel?.type===ChannelType.GuildVoice &&
         channel.permissionsFor(guild.members.me)?.has(["ViewChannel","Connect"]))
        locations.push([guild.id,channel.id]);
    }
    process.stdout.write(JSON.stringify(locations)+"\n");
  });
  process.stdout.write("ready\n");
  client.on("interactionCreate",i=>interact(i).catch(()=>{}));
});
client.login(env.DISCORD_BOT_TOKEN);
