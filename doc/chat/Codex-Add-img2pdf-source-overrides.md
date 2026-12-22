# Add img2pdf source overrides

> modify the python script bin/080-img2pdf.py
>
> currently it uses the source directory config.epub_images_directory_path, but it should be possible to override the source directory with a `--src DIR` CLI argument.
> and it should be possible to override image_format with the CLI argument `--image-format FORMAT`.
> so for example i can run `080-img2pdf.py --src 055-merge-scans/ --image-format tiff` to build a PDF file from all images at `055-merge-scans/*.tiff`. or `0`*`80`*`-img2pdf.py `*`--`*`src 0`*`40`*`-scan-pages.20261221T140127Z+0`*`100`*`/ `*`--`*`image-format tiff`.
> the script should still deduplicate images by page number, sorting the images by ABC and simply taking the first image.
>
> if args.src was not set by the user, and if the current default image_directory does not exist, the script should try to fall back to `055-merge-scans/*.tiff`, or if that does not exist, it should try to fall back to the first `0`*`40`*`-scan-pages.*` directory (with `*.tiff` files)

<details><summary>2 previous messages</summary>

> I’ll check how the script selects and orders images, then add the overrides and test the fallback order.
>
> <details><summary>Ran 5 commands</summary>
>
> - Ran `cat bin/080-img2pdf.py; git status --short; ls; ls bin | head -40`
> - Ran `rg -n '080-img2pdf|write_pdf' tests; python3 -V; python3 bin/080-img2pdf.py --help; rg -A4 'def get_page_num' src/epub_fxl_scanner/shared.py`
> - Ran `ls -d /nix/store/*python3-3.14*-env/bin/python3 | tail; head -35 src/epub_fxl_scanner/shared.py; ls /nix/store | grep -Ei 'python3.14-(pillow|reportlab)' | head`
> - Ran `python3 - <<'PY'
> from pathlib import Path
> p=Path('bin/080-img2pdf.py')
> s=p.read_text().replace('import tomllib\nfrom types import SimpleNamespace\n','')
> s=s.replace('def write_pdf(output):','''def image_source(config, src, image_format):
>     directory = Path(getattr(config, "epub_images_directory_path", "OEBPS/images"))
>     if src is not None or directory.exists():
>         return src or directory, image_format or getattr(config, "epub_image_format", "avif")
>
>     image_format = image_format or "tiff"
>     for candidate in [Path("055-merge-scans"), *sorted(Path.cwd().glob("040-scan-pages.*"))]:
>         if any(path.is_file() for path in candidate.glob(f"*.{image_format}")):
>             return candidate, image_format
>     raise ValueError(f"{directory} missing and no .{image_format} images in 055-merge-scans or 040-scan-pages.*")
>
>
> def write_pdf(output, src=None, image_format=None):''')
> a=s.index('    image_directory ='); b=s.index('    scans =',a)
> s=s[:a]+'''    image_directory, image_format = image_source(config, src, image_format)
> '''+s[b:]
> a=s.index('        # try to select'); b=s.index('    if not scans:',a)
> s=s[:a]+'''        scans.setdefault(page, path)
>
> '''+s[b:]
> s=s.replace('    parser.parse_args()', '''    parser.add_argument("--src", type=Path, metavar="DIR", help="Read images from DIR without fallback.")
>     parser.add_argument("--image-format", metavar="FORMAT", help="Image filename extension, e.g. tiff.")
>     args = parser.parse_args()''').replace('        write_pdf(output)','        write_pdf(output, args.src, args.image_format)')
> p.write_text(s)
> PY
> for d in /nix/store/*python3-3.14*-env; do if test -d "$d/lib/python3.14/site-packages/reportlab" && test -d "$d/lib/python3.14/site-packages/PIL"; then echo "$d"; break; fi; done`
> - Ran `git diff --check -- bin/080-img2pdf.py
> /nix/store/634afn1gkc1m9x2crq3l7ksg6sdkqmag-python3-3.14.7-env/bin/python3 - <<'PY'
> import os,sys,runpy,tempfile
> from pathlib import Path
> from types import SimpleNamespace
> m=runpy.run_path('bin/080-img2pdf.py')
> g=m['main'].__globals__
> g['load_config']=lambda:SimpleNamespace(cover_type='none',num_pages=1,epub_images_directory_path='default',epub_image_format='png')
> with tempfile.TemporaryDirectory() as tmp:
>  os.chdir(tmp)
>  def check(expected,*args):
>   sys.argv=['080-img2pdf.py',*args]
>   seen=[]
>   g['draw_scan']=lambda pdf,path:(seen.append(path.resolve()),m['draw_scan'](pdf,path))
>   try: m['main']()
>   except SystemExit as e:
>    assert expected is None and e.code==1
>    return
>   assert seen==[Path(expected).resolve()],seen
>   pdf=Path('080-img2pdf.pdf')
>   assert pdf.read_bytes().startswith(b'%PDF')
>   pdf.unlink()
>  def add(name):
>   p=Path(name)
>   p.parent.mkdir(exist_ok=True)
>   m['Image'].new('RGB',(10,10)).save(p)
>   return name
>  Path('040-scan-pages.a').mkdir()
>  c=add('040-scan-pages.c/1.tiff')
>  b=add('040-scan-pages.b/001.a.tiff')
>  add('040-scan-pages.b/1.d8.tiff')
>  Path('055-merge-scans').mkdir()
>  check(b)
>  merge=add('055-merge-scans/1.tiff')
>  check(merge)
>  check(c,'--src','040-scan-pages.c','--image-format','tiff')
>  check(None,'--src','missing')
>  Path('default').mkdir()
>  check(None)
>  check(add('default/1.png'))
>  check(add('default/1.tiff'),'--image-format','tiff')
>  check(add('custom/1.png'),'--src','custom')
> PY`
>
> </details>
</details>

Updated `bin/080-img2pdf.py` with both CLI overrides.

```bash
080-img2pdf.py --src 055-merge-scans/ --image-format tiff
080-img2pdf.py --src 040-scan-pages.20261221T140127Z+0100/ --image-format tiff
```

Without `--src`, the script uses this fallback order when the configured directory is missing:

1. `055-merge-scans/*.tiff`
2. First alphabetically sorted `040-scan-pages.*` directory containing TIFF images.

An explicit `--image-format` also overrides the fallback format.

Duplicate page numbers now always use the alphabetically first filename.

Verified PDF generation, both overrides, fallback ordering, and deduplication with temporary test images.
