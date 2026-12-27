"""Private local pipe. Only per-seat keyword counts leave the process."""

import argparse
import os
import struct
import subprocess
import time
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

from poc.voice_receiver import matches


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--bench", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.gpu:
        for folder in (root / ".runtime/Lib/site-packages/nvidia").glob("*/bin"):
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]
    model = WhisperModel(
        str(root / ".runtime/model"),
        device="cuda" if args.gpu else "cpu",
        compute_type="float16" if args.gpu else "int8",
        cpu_threads=6,
    )

    def warmup():
        list(
            model.transcribe(
                np.zeros(32000, dtype=np.float32),
                language="ko",
                beam_size=1,
                condition_on_previous_text=False,
            )[0]
        )

    warmup()
    if args.bench:
        samples = []
        for _ in range(10):
            start = time.perf_counter()
            warmup()
            samples.append((time.perf_counter() - start) * 1000)
        print(
            model.model.device,
            "silence median/p95 ms",
            np.percentile(samples, [50, 95]),
        )
        return
    words = ("치킨", "게임")
    counts = [[0, 0], [0, 0]]
    delays = []
    node = root / ".node/node-v22.16.0-win-x64/node.exe"
    with subprocess.Popen(
        [node, "receive.cjs", "--local-stt"], cwd=root / "poc", stdout=subprocess.PIPE
    ) as proc:
        while header := proc.stdout.read(13):
            seat, size, end = struct.unpack("<BId", header)
            raw = proc.stdout.read(size)
            if len(raw) != size:
                raise RuntimeError("truncated frame")
            audio = (
                np.frombuffer(raw, dtype="<i2")
                .reshape(-1, 6)
                .mean(axis=1, dtype=np.float32)
                / 32768
            )
            segments, _ = model.transcribe(
                audio, language="ko", beam_size=1, condition_on_previous_text=False
            )
            text = " ".join(s.text for s in segments)
            for j, word in enumerate(words):
                counts[seat][j] += int(matches(word, text))
            delays.append(round(time.time() * 1000 - end))
            del raw, audio, text, segments
        print(
            "counts",
            counts,
            "chunks",
            len(delays),
            "median_ms",
            np.median(delays) if delays else None,
            "p95_ms",
            np.percentile(delays, 95) if delays else None,
        )
        raise SystemExit(proc.wait())


if __name__ == "__main__":
    main()
