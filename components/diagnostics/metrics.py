"""Read Linux utilization counters and retain a bounded rolling history."""

from collections import deque
from dataclasses import dataclass
from pathlib import Path
import subprocess

INTERVAL = 5
WINDOW = 20 * 60


def cpu_counters(text: str) -> tuple[int, int]:
    label, *fields = text.splitlines()[0].split()
    if label != "cpu" or len(fields) < 4:
        raise ValueError("missing aggregate CPU counters")
    # Guest time is already included in user and nice time.
    times = list(map(int, fields[:8]))
    return sum(times), sum(times[3:5])


def cpu_percent(previous: tuple[int, int] | None,
                current: tuple[int, int] | None) -> float | None:
    if previous is None or current is None:
        return None
    total = current[0] - previous[0]
    idle = current[1] - previous[1]
    return 100 * (total - idle) / total if total > 0 and 0 <= idle <= total else None


def ram_percent(text: str) -> float | None:
    entries = {}
    for line in text.splitlines():
        name, _, value = line.partition(":")
        if name in ("MemTotal", "MemAvailable"):
            entries[name] = int(value.split()[0])
    total = entries.get("MemTotal", 0)
    available = entries.get("MemAvailable", -1)
    return 100 * (total - available) / total if total > 0 and 0 <= available <= total else None


def gpu_percent(text: str) -> float | None:
    try:
        value = float(text.strip())
    except ValueError:
        return None
    return value if 0 <= value <= 100 else None


def read_proc(path, parse):
    try:
        return parse(Path(path).read_text(encoding="ascii"))
    except (OSError, ValueError, IndexError):
        return None


def read_gpu() -> float | None:
    try:
        query = subprocess.run(
            ["nvidia-smi", "--id=0", "--query-gpu=utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=2, check=True,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return gpu_percent(query.stdout)


@dataclass(frozen=True)
class Sample:
    timestamp: float
    cpu: float | None
    gpu: float | None
    ram: float | None


class Sampler:
    def __init__(self):
        self.previous_cpu = None

    def sample(self, timestamp: float) -> Sample:
        counters = read_proc("/proc/stat", cpu_counters)
        cpu = cpu_percent(self.previous_cpu, counters)
        self.previous_cpu = counters
        ram = read_proc("/proc/meminfo", ram_percent)
        return Sample(timestamp, cpu, read_gpu(), ram)


class History:
    def __init__(self):
        self.samples = deque(maxlen=WINDOW // INTERVAL + 1)

    def append(self, sample: Sample) -> None:
        self.samples.append(sample)
        self.expire(sample.timestamp)

    def expire(self, now: float) -> None:
        while self.samples and self.samples[0].timestamp < now - WINDOW:
            self.samples.popleft()

    def segments(self, metric: str, now: float):
        """Yield visible runs that never connect across absent readings."""
        run = []
        for sample in self.samples:
            if not now - WINDOW <= sample.timestamp <= now:
                continue
            value = getattr(sample, metric)
            if run and (value is None or sample.timestamp - run[-1][0] > 1.5 * INTERVAL):
                yield run
                run = []
            if value is not None:
                run.append((sample.timestamp, value))
        if run:
            yield run
