# Add interactive cover scanning

> make the script "bin/010-scan-cover.py" run in an "interactive" mode by default, and add a CLI flag "--single" to disable that interactive mode (and scan only a single page)
>
> the interactive mode (like a REPL terminal) should read input from the user:
>
> - bb = b2 = scan the back flap
> - b = scan the back cover
> - s = scan the spine cover
> - f = scan the front cover
> - ff = f2 scan the front flap
>
> each command has to be confirmed with "enter" (so the user can fix a wrong input)
>
> hitting only enter (empty input) means "repeat the last command"
>
> the part of the cover (front, spine, back, ...) should be added to the output filename, so the downstream script "bin/016-process-cover.py" no longer has to guess "which scanned image is which part of the book cover"

<details><summary>4 previous messages</summary>

> I’ll trace how the scanner names files and how the cover processor finds them, then update both scripts together.
>
> <details><summary>Edited a file, ran 4 commands</summary>
>
> - Ran `git status --short; rg --files --hidden -g AGENTS.md -g '!\.git'; ls; ls bin; cat bin/010-scan-cover.py; cat bin/016-process-cover.py`
> - Ran `rg -n '010-scan-cover|016-process-cover|frontflap|backflap|front-flap|back-flap' --glob '!*.json' readme.md bin src doc scripts | head -100; ls -a | head -30; command -v python3; python3 -c 'import cv2, numpy'`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p = Path("bin/010-scan-cover.py")
> s = p.read_text()
> s = s.replace("import os", "import argparse").replace("import subprocess\nimport sys\nimport time\nimport shlex", "import shlex\nimport subprocess\nimport time")
> start = s.index("def main():")
> end = s.index("    scanimage_scan_format", start)
> s = s[:start] + '''COVER_COMMANDS = {
>     "bb": "back-flap",
>     "b2": "back-flap",
>     "b": "back",
>     "s": "spine",
>     "f": "front",
>     "ff": "front-flap",
>     "f2": "front-flap",
> }
>
>
> def scan_page(scanner_name, dst, part=None):
>     if part is None:
>         filename = f"{int(time.time())}.{scan_format}"
>     else:
>         filename = f"{time.time_ns()}-{part}.{scan_format}"
>     output_file = dst / filename
>
> ''' + s[end:]
> start = s.index('    print("+", shlex.join(cmd))')
> end = s.index('if __name__', start)
> s = s[:start] + '''    print("+", shlex.join(cmd), flush=True)
>     subprocess.run(cmd, check=True)
>     print(f"Saved {output_file}")
>
>
> def scan_interactively(scanner_name, dst):
>     print("bb/b2: back flap, b: back, s: spine, f: front, ff/f2: front flap")
>     print("Enter repeats the last command. Ctrl-D or Ctrl-C exits.")
>     last_part = None
>     while True:
>         prompt = f"Cover [{last_part}]: " if last_part else "Cover: "
>         try:
>             command = input(prompt).strip().lower()
>         except (EOFError, KeyboardInterrupt):
>             print()
>             return
>
>         part = COVER_COMMANDS.get(command) if command else last_part
>         if part is None:
>             print(f"Unknown cover command: {command}" if command else "Enter a cover command first.")
>             continue
>
>         scan_page(scanner_name, dst, part)
>         last_part = part
>
>
> def main():
>     parser = argparse.ArgumentParser(
>         description="Scan book covers. Run scanimage -L to find your scanner name."
>     )
>     parser.add_argument("scanner_name")
>     parser.add_argument("--single", action="store_true", help="scan one page without prompting")
>     args = parser.parse_args()
>
>     dst = Path(Path(__file__).stem)
>     dst.mkdir(parents=True, exist_ok=True)
>     if args.single:
>         scan_page(args.scanner_name, dst)
>     else:
>         scan_interactively(args.scanner_name, dst)
>     print("After scanning all covers, run bin/016-process-cover.py")
>
>
> ''' + s[end:]
> p.write_text(s)
> PY
> ls -ld /tmp/*cover* /tmp/*venv* 2>/dev/null`
> - Wrote `./bin/016-process-cover.py` (+39 -6)
> - Ran `ls /tmp/*env; cat /tmp/hocr-score-env 2>/dev/null; ls /usr/bin/python*; git diff --stat`
>
> </details>
>
> The scanner now labels each interactive scan, and the processor uses those labels before applying its legacy guessing logic. I’ll check repeats, `--single`, and out-of-order scans without scanner hardware.
>
> <details><summary>Edited a file, ran 3 commands</summary>
>
> - Wrote `./bin/016-process-cover.py` (+3 -3)
> - Ran `source /tmp/hocr-score-env
> python3 -c 'import cv2,numpy; print(cv2.__version__)'
> python3 bin/016-process-cover.py --help
> git diff --check`
> - Ran `source /tmp/hocr-score-env
> OPENBLAS_NUM_THREADS=1 python3 - <<'PY'
> from pathlib import Path
> from tempfile import TemporaryDirectory
> from types import SimpleNamespace
> import contextlib
> import io
> import os
> import runpy
> import subprocess
> import sys
> import cv2
> import numpy as np
>
> repo = Path.cwd()
> scanner = repo / 'bin/010-scan-cover.py'
> processor = runpy.run_path(str(repo / 'bin/016-process-cover.py'))['main']
> g = processor.__globals__
> g['load_config'] = lambda: SimpleNamespace(num_pages=5, front_cover_page=1, back_cover_page=5)
> g['filename_of_page'] = lambda n, config: f'{n}.tiff'
> used = []
> def prepare(scan, config, corrected):
>     used.append(scan.path)
>     return cv2.warpPerspective(cv2.imread(str(scan.path)), scan.matrix, scan.size)
> g['prepare_cover'] = prepare
>
> with TemporaryDirectory() as work:
>     os.chdir(work)
>     fake = Path('scanimage')
>     fake.write_text('#!/bin/sh\nfor arg do\n case "$arg" in --output-file=*) touch "${arg#*=}" ;; esac\ndone\n')
>     fake.chmod(0o755)
>     env = dict(os.environ, PATH=f'{work}:{os.environ["PATH"]}')
>     run = subprocess.run([sys.executable, scanner, 'fake'], env=env, text=True,
>                          input='\ninvalid\nbb\nb2\nb\ns\nf\noops\n\nff\nf2\n',
>                          capture_output=True, check=True)
>     assert 'Unknown cover command: invalid' in run.stdout
>     assert 'Enter a cover command first.' in run.stdout
>     scans = Path('010-scan-cover')
>     paths = sorted(scans.glob('*.tiff'))
>     assert [p.stem.partition('-')[2] for p in paths] == [
>         'back-flap', 'back-flap', 'back', 'spine', 'front', 'front', 'front-flap', 'front-flap']
>     subprocess.run([sys.executable, scanner, '--single', 'fake'], env=env,
>                    stdin=subprocess.DEVNULL, capture_output=True, check=True)
>     legacy, = [p for p in scans.glob('*.tiff') if p.stem.isdecimal()]
>     for path in [*paths, legacy]:
>         part = path.stem.partition('-')[2]
>         width = 60 if part == 'spine' else 180
>         image = np.full((300, 240, 3), 255, np.uint8)
>         image[25:275, 25:25+width] = (32, 54, 170)
>         assert cv2.imwrite(str(path), image)
>     sys.argv = ['016-process-cover.py']
>     processor()
>     assert used == [paths[i] for i in [5, 2, 3, 7, 1]], used
>     assert {p.stem for p in Path('016-process-cover').glob('*.tiff')} == {
>         'front', 'back', 'spine', 'backspine', 'front-flap', 'back-flap'}
>     assert {p.stem for p in Path('055-merge-scans').glob('*.tiff')} == {'1', '5'}
>     capture = io.StringIO()
>     with contextlib.redirect_stdout(capture):
>         processor()
>     assert capture.getvalue().strip() == 'nothing to do'
>     used.clear()
>     sys.argv += ['--dst', 'override', '--front', paths[4].stem.partition('-')[0]]
>     processor()
>     assert used[0] == paths[4]
>     # Timestamp-only input still uses the original grouping and ordering.
>     Path('legacy').mkdir()
>     for i, (width, color) in enumerate([(180, (20, 40, 200)), (175, (140, 50, 20)), (55, (20, 100, 40))]):
>         image = np.full((300, 240, 3), 255, np.uint8)
>         image[25:275, 25:25+width] = color
>         assert cv2.imwrite(f'legacy/{100+i}.tiff', image)
>     used.clear()
>     sys.argv = ['016-process-cover.py', 'legacy', '--dst', 'legacy-out']
>     processor()
>     assert [p.stem for p in used] == ['100', '101', '102']
> print('Scanner and cover processor checks passed')
> PY
> git diff --check`
> - Wrote `./bin/016-process-cover.py` (+4 -1)
> - Ran `source /tmp/hocr-score-env
> OPENBLAS_NUM_THREADS=1 python3 - <<'PY'
> from pathlib import Path
> from tempfile import TemporaryDirectory
> from types import SimpleNamespace
> import os, runpy, sys
> import cv2
> import numpy as np
> main = runpy.run_path('bin/016-process-cover.py')['main']
> g = main.__globals__
> g['load_config'] = lambda: SimpleNamespace(num_pages=5, front_cover_page=1, back_cover_page=5)
> g['filename_of_page'] = lambda n, config: f'{n}.tiff'
> used = []
> def prepare(scan, config, corrected):
>     used.append(scan.path.stem)
>     return cv2.warpPerspective(cv2.imread(str(scan.path)), scan.matrix, scan.size)
> g['prepare_cover'] = prepare
> with TemporaryDirectory() as work:
>     os.chdir(work)
>     fixtures = [(180, (20, 40, 200)), (175, (140, 50, 20)), (55, (20, 100, 40))]
>     for directory, names in [('legacy', ['100', '101', '102']),
>                              ('labeled', ['105-front', '103-back', '100-spine']),
>                              ('mixed', ['105-front', '101', '100-spine'])]:
>         Path(directory).mkdir()
>         for name, (width, color) in zip(names, fixtures):
>             image = np.full((300, 240, 3), 255, np.uint8)
>             image[25:275, 25:25+width] = color
>             assert cv2.imwrite(f'{directory}/{name}.tiff', image)
>         used.clear()
>         sys.argv = ['016-process-cover.py', directory, '--dst', f'{directory}-out']
>         main()
>         assert used == names, used
> print('Legacy, labeled, and mixed cover processing checks passed')
> PY
> git diff --check`
>
> </details>
</details>

[010-scan-cover.py](./bin/010-scan-cover.py) now prompts for cover parts by default. Type `bb` or `b2` for the back flap, `b` for the back, `s` for the spine, `f` for the front, or `ff` or `f2` for the front flap. Press Enter to confirm, press Enter on an empty line to repeat the last command, or press Ctrl+D to exit. Use `--single` to scan one page immediately with the original timestamp-only filename.

[016-process-cover.py](./bin/016-process-cover.py) reads the part from each labeled filename and uses the newest usable scan for that part. It writes scanned flaps as separate TIFFs and still supports older timestamp-only scans.

Verified with a simulated scanner and synthetic images. Physical scanner operation was untested.

> > Ctrl-D or Ctrl-C exits.
>
> no, Ctrl-C should abort the current input and read a new input, just like the REPL of a bash terminal, or python terminal, ... only Ctrl-D should exit the REPL

<details><summary>2 previous messages</summary>

> I’ll make Ctrl+C discard the current input and redraw the prompt, then verify that Ctrl+D still exits.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/010-scan-cover.py` (+5 -2)
> - Ran `python3 - <<'PY'
> import os
> from pathlib import Path
> import pty
> import select
> import sys
> import tempfile
> import time
>
> script = Path('bin/010-scan-cover.py').resolve()
> with tempfile.TemporaryDirectory() as work:
>     child, fd = pty.fork()
>     if child == 0:
>         os.chdir(work)
>         os.execv(sys.executable, [sys.executable, str(script), 'fake'])
>
>     def read_until(expected):
>         output = b''
>         deadline = time.monotonic() + 5
>         while expected not in output:
>             left = deadline - time.monotonic()
>             assert left > 0 and select.select([fd], [], [], left)[0], output
>             output += os.read(fd, 4096)
>         return output
>
>     read_until(b'Cover: ')
>     os.write(fd, b'f')
>     read_until(b'f')
>     os.write(fd, b'\x03')
>     read_until(b'Cover: ')
>     os.write(fd, b'\n')
>     read_until(b'Enter a cover command first.')
>     os.write(fd, b'\x04')
>     read_until(b'After scanning all covers')
>     assert os.waitpid(child, 0)[1] == 0
>     assert not list((Path(work) / '010-scan-cover').iterdir())
> print('Ctrl+C clears pending input and Ctrl+D exits in a terminal')
> PY
> git diff --check`
>
> </details>
</details>

In `010-scan-cover.py`, Ctrl+C now discards the current input and shows a fresh prompt. Ctrl+D exits the REPL. Verified both behaviors in a terminal, including that cancelling a typed command starts no scan.

> also the prompt should be a "full REPL prompt", with all the readline features, and a command history (accessible with the "arrow up" and "arrow down" keys)

<details><summary>2 previous messages</summary>

> I’ll enable Readline for the cover prompt and verify that Up and Down recall commands in a terminal.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Wrote `./bin/010-scan-cover.py` (+2 -0)
> - Ran `python3 - <<'PY'
> import os
> from pathlib import Path
> import pty
> import select
> import sys
> import tempfile
> import time
>
> script = Path('bin/010-scan-cover.py').resolve()
> with tempfile.TemporaryDirectory() as work:
>     fake = Path(work) / 'scanimage'
>     fake.write_text('#!/bin/sh\nfor arg do\n case "$arg" in --output-file=*) touch "${arg#*=}" ;; esac\ndone\n')
>     fake.chmod(0o755)
>     child, fd = pty.fork()
>     if child == 0:
>         os.chdir(work)
>         os.environ['PATH'] = f'{work}:{os.environ["PATH"]}'
>         os.environ['TERM'] = 'xterm'
>         os.execv(sys.executable, [sys.executable, str(script), 'fake'])
>
>     def read_until(expected):
>         output = b''
>         deadline = time.monotonic() + 5
>         while expected not in output:
>             left = deadline - time.monotonic()
>             assert left > 0 and select.select([fd], [], [], left)[0], output
>             output += os.read(fd, 4096)
>         return output
>
>     read_until(b'Cover: ')
>     os.write(fd, b'f\n')
>     read_until(b'Cover [front]: ')
>     os.write(fd, b'b\n')
>     read_until(b'Cover [back]: ')
>     os.write(fd, b'\x1b[A\x1b[A\n')
>     read_until(b'Cover [front]: ')
>     os.write(fd, b'\x1b[A\x1b[A\x1b[A\x1b[B\n')
>     read_until(b'Cover [back]: ')
>     os.write(fd, b'fb\x02\x08\n')
>     read_until(b'Cover [back]: ')
>     os.write(fd, b'f')
>     read_until(b'f')
>     os.write(fd, b'\x03')
>     read_until(b'Cover [back]: ')
>     os.write(fd, b'\x04')
>     read_until(b'After scanning all covers')
>     assert os.waitpid(child, 0)[1] == 0
>     scans = sorted((Path(work) / '010-scan-cover').iterdir())
>     assert [p.stem.split('-', 1)[1] for p in scans] == ['front', 'back', 'front', 'back', 'back']
> print('Readline history, editing, Ctrl+C and Ctrl+D passed')
> PY
> git diff --check`
>
> </details>
</details>

The cover scanner prompt now supports Readline editing and search. Use Up and Down to browse commands from the current session, or Ctrl+R to search them. Edit any recalled command before pressing Enter to scan.

Verified history navigation, line editing, Ctrl+C cancellation, and Ctrl+D exit in a terminal.

> add another command:
>
> x = scan an extra cover page (ignored by the 016 script, used only in manual image processing)

<details><summary>2 previous messages</summary>

> I’ll add `x` for extra scans and make the processor skip them before it checks for new input.
>
> <details><summary>Edited 2 files, ran 4 commands</summary>
>
> - Wrote `./bin/010-scan-cover.py` (+2 -1)
> - Wrote `./bin/016-process-cover.py` (+3 -2)
> - Ran `source /tmp/hocr-score-env
> OPENBLAS_NUM_THREADS=1 python3 - <<'PY'
> from pathlib import Path
> from tempfile import TemporaryDirectory
> import contextlib, io, os, runpy, subprocess, sys
> from types import SimpleNamespace
>
> repo = Path.cwd()
> processor = runpy.run_path(str(repo / 'bin/016-process-cover.py'))['main']
> g = processor.__globals__
> g['load_config'] = lambda: SimpleNamespace(num_pages=5, front_cover_page=1, back_cover_page=5)
> g['filename_of_page'] = lambda n, config: f'{n}.tiff'
> used = []
> def inspect(path):
>     used.append(path.name)
>     return SimpleNamespace(path=path)
> g['inspect_scan'] = inspect
> with TemporaryDirectory() as work:
>     os.chdir(work)
>     fake = Path('scanimage')
>     fake.write_text('#!/bin/sh\nfor arg do\n case "$arg" in --output-file=*) touch "${arg#*=}" ;; esac\ndone\n')
>     fake.chmod(0o755)
>     env = dict(os.environ, PATH=f'{work}:{os.environ["PATH"]}')
>     scanner = [sys.executable, repo / 'bin/010-scan-cover.py', 'fake']
>     subprocess.run(scanner, input='f\ns\nb\nx\n\n', text=True, env=env, check=True, capture_output=True)
>     scans = Path('010-scan-cover')
>     assert len(list(scans.glob('*-extra.tiff'))) == 2
>     sys.argv = ['016-process-cover.py']
>     def write_outputs(selected, config, dst, merge_dst, page_names):
>         assert set(selected) == {'front', 'spine', 'back'}
>         for directory in (dst, merge_dst):
>             directory.mkdir()
>         for name in ('front', 'back', 'spine', 'backspine'):
>             (dst / f'{name}.tiff').touch()
>         for name in page_names.values():
>             (merge_dst / name).touch()
>     g['write_outputs'] = write_outputs
>     processor()
>     assert len(used) == 3 and all(not name.endswith('-extra.tiff') for name in used)
>     subprocess.run(scanner, input='x\n', text=True, env=env, check=True, capture_output=True)
>     output = io.StringIO()
>     with contextlib.redirect_stdout(output):
>         processor()
>     assert output.getvalue().strip() == 'nothing to do'
> print('Extra scans are saved, repeatable, and ignored by cover processing')
> PY
> git diff --check`
> - Ran `rg -n 'extra|f2' bin/010-scan-cover.py bin/016-process-cover.py; git diff --check; git status --short -- bin/010-scan-cover.py bin/016-process-cover.py`
> - Ran `cat bin/010-scan-cover.py; type touch`
> - Ran `source /tmp/hocr-score-env
> OPENBLAS_NUM_THREADS=1 python3 - <<'PY'
> from pathlib import Path
> from tempfile import TemporaryDirectory
> from types import SimpleNamespace
> import contextlib, io, os, runpy, subprocess, sys
> repo = Path.cwd()
> main = runpy.run_path(str(repo / 'bin/016-process-cover.py'))['main']
> g = main.__globals__
> g['load_config'] = lambda: SimpleNamespace(num_pages=5, front_cover_page=1, back_cover_page=5)
> g['filename_of_page'] = lambda n, config: f'{n}.tiff'
> def inspect(path):
>     assert not path.name.endswith('-extra.tiff')
>     return SimpleNamespace(path=path)
> g['inspect_scan'] = inspect
> def write(selected, config, dst, merge, pages):
>     assert set(selected) == {'front', 'spine', 'back'}
>     dst.mkdir()
>     merge.mkdir()
>     for part in ('front', 'back', 'spine', 'backspine'):
>         (dst / f'{part}.tiff').touch()
>     for filename in pages.values():
>         (merge / filename).touch()
> g['write_outputs'] = write
> with TemporaryDirectory() as work:
>     os.chdir(work)
>     fake = Path('scanimage')
>     fake.write_text('#!/bin/sh\nfor arg do\n case "$arg" in --output-file=*) touch "${arg#*=}" ;; esac\ndone\n')
>     fake.chmod(0o755)
>     env = dict(os.environ, PATH=f'{work}:{os.environ["PATH"]}')
>     scanner = [sys.executable, repo / 'bin/010-scan-cover.py', 'fake']
>     result = subprocess.run(scanner, input='f\ns\nb\nx\n\n', text=True, env=env, check=True, capture_output=True)
>     assert sum(line.startswith('Saved ') and line.endswith('-extra.tiff') for line in result.stdout.splitlines()) == 2
>     assert list(Path('010-scan-cover').glob('*-extra.tiff'))
>     sys.argv = ['016-process-cover.py']
>     main()
>     subprocess.run(scanner, input='x\n', text=True, env=env, check=True, capture_output=True)
>     output = io.StringIO()
>     with contextlib.redirect_stdout(output):
>         main()
>     assert output.getvalue().strip() == 'nothing to do'
> print('Extra scan, repeat, processing exclusion, and no-op checks passed')
> PY`
>
> </details>
</details>

Type `x` and press Enter to scan an extra cover page as `<timestamp>-extra.tiff` for manual processing. `016-process-cover.py` skips extra scans, so adding one won’t trigger reprocessing. Verified with a simulated scanner.

> the 010 script should also accept any user-specified names, for example when the user enters "some-fancy-cover" or "front3" or "back4" then that should be used as the "part" string (also here, empty input repeats the last "part" string). such custom part names should also be ignored by the 016 script (like it already ignores "extra" cover parts), because all these parts are intended for manual processing

<details><summary>2 previous messages</summary>

> I’ll accept custom names at the prompt and update the processor to skip timestamped scans whose part names fall outside its standard cover parts.
>
> <details><summary>Edited 2 files, ran 2 commands</summary>
>
> - Wrote `./bin/010-scan-cover.py` (+8 -3)
> - Wrote `./bin/016-process-cover.py` (+2 -2)
> - Ran `rg -n 'command|cover_part' bin/010-scan-cover.py bin/016-process-cover.py; git diff --check`
> - Ran `sed -n '30,88p' bin/010-scan-cover.py
> source /tmp/hocr-score-env
> OPENBLAS_NUM_THREADS=1 python3 - <<'PY'
> from pathlib import Path
> from tempfile import TemporaryDirectory
> from types import SimpleNamespace
> from unittest.mock import patch
> import os, runpy, sys
>
> scanner = runpy.run_path('bin/010-scan-cover.py')
> main = runpy.run_path('bin/016-process-cover.py')['main']
> with TemporaryDirectory() as work:
>     os.chdir(work)
>     scans = Path('scans')
>     scans.mkdir()
>     def scan(cmd, **kwargs):
>         output = next(arg.split('=', 1)[1] for arg in cmd if arg.startswith('--output-file='))
>         Path(output).touch()
>     commands = ['f', 's', 'b', 'some-fancy-cover', '', 'front3', 'back4', 'My Cover', 'x', 'bad/name', EOFError]
>     with (patch('builtins.input', side_effect=commands),
>           patch('time.time', side_effect=range(100, 109)),
>           patch('subprocess.run', side_effect=scan)):
>         scanner['scan_interactively']('fake', scans)
>     assert sorted(p.stem.split('-', 1)[1] for p in scans.iterdir()) == sorted(
>         ['front', 'spine', 'back', 'some-fancy-cover', 'some-fancy-cover', 'front3', 'back4', 'My Cover', 'extra'])
>     g = main.__globals__
>     g['load_config'] = lambda: SimpleNamespace(num_pages=5, front_cover_page=1, back_cover_page=5)
>     g['filename_of_page'] = lambda n, config: f'{n}.tiff'
>     seen = []
>     def inspect(path):
>         seen.append(path.stem)
>         return SimpleNamespace(path=path)
>     def write(selected, *args):
>         assert set(selected) == {'front', 'spine', 'back'}
>     g.update(inspect_scan=inspect, write_outputs=write)
>     sys.argv = ['016-process-cover.py', str(scans)]
>     main()
>     assert seen == ['100-front', '101-spine', '102-back'], seen
> print('Custom names, repeat, and processor exclusion passed')
> PY
> git diff --check`
>
> </details>
</details>

`010-scan-cover.py` now accepts custom part names such as `some-fancy-cover`, `front3`, and `back4`. Press Enter to save the scan as `<timestamp>-<part>.tiff`, or press Enter on an empty line to repeat the last part.

`016-process-cover.py` skips custom parts and `extra`. The standard names `front`, `back`, `spine`, `front-flap`, and `back-flap` still enter automatic processing. Verified with simulated scans.
