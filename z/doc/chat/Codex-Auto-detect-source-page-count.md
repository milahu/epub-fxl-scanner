# Auto-detect source page count

> modify to the python script bin/view-pages.py
>
> currently, with `config.num_pages = 0` it shows zero pages, but it should auto-detect the number of pages from the source dir (it just should show all pages from the source dir)

<details><summary>2 previous messages</summary>

> I’ll check how the script finds and orders pages, then test the change with both zero and a positive page limit.
>
> <details><summary>Explored a file, a search, ran 4 commands</summary>
>
> - Ran `cat bin/view-pages.py; git status --short; ls AGENTS.md bin/AGENTS.md`
>
> - Ran `grep -A65 'def _find_paths' bin/view-pages.py; grep -n num_pages bin/view-pages.py; python3 -c 'import PySide6'`
>
> <details><summary>Explored a file, a search</summary>
>
> - Searched for `^def (get_page_num|parse_page_sequence)` in `shared.py`
> - Read `./bin/view-pages.py`
>
> </details>
>
> - Ran `sed -i '987i\        if num_pages == 0:\n            if page_spec is None or not self.paths:\n                return list(range(len(self.paths)))\n\n            # Paths are sorted numerically and page numbers may have gaps.\n            num_pages = get_page_num(self.paths[-1])' bin/view-pages.py
> git diff -- bin/view-pages.py; grep -A90 '^def parse_page_sequence' src/epub_fxl_scanner/shared.py | tail -65`
>
> - Ran `git diff --check -- bin/view-pages.py; python3 - <<'PY'
> import ast,re,tempfile
> from pathlib import Path
> from types import SimpleNamespace
> for f in ['src/epub_fxl_scanner/shared.py','bin/view-pages.py']:
>  t=ast.parse(Path(f).read_text())
>  for n in ast.walk(t):
>   if isinstance(n,ast.FunctionDef) and n.name in ['get_page_num','resolve_pdf_page_number','parse_page_sequence','_find_paths','_build_page_indices']:
>    exec(ast.unparse(n))
> config=SimpleNamespace(scan_format='jpg',num_pages=0)
> with tempfile.TemporaryDirectory() as d:
>  v=SimpleNamespace(source_dir=Path(d))
>  v.paths=_find_paths(v)
>  assert _build_page_indices(v,None)==[]
>  for name in ['010.jpg','002.JPG','001.jpg','004.png']:
>   (Path(d)/name).touch()
>  v.paths=_find_paths(v)
>  assert _build_page_indices(v,None)==[0,1,2]
>  assert _build_page_indices(v,'10,1')==[2,0]
>  config.num_pages=2
>  assert _build_page_indices(v,None)==[0,1]
> PY`
>
> </details>
</details>

Updated `bin/view-pages.py` so `config.num_pages = 0` automatically shows all matching page images in the source directory, including gaps in page numbering.

Positive page limits and `--pages` selections still work as before.

Page selection tests passed. GUI testing was unavailable because PySide6 is missing.
