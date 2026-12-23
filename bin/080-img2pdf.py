#!/usr/bin/env python3

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps, ImageStat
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
        if inverted:
            if image.mode == "L":
                image = ImageOps.invert(image)
            else:
                # CSS invert() hue-rotate(180deg) adds 255 - 2 * luma to each channel.
                image = image.convert("RGB").convert("RGB", (
                     0.574, -1.430, -0.144, 255,
                    -0.426, -0.430, -0.144, 255,
                    -0.426, -1.430,  0.856, 255,
                ))
            markers += ".light-mode"
        if high_contrast:
            if image.mode == "CMYK":
                image = image.convert("RGB")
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
    inverted_pages = []
    with TemporaryDirectory(dir=output.parent) as temp_dir:
        print(f"writing {Path(temp_dir).name}/{output.name}")
        temp_pdf = Path(temp_dir) / output.name
        pdf = Canvas(str(temp_pdf), pagesize=A4, pageCompression=1)
        for page in range(1, last_page + 1):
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
            print(f"inverted pages: {format_page_ranges(inverted_pages)}")
        print(f"done {output}")


def main():
    parser = argparse.ArgumentParser(description="Build an A4 PDF from numbered EPUB scans.")
    parser.add_argument("--src", type=Path, metavar="DIR", help="Read images from DIR without fallback.")
    parser.add_argument("--image-format", metavar="FORMAT", help="Image filename extension, e.g. tiff.")
    parser.add_argument("--light-mode", action="store_true", help="Invert dark pages and rotate hue by 180 degrees.")
    parser.add_argument("--light-mode-exclude", type=make_filter_page, default="none", metavar="PAGES",
                        help="Skip inversion for these pages, e.g. 1,5,10-12.")
    parser.add_argument("--force", action="store_true", help="Replace an existing output PDF.")
    parser.add_argument("--high-contrast", action="store_true", help="Deepen dark grays and brighten light grays.")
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
