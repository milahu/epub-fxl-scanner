# Remove stains and annotations

> add a python script, similar to z/bin/0630-remove-blue-ink.py, to remove "colored" regions from the scanned images, so only "black text on white ground" remains in the scanned images
>
> example files in 055-merge-scans/
>
> example pages:
>
> page 10: lightblue annotations
>
> page 24: darkblue annotations
>
> all pages have a lightbrown stain (the scanned book is about 40 years old, and it was not stored properly, so the paper has started rotting and smelling bad...)
>
> i want to remove both:
>
> 1. the lightbrown stain covering the (originally) white background of all pages
> 2. the handwritten annotations in lightblue and darkblue
>
> i have scanned this book with `config.scan_mode = "24bit Color[Fast]"`, so i dont have to "abuse" aggressive color-leveling just to remove the lightbrown stain
>
> by default, the script should use `src = Path("055-merge-scans")`, and it should allow overriding the source directory path with the CLI argument `--src SOURCE_DIR`
>
> the default output dir is the "stem" of the script filename, with the CLI argument `--dst DESTINATION_DIR` to override

<details><summary>20 previous messages</summary>

> I’ll inspect the existing script and sample pages, then test the cleanup on both shades of blue and check how well it preserves the printed text.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `ls; ls 055-merge-scans | head; wc -l z/bin/0630*; head -100 z/bin/0630-remove-blue-ink.py; ls z/bin |grep ^06; python -c 'import cv2,numpy,PIL'`
> - Ran `ls -ld z; git status --short; which convert; identify 055*/0{10,24}.tiff; python -c 'import numpy,PIL'; which nix-shell; ls /nix/store |grep -E 'opencv|python3.*env$'|tail; tail -145 z/bin/0630*`
> - Ran `ls -d /nix/store/*-python3-*-env/lib/python*/site-packages/cv2 |head; magick 055*/0{10,24}.tiff -resize 390 +append /tmp/pages.jpg; grep scan_format config.toml`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran a command</summary>
>
> - Ran `echo /nix/store/634afn1*-env/bin/python >/tmp/scanpy; $(cat /tmp/scanpy) - <<'PY'
> import cv2,numpy as n
> for p,box in [('010',n.s_[2150:2500,500:2800]),('024',n.s_[1850:2150,2820:2930])]:
>  a=cv2.imread('055-merge-scans/'+p+'.tiff')[:,:,::-1].astype('int16')
>  for x in [a[400:1500,600:2200],a[box],a[:300]]:
>   print([n.median(x[(x[:,:,0]//25==i)],axis=0).astype(int).tolist() for i in range(11) if (x[:,:,0]//25==i).any()])
> PY`
>
> </details>
>
> Page 10’s light blue is closer to turquoise, so a filter that looks only for strong blue would miss it. I’ll use both green and blue relative to red, and check the spots where the pen crosses printed letters.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `mkdir -p /tmp/inktest/src; ln -sf "$PWD"/055*/0{10,24}.tiff /tmp/inktest/src/; $(cat /tmp/scanpy) -c 'from PIL import Image; import tqdm'; identify -format '%x %y %U' 055*/010.tiff; ls z/bin/05*|tail`
> - Ran `cat > z/bin/056-remove-color.py <<'PY'
> #!/usr/bin/env python3
> """Whiten aged paper and remove colored ink from black-and-white book scans."""
>
> import argparse
> from pathlib import Path
> from tempfile import NamedTemporaryFile
>
> import numpy as np
> from PIL import Image
> from tqdm import tqdm
>
>
> def remove_color(rgb):
>     # Work in signed values so channel differences cannot wrap around.
>     red, green, blue = np.moveaxis(rgb.astype(np.int16), -1, 0)
>     brightest = np.maximum(np.maximum(red, green), blue)
>
>     # Cyan and blue pens absorb red. Estimate the missing brightness from
>     # their channel differences. As a stroke crosses black print the color
>     # difference shrinks, so the underlying letters stay dark.
>     cool = np.maximum(2 * (green - red), 2 * (blue - red))
>
>     # Even printed letters have a warm cast on these scans. Allow for that
>     # tint before compensating for brown stains and other saturated colors.
>     spread = brightest - np.minimum(np.minimum(red, green), blue)
>     warm = 2 * (spread - 12 - brightest // 16)
>     gray = brightest + np.maximum(0, np.maximum(cool, warm))
>     return np.minimum(gray, 255).astype(np.uint8)
>
>
> def process_page(source, destination):
>     with Image.open(source) as image:
>         dpi = image.info.get("dpi")
>         result = Image.new("L", image.size)
>         # Limit temporary array sizes on high-resolution scans.
>         for top in range(0, image.height, 512):
>             box = (0, top, image.width, min(top + 512, image.height))
>             rgb = np.asarray(image.crop(box).convert("RGB"))
>             result.paste(Image.fromarray(remove_color(rgb)), box)
>
>     options = {"dpi": dpi} if dpi else {}
>     if destination.suffix.lower() in (".tif", ".tiff"):
>         options["compression"] = "tiff_deflate"
>     # A partial page must never look like a completed scan on the next run.
>     with NamedTemporaryFile(dir=destination.parent, suffix=destination.suffix,
>                             delete=False) as temp:
>         path = Path(temp.name)
>     try:
>         result.save(path, **options)
>         path.replace(destination)
>     finally:
>         path.unlink(missing_ok=True)
>
>
> def main():
>     parser = argparse.ArgumentParser(description=__doc__)
>     parser.add_argument("--src", type=Path, default=Path("055-merge-scans"),
>                         metavar="SOURCE_DIR")
>     parser.add_argument("--dst", type=Path, default=Path(Path(__file__).stem),
>                         metavar="DESTINATION_DIR")
>     args = parser.parse_args()
>     if not args.src.is_dir():
>         parser.error(f"Missing source directory {args.src}")
>     if args.src.resolve() == args.dst.resolve():
>         parser.error("Choose a destination different from the source directory")
>
>     pages = sorted(p for p in args.src.iterdir()
>                    if p.suffix.lower() in (".tif", ".tiff", ".png") and p.is_file())
>     if not pages:
>         parser.error(f"No TIFF or PNG scans in {args.src}")
>     args.dst.mkdir(parents=True, exist_ok=True)
>     for page in tqdm(pages, unit="page"):
>         output = args.dst / page.name
>         if output.exists() and output.stat().st_mtime_ns >= page.stat().st_mtime_ns:
>             continue
>         process_page(page, output)
>
>
> if __name__ == "__main__":
>     main()
> PY
> chmod +x z/bin/056-remove-color.py
> $(cat /tmp/scanpy) z/bin/056-remove-color.py --src /tmp/inktest/src --dst /tmp/inktest/out
> magick /tmp/inktest/out/010.tiff -crop 2300x400+500+2150 -resize 800 /tmp/a.png
> magick /tmp/inktest/out/024.tiff -crop 2500x1200+450+1050 -resize 800 /tmp/b.png`
>
> </details>
>
> Viewed 2 images
>
> <details><summary>Ran a command</summary>
>
> - Ran `sed -i '/import numpy/i import cv2' z/bin/056-remove-color.py
> sed -i '/    return np.minimum(gray/c\    # Faint edges of blue strokes blend into the yellow paper and can\n    # look neutral. Whiten light pixels near a strongly colored core.\n    core = (cool > 48).astype(np.uint8)\n    near_pen = cv2.dilate(core, np.ones((13, 13), np.uint8))\n    gray += near_pen * np.maximum(0, gray - 145)\n    gray[gray >= 243] = 255\n    return gray.astype(np.uint8)' z/bin/056-remove-color.py
> sed -i 's/box = (0, top, image.width, min(top + 512, image.height))/start = max(0, top - 6)\n            box = (0, start, image.width, min(top + 512 + 6, image.height))/;s/result.paste(Image.fromarray(remove_color(rgb)), box)/gray = remove_color(rgb)[top - start:top - start + 512]\n            result.paste(Image.fromarray(gray), (0, top))/' z/bin/056-remove-color.py
> $(cat /tmp/scanpy) z/bin/056-remove-color.py --src /tmp/inktest/src --dst /tmp/inktest/out2
> magick /tmp/inktest/out2/024.tiff -crop 2500x1200+450+1050 -resize 800 /tmp/b.png
> magick /tmp/inktest/out2/010.tiff -crop 2300x400+500+2150 -resize 800 /tmp/a.png`
>
> </details>
>
> Viewed 2 images
>
> The first pass left faint outlines around page 24’s dark blue underlines. I’ve added a cleanup step for light pixels near the ink and will check the remaining traces and page margins.
>
> <details><summary>Ran a command</summary>
>
> - Ran `sed -i 's/cool > 48/cool > 32/;s/(13, 13)/(21, 21)/;s/gray - 145/gray - 115/;s/top - 6/top - 10/;s/512 + 6/512 + 10/' z/bin/056-remove-color.py
> script="$PWD/z/bin/056-remove-color.py"; cd /tmp/inktest; ln -s src 055-merge-scans; $(cat /tmp/scanpy) "$script"; magick 056*/024.tiff -crop 2500x1200+450+1050 -resize 800 /tmp/b.png; magick 056*/*.tiff -resize 270 +append /tmp/c.png; identify -format '%x %y %U' 056*/010.tiff`
>
> </details>
>
> Viewed 2 images
>
> no, dont remove just blue, remove all colors except black and white
>
> I’ll make the ink detection independent of hue and test it with red, green, yellow, and purple marks alongside the scanned examples.
>
> <details><summary>Ran a command</summary>
>
> - Ran `python - <<'PY'
> p='z/bin/056-remove-color.py'
> s=open(p).read()
> s=s[:s.index('    # Cyan')]+'''    # Measure distance from neutral gray using all channels equally.
>     # Allow a small color cast on the edges of printed letters. Stronger
>     # saturation gets a larger correction, even for dark colored inks.
>     spread = brightest - np.minimum(np.minimum(red, green), blue)
>     excess = np.maximum(0, spread - 12 - brightest // 16)
>     gray = brightest + 3 * excess
>
>     # Stroke edges can look neutral where ink mixes with aged paper.
>     # Extend the correction to nearby light pixels, protecting dark print.
>     core = (excess > 22).astype(np.uint8)
>     kernel = np.ones((2 * RADIUS + 1,) * 2, np.uint8)
>     near_ink = cv2.dilate(core, kernel)
>     gray += near_ink * np.maximum(0, gray - 115)
> '''+s[s.index('    gray[gray'):]
> s=s.replace('def remove_color','RADIUS = 10\n\n\ndef remove_color').replace('top - 10','top - RADIUS').replace('512 + 10','512 + RADIUS')
> open(p,'w').write(s)
> PY
> $(cat /tmp/scanpy) z/bin/056-remove-color.py --src /tmp/inktest/src --dst /tmp/inktest/out3
> magick /tmp/inktest/out3/024.tiff -crop 2500x1200+450+1050 -resize 800 /tmp/b.png
> magick /tmp/inktest/out3/010.tiff -crop 2300x400+500+2150 -resize 800 /tmp/a.png`
>
> </details>
>
> Viewed 2 images
>
> <details><summary>Ran a command</summary>
>
> - Ran `sed -i '/    gray = brightest + 3/i\    # Also measure against the warm paper tint seen through faint ink.\n    # Scale the correction down toward black to avoid tinting shadows.\n    channels = (red, green + brightest // 20, blue + brightest // 10)\n    corrected = np.maximum.reduce(channels) - np.minimum.reduce(channels)\n    excess = np.maximum(excess, corrected - 14)' z/bin/056-remove-color.py
> sed -i 's/excess > 22/excess > 17/;s/gray - 115/gray - 95/;s/gray = brightest + 3 \* excess/gray = brightest + 3 * excess\n    gray[excess > 32] = 255/' z/bin/056-remove-color.py
> $(cat /tmp/scanpy) z/bin/056-remove-color.py --src /tmp/inktest/src --dst /tmp/inktest/out4
> magick /tmp/inktest/out4/024.tiff -crop 2500x1200+450+1050 -resize 800 /tmp/b.png
> $(cat /tmp/scanpy) - <<'PY'
> import runpy,numpy as np
> f=runpy.run_path('z/bin/056-remove-color.py')['remove_color']
> x=np.array([[[100,0,0],[0,100,0],[200,200,0],[100,0,100],[0,0,100],[0,100,100],[0,0,0],[255,255,255]]],np.uint8)
> assert f(x).tolist()==[[255]*6+[0,255]]
> PY`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran a command</summary>
>
> - Ran `magick /tmp/inktest/out4/010.tiff -crop 2300x400+500+2150 -resize 800 /tmp/a.png`
>
> </details>
>
> Viewed an image
</details>

