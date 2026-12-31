#!/usr/bin/env python3
"""Calibrate, straighten, crop and level timestamped book-cover scans.

Scan each cover upright with a contrasting black or white border around it.
The border can vary in brightness if the cover edges remain visible.
Interactive scan filenames identify the cover parts. The newest usable
scan for each part is used. For older, unlabeled scans, the first
full-width cover is assumed to be the front. Use --front, --back and
--spine to select specific scans by filename or timestamp.
"""

import argparse
from dataclasses import dataclass
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path.cwd() / "src"))

from epub_fxl_scanner.shared import filename_of_page, load_config


COVER_NAMES = ("front", "back", "spine")
FLAP_NAMES = ("front-flap", "back-flap")
IMAGE_SUFFIXES = {".tif", ".tiff", ".jpg", ".jpeg", ".png", ".avif"}
# 010-scan-cover.py uses 600 DPI independently of the page scanner.
COVER_SCAN_DPI = 600


def cover_part(path):
    # parse filename from bin/010-scan-cover.py
    # filename = f"{int(time.time())}-{part}.{scan_format}"
    timestamp, _, part = path.stem.partition("-")
    if timestamp.isdecimal() and part:
        return part
    return None


def matches_selection(path, part, value):
    return (value in (path.name, path.stem)
            or (part is not None and value == path.stem.partition("-")[0])
            or Path(value).resolve() == path.resolve())


def workdir_path(path):
    if path.is_absolute():
        # Resolve parent directory aliases, keeping the visible filename.
        path = path.parent.resolve() / path.name
    return Path(os.path.relpath(path))


@dataclass
class CoverScan:
    path: Path
    matrix: np.ndarray
    size: tuple[int, int]
    thumbnail: np.ndarray
    coverage: float

    @property
    def aspect(self):
        return self.size[0] / self.size[1]


def read_image(path):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"{path}: could not read image")
    return image


def side_lines_to_corners(lines):
    corners = []
    for index, (normal, offset) in enumerate(lines):
        previous, previous_offset = lines[index - 1]
        directions = np.array([previous, normal])
        if abs(np.linalg.det(directions)) < 0.8:
            return None
        corners.append(np.linalg.solve(directions, [previous_offset, offset]))
    return np.asarray(corners, dtype=np.float32)


def fit_line(points):
    vx, vy, x, y = cv2.fitLine(points.astype(np.float32), cv2.DIST_WELSCH, 0,
                              0.01, 0.01).ravel()
    normal = np.array([-vy, vx])
    return normal, normal @ [x, y]


def fit_cover_quad(contour):
    box = cv2.boxPoints(cv2.minAreaRect(contour))
    box = np.roll(box, -np.argmin(box.sum(axis=1)), axis=0)
    edges = np.roll(box, -1, axis=0) - box
    lengths = np.linalg.norm(edges, axis=1)
    width, height = lengths[:2]
    if (width < 8 or height < 30 or abs(edges[0, 1]) > width * 0.15
            or abs(edges[1, 0]) > height * 0.15):
        return None
    coverage = cv2.contourArea(contour) / (width * height)
    if coverage < 0.73:
        return None

    # Fit each edge independently so folds attached to the mask and small
    # deviations from a perfect rectangle do not set the crop.
    points = contour[:, 0] - box[:, None, :]
    directions = edges / lengths[:, None]
    lines = []
    for origin, samples, direction, length, depth in zip(
            box, points, directions, lengths, np.roll(lengths, -1)):
        normal = np.array([-direction[1], direction[0]])
        along = samples @ direction
        across = samples @ normal
        strip = max(3, min(36, depth * 0.22))
        on_side = (along > length * 0.08) & (along < length * 0.92) & (abs(across) < strip)
        if np.count_nonzero(on_side) < length * 0.25:
            return None
        lines.append(fit_line(samples[on_side] + origin))

    corners = side_lines_to_corners(lines)
    if corners is None:
        return None
    sides = np.roll(corners, -1, axis=0) - corners
    sizes = np.linalg.norm(sides, axis=1)
    if (not cv2.isContourConvex(corners) or min(sizes) < 8
            or np.any(sizes > np.roll(sizes, 2) * 1.15)
            or np.any(np.abs(sides[[0, 2], 1]) > sizes[[0, 2]] * 0.15)
            or np.any(np.abs(sides[[1, 3], 0]) > sizes[[1, 3]] * 0.15)):
        return None
    return corners, coverage


