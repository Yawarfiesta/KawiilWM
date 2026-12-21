from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import tzolkin
import waybar


class WaybarTests(unittest.TestCase):
    def test_all_twenty_day_signs(self):
        manifest = json.loads((waybar.GLYPHS / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([entry["day_name"] for entry in manifest], list(tzolkin.DAY_NAMES))
        for offset, entry in enumerate(manifest):
            with self.subTest(name=entry["day_name"]):
                day = date(2012, 12, 22) + timedelta(days=offset)
                path = waybar.GLYPHS / "png/24-copper" / Path(entry["previews"]["24"]).name
                self.assertTrue(path.is_file())
                self.assertEqual(
                    waybar.payload(day)["text"],
                    rf"\0icon\1f{path}\n" + f"{(offset + 4) % 13 + 1} {entry['day_name']}",
                )

    def test_oslo_midnight_updates_image_text_and_tooltip(self):
        for instant, day, index, label in (
            (datetime(2012, 12, 21, 22, 59, tzinfo=timezone.utc), "2012-12-21", 20, "4 Ajaw"),
            (datetime(2012, 12, 21, 23, 0, tzinfo=timezone.utc), "2012-12-22", 1, "5 Imix’"),
        ):
            with self.subTest(instant=instant), patch.object(tzolkin, "datetime") as clock:
                clock.now.side_effect = instant.astimezone
                output = waybar.payload(waybar.oslo_today())
                self.assertTrue(output["text"].endswith(rf"/24-copper/D{index:02}.png\n" + label))
                self.assertIn(f"{day} (Europe/Oslo)", output["tooltip"])
                self.assertIn("Yucatec Mayan (Smithsonian NMAI)\nGMT 584283", output["tooltip"])

    def test_limestone_indicator_links_all_twenty_larger_glyphs(self):
        for offset in range(20):
            with self.subTest(offset=offset):
                day = date(2012, 12, 22) + timedelta(days=offset)
                output = waybar.payload(day, limestone=True)
                path = waybar.GLYPHS / "png/64-limestone" / f"D{offset + 1:02}.png"
                self.assertTrue(path.is_file())
                self.assertTrue(output["text"].startswith(rf"\0icon\1f{path}\n"))
                self.assertIn("limestone recolor", output["tooltip"])

    def test_missing_or_malformed_assets_leave_date_visible(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            manifest = folder / "manifest.json"
            for contents in (None, "{", '[{"day_name":"Ajaw","previews":{"24":"missing.png"}}]'):
                with self.subTest(contents=contents):
                    if contents is not None:
                        manifest.write_text(contents)
                    for limestone in (False, True):
                        output = waybar.payload(date(2012, 12, 21), folder, limestone=limestone)
                        self.assertEqual(output["text"], "4 Ajaw")
                        self.assertEqual(output["class"], "glyph-unavailable")
                        self.assertIn("GMT 584283", output["tooltip"])
