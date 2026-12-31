# Fix scan crop rotation

> modify the python script bin/055-merge-scans.py
>
> currently it fails on pages 232,237 in the input dir 040-scan-pages.20261219T135721Z+0100
>
> the output images in 055-merge-scans have a wrong cropping of the pages, so the whole page text appears rotated
>
> expected crop positions in the input images:
>
> page 232:
>
> top left corner: x=117 y=0
>
> top right corner: x=4128 y=0
>
> bottom left corner: x=106 y=5470
>
> bottom right corner: x=4100 y=5478
>
> page 237:
>
> top left corner: x=117 y=0
>
> top right corner: x=4146 y=0
>
> bottom left corner: x=153 y=5497
>
> bottom right corner: x=4156 y=5489
>
> debug output:
> ```
> $ 055-merge-scans.py --pages 232,237 --debug
> Page 237. Aligned 1 of 1 scans. Used one scan as the geometry reference. Straightened text by 1.30°. 41,226 flagged streak pixels remain after safe replacements.
>   Base scan 00 had 877 preview pixels flagged for ink damage.
>   Replaced 0 whole character regions. Stitched 0 with compatible donors. Kept 28 streak-crossed regions on the reference scan.
> Page 232. Aligned 1 of 1 scans. Used one scan as the geometry reference. Straightened text by 1.70°. 385,368 flagged streak pixels remain after safe replacements.
>   Base scan 00 had 3,806 preview pixels flagged for ink damage.
>   Replaced 0 whole character regions. Stitched 0 with compatible donors. Kept 137 streak-crossed regions on the reference scan.
> ```
>
> of the debug images, only the "unleveled.png" has the wrong page crop

<details><summary>7 previous messages</summary>

