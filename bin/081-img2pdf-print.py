#!/usr/bin/env python3

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path.cwd() / "src"))

from epub_fxl_scanner.shared import load_config


print_two_pages_per_page = True


def main():
    config = load_config()
    # pdf = "080-img2pdf.pdf"
    # get PDF path from first CLI argument
    pdf = sys.argv[1]
    binding_edge = "short" if print_two_pages_per_page else "long"
    lp = [
        "lp",
        "-o", f"sides=two-sided-{binding_edge}-edge",
        "-o", "media=A4",
        "-o", "print-quality=best",
        "-o", "fit-to-page", # fit to paper = no margin
    ]

    if not print_two_pages_per_page:
        subprocess.run([*lp, *sys.argv[2:], pdf], check=True)
        return

    # the page before page one is page zero
    zero_page = (
        config.main_part_cover_page
        or
        config.main_book_cover_page
    )
    print(f"zero_page: {zero_page}")

    # Put page 1 on the right, with the cover to its left.
    with TemporaryDirectory() as temp_dir:
        print_pdf = str(Path(temp_dir) / "081-img2pdf-print.with-cover.pdf")
        subprocess.run(
            ["pdftk", pdf, "cat", str(zero_page), "1-end", "output", print_pdf],
            check=True,
        )
        subprocess.run(
            [*lp, "-o", "number-up=2", *sys.argv[2:], print_pdf],
            check=True,
        )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode if error.returncode > 0 else 128 - error.returncode)
    except (OSError, ValueError) as error:
        sys.exit(f"error: {error}")
