#!/usr/bin/env python3


"""
find vertical gray lines in scanned images
caused by dirt on the sensor of the document scanner
"""


import os
import re
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse
import shlex
import shutil
import json
import time

import cv2
import numpy as np
import psutil
from PIL import Image
from tqdm import tqdm

# also import files from parent dir
sys.path.insert(0, f"{os.path.dirname(os.path.dirname(__file__))}/src")

# prefer to import files from workdir
sys.path.insert(0, f"{os.getcwd()}/src")

from epub_fxl_scanner.shared import (
    load_config,
    get_page_num,
    get_image_viewer_argstr,
    compress_paths,
)

config = load_config()


INPUT_DIR = Path("040-scan-pages")

# REVIEW_DIR = Path("041-broken-scan-review")
REVIEW_DIR = Path(Path(__file__).stem + f".{int(time.time())}")

# Detection parameters
BACKGROUND_ROWS = 24
MIN_BACKGROUND_ROWS = 6
MAX_LINE_WIDTH = 4
LINE_THRESHOLD = 8

IMAGE_VIEWER = "feh"
# TODO move to config
# IMAGE_VIEWER = config.image_viewer


def read_scan(filename):
    # The scanner writes a single contiguous, uncompressed TIFF strip.
    # Map it so that finding the trailing edge only reads the last few rows
    # and the white padding. Let OpenCV decode other layouts and formats.
    try:
        with Image.open(filename) as image:
            if image.format == "TIFF" and len(image.tile) == 1:
                codec, bounds, offset, args = image.tile[0]
                if (
                    codec == "raw" and image.mode in ("RGB", "L")
                    and bounds == (0, 0, image.width, image.height)
                    and args == (image.mode, 0, 1)
                    and image.getexif().get(274, 1) == 1
                ):
                    shape = (image.height, image.width)
                    if image.mode == "RGB":
                        shape += (3,)
                    return np.memmap(filename, dtype=np.uint8, mode="r",
                                     offset=offset, shape=shape)
    except (OSError, ValueError):
        pass
    return cv2.imread(str(filename), cv2.IMREAD_GRAYSCALE)


def scanner_background(image):
    # Raw 040 scans are still in feed orientation. config.scan_top_edge
    # enters first, so the opposite book edge is always at high Y.
    # Skip solid white padding in blocks, sampling across the full width.
    end, width = image.shape[:2]
    step = max(1, width // 128)
    while end:
        start = max(0, end - 64)
        sample = image[start:end, ::step]
        rows = np.flatnonzero(np.mean(sample, axis=tuple(range(1, sample.ndim))) < 245)
        if rows.size:
            end = start + int(rows[-1]) + 1
            break
        end = start

    strip = image[max(0, end - BACKGROUND_ROWS):end]
    if len(strip) < MIN_BACKGROUND_ROWS:
        return None
    if strip.ndim == 3:
        strip = cv2.cvtColor(strip, cv2.COLOR_RGB2GRAY)

    # Stop at the page, including when a skewed corner enters the strip.
    sample = strip[:, ::step]
    gray_rows = np.mean((sample > 50) & (sample < 200), axis=1) >= 0.98
    rejected = np.flatnonzero(~gray_rows)
    if rejected.size:
        strip = strip[rejected[-1] + 1:]
    return strip if len(strip) >= MIN_BACKGROUND_ROWS else None


def make_detection(
        x_start,
        x_end,
        height_ratio,
        y_start_ratio,
        y_end_ratio,
        strength,
        # row_mask,
        # height,
    ):
    return {
        # TODO round x values?
        "x_start": x_start,
        "x_end": x_end,
        "height_ratio": float(height_ratio),
        "y_start_ratio": float(y_start_ratio),
        "y_end_ratio": float(y_end_ratio),
        "strength": float(strength),
    }


def detect_vertical_lines(image, threshold=LINE_THRESHOLD):
    strip = scanner_background(image)
    if strip is None:
        return []

    # Estimate the background separately on each row to follow the gradient
    # near the paper. A horizontal median preserves narrow lines in the
    # residual without producing artificial peaks on either side.
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(strip, ((0, 0), (6, 6)), mode="edge"), 13, axis=1
    )
    background = np.median(windows, axis=2)
    deviation = strip - background
    profile = deviation.mean(axis=0)
    candidates = np.abs(profile) > threshold
    edges = np.flatnonzero(np.diff(candidates, prepend=False, append=False))

    lines = []
    for start, end in edges.reshape(-1, 2).tolist():
        if end - start > MAX_LINE_WIDTH:
            continue
        peak = start + np.argmax(np.abs(profile[start:end]))
        # Ratios describe persistence within the exposed background only.
        mask = deviation[:, peak] * np.sign(profile[peak]) > threshold / 2
        ys = np.flatnonzero(mask)
        if mask.mean() >= 0.6:
            lines.append(make_detection(
                start, end - 1, mask.mean(), ys[0] / len(strip),
                (ys[-1] + 1) / len(strip), abs(profile[peak]),
            ))
    return lines


