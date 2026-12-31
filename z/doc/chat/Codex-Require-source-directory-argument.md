# Require source directory argument

> modify the python script bin/041-shift-page-numbers.py\
>
> the script should require two positional arguments:
>
> 1. the "page_delta" value. currently this is already read from sys.argv[1]
> 2. the "source" directory, which is currently hard-coded as `src = Path("040-scan-pages")`

<details><summary>2 previous messages</summary>

> I’ll check the script and its callers, then update the arguments and test the new usage.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat bin/041-shift-page-numbers.py; git grep -n '041-shift-page-numbers'; git status --short`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('bin/041-shift-page-numbers.py')
> s=p.read_text().replace('import shutil','import argparse\nimport shutil').replace('src = Path("040-scan-pages")\n\n\n','').replace('shift_page_number(page_num,','shift_page_number(src, page_num,')
> s=s[:s.index('    if len(sys.argv)')]+'''    parser = argparse.ArgumentParser()
>     parser.add_argument("page_delta", type=int)
>     parser.add_argument("source", type=Path)
>     args = parser.parse_args()
>
>     page_delta = args.page_delta
>     src = args.source
>     if not src.is_dir():
>         parser.error(f"not a directory: {src}")
>
> '''+s[s.index('    print(f"page_delta:'):]
> p.write_text(s)
> PY
> python3 bin/041-shift-page-numbers.py --help; git diff --check; grep -A8 'def filename_of_page' src/epub_fxl_scanner/shared.py`
> - Ran `python3 - <<'PY'
> import runpy,sys,tempfile,subprocess
> from pathlib import Path
> from types import SimpleNamespace
> script='bin/041-shift-page-numbers.py'
> main=runpy.run_path(script)['main']
> main.__globals__['load_config']=lambda:SimpleNamespace(scan_format='tiff',page_num_width=3)
> with tempfile.TemporaryDirectory() as d:
>  for args in [[],['5'],['5',d,'extra'],['5',d+'/missing']]:
>   assert subprocess.run([sys.executable,script,*args],capture_output=True).returncode==2
>  for i in (1,2): (Path(d)/f'{i:03}.tiff').write_text(str(i))
>  for delta,start in [('+1',2),('-1',1)]:
>   sys.argv=[script,delta,d]
>   main()
>   assert [(Path(d)/f'{i:03}.tiff').read_text() for i in (start,start+1)]==['1','2']
> PY`
>
> </details>
</details>

Updated `bin/041-shift-page-numbers.py` to require both positional arguments.

```bash
bin/041-shift-page-numbers.py -5 040-scan-pages
bin/041-shift-page-numbers.py +5 another-directory
```

The script also validates that the source directory exists.

Verified positive and negative shifts, missing arguments, and invalid directories.
