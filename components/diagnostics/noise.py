"""Relative noise measurements from mono signed 16-bit little-endian PCM."""

from array import array
from collections import deque
import math
import sys

RATE = 16000
SAMPLES = RATE // 4
WINDOW_BYTES = SAMPLES * 2
AVERAGE_WINDOWS = 40
FLOOR = -90


class Meter:
    def __init__(self):
        self.pending = bytearray()
        self.history = deque(maxlen=AVERAGE_WINDOWS)
        self.maximum = 0

    def feed(self, chunk):
        self.pending.extend(chunk)
        size = len(self.pending) // WINDOW_BYTES * WINDOW_BYTES
        for start in range(0, size, WINDOW_BYTES):
            samples = array("h", self.pending[start:start + WINDOW_BYTES])
            if sys.byteorder != "little":
                samples.byteswap()
            # Remove a constant microphone bias before measuring sound energy.
            variance = sum(sample * sample for sample in samples) / SAMPLES
            power = max(0, variance - (sum(samples) / SAMPLES) ** 2) / 32768**2
            self.history.append(power)
            self.maximum = max(self.maximum, power)
        del self.pending[:size]
        return size != 0

    @property
    def current(self):
        return self.history[-1]

    @property
    def average(self):
        return sum(self.history) / len(self.history)


def dbfs(power):
    return 10 * math.log10(power) if power > 0 else -math.inf


def display_level(power):
    db = dbfs(power)
    return f"< {FLOOR} dBFS" if db < FLOOR else f"{db:.0f} dBFS"


def microphone_name(default_source):
    name = default_source.strip()
    # PulseAudio playback monitor names end in .monitor, even on PipeWire.
    if not name or name.startswith("@") or name.endswith(".monitor"):
        return None
    return name