def side_samples(corners, count):
    for start, end in zip(corners, np.roll(corners, -1, axis=0)):
        edge = end - start
        inward = np.array([-edge[1], edge[0]]) / np.linalg.norm(edge)
        yield start + np.linspace(0.08, 0.92, count)[:, None] * edge, inward


def sample_across(image, points, inward, offsets):
    positions = points + np.asarray(offsets)[:, None, None] * inward
    x, y = np.round(positions).astype(int).transpose(2, 0, 1)
    return image[y.clip(0, image.shape[0] - 1), x.clip(0, image.shape[1] - 1)]


def score_quad(corners, coverage, image):
    # Reward contrast along the four sides, with a modest preference for
    # larger shapes to avoid cropping down to rectangles printed on the cover.
    scores = []
    for points, inward in side_samples(corners, 64):
        outside, inside = sample_across(image, points, inward, [-5, 5])
        contrast = np.max(np.abs(inside - outside), axis=1)
        scores.append(np.minimum(25, contrast).mean())
    area_fraction = cv2.contourArea(corners) / (image.shape[0] * image.shape[1])
    return np.mean(scores) * math.sqrt(coverage) * area_fraction ** 0.16


def refine_quad(corners, image, min_contrast):
    lines = []
    offsets = np.arange(-8, 9)
    for points, inward in side_samples(corners, 160):
        values = sample_across(image, points, inward, offsets)
        contrast = np.max(np.abs(values[4:] - values[:-4]), axis=2)
        candidates = offsets[2:-2]
        peak = np.argmax(contrast - 0.2 * abs(candidates[:, None]), axis=0)
        usable = contrast[peak, np.arange(len(points))] >= min_contrast
        if usable.mean() >= 0.45:
            samples = points + candidates[peak, None] * inward
            lines.append(fit_line(samples[usable]))
        else:
            lines.append((inward, inward @ points[0]))
    return side_lines_to_corners(lines)


def matches_spine_size(corners, expected_size):
    lengths = np.linalg.norm(np.roll(corners, -1, axis=0) - corners, axis=1)
    width, height = (lengths[:2] + lengths[2:]) / 2
    expected_width, expected_height = expected_size
    # Allow for rounded spines and approximate measurements in config.toml.
    return (0.65 * expected_width <= width <= 1.35 * expected_width
            and 0.9 * expected_height <= height <= 1.1 * expected_height)


def detect_cover(preview, expected_spine=None):
    smooth = cv2.medianBlur(preview, 5)
    color = smooth.astype(np.int16)
    chroma = cv2.cvtColor(smooth, cv2.COLOR_BGR2LAB)[:, :, 1:].astype(np.int16)
    close_kernel = np.ones((9, 9), np.uint8)
    open_kernel = np.ones((5, 5), np.uint8)
    mask_kernels = [(close_kernel, open_kernel)]
    if expected_spine is not None:
        # A smaller close leaves narrow gaps between the spine and cans.
        # A tall opening removes shorter objects where those gaps are closed.
        upright_kernel = np.ones((max(1, round(expected_spine[1] * 0.225) * 2 + 1), 1),
                                 np.uint8)
        mask_kernels = [(np.ones((3, 3), np.uint8), open_kernel),
                        (close_kernel, upright_kernel)]
    best = None
    # Chroma can separate a cover from unevenly lit fabric. Color distance
    # also uses brightness and can separate neutral artwork from the backing.
    for features, thresholds, min_contrast in (
            (chroma, (3, 5, 7, 9, 12), 3),
            (color, (14, 23, 36, 55, 80), 10)):
        border = np.concatenate((features[0], features[-1], features[:, 0], features[:, -1]))
        distance = np.max(np.abs(features - np.median(border, axis=0)), axis=2)
        for threshold in thresholds:
            foreground = (distance > threshold).astype(np.uint8)
            for closing, opening in mask_kernels:
                mask = cv2.morphologyEx(foreground, cv2.MORPH_CLOSE, closing)
                mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, opening)
                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                if expected_spine is None:
                    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]
                for contour in contours:
                    if cv2.contourArea(contour) < 300:
                        continue
                    if expected_spine is not None:
                        _, _, _, height = cv2.boundingRect(contour)
                        if height < expected_spine[1] * 0.9:
                            continue
                    fitted = fit_cover_quad(contour)
                    if fitted is None:
                        continue
                    corners, coverage = fitted
                    if expected_spine is not None and not matches_spine_size(corners, expected_spine):
                        continue
                    score = score_quad(corners, coverage, color)
                    if best is None or score > best[0]:
                        best = score, corners, coverage, features, min_contrast
    if best is None or best[0] < 2:
        return None
    _, corners, coverage, features, min_contrast = best
    refined = refine_quad(corners, features, min_contrast)
    if (refined is not None and cv2.isContourConvex(refined)
            and np.max(np.linalg.norm(refined - corners, axis=1)) <= 12
            and (expected_spine is None or matches_spine_size(refined, expected_spine))):
        corners = refined
    return corners, coverage


