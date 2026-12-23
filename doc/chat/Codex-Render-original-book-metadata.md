# Render original book metadata

> modify the python script bin/update-readme.py
>
> it should also render config.original, which is one or more original books which the current book is based on, either because the current book was compiled from multiple original books, and/or because the current book was translated from an original book
>
> the output markdown should look like this for one original book:
> ```sql
> - Some other key: Some other value
> - Original: Some Author - Some Title: Some Subtitle (2000)
>   - Title: Some Title
>   - Subtitle: Some Subtitle
>   - Author: Some Author
>   - Date: 2000
>   - Publisher: Some Publisher
> ```
>
> ... and it should look like this for multiple original books:
> ```markdown
> - Some other key: Some other value
> - Original:
>   - Some Author - Some Title 1 (2000)
>     - Title: Some Title 1
>     - Author: Some Author
>     - Date: 2000
>     - Publisher: Some Publisher
>   - Some Author - Some Title 2 (2000)
>     - Title: Some Title 2
>     - Author: Some Author
>     - Date: 2000
>     - Publisher: Some Publisher
> ```

<details><summary>2 previous messages</summary>

> I’ll check how the script renders book metadata and how existing configs store originals, then test both Markdown layouts.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `cat bin/update-readme.py; git status --short; git grep -nE '(^original[ :]|"original":)' | head -30`
> - Ran `cat src/epub_fxl_scanner/book_name.py; grep -nE 'original|Namespace|class Config' config.toml src/epub_fxl_scanner/shared.py; head -65 src/epub_fxl_scanner/metadata/__init__.py; ls tests | grep readme; python3 -c 'import runpy;runpy.run_path("bin/update-readme.py")'`
> - Ran `sed -n '25,60p' src/epub_fxl_scanner/shared.py; sed -n '330,350p' config.toml; head -100 tests/test_update_readme.py; grep -n original tests/test_update_readme.py`
> - Ran `python3 - <<'PY'
> p='bin/update-readme.py'
> s=open(p).read().replace('from pathlib import Path','from pathlib import Path\nfrom types import SimpleNamespace').replace('        "Editor":','        "Title": "Titel",\n        "Subtitle": "Untertitel",\n        "Date": "Datum",\n        "Editor":')
> s=s.replace('def readme_sections(config):','''def original_lines(original, translate_label):
>     if not original:
>         return
>     books = original if isinstance(original, list) else [original]
>     multiple = len(books) > 1
>     if multiple:
>         yield "- Original:"
>     for data in books:
>         book = SimpleNamespace(title=None, subtitle=None, author=None, editor=None, date=None)
>         vars(book).update(data)
>         name, _ = book_titles(book)
>         prefix = "  -" if multiple else "- Original:"
>         yield f"{prefix} {name}".rstrip()
>         indent = "    " if multiple else "  "
>         for key in dict.fromkeys(("title", "subtitle", "author", "date", "publisher", *data)):
>             value = data.get(key)
>             if not value:
>                 continue
>             if key == "isbn":
>                 fields = isbn_fields(value) or [("ISBN", value)]
>             elif key == "goodreads":
>                 fields = goodreads_fields(value)
>             elif key == "language":
>                 fields = [("Language", LANGUAGE_NAMES.get(value, value))]
>             else:
>                 label = "Store URL" if key == "store_url" else key.replace("_", " ").capitalize()
>                 fields = metadata_fields(book, key, label)
>             for label, value in fields:
>                 if isinstance(value, list):
>                     value = ", ".join(map(str, value))
>                 yield f"{indent}- {translate_label(label)}: {value}"
>
>
> def readme_sections(config):''')
> s=s.replace('        # TODO render: original_language, original_title, original_subtitle, original_date, original_isbn, ...\n','').replace('    if metadata:', '    metadata.extend(original_lines(getattr(config, "original", None), translate_label))\n    if metadata:')
> open(p,'w').write(s)
> PY
> cat >> tests/test_update_readme.py <<'PY'
>
>     def test_original_books(self):
>         config = SimpleNamespace(
>             title="Book", subtitle=None, date=None, editor=None, description=None,
>             language="en", edition=None, extent=None, isbn=None, goodreads=None,
>             store_url=None, cover_image=None, main_book_cover_page=None, git_repo_mirror_urls=None,
>         )
>         first = dict(author="Writer", title="One", subtitle="Part I", date=2000, publisher="Press")
>         for original in (first, [first]):
>             config.original = original
>             self.assertEqual(readme_sections(config)["description"], """Book
>
> - Language: English
> - Original: Writer - One: Part I (2000)
>   - Title: One
>   - Subtitle: Part I
>   - Author: Writer
>   - Date: 2000
>   - Publisher: Press""")
>         config.original = [first, dict(title="Two", author="Writer", date=2001)]
>         self.assertEqual(readme_sections(config)["description"], """Book
>
> - Language: English
> - Original:
>   - Writer - One: Part I (2000)
>     - Title: One
>     - Subtitle: Part I
>     - Author: Writer
>     - Date: 2000
>     - Publisher: Press
>   - Writer - Two (2001)
>     - Title: Two
>     - Author: Writer
>     - Date: 2001""")
> PY
> python3 -m unittest discover -s tests -p test_update_readme.py; git diff --check -- bin/update-readme.py tests/test_update_readme.py`
> - Ran `sed -i '/def test_original_books/,$s/title="Book", subtitle=None/title="Book", author=None, subtitle=None/' tests/test_update_readme.py
> python3 -m unittest discover -s tests -p test_update_readme.py; git diff --check -- bin/update-readme.py tests/test_update_readme.py`
>
> </details>
</details>

Updated `bin/update-readme.py` to render `config.original` in both requested Markdown layouts.

- Supports `[original]` and multiple `[[original]]` TOML entries.
- Reuses existing book title formatting and metadata translations.
- Omits missing fields.

Added regression tests for both layouts. All README tests pass.
