# Update cover output freshness logic

> modify the python script bin/016-process-cover.py
>
> if output files exist, it should apply the same logic as other python scripts: if an output file exists, and it is newer than all corresponding input files, then keep that output file. if an output file exists, and it is older than one ore more corresponding input files, then update the output file
>
> here, the correspondence between input files and output files is trivial: currently we simply pick the first input file (and ignore all other candidate input files)

<details><summary>4 previous messages</summary>

> I’ll check how the neighboring scripts compare timestamps, then apply that logic to the first cover candidate and test when outputs are kept or updated.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `cat bin/016-process-cover.py; rg -n 'mtime|newer' bin/*.py | head -40; git status --short`
> - Ran `python3 -c 'import cv2,numpy'; ls -d *test*; rg 'write_outputs|016-process-cover' tests`
> - Ran `tail -95 tests/test_process_cover.py; ls -d .venv* /nix/store/*python*env* 2>/dev/null | head`
> - Ran `for p in /nix/store/*-python3*-env/lib/python*/site-packages/cv2; do echo "${p%%/lib/*}/bin/python"; done | head; head -25 src/epub_fxl_scanner/shared.py`
> - Ran `python3 - <<'PY'
> p='bin/016-process-cover.py'
> s=open(p).read().replace('def write_outputs(selected, config, dst, merge_dst, page_names):','''def write_outputs(selected, config, dst, merge_dst, page_names, force=False):
>     mtimes = {name: scan.path.stat().st_mtime_ns for name, scan in selected.items()}
>     mtimes["backspine"] = max(mtimes["back"], mtimes["spine"])
>
>     def needs_update(name, output):
>         return force or not output.is_file() or output.stat().st_mtime_ns < mtimes[name]
>
>     covers = {name for name in mtimes if needs_update(name, dst / f"{name}.tiff")}
>     pages = {name for name, filename in page_names.items()
>              if needs_update(name, merge_dst / filename)}
>     if not covers and not pages:
>         print("nothing to do")
>         return
> ''')
> a=s.index('        images = {}')
> b=s.index('                if page_temp.suffix',a)
> s=s[:a]+'''        outputs = []
>         staged = {}
>         for name in (*COVER_NAMES, *FLAP_NAMES, "backspine"):
>             if name not in covers and name not in pages:
>                 continue
>             target = dst / f"{name}.tiff"
>             source = target
>             image = None
>             if name in covers:
>                 if name == "backspine":
>                     back = read_image(staged.get("back", dst / "back.tiff"))
>                     spine = read_image(staged.get("spine", dst / "spine.tiff"))
>                     if spine.shape[0] != back.shape[0]:
>                         spine = cv2.resize(spine, (spine.shape[1], back.shape[0]),
>                                            interpolation=cv2.INTER_LINEAR)
>                     image = np.concatenate((back, spine), axis=1)
>                 else:
>                     scan = selected[name]
>                     print(f"{name}: using {scan.path}", flush=True)
>                     image = prepare_cover(scan, config, work / "calibrated.tiff")
>                 source = work / target.name
>                 if not cv2.imwrite(str(source), image, params):
>                     raise OSError(f"could not write {target}")
>                 staged[name] = source
>                 outputs.append((source, target))
>             if name in pages:
>                 page_temp = merge_work / page_names[name]
> '''+s[b:]
> s=s.replace('shutil.copyfile(temp, page_temp)','shutil.copyfile(source, page_temp)').replace('                elif not cv2.imwrite(str(page_temp), image, config.cv2_imwrite_params):\n                    raise OSError', '''                else:
>                     if image is None:
>                         image = read_image(source)
>                     if not cv2.imwrite(str(page_temp), image, config.cv2_imwrite_params):
>                         raise OSError''').replace('args.merge_dst, page_names)','args.merge_dst, page_names, args.force)')
> open(p,'w').write(s)
> PY
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python -m unittest discover -s tests -p test_process_cover.py; git diff --check`
>
> </details>
>
> The script now checks each TIFF and numbered page independently. The combined back-and-spine image depends on both selected scans. I’ll test that changing one scan leaves unrelated files untouched and that a missing page can be rebuilt from its existing TIFF.
>
> <details><summary>Ran a command</summary>
>
> - Ran `sed -i '1i import os' tests/test_process_cover.py
> sed -i '/from pathlib import Path/a from tempfile import TemporaryDirectory\nfrom types import SimpleNamespace\nfrom unittest.mock import patch' tests/test_process_cover.py
> cat >> tests/test_process_cover.py <<'PY'
>
>     def test_incremental_outputs(self):
>         write = cover["write_outputs"]
>         image = np.zeros((10, 8, 3), np.uint8)
>         with TemporaryDirectory() as directory, patch.dict(
>                 write.__globals__, prepare_cover=lambda *args: image):
>             root = Path(directory)
>             dst, merge = root / "covers", root / "pages"
>             selected = {}
>             for name in (*cover["COVER_NAMES"], "front-flap"):
>                 path = root / f"{name}.png"
>                 path.touch()
>                 os.utime(path, (10, 10))
>                 selected[name] = SimpleNamespace(path=path)
>             pages = {"front": "1.tiff", "backspine": "2.png"}
>             args = selected, SimpleNamespace(cv2_imwrite_params=[]), dst, merge, pages
>             write(*args)
>             outputs = set(dst.iterdir()) | set(merge.iterdir())
>             self.assertEqual(len(outputs), 7)
>             for path in outputs:
>                 os.utime(path, (10, 10))
>             os.utime(selected["spine"].path, (20, 20))
>             write(*args)
>             self.assertEqual({p for p in outputs if p.stat().st_mtime > 10},
>                              {dst / "spine.tiff", dst / "backspine.tiff", merge / "2.png"})
>             front_page = merge / "1.tiff"
>             front_page.unlink()
>             write(*args)
>             self.assertEqual(front_page.read_bytes(), (dst / "front.tiff").read_bytes())
>             self.assertEqual((dst / "front.tiff").stat().st_mtime, 10)
>             write(*args, force=True)
>             self.assertTrue(all(p.stat().st_mtime > 20 for p in outputs))
> PY
> /nix/store/1yiw3ldk43wkwkr5r0m78w8pmb7cpz8f-python3-3.13.12-env/bin/python -m unittest discover -s tests -p test_process_cover.py; git diff --check`
>
> </details>
</details>

Updated `bin/016-process-cover.py` to check each output independently.

- Keeps outputs newer than or equal to their selected inputs.
- Regenerates missing or outdated outputs.
- Checks both selected scans for combined back-and-spine outputs.
- Preserves `--force` behavior.

Added a regression test that passes. Two existing test cases were skipped because their local scans were unavailable.
