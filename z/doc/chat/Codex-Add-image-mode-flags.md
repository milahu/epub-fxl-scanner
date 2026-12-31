# Add image mode flags

> modify the python script bin/080-img2pdf.py
>
> add the CLI flags "--light-mode" and "--high-contrast"
>
> "light mode" means: if a page image is "dark", then invert its colors and shift its hue by 180 degrees, like the CSS style `filter: invert() hue-rotate(180deg)`
>
> "high contrast" means: try to convert darkgray to black and lightgray to white
>
> in debug mode (args.debug == True), it should write these modified images to the image source directory, inserting the filename markers ".light-mode" and/or ".high-contrast" before the file extension. the input file selector should ignore these debug output files

<details><summary>4 previous messages</summary>

> I’ll check how the script selects images and builds the PDF, then add the flags and test that debug files stay out of subsequent runs.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `cat bin/080-img2pdf.py; git status --short; ls`
> - Ran `python3 -V; python3 bin/080-img2pdf.py --help; rg '080-img2pdf|draw_scan' tests; ls -a | grep env; rg 'light.mode|high.contrast' bin | head`
> - Ran `ls -d /nix/store/*/lib/python3.14/site-packages/{PIL,reportlab} | head; head -50 src/epub_fxl_scanner/shared.py; ls tests | head`
> - Ran `head -45 src/epub_fxl_scanner/shared.py; ls tests | head; ls /nix/store | grep -Ei 'python3.14-.*(pillow|reportlab|env$)' | head -20`
> - Ran `python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('Image, ImageOps','Image, ImageOps, ImageStat')
> s=s.replace('def draw_scan(pdf, path):','''def scan_paths(directory, image_format):
>     for path in directory.glob(f"*.{image_format}"):
>         if not path.stem.endswith((".light-mode", ".high-contrast")) and path.is_file():
>             yield path
>
>
> def draw_scan(pdf, path, *, light_mode=False, high_contrast=False, debug=False):''')
> s=s.replace('        page_width, page_height = A4','''        markers = ""
>         if light_mode and ImageStat.Stat(image.convert("L")).mean[0] < 128:
>             if image.mode == "L":
>                 image = ImageOps.invert(image)
>             else:
>                 # CSS invert() hue-rotate(180deg) adds 255 - 2 * luma to each channel.
>                 image = image.convert("RGB").convert("RGB", (
>                      0.574, -1.430, -0.144, 255,
>                     -0.426, -0.430, -0.144, 255,
>                     -0.426, -1.430,  0.856, 255,
>                 ))
>             markers += ".light-mode"
>         if high_contrast:
>             if image.mode == "CMYK":
>                 image = image.convert("RGB")
>             # Stretch the middle half of the tonal range to black and white.
>             image = image.point(lambda value: 2 * value - 128)
>             markers += ".high-contrast"
>         if debug and markers:
>             image.save(path.with_name(f"{path.stem}{markers}{path.suffix}"))
>
>         page_width, page_height = A4''')
> s=s.replace('any(path.is_file() for path in candidate.glob(f"*.{image_format}"))','any(scan_paths(candidate, image_format))').replace('sorted(image_directory.glob(f"*.{image_format}"))','sorted(scan_paths(image_directory, image_format))')
> s=s.replace('def write_pdf(output, src=None, image_format=None):','''def write_pdf(output, src=None, image_format=None, *, light_mode=False, high_contrast=False, debug=False):''').replace('draw_scan(pdf, scans[page])','''draw_scan(pdf, scans[page], light_mode=light_mode,
>                               high_contrast=high_contrast, debug=debug)''').replace('could not read','could not process')
> s=s.replace('    args = parser.parse_args()', '''    parser.add_argument("--light-mode", action="store_true", help="Invert dark pages and rotate hue by 180 degrees.")
>     parser.add_argument("--high-contrast", action="store_true", help="Deepen dark grays and brighten light grays.")
>     parser.add_argument("--debug", action="store_true", help="Save processed images next to the source scans.")
>     args = parser.parse_args()''').replace('write_pdf(output, args.src, args.image_format)','''write_pdf(output, args.src, args.image_format, light_mode=args.light_mode,
>                   high_contrast=args.high_contrast, debug=args.debug)''')
> open(p,'w').write(s)
> PY
> export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 bin/080-img2pdf.py --help; git diff --check`
>
> </details>
>
> The flags are in place. I used average brightness below 128 on a 0–255 scale to identify dark pages. I’ll test both filters on synthetic scans and check that reruns ignore the debug copies.
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import runpy,tempfile,sys
> from pathlib import Path
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> I=m['Image']
> m['write_pdf'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=3)
> with tempfile.TemporaryDirectory() as d:
>  p=Path(d)
>  for i,c in enumerate([50,210,(80,40,40)],1):
>   I.new('L' if i<3 else 'RGB',(10,10),c).save(p/f'{i}.png')
>  for i,(l,h,b) in enumerate([(1,0,1),(0,1,1),(1,1,1),(1,1,0),(0,0,0)]):
>   before=set(p.glob('*.png'))
>   m['write_pdf'](p/f'{i}.pdf',p,'png',light_mode=l,high_contrast=h,debug=b)
>   if not b: assert before==set(p.glob('*.png'))
>   assert len(list(m['scan_paths'](p,'png')))==3
>  for name,c in [('1.light-mode',205),('3.light-mode',(238,198,198)),('1.high-contrast',0),('2.high-contrast',255),('1.light-mode.high-contrast',255)]:
>   assert I.open(p/(name+'.png')).getpixel((0,0))==c,name
>  assert not (p/'2.light-mode.png').exists()
> PY`
>
> </details>
</details>

Updated `bin/080-img2pdf.py` with three CLI flags.

- `--light-mode` applies the equivalent of CSS `invert() hue-rotate(180deg)` to pages with average brightness below 128.
- `--high-contrast` maps gray values ≤64 to black and ≥192 to white, stretching intermediate values.
- `--debug` saves processed images alongside their originals, using markers such as `001.light-mode.high-contrast.png`.

Debug images are excluded from input selection. Original images remain unchanged.

```bash
bin/080-img2pdf.py --light-mode --high-contrast --debug
```

Verified PDF generation, pixel transformations, and debug-file exclusion using synthetic grayscale and color scans.

> oh, while we are at it, also add an optional CLI parameter "--output PATH" to override the default output path "080-img2pdf.pdf"

<details><summary>2 previous messages</summary>

> I’ll add `--output PATH` and verify that both the default and custom paths keep the existing overwrite protection.
>
> <details><summary>Ran a command</summary>
>
> - Ran `sed -i '/    output = Path("080-img2pdf.pdf")/d; /    args = parser.parse_args()/i\    parser.add_argument("--output", type=Path, metavar="PATH", default=Path("080-img2pdf.pdf"),\n                        help="Write the PDF to PATH (default: %(default)s).")
> s/write_pdf(output, args.src/write_pdf(args.output, args.src/' bin/080-img2pdf.py
> export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import os,sys,runpy,tempfile
> from pathlib import Path
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=1)
> with tempfile.TemporaryDirectory() as d:
>  os.chdir(d)
>  Path('out').mkdir()
>  m['Image'].new('L',(10,10)).save('1.png')
>  for flags,path in [([], '080-img2pdf.pdf'),(['--output','out/custom.pdf'],'out/custom.pdf')]:
>   sys.argv=['080-img2pdf.py','--src','.','--image-format','png',*flags]
>   m['main']()
>   assert Path(path).read_bytes().startswith(b'%PDF')
>   try: m['main']()
>   except SystemExit as e: assert e.code==1
>   else: raise AssertionError
> PY
> git diff --check`
>
> </details>
</details>

Added `--output PATH` to `bin/080-img2pdf.py`.

```bash
bin/080-img2pdf.py --light-mode --high-contrast --output book.pdf
```

The default remains `080-img2pdf.pdf`. Verified both paths and existing overwrite protection.

> nitpick: the script should print a summary of inverted pages, with compact page ranges like `1,5,10-12` (somewhere we already have a function to compress page ranges to strings like that)
>
> for simplicity, the write_pdf function should just accept the args object from the main function
>
> the script should also have a "--force" CLI flag, to replace an existing output file. currently this always throws `FileExistsError(f"output exists: {output}")` and the user has to manually remove the existing output file
>
> ok, now the bigger issue: the "high contrast" mode is currently not aggresive enough. for example, the white-on-red text in 055-merge-scans/002.tiff is turned into black-on-pink text in 055-merge-scans/002.light-mode.high-contrast.tiff, but that should be black-on-white text
>
> also, with "light mode", it should be possible to preserve some dark pages, by passing a "page spec" like "1,5,10-12"

<details><summary>4 previous messages</summary>

> I’ll look for the existing page-range helpers and inspect the red scan’s pixel values before adjusting contrast. I’ll also check how nearby scripts name page exclusions and handle `--force`.
>
> <details><summary>Explored a file, 6 searches, ran 3 commands</summary>
>
> - Ran `cat bin/080-img2pdf.py; rg 'def .*page.*(range|spec)|def .*range.*str|def .*compress.*' src bin | head -50; ls -lh 055-merge-scans/002*; rg -- '--(exclude|skip)-pages' bin | head`
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> rg -n 'range|make_filter_page|compress_paths' src/epub_fxl_scanner/shared.py | tail -45; rg 'def .*range|def .*pages.*str' bin src | head -40; python3 - <<'PY'
> from PIL import Image,ImageStat
> import glob
> for p in glob.glob('055-merge-scans/002*.tiff'):
>  i=Image.open(p); print(p,i.size,i.mode); i.thumbnail((300,400)); print(ImageStat.Stat(i).mean, sorted(i.getcolors(200000),reverse=True)[:6])
> PY`
>
> <details><summary>Explored a file, 6 searches</summary>
>
> - Searched for `def .*compact|def .*format.*(num|page)|def .*group.*num|def .*join.*num|def .*summar` in `src`
> - Searched for `make_filter_page` in `bin`
> - Read `./src/epub_fxl_scanner/shared.py`
> - Searched for `ranges.append|page_ranges|compact_pages|pages_to_|format_pages|groupby\(enumerate`
> - Searched for `def .*?(spec|interval|consecutive|compact|compress|ranges|page_list|page_numbers)` in `bin`
> - Searched for `def consecutive_page_runs|def compress_filenames` in `042-find-broken-scans.py`
> - Searched for `consecutive_page_runs` in `042-find-broken-scans.py`
>
> </details>
>
> - Ran `python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('    get_page_num,','    get_page_num,\n    make_filter_page,')
> s=s.replace('def scan_paths', '''def format_page_ranges(pages):
>     """Format ascending page numbers as a compact page specification."""
>     ranges = []
>     for page in pages:
>         if ranges and page == ranges[-1][1] + 1:
>             ranges[-1] = (ranges[-1][0], page)
>         else:
>             ranges.append((page, page))
>     return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in ranges) or "none"
>
>
> def scan_paths''')
> s=s.replace('if light_mode and ImageStat.Stat(image.convert("L")).mean[0] < 128:', 'inverted = light_mode and ImageStat.Stat(image.convert("L")).mean[0] < 128\n        if inverted:').replace('Stretch the middle half of the tonal range to black and white.', 'Clip channels outside 112–144, retaining a short ramp for smooth text edges.').replace('2 * value - 128','8 * (value - 112)').replace('        )\n\n\ndef image_source','        )\n        return inverted\n\n\ndef image_source')
> a=s.index('def write_pdf(')
> b=s.index('        raise FileExistsError',a)
> s=s[:a]+'''def write_pdf(args):
>     output = args.output
>     if not args.force and output.exists():
> '''+s[b:]
> s=s.replace('= image_source(config, src, image_format)', '= image_source(config, args.src, args.image_format)').replace('    with TemporaryDirectory','    inverted_pages = []\n    with TemporaryDirectory')
> a=s.index('                    draw_scan(')
> b=s.index('                except OSError',a)
> s=s[:a]+'''                    if draw_scan(
>                         pdf, scans[page],
>                         light_mode=args.light_mode and not args.light_mode_exclude(page),
>                         high_contrast=args.high_contrast,
>                         debug=args.debug,
>                     ):
>                         inverted_pages.append(page)
> '''+s[b:]
> a=s.index('        # Publish')
> b=s.index('        print(f"done',a)
> s=s[:a]+'''        if args.force:
>             temp_pdf.replace(output)
>         else:
>             # Avoid overwriting a file created while rendering.
>             output.hardlink_to(temp_pdf)
>         if args.light_mode:
>             print(f"inverted pages: {format_page_ranges(inverted_pages)}")
> '''+s[b:]
> s=s.replace('    parser.add_argument("--high-contrast"', '''    parser.add_argument("--light-mode-exclude", type=make_filter_page, default="none", metavar="PAGES",
>                         help="Skip inversion for these pages, e.g. 1,5,10-12.")
>     parser.add_argument("--force", action="store_true", help="Replace an existing output PDF.")
>     parser.add_argument("--high-contrast"''')
> a=s.index('        write_pdf(args.output')
> b=s.index('    except (OSError',a)
> s=s[:a]+'        write_pdf(args)\n'+s[b:]
> open(p,'w').write(s)
> PY
> git diff --check; git diff --stat`
>
> </details>
>
> The red background in `002.tiff` was ending up around RGB `(255, 216, 216)`. I’ve narrowed the contrast transition and will check the result on a temporary copy of that scan. I also found the shared page-spec parser. The existing run helper groups every other page, so I added a formatter for consecutive pages.
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import os,sys,runpy,tempfile,io,contextlib
> from pathlib import Path
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=1)
> I=m['Image']
> with tempfile.TemporaryDirectory() as d:
>  p=Path(d)
>  (p/'002.tiff').symlink_to(Path('055-merge-scans/002.tiff').resolve())
>  os.chdir(p)
>  sys.argv=['080-img2pdf.py','--src','.','--image-format','tiff','--light-mode','--high-contrast','--debug']
>  m['main']()
>  im=I.open('002.light-mode.high-contrast.tiff')
>  colors=dict((c,n) for n,c in im.getcolors(2000000))
>  print([(c,colors[c]/(im.width*im.height)) for c in [(255,255,255),(0,0,0)]])
>  assert colors[255,255,255] > im.width*im.height*.85
>  try: m['main']()
>  except SystemExit as e: assert e.code==1
>  else: raise AssertionError
>  for j in range(1,13): I.new('L',(10,10),40).save(f'{j}.png')
>  sys.argv[4]='png'
>  sys.argv+=['--force','--light-mode-exclude','2-4,6-9']
>  out=io.StringIO()
>  with contextlib.redirect_stdout(out): m['main']()
>  print(out.getvalue())
>  assert 'inverted pages: 1,5,10-12' in out.getvalue()
>  assert I.open('2.high-contrast.png').getpixel((0,0))==0
>  assert I.open('1.light-mode.high-contrast.png').getpixel((0,0))==255
>  assert Path('080-img2pdf.pdf').read_bytes().startswith(b'%PDF')
> PY`
>
> </details>
</details>

Updated `bin/080-img2pdf.py` with all requested changes.

- `--light-mode-exclude 1,5,10-12` preserves selected pages from inversion using the existing page-spec parser.
- `--force` replaces an existing PDF after successful rendering.
- `--high-contrast` now uses a much stronger contrast curve, clipping channel values below 112 to black and above 144 to white.
- `write_pdf(args)` accepts the complete argument namespace.
- Light mode prints a compact summary such as `inverted pages: 1,5,10-12`.

```bash
bin/080-img2pdf.py --light-mode --light-mode-exclude 1,5,10-12 \
  --high-contrast --debug --force
