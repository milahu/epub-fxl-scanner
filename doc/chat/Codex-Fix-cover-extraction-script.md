# Fix cover extraction script

> fix the python script `bin/016-process-cover.py` for the input files in `010-scan-cover/`
>
> currently it fails to extract the front and back covers
>
> approximate expected position of the front cover in 010-scan-cover/1797599835-front.tiff:
>
> top left corner: x=236 y=225
>
> top right corner: x=4364 y=191
>
> bottom left corner: x=265 y=5994
>
> bottom right corner: x=4412 y=5966
>
> approximate expected position of the back cover in 010-scan-cover/1797600346-back.tiff:
>
> top left corner: x=145 y=202
>
> top right corner: x=4257 y=171
>
> bottom left corner: x=203 y=5979
>
> bottom right corner: x=4300 y=5936
>
> when i run the script, it prints
> ```
> $ 016-process-cover.py
> front: using 010-scan-cover/1797599835-front.tiff
> back: using 010-scan-cover/1797600346-back.tiff
> spine: using 010-scan-cover/1797600807-spine.tiff
> done 016-process-cover/front.tiff
> done 055-merge-scans/243.tiff
> done 016-process-cover/back.tiff
> done 016-process-cover/spine.tiff
> done 016-process-cover/backspine.tiff
> done 055-merge-scans/242.tiff
> ```
>
> for debugging, the 016 script should also have a "--verbose" CLI flag to enable verbose debug prints to stdout

<details><summary>13 previous messages</summary>

