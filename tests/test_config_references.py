import sys
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from epub_fxl_scanner.shared import load_config


class ConfigReferencesTest(unittest.TestCase):
    def load(self, **settings):
        path = ROOT / "config.toml"
        values = tomllib.loads(path.read_text())
        for key in list(values):
            if key.startswith(("cover_", "jacket_")) and key.endswith("_page"):
                del values[key]
        values.update(num_pages=672, physical_book_parts=[],
                      isbn_pages=[662, {"expr": "{cover_outside_backspine_page}"}])
        values.update(settings)
        with patch.object(tomllib, "load", return_value=values):
            return load_config(path)

    def test_non_strict_preserves_failed_values(self):
        missing = {"expr": "{no_such_key} + 1"}
        values = dict(some_key=missing, num_pages=12, physical_book_parts="invalid",
                      isbn_pages=[{"expr": "{num_pages} + 1"}, missing],
                      a={"expr": "{b}"}, b={"expr": "{a}"})
        with patch.object(tomllib, "load", return_value=values):
            config = load_config(ROOT / "config.toml", strict=False)
        self.assertEqual(config.some_key, missing)
        self.assertEqual(config.isbn_pages, [13, missing])
        self.assertEqual(config.physical_book_parts, "invalid")
        self.assertEqual(config.a, {"expr": "{b}"})
        self.assertEqual(config.b, {"expr": "{a}"})

    def test_recursive_page_default(self):
        self.assertEqual(self.load().isbn_pages, [662, 674])

    def test_explicit_dependency(self):
        config = self.load(cover_inside_back_page={"expr": "{num_pages} + 10"})
        self.assertEqual(config.isbn_pages, [662, 683])

    def test_cycle_through_default(self):
        with self.assertRaisesRegex(ValueError, "Circular config reference"):
            self.load(cover_inside_back_page={"expr": "{cover_outside_backspine_page}"})
