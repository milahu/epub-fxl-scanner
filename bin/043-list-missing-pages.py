#!/usr/bin/env python3

import os
import re
import sys
import argparse
from pathlib import Path

# also import files from parent dir
sys.path.insert(0, f"{os.path.dirname(os.path.dirname(__file__))}/src")

# prefer to import files from workdir
sys.path.insert(0, f"{os.getcwd()}/src")

from epub_fxl_scanner.shared import (
    filename_of_page,
    load_config,
    compress_paths,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "src",
        nargs="?",
        type=Path,
        help="source directory (default: all timestamped 040-scan-pages directories)",
    )
    args = parser.parse_args()

    if args.src is not None:
        if not args.src.is_dir():
            parser.error(f"not a directory: {args.src}")
        sources = [args.src]
    else:
        pattern = re.compile(r"040-scan-pages\.\d{8}T\d{6}Z[+-]\d{4}")
        sources = [
            path for path in Path.cwd().iterdir()
            if pattern.fullmatch(path.name) and path.is_dir()
        ]

    config = load_config()
    present = {
        path.name
        for source in sources
        for path in source.iterdir()
        if path.is_file()
    }
    missing = []
    for page_num in range(1, config.num_pages + 1):
        name = filename_of_page(page_num, config)
        if name not in present:
            missing.append(args.src / name if args.src is not None else Path(name))

    if not missing:
        print(
            f"all {config.num_pages} expected files are present "
            f"in {args.src or 'the scan directories'}"
        )
        return

    print(
        f"missing {len(missing)} of {config.num_pages} expected files:"
    )
    print(compress_paths(missing))


if __name__ == "__main__":
    main()