```

**Verified with `055-merge-scans/002.tiff`** — the previously pink background becomes white, with 94.4% of all pixels pure white. Also verified page exclusions, range formatting, and overwrite protection.

> also add the CLI argument "--resolution DPI" with a default value of 300.
> why? the current default resolution seems too low, because at zoom 100% in my web browser, the PDF is suspiciously small...

<details><summary>4 previous messages</summary>

> I’ll check how the script maps image pixels to PDF page size and what `--resolution 300` would change for your scans.
>
> <details><summary>Ran a command</summary>
>
> - Ran `cat bin/080-img2pdf.py; rg -n 'resolution|dpi|page_size' config.toml | head -20; ls -lh 080*.pdf; which pdfinfo pdfimages`
>
> </details>
>
> The script fits every scan onto A4 and keeps all the pixels. I’ll use DPI to set the physical page size instead. At 300 DPI, `002.tiff` will be about 34 × 48 cm, so it should appear larger at 100% zoom. Lower DPI makes the same scan appear larger.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('from reportlab.lib.pagesizes import A4','from reportlab.lib.units import inch')
> s=s.replace('def draw_scan(pdf, path, *, light_mode', '''def page_size(size, resolution):
>     return tuple(pixels * inch / resolution for pixels in size)
>
>
> def draw_scan(pdf, path, *, resolution, light_mode''')
> a=s.index('        page_width,')
> b=s.index('        return inverted',a)
> s=s[:a]+'''        width, height = page_size(image.size, resolution)
>         pdf.setPageSize((width, height))
>         pdf.drawImage(ImageReader(image), 0, 0, width, height)
> '''+s[b:]
> s=s.replace('        pdf = Canvas(str(temp_pdf), pagesize=A4, pageCompression=1)', '''        # Leading blanks use the first scan's size. Later blanks inherit the previous size.
>         with Image.open(scans[min(scans)]) as first:
>             size = first.size
>             if first.getexif().get(274) in (5, 6, 7, 8):
>                 size = size[::-1]
>         pdf = Canvas(str(temp_pdf), pagesize=page_size(size, args.resolution), pageCompression=1)''')
> s=s.replace('                        pdf, scans[page],','                        pdf, scans[page],\n                        resolution=args.resolution,')
> s=s.replace('Build an A4 PDF','Build a PDF').replace('    parser.add_argument("--light-mode",','''    parser.add_argument("--resolution", type=int, default=300, metavar="DPI",
>                         help="Set page size from scan pixels per inch (default: %(default)s). Lower DPI makes larger pages.")
>     parser.add_argument("--light-mode",''').replace('    args = parser.parse_args()','    args = parser.parse_args()\n    if args.resolution <= 0:\n        parser.error("--resolution must be positive")')
> open(p,'w').write(s)
> PY
> git diff --check`
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import os,sys,runpy,tempfile,subprocess,re
> from pathlib import Path
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=4)
> with tempfile.TemporaryDirectory() as d:
>  Path(d,'002.tiff').symlink_to(Path('055-merge-scans/002.tiff').resolve())
>  os.chdir(d)
>  m['Image'].new('L',(900,600)).save('004.tiff')
>  for dpi in [300,600,0]:
>   sys.argv=['080-img2pdf.py','--src','.','--image-format','tiff','--force']+([] if dpi==300 else ['--resolution',str(dpi)])
>   try: m['main']()
>   except SystemExit as e:
>    assert dpi==0 and e.code==2
>    continue
>   info=subprocess.check_output(['pdfinfo','-f','1','-l','4','080-img2pdf.pdf'],text=True)
>   sizes=re.findall(r'size:\s+([\d.]+) x ([\d.]+) pts',info)
>   print(sizes)
>   assert len(sizes)==4 and sizes[0]==sizes[1]==sizes[2]
>   assert abs(float(sizes[1][0])-4016*72/dpi)<.01 and float(sizes[3][0])==900*72/dpi
>   rows=subprocess.check_output(['pdfimages','-list','080-img2pdf.pdf'],text=True).splitlines()[2:]
>   print(rows)
>   assert all(row.split()[12:14]==[str(dpi)]*2 for row in rows)
> PY`
>
> </details>
</details>

Added `--resolution DPI`, defaulting to **300 DPI**.

```bash
bin/080-img2pdf.py --resolution 300 --force
```

Previously, every image was scaled to fit A4. Now PDF page dimensions are calculated from the original pixel dimensions and the specified DPI, without resampling.

For `002.tiff` (4016 × 5669 pixels):

| Resolution | PDF page size |
|---|---|
| Previous A4 | 21 × 29.7 cm |
| 300 DPI | 34 × 48 cm |
| 600 DPI | 17 × 24 cm |

**Lower DPI produces larger pages at 100% zoom.** Image detail remains unchanged.

Verified both resolutions using `pdfinfo` and `pdfimages`.

> > The script fits every scan onto A4 and keeps all the pixels. I’ll use DPI to set the physical page size instead. At 300 DPI, `002.tiff` will be about 34 × 48 cm
>
> no, that is also wrong. the script should use config.page_width_mm and config.page_height_mm for all content pages (page 1 to config.num_pages), and config.book_height_mm for the cover pages
>
> but if it does not make a difference for image quality ("no resampling") then probably we should set the default resoluion to 96 DPI (but still we should keep the CLI option "--resolution DPI")
>
> Response annotation
>
> > The script fits every scan onto A4 and keeps all the pixels. I’ll use DPI to set the physical page size instead.

<details><summary>4 previous messages</summary>

> I’ll check how the project numbers covers and defines their dimensions, then update the PDF sizing and verify it against the book config.
>
> <details><summary>Explored 3 searches</summary>
>
> - Searched for `page_width_mm|page_height_mm|book_height_mm|cover_.*page|num_pages` in `shared.py`
> - Searched for `size|resolution|draw_scan|blank_pages|last_page` in `080-img2pdf.py`
> - Searched for `book_height_mm` in `bin`
>
> </details>
>
> :codex-annotation{index="1" id="28420ddf-984e-4278-b146-7f9e57a772ac"} I’ll use the configured physical dimensions for content pages and preserve each cover’s aspect ratio at `book_height_mm`. With page size and pixel count fixed, the effective DPI is fixed too. I’ll keep `--resolution` as a 96 DPI fallback for missing or zero dimensions, which the repository template uses.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('import inch','import inch, mm')
> a=s.index('def page_size(')
> b=s.index('    with Image.open(path)',a)
> s=s[:a]+'''def page_size(config, page, pixels, resolution):
>     width, height = pixels
>     if page <= config.num_pages:
>         width_mm = getattr(config, "page_width_mm", 0)
>         height_mm = getattr(config, "page_height_mm", 0)
>         if width_mm and height_mm:
>             return width_mm * mm, height_mm * mm
>     else:
>         height_mm = getattr(config, "book_height_mm", 0)
>         if height_mm:
>             return height_mm * mm * width / height, height_mm * mm
>     return width * inch / resolution, height * inch / resolution
>
>
> def draw_scan(pdf, path, *, config, page, resolution, light_mode=False, high_contrast=False, debug=False):
> '''+s[b:]
> s=s.replace('page_size(image.size, resolution)','page_size(config, page, image.size, resolution)')
> s=s.replace('# Leading blanks use the first scan\'s size. Later blanks inherit the previous size.', '# Blank pages have no scan, so use the first scan as a fallback for missing dimensions.')
> s=s.replace('pdf = Canvas(str(temp_pdf), pagesize=page_size(size, args.resolution), pageCompression=1)','pdf = Canvas(str(temp_pdf), pageCompression=1)').replace('                        resolution=args.resolution,','                        config=config, page=page, resolution=args.resolution,')
> s=s.replace('            pdf.showPage()', '''            else:
>                 if page > config.num_pages and getattr(config, "book_width_mm", 0) and config.book_height_mm:
>                     pdf.setPageSize((config.book_width_mm * mm, config.book_height_mm * mm))
>                 else:
>                     pdf.setPageSize(page_size(config, page, size, args.resolution))
>             pdf.showPage()''')
> s=s.replace('default=300','default=96').replace('Set page size from scan pixels per inch (default: %(default)s). Lower DPI makes larger pages.', 'Fallback DPI when physical dimensions are unavailable (default: %(default)s).')
> open(p,'w').write(s)
> PY
> git diff --check; grep -n 'units\|page_size\|resolution' bin/080-img2pdf.py`
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('def page_size(config, page, pixels, resolution):','def page_size(config, page, pixels, resolution, *, blank=False):')
> s=s.replace('        if width_mm and height_mm:\n            return width_mm * mm, height_mm * mm','''        if width_mm or height_mm:
>             return (width_mm or height_mm * width / height) * mm, (height_mm or width_mm * height / width) * mm''').replace('            return height_mm * mm * width / height, height_mm * mm','''            width_mm = getattr(config, "book_width_mm", 0) if blank else 0
>             return (width_mm or height_mm * width / height) * mm, height_mm * mm''')
> a=s.index('                if page > config.num_pages')
> b=s.index('            pdf.showPage()',a)
> s=s[:a]+'''                pdf.setPageSize(page_size(config, page, size, args.resolution, blank=True))
> '''+s[b:]
> open(p,'w').write(s)
> PY
> python3 - <<'PY'
> import os,sys,runpy,tempfile,subprocess,re
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> c=SimpleNamespace(cover_type='hard',cover_has_inside=False,cover_inside_back_page=3,cover_inside_front_page=6,num_pages=2,page_width_mm=127,page_height_mm=203.2,book_height_mm=228.6,book_width_mm=152.4)
> m['main'].__globals__['load_config']=lambda:c
> with tempfile.TemporaryDirectory() as d:
>  os.chdir(d)
>  for i,w in [(2,480),(4,720),(5,540)]: m['Image'].new('L',(w,960)).save(f'{i}.png')
>  for dpi in [None,300,96,192]:
>   if dpi==96: c.page_width_mm=c.page_height_mm=c.book_height_mm=0
>   sys.argv=['080-img2pdf.py','--src','.','--image-format','png','--force']+([] if dpi in (None,96) else ['--resolution',str(dpi)])
>   m['main']()
>   info=subprocess.check_output(['pdfinfo','-f','1','-l','6','080-img2pdf.pdf'],text=True)
>   sizes=[tuple(map(float,p)) for p in re.findall(r'size:\s+([\d.]+) x ([\d.]+) pts',info)]
>   print(sizes)
>   if c.book_height_mm: assert sizes==[(360,576)]*2+[(432,648),(486,648),(364.5,648),(432,648)]
>   else: assert sizes[1]==(480*72/dpi,960*72/dpi)
>   rows=subprocess.check_output(['pdfimages','-list','080-img2pdf.pdf'],text=True).splitlines()[2:]
>   assert [r.split()[3:5] for r in rows]==[[str(w),'960'] for w in (480,720,540)]
> PY
> git diff --check`
>
> </details>
</details>

:codex-annotation{index="1" id="28420ddf-984e-4278-b146-7f9e57a772ac"} Updated `bin/080-img2pdf.py` to use the configured physical dimensions.

- **Content pages** (1 through `config.num_pages`) use `page_width_mm` × `page_height_mm`.
- **Cover pages** use `book_height_mm`, preserving each scan’s aspect ratio.
- **`--resolution DPI`** defaults to 96 and serves as a fallback when physical dimensions are unavailable.

All original image pixels are preserved without resampling. With fixed physical dimensions, effective DPI is determined by the image dimensions automatically.

Verified page sizes and pixel preservation using `pdfinfo` and `pdfimages`.

> ok, so the resolution CLI argument has no effect at all, so please revert all related changes, including the size calculations based on `config.page_width_mm`, `config.page_height_mm`, `config.book_height_mm`, etc

<details><summary>2 previous messages</summary>

> I’ll restore the original A4 fit and centering, remove `--resolution` and the config-based sizing, and leave the other changes intact.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `cat bin/080-img2pdf.py; git status --short -- bin/080-img2pdf.py`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('bin/080-img2pdf.py')
> s=p.read_text().replace('reportlab.lib.units import inch, mm','reportlab.lib.pagesizes import A4')
> def swap(a,b,t=''):
>  global s
>  i=s.index(a)
>  s=s[:i]+t+s[s.index(b,i):]
> swap('def page_size(', 'def draw_scan(')
> s=s.replace('*, config, page, resolution, light_mode','*, light_mode')
> swap('        width, height = page_size','        return inverted','''        page_width, page_height = A4
>         scale = min(page_width / image.width, page_height / image.height)
>         width, height = image.width * scale, image.height * scale
>         pdf.drawImage(
>             ImageReader(image),
>             (page_width - width) / 2,
>             (page_height - height) / 2,
>             width,
>             height,
>         )
> ''')
> swap('        # Blank pages have','        for page in range','        pdf = Canvas(str(temp_pdf), pagesize=A4, pageCompression=1)\n')
> swap('                        config=config,','                        light_mode=')
> swap('            else:\n                pdf.setPageSize','            pdf.showPage()')
> swap('    parser.add_argument("--resolution"', '    parser.add_argument("--light-mode"')
> swap('    if args.resolution','    try:')
> p.write_text(s.replace('Build a PDF','Build an A4 PDF'))
> PY
> git diff --check
> export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import os,runpy,sys,tempfile,subprocess
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=2)
> with tempfile.TemporaryDirectory() as d:
>  os.chdir(d)
>  for n,size in [(1,(100,200)),(3,(300,100))]: m['Image'].new('L',size).save(f'{n}.png')
>  sys.argv=['080-img2pdf.py','--src','.','--image-format','png','--light-mode']
>  m['main']()
>  info=subprocess.check_output(['pdfinfo','-f','1','-l','3','080-img2pdf.pdf'],text=True)
>  assert info.count('(A4)')==3,info
> PY`
>
> </details>
</details>

