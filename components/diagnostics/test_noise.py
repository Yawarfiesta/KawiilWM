import struct
import unittest

from noise import RATE, Meter, dbfs, display_level, microphone_name


def quarter_second(amplitude):
    return struct.pack("<hh", amplitude, -amplitude) * (RATE // 8)


class NoiseTest(unittest.TestCase):
    def test_live_reading_handles_split_samples_and_only_uses_complete_windows(self):
        meter = Meter()
        signal = quarter_second(16384)
        self.assertFalse(meter.feed(signal[:101]))
        self.assertFalse(meter.history)
        self.assertTrue(meter.feed(signal[101:] + b"\x00"))
        self.assertAlmostEqual(dbfs(meter.current), -6.0206, places=4)
        self.assertEqual(meter.pending, b"\x00")
        self.assertEqual(display_level(meter.current), "-6 dBFS")

    def test_zero_signal_and_dc_bias_do_not_show_audible_noise(self):
        meter = Meter()
        meter.feed(quarter_second(0))
        self.assertEqual(display_level(meter.current), "< -90 dBFS")
        meter.feed(struct.pack("<h", 16384) * (RATE // 4))
        self.assertEqual(meter.current, 0)
        self.assertEqual(meter.maximum, 0)

    def test_average_uses_energy_and_expires_after_ten_seconds(self):
        meter = Meter()
        meter.feed(quarter_second(16384) + quarter_second(0))
        self.assertAlmostEqual(dbfs(meter.average), -9.0309, places=4)
        self.assertAlmostEqual(dbfs(meter.maximum), -6.0206, places=4)
        meter.feed(quarter_second(8192) * 40)
        self.assertAlmostEqual(dbfs(meter.average), -12.0412, places=4)
        self.assertAlmostEqual(dbfs(meter.maximum), -6.0206, places=4)

    def test_playback_monitors_and_unresolved_defaults_are_not_opened(self):
        self.assertEqual(microphone_name("alsa_input.usb-mic.mono-fallback\n"),
                         "alsa_input.usb-mic.mono-fallback")
        for source in ("", "@DEFAULT_SOURCE@", "alsa_output.usb-audio.stereo.monitor"):
            with self.subTest(source=source):
                self.assertIsNone(microphone_name(source))


if __name__ == "__main__":
    unittest.main()