def opposite_edges(image, span, length):
    # Sample the central region shared by all possible placements of the
    # cover. Clip gradients so a few bright letters cannot dominate a line.
    height, width = image.shape[:2]
    margin = max(0, width - length) + 0.06 * length
    if margin >= width / 2 or span > height * 1.08:
        return None
    x = np.linspace(margin, width - margin, 160).astype(int)
    columns = image[:, x].astype(np.int16)
    gradient = np.abs(columns[2:] - columns[:-2]).max(axis=2).clip(0, 18)

    # Search near both margins for long, nearly horizontal edges. Each
    # side can have its own slope because the book may not lie flat.
    slopes = np.arange(-40, 41) / 1000
    limit = height - round(0.92 * span)
    if limit <= 0:
        return None
    positions = np.arange(limit)
    rows = np.concatenate((positions, height - 1 - positions))
    scores = []
    for slope in slopes:
        y = rows[:, None] + np.rint((x - width / 2) * slope).astype(int)
        scores.append(gradient[(y - 1).clip(0, height - 3), np.arange(len(x))].mean(axis=1))
    scores = np.asarray(scores)
    strength = scores.max(axis=0)
    # Prefer the measured separation when nearby objects also have strong edges.
    error = abs(height - 1 - positions[:, None] - positions - span) / span
    # The scanner backing should be visible just beyond the cover. This
    # distinguishes a cover edge from the near edge of a ruler beside it.
    backing = np.median(columns[[0, -1]], axis=(0, 1))
    outside = np.clip(rows + np.repeat([-12, 12], limit), 0, height - 1)
    difference = abs(np.median(columns[outside], axis=1) - backing).max(axis=1)
    first, last = (strength - np.minimum(difference / 10, 8)).reshape(2, limit)
    tilt = slopes[scores.argmax(axis=0)].reshape(2, limit)
    divergence = abs(tilt[0, :, None] - tilt[1])
    quality = first[:, None] + last - 100 * error - 250 * divergence
    i, j = np.unravel_index(quality.argmax(), quality.shape)
    if error[i, j] > 0.08 or min(first[i], last[j]) < 8:
        return None
    lines = []
    for index in (i, limit + j):
        slope = tilt.ravel()[index]
        # Center broad transitions (such as a rounded binding) between
        # nearby strong gradients instead of snapping to one extreme.
        nearby = abs(rows - rows[index]) < span * 0.02
        weights = np.maximum(strength[nearby] - 10, 0)
        center = np.average(rows[nearby], weights=weights) if weights.any() else rows[index]
        lines.append((np.array([-slope, 1]), center - slope * width / 2))
    return lines


def detect_cover_edges(preview, expected):
    top_bottom = opposite_edges(preview, expected[1], expected[0])
    left_right = opposite_edges(preview.transpose(1, 0, 2), *expected)
    if top_bottom is None or left_right is None:
        return None
    top, bottom = top_bottom
    left, right = [(normal[::-1], offset) for normal, offset in left_right]
    corners = side_lines_to_corners([top, right, bottom, left])
    if corners is None or not cv2.isContourConvex(corners):
        return None
    return corners, 1.0