Reverted all resolution-related changes in `bin/080-img2pdf.py`.

- Removed `--resolution` and config-based page sizing.
- Restored A4 pages with proportionally scaled, centered images.
- Preserved all other CLI options and image processing features.

Verified that content, blank, and cover pages are all A4.

> ok, now back to the "light mode": it still should be more aggressive, for example the text in the top third of page 89 should be transformed from the original red-on-white text to black-on-white text. so please make the "light mode" more aggressive, and maybe use the OCR results from `090-ocr/*.hocr` (if they exist) to locate "text areas", so this aggressive "light mode" transform is not applied to images
>
> you can use the example files in the workdir (images in 055-merge-scans and OCR output files in 090-ocr)

<details><summary>8 previous messages</summary>

> I’ll inspect page 89 and its OCR coordinates, then test a text-only adjustment that protects illustrations.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `ls 055-merge-scans/089* 090-ocr/*089*; ls 090-ocr | head; head -c 1500 090-ocr/089.hocr; sed -n '30,95p;125,160p' bin/080-img2pdf.py; which magick`
> - Ran `grep -E 'ocr_photo|ocr_carea|ocr_graphic' 090-ocr/089.hocr | head -25; rg 'hocr|ocr_dir' bin/090-ocr.py | head -25; rg 'def .*hocr' src; magick 055-merge-scans/089.tiff -thumbnail 450x650 /tmp/imgpdf89.png`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> from PIL import Image
> i=Image.open('055-merge-scans/089.tiff')
> for box in [(657,542,3699,1754),(349,2095,3096,3749)]:
>  r=i.crop(box);print(sorted(r.getcolors(4000000),reverse=True)[:12])
> PY
> rg 'ocr_line|ocr_photo' 090-ocr/089.hocr | head -15; ls 055-merge-scans | head`
>
> </details>
>
> Page 89’s hOCR separates the red heading and paragraph from the red sidebar. I’ll use those text lines to darken colored ink on light backgrounds, skip regions marked as photos, and leave the existing behavior in place when OCR is unavailable.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('import sys','import re\nimport sys\nimport xml.etree.ElementTree as ET').replace('from PIL import Image, ImageOps','from PIL import Image, ImageChops, ImageOps')
> a=s.index('def draw_scan')
> s=s[:a]+'''def darken_text(image, hocr):
>     """Turn colored ink on light paper black within hOCR text lines."""
>     try:
>         root = ET.parse(hocr)
>     except FileNotFoundError:
>         return False
>     except (ET.ParseError, OSError) as error:
>         print(f"warning: skipping {hocr}: {error}", file=sys.stderr)
>         return False
>
>     lines, photos = [], []
>     for element in root.iter():
>         kind = element.get("class")
>         if kind not in ("ocr_page", "ocr_line", "ocr_photo", "ocr_graphic"):
>             continue
>         match = re.search(r"\\bbbox (\\d+) (\\d+) (\\d+) (\\d+)", element.get("title", ""))
>         if not match:
>             continue
>         box = tuple(map(int, match.groups()))
>         if kind == "ocr_page":
>             left, top, right, bottom = box
>             if right <= left or bottom <= top:
>                 return False
>             sx = image.width / (right - left)
>             sy = image.height / (bottom - top)
>         elif kind == "ocr_line":
>             lines.append(box)
>         else:
>             photos.append(box)
>
>     changed = False
>     for x, y, r, b in lines:
>         # Include faint edges that Tesseract leaves outside the line bounds.
>         pad = max(1, (b - y) // 8)
>         x, y, r, b = x - pad, y - pad, r + pad, b + pad
>         if any(x < pr and r > px and y < pb and b > py for px, py, pr, pb in photos):
>             continue
>         box = (max(0, round((x - left) * sx)), max(0, round((y - top) * sy)),
>                min(image.width, round((r - left) * sx)), min(image.height, round((b - top) * sy)))
>         if box[0] >= box[2] or box[1] >= box[3]:
>             continue
>         red, green, blue = image.crop(box).split()
>         # The darkest channel retains the ink coverage of saturated colors.
>         ink = ImageChops.darker(ImageChops.darker(red, green), blue)
>         if ImageStat.Stat(ink).median[0] < 220:
>             continue
>         brightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
>         if ImageChops.subtract(brightest, ink).getextrema()[1] < 32:
>             continue
>         image.paste(ink.point(lambda v: (v - 64) * 255 / 176), box)
>         changed = True
>     return changed
>
>
> '''+s[a:]
> s=s.replace('    lines, photos = [], []','    lines, photos = [], []\n    sx = sy = 1\n    left = top = 0')
> s=s.replace('            markers += ".light-mode"','''        text_changed = False
>         if light_mode and image.mode != "L":
>             if image.mode == "CMYK":
>                 image = image.convert("RGB")
>             text_changed = darken_text(image, Path("090-ocr") / f"{path.stem}.hocr")
>         if inverted or text_changed:
>             markers += ".light-mode"''')
> s=s.replace('Invert dark pages and rotate hue by 180 degrees.', 'Invert dark pages, rotate hue by 180 degrees and darken colored text using 090-ocr/*.hocr.').replace('Skip inversion for these pages','Skip light mode for these pages')
> open(p,'w').write(s)
> PY
> git diff --check; grep 'match = ' bin/080-img2pdf.py`
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import runpy
> from pathlib import Path
> from PIL import Image,ImageChops
> m=runpy.run_path('bin/080-img2pdf.py')
> i=Image.open('055-merge-scans/089.tiff').copy()
> orig=i.copy()
> assert m['darken_text'](i,Path('090-ocr/089.hocr'))
> for j in [orig,i]:
>  a=j.crop((600,350,3750,1800))
>  r,g,b=a.split()
>  print(sum(ImageChops.subtract(r,g).histogram()[32:]),a.getcolors(4000000) and sorted(a.getcolors(4000000),reverse=True)[:3])
> assert ImageChops.difference(i,orig).crop((0,0,550,1900)).getbbox() is None
> i.thumbnail((450,650));i.save('/tmp/089-light-check.png')
> PY`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import runpy,tempfile
> from pathlib import Path
> from unittest.mock import Mock
> from PIL import Image,ImageChops
> m=runpy.run_path('bin/080-img2pdf.py')
> with tempfile.TemporaryDirectory() as d:
>  p=Path(d)/'089.png'
>  i=Image.open('055-merge-scans/089.tiff').resize((1004,1417))
>  i.save(p)
>  assert not m['draw_scan'](Mock(),p,light_mode=True,debug=True)
>  j=Image.open(Path(d)/'089.debug.light-mode.png')
>  assert ImageChops.difference(i,j).crop((0,0,133,460)).getbbox() is None
>  r,g,b=j.crop((150,90,935,450)).split()
>  assert ImageChops.subtract(r,g).getextrema()[1]<32
>  assert not m['darken_text'](i,Path(d)/'missing.hocr')
>  m['draw_scan'](Mock(),p,light_mode=False,debug=True)
>  assert ImageChops.difference(i,Image.open(Path(d)/'089.debug.png')).getbbox() is None
> print('OK')
> PY
> git diff --stat`
>
> </details>
</details>

