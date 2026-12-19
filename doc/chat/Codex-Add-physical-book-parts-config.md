# Add physical book parts config

> add config values (as comments to config.toml and as default config setters in load_config in src/epub_fxl_scanner/shared.py)
>
> i need config values to specify book parts like "intro", "main part", "image pages", ...
>
> i guess the most natural/intuitive representation is a list of book parts, reflecting the physical book layout:
> ```ini
> physical_book_parts = [
>   { name = "intro", ... },
>   { name = "main", ... },
>   { name = "images", ... },
>   { name = "main", ... },
> ]
> ```
>
> with this config schema, it should be possible to handle these edge cases:
>
> 1. in the main part, the page numbers start from page 1, and the intro pages have roman page numbers, so to preserve the page numbers of the main part, we move the intro part to the back of the book, so the intro becomes an "outro". this situation should require only one extra config value, maybe some boolean flag in the main part dict `{ name = "main", ... }`, or some integer value to set this part's first output page number to 1
> 2. some book parts can have no page numbers at all, for example when some image pages have been inserted in the middle of the book, for example 10 image pages between the numbered pages 50 and 51. here we also want to move the extra pages to the back of the book to preserve the page numbers of the main part (so the page with the arabic page number 51 ends up on page 51 of our output ebook). so also here, we need some boolean config value to say "these pages have no printed page numbers in the physical book"
> 3. it should be possible to specify "this part has color pages" with a boolean config value, or with a "page spec" string like "5-8,13-14" (pages 5 6 7 8 13 14)
>
> basically, each part has 3 types of page numbers:
>
> 1. the physical page numbers: the book's first physical page is page 1, the book's last physical page is config.num_pages
> 2. the printed page numbers: can be different from the physical page number if the main part is shifted by some extra pages
> 3. the output page numbers: for the main part of the book, the output page numbers should be identical to the printed page numbers (this is the main motivation/rationale for all this complexity)
>
> the config schema should be compact, so manually entering config values should require only few changes to config.toml
>
> for simple books, the user has to set only config.num_pages, done.
>
> only for complex books, the user has to set config.physical_book_parts, and then config.num_pages should be derived from config.physical_book_parts

<details><summary>6 previous messages</summary>

