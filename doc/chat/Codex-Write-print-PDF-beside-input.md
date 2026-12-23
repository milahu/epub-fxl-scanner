# Write print PDF beside input

> modify the python script bin/081-img2pdf-print.py
>
> print_pdf should not be a temporary file, instead, if the input PDF file is "path/to/input.pdf", then the print PDF file should be written to "path/to/input.with-cover.pdf"

<details><summary>2 previous messages</summary>

> I’ll check how the script creates and cleans up `print_pdf`, then update it to keep the PDF beside the input.
>
> <details><summary>Explored a file, ran 2 commands</summary>
>
> - Ran `grep -nE 'print_pdf|temp|input_pdf|Path|unlink' bin/081-img2pdf-print.py; git status --short; ls AGENTS.md bin/AGENTS.md`
>
> <details><summary>Explored a file</summary>
>
> - Read `./bin/081-img2pdf-print.py`
>
> </details>
>
> - Ran `sed -i '6d;44d;45c\    print_pdf = str(Path(pdf).with_suffix(".with-cover.pdf"))
> 46,53s/^    //' bin/081-img2pdf-print.py
> git diff --check -- bin/081-img2pdf-print.py
> python3 -B - <<'PY'
> import runpy, sys, types
> from unittest.mock import patch
> sys.modules['epub_fxl_scanner.shared'] = types.SimpleNamespace(load_config=lambda: types.SimpleNamespace(main_part_cover_page=2))
> sys.argv=['script','path/to/input.pdf']
> with patch('subprocess.run') as run:
>     runpy.run_path('bin/081-img2pdf-print.py',run_name='__main__')
>     assert [c.args[0][-1] for c in run.call_args_list]==['path/to/input.with-cover.pdf']*2
> PY`
>
> </details>
</details>

Updated `bin/081-img2pdf-print.py` to save and retain `path/to/input.with-cover.pdf` alongside `path/to/input.pdf`.

Verified that both `pdftk` and `lp` use the new path with a mocked test.
