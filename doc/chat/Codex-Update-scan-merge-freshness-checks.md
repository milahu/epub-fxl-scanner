# Update scan merge freshness checks

> modify the python script bin/055-merge-scans.py
>
> if output files exist, it should apply the same logic as other python scripts: if an output file exists, and it is newer than all corresponding input files, then keep that output file. if an output file exists, and it is older than one ore more corresponding input files, then update the output file
>
> here, the correspondence between input files and output files is established via the page numbers

<details><summary>2 previous messages</summary>

> I’ll check how the neighboring scripts compare timestamps and how the merge script maps scans to output pages.
>
> <details><summary>Edited a file, ran 3 commands</summary>
>
> - Ran `cat bin/055-merge-scans.py; rg -n 'mtime|is_newer' bin/*.py | head -40; git status --short`
> - Wrote `./bin/055-merge-scans.py` (+12 -11)
> - Ran `git diff --check; python3 bin/055-merge-scans.py --help | head; ls tests | grep merge`
> - Ran `python3 - <<'PY'
> import ast, os, sys
> from pathlib import Path
> from tempfile import TemporaryDirectory
> from unittest.mock import MagicMock
> import argparse
> source=Path('bin/055-merge-scans.py').read_text()
> compile(source,'merge','exec')
> tree=ast.parse(source)
> tree.body=[node for node in tree.body if getattr(node,'name',None)=='main']
> exec(compile(tree,'merge','exec'))
> PageFilter=lambda _: lambda p: True
> load_config=MagicMock()
> filename_of_page=lambda p,c:f'{p}.png'
> find_best_scans=MagicMock()
> psutil=get_context=tqdm=MagicMock()
> ProcessPoolExecutor=MagicMock()
> submit=ProcessPoolExecutor.return_value.__enter__.return_value.submit
> init_worker=process_page_task=None
> as_completed=lambda f:[]
> with TemporaryDirectory() as d:
>     root=Path(d)
>     sys.argv=['merge','--dst',str(root/'out')]
>     def stamp(name,t):
>         path=root/name
>         path.parent.mkdir(exist_ok=True)
>         path.touch()
>         os.utime(path,ns=(t,t))
>         return path
>     find_best_scans.discover_sources.return_value={p:[stamp(f'a/{p}',100),stamp(f'b/{p}',200)] for p in range(1,5)}
>     for p,t in [(1,300),(2,150),(4,200)]:stamp(f'out/{p}.png',t)
>     assert main()==0
>     assert [call.args[1] for call in submit.call_args_list]==[2,3]
>     for p in (2,3):stamp(f'out/{p}.png',300)
>     assert main()==0 and submit.call_count==2
>     print('passed')
> PY`
>
> </details>
</details>

Updated `bin/055-merge-scans.py` to check timestamps independently for each page.

- Keeps outputs newer than or equal to all corresponding scans.
- Regenerates outputs when any corresponding scan is newer.
- Creates missing outputs.
- Counts only pages requiring processing in the progress bar.

Verified the scheduling logic with temporary files and mocked workers. Full image processing couldn't be tested because OpenCV is missing from the Python environment.