Added [`z/bin/056-remove-color.py`](z/bin/056-remove-color.py).

It detects colored regions regardless of hue, whitens aged paper, and preserves black print with grayscale antialiasing.

```bash
z/bin/056-remove-color.py
```

Or with custom directories:

```bash
z/bin/056-remove-color.py --src SOURCE_DIR --dst DESTINATION_DIR
```

Defaults are `055-merge-scans` and `056-remove-color`.

Tested on pages 10 and 24, plus synthetic marks of six different colors. The brown discoloration and blue annotations are largely removed. Very faint traces remain on page 24. Original scans are untouched.

> good, but the results are "darkgray text on white ground", but the results should be "black text on white ground", so i guess we additionally have to apply some color-leveling. in GIMP, i get usable results with low_threshold=100/255 (to get black text) and high_threshold=225/255 (to remove lightgray speckles from the white background). these thresholds should have "sane default" values, but it should be possible to override these default values with CLI arguments, also supporting fractional values like "100/255" or float values like "0.2"

<details><summary>5 previous messages</summary>

> I’ll add a levels adjustment after color removal, use your GIMP values as defaults, and verify that fractions and decimals produce the same output.
>
> <details><summary>Explored 2 files, a list, ran a command</summary>
>
> <details><summary>Explored 2 files, a list</summary>
>
> - Read `./z/bin/056-remove-color.py`
> - Listed files in `056-remove-color`
> - Read `/tmp/scanpy`
>
> </details>
>
> - Ran `grep -A38 '^def remove_done_files' z/src/epub_fxl_scanner/shared.py; $(cat /tmp/scanpy) z/bin/056-remove-color.py --help`
>
> </details>
>
> oh, also we can convert the images to grayscale mode to save some disk space
>
> The script already saves 8-bit grayscale images. I’ll keep that format and make sure changing either threshold regenerates existing pages.
>
> <details><summary>Ran a command</summary>
>
> - Ran `python - <<'PY'
> p='z/bin/056-remove-color.py'
> s=open(p).read().replace('from pathlib import Path','from fractions import Fraction\nfrom pathlib import Path')
> s=s.replace('    gray[gray >= 243] = 255\n    return gray.astype(np.uint8)','    return np.minimum(gray, 255).astype(np.uint8)')
> s=s.replace('def process_page(source, destination):','''def threshold(value):
>     try:
>         level = float(Fraction(value))
>     except (ValueError, ZeroDivisionError, OverflowError):
>         raise argparse.ArgumentTypeError("expected a fraction or decimal such as 100/255 or 0.2")
>     if not 0 <= level <= 1:
>         raise argparse.ArgumentTypeError("threshold must be between 0 and 1")
>     return level
>
>
> def process_page(source, destination, levels):''').replace('Image.fromarray(gray)', 'Image.fromarray(levels[gray])')
> s=s.replace('    args = parser.parse_args()', '''    parser.add_argument("--low-threshold", type=threshold, default="100/255",
>                         help="black point as a fraction or decimal (default: %(default)s)")
>     parser.add_argument("--high-threshold", type=threshold, default="225/255",
>                         help="white point as a fraction or decimal (default: %(default)s)")
>     args = parser.parse_args()
>     if args.low_threshold >= args.high_threshold:
>         parser.error("--low-threshold must be less than --high-threshold")
>
>     # Stretch intermediate tones linearly, preserving antialiased letter edges.
>     levels = np.interp(np.arange(256) / 255,
>                        [args.low_threshold, args.high_threshold], [0, 255])
>     levels = np.rint(levels).astype(np.uint8)''')
> s=s.replace('    pages = remove_done_files(pages, args.dst)','''    args.dst.mkdir(parents=True, exist_ok=True)
>     # Invalidate old pages when the mapping changes, including on interrupted runs.
>     marker = args.dst / ".remove-color-levels"
>     if not marker.exists() or marker.read_bytes() != levels.tobytes():
>         marker.write_bytes(levels.tobytes())
>     changed = marker.stat().st_mtime_ns
>     pending = set(remove_done_files(pages, args.dst))
>     pages = [p for p in pages if p in pending or (args.dst / p.name).stat().st_mtime_ns < changed]''').replace('    args.dst.mkdir(parents=True, exist_ok=True)\n    tqdm_kwargs','    tqdm_kwargs')
> s=s[:s.index('        if output.exists()')]+'        process_page(page, output, levels)'+s[s.index('\n\n\nif __name__'):]
> open(p,'w').write(s)
> PY
> $(cat /tmp/scanpy) - <<'PY'
> import runpy,sys
> from PIL import Image
> from pathlib import Path
> import numpy as np
> p='z/bin/056-remove-color.py'
> m=runpy.run_path(p)
> d=Path('/tmp/inktest/levels')
> for options in ['', '--low-threshold 0.2 --high-threshold 225/255','--low-threshold 1/5 --high-threshold 225/255']:
>  sys.argv=[p,'--src','/tmp/inktest/src','--dst',str(d)]+options.split()
>  m['main']()
>  for f in d.glob('*.tiff'):
>   im=Image.open(f)
>   assert im.mode=='L'
>   a=np.asarray(im)
>   print(f.name,(a==0).sum(),(a==255).sum())
> PY`
>
> </details>
</details>