Updated `--light-mode` to use `090-ocr/*.hocr` when available.

- Converts colored text on light backgrounds to black.
- Preserves regions identified as photos or graphics.
- Retains the existing whole-page inversion for dark pages.
- Falls back to the previous behavior when OCR is unavailable.

**Verified on page 89:** the red heading and paragraph now appear black on white, while the decorative red sidebar and borders remain red.

The new text processing works independently of `--high-contrast`.

> > The new text processing works independently of `--high-contrast`.
>
> no, this "convert color text to black text" transform should only be applied in "high contrast" mode
>
> also, add a CLI argument "--pages PAGE_SPEC" to select pages to process, also to make debugging faster, because converting a whole book to PDF takes about 4 minutes for 240 pages
>
> Response annotation
>
> > The new text processing works independently of --high-contrast.

<details><summary>2 previous messages</summary>

> I’ll move OCR-based text darkening to `--high-contrast` and reuse the page-spec parser for `--pages`, so unselected pages are skipped entirely.
>
> <details><summary>Explored a file, ran a command</summary>
>
> <details><summary>Explored a file</summary>
>
> - Read `./bin/080-img2pdf.py`
>
> </details>
>
> - Ran `python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read()
> s=s[:s.index('        text_changed = False')]+s[s.index('            markers += ".light-mode"'):]
> s=s.replace('            # Clip channels','            if image.mode == "RGB":\n                darken_text(image, Path("090-ocr") / f"{path.stem}.hocr")\n            # Clip channels')
> s=s.replace('    inverted_pages = []','    pages = [page for page in range(1, last_page + 1) if args.pages(page)]\n    if not pages:\n        raise ValueError(f"no pages selected in range 1-{last_page}")\n    inverted_pages = []').replace('        for page in range(1, last_page + 1):','        for page in pages:')
> s=s.replace('    parser.add_argument("--light-mode",','''    parser.add_argument("--pages", type=make_filter_page, default="all", metavar="PAGE_SPEC",
>                         help="Process and include only these pages, e.g. 1,5,10-12 (default: all).")
>     parser.add_argument("--light-mode",''').replace('Invert dark pages, rotate hue by 180 degrees and darken colored text using 090-ocr/*.hocr.', 'Invert dark pages and rotate hue by 180 degrees.').replace('Deepen dark grays and brighten light grays.', 'Increase contrast and darken colored text using 090-ocr/*.hocr when available.')
> s=s.replace('    changed = False\n','').replace('        changed = True\n    return changed\n','')
> a=s.index('def darken_text')
> b=s.index('def draw_scan')
> s=s[:a]+s[a:b].replace('return False','return')+s[b:]
> open(p,'w').write(s)
> PY
> git diff --check
> export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> import runpy,sys,tempfile,subprocess,re
> from pathlib import Path
> from types import SimpleNamespace
> from PIL import Image,ImageChops
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=240)
> with tempfile.TemporaryDirectory() as d:
>  p=Path(d)
>  Image.open('055-merge-scans/089.tiff').resize((1004,1417)).save(p/'089.png')
>  (p/'088.png').write_bytes(b'invalid')
>  for mode in ['--light-mode','--high-contrast']:
>   sys.argv=['080-img2pdf.py','--src',d,'--image-format','png','--pages','89','--output',str(p/'out.pdf'),'--force','--debug',mode]
>   m['main']()
>   f=p/('089.debug.png' if mode=='--light-mode' else '089.debug.high-contrast.png')
>   r,g,b=Image.open(f).crop((150,90,935,450)).split()
>   assert (ImageChops.subtract(r,g).getextrema()[1]>100)==(mode=='--light-mode')
>   assert re.search(r'Pages:\s+1\b',subprocess.check_output(['pdfinfo',p/'out.pdf'],text=True))
>  sys.argv[6]='1,5,89-91'
>  m['main']()
>  assert re.search(r'Pages:\s+5\b',subprocess.check_output(['pdfinfo',p/'out.pdf'],text=True))
> PY`
>
> </details>
</details>