def inspect_scan(path, spine_size_mm=None, cover_size_mm=None, verbose=False):
    image = read_image(path)
    scale = min(1.0, 1600 / max(image.shape[:2]))
    preview = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    detected = detect_cover(preview)
    if verbose:
        print(f"{path}: contour corners in preview pixels: "
              f"{None if detected is None else detected[0].round().astype(int).tolist()}")
    if cover_size_mm is not None:
        expected = np.asarray(cover_size_mm) * (COVER_SCAN_DPI / 25.4 * scale)
        # A small rectangle printed on dark artwork can be the best contour.
        if detected is not None:
            corners = detected[0]
            lengths = np.linalg.norm(np.roll(corners, -1, axis=0) - corners, axis=1)
        if detected is None or not np.allclose(lengths, np.tile(expected, 2), rtol=0.08):
            if verbose:
                print(f"{path}: searching for edges near {cover_size_mm} mm")
            edges = detect_cover_edges(preview, expected)
            if edges is not None:
                detected = edges
            elif verbose:
                print(f"{path}: no matching edge pairs, keeping contour result")
    if spine_size_mm is not None:
        expected_spine = np.asarray(spine_size_mm) * (COVER_SCAN_DPI / 25.4 * scale)
        if detected is None or not matches_spine_size(detected[0], expected_spine):
            detected = detect_cover(preview, expected_spine)
    if detected is None:
        raise ValueError(f"{path}: could not find an upright cover with four detectable edges")
    corners, coverage = detected
    lengths = np.linalg.norm(np.roll(corners, -1, axis=0) - corners, axis=1)
    width, height = (lengths[:2] + lengths[2:]) / 2

    # Keep the fitted edges just outside the cropped image to exclude the
    # scanner backing. Use the same geometry for the full scan and thumbnail.
    inset = min(2, width / 10, height / 10) / scale
    size = (round(width / scale - 2 * inset), round(height / scale - 2 * inset))
    left, top = -inset - 0.5, -inset - 0.5
    right, bottom = size[0] + inset - 0.5, size[1] + inset - 0.5
    target = np.float32([[left, top], [right, top], [right, bottom], [left, bottom]])
    source = (corners + 0.5) / scale - 0.5
    if verbose:
        print(f"{path}: source corners (TL, TR, BR, BL) {source.round().astype(int).tolist()}, "
              f"crop {size[0]}x{size[1]} px", flush=True)
    matrix = cv2.getPerspectiveTransform(source.astype(np.float32), target)

    thumbnail_size = (192, 256)
    factors = np.asarray(thumbnail_size) / size
    thumbnail_target = (target + 0.5) * factors - 0.5
    thumbnail_matrix = cv2.getPerspectiveTransform(corners, thumbnail_target.astype(np.float32))
    thumbnail = cv2.warpPerspective(preview, thumbnail_matrix, thumbnail_size)
    thumbnail = cv2.resize(thumbnail, (48, 64), interpolation=cv2.INTER_AREA)
    return CoverScan(path, matrix, size, thumbnail.astype(np.int16), coverage)


def artwork_distance(first, second):
    if any(max(a, b) > min(a, b) * 1.12 for a, b in zip(first.size, second.size)):
        return math.inf
    return float(np.mean(np.abs(first.thumbnail - second.thumbnail)))


def group_scans(scans):
    groups = []
    for scan in scans:
        # Require a match with every group member to avoid joining through an outlier.
        distances = [max(artwork_distance(scan, other) for other in group) for group in groups]
        best = min(range(len(groups)), key=distances.__getitem__, default=None)
        if best is not None and distances[best] <= 16:
            groups[best].append(scan)
        else:
            groups.append([scan])
    return groups


def select_covers(groups, explicit):
    for group in groups:
        print("Similar scans:", " ".join(str(scan.path) for scan in group), flush=True)

    # All three explicit selections also resolve ambiguous similarity groups.
    if len(explicit) == 3:
        return explicit
    if len(groups) != 3:
        raise ValueError(f"found {len(groups)} similarity groups, expected 3. "
                         "Specify --front, --back and --spine to select scans directly.")

    labels = {}
    for name, scan in explicit.items():
        index = next(i for i, group in enumerate(groups) if any(s is scan for s in group))
        if index in labels:
            raise ValueError("two selected scans are in the same group. "
                             "Specify all three cover scans to override grouping.")
        labels[index] = name
    remaining = [i for i in range(len(groups)) if i not in labels]
    if "spine" not in labels.values():
        narrowest = sorted(remaining, key=lambda i: np.median([s.aspect for s in groups[i]]))
        if len(narrowest) > 1:
            narrow, wide = (np.median([s.aspect for s in groups[i]]) for i in narrowest[:2])
            if narrow > wide * 0.75:
                raise ValueError("spine group is ambiguous. Specify --spine.")
        spine = narrowest[0]
        labels[spine] = "spine"
        remaining.remove(spine)
    labels.update(zip(remaining, (name for name in COVER_NAMES if name not in labels.values())))

    selected = explicit.copy()
    for index, name in labels.items():
        if name not in selected:
            group = groups[index]
            selected[name] = min(group, key=lambda scan: (
                sum(artwork_distance(scan, other) for other in group), -scan.coverage
            ))
    return selected