def detect_page(filename, threshold=LINE_THRESHOLD):
    image = read_scan(filename)
    if image is None:
        print("Cannot read:", filename)
        return []
    detections = detect_vertical_lines(image, threshold)
    for detection in detections:
        detection["page_height"] = image.shape[0]
    return detections


class ArtifactGroup:
    def __init__(self):
        self.strong_detections = []
        self.weak_detections = []

    def add_detection(self, detection):
        self.strong_detections.append(detection)

    def add_weak_detection(self, detection):
        self.weak_detections.append(detection)

    @property
    def detections(self):
        return self.strong_detections + self.weak_detections

    @property
    def pages(self):
        return [d["page_num"] for d in self.detections]

    @property
    def strong_pages(self):
        return [d["page_num"] for d in self.strong_detections]

    @property
    def filenames(self):
        return [d["filename"] for d in self.detections]

    @property
    def height_ratios(self):
        # TODO self.detections or self.strong_detections
        return [d["height_ratio"] for d in self.detections]

    @property
    def strengths(self):
        # TODO self.detections or self.strong_detections
        return [d["strength"] for d in self.detections]

    @property
    def median_x(self):
        return np.median([
            (d["x_start"] + d["x_end"]) / 2
            for d in self.strong_detections
        ])

    @property
    def confidence(self):
        # TODO self.pages or self.strong_pages
        return len(set(self.pages))

    @property
    def sorted_pages(self):
        return sorted(set(self.pages))


def add_to_groups(groups, detection, tolerance=3):
    x = (detection["x_start"] + detection["x_end"]) / 2
    for cluster in groups:
        if abs(x - cluster.median_x) <= tolerance:
            # expand existing cluster
            cluster.add_detection(detection)
            return
    # start new cluster
    # cluster = ArtifactCluster(x)
    group = ArtifactGroup()
    group.add_detection(detection)
    groups.append(group)


def consecutive_page_runs(pages):
    pages = sorted(set(pages))
    if not pages:
        return []
    runs = []
    current = [pages[0]]
    for p in pages[1:]:
        if p == current[-1] + 2:
            current.append(p)
        else:
            runs.append(current)
            current = [p]
    runs.append(current)
    return runs


def continuity_score(run):
    runs = consecutive_page_runs(run.pages)
    if not runs:
        return 0
    longest = max(
        len(r)
        for r in runs
    )
    return longest


def find_weak_scanner_artifacts(
        runs,
        all_detections,
        filename_of_page
    ):
    """
    Try to recover missing pages for known artifacts.
    """
    existing = {
        d["page_num"]
        for d in all_detections
    }

    # no. use: run.add_weak_detection(detection)
    # weak_detections = []

    for run in runs:

        # only process strong artifacts
        if not is_scanner_artifact(run):
            continue

        x = run.median_x

        pages = sorted(
            set(run.pages)
        )

        if len(pages) < 3:
            continue

        first = min(pages)
        last = max(pages)

        # expected pages for odd/even sequence
        expected = range(
            first,
            last + 1,
            2
        )

        missing = [
            p
            for p in expected
            if p not in pages
        ]
        # print(f"find_weak_scanner_artifacts: missing={missing}")

        for page_num in missing:
            filename = filename_of_page.get(page_num)
            if filename is None:
                # page_num can be out of range
                # print(f"find_weak_scanner_artifacts: no filename for missing page_num={page_num}")
                continue
            candidates = detect_page(filename, threshold=LINE_THRESHOLD / 2)
            detection = max(
                (d for d in candidates if abs((d["x_start"] + d["x_end"]) / 2 - x) <= 3),
                key=lambda d: d["strength"], default=None,
            )
            if detection is None:
                continue
            detection["page_num"] = page_num
            detection["filename"] = filename
            detection["recovered"] = True
            # add to run
            if 0:
                # no! this produces too many false positives
                # so in run, we keep only strong scanner artifacts
                run.add_detection(detection)
            else:
                run.add_weak_detection(detection)
            # weak_detections.append(detection)

    # return weak_detections


