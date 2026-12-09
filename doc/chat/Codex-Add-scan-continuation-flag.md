# Add scan continuation flag

> in the script "bin/040-scan-pages.py", add the CLI flag "--continue", to continue scanning the last scan. the script should require that the last scan's directory does not contain scans of all pages (config.num_pages is the number of all pages). the script should require the same scan config (in config.toml via load_config) as in the existing "040-scan-pages.{scan_time}/config.json" file. the script should update the value for "scanned_file_count" in the existing "040-scan-pages.{scan_time}/config.json" file.

<details><summary>2 previous messages</summary>

> I’ll check how the scanner records pages and scan settings, then add `--continue` and verify that it resumes an incomplete scan.
>
> <details><summary>Edited a file, explored a list, ran 3 commands</summary>
>
> <details><summary>Explored a list</summary>
>
> - Listed files
>
> </details>
>
> - Ran `cat bin/040-scan-pages.py; git status --short; rg -n 'scanned_file_count|def load_config|040-scan-pages\.' bin scripts`
>
> - Ran `rg -n 'num_pages|page_num_width|def load_config' src/epub_fxl_scanner/shared.py; rg -n '040-scan-pages|first_page' README* | head -30; for f in AGENTS.md bin/AGENTS.md; do if test -f "$f"; then cat "$f"; fi; done`
>
> - Wrote `./bin/040-scan-pages.py` (+75 -18)
>
> - Ran `python3 bin/040-scan-pages.py --help
> git diff --check
> python3 - <<'PY'
> import importlib.util
> import json
> import os
> import subprocess
> import sys
> import tempfile
> from pathlib import Path
> from types import SimpleNamespace
> from unittest.mock import patch
>
> spec = importlib.util.spec_from_file_location("scanner", "bin/040-scan-pages.py")
> scanner = importlib.util.module_from_spec(spec)
> spec.loader.exec_module(scanner)
> config = SimpleNamespace(num_pages=3, page_num_width=3, scan_format="jpg",
>     scan_resolution=300, scan_mode="Color", scan_source="ADF",
>     margined_scan_width_mm=100, margined_scan_height_mm=200)
>
> def scan(cmd):
>     start = int(next(arg.split("=")[1] for arg in cmd if arg.startswith("--batch-start=")))
>     pattern = next(arg.split("=")[1] for arg in cmd if arg.startswith("--batch="))
>     Path(pattern % start).touch()
>     return subprocess.CompletedProcess(cmd, 0)
>
> def run(*args, expected_error=None):
>     with patch.object(sys, "argv", ["040-scan-pages.py", "mock", *args]):
>         try:
>             scanner.main()
>         except SystemExit as error:
>             assert expected_error == error.code
>         else:
>             assert expected_error is None
>
> with tempfile.TemporaryDirectory() as work, patch.object(scanner, "load_config", return_value=config), patch.object(scanner, "get_image_viewer_argstr", return_value="viewer"), patch.object(scanner.subprocess, "run", side_effect=scan) as mocked:
>     os.chdir(work)
>     run("--continue", expected_error=2)
>     run("5")
>     batch, = Path.cwd().glob("040-scan-pages.*")
>     metadata = batch / "config.json"
>     original = json.loads(metadata.read_text())
>     config.scan_resolution = 600
>     run("--continue", expected_error=2)
>     config.scan_resolution = 300
>     run("--continue")
>     assert (batch / "006.jpg").is_file()
>     assert json.loads(metadata.read_text()) == dict(original, scanned_file_count=2)
>     run("--continue", "7")
>     assert (batch / "007.jpg").is_file()
>     run("--continue", expected_error=2)
>     assert mocked.call_count == 3
>     assert json.loads(metadata.read_text()) == dict(original, scanned_file_count=3)
>     assert list(Path.cwd().glob("040-scan-pages.*")) == [batch]
> PY`
>
> </details>
</details>

Added `--continue` to [bin/040-scan-pages.py](./bin/040-scan-pages.py).

```sh
bin/040-scan-pages.py --continue 'brother5:bus1;dev4'
```

