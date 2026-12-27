// Discord Opus duration can vary. Keep incomplete 20 ms frames per speaker.
class Framer {
  static trimAt(buffer, cutMs) {
    // Carry and silence contribute context only. Keep the original receive times.
    while (buffer.times.length && buffer.times.at(-1) > cutMs) {
      buffer.times.pop();
      buffer.frames.pop();
    }
    while (buffer.speech.length && buffer.speech.at(-1) > cutMs)
      buffer.speech.pop();
  }
  static carry(frames) {
    // Recognition context only. Do not count the same speech time twice.
    const tail = frames.slice(-15);
    return tail.some(Framer.audible) ? tail : [];
  }
  static audible(pcm) {
    let sum = 0,
      peak = 0;
    for (let k = 0; k < pcm.length; k += 2) {
      const sample = pcm.readInt16LE(k);
      peak = Math.max(peak, Math.abs(sample));
      sum += sample * sample;
    }
    return peak >= 400 || (peak >= 100 && sum >= (pcm.length / 2) * 45 * 45);
  }
  tail = Buffer.alloc(0);
  push(pcm, emit) {
    if (!pcm.length || pcm.length % 4) return;
    const raw = this.tail.length ? Buffer.concat([this.tail, pcm]) : pcm;
    let offset = 0;
    while (offset + 3840 <= raw.length) {
      emit(raw.subarray(offset, offset + 3840));
      offset += 3840;
    }
    this.tail = Buffer.from(raw.subarray(offset));
  }
}
module.exports = Framer;