def process_one_page(filename):
    """
    Worker process function.
    Returns (page_num, detections)
    """
    page_num = get_page_num(filename)
    detections = detect_page(filename)
    for detection in detections:
        detection["page_num"] = page_num
        detection["filename"] = filename
        detection["recovered"] = False
    return page_num, detections


def process_pass(files, filename_of_page):
    groups = []
    all_detections = []

    # find groups = call detect_vertical_lines
    num_workers = psutil.cpu_count(
        logical=False
    ) or 1
    tqdm_kwargs = dict(
        total=len(files),
        ncols=80,
        unit="page",
    )
    with ProcessPoolExecutor(
        max_workers=num_workers
    ) as executor:
        results = executor.map(process_one_page, files)
        with tqdm(**tqdm_kwargs) as pbar:
            for page_num, detections in results:
                all_detections.extend(detections)
                for detection in detections:
                    add_to_groups(groups, detection)
                pbar.update(1)

    # filter groups to runs
    runs = find_scanner_artifacts(groups)

    if 1:
        # try to find weak scanner artifacts
        # which were not detected in the frist pass
        # because the sensitivity of the first pass was too low
        # FIXME this returns many false positives
        # but this is still helpful to find weak scanner artifacts
        # that affect only midtone-filled areas on pages
        # weak_detections = find_weak_scanner_artifacts(
        find_weak_scanner_artifacts(
            runs,
            all_detections,
            filename_of_page
        )
        # print(f"480: weak_detections={weak_detections}")
        # weak_pages = [
        #     detection["page_num"] for detection in weak_detections
        # ]
        # moved to print_runs

    return runs, all_detections


def get_neighbor_pages(detected_pages, radius=1):
    """
    Return missing/neighbor pages around detected pages.
    Assumes same-parity page numbering (step=2).
    """
    detected = sorted(set(detected_pages))
    if not detected:
        return []

    step = 2
    neighbors = set()

    # gaps inside detected range
    for a, b in zip(
        detected[:-1],
        detected[1:]
    ):
        p = a + step
        while p < b:
            neighbors.add(p)
            p += step

    # outside range
    first = detected[0]
    last = detected[-1]
    for i in range(1, radius + 1):
        neighbors.add(
            first - step * i
        )
        neighbors.add(
            last + step * i
        )

    # remove invalid pages
    neighbors = {
        p
        for p in neighbors
        if p > 0
    }

    # do not return pages already detected
    neighbors -= set(detected)

    return sorted(neighbors)


def print_runs(runs, filename_of_page):
    if not runs:
        print("no runs")
        return
    # strongest artifacts first
    runs.sort(
        key=lambda c: c.confidence,
        reverse=True
    )

    # print image viewer command to view all pages of this parity
    sample_page_num = get_page_num(runs[0].filenames[0])
    is_odd_pages = (sample_page_num % 2 == 1)
    filenames = []
    if is_odd_pages:
        for page, filename in filename_of_page.items():
            page_num = get_page_num(filename)
            if page_num % 2 == 1:
                filenames.append(filename)
    else:
        # even pages
        for page, filename in filename_of_page.items():
            page_num = get_page_num(filename)
            if page_num % 2 == 0:
                filenames.append(filename)
    filenames.sort()
    parity_name = "odd" if is_odd_pages else "even"
    print(f"  view all {parity_name} pages:")
    print(f"    {get_image_viewer_argstr(filenames, config)};")

    for cluster_idx, run in enumerate(runs):
        filenames = sorted(set(map(str, run.filenames)))
        data = {
            # "score": scanner_artifact_score(run),
            # "is_scanner_artifact": is_scanner_artifact(run),
            "x": float(run.median_x),
            "pages": sorted(set(run.pages)),
            # "filenames": filenames,
            "num_pages": len(set(run.pages)),
            # "height_ratio": {
            #     "min": min(run.height_ratios),
            #     "median": float(np.median(run.height_ratios)),
            #     "max": max(run.height_ratios),
            # },
            "height_ratio.min": min(run.height_ratios),
            "height_ratio.mean": float(np.mean(run.height_ratios)),
            "height_ratio.median": float(np.median(run.height_ratios)),
            "height_ratio.max": max(run.height_ratios),
            "strength.median": float(np.median(run.strengths)),
        }
        print(f"run {cluster_idx + 1}: {data}")

        if 1:
            # filenames = sorted(set(map(str, run.filenames)))
            filenames = sorted(set([
                str(d["filename"])
                for d in run.strong_detections
            ]))
            # print(f"580: filenames={filenames}")
            print("  view strong pages:")
            print(f"    {get_image_viewer_argstr(filenames, config)};")

        if 1:
            weak_pages = sorted({
                d["page_num"]
                for d in run.weak_detections
            })
            if weak_pages:
                # print(f"Recovered missing pages: {weak_pages}")
                # print(f"Found weak artifacts on pages: {weak_pages}")
                if 1:
                    weak_filenames = [
                        detection["filename"] for detection in run.weak_detections
                    ]
                    # print(f"620: weak_filenames={list(map(str, weak_filenames))}")
                    # print("  view recovered pages:")
                    # print("  view weak artifacts pages:")
                    # print(f"Found weak artifacts:")
                    print("  view weak pages:")
                    print(f"  {get_image_viewer_argstr(weak_filenames, config)};")

        if 1:
            pages = sorted(set(run.pages))
            neighbor_pages = get_neighbor_pages(pages, radius=1)
            if neighbor_pages:
                neighbor_filenames = []
                for page_num in neighbor_pages:
                    filename = filename_of_page.get(page_num)
                    if filename is None:
                        continue
                    neighbor_filenames.append(filename)
                # print(f"590: neighbor_filenames={neighbor_filenames}")
                if neighbor_filenames:
                    print("  view neighbor pages:")
                    print(f"    {get_image_viewer_argstr(neighbor_filenames, config)};")


