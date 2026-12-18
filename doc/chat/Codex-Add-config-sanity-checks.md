# Add config sanity checks

> modify the python script bin/040-scan-pages.py
>
> the script should do a simple "sanity check" of the config. for example, it should exit with an error message if the page width is zero, or if the page height is zero, etc

<details><summary>2 previous messages</summary>

> I’ll check how the script loads its config and uses page dimensions, then add validation and test the error messages.
>
> <details><summary>Edited a file, ran 5 commands</summary>
>
> - Ran `git status --short; ls; wc -l bin/040-scan-pages.py; grep -nE 'config|width|height|^def |^import ' bin/040-scan-pages.py | head -110`
> - Ran `sed -n '13,55p;138,190p' bin/040-scan-pages.py; grep -nE 'page_width_mm|page_height_mm|scan_resolution|num_pages|page_num_width|margined_scan' src/epub_fxl_scanner/shared.py | head -65; python3 bin/040-scan-pages.py --help | head`
> - Ran `sed -n '303,370p' src/epub_fxl_scanner/shared.py; head -40 src/epub_fxl_scanner/shared.py; ls /nix/store/*-python3-*/bin/python3 2>/dev/null | head`
> - Ran `grep -E '^(page_(width|height)|unbinded_page_width_mm|scan_resolution|num_pages|scan_margin)' config.toml; sed -n '388,425p' src/epub_fxl_scanner/shared.py; ls -d /nix/store/*-python3-*-env/lib/python*/site-packages/tqdm | head -1`
> - Wrote `./bin/040-scan-pages.py` (+16 -1)
> - Ran `export PYTHONPATH=/nix/store/06wk3wpx8jr0vrdw0l914zdls9z7rx0a-python3-3.14.7-env/lib/python3.14/site-packages
> python3 - <<'PY'
> import subprocess,tempfile,pathlib,sys
> script=pathlib.Path('bin/040-scan-pages.py').resolve()
> base=pathlib.Path('config.toml').read_text()
> with tempfile.TemporaryDirectory() as d:
>  for w,h,r,n,expected in [(0,200,600,0,'page_width_mm'),(140,0,600,0,'page_height_mm'),(4,200,600,0,'unbinded_page_width_mm'),(140,200,0,0,'scan_resolution'),(140,200,600,-1,'cannot be negative'),(140,200,600,0,'requires a positive'),(140,200,600,100,'no previous scan')]:
>   pathlib.Path(d,'config.toml').write_text(base.replace('page_width_mm = 0',f'page_width_mm = {w}').replace('page_height_mm = 0',f'page_height_mm = {h}').replace('scan_resolution = 600',f'scan_resolution = {r}').replace('num_pages = 0',f'num_pages = {n}'))
>   p=subprocess.run([sys.executable,script,'dummy','--continue'],cwd=d,capture_output=True,text=True)
>   print(p.stderr.splitlines()[-1])
>   assert p.returncode==2 and expected in p.stderr,p.stderr
> PY
> git diff --check`
>
> </details>
</details>

Updated `bin/040-scan-pages.py` to validate the config before scanning.

It rejects zero or negative page dimensions, unbound page width, scan dimensions, and scan resolution. It also rejects negative page counts, while preserving zero for new scans with an unknown page count.

Example error:

```text
040-scan-pages.py: error: config.page_width_mm must be positive (got 0)
```

All seven validation tests passed.
