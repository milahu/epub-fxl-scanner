# Fix first-page scan start

> modify the python script bin/040-scan-pages.py\
> currently, if args.continue_scan is False, it ignores args.first_page and always starts scanning at page 1, but when i pass args.first_page it should start scanning at that page number

<details><summary>2 previous messages</summary>

> I’ll check how the script chooses the starting page and test the fix with and without `--continue-scan`.
>
> <details><summary>Explored a file, ran 2 commands</summary>
>
> - Ran `git status --short; grep -nE 'first_page|continue_scan|page_num|first-page|continue-scan' bin/040-scan-pages.py; ls`
>
> <details><summary>Explored a file</summary>
>
> - Read `./bin/040-scan-pages.py`
>
> </details>
>
> - Ran `sed -i '210{/^        first_page = 1$/d;}' bin/040-scan-pages.py
> git diff --check; git diff -- bin/040-scan-pages.py
> python3 - <<'PY'
> from pathlib import Path
> from types import SimpleNamespace
> from datetime import datetime
> import json,tempfile,textwrap
> src=Path('bin/040-scan-pages.py').read_text()
> compile(src,'scan','exec')
> block=textwrap.dedent(src[src.index('    first_page = args.first_page'):src.index('    page_num_fmt =')])
> config=SimpleNamespace(num_pages=10,scan_format='png')
> SCAN_CONFIG_KEYS=[]
> scan_config={}
> SCAN_TIMESTAMP_FORMAT='test'
> with tempfile.TemporaryDirectory() as d:
>     __file__='scan.py'
>     import os
>     os.chdir(d)
>     args=SimpleNamespace(first_page=42,continue_scan=False)
>     exec(block)
>     assert first_page==42
>     metadata_path.write_text('{"first_page":42}')
>     find_last_scan=lambda:batch
>     get_scanned_files=lambda *_:[Path('0042.png')]
>     args=SimpleNamespace(first_page=None,continue_scan=True)
>     exec(block)
>     assert first_page==43
>     print('passed')
> PY`
>
> </details>
</details>

Fixed `bin/040-scan-pages.py` by removing the hardcoded `first_page = 1`.

New scans now start at the supplied `args.first_page`. The existing `--continue` behavior is unchanged.

Verified both cases with simulated scans.
