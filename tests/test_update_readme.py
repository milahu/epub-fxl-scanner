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

    def test_original_books(self):
        config = SimpleNamespace(
            title="Book", author=None, subtitle=None, date=None, editor=None, description=None,
            language="en", edition=None, extent=None, isbn=None, goodreads=None,
            store_url=None, cover_image=None, main_book_cover_page=None, git_repo_mirror_urls=None,
        )
        first = dict(author="Writer", title="One", subtitle="Part I", date=2000, publisher="Press")
        for original in (first, [first]):
            config.original = original
            self.assertEqual(readme_sections(config)["description"], """Book

- Language: English
- Original: Writer - One: Part I (2000)
  - Title: One
  - Subtitle: Part I
  - Author: Writer
  - Date: 2000
  - Publisher: Press""")
        config.original = [first, dict(title="Two", author="Writer", date=2001)]
        self.assertEqual(readme_sections(config)["description"], """Book

- Language: English
- Original:
  - Writer - One: Part I (2000)
    - Title: One
    - Subtitle: Part I
    - Author: Writer
    - Date: 2000
    - Publisher: Press
  - Writer - Two (2001)
    - Title: Two
    - Author: Writer
    - Date: 2001""")
