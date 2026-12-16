# Add scan-top-edge CLI option

> modify the python script bin/040-scan-pages.py\
> add the CLI argument "--scan-top-edge EDGE" to let the user override config.scan_top_edge from load_config
>
> the overridden config value should be written to the scan_config.json file

<details><summary>4 previous messages</summary>

> I’ll check how the script loads and saves its configuration, then add the override and verify what lands in `scan_config.json`.
>
> <details><summary>Explored 2 files, a search, ran 3 commands</summary>
>
> - Ran `rg -n 'scan_top_edge|load_config|scan_config.json|add_argument|parse_args' bin/040-scan-pages.py; git status --short; ls`
>
> <details><summary>Explored a file, a search</summary>
>
> - Read `./bin/040-scan-pages.py`
> - Searched for `scan_top_edge` in `src`
>
> </details>
>
> - Ran `rg -n 'def load_config|override|SCAN_ROTATIONS' src/epub_fxl_scanner/shared.py; sed -n '225,270p' bin/040-scan-pages.py; python3 bin/040-scan-pages.py --help | head`
>
> - Ran `sed -n '153,187p' src/epub_fxl_scanner/shared.py; head -35 src/epub_fxl_scanner/shared.py; sed -n '270,300p' bin/040-scan-pages.py; ls /nix/store | grep 'python.*-tqdm-' | head`
>
> <details><summary>Explored a file</summary>
>
> - Read `./src/epub_fxl_scanner/shared.py`
>
> </details>
>
> </details>
>
> `load_config` uses the edge to calculate scan dimensions. I’ll apply the override inside the loader so the scanner command and saved metadata agree.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `sed -i 's/import get_image_viewer_argstr, load_config/import SCAN_ROTATIONS, get_image_viewer_argstr, load_config/; /    args = parser.parse_args()/i\    parser.add_argument(\n        "--scan-top-edge",\n        metavar="EDGE",\n        choices=SCAN_ROTATIONS,\n        help="physical edge fed into the scanner first (%(choices)s)",\n    )
> s/config = load_config()/config = load_config(scan_top_edge=args.scan_top_edge)/' bin/040-scan-pages.py
> sed -i 's/def load_config(config_path=config_path, base_config=None):/def load_config(config_path=config_path, base_config=None, *, scan_top_edge=None):/; /            _set_book_metadata_defaults(config)/i\            if scan_top_edge is not None:\n                config.scan_top_edge = scan_top_edge
> /    if not hasattr(config, "scan_top_edge"):/i\    if scan_top_edge is not None:\n        config.scan_top_edge = scan_top_edge' src/epub_fxl_scanner/shared.py
> git diff --stat
> export PYTHONPATH=$(echo /nix/store/0bksfalic5kr2payqrh0y6b9rm60sj39-*/lib/python*/site-packages)
> script=$PWD/bin/040-scan-pages.py
> d=$(mktemp -d)
> cp config.toml "$d"
> cd "$d"
> ln -s /bin/true scanimage
> PATH="$d:$PATH" python3 "$script" fake 1 --scan-top-edge top && grep scan_top_edge */scan_config.json`
> - Ran `git diff --check; export PYTHONPATH=$(echo /nix/store/0bksfalic5kr2payqrh0y6b9rm60sj39-*/lib/python*/site-packages)
> python3 - <<'PY'
> import runpy,sys,tempfile,os,shutil,json
> from pathlib import Path
> from unittest.mock import patch
> main=runpy.run_path(str(Path('bin/040-scan-pages.py').resolve()))['main']
> root=Path.cwd()
> for args,edge in [([], 'inside'),(['--scan-top-edge','top'],'top')]:
>  with tempfile.TemporaryDirectory() as d,patch('subprocess.Popen') as p:
>   shutil.copy('config.toml',d)
>   os.chdir(d)
>   sys.argv=['scan','fake','1',*args]
>   p.return_value.__enter__.return_value.wait.return_value=0
>   main()
>   assert json.loads(next(Path('.').glob('*/scan_config.json')).read_text())['scan_top_edge']==edge
>   os.chdir(root)
> PY`
>
> </details>
</details>

