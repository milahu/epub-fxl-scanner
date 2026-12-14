#!/usr/bin/env python3

import argparse
import shlex
import subprocess
import time
from pathlib import Path


# TODO move config to config.toml
# scan_format, scan_resolution, scan_mode

# JPEG: compressed, lossy
# scan_format = "jpg"

# TIFF: uncompressed, lossless
scan_format = "tiff"

scan_resolution = 600

scan_mode = "Color"


COVER_COMMANDS = {
    "bb": "back-flap",
    "b2": "back-flap",
    "b": "back",
    "s": "spine",
    "f": "front",
    "ff": "front-flap",
    "f2": "front-flap",
    "x": "extra",
}


def scan_page(scanner_name, dst, part=None):
    if part is None:
        filename = f"{int(time.time())}.{scan_format}"
    else:
        # NOTE this filename will be parsed by bin/016-process-cover.py
        filename = f"{int(time.time())}-{part}.{scan_format}"
    output_file = dst / filename

    scanimage_scan_format = scan_format
    if scanimage_scan_format == "jpg":
        # scanimage expects "jpeg"
        scanimage_scan_format = "jpeg"

    cmd = [
        "scanimage",
        f"--device-name={scanner_name}",
        f"--resolution={scan_resolution}",
        f"--format={scanimage_scan_format}",
        f"--mode={scan_mode}",
        f"--output-file={output_file}",
        "--progress",
    ]

    print("+", shlex.join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    print(f"Saved {output_file}")


def scan_interactively(scanner_name, dst):
    import readline  # Enables line editing and command history for input().

    print("bb/b2: back flap, b: back, s: spine, f: front, ff/f2: front flap, x: extra")
    print("Enter a custom part name for manual processing.")
    print("Enter repeats the last command. Ctrl-C clears the input. Ctrl-D exits.")
    last_part = None
    while True:
        prompt = f"Cover [{last_part}]: " if last_part else "Cover: "
        try:
            command = input(prompt).strip()
        except KeyboardInterrupt:
            print()
            continue
        except EOFError:
            print()
            return

        if "/" in command or "\x00" in command:
            print("A cover part name cannot contain a slash or NUL character.")
            continue

        part = COVER_COMMANDS.get(command.lower(), command) if command else last_part
        if part is None:
            print("Enter a cover command first.")
            continue

        scan_page(scanner_name, dst, part)
        last_part = part


def main():
    parser = argparse.ArgumentParser(
        description="Scan book covers. Run scanimage -L to find your scanner name."
    )
    parser.add_argument("scanner_name")
    parser.add_argument("--single", action="store_true", help="scan one page without prompting")
    args = parser.parse_args()

    dst = Path(Path(__file__).stem)
    dst.mkdir(parents=True, exist_ok=True)
    if args.single:
        scan_page(args.scanner_name, dst)
    else:
        scan_interactively(args.scanner_name, dst)
    print("After scanning all covers, run bin/016-process-cover.py")


if __name__ == "__main__":
    main()
