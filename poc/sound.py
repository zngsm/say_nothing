from array import array
from math import pi, sin


def tone(event):
    """Original mono signed 16-bit 48kHz effect, generated in memory."""
    frequency, seconds = {
        "start": (440, 1),
        "round": (660, 0.5),
        "hit": (196, 0.3),
        "guess": (880, 0.3),
        "result": (523, 0.8),
        "finish": (784, 1.5),
    }[event]
    n = int(48000 * seconds)
    if event == "hit":
        # Two short descending rubbery impacts, with a gap for articulation.
        samples = array("h", [0]) * n
        for start, length, high, low in ((0, 4800, 980, 440), (5760, 8640, 700, 196)):
            for i in range(length):
                x = i / length
                phase = 2 * pi * i / 48000 * (high + (low - high) * x / 2)
                envelope = min(1, i / 180) * (1 - x) ** 2
                samples[start + i] = int(
                    6200 * envelope * (sin(phase) + 0.22 * sin(2 * phase))
                )
        return samples.tobytes()
    return array(
        "h",
        (
            int(4500 * sin(pi * i / n) ** 2 * sin(2 * pi * frequency * i / 48000))
            for i in range(n)
        ),
    ).tobytes()