Updated `z/bin/056-remove-color.py` with linear color leveling after color removal.

| CLI argument | Default | Effect |
|---|---|---|
| `--low-threshold` | `100/255` | Darken text to pure black |
| `--high-threshold` | `225/255` | Whiten background speckles |

Both accept fractions and decimals.

```bash
z/bin/056-remove-color.py --low-threshold 0.2 --high-threshold 225/255
```

Output remains **8-bit grayscale** with lossless TIFF compression. Changing thresholds automatically invalidates previously processed pages.

Verified on pages 10 and 24.

> the marker file `marker = args.dst / ".remove-color-levels"` is too obscure. the script should write the leveling-config to a JSON file (before writing image files), and then use that config and file times to keep or replace existing output files

<details><summary>2 previous messages</summary>

> I’ll replace the binary marker with a readable JSON file and test how the script handles unchanged settings, changed thresholds, and interrupted runs.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `tail -88 z/bin/056-remove-color.py; grep -A18 '^def latest_dst_exists' z/src/epub_fxl_scanner/shared.py`
> - Ran `python - <<'PY'
> p='z/bin/056-remove-color.py'
> s=open(p).read().replace('import argparse','import argparse\nimport json')
> a=s.index('    # Invalidate old pages')
> b=s.index('    if not pages:',a)
> s=s[:a]+'''    # Write before processing so an interrupted run can resume using the
>     # config timestamp. Keep that timestamp when the settings are unchanged.
>     config_path = args.dst / "leveling-config.json"
>     config = {
>         "low_threshold": args.low_threshold,
>         "high_threshold": args.high_threshold,
>     }
>     try:
>         previous = json.loads(config_path.read_text(encoding="utf-8"))
>     except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
>         previous = None
>     if previous != config:
>         config_path.write_text(json.dumps(config, indent=2) + "\\n", encoding="utf-8")
>
>     changed = config_path.stat().st_mtime_ns
>     pending = set(remove_done_files(pages, args.dst))
>     pages = [
>         p for p in pages
>         if p in pending or (args.dst / p.name).stat().st_mtime_ns < changed
>     ]
> '''+s[b:]
> open(p,'w').write(s)
> PY
> $(cat /tmp/scanpy) - <<'PY'
> import os,sys,runpy,json,time,tempfile
> from pathlib import Path
> from PIL import Image
> p='z/bin/056-remove-color.py'
> main=runpy.run_path(p)['main']
> with tempfile.TemporaryDirectory() as t:
>  s=Path(t);d=s/'dst';c=d/'leveling-config.json'
>  for n in ['a.png','b.png']: Image.new('RGB',(16,16),'gray').save(s/n)
>  def run(low):
>   sys.argv=[p,'--src',str(s),'--dst',str(d),'--low-threshold',low]
>   time.sleep(.02);main()
>   assert json.loads(c.read_text())['high_threshold']==225/255
>   return [f.stat().st_mtime_ns for f in (c,d/'a.png',d/'b.png')]
>  a=run('1/5');assert a[0]<=min(a[1:]);assert run('0.2')==a
>  b=run('0.3');assert min(b)>max(a)
>  os.utime(d/'b.png',ns=(a[2],a[2]))
>  x=run('0.3');assert x[:2]==b[:2] and x[2]>b[2]
>  time.sleep(.02);(s/'a.png').touch()
>  y=run('0.3');assert y[1]>x[1] and y[2]==x[2] and y[0]==x[0]
>  print(c.read_text())
> PY
> git diff --check -- z/bin/056-remove-color.py`
>
> </details>
</details>

