# Fix OCR output freshness checks

> modify the python script bin/090-ocr.py
>
> 1. the script should ignore input files (if their corresponding output file exists) before the main loop (with the tqdm progress bar), so if there are no input files to process then the script should exit early with the message "nothing to do", and if there are (for example) only 2 input files to process then the progress bar should show a total of 2 files
> 2. currently it does not check the mtime of existing output files. it should compare the mtime of each output file with its corresponding input file, and if the input file is newer than the output file, it should remove the old output file and generate a new output file. for this, maybe we can re-use the function remove_done_files from src/epub_fxl_scanner/shared.py

<details><summary>2 previous messages</summary>

> I’ll check how the OCR script maps inputs to outputs and whether `remove_done_files` handles stale files, then test the progress totals and early exit.
>
> <details><summary>Ran 6 commands</summary>
>
> - Ran `cat bin/090-ocr.py; grep -A65 'def remove_done_files' src/epub_fxl_scanner/shared.py; git status --short; ls`
> - Ran `grep -A25 'def latest_dst_exists' src/epub_fxl_scanner/shared.py; python3 -c 'import runpy;runpy.run_path("bin/090-ocr.py")'`
> - Ran `head -45 src/epub_fxl_scanner/shared.py; ls /nix/store | grep -E 'python3.*(psutil|env$)' | head`
> - Ran `python3 - <<'PY'
> p='bin/090-ocr.py'
> s=open(p).read().replace('    get_page_num,\n','').replace('    remove_done_files,\n','')
> a=s.index('# ----',s.index('return cfg\n\n\n'))
> b=s.index('    if out_hocr.exists():')
> c=s.index('    cmd = [')
> s=s[:a]+'''def needs_ocr(inp, out_hocr):
>     if latest_dst_exists(inp, out_hocr):
> '''+s[s.index('        with out_hocr.open'):c].replace('return None','return False').replace('        out_hocr.unlink()', '''    out_hocr.unlink(missing_ok=True)
>     return True''')+ '\n'+s[a:b]+s[c:]
> a=s.index('    script_dir',s.index('def main'))
> b=s.index('    # optional',a)
> s=s[:a]+'''    inputs = [
>         inp for inp in sorted(Path(src).glob(f"*.{config.scan_format}"))
>         if ".debug." not in inp.name and needs_ocr(inp, dst / (inp.stem + ".hocr"))
>     ]
>     if not inputs:
>         print("nothing to do")
>         return
>
>     dst.mkdir(exist_ok=True)
>
> '''+s[b:]
> a=s.index('    src_dir =')
> b=s.index('    tasks =',a)
> s=s[:a]+s[b:].replace('str(inp),','str(Path("..") / inp),')
> open(p,'w').write(s)
> PY
> git diff -- bin/090-ocr.py
> for d in /nix/store/*-python3-*-env; do if test -d "$d"/lib/python*/site-packages/psutil && test -d "$d"/lib/python*/site-packages/tqdm && test -d "$d"/lib/python*/site-packages/requests; then echo "$d"; break; fi; done`
> - Ran `git diff --check; /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 - <<'PY'
> import os,runpy,tempfile,io,contextlib
> from pathlib import Path
> from types import SimpleNamespace
> g=runpy.run_path('bin/090-ocr.py')['main'].__globals__
> with tempfile.TemporaryDirectory() as tmp:
>  os.chdir(tmp)
>  src=Path(g['src']); src.mkdir()
>  dst=g['dst']; dst.mkdir()
>  g['load_config']=lambda:SimpleNamespace(scan_format='png',ocr_lang='eng',scan_resolution=300,tessdata_dir='.')
>  g['download_tessdata_best']=lambda *args:None
>  g['psutil'].cpu_count=lambda **kwargs:2
>  exe=Path('tesseract')
>  exe.write_text('#!/bin/sh\ntest -f "$1" || exit 1\necho "new</html>"\n')
>  exe.chmod(0o755)
>  os.environ['PATH']=tmp+':'+os.environ['PATH']
>  for n,t in [('equal',10),('fresh',11),('stale',9),('missing',0),('x.debug.y',0)]:
>   i=src/(n+'.png'); i.touch(); os.utime(i,(10,10))
>   if t:
>    o=dst/(n+'.hocr'); o.write_text('old</html>\n'); os.utime(o,(t,t))
>  with contextlib.redirect_stderr(io.StringIO()) as err:g['main']()
>  assert '2/2' in err.getvalue(),err.getvalue()
>  os.chdir(tmp);g['dst']=dst
>  for n in ('stale','missing'):assert (dst/(n+'.hocr')).read_text()=='new</html>\n'
>  with contextlib.redirect_stdout(io.StringIO()) as out:g['main']()
>  assert out.getvalue()=='nothing to do\n'
>  o=dst/'equal.hocr';o.write_text('bad')
>  assert g['needs_ocr'](src/'equal.png',o) and not o.exists()
>  print('passed')
> PY`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 - <<'PY'
> import os,sys,importlib,tempfile,io,contextlib
> from pathlib import Path
> from types import SimpleNamespace
> sys.path.insert(0,str(Path('bin').resolve()))
> m=importlib.import_module('090-ocr')
> with tempfile.TemporaryDirectory() as tmp:
>  os.chdir(tmp)
>  s=Path(m.src);s.mkdir()
>  d=m.dst;d.mkdir()
>  m.load_config=lambda:SimpleNamespace(scan_format='png',ocr_lang='eng',scan_resolution=300,tessdata_dir='.')
>  m.download_tessdata_best=lambda *a:None
>  m.psutil.cpu_count=lambda **kw:2
>  e=Path('tesseract');e.write_text('#!/bin/sh\ntest -f "$1" || exit 1\necho "new</html>"\n');e.chmod(0o755)
>  os.environ['PATH']=tmp+':'+os.environ['PATH']
>  for n,t in [('equal',10),('fresh',11),('stale',9),('missing',0),('x.debug.y',0)]:
>   i=s/(n+'.png');i.touch();os.utime(i,(10,10))
>   if t:
>    o=d/(n+'.hocr');o.write_text('old</html>\n');os.utime(o,(t,t))
>  with contextlib.redirect_stderr(io.StringIO()) as err:m.main()
>  assert '2/2' in err.getvalue(),err.getvalue()
>  os.chdir(tmp);m.dst=d
>  for n in ('stale','missing'):assert (d/(n+'.hocr')).read_text()=='new</html>\n'
>  with contextlib.redirect_stdout(io.StringIO()) as out:m.main()
>  assert out.getvalue()=='nothing to do\n'
>  o=d/'equal.hocr';o.write_text('bad')
>  assert m.needs_ocr(s/'equal.png',o) and not o.exists()
>  print('passed')
> PY`
>
> </details>
</details>

Updated `bin/090-ocr.py`.

- Filters completed files before starting `tqdm`, so the progress bar shows only pending pages.
- Exits early with `nothing to do` when all outputs are current.
- Removes and regenerates outdated or incomplete `.hocr` files.

Reused `latest_dst_exists()` from `shared.py` to preserve the existing HOCR completeness check.

Verified all three behaviors with temporary files and a mock Tesseract executable.