The script resumes in the latest scan directory, starting after its highest numbered page. If the directory has no scans, it uses the original starting page. It refuses to resume if the directory already has at least `config.num_pages` scanned pages or if the current scan settings differ from those saved in `config.json`. It updates `scanned_file_count` in that same file.

Verified continuation, settings mismatch, and completion checks with a mocked `scanimage` command.

> ok, this works, only the final status message is wrong:
>
> ```java
> 040-scan-pages.py "brother5:bus1;dev3" --continue
> scanning to 040-scan-pages.20261209T200931Z+0100
> + scanimage '--device-name=brother5:bus1;dev3' --resolution=600 --format=tiff '--mode=True Gray' '--source=Automatic Document Feeder(left aligned,Duplex)' --MultifeedDetection=yes --SkipBlankPage=no --AutoDocumentSize=no --AutoDeskew=no -x 162 -y 241 --batch=040-scan-pages.20261209T200931Z+0100/%03d.tiff --progress --batch-print --batch-start=59
> scanimage: rounded value of br-x from 162 to 161.985
> scanimage: rounded value of br-y from 241 to 240.978
> Scanning infinity pages, incrementing by 1, numbering from 59
> Scanning page 59
> Scanned page 59. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/059.tiff
> Scanning page 60
> Scanned page 60. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/060.tiff
> Scanning page 61
> Scanned page 61. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/061.tiff
> Scanning page 62
> Scanned page 62. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/062.tiff
> Scanning page 63
> Scanned page 63. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/063.tiff
> Scanning page 64
> Scanned page 64. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/064.tiff
> Scanning page 65
> scanimage: sane_read: Document feeder out of documents
> Scanned page 65. (scanner status = 7)
> Batch terminated, 7 pages scanned
> --------------------------------------------------------------------------------
> scanned 64 pages in 9 seconds
> view scanned files:
>   feh 040-scan-pages.20261209T200931Z+0100/0{01,02,03,04,05,06,07,08,09,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64}.tiff
> done 040-scan-pages.20261209T200931Z+0100
> ```
>
> in this example, it scanned 6 pages (from page 59 to page 64)&#x20;
>
> but it says "Batch terminated, 7 pages scanned" (maybe that is confused with `scanner status = 7`?)
>
> and it says "scanned 64 pages" and the "view scanned files" command is the command to view all 64 pages

<details><summary>2 previous messages</summary>

> I’ll make the summary and viewer command use only the files created by the current run. I’ll also check where the “7 pages scanned” line comes from.
>
> <details><summary>Edited a file, ran 3 commands</summary>
>
> - Ran `sed -n '130,260p' bin/040-scan-pages.py; git status --short -- bin/040-scan-pages.py; command -v scanimage`
> - Ran `strings /run/current-system/sw/bin/scanimage | rg 'Batch terminated|scanner status'`
> - Wrote `./bin/040-scan-pages.py` (+7 -4)
> - Ran `git diff --check
> PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
> import importlib.util
> import io
> import json
> import os
> import sys
> import tempfile
> from contextlib import redirect_stdout
> from pathlib import Path
> from types import SimpleNamespace
> from unittest.mock import patch
>
> spec = importlib.util.spec_from_file_location("scanner", "bin/040-scan-pages.py")
> scanner = importlib.util.module_from_spec(spec)
> spec.loader.exec_module(scanner)
> config = SimpleNamespace(num_pages=100, page_num_width=3, scan_format="tiff",
>     scan_resolution=600, scan_mode="Gray", scan_source="ADF",
>     margined_scan_width_mm=162, margined_scan_height_mm=241)
>
> with tempfile.TemporaryDirectory() as work:
>     os.chdir(work)
>     batch = Path("040-scan-pages.20261209T200931Z+0100")
>     batch.mkdir()
>     metadata_path = batch / "config.json"
>     metadata = {key: getattr(config, key) for key in scanner.SCAN_CONFIG_KEYS if hasattr(config, key)}
>     metadata_path.write_text(json.dumps(dict(metadata, first_page=1, scanned_file_count=58)))
>     for page in range(1, 59):
>         (batch / f"{page:03}.tiff").touch()
>     new_paths = [batch / f"{page:03}.tiff" for page in range(59, 65)]
>
>     def scan(cmd):
>         assert "--batch-start=59" in cmd
>         for path in new_paths:
>             path.touch()
>         return SimpleNamespace(returncode=0)
>
>     output = io.StringIO()
>     with patch.object(sys, "argv", ["040-scan-pages.py", "mock", "--continue"]), patch.object(scanner, "load_config", return_value=config), patch.object(scanner.subprocess, "run", side_effect=scan), patch.object(scanner, "get_image_viewer_argstr", return_value="viewer") as viewer, redirect_stdout(output):
>         scanner.main()
>     viewer.assert_called_once_with(new_paths, config)
>     assert "scanned 6 pages in " in output.getvalue()
>     assert json.loads(metadata_path.read_text())["scanned_file_count"] == 64
> PY`
>
> </details>
</details>

