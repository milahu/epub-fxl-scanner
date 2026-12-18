#!/usr/bin/env python3
"""Import Amazon book metadata into the current project's config.toml."""

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from epub_fxl_scanner.metadata import amazon_metadata, update_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="saved HTML file, Amazon product URL, ISBN-10 or ISBN-13")
    parser.add_argument("--domain", choices=("de", "com"), default="de",
                        help="Amazon store for ISBN lookups (default: de)")
    args = parser.parse_args()
    try:
        metadata = amazon_metadata(args.source, args.domain)
        update_config(metadata)
    except subprocess.CalledProcessError:
        sys.exit(1)  # Calibre already printed the error.
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Imported {metadata['title']} into config.toml")


if __name__ == "__main__":
    main()