def prepare_review_dirs(runs, filename_of_page):
    if not runs:
        print("no runs")
        return

    # print image viewer command to view all pages of this parity
    sample_page_num = get_page_num(runs[0].filenames[0])
    is_odd_pages = (sample_page_num % 2 == 1)
    parity_name = "odd" if is_odd_pages else "even"

    # strongest artifacts first
    runs.sort(
        key=lambda c: c.confidence,
        reverse=True
    )

    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    for run_idx, run in enumerate(runs, start=1):

        run_dir = REVIEW_DIR / f"{parity_name}-pages.run-{run_idx:03d}"

        # Strong detections
        # TODO rename to filepaths
        filenames = {
            # TODO rename to d["filepath"]
            Path(d["filename"])
            for d in run.strong_detections
        }

        # Weak/recovered detections
        filenames.update(
            Path(d["filename"])
            for d in run.weak_detections
        )

        # Neighbor pages, useful for manual comparison
        pages = sorted(set(run.pages))
        neighbor_pages = get_neighbor_pages(
            pages,
            radius=1,
        )

        for page_num in neighbor_pages:
            filename = filename_of_page.get(page_num)
            if filename is not None:
                filenames.add(Path(filename))

        moved_filepaths = []

        run_dir_exists = False

        for filename in sorted(filenames):

            if not filename.exists():
                continue

            if not run_dir_exists:
                run_dir.mkdir(parents=True, exist_ok=True)
                run_dir_exists = True

            destination = run_dir / filename.name

            moved_filepaths.append(destination)

            # # Copy source image into review directory.
            # shutil.copy2(filename, destination)

            # Move source image into review directory.
            # true positive matches
            # can simply be removed from the review directory
            # false positive matches
            # must be moved back to the source directory
            shutil.move(filename, destination)

        data = {
            "x": float(run.median_x),
            "pages": sorted(set(run.pages)),
            "num_pages": len(set(run.pages)),
            "strong_pages": sorted(set(run.strong_pages)),
            "weak_pages": sorted({
                d["page_num"]
                for d in run.weak_detections
            }),
            "height_ratio.min": min(run.height_ratios),
            "height_ratio.mean": float(np.mean(run.height_ratios)),
            "height_ratio.median": float(np.median(run.height_ratios)),
            "height_ratio.max": max(run.height_ratios),
            "strength.median": float(np.median(run.strengths)),
        }

        print(f"run {run_idx}: {json.dumps(data)}")

        if not moved_filepaths:
            # all files in this run were part of previous runs
            continue

        print(f"  review images:")
        print(f"    {get_image_viewer_argstr(moved_filepaths, config)};")
        print(f"  restore images:")
        print(f"    mv -t {INPUT_DIR} {compress_paths(moved_filepaths)} && rmdir {run_dir} && rmdir {REVIEW_DIR};")
        # we assume the user knows how to remove images
        # we dont print the "remove images" command here
        # so the user cannot accidentally copy-paste the "remove images" command
        # print(f"  remove images:")
        # print(f"    rm -rf {run_dir};")


