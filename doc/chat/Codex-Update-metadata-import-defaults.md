# Update metadata import defaults

> modify the python script bin/import-book-metadata.py
>
> it should not require args.source, instead, when i run the script without any arguments, the script should load the config (using the load_config function from src/epub_fxl_scanner/shared.py) and try to find a book ID in the config:
>
> - config.isbn
> - config.asin
>
> and if it finds one of these book IDs, then it should use that book ID to fetch the book metadata from amazon, and update the config values in config.toml

<details><summary>4 previous messages</summary>

> I’ll check how the importer fetches Amazon metadata and how `load_config` locates `config.toml`, then update and test the no-argument path.
>
> <details><summary>Ran 7 commands</summary>
>
> - Ran `git status --short; wc -l bin/import-book-metadata.py; grep -nE '^def |source|config|amazon' bin/import-book-metadata.py; grep -nE 'def load_config|isbn|asin|config.toml' src/epub_fxl_scanner/shared.py; ls tests; find . -name AGENTS.md`
> - Ran `cat bin/import-book-metadata.py; sed -n '293,356p' src/epub_fxl_scanner/shared.py; grep -nE 'def |asin|isbn|source' src/epub_fxl_scanner/metadata.py | tail -65; head -55 tests/test_import_metadata.py; ls -d .venv*`
> - Ran `ls bin/import*; rg -n 'def amazon_metadata|def update_config|source|def .*asin' src/epub_fxl_scanner/metadata -g'*.py' | head -35; sed -n '355,386p' src/epub_fxl_scanner/shared.py; python3 bin/import-book-metadata.py -h; which nix-shell`
> - Ran `head -37 src/epub_fxl_scanner/metadata/amazon.py; head -65 src/epub_fxl_scanner/shared.py; ls /nix/store/*tomlkit*/lib/python*/site-packages -d | head; python3 -V; ls shell.nix`
> - Ran `head -55 src/epub_fxl_scanner/metadata/__init__.py; rg -A8 '^_PAGE_DEFAULTS' src/epub_fxl_scanner/shared.py; rg 'config\.' src/epub_fxl_scanner/shared.py | tail -25`
> - Ran `d=$(mktemp -d); export PYTHONPATH=$PWD/src; cd "$d"; echo 'isbn = 9780804429573' > config.toml; python3 -c 'from epub_fxl_scanner.shared import *; print(load_config(base_config=SimpleNamespace(num_pages=0)).isbn)'`
> - Ran `sed -n '388,462p' src/epub_fxl_scanner/shared.py; ls *toml*`
>
> </details>
>
> `load_config` expects scanner settings that a new book project may lack. I’ll add a metadata-only option so a config containing just an ID works. The Amazon helper accepts ISBNs and product URLs, so I’ll turn a configured ASIN into a URL for the selected store.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/shared.py'
> s=open(p).read().replace('def load_config(config_path=config_path, base_config=None, **kwargs):','def load_config(config_path=config_path, base_config=None, *, metadata_only=False, **kwargs):').replace('        parts = values.setdefault("physical_book_parts", [])','''        if metadata_only:
>             # Metadata can be imported before scanner geometry and page counts are known.
>             config = SimpleNamespace(**_expand_config_references(values))
>             _set_book_metadata_defaults(config)
>             return config
>         parts = values.setdefault("physical_book_parts", [])''')
> open(p,'w').write(s)
> p='bin/import-book-metadata.py'
> s=open(p).read().replace('import subprocess','import re\nimport subprocess').replace('amazon_metadata, update_config','amazon_metadata, update_config\nfrom epub_fxl_scanner.shared import load_config').replace('    parser.add_argument("source", help="saved HTML file, Amazon product URL, ISBN-10 or ISBN-13")','''    parser.add_argument("source", nargs="?",
>                         help="saved HTML file, Amazon product URL, ISBN-10 or ISBN-13 "
>                              "(default: isbn or asin from config.toml)")''').replace('for ISBN lookups','for ISBN and ASIN lookups').replace('        metadata = amazon_metadata(args.source, args.domain)','''        source = args.source
>         if source is None:
>             config = load_config(metadata_only=True)
>             isbn = str(config.isbn or "").strip()
>             asin = str(getattr(config, "asin", None) or "").strip()
>             if isbn:
>                 source = isbn
>             elif asin:
>                 if not re.fullmatch(r"[A-Za-z0-9]{10}", asin):
>                     parser.error("Invalid ASIN in config.toml")
>                 source = f"https://www.amazon.{args.domain}/dp/{asin}"
>             else:
>                 parser.error("Provide a source or set isbn or asin in config.toml")
>         metadata = amazon_metadata(source, args.domain)''')
> open(p,'w').write(s)
> PY
> rg -n 'def _expand_config_references|return .*values|metadata_only' src/epub_fxl_scanner/shared.py; git diff --stat`
> - Ran `sed -n '233,281p' src/epub_fxl_scanner/shared.py; grep -E '^(isbn|asin|.*\{(cover|jacket))' config.toml | head; ls /nix/store/*calibre-*/bin/calibre-debug | head; cat tests/test_import_metadata.py | tail -38`
> - Ran `python3 - <<'PY'
> p='tests/test_import_metadata.py'
> s=open(p).read().replace('import subprocess','import contextlib\nimport runpy\nimport subprocess',1).replace('from pathlib import Path','from pathlib import Path\nfrom unittest.mock import patch',1).replace('bin/import-metadata.py','bin/import-book-metadata.py').replace('    def test_book(self):','''    def test_config_source(self):
>         for settings, args, expected in [
>             ('isbn = 9780804429573\\nasin = "B0000BU99C"', [], "9780804429573"),
>             ('asin = "B0000BU99C"', [], "https://www.amazon.de/dp/B0000BU99C"),
>             ('isbn = ""\\nasin = 3690951178', ["--domain", "com"], "https://www.amazon.com/dp/3690951178"),
>         ]:
>             with self.subTest(settings=settings), contextlib.chdir(self.project):
>                 self.config.write_text(settings)
>                 with patch.object(sys, "argv", [str(SCRIPT), *args]), patch(
>                     "epub_fxl_scanner.metadata.amazon_metadata", return_value={"title": "Imported"}
>                 ) as fetch:
>                     runpy.run_path(str(SCRIPT), run_name="__main__")
>                 fetch.assert_called_once_with(expected, "com" if args else "de")
>                 self.assertEqual(tomllib.loads(self.config.read_text())["title"], "Imported")
>
>     def test_missing_book_id(self):
>         before = self.config.read_bytes()
>         result = subprocess.run([SCRIPT], cwd=self.project, capture_output=True, text=True)
>         self.assertEqual(result.returncode, 2)
>         self.assertIn("isbn or asin", result.stderr)
>         self.assertEqual(self.config.read_bytes(), before)
>
>     def test_book(self):''')
> open(p,'w').write(s)
> PY
> export PYTHONPATH=$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages)
> export PATH=$(echo /nix/store/wcq*calibre-*/bin):$PATH
> python3 -m unittest discover -s tests -p test_import_metadata.py 2>&1 | tail -28; git diff --check`
> - Ran `PYTHONPATH=src python3 -c 'from epub_fxl_scanner.shared import load_config; print(load_config(metadata_only=True).isbn)'; python3 -m unittest discover -s tests -p test_config_references.py 2>&1 | tail -7`
>
> </details>
</details>

Updated `bin/import-book-metadata.py`. You can now run it without arguments:

```bash
bin/import-book-metadata.py
```

It loads `config.toml` using `load_config()`, prefers `isbn`, falls back to `asin`, fetches Amazon metadata, and updates `config.toml`.

Explicit sources and `--domain` remain supported. Missing IDs produce a clear error without modifying the config.

Added metadata-only loading to `shared.py` so incomplete scanner configurations also work.

All 13 metadata and config-reference tests passed. Amazon requests were mocked during testing.

> with the config.toml in the workdir, running the script throws
> ```
> $ import-book-metadata.py
> usage: import-book-metadata.py [-h] [--domain {de,com}] [source]
> import-book-metadata.py: error: Config expression in isbn_pages: Unknown config reference {cover_outside_backspine_page}
> ```
>
> a generic solution here would be to add a `strict=True` kwarg to load_config, and if `strict` is False, then load_config should not validate the config, and it should preserve the original config values if they fail to evaluate, for example the TOML config `some_key = { expr = "{no_such_key} + 1" }` would be returned as the python dict `config.some_key = dict(expr="{no_such_key} + 1")`.
>
> in the script bin/import-book-metadata.py, we can load the config with strict=False, because there we do our own config validation ("does this look like a valid ISBN number?")

<details><summary>4 previous messages</summary>

> I’ll replace `metadata_only` with `strict=False`, reproduce the `isbn_pages` failure against the working config, and test that unresolved expressions survive while valid ones still evaluate.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `cat tests/test_config_references.py; cat bin/import-book-metadata.py; sed -n '227,285p;324,356p' src/epub_fxl_scanner/shared.py; grep -nE '^(isbn|asin)|cover_outside_backspine_page' config.toml; git status --short -uno`
> - Ran `sed -n '68,155p' src/epub_fxl_scanner/shared.py; PYTHONPATH=src python3 -c 'from epub_fxl_scanner.shared import load_config; load_config(metadata_only=True)' 2>&1 | tail -2`
> - Ran `python3 - <<'PY'
> p='src/epub_fxl_scanner/shared.py'
> s=open(p).read().replace('def _expand_config_references(values):','def _expand_config_references(values, *, strict=True):').replace('if name == "num_pages" and values.get','if strict and name == "num_pages" and values.get').replace('    def expand(value):\n        if isinstance(value, str):','''    def expand(value):
>         try:
>             return expand_value(value)
>         except ValueError:
>             if strict:
>                 raise
>             return value
>
>     def expand_value(value):
>         if isinstance(value, str):''').replace('metadata_only=False, **kwargs):','''strict=True, **kwargs):
>     """With strict=False, keep unresolved values and skip scanner defaults and validation."""''').replace('        if metadata_only:\n            # Metadata can be imported before scanner geometry and page counts are known.\n            config = SimpleNamespace(**_expand_config_references(values))\n            _set_book_metadata_defaults(config)\n            return config','''        if not strict:
>             return SimpleNamespace(**_expand_config_references(values, strict=False))''')
> open(p,'w').write(s)
> p='bin/import-book-metadata.py'
> s=open(p).read().replace('load_config(metadata_only=True)','load_config(strict=False)').replace('isbn = str(config.isbn or "").strip()',r'''isbn = re.sub(r"[\s-]", "", str(getattr(config, "isbn", None) or ""))''').replace('                source = isbn','''                if not re.fullmatch(r"[0-9]{9}[0-9Xx]|[0-9]{13}", isbn):
>                     parser.error("Invalid ISBN in config.toml")
>                 source = isbn''')
> open(p,'w').write(s)
> p='tests/test_config_references.py'
> s=open(p).read().replace('    def test_recursive_page_default(self):','''    def test_non_strict_preserves_failed_values(self):
>         missing = {"expr": "{no_such_key} + 1"}
>         values = dict(some_key=missing, num_pages=12, physical_book_parts="invalid",
>                       isbn_pages=[{"expr": "{num_pages} + 1"}, missing],
>                       a={"expr": "{b}"}, b={"expr": "{a}"})
>         with patch.object(tomllib, "load", return_value=values):
>             config = load_config(ROOT / "config.toml", strict=False)
>         self.assertEqual(config.some_key, missing)
>         self.assertEqual(config.isbn_pages, [13, missing])
>         self.assertEqual(config.physical_book_parts, "invalid")
>         self.assertEqual(config.a, {"expr": "{b}"})
>         self.assertEqual(config.b, {"expr": "{a}"})
>
>     def test_recursive_page_default(self):''')
> open(p,'w').write(s)
> PY
> export PYTHONPATH=src:$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages)
> export PATH=$(echo /nix/store/wcq*calibre-*/bin):$PATH
> python3 - <<'PY'
> import runpy,sys
> from unittest.mock import patch
> sys.argv=['import-book-metadata.py']
> with patch('epub_fxl_scanner.metadata.amazon_metadata',return_value={'title':'Test'}) as fetch, patch('epub_fxl_scanner.metadata.update_config') as update:
>     runpy.run_path('bin/import-book-metadata.py',run_name='__main__')
>     fetch.assert_called_once_with('9783843601245','de')
>     update.assert_called_once_with({'title':'Test'})
> PY
> git diff --check -- bin/import-book-metadata.py src/epub_fxl_scanner/shared.py tests/test_config_references.py
> python3 -m unittest discover -s tests 2>&1 | tail -18`
> - Ran `head -33 tests/test_book_parts.py; git diff src/epub_fxl_scanner/shared.py; export PYTHONPATH=src:$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages); python3 -m unittest discover -s tests -p test_config_references.py 2>&1 | head -32; git status -uno --short`
>
> </details>
>
> The importer now reaches the Amazon lookup with ISBN `9783843601245` from your working config. I mocked the lookup and write to keep your file intact. Some tests depend on the repository’s original `config.toml`, so I’ll rerun the suite with that template in a temporary copy.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `d=$(mktemp -d); git archive HEAD bin src tests config.toml | tar -x -C "$d"; cp --parents src/epub_fxl_scanner/shared.py bin/import-book-metadata.py tests/test_config_references.py "$d"; cd "$d"; export PYTHONPATH=src:$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages); export PATH=$(echo /nix/store/wcq*calibre-*/bin):$PATH; python3 -m unittest discover -s tests 2>&1 | tail -25`
> - Ran `d=/tmp/tmp.j6VHFMNYh6; git archive HEAD scripts | tar -x -C "$d"; cd "$d"; export PYTHONPATH=src:$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages); export PATH=$(echo /nix/store/wcq*calibre-*/bin):$PATH; python3 -m unittest discover -s tests 2>&1 | tail -12`
> - Ran `d=/tmp/tmp.j6VHFMNYh6; cp --parents src/epub_fxl_scanner/book_name.py "$d"; cd "$d"; export PYTHONPATH=src:$(echo /nix/store/zbna*tomlkit*/lib/python*/site-packages); export PATH=$(echo /nix/store/wcq*calibre-*/bin):$PATH; python3 -m unittest discover -s tests 2>&1 | tail -12`
>
> </details>
</details>

Replaced `metadata_only` with `strict=True` in `load_config()`.

With `strict=False`, the loader now:

- Skips scanner defaults and validation.
- Evaluates valid expressions.
- Preserves failed expressions as their original dictionaries, including inside lists.

The metadata importer uses `load_config(strict=False)` and validates ISBN and ASIN formats itself.

Verified that your working `config.toml` now resolves ISBN `9783843601245` without errors. All 26 tests passed using the original config template in a temporary copy. Your working config remains unchanged.
