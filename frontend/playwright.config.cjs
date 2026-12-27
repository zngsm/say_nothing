module.exports = {
  use: { channel: "msedge" },
  timeout: 45000,
  webServer: {
    command: "cmd.exe /c ..\\start-demo.bat",
    url: "http://127.0.0.1:8765",
    timeout: 15000,
  },
};