Added `--scan-top-edge EDGE` to `bin/040-scan-pages.py`.

- Accepts `inside`, `outside`, `top`, or `bottom`.
- Overrides the configured edge before scan dimensions are calculated.
- Writes the effective value to `scan_config.json`.
- Preserves the configured default when omitted.

Verified both default and overridden values with a mocked scanner.

> i dont like your changes to the load_config function in src/epub_fxl_scanner/shared.py
>
> instead of the one kwarg `scan_top_edge=None` the function should accept all kwargs (`**kwargs`) and use these kwargs to override config values. for now, this should only be implemented for top-level scalar config values like `config.scan_top_edge`, but not for complex config values like `config.author` or `config.original`. i dont expect i will ever need to override such complex config values, so lets not waste energy on implementing a feature we will never need

<details><summary>2 previous messages</summary>

> I’ll replace the edge-specific parameter with `**kwargs` and check that scalar overrides take effect before the loader calculates derived settings.
>
> <details><summary>Explored 2 files, a search, ran 2 commands</summary>
>
> <details><summary>Explored 2 files, a search</summary>
>
> - Read `./src/epub_fxl_scanner/shared.py`
> - Searched for `author|original|load_config\(` in `shared.py`
> - Read `./bin/040-scan-pages.py`
>
> </details>
>
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('src/epub_fxl_scanner/shared.py')
> s=p.read_text().replace('*, scan_top_edge=None):','**kwargs):').replace('    """Load a TOML file and compute the settings used by the scanner."""','''    """Override top-level scalar settings before computing scanner settings.
>
>     None leaves the configured value unchanged.
>     """
>     def apply_overrides(values):
>         for key, value in kwargs.items():
>             if value is None:
>                 continue
>             current = values.get(key)
>             if isinstance(current, dict) and current.keys() == {"expr"}:
>                 current = None
>             if isinstance(current, (list, dict)) or not isinstance(value, (str, int, float)):
>                 raise TypeError(f"Only scalar config settings can be overridden: {key}")
>             values[key] = value
> ''').replace('            if scan_top_edge is not None:\n                config.scan_top_edge = scan_top_edge','            apply_overrides(vars(config))').replace('        elif old_config_path_050_txt.exists() or config is not None:', '            apply_overrides(values)\n        elif old_config_path_050_txt.exists() or config is not None:').replace('        values = _expand_config_references(values)','        apply_overrides(values)\n        values = _expand_config_references(values)').replace('    if scan_top_edge is not None:\n        config.scan_top_edge = scan_top_edge\n','')
> p.write_text(s)
> PY
> git diff --check; head -45 config.toml; rg 'expr' config.toml | head`
>
> - Ran `PYTHONPATH=src python3 - <<'PY'
> from epub_fxl_scanner.shared import load_config
> from pathlib import Path
> from tempfile import TemporaryDirectory
> with TemporaryDirectory() as d:
>  p=Path(d)/'test.toml'
>  p.write_text('author = [{name="A"}]\noriginal = {title="B"}\nlabel = "{num_pages}"\n'+Path('config.toml').read_text())
>  c=load_config(p,scan_top_edge='top',num_pages=123)
>  assert c.label=='123' and c.scan_top_edge=='top' and not c.do_rotate
>  assert load_config(p,scan_top_edge=None).scan_top_edge=='inside'
>  for k,v in [('author','A'),('original','B'),('title',[])]:
>   try: load_config(p,**{k:v})
>   except TypeError: pass
>   else: raise AssertionError(k)
> PY
> git diff --stat`
>
> </details>
</details>

Updated `load_config()` to accept `**kwargs` for top-level scalar overrides.

```python
config = load_config(scan_top_edge="top", num_pages=123)
```

- `None` preserves the configured value.
- Overrides apply before reference expansion and derived calculations.
- Complex values such as lists and dictionaries are rejected.

Verified scalar overrides, default preservation, and rejection of complex values. The `--scan-top-edge` CLI remains unchanged.
