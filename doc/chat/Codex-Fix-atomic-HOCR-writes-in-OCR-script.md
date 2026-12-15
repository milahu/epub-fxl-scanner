# Fix atomic HOCR writes in OCR script

> fix the python script bin/090-ocr.py
>
> currently, when i kill the script, it leaves incomplete output files like
> ```xml
> <?xml version="1.0" encoding="UTF-8"?>
> <!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN"
>     "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
> <html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">
>  <head>
>   <title></title>
>   <meta http-equiv="Content-Type" content="text/html;charset=utf-8"/>
>   <meta name='ocr-system' content='tesseract 5.5.3' />
>   <meta name='ocr-capabilities' content='ocr_page ocr_carea ocr_par ocr_line ocrx_word ocrp_dir ocrp_lang ocrp_wconf'/>
>  </head>
>  <body>
> ```
>
> so the script should call tesseract in a way that tesseract first writes its HOCR output to a temporary file (on the same filesystem, not in /tmp) and only when the tesseract process exited successfully (with returncode zero) then the script should move the temporary output file to the final output file = "atomic write"

<details><summary>2 previous messages</summary>

> I’ll check how the script runs Tesseract and skips existing files, then test the atomic write on success, failure, and interruption.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat bin/090-ocr.py; git status --short; ls *AGENTS* bin/AGENTS*`
> - Ran `sed -i '/^import subprocess/a from tempfile import TemporaryDirectory' bin/090-ocr.py
> sed -i '/    with open(out_hocr, "wb") as f:/,/^        )$/ {s/^/    /;s/        with open(out_hocr, "wb") as f:/    with TemporaryDirectory(dir=out_hocr.parent) as tmp_dir:\n        tmp_hocr = Path(tmp_dir) \/ out_hocr.name\n        with tmp_hocr.open("wb") as f:/; /^            )$/a\        tmp_hocr.replace(out_hocr)
> }' bin/090-ocr.py
> git diff --check; git diff bin/090-ocr.py; python3 -B -c 'import runpy;runpy.run_path("bin/090-ocr.py")'`
> - Ran `sed -i 's/Path(tmp_dir) \/ out_hocr.name/Path(tmp_dir) \/ "output.tmp"/' bin/090-ocr.py
> python3 -B - <<'PY'
> import os,runpy,subprocess,tempfile,sys
> from pathlib import Path
> from unittest.mock import MagicMock
> from types import SimpleNamespace
> for m in ['psutil','requests','epub_fxl_scanner.shared']: sys.modules[m]=MagicMock()
> run=runpy.run_path('bin/090-ocr.py')['run_tesseract']
> with tempfile.TemporaryDirectory() as d:
>  p=Path(d)/'tesseract'
>  p.write_text("""#!/bin/sh
> printf partial
> test ! -e "$1.hocr" || exit 7
> case "$1" in
> fail) exit 1;;
> kill) kill -9 $$;;
> esac
> printf complete
> """)
>  p.chmod(0o755)
>  os.chdir(d)
>  os.environ['PATH']=d+':'+os.environ['PATH']
>  for name,code in [('fail',1),('kill',-9),('ok',0)]:
>   out=Path(name+'.hocr')
>   task=(name,out,SimpleNamespace(scan_resolution=300,ocr_lang='eng',tessdata_dir=d))
>   try: run(task)
>   except subprocess.CalledProcessError as e: assert e.returncode==code and not out.exists()
>   else: assert code==0 and out.read_text()=='partialcomplete' and run(task) is None
>  assert len(list(Path('.').iterdir()))==2
>  print('passed')
> PY
> git diff --check`
>
> </details>
</details>

Fixed `bin/090-ocr.py` to write HOCR output atomically.

- Tesseract writes to a temporary file on the destination filesystem.
- The script atomically renames it to the final `.hocr` file only after Tesseract exits with return code zero.
- Interrupted or failed runs cannot leave incomplete final files.

Verified success, failure, and forced termination using a mock Tesseract executable.

Existing incomplete `.hocr` files still need to be removed before rerunning OCR.
