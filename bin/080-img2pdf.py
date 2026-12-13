#!/usr/bin/env python3

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tomllib
from types import SimpleNamespace

from PIL import Image, ImageOps
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path.cwd() / "src"))

from epub_fxl_scanner.shared import (
    load_config,
    get_page_num,
)


def draw_scan(pdf, path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        if "A" in image.getbands() or "transparency" in image.info:
            rgba = image.convert("RGBA")
            image = Image.new("RGB", rgba.size, "white")
            image.paste(rgba, mask=rgba.getchannel("A"))
        elif image.mode not in ("L", "RGB", "CMYK"):
            image = image.convert("RGB")

        page_width, page_height = A4
        scale = min(page_width / image.width, page_height / image.height)
        width, height = image.width * scale, image.height * scale
        pdf.drawImage(
            ImageReader(image),
            (page_width - width) / 2,
            (page_height - height) / 2,
            width,
            height,
        )


def write_pdf(output):
    if output.exists():
        raise FileExistsError(f"output exists: {output}")

    config = load_config()

    image_directory = Path(getattr(config, "epub_images_directory_path", "OEBPS/images"))
    image_format = getattr(config, "epub_image_format", "avif")
    color_pages = set(config.color_pages)
    scans = {}
    for path in sorted(image_directory.glob(f"*.{image_format}")):
        try:
            page = get_page_num(path)
        except AttributeError as error:
            raise ValueError(f"image filename must begin with a page number: {path}") from error
        if page < 1:
            raise ValueError(f"image page number must be positive: {path}")
        # try to select the correct one from multiple images
        # try to select at least the correct colorspace (color or grayscale)
        # NOTE these filename markers are produced by hocr-to-epub-fxl
        preferred_depth = ".d24." if page in color_pages else ".d8."
        previous = scans.get(page)
        if previous is not None and preferred_depth in previous.name and preferred_depth not in path.name:
            continue
        # Keep the last sorted path when both scans have the same priority.
        scans[page] = path

    if not scans:
        raise ValueError(f"no .{image_format} images found in {image_directory}")

    # TODO generalize: insert blank pages for all missing pages
    # to get a continuous sequence of page numbers
    blank_pages = set()
    if getattr(config, "cover_type", None) != "none" and not config.cover_has_inside:
        blank_pages.update((config.cover_inside_back_page, config.cover_inside_front_page))

    last_page = max(max(scans), config.num_pages, *blank_pages)
    with TemporaryDirectory(dir=output.parent) as temp_dir:
        print(f"writing {Path(temp_dir).name}/{output.name}")
        temp_pdf = Path(temp_dir) / output.name
        pdf = Canvas(str(temp_pdf), pagesize=A4, pageCompression=1)
        for page in range(1, last_page + 1):
            if page in scans and page not in blank_pages:
                try:
                    draw_scan(pdf, scans[page])
                except OSError as error:
                    raise ValueError(f"could not read {scans[page]}: {error}") from error
            pdf.showPage()
        pdf.save()
        # Publish only the finished PDF, without overwriting a concurrent run.
        # output.hardlink_to(temp_pdf)
        temp_pdf.move(output)
        print(f"done {output}")


def main():
    parser = argparse.ArgumentParser(description="Build an A4 PDF from numbered EPUB scans.")
    parser.parse_args()
    output = Path("080-img2pdf.pdf")
    try:
        write_pdf(output)
    except (OSError, ValueError, AttributeError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
