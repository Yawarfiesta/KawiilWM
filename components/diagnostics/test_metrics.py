import subprocess
import unittest
from unittest.mock import patch

from metrics import (
    History,
    INTERVAL,
    Sample,
    Sampler,
    WINDOW,
    cpu_counters,
    cpu_percent,
    gpu_percent,
    ram_percent,
    read_gpu,
)


class MetricsTests(unittest.TestCase):
    def test_cpu_delta_excludes_guest_and_counts_iowait_as_idle(self):
        before = cpu_counters("cpu  100 10 40 700 30 5 5 10 20 2\ncpu0  0 0 0 0")
        after = cpu_counters("cpu  130 12 46 740 40 10 7 13 29 3")
        self.assertEqual(before, (900, 730))
        self.assertEqual(after, (998, 780))
        self.assertAlmostEqual(cpu_percent(before, after), 100 * 48 / 98)

    def test_cpu_needs_two_valid_readings_and_rejects_reset(self):
        self.assertIsNone(cpu_percent(None, (50, 40)))
        self.assertIsNone(cpu_percent((100, 80), (50, 40)))
        self.assertIsNone(cpu_percent((100, 80), (110, 95)))
        self.assertEqual(cpu_percent((100, 80), (110, 90)), 0)

    def test_ram_uses_available_not_free(self):
        data = "MemTotal: 16000 kB\nMemFree: 1000 kB\nMemAvailable: 12000 kB"
        self.assertEqual(ram_percent(data), 25)
        self.assertIsNone(ram_percent("MemTotal: 16000 kB"))
        self.assertIsNone(ram_percent("MemTotal: 100 kB\nMemAvailable: 101 kB"))

    def test_gpu_distinguishes_zero_from_missing(self):
        self.assertEqual(gpu_percent("0\n"), 0)
        self.assertEqual(gpu_percent("83\n"), 83)
        for value in ("", "N/A", "1\n2", "nan", "101", "-1"):
            with self.subTest(value=value):
                self.assertIsNone(gpu_percent(value))

    @patch("metrics.subprocess.run")
    def test_gpu_failure_is_bounded_and_does_not_erase_cpu_or_ram(self, run):
        run.side_effect = subprocess.TimeoutExpired("nvidia-smi", 2)
        self.assertIsNone(read_gpu())
        self.assertEqual(run.call_args.kwargs["timeout"], 2)
        with patch("metrics.read_proc", side_effect=[(110, 84), 25]):
            sampler = Sampler()
            sampler.previous_cpu = (100, 80)
            self.assertEqual(sampler.sample(10), Sample(10, 60, None, 25))


class HistoryTests(unittest.TestCase):
    def test_partial_history_contains_only_observed_samples(self):
        history = History()
        self.assertEqual(list(history.segments("ram", 15)), [])
        history.append(Sample(10, None, 0, 25))
        history.append(Sample(15, 50, 60, 26))
        self.assertEqual(list(history.segments("cpu", 15)), [[(15, 50)]])
        self.assertEqual(list(history.segments("gpu", 15)), [[(10, 0), (15, 60)]])

    def test_missing_values_and_skipped_ticks_break_only_affected_lines(self):
        history = History()
        for time, gpu in [(0, 5), (5, None), (10, 10), (20, 12)]:
            history.append(Sample(time, 30, gpu, 25))
        self.assertEqual(list(history.segments("gpu", 20)), [[(0, 5)], [(10, 10)], [(20, 12)]])
        self.assertEqual(list(history.segments("ram", 20)),
                         [[(0, 25), (5, 25), (10, 25)], [(20, 25)]])

    def test_inclusive_20_minute_window_and_eviction(self):
        history = History()
        for time in range(0, 2 * WINDOW + 1, INTERVAL):
            history.append(Sample(time, 30, 10, 25))
        self.assertEqual(len(history.samples), 241)
        self.assertEqual(history.samples[0].timestamp, WINDOW)
        self.assertEqual(list(history.segments("ram", 2 * WINDOW + 1))[0][0],
                         (WINDOW + INTERVAL, 25))
        history.expire(3 * WINDOW + 1)
        self.assertFalse(history.samples)
