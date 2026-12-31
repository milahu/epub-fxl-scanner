import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from epub_fxl_scanner.shared import load_config, parse_page_sequence


class BookPartsTest(unittest.TestCase):
    def load(self, layout):
        template = (ROOT / "config.toml").read_text()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(template.replace("num_pages = 0", layout, 1))
            return load_config(path)

    def test_simple(self):
        config = self.load("num_pages = 100")
        self.assertEqual(config.num_pages, 100)
        self.assertEqual(config.physical_book_parts, [])

    def test_mixed_numbering(self):
        config = self.load("""
            after_book = { expr = "{num_pages} + 1" }
            physical_book_parts = [
                { name = "intro", numbered = "I-VIII" },
                { name = "main", numbered = "1-50", color_pages = "5-8,13-14" },
                { name = "images", num_pages = 10, numbered = false, color_pages = true },
                { name = "main", numbered = "51-120", color_pages = "1" },
            ]
        """)
        self.assertEqual(config.num_pages, 138)
        self.assertEqual(config.after_book, 139)
        self.assertEqual([
            (p["first_physical_page"], p["first_printed_page"], p["first_output_page"])
            for p in config.physical_book_parts
        ], [(1, 1, 121), (9, 1, 1), (59, None, 129), (69, 51, 51)])
        self.assertEqual([p for p in config.color_pages if p <= 138],
                         [5, 6, 7, 8, 13, 14, 51, *range(129, 139)])

    def test_moved_parts_round_trip(self):
        config = self.load("""
            cover_inside_back_page = { expr = "{num_pages} + 1" }
            physical_book_parts = [
                { name = "intro", numbered = "I-XX", moved_after = "end" },
                { name = "main", numbered = "1-100" },
                { name = "images", numbered = false, num_pages = 10, color_pages = true, moved_after = "main" },
                { name = "main", numbered = "101-250" },
            ]
        """)
        self.assertEqual(config.cover_inside_back_page, 281)
        self.assertEqual(config.physical_page_sequence, "261-280,1-100,251-260,101-250")
        self.assertEqual([p for p in config.color_pages if p <= 280], list(range(251, 261)))
        ebook = []
        for part in sorted(config.physical_book_parts, key=lambda p: p["first_output_page"]):
            first = part["first_physical_page"]
            ebook.extend(range(first, first + part["num_pages"]))
        pages = parse_page_sequence(config.physical_page_sequence, 284)
        self.assertEqual([ebook[p - 1] for p in pages], list(range(1, 281)))

    def test_invalid_moves(self):
        for layout in (
            '{numbered = "I-V", moved_after = "missing"}',
            '{name = "a", numbered = "I-V", moved_after = "b"}, '
            '{name = "b", numbered = "VI-X", moved_after = "a"}',
            '{name = "a", numbered = "1-10"}, {numbered = "I-V", moved_after = "a"}, '
            '{numbered = "11-20"}',
        ):
            with self.subTest(layout=layout), self.assertRaisesRegex(ValueError, "moved_after"):
                self.load("physical_book_parts = [" + layout + "]")

    def test_parts_override_placeholder(self):
        config = self.load("num_pages = 0\nphysical_book_parts = [{num_pages = 1}]")
        self.assertEqual(config.num_pages, 1)
        self.assertIs(config.physical_book_parts[0]["numbered"], True)
        self.assertIs(config.physical_book_parts[0]["color_pages"], False)

    def test_roman_aliases(self):
        for spec in ("I-XX", "I-20", "I+19", "i-xx"):
            with self.subTest(spec=spec):
                config = self.load(f'physical_book_parts = [{{numbered = "{spec}"}}, {{numbered = "1-100"}}]')
                intro, main = config.physical_book_parts
                self.assertEqual(config.num_pages, 120)
                self.assertEqual(intro["num_pages"], 20)
                self.assertEqual(intro["first_output_page"], 101)
                self.assertEqual(main["first_physical_page"], 21)
                self.assertEqual(main["first_output_page"], 1)

    def test_invalid_parts(self):
        for fields in ('numbered = "I-IIII"', 'numbered = "5-3"', 'numbered = "2-4"',
                       'numbered = "1-3", num_pages = 2', 'numbered = false',
                       'numbered = "1-3"}, {numbered = "5-8"', 'num_pages = 0', 'num_pages = true', 'num_pages = 4, numbered = 1',
                       'num_pages = 4, color_pages = "0"'):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.load("physical_book_parts = [{" + fields + "}]")
