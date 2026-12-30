const test = require("node:test");
const assert = require("node:assert/strict");
const {EventEmitter} = require("node:events");
const fs = require("node:fs");
const vm = require("node:vm");

test("only approved invites publish a link, with no identity in URL", async () => {
  const lines=new EventEmitter(), client=new EventEmitter();
  client.login=()=>{};
  const sent=[], replies=[];
  let resume=false;
  const url="https://voice.example";
  const context={
    require: id=>({
      "discord.js":{Client:class {constructor(){return client}},GatewayIntentBits:{},ChannelType:{GuildVoice:2}},
      "node:readline":{createInterface:()=>lines},
      "node:util":{parseEnv:()=>({PUBLIC_BASE_URL:url})},
      "node:fs":{readFileSync:()=>""},
      "./commands.cjs":require("./commands.cjs"),
      "./guild_commands.cjs":require("./guild_commands.cjs"),
      "../frontend/rules.json":require("../frontend/rules.json"),
    })[id],
    process:{on(){},stdout:{write(line){
      if(line.trim()==="ready")return;
      const {id,args}=JSON.parse(line);
      assert.deepEqual(args.slice(1),["1","2","3"]);
      lines.emit("line",JSON.stringify([id,resume?["state",false,true]:["state",["금칙어","게임"].includes(args[0])]]));
    }}},setTimeout,clearTimeout
  };
  vm.runInNewContext(fs.readFileSync(__dirname+"/directory.cjs","utf8"),context);
  client.guilds = {cache:new Map()};
  client.emit("clientReady");
  const i={id:"4",user:{id:"1"},guildId:"2",isChatInputCommand:()=>true,inGuild:()=>true,
    guild:{voiceStates:{cache:new Map([["1",{channel:{type:2,id:"3"}}]])}},
    deferReply:({flags})=>assert.equal(flags,64),editReply:r=>replies.push(r),followUp:r=>sent.push(r)};
  for(const commandName of ["도움말","상태","종료","금칙어"])await context.interact({...i,commandName});
  assert.equal(sent.length,1);
  assert.ok(replies[0].length <= 2000);
  for(const label of ["서바이벌","점수 경쟁","내기 모드","18초"]) assert.ok(replies[0].includes(label));
  assert.equal(sent[0].components[0].components[0].url,url);
  await context.interact({...i,commandName:"게임"});
  assert.match(sent[1].content,/쟈스민 게임센터/);
  resume=true;
  await context.interact({...i,commandName:"게임"});
  assert.equal(sent.length,2);
  assert.equal(replies.at(-1).components[0].components[0].label,"내 자리로 돌아가기");
  resume=false;
  i.guild.voiceStates.cache.clear();
  await context.interact({...i,commandName:"도움"});
  assert.equal(replies.at(-1), replies[0]);
  for (const step of ["/금칙어","게임 참여하기","대기실 입장","준비","시작","/종료","동의를 철회"])
    assert.ok(replies.at(-1).includes(step));
  await context.interact({...i,commandName:"금칙어"});
  assert.match(replies.at(-1),/음성 채널/);
  assert.equal(sent.length,2);
});

test("register missing guild commands at startup and when installed", async () => {
  const {registerGuilds}=require("./guild_commands.cjs");
  const commands=require("./commands.cjs");
  const client=new EventEmitter();
  const initial={id:"11",available:true};
  const added={id:"12",available:true};
  const records=new Map();
  const preserved={type:1,name:Object.keys(commands)[0],description:"custom"};
  const writes=[];
  client.user={id:"1"};
  client.guilds={cache:new Map([[initial.id,initial]])};
  client.rest={
    async get(path){
      if(!records.has(path)) records.set(path,path.includes("/11/")?[preserved]:[]);
      return records.get(path);
    },
    async post(path,{body}){writes.push(body);records.get(path).push(body)}
  };
  await registerGuilds(client);
  assert.equal(writes.length,Object.keys(commands).length-1);
  assert.equal([...records.values()][0][0],preserved);
  client.guilds.cache.set(added.id,added);
  client.emit("guildCreate",added);
  client.emit("guildAvailable",added);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(writes.length,2*Object.keys(commands).length-1);
  client.emit("guildAvailable",added);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(writes.length,2*Object.keys(commands).length-1);
});
