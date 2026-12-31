# Restore physical page order

> modify the python script bin/080-img2pdf.py
>
> the script should honor a config.toml file that contains
> ```ini
> physical_book_parts = [
>   { name = "intro",  numbered = false, num_pages = 6, moved_after = "end" },
>   { name = "main",   numbered = "1-226" },
> ]
> ```
>
> and in the generated PDF file, it should move the pages back to their "physical book" positions. so in this example, it should move the intro from the last 6 pages (227 228 229 230 231 232) to the first 6 pages, so the input page range 1-226 becomes the output page range 7-232. if the script does this kind of "physical page order restoration", then the script should print a brief summary of what was done, so the user can see which range of "scanned pages" correspond to which range of "physical pages"
>
> the existing CLI argument `--pages PAGE_SPEC` applies to the "scan order" of pages (where page 1 is always page 1 of the main part, to preserve the page numbers of the main part). we should document this in the helptext.
>
> we should NOT add another CLI argument `--physical-pages PAGE_SPEC` , because the numbering of the physical pages is either ambiguous (roman versus arabic numbers) or some physical pages can have no page numbers at all (in theory they have negative page numbers....)

<details><summary>4 previous messages</summary>

> I’ll check how the script loads configuration and selects pages, then implement the reorder and verify that `--pages` still uses scan numbers.
>
> <details><summary>Edited a file, ran 6 commands</summary>
>
> - Ran `wc -l bin/080-img2pdf.py; rg -n 'physical_book_parts|moved_after' | head -50; grep -nE 'def |pages|config' bin/080-img2pdf.py; git status --short`
> - Ran `sed -n '169,219p;375,390p' src/epub_fxl_scanner/shared.py; sed -n '1,45p;192,255p' bin/080-img2pdf.py; ls tests | grep pdf; python -c 'import reportlab'`
> - Ran `sed -n '151,169p' src/epub_fxl_scanner/shared.py; ls -d .venv*; find /nix/store -maxdepth 1 -iname '*reportlab*' | head; ls tests | head; rg 'physical_page_sequence' bin`
> - Ran `python -V; python -c 'import PIL'; head -30 tests/test_book_parts.py; head -30 src/epub_fxl_scanner/shared.py; which pdfinfo pdfimages; sed -n '255,277p' bin/080-img2pdf.py`
> - Ran `ls /nix/store | grep -E 'python3.14-(pillow|reportlab|charset-normalizer)-[0-9.]+$' > /tmp/img2pdf-deps-$$; cat /tmp/img2pdf-deps-$$; grep -E '^(num_pages|cover_type)' config.toml`
> - Wrote `./bin/080-img2pdf.py` (+22 -3)
> - Ran `export PYTHONPATH=$(printf '%s:' /nix/store/{2fwiimdk*,a7gk72gh*,0bsl92cq*}/lib/python3.14/site-packages); python bin/080-img2pdf.py --help | head -15; sed -n '130,146p' bin/080-img2pdf.py; grep -n 'num_pages = 0' config.toml`
>
> </details>
>
> The config loader already calculates both positions for each part. I’ve used those values for the PDF order and will check the full example and a filtered PDF using images with distinct widths.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `export PYTHONPATH=$(printf '%s:' /nix/store/{2fwiimdk*,a7gk72gh*,0bsl92cq*}/lib/python3.14/site-packages); set -e
> script=$PWD/bin/080-img2pdf.py
> d=$(mktemp -d)
> sed 's/^num_pages = 240/physical_book_parts = [{name="intro", numbered=false, num_pages=6, moved_after="end"}, {name="main", numbered="1-226"}]/;s/^cover_type = .*/cover_type = "none"/' config.toml > "$d/config.toml"
> cd "$d"
> python - <<'PY'
> from PIL import Image
> for i in range(1,233): Image.new("RGB",(i,10)).save(f"{i:03}.png")
> PY
> python "$script" --src . --image-format png
> python "$script" --src . --image-format png --pages 1,226-227,232 --output subset.pdf
> python - <<'PY'
> import subprocess
> for file,expected in [('080-img2pdf.pdf',[*range(227,233),*range(1,227)]),('subset.pdf',[227,232,1,226])]:
>  w=[int(l.split()[3]) for l in subprocess.check_output(['pdfimages','-list',file],text=True).splitlines()[2:]]
>  assert w==expected,(len(w),w[:10])
>  print(file,len(w),'OK')
> PY`
> - Ran `sed -i 's/scan_order = scans_in_physical_order/ordered_scans = scans_in_physical_order/;s/in scan_order if args.pages/in ordered_scans if args.pages/' bin/080-img2pdf.py
> git diff --check -- bin/080-img2pdf.py
> export PYTHONPATH=$(printf '%s:' /nix/store/{2fwiimdk*,a7gk72gh*,0bsl92cq*}/lib/python3.14/site-packages); set -e
> script=$PWD/bin/080-img2pdf.py
> d=$(mktemp -d)
> sed 's/^num_pages = 240/physical_book_parts = [{name="intro", numbered=false, num_pages=6, moved_after="end"}, {name="main", numbered="1-226"}]/;s/^cover_type = .*/cover_type = "none"/' config.toml > "$d/config.toml"
> cd "$d"
> python - <<'PY'
> from PIL import Image
> for i in range(1,233): Image.new("RGB",(i,10)).save(f"{i:03}.png")
> PY
> python "$script" --src . --image-format png
> python "$script" --src . --image-format png --pages 1,226-227,232 --output subset.pdf
> python - <<'PY'
> import subprocess
> for file,expected in [('080-img2pdf.pdf',[*range(227,233),*range(1,227)]),('subset.pdf',[227,232,1,226])]:
>  w=[int(l.split()[3]) for l in subprocess.check_output(['pdfimages','-list',file],text=True).splitlines()[2:]]
>  assert w==expected,(len(w),w[:10])
>  print(file,len(w),'OK')
> PY`
>
> </details>
</details>

Updated `bin/080-img2pdf.py` to restore physical book order from `physical_book_parts` in `config.toml`.

Your example now prints:

```text
Restoring physical book order (full book):
  scanned 227-232 -> physical 1-6
  scanned 1-226 -> physical 7-232
```

- `--pages` continues to use scan numbers, as documented in its updated help text.
- No `--physical-pages` argument was added.
- Books without reordered parts retain their existing page order.

Verified the generated PDF page order for both the complete 232-page example and a filtered selection. Both passed.
