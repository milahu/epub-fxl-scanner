# Rewrite img2pdf script in Python

> rewrite the bash script bin/080-img2pdf.sh to a python script
>
> the bash script calls the python script img2pdf:
>
> [https://gitlab.mister-muffin.de/josch/img2pdf/raw/branch/main/src/img2pdf.py](https://gitlab.mister-muffin.de/josch/img2pdf/raw/branch/main/src/img2pdf.py)
>
> but maybe we should rewrite img2pdf.py, because i also need the "fancy" feature of inserting blank pages to preserve page numbers, and i guess a "convert this bunch of images to a PDF" python script is not that hard to implement
>
> example config:
> ```ini
> num_pages = 100
> cover_has_inside = false
> ```
>
> default config:
> ```ini
> cover_inside_back_page = { expr = "{num_pages} + 1" }
> cover_outside_backspine_page = { expr = "{num_pages} + 2" }
> cover_outside_front_page = { expr = "{num_pages} + 3" }
> cover_inside_front_page = { expr = "{num_pages} + 4" }
> ```
>
> so we have to insert a blank page at config.cover_inside_back_page, the preserve the page number of config.cover_outside_backspine_page

<details><summary>4 previous messages</summary>

> I’ll check how the current script gets its page order and cover settings, then carry that behavior into Python and add blank pages for missing slots.
>
> <details><summary>Explored a file, a search, 2 lists, ran 5 commands, searched the web</summary>
>
> <details><summary>Explored a file, a search, 2 lists</summary>
>
> - Listed files
> - Listed files
> - Read `./bin/080-img2pdf.sh`
> - Searched for `080-img2pdf|cover_inside_back_page|img2pdf`
>
> </details>
>
> - Ran `git status --short; rg --files --hidden -g AGENTS.md -g '! .git'; ls -l bin | tail -35; sed -n '405,530p' src/epub_fxl_scanner/shared.py; cat shell.nix; rg -n 'OEBPS/images|def .*config|def .*page' src/epub_fxl_scanner/shared.py bin/100-hocr2epub.py | head -65; cat bin/081-img2pdf-print.sh`
>
> - Ran `sed -n '1,55p;150,225p;540,579p;1056,1072p' src/epub_fxl_scanner/shared.py; cat bin/100-hocr2epub.py | head -105; rg -n 'epub_image|num_pages|scan_format' config.toml; command -v pdfinfo; python3 -c 'from PIL import Image; import reportlab; print(Image.__version__, reportlab.Version); print(Image.registered_extensions().get(".avif"))'; ls -a .agents`
>
> Searched the web for `'A4' in https://gitlab.mister-muffin.de/josch/img2pdf/raw/branch/main/src/img2pdf.py`
>
> - Ran `command -v nix-shell magick img2pdf; ls /nix/store | rg '(pillow|reportlab)' | head -40; sed -n '220,360p' src/epub_fxl_scanner/shared.py; git ls-files '*AGENTS.md'`
>
> - Ran `sed -n '30,85p' config.toml; rg -n 'def .*config|from epub_fxl_scanner.shared' scripts/move-cover-pages.py; python3 -V; ls /nix/store/*-python3-3.13*/bin/python3.13 | head; img2pdf --help | rg -A12 'fit FIT'`
>
> - Ran `python3 - <<'PY'
> from pathlib import Path
> path = Path("src/epub_fxl_scanner/shared.py")
> source = path.read_text()
> start = source.index('    if not hasattr(config, "cover_has_inside"):')
> end = source.index('    if not hasattr(config, "cover_has_jacket"):', start)
> defaults = source[start:end]
> source = source[:start] + '    set_cover_page_defaults(config)\n\n' + source[end:]
> index = source.index('def load_config(')
> source = source[:index] + 'def set_cover_page_defaults(config):\n' + defaults + '\n' + source[index:]
> path.write_text(source)
> PY
> mv bin/080-img2pdf.sh bin/080-img2pdf.py
> cat > bin/080-img2pdf.py <<'PY'
> #!/usr/bin/env python3
>
> import argparse
> from pathlib import Path
> import sys
> from tempfile import TemporaryDirectory
> import tomllib
> from types import SimpleNamespace
>
> from PIL import Image, ImageOps
> from reportlab.lib.pagesizes import A4
> from reportlab.lib.utils import ImageReader
> from reportlab.pdfgen.canvas import Canvas
>
> sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
> sys.path.insert(0, str(Path.cwd() / "src"))
>
> from epub_fxl_scanner.shared import (
>     _expand_config_references,
>     get_page_num,
>     set_cover_page_defaults,
> )
>
>
> def draw_scan(pdf, path):
>     with Image.open(path) as source:
>         image = ImageOps.exif_transpose(source)
>         if "A" in image.getbands() or "transparency" in image.info:
>             rgba = image.convert("RGBA")
>             image = Image.new("RGB", rgba.size, "white")
>             image.paste(rgba, mask=rgba.getchannel("A"))
>         elif image.mode not in ("L", "RGB", "CMYK"):
>             image = image.convert("RGB")
>
>         page_width, page_height = A4
>         scale = min(page_width / image.width, page_height / image.height)
>         width, height = image.width * scale, image.height * scale
>         pdf.drawImage(
>             ImageReader(image),
>             (page_width - width) / 2,
>             (page_height - height) / 2,
>             width,
>             height,
>         )
>
>
> def write_pdf(output):
>     if output.exists():
>         raise FileExistsError(f"output exists: {output}")
>
>     with Path("config.toml").open("rb") as file:
>         config = SimpleNamespace(**_expand_config_references(tomllib.load(file)))
>     set_cover_page_defaults(config)
>
>     image_directory = Path(getattr(config, "epub_images_directory_path", "OEBPS/images"))
>     image_format = getattr(config, "epub_image_format", "avif")
>     scans = {}
>     for path in sorted(image_directory.glob(f"*.{image_format}")):
>         try:
>             page = get_page_num(path)
>         except AttributeError as error:
>             raise ValueError(f"image filename must begin with a page number: {path}") from error
>         if page < 1:
>             raise ValueError(f"image page number must be positive: {path}")
>         if page in scans:
>             raise ValueError(f"multiple images for page {page}: {scans[page]} and {path}")
>         scans[page] = path
>
>     if not scans:
>         raise ValueError(f"no .{image_format} images found in {image_directory}")
>
>     blank_pages = set()
>     if getattr(config, "cover_type", None) != "none" and not config.cover_has_inside:
>         blank_pages.update((config.cover_inside_back_page, config.cover_inside_front_page))
>
>     last_page = max(max(scans), config.num_pages, *blank_pages)
>     with TemporaryDirectory(dir=output.parent) as temp_dir:
>         temp_pdf = Path(temp_dir) / output.name
>         pdf = Canvas(str(temp_pdf), pagesize=A4, pageCompression=1)
>         for page in range(1, last_page + 1):
>             if page in scans and page not in blank_pages:
>                 try:
>                     draw_scan(pdf, scans[page])
>                 except OSError as error:
>                     raise ValueError(f"could not read {scans[page]}: {error}") from error
>             pdf.showPage()
>         pdf.save()
>         # Publish only the finished PDF, without overwriting a concurrent run.
>         temp_pdf.link_to(output)  # replaced below
>
>
> def main():
>     parser = argparse.ArgumentParser(description="Build an A4 PDF from numbered EPUB scans.")
>     parser.parse_args()
>     output = Path("080-img2pdf.pdf")
>     try:
>         write_pdf(output)
>     except (OSError, ValueError, AttributeError) as error:
>         parser.exit(1, f"error: {error}\n")
>
>
> if __name__ == "__main__":
>     main()
> PY
> sed -i 's/temp_pdf.link_to(output)  # replaced below/output.hardlink_to(temp_pdf)/' bin/080-img2pdf.py
> ls -d /nix/store/*-python3.14-{pillow,reportlab,charset-normalizer}-* | rg -v 'drv$' | head -30`
>
> </details>
>
> The Python script now places scans by filename number and reserves both inside-cover slots when `cover_has_inside` is false. I’ll check the generated PDF to verify the cover positions and confirm the blank pages contain no images.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/0gg5y5qp0vncm891fhc0d7xj8rysahr6-python3.14-reportlab-5.0.0/lib/python3.14/site-packages:/nix/store/0ilg6dz35xl5gxq0jq0ivj35mb54bljc-python3.14-charset-normalizer-3.4.9/lib/python3.14/site-packages
> python3 - <<'PY'
> from pathlib import Path
> import subprocess
> import sys
> import tempfile
>
> from PIL import Image
>
> script = Path("bin/080-img2pdf.py").resolve()
> with tempfile.TemporaryDirectory() as tmp:
>     root = Path(tmp)
>     scans = root / "OEBPS/images"
>     scans.mkdir(parents=True)
>     config = root / "config.toml"
>     config.write_text('num_pages = 100\ncover_has_inside = false\ncover_inside_front_page = { expr = "{num_pages} + 4" }\n')
>     for num, size, mode, color in [(1,(20,30),"RGB","red"), (2,(20,30),"RGB","green"), (100,(20,30),"L",100), (102,(30,20),"RGBA",(20,30,40,120)), (103,(20,30),"RGB","blue")]:
>         Image.new(mode, size, color).save(scans / f"{num}.avif")
>     def run(*args, check=True):
>         return subprocess.run(args, cwd=root, text=True, capture_output=True, check=check)
>     result = run(sys.executable, script, check=False)
>     assert result.returncode == 0, result.stderr
>     pdf = "080-img2pdf.pdf"
>     info = run("pdfinfo", pdf).stdout
>     assert "Pages:           104" in info and "(A4)" in info, info
>     images = run("pdfimages", "-list", pdf).stdout
>     assert [int(line.split()[0]) for line in images.splitlines()[2:]] == [1,2,100,102,103], images
>     result = run(sys.executable, script, check=False)
>     assert result.returncode == 1 and "output exists" in result.stderr, result.stderr
>     (root / pdf).unlink()
>     config.write_text('num_pages = 100\ncover_has_inside = true\ncover_inside_back_page = { expr = "{num_pages} + 1" }\n')
>     Image.new("RGB", (20, 30), "orange").save(scans / "101.avif")
>     Image.new("RGB", (20, 30), "pink").save(scans / "104.avif")
>     run(sys.executable, script)
>     images = run("pdfimages", "-list", pdf).stdout
>     assert [int(line.split()[0]) for line in images.splitlines()[2:]] == [1,2,100,101,102,103,104], images
>     (root / pdf).unlink()
>     (scans / "104.avif").write_bytes(b"bad scan")
>     result = run(sys.executable, script, check=False)
>     assert result.returncode == 1 and "104.avif" in result.stderr and not (root / pdf).exists(), result.stderr
>     print("Verified A4, blank slots, cover scan placement, overwrite protection, and corrupt input cleanup.")
> PY
> git diff --check; git diff --stat; ls -l bin/080-img2pdf.py`
> - Ran `git diff -- src/epub_fxl_scanner/shared.py; git status --short -- bin/080-img2pdf.sh bin/080-img2pdf.py src/epub_fxl_scanner/shared.py`
>
> </details>
</details>

Replaced the Bash script with [bin/080-img2pdf.py](./bin/080-img2pdf.py). Run `080-img2pdf.py` from the book directory to build `080-img2pdf.pdf` using Pillow and ReportLab.

The script uses each scan’s filename number as its PDF page number. With `num_pages = 100` and `cover_has_inside = false`, pages **101** and **104** are blank, and the outside back/spine and front covers land on pages **102** and **103**. Other gaps also become blank pages. Transparent pixels render on white.

Verified with AVIF scans that the output is A4, the covers land on the expected pages, and the blank pages contain no images. Also verified that the script refuses to overwrite an existing PDF and leaves no output if an image is corrupt.

> this part of your 080 script should be a bit smarter:
> ```python
>
> image_directory = Path(getattr(config, "epub_images_directory_path", "OEBPS/images"))
> image_format = getattr(config, "epub_image_format", "avif")
> scans = {}
> for path in sorted(image_directory.glob(f"*.{image_format}")):
>     try:
>         page = get_page_num(path)
>     except AttributeError as error:
>         raise ValueError(f"image filename must begin with a page number: {path}") from error
>     if page < 1:
>         raise ValueError(f"image page number must be positive: {path}")
>     if page in scans:
>         raise ValueError(f"multiple images for page {page}: {scans[page]} and {path}")
>     scans[page] = path
> ```
>
> currently, if a page has multiple images (garbage input data, noise), then the script picks the last image (the image paths are sorted by ABC).
>
> basically, there are two image types: grayscale and color images.
>
> color pages are declared in config.color_pages.
>
> color images have a depth of 24 bit, so they have ".d24." in their filename:
> ```
> 210.tiff.q60.d24.s0.5.cl0x100.sp6.sen0.8.win0.avif
> 211.tiff.q60.d24.s0.5.cl0x100.sp6.sen0.8.win0.avif
> ```
>
> grayscale images have a depth of 8 bit, so they have ".d8." in their filename:
> ```
> 001.tiff.q40.d8.s0.5.cl0x100.sp6.sen0.8.win0.avif
> 002.tiff.q40.d8.s0.5.cl0x100.sp6.sen0.8.win0.avif
> ```
>
> these compressed avif image files are produced by the program "hocr-to-epub-fxl", and here we simply assume this filename format (dirty but works for now)

<details><summary>2 previous messages</summary>

> I’ll check how the scanner resolves `color_pages`, then use the `.d24.` and `.d8.` filename markers to choose between scans for the same page.
>
> <details><summary>Edited a file, ran 2 commands</summary>
>
> - Ran `cat bin/080-img2pdf.py; rg -n 'color_pages|grayscale_pages' bin/090-ocr.py bin/100-hocr2epub.py src/epub_fxl_scanner/shared.py config.toml; git status --short -- bin/080-img2pdf.py src/epub_fxl_scanner/shared.py`
> - Wrote `./bin/080-img2pdf.py` (+6 -2)
> - Ran `export PYTHONPATH=/nix/store/2fwiimdk8289pp3fd0k413dyj05q85ll-python3.14-pillow-12.3.0/lib/python3.14/site-packages:/nix/store/0gg5y5qp0vncm891fhc0d7xj8rysahr6-python3.14-reportlab-5.0.0/lib/python3.14/site-packages:/nix/store/0ilg6dz35xl5gxq0jq0ivj35mb54bljc-python3.14-charset-normalizer-3.4.9/lib/python3.14/site-packages
> python3 - <<'PY'
> from pathlib import Path
> import subprocess
> import sys
> import tempfile
> from PIL import Image
>
> script = Path("bin/080-img2pdf.py").resolve()
> config = Path("config.toml").read_text().replace("num_pages = 0", "num_pages = 6", 1).replace("color_pages = []", "color_pages = [1, 3]", 1)
> with tempfile.TemporaryDirectory() as tmp:
>     root = Path(tmp)
>     (root / "config.toml").write_text(config)
>     images = root / "OEBPS/images"
>     images.mkdir(parents=True)
>     for name, width in {
>         "001.tiff.q40.d24.s0.5.avif": 11,
>         "001.tiff.q60.d8.s0.5.avif": 12,
>         "002.tiff.q40.d8.s0.5.avif": 21,
>         "002.tiff.q60.d24.s0.5.avif": 22,
>         "003.tiff.q40.d8.s0.5.avif": 31,
>         "003.tiff.q60.d24.s0.5.avif": 32,
>         "004.tiff.q40.d8.s0.5.avif": 41,
>         "004.tiff.q60.d8.s0.5.avif": 42,
>         "005.avif": 51,
>         "006.tiff.q40.d24.s0.5.avif": 61,
>         "008.tiff.q40.d24.s0.5.avif": 81,
>         "008.tiff.q60.d8.s0.5.avif": 82,
>     }.items():
>         Image.new("RGB", (width, 60), "red").save(images / name)
>     subprocess.run([sys.executable, script], cwd=root, check=True)
>     listing = subprocess.check_output(["pdfimages", "-list", root / "080-img2pdf.pdf"], text=True)
>     widths = {int(fields[0]): int(fields[3]) for line in listing.splitlines()[2:] if (fields := line.split())}
>     assert widths == {1: 11, 2: 21, 3: 32, 4: 42, 5: 51, 6: 61, 8: 81}, listing
>     print("Verified color and grayscale selection in either sort order, ties, single images, and the default color cover.")
> PY
> git diff --check
> git status --short -- bin/080-img2pdf.py`
>
> </details>
</details>

Updated `080-img2pdf.py` to prefer `.d24.` images for pages in `config.color_pages` and `.d8.` images for all other pages. If candidates have equal priority, it picks the last filename alphabetically. A lone image is used regardless of its depth marker.

Verified both preferences in either filename order, along with tie handling and default color-cover selection.