Fixed the final summary and viewer command in [040-scan-pages.py](./bin/040-scan-pages.py). In your example, the script now reports **6 pages scanned** and opens pages **59–64**. `config.json` still records the batch total of **64**.

The “Batch terminated, 7 pages scanned” line comes from `scanimage` itself. I verified the script’s summary, viewer arguments, and saved count with a mocked run matching your example.

> ok, now the final status message is mostly correct
>
> but still, there seems to be an off-by-one error in the "Batch terminated, {N} pages scanned" message
> for example, when i scan 46 pages (from page 65 to page 110), then it says "Batch terminated, 47 pages scanned"

<details><summary>2 previous messages</summary>

> I’ll suppress `scanimage`’s misleading batch total while keeping its progress and error messages visible. The script’s final count will still come from the files written.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/040-scan-pages.py` (+10 -4)
> - Ran `git diff --check
> PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
> import importlib.util
> import io
> import json
> import os
> import subprocess
> import sys
> import tempfile
> from contextlib import redirect_stdout, redirect_stderr
> from pathlib import Path
> from types import SimpleNamespace
> from unittest.mock import patch
>
> spec = importlib.util.spec_from_file_location("scanner", "bin/040-scan-pages.py")
> scanner = importlib.util.module_from_spec(spec)
> spec.loader.exec_module(scanner)
> config = SimpleNamespace(num_pages=120, page_num_width=3, scan_format="tiff",
>     scan_resolution=600, scan_mode="Gray", scan_source="ADF",
>     margined_scan_width_mm=162, margined_scan_height_mm=241)
> popen = subprocess.Popen
> with tempfile.TemporaryDirectory() as work:
>     os.chdir(work)
>     batch = Path("040-scan-pages.20261209T200931Z+0100")
>     batch.mkdir()
>     metadata_path = batch / "config.json"
>     metadata = {key: getattr(config, key) for key in scanner.SCAN_CONFIG_KEYS if hasattr(config, key)}
>     metadata_path.write_text(json.dumps(dict(metadata, first_page=1, scanned_file_count=64)))
>     for page in range(1, 65):
>         (batch / f"{page:03}.tiff").touch()
>
>     def scan(cmd, **kwargs):
>         assert "--batch-start=65" in cmd
>         child = """
> import sys
> from pathlib import Path
> for page in range(65, 111):
>     Path(sys.argv[1], f"{page:03}.tiff").touch()
> print("Scanning page 111", file=sys.stderr)
> print("scanimage: sane_read: Document feeder out of documents", file=sys.stderr)
> print("Batch terminated, 47 pages scanned", file=sys.stderr)
> """
>         return popen([sys.executable, "-c", child, str(batch)], **kwargs)
>
>     stdout, stderr = io.StringIO(), io.StringIO()
>     with patch.object(sys, "argv", ["040-scan-pages.py", "mock", "--continue"]), patch.object(scanner, "load_config", return_value=config), patch.object(scanner.subprocess, "Popen", side_effect=scan), patch.object(scanner, "get_image_viewer_argstr", return_value="viewer") as viewer, redirect_stdout(stdout), redirect_stderr(stderr):
>         scanner.main()
>     viewer.assert_called_once_with([batch / f"{page:03}.tiff" for page in range(65, 111)], config)
>     assert "scanned 46 pages in " in stdout.getvalue()
>     assert "Batch terminated" not in stderr.getvalue()
>     assert "Document feeder out of documents" in stderr.getvalue()
>     assert "Scanning page 111" in stderr.getvalue()
>     assert json.loads(metadata_path.read_text())["scanned_file_count"] == 110
> PY`
>
> </details>
</details>

[040-scan-pages.py](./bin/040-scan-pages.py) now hides `scanimage`’s misleading “Batch terminated” count and keeps its progress and error messages visible.

I simulated your example. The script reported **46 pages scanned**, the viewer command included pages **65–110**, and `config.json` recorded **110** pages total.

> ok, now the misleading "Batch terminated, {N} pages scanned" message is gone, but now my terminal is spammed by progress messages from scanimage:
>
> ```yaml
> Scanning page 189
> Progress: 4.5%
> Progress: 9.0%
> Progress: 13.5%
> Progress: 18.1%
> Progress: 22.6%
> Progress: 27.1%
> Progress: 31.6%
> Progress: 36.1%
> Progress: 40.6%
> Progress: 45.1%
> Progress: 49.7%
> Progress: 54.2%
> Progress: 58.7%
> Progress: 63.2%
> Progress: 67.7%
> Progress: 72.2%
> Progress: 76.7%
> Progress: 81.3%
> Progress: 85.8%
> Progress: 90.3%
> Progress: 94.8%
> Progress: 99.3%
> Progress: 100.0%
> Progress: 100.0%
> Scanned page 189. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/189.tiff
> Scanning page 190
> Progress: 4.5%
> Progress: 9.0%
> Progress: 13.5%
> Progress: 18.1%
> Progress: 22.6%
> Progress: 27.1%
> Progress: 31.6%
> Progress: 36.1%
> Progress: 40.6%
> Progress: 45.1%
> Progress: 49.7%
> Progress: 54.2%
> Progress: 58.7%
> Progress: 63.2%
> Progress: 67.7%
> Progress: 72.2%
> Progress: 76.7%
> Progress: 81.3%
> Progress: 85.8%
> Progress: 90.3%
> Progress: 94.8%
> Progress: 99.3%
> Progress: 100.0%
> 040-scan-pages.20261209T200931Z+0100/190.tiff
> Progress: 100.0%
> Scanned page 190. (scanner status = 5)
> Scanning page 191
> Progress: 0.0%
> scanimage: sane_read: Document feeder out of documents
> Scanned page 191. (scanner status = 7)
> --------------------------------------------------------------------------------
> scanned 80 pages in 86 seconds
> view scanned files:
>   feh 040-scan-pages.20261209T200931Z+0100/1{11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,77,78,79,80,81,82,83,84,85,86,87,88,89,90}.tiff
> done 040-scan-pages.20261209T200931Z+0100
> ```

<details><summary>2 previous messages</summary>

> The stderr filter turned `scanimage`’s carriage returns into newlines. I’ll preserve the original line endings so the progress percentage updates in place again.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/040-scan-pages.py` (+9 -6)
> - Ran `git diff --check
> PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
> import importlib.util
> import io
> import os
> import subprocess
> import sys
> import tempfile
> from contextlib import redirect_stderr, redirect_stdout
> from types import SimpleNamespace
> from unittest.mock import patch
>
> spec = importlib.util.spec_from_file_location("scanner", "bin/040-scan-pages.py")
> scanner = importlib.util.module_from_spec(spec)
> spec.loader.exec_module(scanner)
> config = SimpleNamespace(page_num_width=3, scan_format="tiff", scan_resolution=600,
>     scan_mode="Gray", scan_source="ADF", margined_scan_width_mm=162, margined_scan_height_mm=241)
> progress = b"Scanning page 1\nProgress: 4.5%\rProgress: 100.0%\r\nscanimage: test diagnostic\n"
> output = progress + b"Batch terminated, 2 pages scanned\n"
> popen = subprocess.Popen
>
> def scan(cmd, **kwargs):
>     return popen([sys.executable, "-c", f"import sys; sys.stderr.buffer.write({output!r})"], **kwargs)
>
> with tempfile.TemporaryDirectory() as work:
>     os.chdir(work)
>     stderr = io.StringIO()
>     with patch.object(sys, "argv", ["040-scan-pages.py", "mock", "1"]), patch.object(scanner, "load_config", return_value=config), patch.object(scanner.subprocess, "Popen", side_effect=scan), redirect_stdout(io.StringIO()), redirect_stderr(stderr):
>         scanner.main()
>     assert stderr.getvalue().encode() == progress, repr(stderr.getvalue())
> PY`
>
> </details>
</details>