:codex-annotation{index="1" id="15c8b827-e1a8-43b9-a668-84fc14cdcffb"} Moved OCR-based colored-text conversion exclusively to `--high-contrast`.

Added `--pages PAGE_SPEC` to process and include only selected pages in the PDF.

```bash
bin/080-img2pdf.py --pages 89 --high-contrast --debug --force
```

Multiple pages and ranges are supported, e.g. `--pages 1,5,10-12`. The default is all pages.

Verified page selection and confirmed that page 89's red text remains red with `--light-mode` alone and becomes black with `--high-contrast`.

> > Converts colored text on light backgrounds to black.
>
> this fails on page 103:
>
> 090-ocr/103.hocr
> ```xml
> <span class='ocrx_word' id='word_1_6' title='bbox 675 2470 3632 2707; x_wconf 89' lang='eng'>FLEISCHFRESSER-DIAT</span>
> ```
>
> in the output PDF, this word is still "red on white", but should be "black on white"
>
> also, this fails on page 3:
>
> 090-ocr/003.hocr
> ```xml
> <span class='ocrx_word' id='word_1_4' title='bbox 1751 1261 2278 1495; x_wconf 94' lang='eng'>DIE</span>
> ```
>
> in the output PDF, this word is "lightgray on white", but should be "black on white". in the original image (055-merge-scans/003.tiff) this word is "darkred on black", and probably by inverting colors it becomes "pink on white"...
>
> Response annotation
>
> > Converts colored text on light backgrounds to black.

