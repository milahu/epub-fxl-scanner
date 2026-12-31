# Fix spine cover cropping

> fix the python script bin/016-process-cover.py
>
> in some cases, the script fails to crop the "spine" cover.
>
> when i scan a "spine" cover, then i put some heavy tin cans next to the book, so the tin cans hold the book in this position.
>
> so these tin cans are visible in the "spine" scans as gray circles next to the spine cover.
>
> ideally, the book should look for a rectangular shape, with a similar size as defined in config.toml, for example:
> ```ini
> book_width_mm = 143
> book_height_mm = 214
> book_depth_mm = 31.0
> ```
>
> so the 016 script can use config.book_height_mm and config.book_depth_mm, with the (currently hard-coded) `scan_resolution = 600` in `bin/010-scan-cover.py` to estimate the expected pixel size of the spine rectangle, so the script can detect the spine edges more reliably
>
> i have collected some example inputs and outputs in the directory "fixme.016-process-cover.crop-spine"
> ```
> $ ls fixme.016-process-cover.crop-spine/*
> fixme.016-process-cover.crop-spine/bad.distorted-crop:
> martin-lichtmesz-mit-linken-leben-2019.input.1797026226-spine.tiff
> martin-lichtmesz-mit-linken-leben-2019.input.1797026280-spine.tiff
> martin-lichtmesz-mit-linken-leben-2019.output.spine.tiff
>
> fixme.016-process-cover.crop-spine/bad.wrong-crop:
> gfg-demokratie-versus-parteienherrschaft-2020.input.1796849768-spine.tiff
> gfg-demokratie-versus-parteienherrschaft-2020.input.1796849823-spine.tiff
> gfg-demokratie-versus-parteienherrschaft-2020.output.spine.tiff
> michael-bungay-stanier-the-coaching-habit-german-2018.input.1797017954-spine.tiff
> michael-bungay-stanier-the-coaching-habit-german-2018.input.1797018028-spine.tiff
> michael-bungay-stanier-the-coaching-habit-german-2018.output.spine.tiff
> saul-alinsky-anleitung-zum-maechtigsein-1999.input.1796848741-spine.tiff
> saul-alinsky-anleitung-zum-maechtigsein-1999.input.1796848841-spine.tiff
> saul-alinsky-anleitung-zum-maechtigsein-1999.output.spine.tiff
>
> fixme.016-process-cover.crop-spine/good:
> gfg-angst-und-luege-2023.input.1796849258-spine.tiff
> gfg-angst-und-luege-2023.input.1796849318-spine.tiff
> gfg-angst-und-luege-2023.input.1796849367-spine.tiff
> gfg-angst-und-luege-2023.output.spine.tiff
> john-holt-wie-kleine-kinder-schlau-werden-doppelband-2008.input.1797025170-spine.tiff
> john-holt-wie-kleine-kinder-schlau-werden-doppelband-2008.input.1797025226-spine.tiff
> john-holt-wie-kleine-kinder-schlau-werden-doppelband-2008.output.spine.tiff
> lauren-tanner-365-small-habits-for-a-better-life-2026.input.1796214556-spine.tiff
> lauren-tanner-365-small-habits-for-a-better-life-2026.input.1796214617-spine.tiff
> lauren-tanner-365-small-habits-for-a-better-life-2026.output.spine.tiff
> malcolm-gladwell-blink-die-macht-des-unbewussten-denkens.input.1796851800-spine.tiff
> malcolm-gladwell-blink-die-macht-des-unbewussten-denkens.input.1796851879-spine.tiff
> malcolm-gladwell-blink-die-macht-des-unbewussten-denkens.input.1797025524-spine.tiff
> malcolm-gladwell-blink-die-macht-des-unbewussten-denkens.input.1797025577-spine.tiff
> malcolm-gladwell-blink-die-macht-des-unbewussten-denkens.output.spine.tiff
> michael-grandt-europa-vor-dem-crash-2011-05.input.1796853691-spine.tiff
> michael-grandt-europa-vor-dem-crash-2011-05.input.1796853756-spine.tiff
> michael-grandt-europa-vor-dem-crash-2011-05.output.spine.tiff
> ```
>
> for now, i want  to fix only the "bad.wrong-crop" cases

<details><summary>10 previous messages</summary>

