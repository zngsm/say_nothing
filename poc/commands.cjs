const commands = {
  "게임": "쟈스민 게임 목록을 열고 친구들과 플레이합니다",
  "금칙어": "현재 음성 채널의 게임 참여 버튼을 공유합니다",
  "상태": "이 음성 채널의 게임과 음성 사용 상태를 확인합니다",
  "종료": "방장이 현재 게임을 종료합니다",
  "도움말": "금칙어 게임 규칙과 참여 방법을 확인합니다",
  "도움": "금칙어 게임을 처음 시작하는 방법부터 모드별 규칙과 종료 방법까지 안내합니다",
};
module.exports = commands;

if (require.main === module) {
  const {REST, Routes} = require("discord.js");
  const env = require("node:util").parseEnv(require("node:fs").readFileSync("../.env","utf8"));
  const api = new REST().setToken(env.DISCORD_BOT_TOKEN);
  async function sync(){
    const route = Routes.applicationCommands(env.DISCORD_CLIENT_ID);
    const list = await api.get(route);
    for (const [name,description] of Object.entries(commands)){
      const found = list.find(c=>c.type===1 && c.name===name);
      if (found){
        console.log(name, found.description===description && found.contexts?.join()==="0" ? "OK":"conflict");
      } else if (process.argv.includes("--register")){
        await api.post(route,{body:{name,description,type:1,contexts:[0],integration_types:[0]}});
        console.log(name,"created");
      } else console.log(name,"missing");
    }
  }
  sync().catch(e=>{console.error("registration error",e.status,e.code);process.exitCode=1});
}
