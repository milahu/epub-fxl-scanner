# Fix Ctrl+C handling in merge scans

> try to fix the python script bin/055-merge-scans.py
>
> currently, if the script is running, it can be hard to kill, because a single Ctrl+C is (more or less) ignored, and following Ctrl+C do kill the parent process, but all the child processes continue running in the background

<details><summary>4 previous messages</summary>

> I’ll check how the script starts and stops its workers, then test whether one Ctrl+C shuts down the whole process tree.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `git status --short; wc -l bin/055-merge-scans.py; grep -nE 'process|Pool|Executor|signal|interrupt|except|def |__main__' bin/055-merge-scans.py; ls`
> - Ran `head -35 bin/055-merge-scans.py; tail -104 bin/055-merge-scans.py; head -30 doc/fixme-kill-multiprocess.txt; python3 -V; ls tests | grep merge; grep python shell.nix | head; rg 'terminate_workers|kill_workers|_processes' bin | head`
> - Ran `python3 bin/055-merge-scans.py --help | head; python3 -c 'import inspect, concurrent.futures as f; print(inspect.getsource(f.ProcessPoolExecutor._force_shutdown))'; ls tests | head; ls -d /nix/store/*python3*env/bin/python3 | tail`
> - Ran `for d in /nix/store/*python3-3.14*-env; do if test -e "$d/lib/python3.14/site-packages/cv2" && test -e "$d/lib/python3.14/site-packages/psutil"; then echo "$d"; break; fi; done; sed -n '885,895p' bin/055-merge-scans.py`
> - Ran `/nix/store/634afn1gkc1m9x2crq3l7ksg6sdkqmag-python3-3.14.7-env/bin/python3 bin/055-merge-scans.py --help | head`
>
> </details>
>
> The executor waits for queued pages when Ctrl+C interrupts the main loop. I’ll have the parent terminate the workers before that wait begins and ignore repeated interrupts during cleanup.
>
> <details><summary>Ran 6 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='bin/055-merge-scans.py'
> s=open(p).read().replace('from dataclasses import', 'from contextlib import contextmanager\nfrom dataclasses import').replace('import os\n','import os\nimport signal\n')
> s=s.replace('def init_worker(metadata):\n','''def init_worker(metadata):
>     # The parent handles terminal interrupts for the whole pool.
>     signal.signal(signal.SIGINT, signal.SIG_IGN)
> ''').replace('def main():','''@contextmanager
> def page_executor(**kwargs):
>     with ProcessPoolExecutor(**kwargs) as executor:
>         try:
>             yield executor
>         except KeyboardInterrupt:
>             # Stop workers before __exit__ waits for queued pages. A second
>             # Ctrl+C must not interrupt cleanup and strand the remaining workers.
>             signal.signal(signal.SIGINT, signal.SIG_IGN)
>             if hasattr(executor, "terminate_workers"):
>                 executor.terminate_workers()
>             else:
>                 # Python < 3.14 has no public API to stop running tasks.
>                 for worker in executor._processes.copy().values():
>                     worker.terminate()
>             raise SystemExit(130) from None
>
>
> def main():''').replace('ProcessPoolExecutor(**executor_kwargs) as executor','page_executor(**executor_kwargs) as executor')
> open(p,'w').write(s)
> PY
> rg -n 'def discover_sources|def page_images' src/epub_fxl_scanner/find_best_scans.py -A22; git diff --check`
> - Ran `sed -n '55,71p' src/epub_fxl_scanner/find_best_scans.py; git diff --stat; ls -l 040* | head`
> - Ran `cat >/tmp/test055_interrupt.py <<'PY'
> import os,signal,subprocess,sys,tempfile,time
> from pathlib import Path
> with tempfile.TemporaryDirectory() as tmp:
>  d=Path(tmp)
>  for i in range(1,9): (d/f'{i}.png').touch()
>  script=d/'merge.py'
>  source=Path('bin/055-merge-scans.py').read_text().replace('psutil.cpu_count(logical=False) or 1','2').replace('    return process_page(page, candidates, worker_metadata, worker_config, output, debug)','    (output.parent / str(os.getpid())).touch()\n    import time\n    time.sleep(20)')
>  for mode in ('group','parent','repeat','fallback','normal'):
>   script.write_text(source.replace('if hasattr(executor, "terminate_workers"):', 'if False:') if mode=='fallback' else source.replace('time.sleep(20)','time.sleep(0.01)') if mode=='normal' else source)
>   out=d/mode
>   p=subprocess.Popen([sys.executable,script,d,'--dst',out],start_new_session=True)
>   try:
>    if mode=='normal':
>     assert p.wait(timeout=12)==0
>     continue
>    for _ in range(500):
>     ids=[int(f.name) for f in out.glob('*')]
>     if len(ids)==2: break
>     assert p.poll() is None
>     time.sleep(.02)
>    assert len(ids)==2
>    start=time.monotonic()
>    (os.kill if mode=='parent' else os.killpg)(p.pid,signal.SIGINT)
>    if mode=='repeat':
>     time.sleep(.01)
>     os.killpg(p.pid,signal.SIGINT)
>    assert p.wait(timeout=4)==130
>    assert not any(Path(f'/proc/{pid}').exists() for pid in ids)
>    print(mode,time.monotonic()-start,flush=True)
>   finally:
>    if p.poll() is None: os.killpg(p.pid,signal.SIGKILL)
> PY
> /nix/store/634afn1gkc1m9x2crq3l7ksg6sdkqmag-python3-3.14.7-env/bin/python3 /tmp/test055_interrupt.py`
> - Ran `ls 040*/ | head; git diff --check; git diff -- bin/055-merge-scans.py | head -65`
> - Ran `/nix/store/634afn1gkc1m9x2crq3l7ksg6sdkqmag-python3-3.14.7-env/bin/python3 - <<'PY'
> import os,psutil,signal,subprocess,sys,tempfile,time
> with tempfile.TemporaryDirectory() as d:
>  p=subprocess.Popen([sys.executable,'bin/055-merge-scans.py','--pages','1,2','--dst',d],start_new_session=True)
>  try:
>   for i in range(150):
>    children=psutil.Process(p.pid).children()
>    if len(children)>=3: break
>    assert p.poll() is None
>    time.sleep(.05)
>   assert len(children)>=3
>   time.sleep(1)
>   os.killpg(p.pid,signal.SIGINT)
>   print('exit',p.wait(timeout=5),'remaining',psutil.wait_procs(children,timeout=2)[1])
>  finally:
>   if p.poll() is None: os.killpg(p.pid,signal.SIGKILL)
> PY`
> - Ran `/nix/store/634afn1gkc1m9x2crq3l7ksg6sdkqmag-python3-3.14.7-env/bin/python3 - <<'PY'
> import os,psutil,signal,subprocess,sys,tempfile,time,pathlib
> src=next(pathlib.Path.cwd().glob('040-scan-pages.*')).resolve()
> with tempfile.TemporaryDirectory() as d:
>  p=subprocess.Popen([sys.executable,pathlib.Path.cwd()/'bin/055-merge-scans.py',src,'--pages','1,2','--dst',d],cwd=src.parent,start_new_session=True)
>  try:
>   for i in range(150):
>    children=psutil.Process(p.pid).children()
>    if len(children)>=3: break
>    assert p.poll() is None
>    time.sleep(.05)
>   assert len(children)>=3
>   time.sleep(.7)
>   os.killpg(p.pid,signal.SIGINT)
>   print('exit',p.wait(timeout=5),'remaining',psutil.wait_procs(children,timeout=2)[1])
>  finally:
>   if p.poll() is None: os.killpg(p.pid,signal.SIGKILL)
> PY`
>
> </details>
</details>

Fixed `bin/055-merge-scans.py`.

- A single Ctrl+C now terminates the worker processes and exits with status 130.
- Repeated Ctrl+C presses cannot interrupt cleanup and leave workers running.
- Includes a fallback for Python versions older than 3.14.

Verified with real scans and simulated workloads. No child processes remained after interruption.