> I’ll trace how the script chooses crop corners and deskew angles, then check both pages against your coordinates.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `ls; git status --short; grep -nE '^def |unleveled' bin/055-merge-scans.py; python -c 'import cv2'`
> - Ran `sed -n '1,45p;145,284p;831,868p;879,910p;988,1020p' bin/055-merge-scans.py; ls -ld 040* 055*; ls tests|grep merge; which nix-shell; ls /nix/store/*env/bin/python3 |tail`
> - Ran `ls 040*/|grep -E '232|237|json'; find -L 055*/debug |grep 0232|head; ls -l config.toml; for f in /nix/store/*-python3-*-env/lib/python*/site-packages/cv2; do p=${f%/lib/*}/bin/python3; test -e "$f" && "$p" bin/055-merge-scans.py --help >/dev/null 2>&1 && echo "$p" && break; done`
> - Ran `ls 055*/debug/232; cat 055*/debug/232/*.json|head -80; head -c 700 040*/scan_config.json; grep -nE 'def detect_edge_points|def fit_line_ransac' src/epub_fxl_scanner/remove_page_borders.py; ls tests|head; grep -E 'page_.*mm|scan_top_edge' config.toml|head`
> - Ran `tail -24 055*/debug/237/registration.json; sed -n '775,810p' bin/055-merge-scans.py; /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 - <<'PY'
> import cv2,numpy as np
> cv2.imwrite('/tmp/prev.jpg',np.hstack([cv2.resize(cv2.imread(f'055-merge-scans/debug/{p}/merged-preview.png',0),(350,495)) for p in (232,237)]))
> PY`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat >/tmp/check055.py <<'PY'
> import runpy,cv2,numpy as np
> s=open('bin/055-merge-scans.py').read().split('def content_angle')[1].split('def write_image')[0]
> exec('def original'+s)
> exec('def local'+s.replace('return float(smoothed @ smoothed)','return float(smoothed @ smoothed)').replace('profile = np.bincount(np.rint(projection + w).astype(int))','bins = np.rint(projection + w).astype(int)\n        profile = np.bincount(bins + (xx + inner.shape[1] / 2).astype(int) * 3 // inner.shape[1] * (h + 2*w))'))
> for p in (232,237,231,236):
>  g=cv2.imread(f'055-merge-scans/debug/{p}/merged-preview.png',0)
>  if g is None:continue
>  for a in [0,2,-2]:
>   h,w=g.shape
>   im=cv2.warpAffine(g,cv2.getRotationMatrix2D((w/2,h/2),a,1),(w,h),borderValue=255)
>   print(p,a,original(im,None,p),local(im,None,p))
> PY
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 /tmp/check055.py; ls ../shawn*/config.toml; ls 055*/debug|wc -l`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 - <<'PY'
> exec(open('/tmp/check055.py').read().split('for p in')[0])
> for p in (232,237):
>  g=cv2.imread(f'055-merge-scans/debug/{p}/merged-preview.png',0)
>  h,w=g.shape
>  for a in [0,2,-2]:
>   im=cv2.warpAffine(g,cv2.getRotationMatrix2D((w/2,h/2),a,1),(w,h),borderValue=255)
>   ink=im[h//20:-h//20,w//20:-w//20]<160
>   x=np.where(ink.any(0))[0]; i=np.diff(x).argmax(); print(p,a,ink.shape,x[i:i+2])
> PY
> sed -n '1020,1050p' bin/055-merge-scans.py`
> - Ran `sed 's/(xx + inner.shape\[1\] \/ 2).astype(int) \* 3 \/\/ inner.shape\[1\]/(xx > np.mean(np.percentile(xx,[1,99])))/' /tmp/check055.py >/tmp/check2.py; /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 /tmp/check2.py`
>
> </details>
>
> The detected corners are within six pixels of your coordinates. The rotation comes from deskewing. On these index pages, the script scores both columns together and tilts the page to line up unrelated rows. I’ll adjust the scoring and test it on deliberately rotated copies too.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `python - <<'PY'
> p='bin/055-merge-scans.py'
> s=open(p).read().replace('    # Text rows form peaks', '''    # Index columns can have different baselines. Look for a gutter near
>     # the middle of the ink span so unrelated rows cannot reinforce a tilt.
>     left, right = np.percentile(xx, [1, 99])
>     radius = max(1, round((right - left) * .025))
>     centers = np.arange(round(left + .35 * (right - left)),
>                         round(left + .65 * (right - left)))
>     offsets = 0
>     if len(centers):
>         counts = np.searchsorted(np.sort(xx), [centers - radius, centers + radius])
>         density = counts[1] - counts[0]
>         gutter = centers[density.argmin()]
>         if density.min() < .005 * len(xx):
>             # Keep both row profiles in disjoint ranges of one histogram.
>             offsets = (xx > gutter) * (h + 2 * w)
>
>     # Text rows form peaks''').replace('projection + w).astype(int))','projection + w).astype(int) + offsets)')
> open(p,'w').write(s)
> PY
> sed '/^exec(.*local/c local=original' /tmp/check055.py >/tmp/testnew.py
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 /tmp/testnew.py
> script=$PWD/bin/055-merge-scans.py; cd ../shawn-baker*2021; /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 "$script" 040-scan-pages.20261219T135721Z+0100 --dst /tmp/merge055-fixed --pages 232,237 --debug`
> - Ran `git diff --stat; git diff --check; ls /tmp/merge055-fixed`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python3 - <<'PY'
> import cv2,numpy as np,json
> out=[]
> for p in (232,237):
>  d=f'/tmp/merge055-fixed/debug/{p}/'
>  print(json.load(open(d+'registration.json'))['sources'][0]['corners'])
>  out.append(cv2.resize(cv2.imread(d+'deskewed-unleveled.png',0),(320,452),interpolation=cv2.INTER_AREA))
> cv2.imwrite('/tmp/verified055.png',np.hstack(out))
> PY`
>
> </details>
>
> Viewed an image
</details>

Fixed `bin/055-merge-scans.py`. The crop detection was already accurate within six pixels. The deskew algorithm was incorrectly aligning text across independent columns.

The script now detects column gutters and scores each column separately.

Verified both pages using the original scans.

| Page | Previous rotation | Fixed rotation |
|---|---:|---:|
| 232 | −1.70° | 0.00° |
| 237 | +1.30° | 0.00° |

Both corrected images look straight. Test outputs are in `/tmp/merge055-fixed`. Your existing output files remain untouched.
