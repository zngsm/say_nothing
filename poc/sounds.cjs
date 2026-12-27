const { Readable } = require("node:stream");
const {
  createAudioPlayer,
  createAudioResource,
  AudioPlayerStatus,
  StreamType,
} = require("@discordjs/voice");

function resource(mono) {
  const stereo = Buffer.alloc(mono.length * 2);
  for (let i = 0; i < mono.length; i += 2) {
    const sample = mono.readInt16LE(i);
    stereo.writeInt16LE(sample, i * 2);
    stereo.writeInt16LE(sample, i * 2 + 2);
  }
  return createAudioResource(Readable.from([stereo]), {
    inputType: StreamType.Raw,
  });
}

class SoundQueue {
  constructor(connection, warn) {
    this.warn = warn;
    this.last = new Map();
    this.queue = [];
    this.player = createAudioPlayer();
    this.player.on(AudioPlayerStatus.Idle, () => this.next());
    this.player.on("error", warn);
    connection.subscribe(this.player);
  }
  enqueue(name, mono) {
    const now = Date.now();
    if (now - (this.last.get(name) || 0) < 500) return;
    this.last.set(name, now);
    if (name === "finish") this.queue = [];
    if (this.queue.length >= 3) this.queue.shift();
    this.queue.push(mono);
    this.next();
  }
  next() {
    if (
      this.player.state.status !== AudioPlayerStatus.Idle ||
      !this.queue.length
    )
      return;
    try {
      this.player.play(resource(this.queue.shift()));
    } catch {
      this.warn();
    }
  }
}
module.exports = SoundQueue;
module.exports.resource = resource;