> I’ll check how the scanner loads config and uses page numbers, then add a compact schema and test the three layouts you described.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `git status --short; ls; rg -n 'num_pages|color_pages|load_config|page_spec' config.toml src/epub_fxl_scanner/shared.py; ls tests; cat AGENTS.md`
> - Ran `sed -n '1,100p;168,242p' src/epub_fxl_scanner/shared.py; sed -n '34,68p' config.toml; git diff --stat; rg 'physical_first_page|def parse_page' src bin | head -45`
> - Ran `sed -n '109,167p;454,475p' src/epub_fxl_scanner/shared.py; grep -A55 '^def parse_page_sequence' src/epub_fxl_scanner/shared.py; PYTHONPATH=src python -c 'from epub_fxl_scanner.shared import load_config;print(load_config().num_pages)'`
> - Ran `grep -A132 '^def parse_page_sequence' src/epub_fxl_scanner/shared.py | tail -77; rg 'config.color_pages' bin | head; head -20 tests/test_import_metadata.py; rg '_set_book_metadata_defaults' src/epub_fxl_scanner/shared.py`
>
> </details>
>
> I found existing edits for `physical_first_page` in both files. I’ll keep that setting compatible and derive it from the parts when supplied. I’ll use `numbered = "roman"` for the intro and `numbered = false` for inserts, with color ranges counted from 1 within each part.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `python - <<'PY'
> p='config.toml'
> s=open(p).read(); a=s.index('# some books have intro'); b=s.index('# the "cover page"',a)
> s=s[:a]+'''# For complex books, list parts in physical order instead of setting num_pages.
> # Their lengths override num_pages (including the placeholder above).
> # Names are descriptive and may repeat. Only num_pages is required per part.
> # physical_book_parts = [
> #   { name = "intro",  num_pages = 8, numbered = "roman" },
> #   { name = "main",   num_pages = 50, color_pages = "5-8,13-14" },
> #   { name = "images", num_pages = 10, numbered = false, color_pages = true },
> #   { name = "main",   num_pages = 70 },
> # ]
> # numbered defaults to true. Arabic numbering continues across parts, skipping
> # Roman and unnumbered pages. Those go last in their original physical order.
> # Here physical page 69 is printed and output page 51. The intro occupies
> # output pages 121-128 and the images occupy 129-138.
> # color_pages defaults to false. Use true for the whole part or a page spec
> # counting from 1 within the part. These add to the global color_pages list.
> # Each loaded part has first_physical_page, first_printed_page (None if
> # unnumbered, 1 for Roman I) and first_output_page.
>
> # Legacy position of the first Arabic page, inferred when parts are listed.
> physical_first_page = 1
>
> '''+s[b:];open(p,'w').write(s)
> p='src/epub_fxl_scanner/shared.py';s=open(p).read().replace('assert config.physical_first_page < config.num_pages','assert config.physical_first_page <= config.num_pages')
> i=s.index('def _expand_config_references')
> s=s[:i]+'''def _book_part_total(parts):
>     if not isinstance(parts, list):
>         raise ValueError("physical_book_parts must be a list")
>     total = 0
>     for index, part in enumerate(parts):
>         if not isinstance(part, dict) or type(part.get("num_pages")) is not int or part["num_pages"] <= 0:
>             raise ValueError(f"physical_book_parts[{index}] requires a positive integer num_pages")
>         total += part["num_pages"]
>     return total
>
>
> def _set_book_part_defaults(config):
>     parts = config.physical_book_parts
>     if not parts:
>         return
>
>     # Reserve the first output pages for the continuous Arabic sequence.
>     physical = arabic = roman = 1
>     extra = 1 + sum(part["num_pages"] for part in parts if part.get("numbered", True) is True)
>     config.physical_first_page = None
>     for index, part in enumerate(parts):
>         size = part["num_pages"]
>         numbered = part.setdefault("numbered", True)
>         part.setdefault("color_pages", False)
>         part["first_physical_page"] = physical
>         if numbered is True:
>             if config.physical_first_page is None:
>                 config.physical_first_page = physical
>             part["first_printed_page"] = part["first_output_page"] = arabic
>             arabic += size
>         else:
>             if numbered == "roman":
>                 part["first_printed_page"] = roman
>                 roman += size
>             elif numbered is False:
>                 part["first_printed_page"] = None
>             else:
>                 raise ValueError(f'physical_book_parts[{index}].numbered must be true, false or "roman"')
>             part["first_output_page"] = extra
>             extra += size
>         physical += size
>
>
> '''+s[i:]
> s=s.replace('            resolved[name] = expand(values[name])','''            if name == "num_pages" and values.get("physical_book_parts"):
>                 resolved[name] = _book_part_total(resolve("physical_book_parts"))
>             else:
>                 resolved[name] = expand(values[name])''')
> s=s.replace('        values = _expand_config_references(values)','''        parts = values.setdefault("physical_book_parts", [])
>         if parts != []:
>             values.setdefault("num_pages", 0)
>         values = _expand_config_references(values)
>         if not isinstance(parts, list):
>             raise ValueError("physical_book_parts must be a list")''')
> s=s.replace('    # allow appending some pages','''    if not hasattr(config, "physical_book_parts"):
>         config.physical_book_parts = []
>     _set_book_part_defaults(config)
>
>     # allow appending some pages''',1)
> i=s.index('    if not hasattr(config, "grayscale_pages")')
> s=s[:i]+'''    for index, part in enumerate(config.physical_book_parts):
>         spec = part["color_pages"]
>         if spec is False:
>             continue
>         if spec is True:
>             spec = "all"
>         if not isinstance(spec, str):
>             raise ValueError(f"physical_book_parts[{index}].color_pages must be a boolean or page spec")
>         pages = parse_page_sequence(spec, part["num_pages"])
>         if 0 in pages:
>             raise ValueError(f"physical_book_parts[{index}].color_pages starts at page 1")
>         config.color_pages.extend(part["first_output_page"] + page - 1 for page in pages)
>     if config.physical_book_parts:
>         config.color_pages = sorted(set(config.color_pages))
>
> '''+s[i:]
> open(p,'w').write(s)
> PY
> grep -n 'physical_book_parts' src/epub_fxl_scanner/shared.py; grep -A195 '^def parse_page_sequence' src/epub_fxl_scanner/shared.py | tail -50`
> - Ran `echo 'physical_book_parts = [{num_pages=8, numbered="roman"}, {num_pages=50, color_pages="1-3"}]' >/tmp/fxlcheck.toml; PYTHONPATH=src python -c 'from epub_fxl_scanner.shared import load_config;c=load_config("/tmp/fxlcheck.toml");print(c.color_pages)'`
> - Ran `sed -n '296,325p' src/epub_fxl_scanner/shared.py; grep -n scan_top_edge config.toml; echo 'scan_top_edge="inside"' >>/tmp/fxlcheck.toml; PYTHONPATH=src python -c 'from epub_fxl_scanner.shared import load_config;c=load_config("/tmp/fxlcheck.toml");print(c.color_pages)'`
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/shared.py'
> s=open(p).read().replace('    if not isinstance(parts, list):\n        raise ValueError("physical_book_parts must be a list")\n    total','    total').replace('        if parts != []:\n            values.setdefault("num_pages", 0)\n        values = _expand_config_references(values)\n        if not isinstance(parts, list):\n            raise ValueError("physical_book_parts must be a list")','''        if not isinstance(parts, list):
>             raise ValueError("physical_book_parts must be a list")
>         if parts:
>             # Include num_pages in the keys resolved during reference expansion.
>             values.setdefault("num_pages", 0)
>         values = _expand_config_references(values)''')
> open(p,'w').write(s)
> PY
> cat > tests/test_book_parts.py <<'PY'
> import sys
> import tempfile
> import unittest
> from pathlib import Path
>
> ROOT = Path(__file__).resolve().parents[1]
> sys.path.insert(0, str(ROOT / "src"))
> from epub_fxl_scanner.shared import load_config
>
>
> class BookPartsTest(unittest.TestCase):
>     def load(self, layout):
>         template = (ROOT / "config.toml").read_text()
>         with tempfile.TemporaryDirectory() as directory:
>             path = Path(directory) / "config.toml"
>             path.write_text(template.replace("num_pages = 0", layout, 1))
>             return load_config(path)
>
>     def test_simple(self):
>         config = self.load("num_pages = 100")
>         self.assertEqual(config.num_pages, 100)
>         self.assertEqual(config.physical_book_parts, [])
>
>     def test_mixed_numbering(self):
>         config = self.load("""
>             after_book = { expr = "{num_pages} + 1" }
>             physical_book_parts = [
>                 { name = "intro", num_pages = 8, numbered = "roman" },
>                 { name = "main", num_pages = 50, color_pages = "5-8,13-14" },
>                 { name = "images", num_pages = 10, numbered = false, color_pages = true },
>                 { name = "main", num_pages = 70, color_pages = "1" },
>             ]
>         """)
>         self.assertEqual(config.num_pages, 138)
>         self.assertEqual(config.after_book, 139)
>         self.assertEqual(config.physical_first_page, 9)
>         self.assertEqual([
>             (p["first_physical_page"], p["first_printed_page"], p["first_output_page"])
>             for p in config.physical_book_parts
>         ], [(1, 1, 121), (9, 1, 1), (59, None, 129), (69, 51, 51)])
>         self.assertEqual([p for p in config.color_pages if p <= 138],
>                          [5, 6, 7, 8, 13, 14, 51, *range(129, 139)])
>
>     def test_parts_override_placeholder(self):
>         config = self.load("num_pages = 0\nphysical_book_parts = [{num_pages = 1}]")
>         self.assertEqual(config.num_pages, 1)
>         self.assertIs(config.physical_book_parts[0]["numbered"], True)
>         self.assertIs(config.physical_book_parts[0]["color_pages"], False)
>
>     def test_invalid_parts(self):
>         for fields in ('num_pages = 0', 'num_pages = true', 'num_pages = 4, numbered = 1',
>                        'num_pages = 4, color_pages = "0"'):
>             with self.subTest(fields=fields), self.assertRaises(ValueError):
>                 self.load("physical_book_parts = [{" + fields + "}]")
> PY
> python -m unittest discover -s tests -p test_book_parts.py; git diff --check`
>
> </details>
>
> The layout tests pass. They confirm that physical page 69 maps to printed and output page 51, and that cover expressions can use the derived page count. I’ll run the full suite now.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `python -m unittest discover -s tests 2>&1 | tail -18; git diff --stat`
> - Ran `ls -d /nix/store/*tomlkit*/lib/python*/site-packages | head; git diff config.toml | head -38`
> - Ran `PYTHONPATH=/nix/store/zbna8ld0al5caf421lrhz1iswqrbs2dh-python3.14-tomlkit-0.15.2/lib/python3.14/site-packages python -m unittest discover -s tests 2>&1 | tail -14`
>
> </details>
</details>

Added `physical_book_parts` to `config.toml` and `load_config()` in `shared.py`.

Simple books still only need `num_pages`. Complex books can use:

```toml
physical_book_parts = [
  { name = "intro",  num_pages = 8, numbered = "roman" },
  { name = "main",   num_pages = 50, color_pages = "5-8,13-14" },
  { name = "images", num_pages = 10, numbered = false, color_pages = true },
  { name = "main",   num_pages = 70 },
]
```

The loader derives `num_pages = 138` and calculates each part’s page numbers.

| Part | Physical | Printed | Output |
|---|---|---|---|
| intro | 1–8 | I–VIII | 121–128 |
| main | 9–58 | 1–50 | 1–50 |
| images | 59–68 | — | 129–138 |
| main | 69–138 | 51–120 | 51–120 |

Color page specifications are relative to each part and automatically translated into global output page numbers.

**Scope:** The configuration and page mappings are implemented. Actual scan-file reordering remains outside this change.

All four new tests pass. Three unrelated existing tests fail because `bin/import-metadata.py` is missing.

> > I found existing edits for `physical_first_page` in both files
>
> yeah, that was my draft for this change, but "on the way" i noticed that the situation with book parts is too complex to reduce it to an integer config value like `physical_first_page`
>
> ideally the user should not have to enter a `num_pages` value for every part, because that can require calculations (more work, risk of errors), so we could merge `num_pages` and `numbered` into `numbered` ranges like
>
> - `numbered = "I-XX"` (20 pages with roman page numbers) (also accepting "alias" values like `"I-20"` or `"I+19"`)
> - `numbered = "1-100"` (100 pages with arabic page numbers)
> - `numbered = false, num_pages = 10` (10 pages without printed page numbers)

<details><summary>2 previous messages</summary>

> I’ll replace the draft `physical_first_page` setting with printed ranges, keep explicit counts for unnumbered inserts, and test the Roman aliases and Arabic page continuity.
>
> <details><summary>Explored 2 searches, ran a command</summary>
>
> <details><summary>Explored 2 searches</summary>
>
> - Searched for `physical_first_page|_book_part_total|numbered|physical_book_parts` in `shared.py`
> - Searched for `roman` in `src`
>
> </details>
>
> - Ran `cat > /tmp/fxl-parts-functions <<'PY'
> def _printed_number(label):
>     if label.isdecimal():
>         return int(label)
>     if not re.fullmatch(r"M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})", label):
>         raise ValueError(f"invalid Roman numeral {label!r}")
>     digits = dict(I=1, V=5, X=10, L=50, C=100, D=500, M=1000)
>     total = previous = 0
>     for letter in reversed(label):
>         value = digits[letter]
>         total += -value if value < previous else value
>         previous = value
>     return total
>
>
> def _printed_range(spec):
>     match = re.fullmatch(r"([IVXLCDM]+|[0-9]+)\s*([-+])\s*([IVXLCDM]+|[0-9]+)", spec.strip().upper())
>     if not match:
>         raise ValueError(f"invalid printed page range {spec!r}")
>     start, operator, end = match.groups()
>     roman = start.isalpha()
>     if end.isalpha() and (not roman or operator == "+"):
>         raise ValueError(f"expected a decimal endpoint or offset in {spec!r}")
>     first = _printed_number(start)
>     last = _printed_number(end)
>     if operator == "+":
>         last += first
>     if first < 1 or last < first:
>         raise ValueError(f"invalid printed page range {spec!r}")
>     return roman, first, last - first + 1
>
>
> def _set_book_part_defaults(parts):
>     """Resolve physical and printed ranges and return the total physical length."""
>     physical = arabic = roman = 1
>     extras = []
>     for index, part in enumerate(parts):
>         key = f"physical_book_parts[{index}]"
>         if not isinstance(part, dict):
>             raise ValueError(f"{key} must be a table")
>         numbered = part.setdefault("numbered", True)
>         size = part.get("num_pages")
>         if size is not None and (type(size) is not int or size <= 0):
>             raise ValueError(f"{key}.num_pages must be a positive integer")
>         if isinstance(numbered, str) and numbered != "roman":
>             try:
>                 is_roman, first, length = _printed_range(numbered)
>             except ValueError as exc:
>                 raise ValueError(f"{key}.numbered: {exc}") from exc
>             if size is not None and size != length:
>                 raise ValueError(f"{key}.num_pages disagrees with {numbered!r}")
>             part["num_pages"] = size = length
>         else:
>             if type(numbered) is not bool and numbered != "roman":
>                 raise ValueError(f"{key}.numbered must be a page range, boolean or 'roman'")
>             if size is None:
>                 raise ValueError(f"{key} requires num_pages or a printed page range")
>             is_roman = numbered == "roman"
>             first = roman if is_roman else arabic if numbered else None
>
>         part.setdefault("color_pages", False)
>         part["first_physical_page"] = physical
>         part["first_printed_page"] = first
>         physical += size
>         if is_roman or numbered is False:
>             extras.append(part)
>             if is_roman:
>                 roman = first + size
>         else:
>             if first != arabic:
>                 raise ValueError(f"{key}.numbered must start at Arabic page {arabic}")
>             part["first_output_page"] = first
>             arabic += size
>
>     output = arabic
>     for part in extras:
>         part["first_output_page"] = output
>         output += part["num_pages"]
>     return physical - 1
>
>
> PY
> python - <<'PY'
> p='src/epub_fxl_scanner/shared.py'
> s=open(p).read().replace('    "physical_first_page",\n','')
> s=s[:s.index('    if config.physical_first_page')] + s[s.index('\n_CONFIG_REFERENCE ='):]
> s=s[:s.index('def _book_part_total')] + open('/tmp/fxl-parts-functions').read() + s[s.index('def _expand_config_references'):]
> s=s.replace('_book_part_total(resolve','_set_book_part_defaults(resolve').replace('    _set_book_part_defaults(config)\n','')
> open(p,'w').write(s)
> p='config.toml'
> s=open(p).read().replace('Only num_pages is required per part.', 'Printed ranges include both endpoints.').replace('num_pages = 8, numbered = "roman"', 'numbered = "I-VIII"').replace('num_pages = 50, color_pages', 'numbered = "1-50", color_pages').replace('num_pages = 70 },','numbered = "51-120" },').replace('# numbered defaults to true. Arabic numbering continues across parts, skipping','''# "I-XX", "I-20" and "I+19" all mean 20 Roman pages (+ adds an offset).
> # For unnumbered inserts use numbered = false and give the page count.
> # With a count alone, Arabic numbering continues automatically.
> # Arabic ranges must start at 1 and continue without gaps, skipping''')
> s=s[:s.index('# Legacy position')] + s[s.index('# the "cover page"'):]
> open(p,'w').write(s)
> p='tests/test_book_parts.py'
> s=open(p).read().replace('num_pages = 8, numbered = "roman"', 'numbered = "I-VIII"').replace('num_pages = 50, color_pages','numbered = "1-50", color_pages').replace('num_pages = 70, color_pages','numbered = "51-120", color_pages').replace('        self.assertEqual(config.physical_first_page, 9)\n','')
> s=s.replace('    def test_invalid_parts(self):','''    def test_roman_aliases(self):
>         for spec in ("I-XX", "I-20", "I+19", "i-xx"):
>             with self.subTest(spec=spec):
>                 config = self.load(f'physical_book_parts = [{{numbered = "{spec}"}}, {{numbered = "1-100"}}]')
>                 intro, main = config.physical_book_parts
>                 self.assertEqual(config.num_pages, 120)
>                 self.assertEqual(intro["num_pages"], 20)
>                 self.assertEqual(intro["first_output_page"], 101)
>                 self.assertEqual(main["first_physical_page"], 21)
>                 self.assertEqual(main["first_output_page"], 1)
>
>     def test_invalid_parts(self):''').replace("for fields in ('num_pages = 0',", """for fields in ('numbered = "I-IIII"', 'numbered = "5-3"', 'numbered = "2-4"',
>                        'numbered = "1-3", num_pages = 2', 'numbered = false',
>                        'numbered = "1-3"}, {numbered = "5-8"', 'num_pages = 0',""")
> open(p,'w').write(s)
> PY
> python -m unittest discover -s tests -p test_book_parts.py; git diff --check`
>
> </details>
</details>

Updated the schema and removed `physical_first_page`.

```toml
physical_book_parts = [
  { name = "intro",  numbered = "I-XX" },
  { name = "main",   numbered = "1-100" },
  { name = "images", numbered = false, num_pages = 10, color_pages = true },
  { name = "main",   numbered = "101-250" },
]
```

- `"I-XX"`, `"I-20"` and `"I+19"` are equivalent.
- Printed ranges automatically determine each part’s `num_pages`.
- Unnumbered parts require an explicit `num_pages`.
- Arabic numbering is validated for gaps and overlaps.
- The total `config.num_pages` is derived automatically, 280 in this example.

Simple books remain unchanged.

All five book-part tests pass.

> i also need a way to specify "move book-part" operations. for example, i need to specify
>
> - "i have moved the images part to after the main part"
> - "i have moved the intro part to the end = after all other parts"
>
> how about we add config values like `moved_after = "main"` and `moved_after = "end"`
>
> so in this example, the ebook layout is
>
> 1. main part, pages 1-100, numbered 1-100
> 2. main part, pages 101-250, numbered 101-250
> 3. images part, output pages 251 to 260, not numbered
> 4. intro part, output pages 261 to 280, numbered I-XX
> 5. cover pages: `cover_inside_back_page = { expr = "{num_pages} + 1" }` etc
>
> so it should be possible for end users, to reconstruct the physical book layout from the ebook layout

<details><summary>2 previous messages</summary>

> I’ll add `moved_after` while keeping the parts list in physical order. I’ll test that `"main"` targets the last main section and that the resulting page ranges let readers reconstruct the physical layout.
>
> <details><summary>Explored 3 files, ran 2 commands</summary>
>
> <details><summary>Explored 3 files</summary>
>
> - Read `./src/epub_fxl_scanner/shared.py`
> - Read `./config.toml`
> - Read `./tests/test_book_parts.py`
>
> </details>
>
> - Ran `python - <<'PY'
> p='src/epub_fxl_scanner/shared.py'
> s=open(p).read().replace('    extras = []\n    for index, part in enumerate(parts):','    extras = set()\n    for index, part in enumerate(parts):').replace('            extras.append(part)','            extras.add(index)')
> a=s.index('            part["first_output_page"] = first'); b=s.index('def _expand_config_references',a)
> s=s[:a]+'''            arabic += size
>
>     _assign_output_pages(parts, extras)
>     return physical - 1
>
>
> def _assign_output_pages(parts, extras):
>     # Attach each move to the last physical occurrence of its target.
>     # Traversing these groups also handles moves whose targets move themselves.
>     targets = {}
>     for index, part in enumerate(parts):
>         if "name" in part:
>             if not isinstance(part["name"], str) or not part["name"].strip():
>                 raise ValueError(f"physical_book_parts[{index}].name must be a nonempty string")
>             targets[part["name"]] = index
>
>     after = defaultdict(list)
>     main, automatic, end = [], [], []
>     for index, part in enumerate(parts):
>         target = part.get("moved_after")
>         if target is None:
>             (automatic if index in extras else main).append(index)
>         elif target == "end":
>             end.append(index)
>         elif isinstance(target, str) and target in targets:
>             after[targets[target]].append(index)
>         else:
>             raise ValueError(f"physical_book_parts[{index}].moved_after has unknown target {target!r}")
>
>     pending = list(reversed(main + automatic + end))
>     output = 1
>     visited = 0
>     while pending:
>         index = pending.pop()
>         part = parts[index]
>         if index not in extras and output != part["first_printed_page"]:
>             raise ValueError(f"moved_after would shift Arabic page {part['first_printed_page']} to {output}")
>         part["first_output_page"] = output
>         output += part["num_pages"]
>         visited += 1
>         pending.extend(reversed(after[index]))
>     if visited != len(parts):
>         raise ValueError("Cycle in physical_book_parts moved_after targets")
>
>
> '''+s[b:]
> a=s.index('    # allow appending some pages')
> s=s[:a]+'''    # Select these ebook pages in order to recover the physical book.
>     if config.physical_book_parts:
>         config.physical_page_sequence = ",".join(
>             f"{part['first_output_page']}-{part['first_output_page'] + part['num_pages'] - 1}"
>             for part in config.physical_book_parts
>         )
>     else:
>         config.physical_page_sequence = "all"
>
> '''+s[a:]
> open(p,'w').write(s)
> p='config.toml';s=open(p).read().replace('numbered = "I-VIII"','numbered = "I-XX", moved_after = "end"').replace('numbered = "1-50"','numbered = "1-100"').replace('num_pages = 10, numbered = false, color_pages = true','numbered = false, num_pages = 10, color_pages = true, moved_after = "main"').replace('numbered = "51-120"','numbered = "101-250"')
> a=s.index('# Roman and unnumbered pages.');b=s.index('# color_pages defaults',a)
> s=s[:a]+'''# Roman and unnumbered pages. By default these follow the Arabic pages
> # in physical order. moved_after names the last occurrence of a part.
> # "end" puts a part after all other content, before the covers.
> # Moves to the same target retain physical order. Moves must preserve
> # Arabic page numbers. Here images occupy 251-260 and the intro 261-280.
> # To reconstruct the physical book, read ebook pages in this order
> # (config.physical_page_sequence): 261-280,1-100,251-260,101-250.
> '''+s[b:]
> open(p,'w').write(s)
> PY
> grep -n 'cover_inside_back_page' src/epub_fxl_scanner/shared.py | head`
>
> - Ran `sed -i 's/config.physical_page_sequence = "all"/config.physical_page_sequence = f"1-{config.num_pages}" if config.num_pages else ""/' src/epub_fxl_scanner/shared.py
> python - <<'PY'
> p='tests/test_book_parts.py';s=open(p).read().replace('shared import load_config','shared import load_config, parse_page_sequence')
> a=s.index('    def test_parts_override')
> s=s[:a]+'''    def test_moved_parts_round_trip(self):
>         config = self.load("""
>             cover_inside_back_page = { expr = "{num_pages} + 1" }
>             physical_book_parts = [
>                 { name = "intro", numbered = "I-XX", moved_after = "end" },
>                 { name = "main", numbered = "1-100" },
>                 { name = "images", numbered = false, num_pages = 10, color_pages = true, moved_after = "main" },
>                 { name = "main", numbered = "101-250" },
>             ]
>         """)
>         self.assertEqual(config.cover_inside_back_page, 281)
>         self.assertEqual(config.physical_page_sequence, "261-280,1-100,251-260,101-250")
>         self.assertEqual([p for p in config.color_pages if p <= 280], list(range(251, 261)))
>         ebook = []
>         for part in sorted(config.physical_book_parts, key=lambda p: p["first_output_page"]):
>             first = part["first_physical_page"]
>             ebook.extend(range(first, first + part["num_pages"]))
>         pages = parse_page_sequence(config.physical_page_sequence, 284)
>         self.assertEqual([ebook[p - 1] for p in pages], list(range(1, 281)))
>
>     def test_invalid_moves(self):
>         for layout in (
>             '{numbered = "I-V", moved_after = "missing"}',
>             '{name = "a", numbered = "I-V", moved_after = "b"}, '
>             '{name = "b", numbered = "VI-X", moved_after = "a"}',
>             '{name = "a", numbered = "1-10"}, {numbered = "I-V", moved_after = "a"}, '
>             '{numbered = "11-20"}',
>         ):
>             with self.subTest(layout=layout), self.assertRaisesRegex(ValueError, "moved_after"):
>                 self.load("physical_book_parts = [" + layout + "]")
>
> '''+s[a:];open(p,'w').write(s)
> PY
> python -m unittest discover -s tests -p test_book_parts.py; git diff --check`
>
> </details>
</details>

Added `moved_after` with the proposed syntax.

```toml
physical_book_parts = [
  { name = "intro",  numbered = "I-XX", moved_after = "end" },
  { name = "main",   numbered = "1-100" },
  { name = "images", numbered = false, num_pages = 10, moved_after = "main" },
  { name = "main",   numbered = "101-250" },
]
```

- `moved_after = "main"` targets the last occurrence of `main`.
- `moved_after = "end"` places the part after all other content, before covers.
- Unknown targets, circular moves and moves that disrupt Arabic page numbering are rejected.

The loader also derives a page specification for reconstructing the physical book from the ebook:

```python
config.physical_page_sequence = "261-280,1-100,251-260,101-250"
```

The original `physical_book_parts` list remains in physical order.

All seven book-part tests pass, including a round-trip reconstruction test.