Fixed [040-scan-pages.py](./bin/040-scan-pages.py) so `scanimage`’s progress updates overwrite the same terminal line again. Scanner diagnostics still come through, and the misleading batch total stays hidden.

Verified with a simulated scanner process that emits carriage-return progress updates.

> ok, but now i always see "Progress: 99.3%" during the scan of a page, which after the scan is replaced with "Scanned page 238. (scanner status = 5)", but i would remove the "progress" output completely, since each page takes only a few seconds to scan (the live progress output makes more sense with flatbed scanners, where each scan takes many seconds)

<details><summary>2 previous messages</summary>

> I’ll remove `--progress` from the scanner command so the per-page status messages remain without the percentage updates.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/040-scan-pages.py` (+0 -1)
> - Ran `git diff --check`
>
> </details>
</details>

Removed `--progress` from [040-scan-pages.py](./bin/040-scan-pages.py). Per-page status messages, scanner errors, and the final scan count still appear. `git diff --check` passed.

> ok, lets further cleanup the terminal output. currently it looks like
> ```java
> Scanning page 289
> 040-scan-pages.20261209T200931Z+0100/289.tiff
> Scanned page 289. (scanner status = 5)
> Scanning page 290
> Scanned page 290. (scanner status = 5)
> 040-scan-pages.20261209T200931Z+0100/290.tiff
> Scanning page 291
> 040-scan-pages.20261209T200931Z+0100/291.tiff
> Scanned page 291. (scanner status = 5)
> Scanning page 292
> 040-scan-pages.20261209T200931Z+0100/292.tiff
> Scanned page 292. (scanner status = 5)
> Scanning page 293
> 040-scan-pages.20261209T200931Z+0100/293.tiff
> Scanned page 293. (scanner status = 5)
> ```
>
> but the "Scanning page {N}" prefix is useless, i would remove it
>
> and the "successful scan" output like "Scanned page 289. (scanner status = 5)" is useless too, i would also remove it
>
> so a successful scan should print only the output image path like "040-scan-pages.20261209T200931Z+0100/289.tiff", and only on errors, the script should print all the error messages from scanimage (which may be helpful for debugging)

<details><summary>2 previous messages</summary>

> I’ll filter the two routine per-page messages so each successful scan prints its image path. Scanner errors will still pass through.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/040-scan-pages.py` (+7 -2)
> - Ran `git diff --check
> PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
> import runpy
> status = runpy.run_path("bin/040-scan-pages.py")["SCANIMAGE_STATUS"]
> for line in ["Scanning page 289", "Scanned page 289. (scanner status = 5)", "Batch terminated, 7 pages scanned"]:
>     assert status.fullmatch(line), line
> for line in ["040-scan-pages.20261209T200931Z+0100/289.tiff", "Scanned page 293. (scanner status = 7)", "scanimage: sane_read: Document feeder out of documents"]:
>     assert status.fullmatch(line) is None, line
> PY`
>
> </details>
</details>

