# Detect weak scanner artifacts

> modify to the python script bin/042-find-broken-scans.py
>
> currently it fails to detect weak scanner artifacts, for example in the scanned page image `040-scan-pages.20261226T132426Z+0100/011.tiff`, there is a weak scanner artifact around X=2605 (width between 2 and 4 pixels, lets say the width is 3 pixels). from the page contents, this weak scanner artifact is almost invisible, but it is clearly visible on the midgray scanner background between Y=5494 and Y=5526. so one optimization for this script is this: only analyze the midgray scanner background at the scanned bottom edge (the opposite edge of `config.scan_top_edge`). at the scanned bottom edge, there is always a horizontal strip of the midgray scanner background across the full width of the scanned image. with `config.scan_top_edge = "top"`, this gray strip is at the bottom of the image, between the book page (about 90% of the image height at the top of the image) and the solid-perfect-white rectangle (about 5% of the image height at the bottom of the image)
>
> i expect this optimization will make this script at least 10 times faster, and with this strategy we also find weak scanner artifacts

<details><summary>6 previous messages</summary>

> I’ll inspect the detector and measure the gray strip in `011.tiff`, then check detection and runtime against the current script.
>
> <details><summary>Ran 6 commands</summary>
>
> - Ran `wc -l bin/042*; head -180 bin/042-find-broken-scans.py; ls 040*132426*/ | head; git status --short; which python; python -c 'import numpy,cv2,tifffile'`
> - Ran `sed -n '180,285p' bin/042*py; grep -nE 'def |gray|score|ratio|cv2|scan_top_edge' bin/042*py | tail -65; ls -a | grep -E 'env|nix'; file 040*132426*/011.tiff; head -30 bin/040*py; rg 'scan_top_edge' src | head`
> - Ran `sed -n '402,538p;818,840p;942,$p' bin/042*py; grep -inE 'tiff|python|pillow' shell.nix; rg -A12 'SCAN_ROTATIONS =' src; ls /nix/store/*env/bin/python3 | tail; ls config*; which nix-shell`
> - Ran `grep -nE 'rotat|scan_top_edge' bin/040*py; grep scan_top_edge config.toml; ls -d /nix/store/*-env/lib/python*/site-packages/doxapy* | head; sed -n '351,400p' bin/042*py; ls 040*132426*/ | tail`
> - Ran `cat 040*132426*/scan_config.json | head; for d in /nix/store/*-env/lib/python*/site-packages/doxapy; do p=$d/../../../../bin/python; if "$p" bin/042*py --help >/dev/null 2>/tmp/042err; then echo "$p" >/tmp/042py; break; fi; done; cat /tmp/042{py,err}; $(cat /tmp/042py) - <<'PY'
> import glob,numpy as np
> from PIL import Image
> im=Image.open(glob.glob('040*132426*/011.tiff')[0])
> print(str(im.tile)[:300])
> a=np.array(im.convert('L'))
> for y in range(5470,5540,4):print(y,np.percentile(a[y],[0,2,50,98,100]))
> print(a[5494:5527,2595:2616].mean(0).round(1))
> PY`
> - Ran `grep edge 040*132426*/scan_config.json; for d in /nix/store/*-env/lib/python*/site-packages/doxapy; do p=${d%%/lib/*}/bin/python3; if "$p" bin/042*py --help >/dev/null 2>/tmp/042err; then echo "$p" >/tmp/042py; break; fi; done; cat /tmp/042{py,err}; $(cat /tmp/042py) - <<'PY'
> import glob,numpy as np
> from PIL import Image
> im=Image.open(glob.glob('040*132426*/011.tiff')[0])
> print(str(im.tile)[:300])
> a=np.array(im.convert('L'))
> for y in range(5470,5540,4):print(y,np.percentile(a[y],[0,2,50,98,100]))
> print(a[5494:5527,2595:2616].mean(0).round(1))
> PY`
>
> </details>
>
> On `011.tiff`, the white padding starts at row 5526. The line peaks about 40 gray levels above its neighbors in the strip. I also confirmed that the raw scans stay in scanner orientation, so the trailing edge is at the bottom of the file regardless of which book edge entered first.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat >/tmp/042check <<'PY'
> import glob,numpy as np
> from PIL import Image
> for f in sorted(glob.glob('040*132426*/*.tiff'))[:24]:
>  im=Image.open(f)
>  a=np.memmap(f,'u1','r',im.tile[0].offset,shape=(im.height,im.width,3))
>  end=np.flatnonzero((a[-1000:,::80,1]!=255).any(1))[-1]+im.height-999
>  g=a[end-20:end].mean((0,2))
>  d=g-np.median(np.lib.stride_tricks.sliding_window_view(np.pad(g,6,'edge'),13),1)
>  print(f[-8:],end,np.percentile(g,[1,50,99]).round(),np.where(abs(d)>9)[0][:24])
> PY
> $(cat /tmp/042py) /tmp/042check; sed -n '292,325p;840,890p' bin/042*py; git show HEAD:bin/042-find-broken-scans.py >/tmp/042old.py`
> - Ran `rg 'WHITE_|MIN_SCORE|MAX_PAGE_GAP|DARK_LINE|MIN_LINE|extend_cluster' bin/042*py; cat >/tmp/042bench <<'PY'
> import runpy,glob,time,sys,statistics
> m=runpy.run_path(sys.argv[1])
> files=sorted(glob.glob('040*132426*/*.tiff'))
> times=[]
> for f in [files[10]]+files[:12]:
>  t=time.perf_counter()
>  d=m['detect_page'](f)
>  times.append(time.perf_counter()-t)
>  if f==files[10]: print(d[:5])
> print('mean',statistics.mean(times[1:]))
> PY
> $(cat /tmp/042py) /tmp/042bench /tmp/042old.py`
> - Ran `python - <<'PY'
> p='bin/042-find-broken-scans.py'
> s=open(p).read().replace('import psutil','import psutil\nfrom PIL import Image')
> a=s.index('WHITE_THRESHOLD'); b=s.index('IMAGE_VIEWER =')
> s=s[:a]+'''BACKGROUND_ROWS = 24
> MIN_BACKGROUND_ROWS = 6
> MAX_LINE_WIDTH = 4
> LINE_THRESHOLD = 8
>
> '''+s[b:]
> a=s.index('def find_bottom');b=s.index('def make_detection')
> s=s[:a]+'''def read_scan(filename):
>     # The scanner writes a single contiguous, uncompressed TIFF strip.
>     # Map it so that finding the trailing edge only reads the last few rows
>     # and the white padding. Let OpenCV decode other layouts and formats.
>     try:
>         with Image.open(filename) as image:
>             if image.format == "TIFF" and len(image.tile) == 1:
>                 codec, bounds, offset, args = image.tile[0]
>                 if (
>                     codec == "raw" and image.mode in ("RGB", "L")
>                     and bounds == (0, 0, image.width, image.height)
>                     and args == (image.mode, 0, 1)
>                     and image.getexif().get(274, 1) == 1
>                 ):
>                     shape = (image.height, image.width)
>                     if image.mode == "RGB":
>                         shape += (3,)
>                     return np.memmap(filename, dtype=np.uint8, mode="r",
>                                      offset=offset, shape=shape)
>     except (OSError, ValueError):
>         pass
>     return cv2.imread(str(filename), cv2.IMREAD_GRAYSCALE)
>
>
> def scanner_background(image):
>     # Raw 040 scans are still in feed orientation. config.scan_top_edge
>     # enters first, so the opposite book edge is always at high Y.
>     # Skip solid white padding in blocks, sampling across the full width.
>     end, width = image.shape[:2]
>     step = max(1, width // 128)
>     while end:
>         start = max(0, end - 64)
>         sample = image[start:end, ::step]
>         rows = np.flatnonzero(np.mean(sample, axis=tuple(range(1, sample.ndim))) < 245)
>         if rows.size:
>             end = start + int(rows[-1]) + 1
>             break
>         end = start
>
>     strip = image[max(0, end - BACKGROUND_ROWS):end]
>     if len(strip) < MIN_BACKGROUND_ROWS:
>         return None
>     if strip.ndim == 3:
>         strip = cv2.cvtColor(strip, cv2.COLOR_RGB2GRAY)
>
>     # Stop at the page, including when a skewed corner enters the strip.
>     sample = strip[:, ::step]
>     gray_rows = np.mean((sample > 50) & (sample < 200), axis=1) >= 0.98
>     rejected = np.flatnonzero(~gray_rows)
>     if rejected.size:
>         strip = strip[rejected[-1] + 1:]
>     return strip if len(strip) >= MIN_BACKGROUND_ROWS else None
>
>
> '''+s[b:]
> a=s.index('def detect_vertical');b=s.index('class ArtifactGroup')
> s=s[:a]+'''def detect_vertical_lines(image, threshold=LINE_THRESHOLD):
>     strip = scanner_background(image)
>     if strip is None:
>         return []
>
>     # Estimate the background separately on each row to follow the gradient
>     # near the paper. A horizontal median preserves narrow lines in the
>     # residual without producing artificial peaks on either side.
>     windows = np.lib.stride_tricks.sliding_window_view(
>         np.pad(strip, ((0, 0), (6, 6)), mode="edge"), 13, axis=1
>     )
>     background = np.median(windows, axis=2)
>     deviation = strip - background
>     profile = deviation.mean(axis=0)
>     candidates = np.abs(profile) > threshold
>     edges = np.flatnonzero(np.diff(candidates, prepend=False, append=False))
>
>     lines = []
>     for start, end in edges.reshape(-1, 2).tolist():
>         if end - start > MAX_LINE_WIDTH:
>             continue
>         peak = start + np.argmax(np.abs(profile[start:end]))
>         # Ratios describe persistence within the exposed background only.
>         mask = deviation[:, peak] * np.sign(profile[peak]) > threshold / 2
>         ys = np.flatnonzero(mask)
>         if mask.mean() >= 0.6:
>             lines.append(make_detection(
>                 start, end - 1, mask.mean(), ys[0] / len(strip),
>                 (ys[-1] + 1) / len(strip), abs(profile[peak]),
>             ))
>     return lines
>
>
> def detect_page(filename, threshold=LINE_THRESHOLD):
>     image = read_scan(filename)
>     if image is None:
>         print("Cannot read:", filename)
>         return []
>     return detect_vertical_lines(image, threshold)
>
>
> '''+s[b:]
> a=s.index('def detect_known');b=s.index('def find_weak')
> s=s[:a]+s[b:]
> a=s.index('            img = cv2.imread');b=s.index('            if detection is None:',a)
> s=s[:a]+'''            candidates = detect_page(filename, threshold=LINE_THRESHOLD / 2)
>             detection = max(
>                 (d for d in candidates if abs((d["x_start"] + d["x_end"]) / 2 - x) <= 3),
>                 key=lambda d: d["strength"], default=None,
>             )
> '''+s[b:]
> open(p,'w').write(s)
> PY
> $(cat /tmp/042py) /tmp/042bench bin/042*py`
>
> </details>
>
> The updated detector finds X=2603–2606 on all 24 sampled rows of `011.tiff`. Across the first 12 scans, reading and detecting one page averaged 14 ms, down from 1.34 seconds. I’ll check the full scan set now, including whether the line survives the multi-page filter.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat >/tmp/042test <<'PY'
> import runpy,glob,pathlib,numpy as np
> m=runpy.run_path(glob.glob('bin/042*py')[0])
> files=sorted(map(pathlib.Path,glob.glob('040*132426*/*.tiff')))
> print('missing', [f.name for f in files if m['scanner_background'](m['read_scan'](f)) is None])
> for parity in [0,1]:
>  fs=files[parity::2]
>  runs,_=m['process_pass'](fs,{int(f.stem):f for f in fs})
>  print([(r.median_x,min(r.pages),max(r.pages),len(r.pages)) for r in runs][:25])
>  if not parity: assert any(11 in r.pages and abs(r.median_x-2605)<2 for r in runs)
> for color in [0,1]:
>  a=np.full((100,300),255,np.uint8)
>  a[60:90]=120
>  a[60:90,100:103]=108
>  a[60:90,150:153]=132
>  if color:a=np.repeat(a[:,:,None],3,axis=2)
>  assert [d['x_start'] for d in m['detect_vertical_lines'](a)]==[100,150]
>  assert not m['detect_vertical_lines'](a[:60])
> PY
> $(cat /tmp/042py) /tmp/042test 2>/tmp/042log; tail -c 500 /tmp/042log; git diff --check; git diff --stat`
> - Ran `sed -i '3i import concurrent.futures\nm["process_pass"].__globals__["ProcessPoolExecutor"]=concurrent.futures.ThreadPoolExecutor' /tmp/042test
> $(cat /tmp/042py) /tmp/042test 2>/tmp/042log; tail -c 400 /tmp/042log`
> - Ran `sed -e '2,4cimport multiprocessing,importlib,sys\nmultiprocessing.set_start_method("fork")\nsys.path.insert(0,"bin")\nm=vars(importlib.import_module("042-find-broken-scans"))' /tmp/042test >/tmp/042fork
> $(cat /tmp/042py) /tmp/042fork >/tmp/042out 2>/tmp/042log; echo $?; head -c 100 /tmp/042out; tail -c 200 /tmp/042log`
>
> </details>
</details>

Modified `bin/042-find-broken-scans.py` to analyze only the trailing midgray scanner background, skipping white padding and page content.

**Verified on your scans:**

- `011.tiff` detects the artifact at X=2603–2606.
- The artifact persists across 18 odd-numbered pages, from 003 through 037.
- All 134 scans had a usable gray background strip.

**Performance:** approximately **95× faster** in a 12-page benchmark, averaging 14 ms per page instead of 1.34 seconds.

The script uses memory-mapped access for uncompressed TIFFs to avoid loading entire images. Other formats retain an OpenCV fallback.
