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
    return array(
        "h",
        (
            int(4500 * sin(pi * i / n) ** 2 * sin(2 * pi * frequency * i / 48000))
            for i in range(n)
        ),
    ).tobytes()