Successful pages now print only their image paths. [040-scan-pages.py](./bin/040-scan-pages.py) hides `Scanning page N` and the routine `scanner status = 5` message while preserving scanner errors and other status codes.

Verified the filter against your examples and an empty-feeder error.

> ok, now lets make the output even more compact. lets show only a live progress bar, using the "tqdm" library, with a fixed width of 80 columns. the expected total number of pages is config.num_pages, but the actual number of scanned pages can be bigger than that. in the "continue" mode, the script should show the full progress bar (still using config.num_pages as the expected total number of pages, and the initial progress should reflect the number of existing pages)

<details><summary>2 previous messages</summary>

> I’ll replace the image-path output with an 80-column `tqdm` bar. Resumed scans will start at the existing page count, and the counter will keep advancing past the expected total if more pages are scanned.
>
> <details><summary>Edited a file, explored 2 searches, 2 lists, ran 3 commands</summary>
>
> - Ran `rg -n 'tqdm|batch-print' bin pyproject.toml flake.nix; sed -n '195,280p' bin/040-scan-pages.py; python3 -c 'import tqdm'`
>
> <details><summary>Explored 2 searches, 2 lists</summary>
>
> - Searched for `tqdm`
> - Listed files
> - Listed files in `store`
> - Searched for `tqdm`
>
> </details>
>
> - Wrote `./bin/040-scan-pages.py` (+22 -33)
>
> - Ran `python3 -V; rg -n tqdm shell.nix; strings /run/current-system/sw/bin/scanimage | rg 'numbering from|incrementing'; git diff --check; ls -d /nix/store/*-python3.*-tqdm-*/lib/python*/site-packages | head -15`
>
> - Ran `PYTHONPATH=/nix/store/0bksfalic5kr2payqrh0y6b9rm60sj39-python3.14-tqdm-4.68.4/lib/python3.14/site-packages PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
> import runpy, io, os, sys, json, tempfile, subprocess
> from pathlib import Path
> from unittest.mock import patch
> from types import SimpleNamespace
> from contextlib import redirect_stdout, redirect_stderr
>
> main = runpy.run_path("bin/040-scan-pages.py")["main"]
> config = SimpleNamespace(num_pages=3, page_num_width=3, scan_format="tiff",
>     scan_resolution=600, scan_mode="Gray", scan_source="ADF",
>     margined_scan_width_mm=162, margined_scan_height_mm=241)
> popen = subprocess.Popen
> with tempfile.TemporaryDirectory() as work:
>     os.chdir(work)
>     batch = Path("040-scan-pages.20261209T200931Z+0100")
>     batch.mkdir()
>     (batch / "001.tiff").touch()
>     metadata_path = batch / "config.json"
>     metadata = {k: getattr(config, k) for k in main.__globals__["SCAN_CONFIG_KEYS"] if hasattr(config, k)}
>     metadata_path.write_text(json.dumps(dict(metadata, first_page=1, scanned_file_count=1)))
>
>     def scan(cmd, **kwargs):
>         assert "--batch-start=2" in cmd
>         child = """
> import sys
> from pathlib import Path
> print("Scanning infinity pages, incrementing by 1, numbering from 2", file=sys.stderr)
> for page in range(2, 5):
>     path = Path(sys.argv[1], f"{page:03}.tiff")
>     path.touch()
>     print(path, flush=True)
> print("scanimage: test diagnostic", file=sys.stderr)
> print("Batch terminated, 4 pages scanned", file=sys.stderr)
> """
>         return popen([sys.executable, "-c", child, str(batch)], **kwargs)
>
>     out, err = io.StringIO(), io.StringIO()
>     with patch.dict(main.__globals__, load_config=lambda: config), patch.object(sys, "argv", ["040-scan-pages.py", "mock", "--continue"]), patch.object(subprocess, "Popen", side_effect=scan), redirect_stdout(out), redirect_stderr(err):
>         main()
>     assert out.getvalue() == ""
>     display = err.getvalue()
>     assert "1/3" in display and "4page" in display and "test diagnostic" in display, display
>     assert "Batch terminated" not in display and "Scanning infinity" not in display
>     assert "004.tiff" not in display and json.loads(metadata_path.read_text())["scanned_file_count"] == 4
>     assert all(len(line) <= 80 for line in display.splitlines()), display
> PY
> git diff --check`
>
> </details>
</details>

