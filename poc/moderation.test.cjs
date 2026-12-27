const test = require("node:test"),
  assert = require("node:assert/strict"),
  Mod = require("./moderation.cjs");
test("owner can enter survival without broadening other role exceptions", () => {
  const member = { id: "1", manageable: false, user: { bot: false } };
  assert.equal(Mod.eligible(member, "1"), true);
  assert.equal(Mod.eligible(member, "2"), false);
  assert.equal(Mod.eligible({ ...member, manageable: true }, "2"), true);
  assert.equal(Mod.eligible({ ...member, user: { bot: true } }, "1"), false);
});
function fixture() {
  let value = false;
  const writes = [];
  const port = {
    can: () => true,
    current: async () => value,
    set: async (id, next) => {
      assert.equal(
        db.prepare("SELECT state FROM mute_operations").get().state,
        next ? "PENDING_APPLY" : "PENDING_RESTORE",
      );
      writes.push(next);
      value = next;
    },
  };
  const mod = new Mod(":memory:", port, "g", "c", "game", ["u"]);
  const db = mod.db;
  db.exec(
    "CREATE TABLE mute_operations(id TEXT PRIMARY KEY,guild,user,channel,game,prior_mute,state,updated)",
  );
  return { mod, writes, port };
}
test("apply and restore exactly once", async () => {
  const { mod, writes } = fixture();
  await mod.apply("u");
  await mod.restore("u");
  await mod.shutdown();
  assert.deepEqual(writes, [true, false]);
});
test("external moderation never reversed", async () => {
  const { mod, writes } = fixture();
  await mod.apply("u");
  mod.changed(
    "u",
    { channelId: "c", serverMute: true },
    { channelId: "c", serverMute: false },
  );
  await mod.shutdown();
  assert.deepEqual(writes, [true]);
});
test("reject other players and prior mute", async () => {
  const { mod, writes, port } = fixture();
  await assert.rejects(mod.apply("other"));
  port.current = async () => true;
  await assert.rejects(mod.apply("u"));
  await mod.shutdown();
  assert.deepEqual(writes, []);
});
test("parent shutdown restores owned mute", async () => {
  const { mod, writes } = fixture();
  await mod.apply("u");
  await mod.shutdown();
  assert.deepEqual(writes, [true, false]);
});
