# Rewrite img2pdf print script

> rewrite the bash script bin/081-img2pdf-print.sh to a python script
>
> like all other python scripts, the python script should use load_config from src/epub_fxl_scanner/shared.py to load the repo config
>
> in the "print_two_pages_per_page" mode (nup=2 mode), instead of a blank page, the script should prepend the page `config.main_book_cover_page` before the first page

<details><summary>2 previous messages</summary>

> I’ll check the existing print workflow and Python script conventions, then port the script and verify the cover placement in two-up mode.
>
> <details><summary>Created a file, deleted a file, ran 7 commands</summary>
>
> - Ran `git status --short; rg --files --hidden -g '!.git' -g 'AGENTS.md' -g '*081*' -g 'shared.py' -g 'pyproject.toml'; ls bin; cat bin/081-img2pdf-print.sh; rg -n '081-img2pdf|print_two_pages_per_page|main_book_cover_page'`
> - Ran `cat bin/080-img2pdf.py; head -130 bin/082-print-parallel.py; sed -n '370,510p' src/epub_fxl_scanner/shared.py; ls -a; git ls-files -s bin/081-img2pdf-print.sh; cat doc/chat/Codex-Rewrite-img2pdf-script-in-Python.md | tail -65`
> - Ran `rg -n 'def resolve_pdf_page_number|resolve_pdf_page_number\(|pymupdf|def load_config' src/epub_fxl_scanner/shared.py bin/082-print-parallel.py shell.nix; git grep -n '081-img2pdf' -- ':!doc/chat'; python3 -c 'import pymupdf; print(pymupdf.__file__)'; ls /nix/store | rg 'python.*(pymupdf|pillow)' | head; for f in /AGENTS.md /media/AGENTS.md /media/ZYDFB0M9_24TB/AGENTS.md ../../../../../AGENTS.md ../../../../AGENTS.md ../../../AGENTS.md ../../AGENTS.md ../AGENTS.md AGENTS.md bin/AGENTS.md; do if test -f "$f"; then cat "$f"; fi; done`
> - Ran `sed -n '1012,1070p' src/epub_fxl_scanner/shared.py; head -45 src/epub_fxl_scanner/shared.py; cat shell.nix | head -100; python3 -V; command -v lp; git grep -n '080-img2pdf\|082-print-parallel' -- readme.md scripts .gitignore`
> - Wrote `./bin/081-img2pdf-print.py` (+51 -0)
> - Deleted `./bin/081-img2pdf-print.sh` (+0 -35)
> - Ran `chmod +x bin/081-img2pdf-print.py; command -v pdftk; command -v pdftotext; head -25 config.toml`
> - Ran `PYTHONPATH=/nix/store/3df52vjrzbs3v7109jiqaya6wr5wvgm7-python3.14-pymupdf-1.27.2.3/lib/python3.14/site-packages python3 - <<'PY'
> from pathlib import Path
> import os
> import runpy
> import subprocess
> import sys
> import tempfile
> import pymupdf
>
> script = Path("bin/081-img2pdf-print.py").resolve()
> config = Path("config.toml").read_text().replace("num_pages = 0", "num_pages = 2", 1)
> with tempfile.TemporaryDirectory() as tmp:
>     root = Path(tmp)
>     (root / "config.toml").write_text(config)
>     pdf = pymupdf.open()
>     for number in range(1, 11):
>         pdf.new_page().insert_text((50, 50), f"page {number}")
>     pdf.save(root / "080-img2pdf.pdf")
>     lp = root / "lp"
>     lp.write_text('#!/bin/sh\nfor arg do last="$arg"; done\nprintf "%s\\n" "$@" > lp-args\ncp "$last" submitted.pdf\n')
>     lp.chmod(0o755)
>     os.chdir(root)
>     os.environ["PATH"] = f"{tmp}:{os.environ['PATH']}"
>     def check(two_up, cover):
>         sys.argv = [str(script), "-d", "test-printer"]
>         main = runpy.run_path(str(script))["main"]
>         main.__globals__["print_two_pages_per_page"] = two_up
>         main()
>         with pymupdf.open("submitted.pdf") as submitted:
>             pages = [int(page.get_text().split()[1]) for page in submitted]
>         args = Path("lp-args").read_text().splitlines()
>         assert pages == ([cover] if two_up else []) + list(range(1, 11)), pages
>         assert ("number-up=2" in args) == two_up, args
>         assert f"sides=two-sided-{'short' if two_up else 'long'}-edge" in args, args
>         assert args[-3:-1] == ["-d", "test-printer"], args
>         if two_up:
>             assert not Path(args[-1]).exists()
>     check(True, 5)
>     (root / "config.toml").write_text(config.replace("cover_has_jacket = false", "cover_has_jacket = true"))
>     check(True, 9)
>     check(False, None)
>     print("Verified default cover, jacket cover, one-up mode, forwarded lp options, and PDF cleanup.")
> PY
> git diff --check
> git status --short -- bin/081-img2pdf-print.sh bin/081-img2pdf-print.py`
> - Ran `rg -n '^(# ?)?(cover_has_jacket|num_pages)' config.toml
> PYTHONPATH=/nix/store/0gg5y5qp0vncm891fhc0d7xj8rysahr6-python3.14-reportlab-5.0.0/lib/python3.14/site-packages:/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/0ilg6dz35xl5gxq0jq0ivj35mb54bljc-python3.14-charset-normalizer-3.4.9/lib/python3.14/site-packages python3 - <<'PY'
> from pathlib import Path
> import os, runpy, subprocess, sys, tempfile
> from reportlab.pdfgen.canvas import Canvas
>
> script = Path("bin/081-img2pdf-print.py").resolve()
> config = Path("config.toml").read_text().replace("num_pages = 0", "num_pages = 2", 1)
> with tempfile.TemporaryDirectory() as tmp:
>     os.chdir(tmp)
>     Path("config.toml").write_text(config)
>     pdf = Canvas("080-img2pdf.pdf")
>     for number in range(1, 11):
>         pdf.drawString(50, 50, str(number))
>         pdf.showPage()
>     pdf.save()
>     lp = Path("lp")
>     lp.write_text('#!/bin/sh\nfor arg do last="$arg"; done\nprintf "%s\\n" "$@" > lp-args\ncp "$last" submitted.pdf\n')
>     lp.chmod(0o755)
>     os.environ["PATH"] = f"{tmp}:{os.environ['PATH']}"
>     def check(two_up, cover):
>         sys.argv = [str(script), "-d", "test-printer"]
>         main = runpy.run_path(str(script))["main"]
>         main.__globals__["print_two_pages_per_page"] = two_up
>         main()
>         output = subprocess.check_output(["pdftotext", "submitted.pdf", "-"], text=True)
>         pages = list(map(int, output.split()))
>         args = Path("lp-args").read_text().splitlines()
>         assert pages == ([cover] if two_up else []) + list(range(1, 11)), pages
>         assert ("number-up=2" in args) == two_up, args
>         assert f"sides=two-sided-{'short' if two_up else 'long'}-edge" in args, args
>         assert args[-3:-1] == ["-d", "test-printer"], args
>         if two_up:
>             assert not Path(args[-1]).exists()
>     check(True, 5)
>     Path("config.toml").write_text(config.replace("cover_has_jacket = false", "cover_has_jacket = true"))
>     check(True, 9)
>     check(False, None)
>     print("Verified default cover, jacket cover, one-up mode, forwarded lp options, and PDF cleanup.")
> PY`
>
> </details>
</details>

Replaced the Bash script with [bin/081-img2pdf-print.py](./bin/081-img2pdf-print.py). It loads the repository config with `load_config()` and, in the default two-up mode, copies `config.main_book_cover_page` to the front of the print PDF so page 1 remains on the right.

Verified front and jacket cover selection, one-up mode, and `lp` argument forwarding with a test PDF and a stub printer command.
