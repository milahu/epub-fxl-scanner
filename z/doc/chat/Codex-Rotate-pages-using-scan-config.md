# Rotate pages using scan config

> modify the python script bin/view-pages.py
>
> if a "scan_config.json" or "config.json" file exists in args.source_dir, then the script should read that scan config, and try to read the scan config value `scan_config.scan_top_edge`, and use that config value to rotate all pages to "read order" (so my human eyes can read the text on the pages)
>
> in the scan pipeline, the rotation is done by src/epub_fxl_scanner/rotate_crop.py, so the view-pages script should use the same logic to rotate the pages

<details><summary>4 previous messages</summary>

> I’ll check how the pipeline interprets `scan_top_edge` and where the viewer loads pages, then reuse the rotation logic and test the result.
>
> <details><summary>Ran 6 commands</summary>
>
> - Ran `git status --short; wc -l bin/view-pages.py; grep -nE 'import |source_dir|rotate|Image|def ' bin/view-pages.py; grep -nE 'scan_top_edge|rotate|^def ' src/epub_fxl_scanner/rotate_crop.py; rg 'scan_config.json' src | head -20`
> - Ran `sed -n '20,115p;990,1024p;1156,1222p' bin/view-pages.py; sed -n '76,106p;133,166p' src/epub_fxl_scanner/rotate_crop.py; rg -n 'scan_top_edge|rotate_odd' src | head -55; cat doc/todo-view-pages.py-rotate.txt; python -c 'import PySide6'`
> - Ran `sed -n '255,289p' src/epub_fxl_scanner/shared.py; rg -n 'json|def load_config' src/epub_fxl_scanner/shared.py | head -25; rg 'scan_config.json' bin | head; ls -d /nix/store/*pyside6* | head; head -3 bin/view-pages.py`
> - Ran `sed -n '136,179p' src/epub_fxl_scanner/shared.py; rg 'config.json|scan_config' bin/040* | head; python -V; ls -d /nix/store/*-python*-pyside6-*/lib/python*/site-packages | head; rg 'def get_page_num' -A6 src/epub_fxl_scanner/shared.py`
> - Ran `rg 'scan_config = ' -A16 bin/040*; ls -d /nix/store/*/lib/python3.14/site-packages/PySide6/QtGui*so | head; head -35 src/epub_fxl_scanner/shared.py`
> - Ran `ls -d /nix/store/*-pyside6-6.*/lib/python*/site-packages; head -30 src/epub_fxl_scanner/shared.py; rg 'saved_config|metadata =' bin/040*`
>
> </details>
>
> The scanner writes `scan_top_edge` directly into `config.json`. I’ll share the pipeline’s rotation table with the viewer and use each filename’s page number so filtered or reordered pages still rotate correctly.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `python - <<'PY'
> from pathlib import Path
> p=Path('src/epub_fxl_scanner/shared.py')
> s=p.read_text().replace('def load_config(','''# Clockwise degrees for odd and even pages, respectively.
> SCAN_ROTATIONS = {
>     "inside": (270, 90),
>     "outside": (90, 270),
>     "top": (0, 0),
>     "bottom": (180, 180),
> }
>
>
> def load_config(''').replace('in ("inside", "top", "bottom", "outside"),','in SCAN_ROTATIONS,')
> a=s.index('    if config.scan_top_edge == "inside":',s.index('# Scanner geometry:'))
> b=s.index('    # TODO verify:',a)
> s=s[:a]+'''    config.rotate_odd, config.rotate_even = SCAN_ROTATIONS[config.scan_top_edge]
>     config.do_rotate = config.scan_top_edge != "top"
>     if config.scan_top_edge in ("inside", "outside"):
>         config.scan_width_mm = config.page_height_mm
>         config.scan_height_mm = config.unbinded_page_width_mm
>     else:
>         config.scan_width_mm = config.unbinded_page_width_mm
>         config.scan_height_mm = config.page_height_mm
>
> '''+s[b:]
> p.write_text(s)
> p=Path('bin/view-pages.py')
> s=p.read_text().replace('import argparse','import argparse\nimport json').replace('    QPalette,','    QPalette,\n    QTransform,').replace('    load_config,','    SCAN_ROTATIONS,\n    load_config,')
> s=s.replace('class ImageLoadTask', '''def load_scan_rotations(source_dir):
>     for name in ("scan_config.json", "config.json"):
>         path = source_dir / name
>         try:
>             scan_config = json.loads(path.read_text(encoding="utf-8"))
>         except FileNotFoundError:
>             continue
>         except (OSError, ValueError) as error:
>             print(f"Warning: {path}: {error}", file=sys.stderr)
>             continue
>
>         if isinstance(scan_config, dict):
>             edge = scan_config.get("scan_top_edge")
>             if isinstance(edge, str) and edge in SCAN_ROTATIONS:
>                 return SCAN_ROTATIONS[edge]
>
>     return (0, 0)
>
>
> class ImageLoadTask''').replace('            image = image.copy()', '''            odd, even = self.cache.rotations
>             angle = odd if get_page_num(self.path) % 2 else even
>             if angle:
>                 image = image.transformed(QTransform().rotate(angle))
>             else:
>                 image = image.copy()''').replace('        max_images=60,','        rotations,\n        max_images=60,').replace('        self.paths = list(paths)','        self.paths = list(paths)\n        self.rotations = rotations').replace('            max_images=self.max_cache_images,','            rotations=load_scan_rotations(self.source_dir),\n            max_images=self.max_cache_images,')
> p.write_text(s)
> PY
> git diff --check; ls -d /nix/store/*shiboken6*/lib/python3.14/site-packages; ls config.toml; sed -n '179,205p' bin/view-pages.py`
> - Ran `PYTHONPATH=$(echo /nix/store/{k4zlr*-pyside6-6.12.0,1mw52*-shiboken6-6.12.0}/lib/python3.14/site-packages | tr ' ' ':') python - <<'PY'
> import runpy,tempfile,json
> from pathlib import Path
> v=runpy.run_path('bin/view-pages.py')
> Q=v['QImage']
> im=Q(3,2,Q.Format_RGB32)
> im.fill(0)
> im.setPixel(0,0,0xffffffff)
> class Cache:
>  def image_loaded_from_worker(self,i,img): self.img=img
> c=Cache()
> with tempfile.TemporaryDirectory() as d:
>  d=Path(d)
>  load=v['load_scan_rotations']
>  assert load(d)==(0,0)
>  (d/'config.json').write_text('{}')
>  assert load(d)==(0,0)
>  (d/'config.json').write_text('{"scan_top_edge":"bottom"}')
>  assert load(d)==(180,180)
>  for edge,coords in dict(inside=[(0,2),(1,0)],outside=[(1,0),(0,2)],top=[(0,0)]*2,bottom=[(2,1)]*2).items():
>   (d/'scan_config.json').write_text(json.dumps(dict(scan_top_edge=edge)))
>   c.rotations=load(d)
>   for n,(x,y) in enumerate(coords,1):
>    p=d/f'{n:03}.png'
>    assert im.save(str(p))
>    v['ImageLoadTask'](c,0,p).run()
>    assert c.img.valid(x,y) and c.img.pixel(x,y)==0xffffffff
> print('passed')
> PY`
> - Ran `PYTHONPATH=$(echo /nix/store/{40f4s*-pyside6-6.11.1,8hf7c*-shiboken6-6.11.1}/lib/python3.14/site-packages | tr ' ' ':') python - <<'PY'
> import runpy,tempfile,json
> from pathlib import Path
> v=runpy.run_path('bin/view-pages.py')
> Q=v['QImage']
> im=Q(3,2,Q.Format_RGB32)
> im.fill(0)
> im.setPixel(0,0,0xffffffff)
> class Cache:
>  def image_loaded_from_worker(self,i,img): self.img=img
> c=Cache()
> with tempfile.TemporaryDirectory() as d:
>  d=Path(d)
>  load=v['load_scan_rotations']
>  assert load(d)==(0,0)
>  (d/'config.json').write_text('{}')
>  assert load(d)==(0,0)
>  (d/'config.json').write_text('{"scan_top_edge":"bottom"}')
>  assert load(d)==(180,180)
>  for edge,coords in dict(inside=[(0,2),(1,0)],outside=[(1,0),(0,2)],top=[(0,0)]*2,bottom=[(2,1)]*2).items():
>   (d/'scan_config.json').write_text(json.dumps(dict(scan_top_edge=edge)))
>   c.rotations=load(d)
>   for n,(x,y) in enumerate(coords,1):
>    p=d/f'{n:03}.png'
>    assert im.save(str(p))
>    v['ImageLoadTask'](c,0,p).run()
>    assert c.img.valid(x,y) and c.img.pixel(x,y)==0xffffffff
> print('passed')
> PY`
>
> </details>
</details>

Updated `bin/view-pages.py` to automatically rotate pages into reading orientation using `scan_top_edge`.

- Checks `scan_config.json` first, then `config.json` in `args.source_dir`.
- Shares the pipeline’s rotation rules through `shared.py`.
- Uses the actual page number for odd/even rotation.
- Leaves pages unchanged when no usable configuration exists.

Verified all four orientations (`inside`, `outside`, `top`, `bottom`) on odd and even pages with PySide6. Original image files remain unchanged.
