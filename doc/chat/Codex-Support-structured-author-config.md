# Support structured author config

> let the user specify complex author values in config.toml like
> ```ini
> author = { name = "C.G. Jung", aka = ["Carl Jung", "Carl Gustav Jung", "Carl G. Jung"], url = "https://jung.org/" }
> ```
>
> scripts like bin/update-readme.py should use only `author.name` (and maybe `author.url`)

<details><summary>2 previous messages</summary>

> I’ll trace where the scripts read `author`, then add support for the table form and check that existing string values still work.
>
> <details><summary>Explored 4 files, 2 searches, 2 lists, ran 4 commands</summary>
>
> - Ran `git status --short; ls; rg -n '\bauthor\b' -g '*.py' -g '!**/venv/**' | head -100`
>
> <details><summary>Explored 3 files, 2 searches, a list</summary>
>
> - Read `./src/epub_fxl_scanner/book_name.py`
> - Read `./bin/update-readme.py`
> - Read `./bin/100-hocr2epub.py`
> - Searched for `metadata|toml|Namespace` in `shared.py`
> - Searched for `author` in `config.toml`
> - Listed files in `tests`
>
> </details>
>
> - Ran `head -20 config.toml; head -46 tests/test_git_push.py; sed -n '348,385p' src/epub_fxl_scanner/shared.py; head -35 bin/update-readme.py; tail -10 bin/update-readme.py; which python3`
>
> <details><summary>Explored 2 files, a list</summary>
>
> - Read `./bin/update-readme.py`
> - Read `./src/epub_fxl_scanner/shared.py`
> - Listed files in `config.toml`
>
> </details>
>
> - Ran `sed -i '/^# author = ""/a # author = { name = "C.G. Jung", aka = ["Carl Jung", "Carl Gustav Jung", "Carl G. Jung"], url = "https://jung.org/" }' config.toml
> sed -i '/        if isinstance(authors, str):/,+2c\        if not isinstance(authors, list):\n            authors = [authors]' src/epub_fxl_scanner/book_name.py
> sed -n '195,212p' bin/update-readme.py
> PYTHONPATH=src python3 -m unittest discover -s tests >/tmp/epub-author-tests.log 2>&1; grep -E 'ERROR|FAILED|^OK|^Ran|ModuleNotFound' /tmp/epub-author-tests.log | head`
>
> - Ran `cat > tests/test_update_readme.py <<'PY'
> from pathlib import Path
> import runpy
> import tomllib
> from types import SimpleNamespace
> import unittest
>
>
> readme_sections = runpy.run_path(str(Path(__file__).resolve().parents[1] / "bin/update-readme.py"))["readme_sections"]
>
>
> class ReadmeTest(unittest.TestCase):
>     def test_author_table(self):
>         config = SimpleNamespace(
>             **tomllib.loads('author = { name = "C.G. Jung", aka = ["Carl Jung"], url = "https://jung.org/" }'),
>             title="Book", subtitle=None, date=None, editor=None, description=None,
>             language=None, edition=None, extent=None, isbn=None, goodreads=None,
>             store_url=None, cover_image=None, main_book_cover_page=None, git_repo_mirror_urls=None,
>         )
>         sections = readme_sections(config)
>         self.assertEqual(sections["h1-author-title-year"], "# C.G. Jung - Book")
>         self.assertEqual(sections["description"], "Book\n\n- Author: [C.G. Jung](https://jung.org/)")
> PY
> PYTHONPATH=src:tests python3 -m unittest test_update_readme test_git_push test_book_parts test_config_references 2>&1 | tail -15; git diff --check; git diff src/epub_fxl_scanner/book_name.py`
>
> </details>
</details>

Added support for structured authors in `config.toml` using your example.

- Book titles use only `author.name`.
- README metadata links the name to `author.url` when provided.
- Aliases remain in the configuration without appearing in generated output.
- Existing string and list formats remain supported.

Added a configuration example and regression test. All 17 available tests passed. Two additional test modules require missing dependencies (`tomlkit` and `cv2`).
