from datetime import date, timedelta
from hashlib import sha256
import unittest

from annotations import annotation_for
from tzolkin import calculate
from waybar import GLYPHS, glyph_entry


class AnnotationTests(unittest.TestCase):
    def test_five_dates_match_calendar_and_glyph_manifest(self):
        for day, number, sign, glyph_index, kiche_name in (
            (23, 6, "Chikchan", 5, "Kan"),
            (24, 7, "Kimi", 6, "Kame"),
            (25, 8, "Manik’", 7, "Kej"),
            (26, 9, "Lamat", 8, "Q’anil"),
            (27, 10, "Muluk", 9, "Toj"),
        ):
            with self.subTest(day=day):
                civil_date = date(2026, 11, day)
                self.assertEqual(calculate(civil_date), (number, sign))
                entry = glyph_entry(sign, GLYPHS)
                self.assertEqual(entry["index"], glyph_index)
                self.assertEqual(
                    sha256((GLYPHS / entry["svg"]).read_bytes()).hexdigest(),
                    entry["sha256"],
                )
                self.assertEqual(annotation_for(civil_date).kiche_name, kiche_name)

    def test_annotations_do_not_repeat(self):
        for day in (date(2026, 11, 22), date(2026, 11, 28), date(2026, 11, 23) + timedelta(days=260)):
            with self.subTest(day=day):
                self.assertIsNone(annotation_for(day))
