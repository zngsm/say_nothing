"""Length-prefixed 16 kHz mono PCM16 on private pipes. No network listener."""

import os
import struct
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    gpu = sys.argv[1:] == ["--gpu"]
    if gpu:
        for folder in (root / ".runtime/Lib/site-packages/nvidia").glob("*/bin"):
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]
    import numpy as np
    from faster_whisper import WhisperModel

    turbo = root / ".runtime/turbo"
    model = WhisperModel(
        str(
            turbo if gpu and (turbo / "validated").exists() else root / ".runtime/model"
        ),
        device="cuda" if gpu else "cpu",
        compute_type="float16" if gpu else "int8",
        cpu_threads=6,
        local_files_only=True,
    )

    def recognize(raw):
        audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        peak = float(np.max(np.abs(audio)))
        if peak < 0.002:
            return b""
        audio *= min(10.0, 0.8 / peak)
        audio = np.pad(audio, (1600, 3200))
        segments, _ = model.transcribe(
            audio,
            language="ko",
            beam_size=3,
            temperature=0,
            condition_on_previous_text=False,
        )
        return " ".join(s.text for s in segments).encode()

    list(
        model.transcribe(
            np.zeros(16000, dtype=np.float32), language="ko", beam_size=3, temperature=0
        )[0]
    )
    out = sys.stdout.buffer
    out.write(b"OK")
    out.flush()
    while header := sys.stdin.buffer.read(4):
        n = struct.unpack("<I", header)[0]
        if not 6400 <= n <= 128000 or n % 2:
            raise ValueError
        raw = sys.stdin.buffer.read(n)
        if len(raw) != n:
            raise EOFError
        result = recognize(raw)
        out.write(struct.pack("<I", len(result)) + result)
        out.flush()
        del result, raw


if __name__ == "__main__":
    main()
