const { Routes } = require("discord.js");
const commands = require("./commands.cjs");

// Preserve guild-specific commands and permission overrides.
async function ensureGuildCommands(rest, appId, guildId) {
  const route = Routes.applicationGuildCommands(appId, guildId);
  const existing = await rest.get(route);
  for (const [name, description] of Object.entries(commands)) {
    if (existing.some(c => c.type === 1 && c.name === name)) continue;
    await rest.post(route, { body: { type: 1, name, description } });
  }
}

function registerGuilds(client) {
  const queued = new Set();
  let tail = Promise.resolve();
  function enqueue(guild, attempt = 0) {
    if (!guild.available || queued.has(guild.id)) return;
    queued.add(guild.id);
    tail = tail.then(async () => {
      try {
        if (client.guilds.cache.has(guild.id))
          await ensureGuildCommands(client.rest, client.user.id, guild.id);
      } catch (error) {
        if (attempt < 3 && ![401, 403, 404].includes(error.status))
          setTimeout(() => enqueue(guild, attempt + 1), 15000 * 2 ** attempt).unref();
      } finally {
        queued.delete(guild.id);
      }
    });
    return tail;
  }
  client.on("guildCreate", guild => enqueue(guild));
  client.on("guildAvailable", guild => enqueue(guild));
  for (const guild of client.guilds.cache.values()) enqueue(guild);
  return tail;
}

module.exports = { ensureGuildCommands, registerGuilds };
