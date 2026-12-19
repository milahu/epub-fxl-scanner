# Fix recursive config evaluation

> fix the function load_config in src/epub_fxl_scanner/shared.py
>
> currently it fails to load a config with
> ```ini
> isbn_pages = [
>     662,
>     { expr = "{cover_outside_backspine_page}" },
> ]
> ```
>
> because cover_outside_backspine_page was not set explicitly in config.toml, but load_config should use the default value
> ```arduino
>
>     if not hasattr(config, "cover_outside_backspine_page"):
>         config.cover_outside_backspine_page = config.cover_inside_back_page + 1
> ```
>
> so we need a more complex "recursive config" evaluator

<details><summary>4 previous messages</summary>

> I’ll trace how `load_config` resolves expressions and defaults, then add a regression test for your `isbn_pages` example.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `git status --short; ls; grep -nE 'load_config|expr|hasattr\(config' src/epub_fxl_scanner/shared.py; ls tests`
> - Ran `sed -n '77,102p;225,348p;616,685p' src/epub_fxl_scanner/shared.py; head -65 tests/test_book_parts.py; grep -nE 'isbn_pages|expr =' config.toml | head -25`
> - Ran `sed -n '213,226p;348,366p' src/epub_fxl_scanner/shared.py; head -45 config.toml; python -m unittest discover -s tests 2>&1 | tail -15`
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/shared.py'
> s=open(p).read()
> i=s.index('def _expand_config_references')
> s=s[:i]+'''# Resolve page defaults through the same dependency chain as explicit expressions.
> _PAGE_DEFAULTS = {
>     "cover_inside_back_page": ("num_pages", 1),
>     "cover_outside_backspine_page": ("cover_inside_back_page", 1),
>     "cover_outside_front_page": ("cover_inside_back_page", 2),
>     "cover_inside_front_page": ("cover_inside_back_page", 3),
>     "jacket_inside_back_page": ("num_pages", 5),
>     "jacket_outside_backspine_page": ("jacket_inside_back_page", 1),
>     "jacket_outside_front_page": ("jacket_inside_back_page", 2),
>     "jacket_inside_front_page": ("jacket_inside_back_page", 3),
> }
>
>
> '''+s[i:]
> s=s.replace('        values = _expand_config_references(values)','''        for name, (source, offset) in _PAGE_DEFAULTS.items():
>             values.setdefault(name, {"expr": f"{{{source}}} + {offset}"})
>         values = _expand_config_references(values)''')
> i=s.index('    if not hasattr(config, "cover_inside_back_page")')
> j=s.index('    config.main_book_cover_page',i)
> s=s[:i]+'''    if not hasattr(config, "cover_has_jacket"):
>         config.cover_has_jacket = False
>
>     # Legacy Python configs skip TOML reference expansion.
>     for name, (source, offset) in _PAGE_DEFAULTS.items():
>         if not hasattr(config, name):
>             setattr(config, name, getattr(config, source) + offset)
>
> '''+s[j:]
> open(p,'w').write(s)
> PY
> PYTHONPATH=src python -c 'from epub_fxl_scanner.shared import load_config; c=load_config(); print(c.num_pages,c.isbn_pages)'
> git show HEAD:config.toml | grep -E '^num_pages|^isbn_pages'; python -m unittest discover -s tests 2>&1 | grep -E '^(ERROR|FAIL|[A-Za-z]+Error:)' | head -20`
>
> </details>
>
> Your config now loads with 672 pages and `isbn_pages = [662, 674]`. The book-part tests rely on a line that’s absent from your edited `config.toml`, so I’ll also run them against the committed template in a temporary directory.
>
> <details><summary>Ran a command</summary>
>
> - Ran `python - <<'PY'
> p='tests/test_config_references.py'
> open(p,'w').write('''import sys
> import tomllib
> import unittest
> from pathlib import Path
> from unittest.mock import patch
>
> ROOT = Path(__file__).resolve().parents[1]
> sys.path.insert(0, str(ROOT / "src"))
> from epub_fxl_scanner.shared import load_config
>
>
> class ConfigReferencesTest(unittest.TestCase):
>     def load(self, **settings):
>         path = ROOT / "config.toml"
>         values = tomllib.loads(path.read_text())
>         for key in list(values):
>             if key.startswith(("cover_", "jacket_")) and key.endswith("_page"):
>                 del values[key]
>         values.update(num_pages=672, physical_book_parts=[],
>                       isbn_pages=[662, {"expr": "{cover_outside_backspine_page}"}])
>         values.update(settings)
>         with patch.object(tomllib, "load", return_value=values):
>             return load_config(path)
>
>     def test_recursive_page_default(self):
>         self.assertEqual(self.load().isbn_pages, [662, 674])
>
>     def test_explicit_dependency(self):
>         config = self.load(cover_inside_back_page={"expr": "{num_pages} + 10"})
>         self.assertEqual(config.isbn_pages, [662, 683])
>
>     def test_cycle_through_default(self):
>         with self.assertRaisesRegex(ValueError, "Circular config reference"):
>             self.load(cover_inside_back_page={"expr": "{cover_outside_backspine_page}"})
> ''')
> PY
> python -m unittest discover -s tests -p test_config_references.py
> d=$(mktemp -d); mkdir "$d/tests"; cp tests/test_{book_parts,config_references}.py "$d/tests"; ln -s "$PWD/src" "$d/src"; git show HEAD:config.toml > "$d/config.toml"; python -m unittest discover -s "$d/tests" 2>&1 | tail -10; git diff --check -- src/epub_fxl_scanner/shared.py`
>
> </details>
</details>

Fixed `load_config` in `src/epub_fxl_scanner/shared.py`.

Cover and jacket page defaults now participate in recursive expression evaluation. Explicit settings still take precedence, and circular references are detected.

Your current `config.toml` loads successfully with:

```python
num_pages = 672
isbn_pages = [662, 674]
```

Added three regression tests. All 10 configuration and book-part tests pass against the committed template. The full suite remains blocked by a missing `tomlkit` dependency and tests that assume the original template.

Your `config.toml` was left unchanged.
