#!/usr/bin/env python3
"""Whiten aged paper and remove colored ink from black-and-white book scans."""

import os
import sys
import argparse
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from fractions import Fraction
from multiprocessing import get_context
from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np
import psutil
from PIL import Image
from tqdm import tqdm

# also import files from parent dir
sys.path.insert(0, f"{os.path.dirname(os.path.dirname(__file__))}/src")

# prefer to import files from workdir
sys.path.insert(0, f"{os.getcwd()}/src")


RADIUS = 10


def remove_color(rgb):
    # Work in signed values so channel differences cannot wrap around.
    red, green, blue = np.moveaxis(rgb.astype(np.int16), -1, 0)
    brightest = np.maximum(np.maximum(red, green), blue)

    # Measure distance from neutral gray using all channels equally.
    # Allow a small color cast on the edges of printed letters. Stronger
    # saturation gets a larger correction, even for dark colored inks.
    spread = brightest - np.minimum(np.minimum(red, green), blue)
    excess = np.maximum(0, spread - 12 - brightest // 16)
    # Also measure against the warm paper tint seen through faint ink.
    # Scale the correction down toward black to avoid tinting shadows.
    channels = (red, green + brightest // 20, blue + brightest // 10)
    corrected = np.maximum.reduce(channels) - np.minimum.reduce(channels)
    excess = np.maximum(excess, corrected - 14)
    gray = brightest + 3 * excess
    gray[excess > 32] = 255

    # Stroke edges can look neutral where ink mixes with aged paper.
    # Extend the correction to nearby light pixels, protecting dark print.
    core = (excess > 17).astype(np.uint8)
    kernel = np.ones((2 * RADIUS + 1,) * 2, np.uint8)
    near_ink = cv2.dilate(core, kernel)
    gray += near_ink * np.maximum(0, gray - 95)
    return np.minimum(gray, 255).astype(np.uint8)


def threshold(value):
    try:
        level = Fraction(value)
    except (ValueError, ZeroDivisionError, OverflowError):
        raise argparse.ArgumentTypeError("expected a fraction or decimal such as 100/255 or 0.2")
    if not 0 <= level <= 1:
        raise argparse.ArgumentTypeError("threshold must be between 0 and 1")
    return level


def process_page(source, destination, levels):
    with Image.open(source) as image:
        dpi = image.info.get("dpi")
        result = Image.new("L", image.size)
        # Limit temporary array sizes on high-resolution scans.
        for top in range(0, image.height, 512):
            start = max(0, top - RADIUS)
            box = (0, start, image.width, min(top + 512 + RADIUS, image.height))
            rgb = np.asarray(image.crop(box).convert("RGB"))
            gray = remove_color(rgb)[top - start:top - start + 512]
            result.paste(Image.fromarray(levels[gray]), (0, top))

    options = {"dpi": dpi} if dpi else {}
    if destination.suffix.lower() in (".tif", ".tiff"):
        options["compression"] = "tiff_deflate"
    # A partial page must never look like a completed scan on the next run.
    with NamedTemporaryFile(dir=destination.parent, suffix=destination.suffix,
                            delete=False) as temp:
        path = Path(temp.name)
    try:
        result.save(path, **options)
        path.replace(destination)
    finally:
        path.unlink(missing_ok=True)


def init_worker():
    # Parallelize across pages, with one OpenCV thread per worker.
    cv2.setNumThreads(1)


def main():
    from epub_fxl_scanner.shared import remove_done_files

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=Path("055-merge-scans"),
                        metavar="SOURCE_DIR")
    parser.add_argument("--dst", type=Path, default=Path(Path(__file__).stem),
                        metavar="DESTINATION_DIR")
    parser.add_argument("--low-threshold", type=threshold,
                        help="black point as a fraction or decimal (default: 0.2 or 1 minus the white point)")
    parser.add_argument("--high-threshold", type=threshold,
                        help="white point as a fraction or decimal (default: 0.8 or 1 minus the black point)")
    args = parser.parse_args()

    # Mirror a single threshold around midgray. Compute the complement exactly
    # so equivalent CLI inputs produce identical cached settings.
    if args.low_threshold is None and args.high_threshold is None:
        args.low_threshold = Fraction(1, 5)
    if args.low_threshold is None:
        args.low_threshold = 1 - args.high_threshold
    if args.high_threshold is None:
        args.high_threshold = 1 - args.low_threshold
    args.low_threshold = float(args.low_threshold)
    args.high_threshold = float(args.high_threshold)
    if args.low_threshold >= args.high_threshold:
        parser.error("--low-threshold must be less than --high-threshold")

    # Stretch intermediate tones linearly, preserving antialiased letter edges.
    levels = np.interp(np.arange(256) / 255,
                       [args.low_threshold, args.high_threshold], [0, 255])
    levels = np.rint(levels).astype(np.uint8)
    if not args.src.is_dir():
        parser.error(f"Missing source directory {args.src}")
    if args.src.resolve() == args.dst.resolve():
        parser.error("Choose a destination different from the source directory")

    pages = sorted(p for p in args.src.iterdir()
                   if p.suffix.lower() in (".tif", ".tiff", ".png") and p.is_file())
    if not pages:
        parser.error(f"No TIFF or PNG scans in {args.src}")
    args.dst.mkdir(parents=True, exist_ok=True)
    # Write before processing so an interrupted run can resume using the
    # config timestamp. Keep that timestamp when the settings are unchanged.
    config_path = args.dst / "leveling-config.json"
    config = {
        "low_threshold": args.low_threshold,
        "high_threshold": args.high_threshold,
    }
    try:
        previous = json.loads(config_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        previous = None
    if previous != config:
        config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")

    changed = config_path.stat().st_mtime_ns
    pending = set(remove_done_files(pages, args.dst))
    pages = [
        p for p in pages
        if p in pending or (args.dst / p.name).stat().st_mtime_ns < changed
    ]
    if not pages:
        print("nothing to do")
        return
    num_workers = psutil.cpu_count(logical=False) or 1
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                     "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[variable] = "1"

    with (
        ProcessPoolExecutor(
            max_workers=num_workers,
            mp_context=get_context("spawn"),
            initializer=init_worker,
        ) as executor,
        tqdm(total=len(pages), unit="page", ncols=80) as progress,
    ):
        futures = [
            executor.submit(process_page, page, args.dst / page.name, levels)
            for page in pages
        ]
        try:
            for future in as_completed(futures):
                future.result()
                progress.update(1)
        except BaseException:
            executor.shutdown(cancel_futures=True)
            raise


if __name__ == "__main__":
    main()
