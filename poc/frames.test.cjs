const test = require("node:test"),
  assert = require("node:assert/strict"),
  Framer = require("./frames.cjs");
test("a second speaker spanning the cutoff keeps only pre-cutoff audio", () => {
  const times = Array.from({ length: 15 }, (_, i) => i * 20);
  const b = { times, frames: [...times], speech: times.slice(1) };
  Framer.trimAt(b, 200);
  assert.equal(b.frames.length, 11);
  assert.equal(b.speech.length, 10);
  assert.equal(b.speech.at(-1), 200);
  Framer.trimAt(b, -1);
  assert.equal(b.frames.length + b.speech.length, 0);
});
test("only keep the last 300 ms of continuous speech", () => {
  const frames = Array.from({ length: 200 }, (_, i) => Buffer.alloc(3840, i));
  const tail = Framer.carry(frames);
  assert.equal(tail.length, 15);
  assert.equal(tail[0][0], 185);
  assert.equal(Framer.carry([Buffer.alloc(3840)]).length, 0);
});
test("10/20/40/60ms and isolated speakers", () => {
  const a = new Framer(),
    b = new Framer(),
    got = [];
  a.push(Buffer.alloc(1920, 1), (p) => got.push(p));
  b.push(Buffer.alloc(7680, 2), (p) => got.push(p));
  a.push(Buffer.alloc(1920, 1), (p) => got.push(p));
  a.push(Buffer.alloc(11520, 3), (p) => got.push(p));
  assert.deepEqual(
    got.map((p) => p[0]),
    [2, 2, 1, 3, 3, 3],
  );
  assert.ok(got.every((p) => p.length === 3840));
});
test("quiet input versus silence", () => {
  const buf = Buffer.alloc(3840);
  assert.equal(Framer.audible(buf), false);
  for (let i = 0; i < 3840; i += 2) buf.writeInt16LE(i % 4 ? -120 : 120, i);
  assert.equal(Framer.audible(buf), true);
});