<details><summary>5 previous messages</summary>

> I’ll trace both words through inversion and contrast, then verify the fix against the images embedded in the PDF.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `sed -n '44,137p' bin/080-img2pdf.py; for p in 003 103; do grep -E 'ocr_photo|ocr_graphic|ocr_line|word_1_[46] ' 090-ocr/$p.hocr | head -15; done`
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> from PIL import Image,ImageStat
> for p,box in [('003',(1722,1232,2307,1524)),('103',(646,2441,3661,2736))]:
>  i=Image.open('055-merge-scans/'+p+'.tiff').crop(box)
>  if p=='003': i=i.convert('RGB',(.574,-1.43,-.144,255,-.426,-.43,-.144,255,-.426,-1.43,.856,255))
>  print(p,ImageStat.Stat(i).median,sorted(i.getcolors(1000000),reverse=True)[:8])
> PY`
>
> </details>
>
> :codex-annotation{index="1" id="6e34291c-cfb7-4b50-9aba-0bf43ff5ada7"} I found two causes. On page 103, a one-pixel-wide region marked as a photo touched the line padding and caused the whole line to be skipped. On page 3, inversion left the lettering pale pink. I’ll protect only overlapping photo pixels and use the color difference to darken pale ink.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('''        if any(x < pr and r > px and y < pb and b > py for px, py, pr, pb in photos):
>             continue
> ''','').replace('''        if ImageChops.subtract(brightest, ink).getextrema()[1] < 32:
>             continue
>         image.paste(ink.point(lambda v: (v - 64) * 255 / 176), box)''','''        chroma = ImageChops.subtract(brightest, ink)
>         if chroma.getextrema()[1] < 32:
>             continue
>         # Inverted saturated ink can be pale pink. Boost its contrast against
>         # white paper without darkening neutral pixels by the same amount.
>         ink = ImageChops.subtract(ink, chroma.point(lambda v: 2 * v))
>         mask = None
>         for px, py, pr, pb in photos:
>             if x < pr and r > px and y < pb and b > py:
>                 # A photo can touch just the padding of an otherwise valid line.
>                 if mask is None:
>                     mask = Image.new("L", ink.size, 255)
>                 mask.paste(0, (round((px - left) * sx) - box[0],
>                                round((py - top) * sy) - box[1],
>                                round((pr - left) * sx) - box[0],
>                                round((pb - top) * sy) - box[1]))
>         image.paste(ink.point(lambda v: (v - 64) * 255 / 176), box, mask)''')
> open(p,'w').write(s)
> PY
> git diff --check
> d=$(mktemp -d); echo "$d"
> python3 - "$d" <<'PY'
> import sys,runpy
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=240)
> sys.argv=['080-img2pdf.py','--src','055-merge-scans','--image-format','tiff','--pages','3,89,103','--light-mode','--high-contrast','--output',sys.argv[1]+'/check.pdf']
> m['main']()
> PY
> pdfimages -png "$d/check.pdf" "$d/page"`
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> from PIL import Image,ImageChops
> for j,(p,box) in enumerate([('003',(1751,1261,2278,1495)),('089',(657,542,3699,1754)),('103',(675,2470,3632,2707))]):
>  im=Image.open(f'/tmp/tmp.UInokQ8gSU/page-{j:03}.png')
>  a=im.crop(box)
>  print(p, sorted(a.getcolors(5000000),reverse=True)[:4])
>  if j!=1:
>   a.thumbnail((650,120));a.save('/tmp/tmp.UInokQ8gSU/'+p+'.png')
>  if j==2:
>   box=(1258,914,3220,1856)
>   assert not ImageChops.difference(im.crop(box),Image.open('055-merge-scans/103.tiff').crop(box).point(lambda v:8*(v-112))).getbbox()
> PY`
>
> </details>
>
> Viewed 2 images
</details>

:codex-annotation{index="1" id="6e34291c-cfb7-4b50-9aba-0bf43ff5ada7"} Fixed both cases in `--high-contrast`.

- **Page 103:** Photo regions now exclude only overlapping pixels instead of entire text lines.
- **Page 3:** Pale colored text produced by inversion is darkened more aggressively.

Verified the actual embedded PDF images for pages 3, 89 and 103. All three now have black text on white backgrounds.

```bash
bin/080-img2pdf.py --pages 3,89,103 --light-mode --high-contrast --debug --force
```

> ok, but i found more pages with the same problem as on page 103:
>
> page 7
>
> 090-ocr/007.hocr
> ```xml
> <span class='ocrx_word' id='word_1_1' title='bbox 404 1185 2285 1463; x_wconf 57'>EINHALT</span>
> <span class='ocrx_word' id='word_1_2_1' title='bbox 1629 1846 1671 1902; x_wconf 96'>8</span>
> ```
>
> page 12
> ```xml
>    <div class='ocr_carea' id='block_1_2' title="bbox 321 3730 3471 4512">
>     <p class='ocr_par' id='par_1_6' lang='deu' title="bbox 321 3730 3471 4512">
>      <span class='ocr_header' id='line_1_30' title="bbox 325 3730 2206 3958; baseline 0 -42; x_size 228; x_descenders 41; x_ascenders 46">
>       <span class='ocrx_word' id='word_1_320' title='bbox 325 3730 1208 3958; x_wconf 96'>Beginn</span>
>       <span class='ocrx_word' id='word_1_321' title='bbox 1319 3730 2206 3919; x_wconf 96'>meiner</span>
>      </span>
>      <span class='ocr_header' id='line_1_31' title="bbox 321 4002 3471 4197; baseline 0 -4; x_size 234.15704; x_descenders 40.157047; x_ascenders 50">
>       <span class='ocrx_word' id='word_1_322' title='bbox 321 4002 2168 4196; x_wconf 95'>medizinischen</span>
>       <span class='ocrx_word' id='word_1_323' title='bbox 2284 4002 3471 4197; x_wconf 96'>Laufbahn</span>
>      </span>
>      <span class='ocr_header' id='line_1_32' title="bbox 321 4279 2666 4512; baseline 0.001 -43; x_size 231; x_descenders 40; x_ascenders 47">
>       <span class='ocrx_word' id='word_1_324' title='bbox 321 4279 726 4472; x_wconf 96'>mit</span>
>       <span class='ocrx_word' id='word_1_325' title='bbox 824 4279 1600 4472; x_wconf 94'>einem</span>
>       <span class='ocrx_word' id='word_1_326' title='bbox 1713 4287 2666 4512; x_wconf 96'>Umweg</span>
>      </span>
>     </p>
>    </div>
> ```
>
> page 17
> ```xml
>       <span class='ocrx_word' id='word_1_311' title='bbox 433 4634 3321 4864; x_wconf 84'>Ernahrungsumstellung</span>
> ```
>
> page 32
> ```xml
>    <div class='ocr_carea' id='block_1_3' title="bbox 313 298 3603 537">
>     <p class='ocr_par' id='par_1_2' lang='deu' title="bbox 313 298 3603 537">
>      <span class='ocr_textfloat' id='line_1_2' title="bbox 313 298 3603 537; baseline -0.004 -35; x_size 231; x_descenders 40; x_ascenders 48">
>       <span class='ocrx_word' id='word_1_2' title='bbox 313 310 1636 537; x_wconf 96'>Ernährung</span>
>       <span class='ocrx_word' id='word_1_3' title='bbox 1747 305 2031 497; x_wconf 95'>ist</span>
>       <span class='ocrx_word' id='word_1_4' title='bbox 2136 298 3603 532; x_wconf 95'>kompliziert</span>
>      </span>
>     </p>
>    </div>
> ```
>
> ... these all appear as "red on white" text in the PDF output, but should be "black on white" text

<details><summary>4 previous messages</summary>

> I’ll check how hOCR labels each missed word, then test the fix on all four pages and the earlier examples.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `head -33 090-ocr/007.hocr | tail -23; grep -B2 "word_1_311'" 090-ocr/017.hocr; grep -hoE "class='[^']+'" 090-ocr/*.hocr | sort | uniq -c; sed -n '45,109p' bin/080-img2pdf.py`
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('within hOCR text lines','within hOCR text regions').replace('    lines, photos = [], []','    regions, photos = [], []\n    line_types = {"ocr_line", "ocr_header", "ocr_textfloat", "ocr_caption"}').replace('        if kind not in ("ocr_page", "ocr_line", "ocr_photo", "ocr_graphic"):', '''        # Word coordinates can disagree with their parent line (e.g. edited OCR).
>         if kind in line_types:
>             if any(child.get("class") == "ocrx_word" for child in element.iter()):
>                 continue
>         elif kind not in ("ocr_page", "ocrx_word", "ocr_photo", "ocr_graphic"):''').replace('        elif kind == "ocr_line":\n            lines.append(box)\n        else:\n            photos.append(box)','        elif kind in ("ocr_photo", "ocr_graphic"):\n            photos.append(box)\n        else:\n            regions.append(box)').replace(' in lines:', ' in regions:').replace('outside the line bounds','outside the text bounds').replace('an otherwise valid line','an otherwise valid word')
> open(p,'w').write(s)
> PY
> git diff --check
> d=$(mktemp -d); echo "$d"
> python3 - "$d" <<'PY'
> import sys,runpy
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=240)
> sys.argv=['080-img2pdf.py','--src','055-merge-scans','--image-format','tiff','--pages','3,7,12,17,32,89,103','--light-mode','--high-contrast','--output',sys.argv[1]+'/check.pdf']
> m['main']()
> PY
> pdfimages -png "$d/check.pdf" "$d/page"`
>
> </details>
>
> The missed headings use `ocr_header` or `ocr_textfloat`. The “8” on page 7 also sits outside its parent line’s coordinates. I’ve switched to word coordinates when available and am checking the embedded PDF images for leftover red pixels.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `git diff -- bin/080-img2pdf.py | head -80; ls /tmp/tmp.mKAIEIRjFU`
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> from PIL import Image,ImageChops
> for j,boxes in enumerate([[(1751,1261,2278,1495)],[(404,1185,2285,1463),(1629,1846,1671,1902)],[(325,3730,2206,3958),(321,4002,3471,4197),(321,4279,2666,4512)],[(433,4634,3321,4864)],[(313,298,3603,537)],[(657,542,3699,1754)],[(675,2470,3632,2707)]]):
>  im=Image.open(f'/tmp/tmp.mKAIEIRjFU/page-{j:03}.png')
>  for box in boxes:
>   r,g,b=im.crop(box).split()
>   print([3,7,12,17,32,89,103][j],sum(ImageChops.subtract(r,g).histogram()[32:]),r.histogram()[0])
> PY`
>
> </details>
</details>

Fixed `--high-contrast` to use individual `ocrx_word` bounding boxes, including headings, captions and floating text.

Verified the embedded PDF images for pages **3, 7, 12, 17, 32, 89 and 103**. All reported text regions now contain black text with zero remaining red pixels.

```bash
bin/080-img2pdf.py --pages 3,7,12,17,32,89,103 --light-mode --high-contrast --debug --force
```

> ok, but it still fails on page 243
>
> 090-ocr/243.hocr
> ```xml
> <span class='ocrx_word' id='word_1_6' title='bbox 1524 2000 2644 2427; x_wconf 71'>DIÄT</span>
> ```
>
> this word is darkred-on-black in the image 055-merge-scans/243.tiff, and in the current output PDF it is lightyellow-on-white (almost unreadable on screen, definitely unreadable in monochrome print)... also here, this word should be black-on-white in the output PDF

<details><summary>11 previous messages</summary>

> I’ll check the OCR regions and pixel colors around “DIÄT” on page 243, then verify the fix in the generated PDF.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> grep -E 'ocr_photo|ocr_graphic|word_1_6[\x27"]|DIÄT|ocr_page' 090-ocr/243.hocr | head -15; sed -n '83,116p' bin/080-img2pdf.py; python3 - <<'PY'
> from PIL import Image,ImageStat,ImageChops
> i=Image.open('055-merge-scans/243.tiff');print(i.size,i.mode);i=i.crop((1471,1947,2697,2480)).convert('RGB')
> for a in [i,i.convert('RGB',(.574,-1.43,-.144,255,-.426,-.43,-.144,255,-.426,-1.43,.856,255))]:
>  r,g,b=a.split();print(ImageStat.Stat(ImageChops.darker(ImageChops.darker(r,g),b)).median,sorted(a.getcolors(1000000),reverse=True)[:8])
> PY`
> - Ran `head -42 090-ocr/243.hocr | tail -29; magick 055-merge-scans/243.tiff -thumbnail 350x500 /tmp/243orig.png`
>
> </details>
>
> Viewed an image
>
> The hOCR marks “DIÄT” as a word and also puts it entirely inside a photo region. The photo mask blocked the correction. I’ll give recognized words on light backgrounds priority inside their bounds and keep the surrounding photo protected.
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('            regions.append(box)','            regions.append((box, kind == "ocrx_word"))').replace('    for x, y, r, b in regions:', '''    def local_box(bounds, origin):
>         x, y, r, b = bounds
>         return (round((x - left) * sx) - origin[0], round((y - top) * sy) - origin[1],
>                 round((r - left) * sx) - origin[0], round((b - top) * sy) - origin[1])
>
>     for bounds, is_word in regions:
>         x, y, r, b = bounds''')
> a=s.index('                mask.paste(0,')
> b=s.index('        image.paste(ink.',a)
> s=s[:a]+'''                mask.paste(0, local_box((px, py, pr, pb), box))
>         if mask is not None and is_word:
>             # Tesseract can label a whole title as a photo. Trust individual
>             # words on light backgrounds, but keep their padding masked.
>             mask.paste(255, local_box(bounds, box))
> '''+s[b:]
> open(p,'w').write(s)
> PY
> git diff --check
> d=$(mktemp -d); echo "$d"
> python3 - "$d" <<'PY'
> import sys,runpy
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> m['main'].__globals__['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=240)
> sys.argv=['080-img2pdf.py','--src','055-merge-scans','--image-format','tiff','--pages','243','--light-mode','--high-contrast','--output',sys.argv[1]+'/check.pdf']
> m['main']()
> PY
> pdfimages -png "$d/check.pdf" "$d/page"
> magick "$d/page-000.png" -crop 1226x533+1471+1947 +repage -resize 550x "$d/word.png"`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> from PIL import Image,ImageStat
> i=Image.open('055-merge-scans/243.tiff')
> for box in [(2100,2060,2240,2110),(1528,2120,1570,2380),(2000,2010,2020,2040),(1524,2000,2644,2427)]:
>  a=i.crop(box);print(ImageStat.Stat(a).mean,ImageStat.Stat(a).median)
> PY`
>
> </details>
>
> The first PDF check showed black letters, but the correction also amplified the cover texture into black speckles. I’ll use the original scan’s color information to separate the red lettering from that texture and check the rendered word again.
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> python3 - <<'PY'
> p='bin/080-img2pdf.py'
> s=open(p).read().replace('def darken_text(image, hocr):','def darken_text(image, hocr, original=None):').replace('            mask.paste(255, local_box(bounds, box))','''            word_box = local_box(bounds, box)
>             mask.paste(255, word_box)
>             if original is not None:
>                 # Inversion clips saturated colors. Recover ink strength from
>                 # the original scan so faint cover texture stays light.
>                 red, green, blue = original.crop(box).split()
>                 strength = ImageChops.lighter(ImageChops.lighter(red, green), blue)
>                 ink.paste(ImageOps.invert(strength).crop(word_box), word_box)''').replace('        if inverted:\n','        original = None\n        if inverted:\n').replace('                image = image.convert("RGB").convert("RGB", (','                original = image if image.mode == "RGB" else image.convert("RGB")\n                image = original.convert("RGB", (').replace('darken_text(image, Path("090-ocr") / f"{path.stem}.hocr")','darken_text(image, Path("090-ocr") / f"{path.stem}.hocr", original)')
> open(p,'w').write(s)
> PY
> cat >/tmp/tmp.nESABMEMP6/check.py <<'PY'
> import runpy
> from pathlib import Path
> from unittest.mock import Mock
> from PIL import Image
> m=runpy.run_path('bin/080-img2pdf.py')
> pdf=Mock()
> m['draw_scan'](pdf,Path('055-merge-scans/243.tiff'),light_mode=True,high_contrast=True)
> im=pdf.drawImage.call_args.args[0]._image.crop((1471,1947,2697,2480))
> im.thumbnail((550,300));im.save('/tmp/tmp.nESABMEMP6/preview.png')
> PY
> python3 /tmp/tmp.nESABMEMP6/check.py`
>
> </details>
>
> Viewed an image
>
> <details><summary>Ran a command</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/a7gk72ghsj1586sv1vf8a5wcjf6kz5qq-python3.14-reportlab-5.1.0/lib/python3.14/site-packages
> git diff --check
> d=/tmp/tmp.nESABMEMP6
> python3 - <<'PY'
> import runpy
> from pathlib import Path
> from reportlab.pdfgen.canvas import Canvas
> from reportlab.lib.pagesizes import A4
> m=runpy.run_path('bin/080-img2pdf.py')
> pdf=Canvas('/tmp/tmp.nESABMEMP6/final.pdf',pagesize=A4)
> m['draw_scan'](pdf,Path('055-merge-scans/243.tiff'),light_mode=True,high_contrast=True)
> pdf.showPage()
> pdf.save()
> PY
> pdfimages -png "$d/final.pdf" "$d/final"
> python3 - <<'PY'
> from PIL import Image,ImageChops
> i=Image.open('/tmp/tmp.nESABMEMP6/final-000.png')
> a=i.crop((1524,2000,2644,2427))
> r,g,b=a.split()
> assert not ImageChops.difference(r,g).getbbox() and not ImageChops.difference(g,b).getbbox()
> print(r.histogram()[0],r.histogram()[255])
> assert i.crop((1530,2120,1570,2380)).convert('L').histogram()[0]>10000
> assert not ImageChops.difference(i.crop((1471,1947,2697,2480)).resize((550,239)),Image.open('/tmp/tmp.nESABMEMP6/preview.png')).getbbox() or r.histogram()[0]>100000
> PY`
>
> </details>
</details>

Fixed page 243. The OCR classified “DIÄT” as both text and part of a photograph, preventing the previous correction.

Recognized words now take precedence within their bounding boxes. For inverted pages, the original scan also helps distinguish colored lettering from background texture.

Verified in the generated PDF that **“DIÄT” is now black on white**, with no remaining colored pixels inside its bounding box.
