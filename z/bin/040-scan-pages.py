#!/usr/bin/env python3

# TODO use config.scan_mode_color only for config.color_pages
# scan_mode_grayscale = "True Gray"
# scan_mode_color = "24bit Color[Fast]"
# scan config.color_pages with scan_mode = config.scan_mode_color
# scan all other pages with scan_mode = config.scan_mode_grayscale
# why: scan faster
# color scans are 3 times slower than grayscale scans
# so scanning the whole book in color
# for just a few color pages is a waste of time

import os
import sys
import argparse
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from tqdm import tqdm

# also import files from parent dir
sys.path.insert(0, f"{os.path.dirname(os.path.dirname(__file__))}/src")

# prefer to import files from workdir
sys.path.insert(0, f"{os.getcwd()}/src")

from epub_fxl_scanner.shared import SCAN_ROTATIONS, get_image_viewer_argstr, load_config


SCAN_CONFIG_KEYS = (
    "page_width_mm",
    "page_height_mm",
    "unbinded_page_width_mm",
    "unbinded_page_width_front_top_mm",
    "unbinded_page_width_front_bottom_mm",
    "unbinded_page_width_back_top_mm",
    "unbinded_page_width_back_bottom_mm",
    "scan_mode",
    "scan_source",
    "scan_top_edge",
    "max_scan_width_mm",
    "max_scan_height_mm",
    "scan_width_mm",
    "scan_height_mm",
    "scan_margin_mm",
    "margined_scan_width_mm",
    "margined_scan_height_mm",
    "scan_resolution",
    "scan_format",
    "page_num_width",
)


def read_usb_attribute(device, attribute):
    try:
        return (device / attribute).read_text(encoding="utf-8").strip() or None
    except (OSError, UnicodeError):
        return None


def find_scanner_usb_device(scanner_name, usb_devices):
    brother = re.fullmatch(r"brother5:bus([0-9]+);dev([0-9]+)", scanner_name)
    libusb = re.fullmatch(r"[^:]+:libusb:([0-9]+):([0-9]+)", scanner_name)
    if not (brother or libusb):
        return None

    bus, number = map(int, (brother or libusb).groups())
    matches = []
    for device in usb_devices.glob(f"{bus}-*"):
        if brother:
            # brscan5 uses libusb's port number, the last hop in the sysfs path.
            # Devices on different hubs can share that number.
            if not re.fullmatch(rf"{bus}-(?:[0-9]+\.)*{number}", device.name):
                continue
            if read_usb_attribute(device, "idVendor") != "04f9":
                continue
        elif read_usb_attribute(device, "devnum") != str(number):
            continue
        matches.append(device)

    return matches[0] if len(matches) == 1 else None


def get_scanner_usb_metadata(scanner_name, usb_devices=Path("/sys/bus/usb/devices")):
    device = find_scanner_usb_device(scanner_name, usb_devices)
    metadata = {
        "scanner_manufacturer": None,
        "scanner_model": None,
        "scanner_usb_id": None,
        "scanner_serial": None,
    }
    if device is not None:
        vendor = read_usb_attribute(device, "idVendor")
        product = read_usb_attribute(device, "idProduct")
        metadata.update(
            scanner_manufacturer=read_usb_attribute(device, "manufacturer"),
            scanner_model=read_usb_attribute(device, "product"),
            scanner_usb_id=f"{vendor}:{product}" if vendor and product else None,
            scanner_serial=read_usb_attribute(device, "serial"),
        )
    return metadata


SCAN_TIMESTAMP_FORMAT = "%Y%m%dT%H%M%SZ%z"
SCANIMAGE_STATUS = re.compile(
    r"Scanning (?:infinity|[0-9]+) pages?, incrementing by [0-9]+, numbering from [0-9]+"
    r"|Scanning page [0-9]+"
    r"|Scanned page [0-9]+\. \(scanner status = 5\)"
    # The batch summary can count the final attempt to read an empty feeder.
    r"|Batch terminated, [0-9]+ pages? scanned"
)


def find_last_scan():
    prefix = f"{Path(__file__).stem}."
    scans = []
    for batch in Path.cwd().glob(f"{prefix}*"):
        if not batch.is_dir():
            continue
        try:
            timestamp = datetime.strptime(batch.name.removeprefix(prefix), SCAN_TIMESTAMP_FORMAT)
        except ValueError:
            continue
        scans.append((timestamp, Path(batch.name)))
    return max(scans)[1] if scans else None