[040-scan-pages.py](./bin/040-scan-pages.py) now uses one 80-column `tqdm` progress bar for routine output. It uses `config.num_pages` as the expected total, starts at the existing page count with `--continue`, and keeps counting if the scan exceeds the total. Scanner diagnostics still appear.

Verified with a simulated resume that started at 1 of 3 pages and finished at 4.

> ok, but now the output is too short, now i am missing the final summary like "scanned {N} pages" and "view scanned files: ..."
>
> also, if not all expected pages (config.num_pages) were scanned in this run, the script should also print a message like "todo: continue scanning pages {N+1} to {config.num_pages}"

<details><summary>2 previous messages</summary>

> I’ll restore the final scan count and viewer command for the current run. The reminder will use the cumulative batch count so it points to the remaining pages after a resume.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/040-scan-pages.py` (+10 -1)
> - Ran `git diff --check
> PYTHONPATH=/nix/store/0bksfalic5kr2payqrh0y6b9rm60sj39-python3.14-tqdm-4.68.4/lib/python3.14/site-packages PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
> import io, json, os, runpy, subprocess, sys, tempfile
> from pathlib import Path
> from unittest.mock import patch
> from types import SimpleNamespace
> from contextlib import redirect_stdout, redirect_stderr
>
> main = runpy.run_path("bin/040-scan-pages.py")["main"]
> config = SimpleNamespace(num_pages=4, page_num_width=3, scan_format="tiff",
>     scan_resolution=600, scan_mode="Gray", scan_source="ADF",
>     margined_scan_width_mm=162, margined_scan_height_mm=241)
> popen = subprocess.Popen
> with tempfile.TemporaryDirectory() as work:
>     os.chdir(work)
>     batch = Path("040-scan-pages.20261209T200931Z+0100")
>     batch.mkdir()
>     (batch / "001.tiff").touch()
>     metadata = {k: getattr(config, k) for k in main.__globals__["SCAN_CONFIG_KEYS"] if hasattr(config, k)}
>     (batch / "config.json").write_text(json.dumps(dict(metadata, first_page=1, scanned_file_count=1)))
>
>     def scan(cmd, **kwargs):
>         page = int(next(arg.split("=")[1] for arg in cmd if arg.startswith("--batch-start=")))
>         path = str(batch / f"{page:03}.tiff")
>         return popen([sys.executable, "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).touch(); print(sys.argv[1])", path], **kwargs)
>
>     def viewer(paths, config):
>         return "viewer " + " ".join(path.name for path in paths)
>
>     with patch.dict(main.__globals__, load_config=lambda: config, get_image_viewer_argstr=viewer), patch.object(sys, "argv", ["040-scan-pages.py", "mock", "--continue"]), patch.object(subprocess, "Popen", side_effect=scan), redirect_stderr(io.StringIO()):
>         for page in range(2, 5):
>             out = io.StringIO()
>             with redirect_stdout(out):
>                 main()
>             assert f"scanned 1 pages\nview scanned files:\n  viewer {page:03}.tiff" in out.getvalue()
>             if page < 4:
>                 assert f"todo: continue scanning pages {page + 1} to 4" in out.getvalue()
>             else:
>                 assert "todo:" not in out.getvalue()
> PY`
>
> </details>
</details>

Restored the final summary and viewer command in [040-scan-pages.py](./bin/040-scan-pages.py). Both cover only the pages added in the current run.

If the batch is still incomplete, the script prints a reminder such as `todo: continue scanning pages 65 to 100`. Verified with simulated resumed scans that the reminder disappears once the batch reaches `config.num_pages`.

> ok, the finaly summary should be a bit more verbose.
> for example, instead of "scanned 56 pages" it should print "scanned 56 pages: pages 151 to 206"

<details><summary>2 previous messages</summary>

> I’ll add the first and last page numbers from the current run to the final summary.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/040-scan-pages.py` (+7 -1)
> - Ran `git diff --check; python3 -c 'import ast; from pathlib import Path; ast.parse(Path("bin/040-scan-pages.py").read_text())'`
>
> </details>
</details>

The final summary now includes the page range from the current run, for example `scanned 56 pages: pages 151 to 206`. A single page prints `scanned 1 page: page 151`.

> ok, also before running the "scanimage" program, the script should announce "scanning from page {first_page}"

<details><summary>2 previous messages</summary>

> I’ll add the announcement before the progress bar and scanner start, using the resolved page number for both new and resumed scans.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/040-scan-pages.py` (+1 -0)
> - Ran `git diff --check; python3 -c 'import ast; from pathlib import Path; ast.parse(Path("bin/040-scan-pages.py").read_text())'`
>
> </details>
</details>

The script now prints `scanning from page N` before starting `scanimage`, using the actual starting page for both new and resumed scans.