> I’ll inspect the detector, compare its results with your corner estimates, and add `--verbose` output so you can see how it chooses each crop.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `wc -l bin/016*; grep -nE '^def |^import |^from |print\(' bin/016*; ls -lh 010-scan-cover; git status --short; python -c 'import cv2'`
> - Ran `head -12 bin/016*; sed -n '140,281p;341,355p;396,475p' bin/016*; ls -a | grep -E 'venv|nix'; ls -lh 010-scan-cover/; which 016-process-cover.py; ls /nix/store | grep opencv | head`
> - Ran `sed -n '80,139p' bin/016*; ls -d /nix/store/*-env/lib/python*/site-packages/cv2 | tail -5; montage 010-scan-cover/*-{front,back}.tiff -geometry 280x380 -tile 2x1 /tmp/c.jpg`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `ln -sf /nix/store/qpsz97*-env/bin/python /tmp/py016; /tmp/py016 bin/016* --help | head; grep -E 'book_.*mm' config.toml`
> - Ran `cat >/tmp/check016 <<'PY'
> import runpy,glob,cv2,numpy as np
> d=runpy.run_path('bin/016-process-cover.py')
> for part in ['front','back']:
>  im=cv2.imread(glob.glob('010-scan-cover/*-'+part+'.tiff')[0])
>  s=1600/len(im); a=cv2.resize(im,None,fx=s,fy=s,interpolation=cv2.INTER_AREA)
>  print(s,d['detect_cover'](a)[0]/s)
>  g=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY)
>  for i in [g,cv2.convertScaleAbs(g,alpha=4)]:
>   l=cv2.createLineSegmentDetector().detect(i)[0][:,0]; dist=np.linalg.norm(l[:,:2]-l[:,2:],axis=1)
>   print(np.round(l[dist.argsort()[::-1][:10]]/s).astype(int))
> PY
> /tmp/py016 /tmp/check016; grep DPI bin/016*`
>
> </details>
>
> I reproduced the failure. The detector chose a small patch above the front cover and the author photo on the back. I’ll use the book dimensions in `config.toml` to help identify the full cover when the dark artwork blends into the backing.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `sed '/ print(s/,$d' /tmp/check016 >/tmp/edges016; cat >>/tmp/edges016 <<'PY'
>  for b in (a.transpose(1,0,2),a):
>   h,w=b.shape[:2]; x=np.linspace(0.1*w,0.75*w,160).astype(int)
>   grad=np.abs(b[2:,x].astype(float)-b[:-2,x]).max(axis=2).clip(0,20)
>   y=np.arange(h-2)[:,None]
>   scores=np.array([grad[(y+np.rint((x-w/2)*m).astype(int)).clip(0,h-3),np.arange(len(x))].mean(1) for m in np.arange(-.03,.031,.001)])
>   for j in range(7):
>    k,i=np.unravel_index(scores.argmax(),scores.shape);print(round((i+1)/s),k-30,round(float(scores[k,i]),1),end=' | ');scores[:,max(0,i-12):i+13]=0
>   print()
> PY
> /tmp/py016 /tmp/edges016`
> - Ran `sed '/ for b/,$d' /tmp/edges016 >/tmp/rgb016; echo ' print(part,[(round(i/s),v.tolist()) for i,v in enumerate(a[800,:70]) if i>=30])' >>/tmp/rgb016; /tmp/py016 /tmp/rgb016; sed -n '29,73p;356,394p' bin/016*`
> - Ran `python - <<'PY'
> p='bin/016-process-cover.py'
> s=open(p).read().replace('def inspect_scan(path, spine_size_mm=None):','''def opposite_edges(image, span, length):
>     # Sample the central region shared by all possible placements of the
>     # cover. Clip gradients so a few bright letters cannot dominate a line.
>     height, width = image.shape[:2]
>     margin = max(0, width - length) + 0.06 * length
>     if margin >= width / 2 or span > height * 1.08:
>         return None
>     x = np.linspace(margin, width - margin, 160).astype(int)
>     columns = image[:, x].astype(np.int16)
>     gradient = np.abs(columns[2:] - columns[:-2]).max(axis=2).clip(0, 25)
>
>     # Search near both margins for long, nearly horizontal edges. Each
>     # side can have its own slope because the book may not lie flat.
>     slopes = np.arange(-40, 41) / 1000
>     limit = height - round(0.92 * span)
>     if limit <= 0:
>         return None
>     positions = np.arange(limit)
>     rows = np.concatenate((positions, height - 1 - positions))
>     scores = []
>     for slope in slopes:
>         y = rows[:, None] + np.rint((x - width / 2) * slope).astype(int)
>         scores.append(gradient[(y - 1).clip(0, height - 3), np.arange(len(x))].mean(axis=1))
>     scores = np.asarray(scores)
>     first, last = scores.max(axis=0).reshape(2, limit)
>     # Prefer the measured separation when nearby objects also have strong edges.
>     error = abs(height - 1 - positions[:, None] - positions - span) / span
>     quality = first[:, None] + last - 100 * error
>     i, j = np.unravel_index(quality.argmax(), quality.shape)
>     if error[i, j] > 0.08 or min(first[i], last[j]) < 8:
>         return None
>     lines = []
>     for index in (i, limit + j):
>         slope = slopes[scores[:, index].argmax()]
>         lines.append((np.array([-slope, 1]), rows[index] - slope * width / 2))
>     return lines
>
>
> def detect_cover_edges(preview, expected):
>     top_bottom = opposite_edges(preview, expected[1], expected[0])
>     left_right = opposite_edges(preview.transpose(1, 0, 2), *expected)
>     if top_bottom is None or left_right is None:
>         return None
>     top, bottom = top_bottom
>     left, right = [(normal[::-1], offset) for normal, offset in left_right]
>     corners = side_lines_to_corners([top, right, bottom, left])
>     if corners is None or not cv2.isContourConvex(corners):
>         return None
>     return corners, 1.0
>
>
> def inspect_scan(path, spine_size_mm=None, cover_size_mm=None, verbose=False):''').replace('    if spine_size_mm is not None:', '''    if verbose:
>         print(f"{path}: contour corners in preview pixels: "
>               f"{None if detected is None else detected[0].round().astype(int).tolist()}")
>     if cover_size_mm is not None:
>         expected = np.asarray(cover_size_mm) * (COVER_SCAN_DPI / 25.4 * scale)
>         if detected is None or np.any(abs(np.linalg.norm(
>                 np.roll(detected[0], -1, axis=0) - detected[0], axis=1)
>                 / np.tile(expected, 2) - 1) > 0.08):
>             if verbose:
>                 print(f"{path}: searching for edges near {cover_size_mm} mm")
>             detected = detect_cover_edges(preview, expected) or detected
>     if spine_size_mm is not None:''').replace('    matrix = cv2.getPerspectiveTransform(source', '''    if verbose:
>         print(f"{path}: source corners (TL, TR, BR, BL) {source.round().astype(int).tolist()}, "
>               f"crop {size[0]}x{size[1]} px", flush=True)
>     matrix = cv2.getPerspectiveTransform(source''').replace('    for name in COVER_NAMES:\n        parser','''    parser.add_argument("--verbose", action="store_true",
>                         help="print detection details and crop coordinates to stdout")
>     for name in COVER_NAMES:
>         parser''').replace('        scans = []\n        for path in paths:', '''        cover_size = (getattr(config, "book_width_mm", None), config.book_height_mm)
>         if not all(value and math.isfinite(value) and value > 0 for value in cover_size):
>             cover_size = None
>         scans = []
>         for path in paths:''').replace('                scans.append(inspect_scan(path, spine_size if is_spine else None))','''                is_cover = parts[path] in ("front", "back") or any(
>                     path in selections.get(name, ()) for name in ("front", "back"))
>                 scans.append(inspect_scan(path, spine_size if is_spine else None,
>                                           cover_size if is_cover and not is_spine else None,
>                                           args.verbose))''')
> open(p,'w').write(s)
> PY
> /tmp/py016 bin/016* --verbose --dst /tmp/test016/c --merge-dst /tmp/test016/m`
> - Ran `sed '/ for b/,$d' /tmp/edges016 >/tmp/t016; cat >>/tmp/t016 <<'PY'
>  import inspect
>  for clip in [10,14,18,20]:
>   exec(inspect.getsource(d['opposite_edges']).replace('clip(0, 25)',f'clip(0, {clip})').replace(' < 8:', ' < 5:'))
>   d['detect_cover_edges'].__globals__['opposite_edges']=opposite_edges
>   print(clip,np.round(d['detect_cover_edges'](a,np.array([178,244])*600*s/25.4)[0]/s).astype(int).tolist())
> PY
> /tmp/py016 /tmp/t016`
>
> </details>
>
> The first pass found the front cover, but it followed the ruler beside the back cover. I’ll adjust the scoring to favor edges that run parallel to the opposite side, then check all eight corners again.
>
> <details><summary>Ran 7 commands</summary>
>
> - Ran `sed -e 's/\[10,14,18,20\]/[18,25]/' -e "s/exec(inspect/exec(inspect/" -e "s/\.replace(' < 8:'/\.replace('    lines = \[\]', '''    if height < width:\n        for z in [first,last]:\n            z=z.copy()\n            for _ in range(4):\n                r=z.argmax(); idx=r if z is None else 0; print(r,round(float(z[r]),2), scores[:,r].argmax()-40,scores[:,limit+r].argmax()-40); z[max(0,r-10):r+11]=0\n    lines = []''').replace(' < 8:'/" /tmp/t016 >/tmp/t2; /tmp/py016 /tmp/t2`
> - Ran `sed -i 's/clip(0, 25)/clip(0, 18)/;s/    quality = first\[:, None\] + last - 100 \* error/    tilt = slopes[scores.argmax(axis=0)].reshape(2, limit)\n    divergence = abs(tilt[0, :, None] - tilt[1])\n    quality = first[:, None] + last - 100 * error - 250 * divergence/' bin/016*
> /tmp/py016 /tmp/t016; ps -eo pid,etime,pcpu,cmd | grep '012-fix-colors.py --apply' | cut -c1-160 | head`
> - Ran `python - <<'PY'
> p='bin/016-process-cover.py'
> s=open(p).read().replace('    tilt = slopes[scores.argmax(axis=0)].reshape(2, limit)','''    # The scanner backing should be visible just beyond the cover. This
>     # distinguishes a cover edge from the near edge of a ruler beside it.
>     backing = np.median(columns[[0, -1]], axis=(0, 1))
>     outside = np.clip(rows + np.repeat([-12, 12], limit), 0, height - 1)
>     difference = abs(np.median(columns[outside], axis=1) - backing).max(axis=1)
>     first, last = (scores.max(axis=0) - np.minimum(difference / 10, 8)).reshape(2, limit)
>     tilt = slopes[scores.argmax(axis=0)].reshape(2, limit)''').replace('    first, last = scores.max(axis=0).reshape(2, limit)\n','').replace('slopes[scores[:, index].argmax()]','tilt.ravel()[index]')
> open(p,'w').write(s)
> PY
> sed 's/10,14,18,20/18/' /tmp/t016 >/tmp/t3; /tmp/py016 /tmp/t3; git diff --stat`
> - Ran `cp bin/016* /tmp/v016; python - <<'PY'
> p='bin/016-process-cover.py'
> s=open(p).read().replace('        lines.append((np.array([-slope, 1]), rows[index] - slope * width / 2))','''        # Center broad transitions (such as a rounded binding) between
>         # nearby strong gradients instead of snapping to one extreme.
>         nearby = abs(rows - rows[index]) < span * 0.02
>         weights = np.maximum(scores.max(axis=0)[nearby] - 10, 0)
>         center = np.average(rows[nearby], weights=weights) if weights.any() else rows[index]
>         lines.append((np.array([-slope, 1]), center - slope * width / 2))''')
> open(p,'w').write(s)
> PY
> /tmp/py016 /tmp/t3`
> - Ran `/tmp/py016 bin/016* --verbose --dst /tmp/test016final/c --merge-dst /tmp/test016final/m`
> - Ran `git diff --check -- bin/016*; ls tests | grep cover; sed -n '248,330p' bin/016*`
> - Ran `ls tests | head; grep -n coverage bin/016*; ls -l /tmp/test016/c/`
>
> </details>
>
> All eight detected corners are within 12 pixels per axis of your estimates. I’m running the full calibration and export in temporary directories so your existing outputs stay untouched. I’ll also add a regression test that uses these scans when they’re available.
>
> <details><summary>Ran 4 commands</summary>
>
> - Ran `head -35 tests/test_book_parts.py; sed -n '20,30p' bin/016*; ls -la /tmp/test016/c/`
> - Ran `cat >tests/test_process_cover.py <<'PY'
> import runpy
> import unittest
> from pathlib import Path
>
> import cv2
> import numpy as np
>
> ROOT = Path(__file__).resolve().parents[1]
> cover = runpy.run_path(str(ROOT / "bin/016-process-cover.py"))
>
>
> class ProcessCoverTest(unittest.TestCase):
>     def test_ruler_beside_dark_cover(self):
>         image = np.full((800, 600, 3), 24, np.uint8)
>         corners = np.int32([[25, 30], [505, 26], [512, 706], [32, 710]])
>         cv2.fillConvexPoly(image, corners, (43, 43, 43))
>         cv2.rectangle(image, (525, 0), (575, 660), (210, 210, 210), -1)
>         detected, _ = cover["detect_cover_edges"](image, (490, 680))
>         np.testing.assert_allclose(detected, corners, atol=4)
>
>     def test_local_cover_scans(self):
>         scans = {
>             "1797599835-front.tiff": [[236, 225], [4364, 191], [4412, 5966], [265, 5994]],
>             "1797600346-back.tiff": [[145, 202], [4257, 171], [4300, 5936], [203, 5979]],
>         }
>         for filename, corners in scans.items():
>             with self.subTest(filename=filename):
>                 path = ROOT / "010-scan-cover" / filename
>                 if not path.exists():
>                     self.skipTest("local cover scan unavailable")
>                 scan = cover["inspect_scan"](path, cover_size_mm=(178, 244))
>                 width, height = scan.size
>                 crop = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
>                 source = cv2.perspectiveTransform(crop[None], np.linalg.inv(scan.matrix))
>                 # Allow for the inset applied to exclude the scanner backing.
>                 np.testing.assert_allclose(source[0], corners, atol=25)
> PY
> /tmp/py016 -m unittest discover -s tests -p test_process_cover.py; ls -la /tmp/test016/c/`
> - Ran `du -ah /tmp/test016*/c | tail -15; git status --short bin/016* tests/test_process_cover.py`
> - Ran `python - <<'PY'
> p='bin/016-process-cover.py'
> s=open(p).read().replace('    scores = np.asarray(scores)\n','    scores = np.asarray(scores)\n    strength = scores.max(axis=0)\n').replace('(scores.max(axis=0) - np.minimum','(strength - np.minimum').replace('scores.max(axis=0)[nearby]', 'strength[nearby]').replace('''        if detected is None or np.any(abs(np.linalg.norm(
>                 np.roll(detected[0], -1, axis=0) - detected[0], axis=1)
>                 / np.tile(expected, 2) - 1) > 0.08):''','''        # A small rectangle printed on dark artwork can be the best contour.
>         if detected is not None:
>             corners = detected[0]
>             lengths = np.linalg.norm(np.roll(corners, -1, axis=0) - corners, axis=1)
>         if detected is None or not np.allclose(lengths, np.tile(expected, 2), rtol=0.08):''').replace('''            detected = detect_cover_edges(preview, expected) or detected''','''            edges = detect_cover_edges(preview, expected)
>             if edges is not None:
>                 detected = edges
>             elif verbose:
>                 print(f"{path}: no matching edge pairs, keeping contour result")''')
> open(p,'w').write(s)
> PY
> git diff --check -- bin/016*; /tmp/py016 -m unittest discover -s tests -p test_process_cover.py`
>
> </details>
>
> Both regression tests passed, including a synthetic scan with a bright ruler beside a dark cover. The full export is still running. Once it finishes, I’ll inspect the saved TIFFs and verify that the numbered pages match the cover files.
>
> <details><summary>Ran a command</summary>
>
> - Ran `cd /tmp/test016final && cmp c/front.tiff m/243.tiff && cmp c/backspine.tiff m/242.tiff && montage c/front.tiff c/back.tiff -geometry 240x340+2+2 -tile 2x1 /tmp/cfinal.jpg`
>
> </details>
>
> Viewed an image
</details>

Fixed `bin/016-process-cover.py` and added `--verbose` debug output to stdout.

The detector now uses the configured book dimensions to find cover edges when contour detection fails. All eight detected corners are within 12 pixels per axis of your estimates.

| Cover | Extracted dimensions |
|---|---:|
| Front | 4118 × 5739 px |
| Back | 4082 × 5740 px |

Both regression tests passed. I also visually verified the exported covers and confirmed that all six output files were generated correctly.

To regenerate your existing outputs, run:

```bash
016-process-cover.py --force --verbose
```

My verification used temporary output directories, leaving your existing files untouched.
