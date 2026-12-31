"""Run with python3 -m unittest discover -s tests inside nix-shell."""

import contextlib
import runpy
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from epub_fxl_scanner.metadata import update_config, wrap_description

SCRIPT = ROOT / "bin/import-book-metadata.py"
PAGE = """
<html><head><meta charset="utf-8"><link rel="canonical" href="https://www.amazon.com/dp/080442957X"></head>
<body><h1 id="title"><span id="productTitle">Main: Sub: Detail</span>
<span id="productSubtitle" class="a-color-secondary">Hardcover</span></h1>
<div id="bylineInfo">
<span class="author"><a class="a-link-normal">Jane Doe</a><span class="contribution">(Author)</span></span>
<span class="author"><a class="a-link-normal">Max Mustermann</a><span class="contribution">(Translator)</span></span>
</div>
<div data-feature-name="detailBullets"><ul class="detail-bullet-list">
<li><span class="a-list-item"><span>Print length:</span><span>123 pages</span></span></li>
<li><span class="a-list-item"><span>Publication date:</span><span>March 4, 2020</span></span></li>
<li><span class="a-list-item"><span>Language:</span><span>English</span></span></li>
</ul></div></body></html>
"""


class ImportTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name)
        self.config = self.project / "config.toml"
        self.config.write_text('title = "Old" # keep\nnum_pages = 130\n[scanner]\ndpi = 600\n')

    def test_config_source(self):
        for settings, args, expected in [
            ('isbn = 9780804429573\nasin = "B0000BU99C"', [], "9780804429573"),
            ('asin = "B0000BU99C"', [], "https://www.amazon.de/dp/B0000BU99C"),
            ('isbn = ""\nasin = 3690951178', ["--domain", "com"], "https://www.amazon.com/dp/3690951178"),
        ]:
            with self.subTest(settings=settings), contextlib.chdir(self.project):
                self.config.write_text(settings)
                with patch.object(sys, "argv", [str(SCRIPT), *args]), patch(
                    "epub_fxl_scanner.metadata.amazon_metadata", return_value={"title": "Imported"}
                ) as fetch:
                    runpy.run_path(str(SCRIPT), run_name="__main__")
                fetch.assert_called_once_with(expected, "com" if args else "de")
                self.assertEqual(tomllib.loads(self.config.read_text())["title"], "Imported")

    def test_missing_book_id(self):
        before = self.config.read_bytes()
        result = subprocess.run([SCRIPT], cwd=self.project, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("isbn or asin", result.stderr)
        self.assertEqual(self.config.read_bytes(), before)

    def test_book(self):
        (self.project / "book.html").write_text(PAGE)
        subprocess.run([SCRIPT, "book.html"], cwd=self.project, check=True)
        self.assertIn("# keep", self.config.read_text())
        data = tomllib.loads(self.config.read_text())
        self.assertEqual(data, dict(
            title="Main", subtitle="Sub: Detail", author="Jane Doe", translator="Max Mustermann",
            asin="080442957X", isbn=9780804429573, store_url="https://www.amazon.com/dp/080442957X",
            date="2020-03-04", language="en", extent="123 pages", cover_type="hardcover",
            scanner={"dpi": 600}, num_pages=130,
        ))

    def test_german_date_without_subtitle(self):
        page = (PAGE.replace("amazon.com", "amazon.de")
                .replace("Main: Sub: Detail", "Main")
                .replace("Publication date", "Erscheinungstermin")
                .replace("March 4, 2020", "1. März 2026"))
        (self.project / "book.html").write_text(page)
        self.config.write_text('# subtitle = ""\nsubtitle = "Old"\n')
        subprocess.run([SCRIPT, "book.html"], cwd=self.project, check=True)
        data = tomllib.loads(self.config.read_text())
        self.assertEqual(data["date"], "2026-03-01")
        self.assertNotIn("subtitle", data)
        self.assertIn('# subtitle = ""', self.config.read_text())

    def test_config_formatting(self):
        update_config(dict(isbn="080442957X", description="Text"), self.config)
        data = tomllib.loads(self.config.read_text())
        self.assertEqual(data["description"], "\nText\n")
        self.assertEqual(data["isbn"], "080442957X")
        update_config(dict(isbn="0140328726"), self.config)
        self.assertEqual(tomllib.loads(self.config.read_text())["isbn"], "0140328726")

    def test_description_wrapping(self):
        text = "Ein Satz. " + "Wort " * 10 + "Ende, " + "Text " * 8 + "Schluss."
        update_config({"description": text + "\n\nAbsatz zwei."}, self.config)
        description = tomllib.loads(self.config.read_text())["description"]
        self.assertEqual(description, "\nEin Satz.\n" + "Wort " * 10 + "Ende,\n"
                         + "Text " * 8 + "Schluss.\n\nAbsatz zwei.\n")
        self.assertLessEqual(max(map(len, description.splitlines())), 80)

    def test_description_trailing_whitespace(self):
        self.assertEqual(wrap_description("  eins\t zwei   \n \t\nEnde\t", width=11),
                         "  eins\nzwei\n\nEnde")

    def test_keep_abbreviations_together(self):
        for title in ("Dr.", "Prof.", "Dr. phil.", "Dr. med.", "Univ.-Doz.", "A. B. C. D."):
            with self.subTest(title=title):
                name = title + " Müller"
                prefix = "x" * (79 - len(title))
                self.assertEqual(wrap_description(prefix + " " + name), prefix + "\n" + name)
        self.assertEqual(wrap_description("eins zwei drei vier", width=10), "eins zwei\ndrei vier")

    def test_asin_integer_only_when_lossless(self):
        for asin, expected in [("3690951178", 3690951178), ("0140328726", "0140328726"),
                               ("B0000BU99C", "B0000BU99C")]:
            with self.subTest(asin=asin):
                update_config({"asin": asin}, self.config)
                self.assertEqual(tomllib.loads(self.config.read_text())["asin"], expected)

    def test_failure_preserves_config(self):
        (self.project / "blocked.html").write_text("<html>Robot check</html>")
        before = self.config.read_bytes()
        for source in ("blocked.html", "9783959727274"):
            result = subprocess.run([SCRIPT, source], cwd=self.project, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.config.read_bytes(), before)

    def test_remote_sources(self):
        # Run in Calibre's environment and replace only the HTTP transport.
        helper = ROOT / "src/epub_fxl_scanner/metadata/amazon.py"
        code = """
import io, runpy, sys
from unittest.mock import Mock, patch
read_book = runpy.run_path(sys.argv[1])["read_book"]
url = "https://www.amazon.com/dp/080442957X"
for source, domain, expected in [
    ("978-0-8044-2957-3", "de", "https://www.amazon.de/dp/080442957X"),
    ("080442957x", "com", url),
    (url, "de", url),
]:
    with patch.dict(read_book.__globals__, Browser=Mock()):
        browser = read_book.__globals__["Browser"]()
        browser.open.return_value = io.BytesIO(sys.argv[2].encode())
        assert read_book(source, domain)["title"] == "Main"
        browser.open.assert_called_once_with(expected, timeout=30)
"""
        subprocess.run(["calibre-debug", "-c", code, "--", helper, PAGE], check=True)