Replaced `.remove-color-levels` with `leveling-config.json` in the destination directory.

```json
{
  "low_threshold": 0.39215686274509803,
  "high_threshold": 0.8823529411764706
}
```

The script now:

- Writes the JSON file before processing images.
- Preserves its modification time when settings are unchanged.
- Regenerates images older than their source or the JSON file.
- Resumes interrupted runs without reprocessing completed pages.

Verified all four behaviors, including equivalent fractional and decimal arguments.

> ok, now make the script run faster by using all CPU cores in parallel, like in other scripts, for example `z/bin/055-merge-scans.py`
>
> note: we should use:
>
> - `cv2.setNumThreads(1)`
> - `num_workers = psutil.cpu_count(logical=False) or 1`

<details><summary>2 previous messages</summary>

> I’ll check how `055-merge-scans.py` manages workers, then parallelize page processing and compare the results with the serial script.
>
> <details><summary>Ran 3 commands</summary>
>
> - Ran `head -32 z/bin/056-remove-color.py; tail -50 z/bin/056-remove-color.py; grep -nE 'Executor|num_workers|setNumThreads|as_completed|submit|initializer' z/bin/055-merge-scans.py; $(cat /tmp/scanpy) -c 'import psutil;print(psutil.cpu_count(logical=False))'; ls /tmp/inktest/src`
> - Ran `sed -n '1044,1068p;1126,1166p' z/bin/055-merge-scans.py; $(cat /tmp/scanpy) z/bin/056-remove-color.py --src /tmp/inktest/src --dst /tmp/inktest/serial`
> - Ran `ls /tmp/inktest/serial; python - <<'PY'
> p='z/bin/056-remove-color.py'
> s=open(p).read().replace('from fractions import Fraction','from concurrent.futures import ProcessPoolExecutor, as_completed\nfrom fractions import Fraction').replace('from pathlib import Path','from multiprocessing import get_context\nfrom pathlib import Path').replace('import numpy as np','import numpy as np\nimport psutil')
> s=s.replace('from epub_fxl_scanner.shared import (\n    remove_done_files,\n)\n\n','').replace('def main():','''def init_worker():
>     # Parallelize across pages, with one OpenCV thread per worker.
>     cv2.setNumThreads(1)
>
>
> def main():
>     from epub_fxl_scanner.shared import remove_done_files
> ''')
> a=s.index('    tqdm_kwargs =')
> b=s.index('\n\nif __name__',a)
> s=s[:a]+'''    num_workers = psutil.cpu_count(logical=False) or 1
>     for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
>                      "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
>         os.environ[variable] = "1"
>
>     with (
>         ProcessPoolExecutor(
>             max_workers=num_workers,
>             mp_context=get_context("spawn"),
>             initializer=init_worker,
>         ) as executor,
>         tqdm(total=len(pages), unit="page", ncols=80) as progress,
>     ):
>         futures = {
>             executor.submit(process_page, page, args.dst / page.name, levels): page
>             for page in pages
>         }
>         try:
>             for future in as_completed(futures):
>                 future.result()
>                 progress.update(1)
>         except BaseException:
>             executor.shutdown(cancel_futures=True)
>             raise
> ''' +s[b:]
> s=s.replace('futures = {\n','futures = [\n').replace('page.name, levels): page','page.name, levels)').replace('        }\n        try:', '        ]\n        try:')
> open(p,'w').write(s)
> PY
> $(cat /tmp/scanpy) z/bin/056-remove-color.py --src /tmp/inktest/src --dst /tmp/inktest/parallel && diff -qr /tmp/inktest/{serial,parallel}; git diff --check -- z/bin/056-remove-color.py`
>
> </details>
</details>

