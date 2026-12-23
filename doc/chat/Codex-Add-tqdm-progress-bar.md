# Add tqdm progress bar

> modify the python script bin/090-ocr.py
>
> add a progressbar, using the tqdm library
>
> use a separate variable for tqdm_kwargs like in the other python scripts in bin/

<details><summary>2 previous messages</summary>

> I’ll check how the other scripts configure `tqdm`, then apply the same pattern to the OCR script and verify it.
>
> <details><summary>Edited a file, ran 6 commands</summary>
>
> - Ran `cat bin/090-ocr.py; grep -n 'tqdm' bin/*.py | head -40; git status --short`
> - Ran `sed -n '137,157p' bin/0640-grayscale.py; python3 -c 'import tqdm'`
> - Wrote `./bin/090-ocr.py` (+13 -2)
> - Ran `python3 -m py_compile bin/090-ocr.py && git diff --check -- bin/090-ocr.py; ls .venv/bin/python*; find /nix/store -path '*/site-packages/tqdm/__init__.py' -print -quit 2>/dev/null`
> - Ran `ls -d /nix/store/*-python*-tqdm-*/lib/python*/site-packages 2>/dev/null | head; git diff --stat -- bin/090-ocr.py`
> - Ran `PYTHONPATH=$(echo /nix/store/2by2ir*-tqdm-*/lib/python*/site-packages) python3 - <<'PY'
> from tqdm import tqdm
> from multiprocessing import Pool
> from textwrap import dedent
> tasks = ['page: ok', None]
> num_workers = 2
> num_pages = 0
> run_tesseract = str_or_none = bool
> run_tesseract = repr if False else next
> def worker(x): return x
> run_tesseract = worker
> s = open('bin/090-ocr.py').read()
> exec(dedent(s[s.index('    tqdm_kwargs'):s.index('    t2 =')]))
> assert pbar.n == num_pages == 2
> PY`
> - Ran `PYTHONPATH=$(echo /nix/store/0bksfa*-tqdm-*/lib/python*/site-packages) python3 - <<'PY'
> from tqdm import tqdm
> from multiprocessing.dummy import Pool
> from textwrap import dedent
> tasks = ['page: ok', None]
> num_workers = 2
> num_pages = 0
> def run_tesseract(x): return x
> s = open('bin/090-ocr.py').read()
> exec(dedent(s[s.index('    tqdm_kwargs'):s.index('    t2 =')]))
> assert pbar.n == num_pages == 2
> PY`
>
> </details>
</details>

Added a `tqdm` progress bar to `bin/090-ocr.py`, using a separate `tqdm_kwargs` variable consistent with the other scripts.

The bar advances for each completed or skipped page. Status messages use `tqdm.write()` to preserve the progress display.

Syntax checks and a simulated progress test passed. Full OCR execution was not tested.
