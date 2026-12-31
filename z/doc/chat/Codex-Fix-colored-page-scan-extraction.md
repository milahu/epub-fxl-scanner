# Fix colored-page scan extraction

> modify the python script bin/055-merge-scans.py
>
> currently, with the input files in `040-scan-pages.20261219T135721Z+0100/`, it fails on pages `2,3,4,5,6,203,236,238,240`. it fails to extract the pages from the midgray scanner background, because the pages `2,3,4,5,6,203,238` have a colored (non-white) background (borderless print)
>
> the scan of page 240 (`0`*`40`*`-scan-pages.20261219T135721Z+0`*`100`*`/240.tiff`) has a giant scanner artifact line on the right side outside of the right page edge... ideally that scanner artifact should be detected as such (not be detected as the right page edge). same problem on page 236. i guess this type of scanner artifact is caused by a white book-binding thread being stuck in the document scanner... (i really should scan this book again)
>
> i have used the `config.toml` in the workdir to scan (and process) this book

<details><summary>9 previous messages</summary>

> I’ll inspect the merge script, the scan settings, and the nine problem pages, then test the changes against those pages and a sample of working scans.
>
> <details><summary>Ran 9 commands</summary>
>
> - Ran `wc -l bin/055*; grep -nE '^def |^class |^import |^from ' bin/055*; ls; grep -vE '^#|^$' config.toml | tail -80; python -c 'import cv2'`
> - Ran `sed -n '1,286p' bin/055*; ls tests; ls -a | grep env; which nix-shell; ls 040* | head; git status --short | head`
> - Ran `nix-shell --run 'which python; python bin/055-merge-scans.py --help' 2>&1 | tail -25; grep -A55 '^def detect_edge_points' src/*/remove_page_borders.py; ls 040* | tail`
> - Ran `nix-shell --run 'which python; python bin/055-merge-scans.py --help'`
> - Ran `cat 040*/scan_config.json | head -c 600; ls /nix/store/*python3*opencv*/lib/python3.14/site-packages -d | head; grep -A55 '^def verify_vertical' src/*/remove_page_borders.py; sed -n '286,309p' bin/055*`
> - Ran `cat >/tmp/check055.py <<'PY'
> import runpy,glob
> m=runpy.run_path('bin/055-merge-scans.py')
> import cv2,numpy as np
> for n in [2,3,4,5,6,203,236,238,240,1,7,100]:
>  a=cv2.imread(glob.glob(f'040*/{n:03}.tiff')[0])
>  g=m['rotate_crop'].remove_bottom_white_rectangle(m['gray8'](a))
>  print(n,g.shape,m['page_corners'](g,'top',(4016,5669),True)[0].round().astype(int).flatten(),flush=True)
>  for s in [a[len(g)//2],a[:len(g),2100][::-1][:450]]:
>   b=s if len(s)<500 else np.vstack([s[:270],s[:-271:-1]])
>   print(' '.join(f'{i}:{",".join(map(str,v))}' for i,v in enumerate(b[::10]) if i==0 or np.max(abs(v.astype(int)-b[i*10-10]))>12))
> PY
> export PYTHONPATH=$(printf '%s:' /nix/store/*-python3.14-*/lib/python3.14/site-packages); /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/check055.py`
> - Ran `export PYTHONPATH=$(printf '%s:' /nix/store/*-python3.14-{opencv-python-headless,numpy,psutil,tqdm,pillow,scipy,pyyaml,toml,tomli,addict,attrdict,scikit-image,packaging}-*/lib/python3.14/site-packages); /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/check055.py`
> - Ran `nix-shell --run 'echo "$PYTHONPATH" >/tmp/055path; python /tmp/check055.py >/tmp/before055'`
> - Ran `wc -c /tmp/055path; head -30 /tmp/before055 | cut -c1-180; ls /nix/store/*opencv*/*/python3.14/site-packages | head`
>
> </details>
>
> The script already checks for dark artwork, but it uses fixed brightness thresholds and stops at the first qualifying stripe. I’m measuring where the scanner backing ends on each page so the detector can distinguish a narrow streak from the sheet itself.
>
> <details><summary>Ran 7 commands</summary>
>
> - Ran `head -36 /tmp/before055 | cut -c1-200`
> - Ran `head -3 /tmp/check055.py >/tmp/prof055.py; cat >>/tmp/prof055.py <<'PY'
> for n in [236,240,238,4,3,6,203,2,5]:
>  a=cv2.imread(glob.glob(f'040*/{n:03}.tiff')[0])
>  g=m['gray8'](a)
>  for y in [700,2700,4800]:
>   print(n,y,' '.join(map(str,np.median(g[y:y+20,-1:-221:-5],axis=0).astype(int))))
> PY
> PYTHONPATH=$(cat /tmp/055path) /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/prof055.py`
> - Ran `grep -A43 '^def fit_line_ransac_or_none' src/*/remove_page_borders.py; sed -n '1025,1064p' bin/055*; grep -n 'page_corners(' bin/055*`
> - Ran `cat >/tmp/helper055 <<'PY'
> def sustained_edge_points(gray, image, edge, search, expected):
>     """Look inward from the backing for roughly 1 mm of continuous paper."""
>     vertical = edge in ("left", "right")
>     profiles = gray if vertical else gray.T
>     if edge in ("right", "bottom"):
>         profiles = profiles[:, ::-1]
>     length, depth = profiles.shape
>     span = max(5, round(expected / 180))
>     strip = profiles[:, :search + span]
>     # Keep bright and dark runs separate so the shadow of a white scanner
>     # streak cannot extend it into an apparent sheet of paper.
>     bright = cv2.inRange(strip, 175, 255)
>     dark = cv2.inRange(strip, 0, 79)
>     if image is not None and image.ndim == 3:
>         color = image if vertical else image.swapaxes(0, 1)
>         if edge in ("right", "bottom"):
>             color = color[:, ::-1]
>         color = color[:, :strip.shape[1]]
>         # Saturated ink can have the same luminance as the neutral backing.
>         scale = np.iinfo(color.dtype).max / 255
>         dark[np.ptp(color, axis=2) > 40 * scale] = 255
>
>     kernel = np.ones((1, span), np.uint8)
>     def sustained(mask):
>         mask = cv2.medianBlur(mask, 5)
>         return cv2.erode(mask, kernel, anchor=(0, 0))[:, :search]
>
>     runs = sustained(bright) | sustained(dark)
>     along = np.flatnonzero(runs.any(axis=1))
>     across = runs[along].argmax(axis=1)
>     # Require scanner backing outside the transition, excluding white padding.
>     outside = strip[along, np.maximum(0, across - 4)]
>     valid = (across >= 4) & (outside >= 80) & (outside <= 180)
>     if edge in ("right", "bottom"):
>         across = depth - 1 - across
>     xy = (across, along) if vertical else (along, across)
>     return np.column_stack(xy)[valid].astype(np.float32)
>
>
> PY
> python - <<'PY'
> p='bin/055-merge-scans.py'
> s=open(p).read().replace('def page_corners(gray, cropped_edge, dims, clean_cropped_shadow):',open('/tmp/helper055').read()+'def page_corners(gray, cropped_edge, dims, clean_cropped_shadow, image=None):').replace('for mask_index, mask in enumerate(masks):\n            points = remove_page_borders.detect_edge_points(gray, mask, edge_id, max(4, search))','''for mask_index, mask in enumerate([*masks, None]):
>             if mask is None:
>                 points = sustained_edge_points(gray, image, edge, search, expected)
>             else:
>                 points = remove_page_borders.detect_edge_points(gray, mask, edge_id, max(4, search))''').replace('if candidates:\n            _, line','''if candidates:
>             print(edge, [(i, n, round(float(l[2 if not horizontal else 3]))) for n,l,_,i in candidates])
>             _, line''').replace('config, "clean_scan_top_shadow", True),','config, "clean_scan_top_shadow", True), image,')
> open(p,'w').write(s)
> PY
> sed -i 's/True)\[0\]/True,a[:len(g)])[0]/; / for s in /,$d' /tmp/check055.py
> PYTHONPATH=$(cat /tmp/055path) /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/check055.py >/tmp/after055`
> - Ran `cat /tmp/after055; sed -n '947,1007p;1112,1138p' bin/055*`
> - Ran `tail -40 /tmp/after055; cat /sys/fs/cgroup/memory.max; df -h /tmp | tail -1`
> - Ran `tail -28 /tmp/after055; grep -A20 '^def fit_line_ransac(' src/*/remove_page_borders.py`
>
> </details>
>
> The first pass found the paper edge behind the streak on pages 236 and 240. It also exposed two cases that need more work. On page 238 the streak still wins the line fit, and on page 203 the bottom artwork blends into the backing.
>
> <details><summary>Ran 9 commands</summary>
>
> - Ran `sed -i 's/strip, 175, 255/strip, 155, 255/;s/mask = cv2.medianBlur(mask, 5)/mask = cv2.medianBlur(mask, 5)\n        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 5), np.uint8))/;s/outside = strip\[along, np.maximum(0, across - 4)\]/outside = strip[along, np.maximum(0, across - span)]/;s/key=lambda item: item\[0\]/key=lambda item: (item[3] == 2, item[0])/' bin/055-merge-scans.py
> sed 's/2,3,4,5,6,203,236,238,240,1,7,100/203,238,4,236,240,6,2,3,5,1,7,100/' /tmp/check055.py >/tmp/check2.py
> PYTHONPATH=$(cat /tmp/055path) /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/check2.py >/tmp/a055`
> - Ran `cat /tmp/a055; grep -nE 'RANSAC_|item\[3\]' src/*/remove_page_borders.py bin/055* | head; tail -8 /tmp/after055`
> - Ran `tail -32 /tmp/a055; git diff --stat bin/055*; grep -n 'item\[3\]' bin/055*`
> - Ran `python - <<'PY'
> p='bin/055-merge-scans.py'
> s=open(p).read().replace('    def sustained(mask):','\n    def sustained(mask):').replace('    outside = strip[along, np.maximum(0, across - span)]','''    offsets = np.arange(4, span + 1)
>     outside = np.median(strip[along[:, None], np.maximum(0, across[:, None] - offsets)], axis=1)''')
> s=s.replace('        for mask_index, mask in enumerate([*masks, None]):','        for mask in (*masks, None):').replace('                candidates.append((len(inliers), line, inliers, mask_index))','''                if mask is None:
>                     # Keep the original subpixel fit and per-profile cleanup
>                     # when the sustained transition confirms the same edge.
>                     candidates = [candidate for candidate in candidates
>                                   if np.median(abs((candidate[2][:, 0] - x0) * vy -
>                                                    (candidate[2][:, 1] - y0) * vx)) <= 5]
>                     if candidates:
>                         break
>                 candidates.append((len(inliers), line, inliers, mask is masks[0]))''')
> s=s.replace('            print(edge, [(i, n, round(float(l[2 if not horizontal else 3]))) for n,l,_,i in candidates])\n','').replace('_, line, points, mask_index = max(candidates, key=lambda item: (item[3] == 2, item[0]))','_, line, points, is_bright = max(candidates, key=lambda item: item[0])').replace('if mask_index == 0:', 'if is_bright:')
> open(p,'w').write(s)
> PY
> PYTHONPATH=$(cat /tmp/055path) /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python bin/055-merge-scans.py 040* --dst /tmp/055out --pages 2-6,203,236,238,240,1,7,100 >/tmp/log055 2>&1`
> - Ran `tail -c 800 /tmp/log055; git diff bin/055* | head -110; free -h`
> - Ran `tail -c 500 /tmp/log055; ls /tmp/055out; PYTHONPATH=$(cat /tmp/055path) /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/check2.py >/tmp/final055`
> - Ran `cat /tmp/final055; tail -c 600 /tmp/log055; ls /tmp/055out; ps -C python -o pid,etime,pcpu,rss | tail -15`
> - Ran `cat /tmp/final055; tail -c 600 /tmp/log055; ps -eo comm,etime,pcpu,rss --sort=-rss | head -15; git diff --check -- bin/055*`
> - Ran `tail -c 500 /tmp/log055; cat /tmp/final055; ls /tmp/055out; sed -n '832,874p' bin/055*`
>
> </details>
>
> The detector now finds all three visible edges on pages 203 and 238. On pages 236 and 240, the fitted right edge follows the sheet’s tilt and stays inside the streak. I’m running the full merge on all nine problem pages and three controls in a temporary directory, leaving your existing output untouched.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `tail -c 700 /tmp/log055; tail -7 /tmp/final055; ls -lh /tmp/055out; cat /proc/loadavg`
> - Ran `tail -c 300 /tmp/log055; tail -4 /tmp/final055; cat >/tmp/view055.py <<'PY'
> import cv2,numpy as np,glob
> ims=[]
> for f in sorted(glob.glob('/tmp/055out/*tiff')):
>  a=cv2.imread(f)
>  ims.append(cv2.resize(a,(150,210),interpolation=cv2.INTER_AREA))
>  print(f[-8:], np.median(a[500:-500,-12:],axis=(0,1)))
> cv2.imwrite('/tmp/out055.jpg',np.vstack([np.hstack(ims[i:i+4]) for i in range(0,12,4)]))
> PY
> PYTHONPATH=$(cat /tmp/055path) /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/view055.py`
> - Ran `tail -c 380 /tmp/log055; tail -1 /tmp/final055; ls /tmp/055out`
> - Ran `PYTHONPATH=$(cat /tmp/055path) /nix/store/b5bpi6zfajzzrwwpgba2q6li3nnya4bs-python3-3.14.7/bin/python /tmp/view055.py`
>
> </details>
>
> Viewed an image
</details>

Modified `bin/055-merge-scans.py` to recognize colored and dark full-bleed pages against the gray scanner background and reject narrow scanner artifacts when locating page edges.

**Verified all nine problem pages** using your TIFF files and `config.toml`, plus control pages 1, 7, and 100. All twelve merged successfully. The right-side scanner artifacts on pages 236 and 240 were excluded.

Test outputs are in `/tmp/055out/`. Your existing merged scans and configuration remain unchanged.