def prepare_cover(scan, config, corrected):
    calibration = Path(__file__).resolve().with_name("012-fix-colors.py")
    subprocess.run([
        sys.executable, str(calibration), "--apply-calibration",
        str(config.cover_scanner_calibration_file), str(scan.path), str(corrected),
    ], check=True, stdout=subprocess.DEVNULL)
    image = cv2.warpPerspective(read_image(corrected), scan.matrix, scan.size,
                                flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if config.do_level:
        from epub_fxl_scanner.level_colors import apply_level

        image = apply_level(image, config.cover_lowthresh, config.cover_highthresh)
    return image


def write_outputs(selected, config, dst, merge_dst, page_names, force=False):
    mtimes = {name: scan.path.stat().st_mtime_ns for name, scan in selected.items()}
    mtimes["backspine"] = max(mtimes["back"], mtimes["spine"])

    def needs_update(name, output):
        return force or not output.is_file() or output.stat().st_mtime_ns < mtimes[name]

    covers = {name for name in mtimes if needs_update(name, dst / f"{name}.tiff")}
    pages = {name for name, filename in page_names.items()
             if needs_update(name, merge_dst / filename)}
    if not covers and not pages:
        print("nothing to do")
        return

    dst.mkdir(parents=True, exist_ok=True)
    merge_dst.mkdir(parents=True, exist_ok=True)
    params = [cv2.IMWRITE_TIFF_COMPRESSION, 8, cv2.IMWRITE_TIFF_RESUNIT, 2,
              cv2.IMWRITE_TIFF_XDPI, COVER_SCAN_DPI, cv2.IMWRITE_TIFF_YDPI, COVER_SCAN_DPI]
    with (TemporaryDirectory(dir=dst, prefix=".cover-") as work,
          TemporaryDirectory(dir=merge_dst, prefix=".cover-") as merge_work):
        work, merge_work = Path(work), Path(merge_work)
        outputs = []
        staged = {}
        for name in (*COVER_NAMES, *FLAP_NAMES, "backspine"):
            if name not in covers and name not in pages:
                continue
            target = dst / f"{name}.tiff"
            source = target
            image = None
            if name in covers:
                if name == "backspine":
                    back = read_image(staged.get("back", dst / "back.tiff"))
                    spine = read_image(staged.get("spine", dst / "spine.tiff"))
                    if spine.shape[0] != back.shape[0]:
                        spine = cv2.resize(spine, (spine.shape[1], back.shape[0]),
                                           interpolation=cv2.INTER_LINEAR)
                    image = np.concatenate((back, spine), axis=1)
                else:
                    scan = selected[name]
                    print(f"{name}: using {scan.path}", flush=True)
                    image = prepare_cover(scan, config, work / "calibrated.tiff")
                source = work / target.name
                if not cv2.imwrite(str(source), image, params):
                    raise OSError(f"could not write {target}")
                staged[name] = source
                outputs.append((source, target))
            if name in pages:
                page_temp = merge_work / page_names[name]
                if page_temp.suffix.lower() in (".tif", ".tiff"):
                    shutil.copyfile(source, page_temp)
                else:
                    if image is None:
                        image = read_image(source)
                    if not cv2.imwrite(str(page_temp), image, config.cv2_imwrite_params):
                        raise OSError(f"could not write {merge_dst / page_temp.name}")
                outputs.append((page_temp, merge_dst / page_temp.name))

        for temp, output in outputs:
            temp.replace(output)
            print(f"done {workdir_path(output)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", nargs="?", type=Path, default=Path("010-scan-cover"),
                        help="cover scan directory (default: %(default)s)")
    parser.add_argument("--batch", action="append", type=Path, default=[],
                        help="include an additional scan directory (repeatable)")
    parser.add_argument("--dst", type=Path, default=Path(Path(__file__).stem),
                        help="cover TIFF directory (default: %(default)s)")
    parser.add_argument("--merge-dst", type=Path, default=Path("055-merge-scans"),
                        help="numbered cover page directory (default: %(default)s)")
    parser.add_argument(
        "--force", # args.force
        action="store_true",
        help="replace existing output files",
    )
    parser.add_argument("--verbose", action="store_true",
                        help="print detection details and crop coordinates to stdout")
    for name in COVER_NAMES:
        parser.add_argument(f"--{name}", metavar="SCAN",
                            help=f"select the {name} scan by path, filename or timestamp")
    args = parser.parse_args()

    directories = {workdir_path(path) for path in [args.src, *args.batch]}
    for directory in sorted(directories):
        if not directory.is_dir():
            parser.error(f"scan directory not found: {directory}")
    if any(directory.resolve() in {args.dst.resolve(), args.merge_dst.resolve()}
           for directory in directories):
        parser.error("output directories must differ from scan directories")
    sources = {}
    for directory in sorted(directories):
        for path in sorted(directory.iterdir()):
            if (path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
                    and cover_part(path) in (None, *COVER_NAMES, *FLAP_NAMES)):
                sources.setdefault(path.resolve(), path)
    paths = sorted(sources.values(),
                   key=lambda path: (int(path.stem) if path.stem.isdecimal() else math.inf, path))
    if not paths:
        parser.error("no cover scans found")

    try:
        config = load_config()
        if config.num_pages == 0:
            raise ValueError("config.num_pages is zero. hint: update config.toml")
        page_names = {
            "front": filename_of_page(config.cover_outside_front_page, config),
            "backspine": filename_of_page(config.cover_outside_backspine_page, config),
        }
        if page_names["front"] == page_names["backspine"]:
            raise ValueError("front and back cover page numbers must differ")

        parts = {path: cover_part(path) for path in paths}
        flaps = set(parts.values()).intersection(FLAP_NAMES)
        outputs = [args.dst / f"{name}.tiff" for name in (*COVER_NAMES, "backspine", *flaps)]
        outputs.extend(args.merge_dst / filename for filename in page_names.values())
        newest_scan = max(path.stat().st_mtime_ns for path in paths)
        if not args.force and all(path.is_file() and path.stat().st_mtime_ns >= newest_scan for path in outputs):
            print("nothing to do")
            return

        selections = {
            name: {path for path in paths if matches_selection(path, parts[path], value)}
            for name in COVER_NAMES if (value := getattr(args, name)) is not None
        }
        spine_size = (getattr(config, "book_depth_mm", None), config.book_height_mm)
        if not all(value and math.isfinite(value) and value > 0 for value in spine_size):
            spine_size = None

        cover_size = (getattr(config, "book_width_mm", None), config.book_height_mm)
        if not all(value and math.isfinite(value) and value > 0 for value in cover_size):
            cover_size = None
        scans = []
        for path in paths:
            is_spine = (path in selections.get("spine", ())
                        or (parts[path] == "spine" and path not in selections.get("front", ())
                            and path not in selections.get("back", ())))
            try:
                is_cover = parts[path] in ("front", "back") or any(
                    path in selections.get(name, ()) for name in ("front", "back"))
                scans.append(inspect_scan(path, spine_size if is_spine else None,
                                          cover_size if is_cover and not is_spine else None,
                                          args.verbose))
            except ValueError as error:
                print(f"Skipping {error}", file=sys.stderr)

        explicit = {}
        for name, matching_paths in selections.items():
            matches = [scan for scan in scans if scan.path in matching_paths]
            if len(matches) != 1:
                raise ValueError(f"--{name} must identify exactly one usable scan: "
                                 f"{getattr(args, name)}")
            explicit[name] = matches[0]
        if len({scan.path for scan in explicit.values()}) != len(explicit):
            raise ValueError("each cover must use a different scan")

        labeled = {}
        explicit_paths = {scan.path for scan in explicit.values()}
        for scan in sorted((scan for scan in scans if parts[scan.path] is not None),
                           key=lambda scan: int(scan.path.stem.partition("-")[0]),
                           reverse=True):
            if scan.path not in explicit_paths:
                labeled.setdefault(parts[scan.path], scan)

        selected = {name: explicit.get(name, labeled.get(name)) for name in COVER_NAMES
                    if name in explicit or name in labeled}
        if len(selected) != len(COVER_NAMES):
            candidates = [scan for scan in scans if parts[scan.path] is None
                          or any(scan is chosen for chosen in selected.values())]
            selected = select_covers(group_scans(candidates), selected)
        for name in FLAP_NAMES:
            if name in labeled:
                selected[name] = labeled[name]
            elif name in flaps:
                raise ValueError(f"no usable scan for the {name}")
        write_outputs(selected, config, args.dst, args.merge_dst, page_names, args.force)
    except (ValueError, OSError, subprocess.CalledProcessError, cv2.error) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
