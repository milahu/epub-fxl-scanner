# Retry Amazon metadata requests

> modify the python script bin/import-book-metadata.py
>
> currently the script can fail with the output
> ```javascript
> Amazon import failed: HTTP Error 503: Service Unavailable
> ```
>
> if the amazon server returns an HTTP error like 503, the script should retry the request a few times, with an exponential backoff

<details><summary>2 previous messages</summary>

> I’ll check how the script makes Amazon requests, then add bounded retries and test the backoff with simulated HTTP errors.
>
> <details><summary>Explored a file, 2 searches, a list, ran 7 commands</summary>
>
> - Ran `git status --short; ls; grep -nE 'import |amazon|urlopen|HTTPError|sleep' bin/import-book-metadata.py | head -90; ls bin/AGENTS.md AGENTS.md`
>
> <details><summary>Explored a file, 2 searches, a list</summary>
>
> - Read `./bin/import-book-metadata.py`
> - Searched for `urlopen|amazon_metadata|^import|^from|request` in `metadata.py`
> - Listed files in `tests`
> - Searched for `metadata`
>
> </details>
>
> - Ran `rg -n 'urlopen|Amazon import failed|def amazon_metadata|HTTPError' src tests/test_import_metadata.py; head -45 tests/test_import_metadata.py`
>
> - Ran `cat src/epub_fxl_scanner/metadata/amazon.py; head -35 src/epub_fxl_scanner/metadata/__init__.py; which calibre-debug`
>
> - Ran `calibre-debug -c 'import mechanize;print(mechanize.HTTPError.__mro__)'; python3 -c 'import tomlkit'`
>
> - Ran `sed -i '/^import sys$/a import time
> /^from urllib.parse/i from urllib.error import HTTPError
> ' src/epub_fxl_scanner/metadata/amazon.py
> python3 - <<'PY'
> from pathlib import Path
> p=Path('src/epub_fxl_scanner/metadata/amazon.py')
> p.write_text(p.read_text().replace('    return parse_book(Browser().open(url, timeout=30).read(), url)', '''    browser = Browser()
>     retries = 3
>     for attempt in range(retries + 1):
>         try:
>             raw = browser.open(url, timeout=30).read()
>             break
>         except HTTPError as error:
>             if attempt == retries or error.code not in (408, 429, 500, 502, 503, 504):
>                 raise
>             error.close()
>             delay = 2 ** attempt
>             print(f"Amazon returned HTTP {error.code}, retrying in {delay}s "
>                   f"({attempt + 1}/{retries})", file=sys.stderr)
>             time.sleep(delay)
>     return parse_book(raw, url)'''))
> PY
> calibre-debug -c '
> import runpy
> from unittest.mock import Mock, call
> from urllib.error import HTTPError
> read = runpy.run_path("src/epub_fxl_scanner/metadata/amazon.py")["read_book"]
> for code, count, delays, success in [(503,2,[1,2],True),(503,4,[1,2,4],False),(404,1,[],False),(429,1,[1],True)]:
>     browser, sleep = Mock(), Mock()
>     read.__globals__.update(Browser=lambda:browser, time=Mock(sleep=sleep), parse_book=lambda raw,url:raw)
>     browser.open.side_effect=[HTTPError("url",code,"error",{},None) for _ in range(count)]+[Mock(read=lambda:b"ok")]
>     try:
>         assert read("https://www.amazon.de/dp/080442957X","de")==b"ok" and success
>     except HTTPError as e:
>         assert not success and e.code==code
>     assert sleep.call_args_list==[call(d) for d in delays]
>     assert browser.open.call_count==count+success
> print("Retry checks passed")'
> git diff --check; ls -d /nix/store/*tomlkit* | head`
>
> - Ran `calibre-debug -c '
> import runpy
> from unittest.mock import Mock, call
> from urllib.error import HTTPError
> read = runpy.run_path("src/epub_fxl_scanner/metadata/amazon.py")["read_book"]
> for code, count, delays, success in [(503,2,[1,2],True),(503,4,[1,2,4],False),(404,1,[],False),(429,1,[1],True)]:
>     browser, sleep = Mock(), Mock()
>     read.__globals__.update(Browser=Mock(return_value=browser), time=Mock(sleep=sleep), parse_book=lambda raw,url:raw)
>     browser.open.side_effect=[HTTPError("url",code,"error",{},None) for _ in range(count)]+[Mock(read=lambda:b"ok")]
>     try:
>         assert read("https://www.amazon.de/dp/080442957X","de")==b"ok" and success
>     except HTTPError as e:
>         assert not success and e.code==code
>     assert sleep.call_args_list==[call(d) for d in delays]
>     assert browser.open.call_count==count+success
> print("Retry checks passed")'
> PYTHONPATH=$(echo /nix/store/2vqh*-tomlkit-*/lib/python*/site-packages) python3 -m unittest discover -s tests -p test_import_metadata.py 2>&1 | tail -15`
>
> - Ran `PYTHONPATH=$(echo /nix/store/2vqh*-tomlkit-*/lib/python*/site-packages) python3 -m unittest discover -s tests -p test_import_metadata.py 2>&1 | grep '^FAIL:'; git diff --stat`
>
> </details>
</details>

Added exponential backoff to the Amazon request used by `bin/import-book-metadata.py`.

- Retries HTTP 408, 429, 500, 502, 503 and 504 up to three times.
- Waits **1, 2 and 4 seconds** between attempts.
- Logs each retry and preserves the original error if all attempts fail.

Simulated retry tests passed. The existing metadata test suite passed 8 of 10 tests, with two unrelated formatting failures.
