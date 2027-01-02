# Fix color leveling in scan merge

> modify the python script z/bin/055-merge-scans.py
>
> currently it applies too much color-leveling to color_pages (and image_pages) (too aggressive color-leveling), which breaks the midtones of photographs and colors
>
> example input file: 040-scan-pages.20261219T135721Z+0100/238.tiff&#x20;
>
> example output file: 055-merge-scans/238.tiff
>
> problems with 055-merge-scans/238.tiff:
>
> - the original dark-red page background becomes too bright/saturated
> - the original photograph of the book author looks "burned" (too much contrast)
>
> the config.toml has
> ```ini
> color_pages = "all"
> ```
>
> so all pages should be treated as color pages
>
> expected: the script z/bin/055-merge-scans.py should apply only a "conservative" amount of color-leveling (maybe `low=5% high=95%`), or even no color-leveling at all
>
> relevant config options:
> ```arduino
> config.images_lowthresh
> config.images_highthresh
> ```
>
> the config.toml of my book already sets `config.images_lowthresh = 0`, but the 055 script seems to ignore that config:
> ```ini
> text_lowthresh = 0.3
>
> # contrast is already quite high, so we dont level images at all
> # images_lowthresh = 0.05
> images_lowthresh = 0
>
> do_level = true
> lowthresh = 0.3
> ```

<details><summary>4 previous messages</summary>

> I’ll trace how the script selects thresholds for color and image pages, then check the fix against page 238 if the scan is available.
>
> <details><summary>Ran 6 commands</summary>
>
> - Ran `git status --short; ls; rg -n 'level|thresh|color_page|image_page' z/bin/055-merge-scans.py; find . -name 238.tiff | head`
> - Ran `ls -l 0*/238.tiff; rg -n 'color_pages|image_pages|images_.*thresh|do_level' config.toml z/lib | head -70; sed -n '970,1050p' z/bin/055-merge-scans.py; rg -n 'cache|exists\(|mtime|force' z/bin/055-merge-scans.py; which python; python -c 'import cv2'`
> - Ran `rg -n 'images_highthresh|image_pages =' z -g '*.py' | head -45; rg -A25 'def apply_level' z -g 'level_colors.py'; head -45 z/bin/055-merge-scans.py; sed -n '1060,1115p' z/bin/055-merge-scans.py; ls /nix/store/*python*/bin/python3 2>/dev/null | head`
> - Ran `sed -n '680,735p' z/src/epub_fxl_scanner/shared.py; rg -n 'color_pages|image_pages|PageFilter' z/src/epub_fxl_scanner/shared.py; sed -n '88,108p' z/src/epub_fxl_scanner/level_colors.py; for d in /nix/store/*-python3-*-env; do if test -d "$d"/lib/python*/site-packages/cv2 && test -d "$d"/lib/python*/site-packages/psutil; then echo $d; break; fi; done`
> - Ran `rg -n 'num_pages|first_page|last_page|thresh' config.toml | tail -28; sed -n '622,649p' z/src/epub_fxl_scanner/shared.py; rg -n 'num_pages|first_page|last_page' z/src/epub_fxl_scanner/shared.py | tail -25; /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 z/bin/055-merge-scans.py --help | head`
> - Ran `PYTHONPATH=z/src /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 -c 'from epub_fxl_scanner.shared import load_config;c=load_config();print(c.num_pages,c.images_lowthresh,c.images_highthresh,238 in c.image_pages,238 in c.color_pages)'; rg -n '255|65535|normalize|astype|level|gamma' z/bin/055-merge-scans.py | tail -32; ls -l config.toml`
>
> </details>
>
> The current config already gives page 238 thresholds of 0 and 1. The script skips existing outputs whenever they’re newer than the scans, even after a config change. I’ll add `--force` for selective reruns and verify a fresh render in a separate directory.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `python - <<'PY'
> p='z/bin/055-merge-scans.py'
> s=open(p).read().replace('artwork = config.image_pages == "all" or (\n            isinstance(config.image_pages, list) and page in config.image_pages','artwork = any(\n            pages == "all" or (isinstance(pages, list) and page in pages)\n            for pages in (config.color_pages, config.image_pages)').replace('        image = level_colors.apply_level(image, low, high)','        if (low, high) != (0, 1):\n            image = level_colors.apply_level(image, low, high)').replace('    parser.add_argument("--debug"', '    parser.add_argument("--force", action="store_true",\n                        help="regenerate selected pages even if scans are unchanged")\n    parser.add_argument("--debug"').replace('        if output.is_file():','        if not args.force and output.is_file():')
> open(p,'w').write(s)
> PY
> d=$(mktemp -d); echo "$d"; /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 z/bin/055-merge-scans.py 040-scan-pages.* --pages 238 --dst "$d" --debug --force`
> - Ran `git diff --check; git diff z/bin/055-merge-scans.py; ls -R /tmp/tmp.09pTLDLVlX | head -25; sed -n '940,957p' z/bin/055-merge-scans.py`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 - <<'PY'
> import cv2,numpy as np,glob
> a,b,c=[cv2.imread(p,-1) for p in ['/tmp/tmp.09pTLDLVlX/238.tiff',glob.glob('/tmp/tmp.09pTLDLVlX/**/deskewed-unleveled.png',recursive=True)[0],'055-merge-scans/238.tiff']]
> print(np.array_equal(a,b), np.array_equal(a,c))
> for x in a,c:print(x.shape,x.dtype,np.mean((x==0)|(x==np.iinfo(x.dtype).max)))
> if a.shape==c.shape:
>  x=a[::10,::10]; m=np.iinfo(x.dtype).max
>  print(np.mean(np.clip((x.astype(float)-.3*m)*(m/(.7*m-.3*m)),0,m).astype(x.dtype)==c[::10,::10]))
> PY`
>
> </details>
</details>

Modified `z/bin/055-merge-scans.py` to:

- Use image thresholds for both `color_pages` and `image_pages`.
- Skip leveling entirely when thresholds are `0` and `1`.
- Support `--force` to regenerate existing outputs after configuration changes.

**Verified with page 238.** The regenerated TIFF matches the unlevelled image pixel-for-pixel. The proportion of color channel values at pure black or white dropped from 72.6% to 4.7%.

Your existing `config.toml` needs no changes.

Regenerate the affected page with:

```bash
z/bin/055-merge-scans.py 040-scan-pages.20261219T135721Z+0100 --pages 238 --force
```

Remove `--pages 238` to regenerate the entire book. I left your existing output files untouched.
