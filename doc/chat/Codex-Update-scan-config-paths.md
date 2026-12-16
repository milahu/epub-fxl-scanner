# Update scan config paths

> modify the python script bin/040-scan-pages.py
>
> instead of writing the scan config to `metadata_path = batch / "config.json"` it should write the scan config to `metadata_path = batch / "scan_config.json"`
>
> also update the 055 script (bin/055-merge-scans.py) to make it prefer the new config path (if the new config file does not exist, it should try to use the old config path)

<details><summary>2 previous messages</summary>

> I’ll check how both scripts handle the config path, then update them and verify the fallback.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `git status --short; grep -nC 4 'config.json\|metadata_path' bin/{040,055}*.py; ls`
> - Ran `sed -i '183c\        metadata_path = batch / "scan_config.json"\n        if not metadata_path.exists():\n            metadata_path = batch / "config.json"
> 206d
> 207i\    metadata_path = batch / "scan_config.json"
> ' bin/040-scan-pages.py
> sed -i '1026c\        path = directory / "scan_config.json"\n        if not path.exists():\n            path = directory / "config.json"
> 1033s/config.json missing/scan_config.json and config.json missing/' bin/055-merge-scans.py
> git diff --check
> python3 - <<'PY'
> from pathlib import Path
> from tempfile import TemporaryDirectory
> from textwrap import dedent
> from types import SimpleNamespace
> import json
> for file in ['bin/040-scan-pages.py','bin/055-merge-scans.py']:
>     s=Path(file).read_text()
>     compile(s,file,'exec')
> block=dedent(s[s.index('    metadata = {}\n    for directory in sorted(directories):'):s.index('    args.dst.mkdir',s.index('    metadata = {}\n    for directory in sorted(directories):'))])
> with TemporaryDirectory() as tmp:
>     directories=[Path(tmp)]
>     args=SimpleNamespace(debug=False)
>     for old,new in [(False,False),(True,False),(True,True),(False,True)]:
>         for name,present in [('config.json',old),('scan_config.json',new)]:
>             p=Path(tmp)/name
>             if present: p.write_text(json.dumps({'name':name}))
>             else: p.unlink(missing_ok=True)
>         exec(block)
>         assert metadata[Path(tmp)]==({'name':'scan_config.json'} if new else {'name':'config.json'} if old else {})
> PY
> git diff --stat`
>
> </details>
</details>

Updated both scripts.

- `bin/040-scan-pages.py` writes `scan_config.json` and supports resuming legacy scans using `config.json`.
- `bin/055-merge-scans.py` prefers `scan_config.json` and falls back to `config.json` when the new file is missing.

Both scripts pass syntax checks. Verified all four combinations of config file availability in the merge script.