def get_scanned_files(batch, scan_format):
    return sorted(
        path for path in batch.glob(f"*.{scan_format}")
        if path.is_file() and re.fullmatch(r"[0-9]+", path.stem)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "scanner_name",
        help=(
            "your scanner name from 'scanimage -L'."
            " example: 'brother5:bus1;dev4'"
        )
    )
    parser.add_argument(
        "first_page",
        type=int,
        nargs="?",
        help=(
            "the first page number of this batch of pages."
            " most books start with page number 1."
        )
    )
    parser.add_argument(
        "--continue",
        dest="continue_scan",
        action="store_true",
        help="resume the latest incomplete scan at the next page",
    )
    parser.add_argument(
        "--scan-top-edge",
        metavar="EDGE",
        choices=SCAN_ROTATIONS,
        help="physical edge fed into the scanner first (%(choices)s)",
    )
    parser.add_argument("--gui", action="store_true", help="show the live scan viewer")
    args = parser.parse_args()

    assert args.scanner_name.strip(), "error: empty scanner name"

    if not args.continue_scan and args.first_page is None:
        parser.error("first_page is required for a new scan")

    config = load_config(scan_top_edge=args.scan_top_edge)
    for key in (
        "page_width_mm",
        "page_height_mm",
        "unbinded_page_width_mm",
        "scan_resolution",
        "margined_scan_width_mm",
        "margined_scan_height_mm",
    ):
        value = getattr(config, key)
        if value <= 0:
            parser.error(f"config.{key} must be positive (got {value})")
    if config.num_pages < 0:
        parser.error(f"config.num_pages cannot be negative (got {config.num_pages})")
    if args.continue_scan and config.num_pages == 0:
        parser.error("--continue requires a positive config.num_pages")

    scan_config = {
        key: getattr(config, key)
        for key in SCAN_CONFIG_KEYS
        if hasattr(config, key)
    }

    viewer = None
    if args.gui:
        from epub_fxl_scanner.scan_viewer import ScanViewer
        from PySide6.QtWidgets import QApplication

        app = QApplication(sys.argv[:1])
        viewer = ScanViewer(config.num_pages, config.scan_top_edge)

    first_page = args.first_page
    existing_scans = set()
    if args.continue_scan:
        batch = find_last_scan()
        if batch is None:
            parser.error("no previous scan found")
        metadata_path = batch / "scan_config.json"
        if not metadata_path.exists():
            metadata_path = batch / "config.json"
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            parser.error(f"cannot read {metadata_path}: {error}")
        if not isinstance(metadata, dict) or type(metadata.get("first_page")) is not int:
            parser.error(f"invalid scan metadata in {metadata_path}")
        saved_config = {key: metadata[key] for key in SCAN_CONFIG_KEYS if key in metadata}
        if saved_config != scan_config:
            parser.error(f"current scan settings differ from {metadata_path}")

        existing_scans = set(get_scanned_files(batch, config.scan_format))
        scanned_pages = {int(path.stem) for path in existing_scans}
        if len(scanned_pages) >= config.num_pages:
            parser.error(f"{batch} already contains {len(scanned_pages)} scanned pages")
        first_page = max(scanned_pages, default=metadata["first_page"] - 1) + 1
        if args.first_page is not None and args.first_page != first_page:
            parser.error(f"--continue must start at page {first_page}")
    else:
        timestamp = datetime.now().astimezone().strftime(SCAN_TIMESTAMP_FORMAT)
        batch = Path(f"{Path(__file__).stem}.{timestamp}")
        batch.mkdir()
    metadata_path = batch / "scan_config.json"
    page_num_fmt = f"%0{config.page_num_width}d"
    batch_pattern = str(batch / (page_num_fmt + "." + config.scan_format))

    if config.num_pages == 0:
        print("note: config.num_pages is zero")

    scanimage_scan_format = config.scan_format
    if scanimage_scan_format == "jpg":
        # scanimage expects "jpeg"
        scanimage_scan_format = "jpeg"

    cmd = [
        "scanimage",
        f"--device-name={args.scanner_name}",
        f"--resolution={config.scan_resolution}",
        f"--format={scanimage_scan_format}",
        f"--mode={config.scan_mode}",
        f"--source={config.scan_source}",
        "--MultifeedDetection=yes",
        "--SkipBlankPage=no",
        "--AutoDocumentSize=no",
        "--AutoDeskew=no",
        "-x", str(config.margined_scan_width_mm),
        "-y", str(config.margined_scan_height_mm),
        f"--batch={batch_pattern}",
        "--batch-print",
        f"--batch-start={first_page}",
    ]

    if not args.continue_scan:
        metadata = scan_config
        metadata.update(get_scanner_usb_metadata(args.scanner_name))
        metadata.update(first_page=first_page, cmd=cmd, returncode=None)

    print(f"scanning from page {first_page}", flush=True)
    next_page = first_page
    tqdm_kwargs = dict(
        total=config.num_pages,
        initial=first_page,
        ncols=80,
        unit="page",
    )
    popen_kwargs = dict(
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    def read_progress(proc):
        nonlocal next_page
        with tqdm(**tqdm_kwargs) as progress:
            for line in proc.stdout:
                message = line.rstrip("\n")
                if message == batch_pattern % next_page:
                    progress.update()
                    next_page += 1
                elif not SCANIMAGE_STATUS.fullmatch(message):
                    progress.write(message, file=sys.stderr)
        return proc.wait()

    try:
        with subprocess.Popen(cmd, **popen_kwargs) as proc:
            if viewer is None:
                returncode = read_progress(proc)
            else:
                returncode = viewer.monitor(proc, read_progress, existing_scans, batch_pattern, first_page)
        if not args.continue_scan:
            metadata["returncode"] = returncode
    finally:
        scanned_files = get_scanned_files(batch, config.scan_format)
        metadata["scanned_file_count"] = len(scanned_files)
        metadata_path.write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )

    if returncode != 0:
        print(f"scanimage failed with returncode {returncode}", file=sys.stderr)

    new_scans = [path for path in scanned_files if path not in existing_scans]
    if new_scans:
        page_numbers = sorted(int(path.stem) for path in new_scans)
        if len(new_scans) == 1:
            print(f"scanned 1 page: page {page_numbers[0]}")
        else:
            print(f"scanned {len(new_scans)} pages: {page_numbers[0]} to {page_numbers[-1]}")
        print("view scanned files:")
        print(f"  {get_image_viewer_argstr(new_scans, config)}")
    else:
        print("scanned 0 pages")

    if len(scanned_files) < config.num_pages:
        print(f"todo: continue scanning pages {len(scanned_files) + 1} to {config.num_pages}")

    if viewer is not None and viewer.isVisible():
        app.exec()


if __name__ == "__main__":
    main()