> I’ll trace how the script selects a spine crop, then test a dimension-aware fix against the wrong-crop scans and the known-good examples.
>
> <details><summary>Explored a file, a search, 2 lists, ran 6 commands</summary>
>
> - Ran `git status --short; rg --files --hidden -g AGENTS.md -g '*process-cover*' -g '*scan-cover*' -g '*config*' -g '*requirements*'; ls -la fixme.016-process-cover.crop-spine`
>
> <details><summary>Explored a file, a search, 2 lists</summary>
>
> - Read `./bin/016-process-cover.py`
> - Searched for `scan_resolution|book_(height|depth)_mm` in `010-scan-cover.py`
> - Listed files
> - Listed files in `bad.wrong-crop`
>
> </details>
>
> - Ran `python -c 'import cv2,numpy; print(cv2.__version__)'; rg -n 'book_(height|depth)_mm' config.toml src; ls ..; ls .agents; du -h fixme.016-process-cover.crop-spine/* | tail`
>
> - Ran `ls -d /tmp/*cv* /nix/store/*opencv* /nix/store/*python3*-env /usr/bin/python*; for d in fixme.016-process-cover.crop-spine/{bad.wrong-crop,good}/*.output.spine.tiff; do b=${d##*/}; rg '^(book_(height|depth)_mm|page_height_mm|pages_block_depth_mm)' "../${b%.output.spine.tiff}/config.toml"; done; ls /tmp | head -80; find .. -maxdepth 2 -name AGENTS.md`
>
> - Ran `for p in /nix/store/*-python3*-env; do for c in "$p"/lib/python*/site-packages/cv2; do if test -d "$c"; then "$p/bin/python" -c 'import cv2,numpy; print(cv2.__version__)' 2>/dev/null && { echo "$p/bin/python"; break 2; }; fi; done; done; head -45 src/epub_fxl_scanner/shared.py; ls -l /tmp/cover-real*`
>
> - Ran `cat > /tmp/spine-probe.py <<'PY'
> import runpy, os, sys
> from pathlib import Path
> import cv2,numpy as np
> root=Path.cwd()
> m=runpy.run_path(str(root/'bin/016-process-cover.py'))
> cv2.setNumThreads(2)
> for p in sorted(root.glob('fixme.016-process-cover.crop-spine/*/*.input.*')):
>  if 'distorted' in str(p): continue
>  book=p.name.split('.input.')[0]
>  os.chdir(root.parent/book)
>  cfg=m['load_config']()
>  os.chdir(root)
>  img=m['read_image'](p)
>  s=min(1.,1600/max(img.shape[:2]))
>  pre=cv2.resize(img,None,fx=s,fy=s,interpolation=cv2.INTER_AREA)
>  np.save('/tmp/spine-'+p.name.split('.input.')[1]+'.npy',pre)
>  exp=np.array([cfg.book_depth_mm,cfg.book_height_mm])*600/25.4*s
>  result=m['detect_cover'](pre)
>  print(p.name,tuple(exp.round()), None if result is None else result[0].round().astype(int).tolist(), flush=True)
>  small=cv2.resize(pre,None,fx=.25,fy=.25)
>  if result: cv2.polylines(small,[(result[0]*.25).astype(np.int32)],True,(0,0,255),1)
>  cv2.imwrite('/tmp/spine-'+p.name.split('.input.')[1]+'.jpg',small)
> PY
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python /tmp/spine-probe.py`
>
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python - <<'PY'
> import cv2,glob,numpy as np
> imgs=[cv2.imread(p) for p in sorted(glob.glob('/tmp/spine-*.jpg')) if any(i in p for i in ['9768','9823','7954','8028','8741','8841'])]
> c=np.zeros((800,1200,3),np.uint8)
> for i,a in enumerate(imgs):
>  y=i//3*400;x=i%3*400;c[y:y+a.shape[0],x:x+a.shape[1]]=a
> cv2.imwrite('/tmp/spine-contact.jpg',c)
> PY`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `cat > /tmp/spine-contours.py <<'PY'
> import runpy,glob,cv2,numpy as np
> m=runpy.run_path('bin/016-process-cover.py')
> for p in sorted(glob.glob('/tmp/spine-*.npy')):
>  im=np.load(p)
>  smooth=cv2.medianBlur(im,5)
>  print(p,flush=True)
>  for f in [cv2.cvtColor(smooth,cv2.COLOR_BGR2LAB)[:,:,1:], smooth]:
>   border=np.concatenate((f[0],f[-1],f[:,0],f[:,-1]))
>   d=np.max(abs(f-np.median(border,axis=0)),axis=2)
>   found=set()
>   for t in (3,5,7,9,12,14,23,36,55,80):
>    for kernel in [1,3,5,9]:
>     mask=cv2.morphologyEx((d>t).astype('uint8'),cv2.MORPH_CLOSE,np.ones((kernel,kernel),np.uint8))
>     mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
>     contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
>     for c in contours:
>      x,y,w,h=cv2.boundingRect(c)
>      if h<700 or w>240: continue
>      fitted=m['fit_cover_quad'](c)
>      if fitted:
>       found.add((x//5*5,y//5*5,w//5*5,h//5*5))
>   print(sorted(found)[:20],flush=True)
> PY
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python /tmp/spine-contours.py`
> - Ran `sed -e "s@glob.glob('/tmp/spine-\*.npy')@glob.glob('/tmp/spine-*8841*.npy')@" -e 's/\[1,3,5,9\]/[1,3,5,9]/' -e "s/np.ones((5,5),np.uint8)/np.ones((433,1),np.uint8)/" -e 's/found.add((x\/\/5\*5,y\/\/5\*5,w\/\/5\*5,h\/\/5\*5))/found.add((t,kernel,x,y,w,h))/' /tmp/spine-contours.py > /tmp/spine-vertical.py
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python /tmp/spine-vertical.py`
> - Ran `head -65 bin/010-scan-cover.py; sed -n '220,255p' src/epub_fxl_scanner/shared.py; rg -n 'def load_config' src/epub_fxl_scanner/shared.py; ls 010-scan-cover | head`
>
> </details>
>
> The detector picked a can in four of the six wrong-crop inputs and found no crop in one. I’ll use the expected spine size to reject those candidates, then try masks that preserve the long spine when a can touches it.
>
> <details><summary>Edited a file, ran 6 commands</summary>
>
> - Wrote `./bin/016-process-cover.py` (+51 -19)
> - Wrote `./bin/016-process-cover.py` (+24 -11)
> - Ran `sed -e 's/result=m\[.detect_cover.\](pre)/result=m["detect_cover"](pre)\n if result is None or not m["matches_spine_size"](result[0],exp):\n  result=m["detect_cover"](pre,exp)/' -e "s@'/tmp/spine-'@'/tmp/spine-fixed-'@g" /tmp/spine-probe.py > /tmp/spine-fixed.py
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python /tmp/spine-fixed.py`
> - Ran `for b in gfg-demokratie-versus-parteienherrschaft-2020 michael-bungay-stanier-the-coaching-habit-german-2018 saul-alinsky-anleitung-zum-maechtigsein-1999; do ls "../$b/010-scan-cover" | head -15; rg 'calibration_file|^do_level' "../$b/config.toml"; done; git diff --check; cat bin/012-fix-colors.py | head -65`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python -c 'import skimage; print(skimage.__version__)'; ls -l ../saul-alinsky-anleitung-zum-maechtigsein-1999/data; df -h /tmp; git diff --stat`
> - Ran `cat > /tmp/spine-cli-check.py <<'PY'
> import os, subprocess, sys, tempfile
> from pathlib import Path
> import cv2
> root = Path.cwd()
> with tempfile.TemporaryDirectory(prefix='spine-cli-') as work:
>     for output in sorted(root.glob('fixme.016-process-cover.crop-spine/bad.wrong-crop/*.output.spine.tiff')):
>         book = output.name.removesuffix('.output.spine.tiff')
>         book_dir = root.parent / book
>         dst = Path(work) / book
>         inputs = dst / 'inputs'
>         inputs.mkdir(parents=True)
>         for part in ('front', 'back'):
>             scan = max((book_dir / '010-scan-cover').glob(f'*-{part}.tiff'))
>             (inputs / scan.name).symlink_to(scan)
>         for scan in sorted(output.parent.glob(f'{book}.input.*')):
>             name = scan.name.split('.input.')[1]
>             (inputs / name).symlink_to(scan)
>         cmd = [sys.executable, str(root/'bin/016-process-cover.py'), str(inputs),
>                '--dst', str(dst/'cover'), '--merge-dst', str(dst/'merge')]
>         if book.startswith('saul'):
>             # Check an unlabeled scan selected explicitly by timestamp.
>             original = sorted(inputs.glob('*-spine.tiff'))[-1]
>             renamed = original.with_name(original.name.replace('-spine', ''))
>             original.rename(renamed)
>             cmd += ['--spine', renamed.stem]
>         subprocess.run(cmd, cwd=book_dir, check=True,
>                        env={**os.environ, 'OPENBLAS_NUM_THREADS': '2', 'OPENCV_FOR_THREADS_NUM': '2'})
>         h,w = cv2.imread(str(dst/'cover/spine.tiff')).shape[:2]
>         print(book, w, h, flush=True)
>         assert 240 < w < 400 and 4200 < h < 5500
> PY
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python /tmp/spine-cli-check.py`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python - <<'PY'
> import runpy,glob,cv2,numpy as np,os
> from pathlib import Path
> root=Path.cwd()
> m=runpy.run_path('bin/016-process-cover.py')
> cv2.setNumThreads(2)
> count=0
> for p in sorted(root.glob('fixme.016-process-cover.crop-spine/good/*.input.*')):
>  os.chdir(root.parent/p.name.split('.input.')[0])
>  cfg=m['load_config']()
>  os.chdir(root)
>  img=m['read_image'](p)
>  scale=min(1.,1600/max(img.shape[:2]))
>  expected=np.array([cfg.book_depth_mm,cfg.book_height_mm])*600/25.4*scale
>  baseline=m['inspect_scan'](p)
>  updated=m['inspect_scan'](p,(cfg.book_depth_mm,cfg.book_height_mm))
>  assert baseline.size==updated.size and np.array_equal(baseline.matrix,updated.matrix), p
>  count+=1
> print(f'{count} known-good inputs have identical crop matrices and sizes')
> PY
> git diff --check`
> - Ran `/nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python - <<'PY'
> import cv2,glob,numpy as np
> imgs=[cv2.imread(p) for p in sorted(glob.glob('/tmp/spine-fixed-*.jpg')) if any(i in p for i in ['9768','9823','7954','8028','8741','8841'])]
> c=np.zeros((800,870,3),np.uint8)
> for i,a in enumerate(imgs):
>  y=i//3*400;x=i%3*290;c[y:y+a.shape[0],x:x+a.shape[1]]=a
> cv2.imwrite('/tmp/spine-fixed-contact.jpg',c)
> PY`
>
> </details>
>
> Viewed an image
>
> I checked the crop outlines on all six wrong-crop scans. Each now follows the book spine and excludes the cans. I’m verifying that the full script writes the corrected TIFFs and comparing the crop geometry on the known-good scans.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `git diff --check; /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python - <<'PY'
> from pathlib import Path
> import cv2,numpy as np,runpy,os
> root=Path.cwd()
> m=runpy.run_path('bin/016-process-cover.py')
> cv2.setNumThreads(2)
> same=0
> for path in sorted(root.glob('fixme.016-process-cover.crop-spine/good/*.input.*')):
>  book,stamp=path.name.split('.input.')
>  os.chdir(root.parent/book)
>  cfg=m['load_config']()
>  os.chdir(root)
>  img=m['read_image'](path)
>  scale=min(1.,1600/max(img.shape[:2]))
>  pre=np.load('/tmp/spine-'+stamp+'.npy')
>  exp=np.array([cfg.book_depth_mm,cfg.book_height_mm])*600/25.4*scale
>  baseline=m['detect_cover'](pre)
>  if m['matches_spine_size'](baseline[0],exp):
>   same+=1
>  else:
>   updated=m['detect_cover'](pre,exp)
>   assert updated is not None
>   print(stamp, round(np.ptp(baseline[0][:,1])), '->', round(np.ptp(updated[0][:,1])), 'expected', round(exp[1]), flush=True)
> print('Unchanged:',same)
> PY`
> - Ran `git diff --check; git status --short -- bin/016-process-cover.py; rg -n 'matches_spine_size|expected_spine|spine_size =|COVER_SCAN_DPI' bin/016-process-cover.py; ps -eo pid,etime,comm | rg 'python' | tail -12`
>
> </details>
>
> The full script has written corrected TIFFs for the first two books. In `good`, 11 scans retained their original crop, and two alternate scans now capture the full spine where the old detector cropped it short. The final TIFF run also checks an unlabeled scan selected with `--spine`.
</details>

Fixed [bin/016-process-cover.py](./bin/016-process-cover.py). For scans labeled `spine` or selected with `--spine`, the script uses `book_height_mm`, `book_depth_mm`, and 600 DPI to estimate the crop size. If the first crop falls outside that range, it retries with image filters that help separate the spine from nearby cans.

Verified that all six inputs in `bad.wrong-crop` crop to the spine and that the full script writes corrected TIFFs for all three books. Of the 13 inputs in `good`, 11 kept their original crops and two alternate scans now capture the full spine. The `bad.distorted-crop` cases were outside this pass.

To regenerate existing TIFFs, use fresh `--dst` and `--merge-dst` directories. The script skips outputs it considers up to date.
