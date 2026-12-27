const { randomUUID } = require("node:crypto");
const { setTimeout: wait } = require("node:timers/promises");
const { DatabaseSync } = require("node:sqlite");

class Moderation {
  constructor(path, port, guild, channel, game, ids) {
    this.db = new DatabaseSync(path);
    this.db.exec("PRAGMA busy_timeout=3000");
    Object.assign(this, { port, guild, channel, game, ids });
    this.owned = new Map();
  }
  mark(key, state) {
    this.db
      .prepare(
        "UPDATE mute_operations SET state=?,updated=unixepoch() WHERE id=?",
      )
      .run(state, key);
  }
  changed(id, before, after) {
    const op = this.owned.get(id);
    if (!op) return;
    if (before.channelId !== this.channel || after.channelId !== this.channel)
      op.ambiguous = true;
    if (before.serverMute !== after.serverMute) {
      if (after.serverMute && !op.seen && !op.restoring) op.seen = true;
      else if (after.serverMute || !op.restoring) op.ambiguous = true;
    }
  }
  async apply(id) {
    if (
      !this.ids.includes(id) ||
      this.owned.has(id) ||
      !this.port.can(id) ||
      (await this.port.current(id)) !== false ||
      !this.port.can(id)
    )
      throw Error();
    const key = randomUUID();
    this.db
      .prepare(
        "INSERT INTO mute_operations(id,guild,user,channel,game,prior_mute,state) VALUES(?,?,?,?,?,0,'PENDING_APPLY')",
      )
      .run(key, this.guild, id, this.channel, this.game);
    const op = { key };
    this.owned.set(id, op);
    try {
      await this.port.set(id, true, key);
      op.applied = true;
      if ((await this.port.current(id)) !== true || op.ambiguous) throw Error();
      this.mark(key, "APPLIED");
    } catch (e) {
      this.mark(key, "RESTORE_REQUIRED");
      throw e;
    }
  }
  async restore(id) {
    const op = this.owned.get(id);
    if (!op) return;
    for (let n = 0; n < 3; n++) {
      try {
        const state = await this.port.current(id);
        if (state === false) {
          this.mark(op.key, "RESTORED");
          this.owned.delete(id);
          return;
        }
        if (state !== true || !op.applied || op.ambiguous) break;
        this.mark(op.key, "PENDING_RESTORE");
        op.restoring = true;
        await this.port.set(id, false, op.key);
        if ((await this.port.current(id)) === false) {
          this.mark(op.key, "RESTORED");
          this.owned.delete(id);
          return;
        }
      } catch {}
      await wait(250 * 2 ** n);
    }
    this.mark(op.key, "RESTORE_REQUIRED");
    throw Error();
  }
  async shutdown() {
    await Promise.allSettled(
      [...this.owned.keys()].map((id) => this.restore(id)),
    );
    this.db.close();
  }
}
module.exports = Moderation;
Moderation.eligible = (member, ownerId) =>
  !!member && !member.user.bot &&
  (member.manageable || (!!ownerId && member.id === ownerId));