Updated `z/bin/056-remove-color.py` to process pages in parallel using `ProcessPoolExecutor`, following `055-merge-scans.py`.

- Uses `num_workers = psutil.cpu_count(logical=False) or 1`.
- Calls `cv2.setNumThreads(1)` in each worker.
- Limits NumPy and BLAS threading to prevent CPU oversubscription.
- Preserves progress reporting and existing cache behavior.

Verified that pages 10 and 24 produce byte-identical output to the serial implementation.

> ok. also, by default, the color-levels should be symmetrical like `low = 0.2; high = 0.8` so `low + high == 1`, so when the user specifies only the lower threshold, then the upper threshold should be set to `high = 1 - low` (and vice versa).
>
> rationale: symmetrical thresholds are necessary to preserve contours. for example, when the low threshold is too high and the high threshold is too low, then black text can appear more "bold" than the original text (which is not desired, we want to reproduce the original text as "lossless" as possible)

<details><summary>2 previous messages</summary>

> I’ll set the defaults to 0.2 and 0.8, derive either missing threshold from the other, and keep explicit pairs available. I’ll also check that equivalent inputs reuse the cached pages.
>
> <details><summary>Explored a file, ran a command</summary>
>
> <details><summary>Explored a file</summary>
>
> - Read `./z/bin/056-remove-color.py`
>
> </details>
>
> - Ran `python - <<'PY'
> p='z/bin/056-remove-color.py'
> s=open(p).read().replace('level = float(Fraction(value))','level = Fraction(value)')
> a=s.index('    parser.add_argument("--low-threshold"')
> b=s.index('    if args.low_threshold >=',a)
> s=s[:a]+'''    parser.add_argument("--low-threshold", type=threshold,
>                         help="black point as a fraction or decimal (default: 0.2 or 1 minus the white point)")
>     parser.add_argument("--high-threshold", type=threshold,
>                         help="white point as a fraction or decimal (default: 0.8 or 1 minus the black point)")
>     args = parser.parse_args()
>
>     # Mirror a single threshold around midgray. Compute the complement exactly
>     # so equivalent CLI inputs produce identical cached settings.
>     if args.low_threshold is None and args.high_threshold is None:
>         args.low_threshold = Fraction(1, 5)
>     if args.low_threshold is None:
>         args.low_threshold = 1 - args.high_threshold
>     if args.high_threshold is None:
>         args.high_threshold = 1 - args.low_threshold
>     args.low_threshold = float(args.low_threshold)
>     args.high_threshold = float(args.high_threshold)
> '''+s[b:]
> open(p,'w').write(s)
> PY
> $(cat /tmp/scanpy) - <<'PY'
> import sys,runpy,tempfile,json
> from pathlib import Path
> from unittest.mock import patch
> m=runpy.run_path('z/bin/056-remove-color.py')['main']
> with tempfile.TemporaryDirectory() as t, patch('concurrent.futures.ProcessPoolExecutor.submit') as sub:
>  s=Path(t);d=s/'dst'; (s/'a.png').touch()
>  import concurrent.futures
>  f=concurrent.futures.Future();f.set_result(None);sub.return_value=f
>  for cli,low,high in [('',.2,.8),('--high-threshold 4/5',.2,.8),('--low-threshold 0.3',.3,.7),('--high-threshold 0.7',.3,.7),('--low-threshold 1/5 --high-threshold 0.9',.2,.9)]:
>   sys.argv=['test','--src',t,'--dst',str(d)]+cli.split()
>   m()
>   assert json.loads((d/'leveling-config.json').read_text())==dict(low_threshold=low,high_threshold=high)
>   (d/'a.png').touch()
>  assert sub.call_count==3
> PY
> git diff --check -- z/bin/056-remove-color.py`
>
> </details>
</details>

Updated `z/bin/056-remove-color.py` with symmetrical thresholds by default.

| CLI arguments | Low | High |
|---|---:|---:|
| None | 0.2 | 0.8 |
| `--low-threshold 0.3` | 0.3 | 0.7 |
| `--high-threshold 0.9` | 0.1 | 0.9 |
| `--low-threshold 0.2 --high-threshold 0.9` | 0.2 | 0.9 |

Symmetrical leveling preserves the midgray point, reducing unintended changes to apparent stroke thickness.

Explicitly specifying both thresholds still allows asymmetric leveling. Fraction support and JSON cache handling are preserved and tested.
