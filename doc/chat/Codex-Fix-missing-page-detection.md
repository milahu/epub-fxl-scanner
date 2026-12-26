# Fix missing page detection

> modify to the python script bin/043-list-missing-pages.py
>
> the script should use all directories produced by the script bin/040-scan-pages.py, for example
> ```
> 040-scan-pages.20261226T132426Z+0100
> 040-scan-pages.20261226T133103Z+0100
> 040-scan-pages.20261226T140205Z+0100
> ```
>
> and only if a page is missing from all these directories, then the script should report that page as missing
>
> the script should count only files in these directories, for example
> ```
> 040-scan-pages.20261226T132426Z+0100/001.tiff
> 040-scan-pages.20261226T132426Z+0100/002.tiff
> ```
>
> but not files in subdirectories like
> ```
> 040-scan-pages.20261226T132426Z+0100/trash/003.tiff
> ```
>
> the script's `src` CLI parameter should be optional. if the `src` parameter is specified, then the script should count only files in the directory at `src`

<details><summary>2 previous messages</summary>

> I’ll check how both scripts handle scan directories and page numbers, then test the default and explicit `src` modes.
>
> <details><summary>Ran 7 commands</summary>
>
> - Ran `cat bin/043-list-missing-pages.py; grep -nE '040|strftime|tiff|mkdir|output|dest' bin/040-scan-pages.py; git status --short`
> - Ran `rg -n 'SCAN_TIMESTAMP|scan_dirs|scan_batches|def compress_paths|def load_config' src bin/04*.py; sed -n '220,240p' bin/040-scan-pages.py; python3 bin/043-list-missing-pages.py -h`
> - Ran `rg -n '040-scan-pages|page_num_width|config_path =' src/epub_fxl_scanner/shared.py bin/04[2-9]*py bin/055*.py | head -40; sed -n '741,758p' src/epub_fxl_scanner/shared.py`
> - Ran `sed -n '1227,1242p;380,394p' src/epub_fxl_scanner/shared.py; ls config*`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('bin/043-list-missing-pages.py')
> s=p.read_text().replace('    load_config,','    filename_of_page,\n    load_config,')
> s=s[:s.index('src = Path')] + r'''
> def main():
> ''' + s[s.index('    parser ='):]
> s=s[:s.index('        default=')] + '''        help="source directory (default: all timestamped 040-scan-pages directories)",
>     )
>     args = parser.parse_args()
>
>     if args.src is not None:
>         if not args.src.is_dir():
>             parser.error(f"not a directory: {args.src}")
>         sources = [args.src]
>     else:
>         pattern = "040-scan-pages." + "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z[+-]" + "[0-9]" * 4
>         sources = [path for path in Path.cwd().glob(pattern) if path.is_dir()]
>
>     config = load_config()
>     present = {
>         path.name
>         for source in sources
>         for path in source.iterdir()
>         if path.is_file()
>     }
>     missing = []
>     for page_num in range(1, config.num_pages + 1):
>         name = filename_of_page(page_num, config)
>         if name not in present:
>             missing.append(args.src / name if args.src is not None else Path(name))
>
> ''' + s[s.index('    if not missing:'):]
> s=s.replace('f"in {src}"','f"in {args.src or \'the scan directories\'}"')
> p.write_text(s)
> PY
> head -15 config.toml; git diff --check; python3 bin/043-list-missing-pages.py | head -c 250`
> - Ran `grep -E 'num_pages|scan_format' config.toml | head; head -36 bin/043-list-missing-pages.py`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> import tempfile,subprocess
> p=Path('bin/043-list-missing-pages.py').resolve()
> s=p.read_text().replace('import os\n','import os\nimport re\n')
> s=s[:s.index('        pattern =')] + r'''        pattern = re.compile(r"040-scan-pages\.\d{8}T\d{6}Z[+-]\d{4}")
>         sources = [
>             path for path in Path.cwd().iterdir()
>             if pattern.fullmatch(path.name) and path.is_dir()
>         ]''' + s[s.index('\n\n    config ='):]
> p.write_text(s)
> with tempfile.TemporaryDirectory() as d:
>  root=Path(d)
>  (root/'config.toml').write_text(Path('config.toml').read_text().replace('num_pages = 0','num_pages = 3'))
>  def run(*args):
>   out=subprocess.check_output(['python3',p,*args],cwd=d,text=True)
>   print(out)
>   return out
>  assert 'missing 3' in run()
>  a,b=[root/('040-scan-pages.20261226T'+t+'Z+0100') for t in ['132426','133103']]
>  (a/'trash').mkdir(parents=True)
>  b.mkdir()
>  for f in [a/'001.tiff',b/'002.tiff',a/'trash/003.tiff']: f.touch()
>  (a/'003.tiff').mkdir()
>  assert 'missing 1' in run()
>  assert 'missing 2' in run(a)
>  (b/'003.tiff').touch()
>  assert 'all 3' in run()
> PY
> git diff --check`
>
> </details>
</details>

Updated `bin/043-list-missing-pages.py`.

- Without `src`, checks all timestamped `040-scan-pages` directories and reports only pages missing from every directory.
- With `src`, checks only the specified directory.
- Ignores subdirectories, including `trash/`.

Verified both modes with temporary test directories, including pages distributed across multiple scans.
