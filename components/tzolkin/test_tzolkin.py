from datetime import date, datetime, timezone
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import tzolkin


class TzolkinTests(unittest.TestCase):
    def test_published_dates(self):
        references = (
            # Pitts, Maya Glyphs, Book 2, Appendix 2.
            (date(2004, 12, 1), (13, "Etz’nab’")),
            (date(2004, 12, 2), (1, "Kawak")),
            (date(2004, 12, 3), (2, "Ajaw")),
            (date(2004, 12, 4), (3, "Imix’")),
            (date(2004, 12, 5), (4, "Ik’")),
            # Smithsonian National Museum of the American Indian.
            (date(2012, 12, 21), (4, "Ajaw")),
        )
        for day, expected in references:
            with self.subTest(day=day):
                self.assertEqual(tzolkin.calculate(day), expected)

    def test_long_count_and_haab(self):
        # 21 December 2012 closed the 13th b'ak'tun: 13.0.0.0.0 4 Ajaw 3 K'ank'in.
        self.assertEqual(tzolkin.long_count(date(2012, 12, 21)), (13, 0, 0, 0, 0))
        self.assertEqual(tzolkin.long_count(date(2012, 12, 20)), (12, 19, 19, 17, 19))
        self.assertEqual(tzolkin.haab(date(2012, 12, 21)), (3, "K’ank’in"))
        # The five Wayeb' days roll over into 0 Pop.
        self.assertEqual(tzolkin.haab(date(2013, 4, 1)), (4, "Wayeb’"))
        self.assertEqual(tzolkin.haab(date(2013, 4, 2)), (0, "Pop"))

    def test_written_date(self):
        self.assertEqual(
            tzolkin.written_date(date(2012, 12, 21)),
            "13.0.0.0.0 · 4 Ajaw 3 K’ank’in",
        )

    def test_oslo_midnight_in_winter_and_summer(self):
        cases = (
            (datetime(2012, 12, 20, 22, 59, tzinfo=timezone.utc), date(2012, 12, 20)),
            (datetime(2012, 12, 20, 23, 0, tzinfo=timezone.utc), date(2012, 12, 21)),
            (datetime(2024, 6, 30, 21, 59, tzinfo=timezone.utc), date(2024, 6, 30)),
            (datetime(2024, 6, 30, 22, 0, tzinfo=timezone.utc), date(2024, 7, 1)),
        )
        for instant, expected in cases:
            with self.subTest(instant=instant), patch.object(tzolkin, "datetime") as clock:
                clock.now.side_effect = instant.astimezone
                self.assertEqual(tzolkin.oslo_today(), expected)
                self.assertEqual(clock.now.call_args.args[0].key, "Europe/Oslo")

    def test_cli_prints_one_line(self):
        result = self.run_cli("2012-12-21")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "4 Ajaw\n")
        self.assertEqual(result.stderr, "")

    def test_cli_rejects_invalid_date(self):
        result = self.run_cli("2012-02-30")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(Path(tzolkin.__file__).resolve()), *args],
            capture_output=True,
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
