#!/usr/bin/env python3

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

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


def image_source(config, src, image_format):
    directory = Path(getattr(config, "epub_images_directory_path", "OEBPS/images"))
    if src is not None or directory.exists():
        return src or directory, image_format or getattr(config, "epub_image_format", "avif")

    image_format = image_format or "tiff"
    for candidate in [Path("055-merge-scans"), *sorted(Path.cwd().glob("040-scan-pages.*"))]:
        if any(path.is_file() for path in candidate.glob(f"*.{image_format}")):
            return candidate, image_format
    raise ValueError(f"{directory} missing and no .{image_format} images in 055-merge-scans or 040-scan-pages.*")


def write_pdf(output, src=None, image_format=None):
    if output.exists():
        raise FileExistsError(f"output exists: {output}")

    config = load_config()

    image_directory, image_format = image_source(config, src, image_format)
    print(f"image_directory: {image_directory}")
    print(f"image_format: {image_format}")

    scans = {}
    for path in sorted(image_directory.glob(f"*.{image_format}")):
        try:
            page = get_page_num(path)
        except AttributeError as error:
            raise ValueError(f"image filename must begin with a page number: {path}") from error
        if page < 1:
            raise ValueError(f"image page number must be positive: {path}")
        scans.setdefault(page, path)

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
    parser.add_argument("--src", type=Path, metavar="DIR", help="Read images from DIR without fallback.")
    parser.add_argument("--image-format", metavar="FORMAT", help="Image filename extension, e.g. tiff.")
    args = parser.parse_args()
    output = Path("080-img2pdf.pdf")
    try:
        write_pdf(output, args.src, args.image_format)
    except (OSError, ValueError, AttributeError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
