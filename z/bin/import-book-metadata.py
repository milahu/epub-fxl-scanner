#!/usr/bin/env python3
"""Import Amazon book metadata into the current project's config.toml."""

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from epub_fxl_scanner.metadata import amazon_metadata, update_config
from epub_fxl_scanner.shared import load_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?",
                        help="saved HTML file, Amazon product URL, ISBN-10 or ISBN-13 "
                             "(default: isbn or asin from config.toml)")
    parser.add_argument("--domain", choices=("de", "com"), default="de",
                        help="Amazon store for ISBN and ASIN lookups (default: de)")
    args = parser.parse_args()
    try:
        source = args.source
        if source is None:
            config = load_config(strict=False)
            isbn = re.sub(r"[\s-]", "", str(getattr(config, "isbn", None) or ""))
            asin = str(getattr(config, "asin", None) or "").strip()
            if isbn:
                if not re.fullmatch(r"[0-9]{9}[0-9Xx]|[0-9]{13}", isbn):
                    parser.error("Invalid ISBN in config.toml")
                source = isbn
            elif asin:
                if not re.fullmatch(r"[A-Za-z0-9]{10}", asin):
                    parser.error("Invalid ASIN in config.toml")
                source = f"https://www.amazon.{args.domain}/dp/{asin}"
            else:
                parser.error("Provide a source or set isbn or asin in config.toml")
        metadata = amazon_metadata(source, args.domain)
        update_config(metadata)
    except subprocess.CalledProcessError:
        sys.exit(1)  # Calibre already printed the error.
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Imported {metadata['title']} into config.toml")


if __name__ == "__main__":
    main()