def height_profile_score(run):
    pages = list(
        zip(
            run.pages,
            run.height_ratios
        )
    )
    pages.sort()
    heights = [
        h
        for _, h in pages
    ]
    if len(heights) < 3:
        return 0
    middle = heights[1:-1]
    if not middle:
        return 0
    # strong middle, weaker edges
    if (
        np.median(middle) > 0.9
        and heights[0] < 0.8
    ):
        return 20
    return 0


def is_scanner_artifact(run):
    pages = len(set(run.pages))
    height = np.median(run.height_ratios)
    longest_run = continuity_score(run)
    return (
        pages >= 3
        and longest_run >= 3
        and height >= 0.8
    )


def find_scanner_artifacts(groups):
    """
    filter groups to runs
    """
    runs = []
    for group in groups:
        runs.extend(split_runs_of_group(group))
    runs = list(filter(is_scanner_artifact, runs))
    return runs


def split_runs_of_group(group, max_page_gap=8):
    """
    Split one X-position group into continuous page runs.

    Strong detections remain strong.
    Weak detections remain weak.
    """

    detections = []

    for detection in group.strong_detections:
        detections.append((False, detection))

    for detection in group.weak_detections:
        detections.append((True, detection))

    if not detections:
        return []

    detections.sort(
        key=lambda t: t[1]["page_num"]
    )

    detection_runs = []
    current = [detections[0]]

    for is_weak, detection in detections[1:]:

        prev_page = current[-1][1]["page_num"]

        if detection["page_num"] <= prev_page + max_page_gap:
            current.append((is_weak, detection))
        else:
            detection_runs.append(current)
            current = [(is_weak, detection)]

    detection_runs.append(current)

    group_runs = []
    for detection_run in detection_runs:
        # artifact = ArtifactRun()
        artifact = ArtifactGroup()
        for is_weak, detection in detection_run:
            if is_weak:
                artifact.add_weak_detection(detection)
            else:
                artifact.add_detection(detection)
        group_runs.append(artifact)

    return group_runs


def compress_filenames(filenames):
    # compress file paths
    # a: feh 040-scan-pages/079.tiff 040-scan-pages/083.tiff
    # b: ( cd 040-scan-pages && feh 079.tiff 083.tiff; )
    files_dir = None
    parents = set()
    for filename in filenames:
        parents.add(Path(filename).parent)
    if len(parents) == 1:
        parent = parents.pop()
        if parent != Path("."):
            files_dir = parent
            filenames = list(map(lambda p: Path(Path(p).name), filenames))
    return files_dir, filenames


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--gui", action="store_true",
        help="review runs side by side and move confirmed broken scans to trash/",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--odd",
        action="store_true",
        help="process only odd pages",
    )
    group.add_argument(
        "--even",
        action="store_true",
        help="process only even pages",
    )
    # TODO implement: filter by page number
    r'''
    group.add_argument(
        "--pages",
        help="process only these pages. example: 1-10,21-30",
    )
    '''
    parser.add_argument(
        "files",
        nargs="*",
        type=Path,
        help="image files to process",
    )
    args = parser.parse_args()
    return args


def main():

    args = parse_args()

    files = args.files

    # print(f"args.files={args.files}")

    if files:
        files = list(map(Path, files))
    else:
        files = sorted(INPUT_DIR.glob(f"*.{config.scan_format}"))

    filename_of_page = {
        get_page_num(f): f
        for f in files
    }

    # print(f"files={files}")

    odd_files = []
    even_files = []

    for f in files:
        page_num = get_page_num(f)
        # print(f"f={f}  page_num={page_num}")
        if page_num % 2 == 1:
            if not args.even:
                odd_files.append(f)
            # else: process only even pages
        else:
            if not args.odd:
                even_files.append(f)
            # else: process only odd pages

    if odd_files or even_files:
        num_workers = psutil.cpu_count(logical=False) or 1
        print(f"Using {num_workers} worker processes")
    else:
        print("no input files")
        return

    review_runs = []
    for parity, inputs in (("odd", odd_files), ("even", even_files)):
        if not inputs:
            continue
        print(f"\nProcessing {parity} pages")
        runs, _ = process_pass(inputs, filename_of_page)
        if args.gui:
            review_runs.extend(sorted(runs, key=lambda run: run.confidence, reverse=True))
        else:
            prepare_review_dirs(runs, filename_of_page)

    if args.gui:
        if not review_runs:
            print("no runs")
            return
        from epub_fxl_scanner.artifact_review import review
        review(review_runs)


if __name__ == "__main__":
    main()
