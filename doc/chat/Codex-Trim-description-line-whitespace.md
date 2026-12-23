# Trim description line whitespace

> modify the python script bin/import-book-metadata.py
>
> currently it can produce `config.description` values with lines with trailing whitespace. it should remove trailing whitespace from lines in `config.description`

<details><summary>2 previous messages</summary>

> I’ll check how the importer builds `config.description`, then test the fix with multiline text.
>
> <details><summary>Explored a file, a search, ran 7 commands</summary>
>
> - Ran `rg -n 'description|config\b' bin/import-book-metadata.py; git status --short; ls`
>
> - Ran `rg -n 'description|update_config' src/epub_fxl_scanner/metadata.py tests/*metadata*; tail -15 bin/import-book-metadata.py`
>
> <details><summary>Explored a file, a search</summary>
>
> - Searched for `def wrap_description` in `src`
> - Read `./tests/test_import_metadata.py`
>
> </details>
>
> - Ran `sed -i '/for line in text.split("\\n"):/a\        line = line.rstrip()' src/epub_fxl_scanner/metadata/description.py
> sed -i 's/lines.append(line\[:split.start()\])/lines.append(line[:split.start()].rstrip())/' src/epub_fxl_scanner/metadata/description.py
> sed -i '/    def test_keep_abbreviations_together/i\    def test_description_trailing_whitespace(self):\n        self.assertEqual(wrap_description("  eins\\t zwei   \\n \\t\\nEnde\\t", width=11),\n                         "  eins\\nzwei\\n\\nEnde")\n' tests/test_import_metadata.py
> python3 -m unittest discover -s tests -p test_import_metadata.py; git diff --stat -- src/epub_fxl_scanner/metadata/description.py tests/test_import_metadata.py`
>
> - Ran `ls -d /nix/store/*tomlkit*/lib/python*/site-packages | head; head -13 src/epub_fxl_scanner/metadata/__init__.py; PYTHONPATH=src/epub_fxl_scanner/metadata python3 -c 'from description import wrap_description; assert wrap_description("  eins\t zwei   \n \t\nEnde\t",11)=="  eins\nzwei\n\nEnde"'`
>
> - Ran `PYTHONPATH=$(ls -d /nix/store/*tomlkit*/lib/python3.14/site-packages | head -1) python3 -m unittest discover -s tests -p test_import_metadata.py 2>&1 | tail -12`
>
> - Ran `PYTHONPATH=$(ls -d /nix/store/*tomlkit*/lib/python3.14/site-packages | head -1) python3 -m unittest discover -s tests -p test_import_metadata.py 2>&1 | grep -E 'FAIL|AssertionError'; rg -n 'description' src/epub_fxl_scanner/metadata/__init__.py`
>
> - Ran `d=$(mktemp -d); git archive HEAD src bin/import-book-metadata.py tests/test_import_metadata.py | tar -x -C "$d"; cd "$d"; PYTHONPATH=$(ls -d /nix/store/*tomlkit*/lib/python3.14/site-packages | head -1) python3 -m unittest discover -s tests -p test_import_metadata.py -k formatting -k wrapping 2>&1 | grep -E 'FAIL|AssertionError'`
>
> </details>
</details>

Fixed trailing whitespace in `config.description` using the importer’s `wrap_description()` helper. Leading indentation and blank lines are preserved.

Added a passing regression test. The metadata test suite has two pre-existing failures related to leading newlines, confirmed against the original code.
