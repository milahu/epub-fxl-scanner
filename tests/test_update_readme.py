from pathlib import Path
import runpy
import tomllib
from types import SimpleNamespace
import unittest


readme_sections = runpy.run_path(str(Path(__file__).resolve().parents[1] / "bin/update-readme.py"))["readme_sections"]


class ReadmeTest(unittest.TestCase):
    def test_author_table(self):
        config = SimpleNamespace(
            **tomllib.loads('author = { name = "C.G. Jung", aka = ["Carl Jung"], url = "https://jung.org/" }'),
            title="Book", subtitle=None, date=None, editor=None, description=None,
            language=None, edition=None, extent=None, isbn=None, goodreads=None,
            store_url=None, cover_image=None, main_book_cover_page=None, git_repo_mirror_urls=None,
        )
        sections = readme_sections(config)
        self.assertEqual(sections["h1-author-title-year"], "# C.G. Jung - Book")
        self.assertEqual(sections["description"], "Book\n\n- Author: [C.G. Jung](https://jung.org/)")
