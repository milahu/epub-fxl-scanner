#!/usr/bin/env python3

# TODO fix print size of the backspine cover
# currently, with "fit to page", the backspine cover is smaller than the front cover
# maybe use a page size different than DIN A4?
# maybe use the config's "page size" for content pages
# and the config's "book size" for the cover pages?

import argparse
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageOps, ImageStat
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path.cwd() / "src"))

from epub_fxl_scanner.shared import (
    load_config,
    get_page_num,
    make_filter_page,
)


def format_page_ranges(pages):
    """Format ascending page numbers as a compact page specification."""
    ranges = []
    for page in pages:
        if ranges and page == ranges[-1][1] + 1:
            ranges[-1] = (ranges[-1][0], page)
        else:
            ranges.append((page, page))
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in ranges) or "none"


def scan_paths(directory, image_format):
    for path in directory.glob(f"*.{image_format}"):
        if ".debug." in path.name:
            # dont use debug files as input files
            continue
        if not path.is_file():
            continue
        yield path


def darken_text(image, hocr, original=None):
    """Turn colored ink on light paper black within hOCR text regions."""
    try:
        root = ET.parse(hocr)
    except FileNotFoundError:
        return
    except (ET.ParseError, OSError) as error:
        print(f"warning: skipping {hocr}: {error}", file=sys.stderr)
        return

    regions, photos = [], []
    line_types = {"ocr_line", "ocr_header", "ocr_textfloat", "ocr_caption"}
    sx = sy = 1
    left = top = 0
    for element in root.iter():
        kind = element.get("class")
        # Word coordinates can disagree with their parent line (e.g. edited OCR).
        if kind in line_types:
            if any(child.get("class") == "ocrx_word" for child in element.iter()):
                continue
        elif kind not in ("ocr_page", "ocrx_word", "ocr_photo", "ocr_graphic"):
            continue
        match = re.search(r"\bbbox (\d+) (\d+) (\d+) (\d+)", element.get("title", ""))
        if not match:
            continue
        box = tuple(map(int, match.groups()))
        if kind == "ocr_page":
            left, top, right, bottom = box
            if right <= left or bottom <= top:
                return
            sx = image.width / (right - left)
            sy = image.height / (bottom - top)
        elif kind in ("ocr_photo", "ocr_graphic"):
            photos.append(box)
        else:
            regions.append((box, kind == "ocrx_word"))

    def local_box(bounds, origin):
        x, y, r, b = bounds
        return (round((x - left) * sx) - origin[0], round((y - top) * sy) - origin[1],
                round((r - left) * sx) - origin[0], round((b - top) * sy) - origin[1])

    for bounds, is_word in regions:
        x, y, r, b = bounds
        # Include faint edges that Tesseract leaves outside the text bounds.
        pad = max(1, (b - y) // 8)
        x, y, r, b = x - pad, y - pad, r + pad, b + pad
        box = (max(0, round((x - left) * sx)), max(0, round((y - top) * sy)),
               min(image.width, round((r - left) * sx)), min(image.height, round((b - top) * sy)))
        if box[0] >= box[2] or box[1] >= box[3]:
            continue
        red, green, blue = image.crop(box).split()
        # The darkest channel retains the ink coverage of saturated colors.
        ink = ImageChops.darker(ImageChops.darker(red, green), blue)
        if ImageStat.Stat(ink).median[0] < 220:
            continue
        brightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        chroma = ImageChops.subtract(brightest, ink)
        if chroma.getextrema()[1] < 32:
            continue
        # Inverted saturated ink can be pale pink. Boost its contrast against
        # white paper without darkening neutral pixels by the same amount.
        ink = ImageChops.subtract(ink, chroma.point(lambda v: 2 * v))
        mask = None
        for px, py, pr, pb in photos:
            if x < pr and r > px and y < pb and b > py:
                # A photo can touch just the padding of an otherwise valid word.
                if mask is None:
                    mask = Image.new("L", ink.size, 255)
                mask.paste(0, local_box((px, py, pr, pb), box))
        if mask is not None and is_word:
            # Tesseract can label a whole title as a photo. Trust individual
            # words on light backgrounds, but keep their padding masked.
            word_box = local_box(bounds, box)
            mask.paste(255, word_box)
            if original is not None:
                # Inversion clips saturated colors. Recover ink strength from
                # the original scan so faint cover texture stays light.
                red, green, blue = original.crop(box).split()
                strength = ImageChops.lighter(ImageChops.lighter(red, green), blue)
                ink.paste(ImageOps.invert(strength).crop(word_box), word_box)
        image.paste(ink.point(lambda v: (v - 64) * 255 / 176), box, mask)


def draw_scan(pdf, path, *, light_mode=False, high_contrast=False, debug=False):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        if "A" in image.getbands() or "transparency" in image.info:
            rgba = image.convert("RGBA")
            image = Image.new("RGB", rgba.size, "white")
            image.paste(rgba, mask=rgba.getchannel("A"))
        elif image.mode not in ("L", "RGB", "CMYK"):
            image = image.convert("RGB")

        markers = ""
        markers += ".debug"
        inverted = light_mode and ImageStat.Stat(image.convert("L")).mean[0] < 128
        original = None
        if inverted:
            if image.mode == "L":
                image = ImageOps.invert(image)
            else:
                # CSS invert() hue-rotate(180deg) adds 255 - 2 * luma to each channel.
                original = image if image.mode == "RGB" else image.convert("RGB")
                image = original.convert("RGB", (
                     0.574, -1.430, -0.144, 255,
                    -0.426, -0.430, -0.144, 255,
                    -0.426, -1.430,  0.856, 255,
                ))
            markers += ".light-mode"
        if high_contrast:
            if image.mode == "CMYK":
                image = image.convert("RGB")
            if image.mode == "RGB":
                darken_text(image, Path("090-ocr") / f"{path.stem}.hocr", original)
            # Clip channels outside 112–144, retaining a short ramp for smooth text edges.
            image = image.point(lambda value: 8 * (value - 112))
            markers += ".high-contrast"
        if debug and markers:
            image.save(path.with_name(f"{path.stem}{markers}{path.suffix}"))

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
        return inverted


def image_source(config, src, image_format):
    directory = Path(getattr(config, "epub_images_directory_path", "OEBPS/images"))
    if src is not None or directory.exists():
        return src or directory, image_format or getattr(config, "epub_image_format", "avif")

    image_format = image_format or "tiff"
    for candidate in [Path("055-merge-scans"), *sorted(Path.cwd().glob("040-scan-pages.*"))]:
        if any(scan_paths(candidate, image_format)):
            return candidate, image_format
    raise ValueError(f"{directory} missing and no .{image_format} images in 055-merge-scans or 040-scan-pages.*")


def scans_in_physical_order(parts, last_page):
    # Keep any scans beyond the configured book in their original positions.
    pages = list(range(1, last_page + 1))
    mappings = []
    for part in parts:
        scan = part["first_output_page"]
        physical = part["first_physical_page"]
        if scan == physical:
            continue
        count = part["num_pages"]
        pages[physical - 1:physical - 1 + count] = range(scan, scan + count)
        mappings.append(f"  scanned {scan}-{scan + count - 1} -> physical {physical}-{physical + count - 1}")
    if mappings:
        print("Restoring physical book order (full book):", *mappings, sep="\n")
    return pages


def write_pdf(args):
    output = args.output
    if not args.force and output.exists():
        raise FileExistsError(f"output exists: {output}")

    config = load_config()

    image_directory, image_format = image_source(config, args.src, args.image_format)
    print(f"image_directory: {image_directory}")
    print(f"image_format: {image_format}")

    scans = {}
    for path in sorted(scan_paths(image_directory, image_format)):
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
    ordered_scans = scans_in_physical_order(config.physical_book_parts, last_page)
    pages = [page for page in ordered_scans if args.pages(page)]
    if not pages:
        raise ValueError(f"no pages selected in range 1-{last_page}")
    inverted_pages = []
    with TemporaryDirectory(dir=output.parent) as temp_dir:
        print(f"writing {Path(temp_dir).name}/{output.name}")
        temp_pdf = Path(temp_dir) / output.name
        pdf = Canvas(str(temp_pdf), pagesize=A4, pageCompression=1)
        for page in pages:
            if page in scans and page not in blank_pages:
                try:
                    if draw_scan(
                        pdf, scans[page],
                        light_mode=args.light_mode and not args.light_mode_exclude(page),
                        high_contrast=args.high_contrast,
                        debug=args.debug,
                    ):
                        inverted_pages.append(page)
                except OSError as error:
                    raise ValueError(f"could not process {scans[page]}: {error}") from error
            pdf.showPage()
        pdf.save()
        if args.force:
            temp_pdf.replace(output)
        else:
            # Avoid overwriting a file created while rendering.
            output.hardlink_to(temp_pdf)
        if args.light_mode:
            print(f"inverted pages: {format_page_ranges(sorted(inverted_pages))}")
        print(f"done {output}")


def main():
    parser = argparse.ArgumentParser(description="Build an A4 PDF from numbered EPUB scans.")
    parser.add_argument("--src", type=Path, metavar="DIR", help="Read images from DIR without fallback.")
    parser.add_argument("--image-format", metavar="FORMAT", help="Image filename extension, e.g. tiff.")
    parser.add_argument("--pages", type=make_filter_page, default="all", metavar="PAGE_SPEC",
                        help="Select pages by scan number, e.g. 1,5,10-12 (default: all). "
                             "Scan 1 is page 1 of the main part. The PDF follows physical book order.")
    parser.add_argument("--light-mode", action="store_true", help="Invert dark pages and rotate hue by 180 degrees.")
    parser.add_argument("--light-mode-exclude", type=make_filter_page, default="none", metavar="PAGES",
                        help="Skip light mode for these pages, e.g. 1,5,10-12.")
    parser.add_argument("--force", action="store_true", help="Replace an existing output PDF.")
    parser.add_argument("--high-contrast", action="store_true", help="Increase contrast and darken colored text using 090-ocr/*.hocr when available.")
    parser.add_argument("--debug", action="store_true", help="Save processed images next to the source scans.")
    parser.add_argument("--output", type=Path, metavar="PATH", default=Path("080-img2pdf.pdf"),
                        help="Write the PDF to PATH (default: %(default)s).")
    args = parser.parse_args()
    try:
        write_pdf(args)
    except (OSError, ValueError, AttributeError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
