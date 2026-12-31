#!/usr/bin/env python3

from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path.cwd() / "src"))

from epub_fxl_scanner.shared import load_config


print_two_pages_per_page = True


def main():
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
        print(f"Printing {pdf} directly because two-up printing is disabled.", flush=True)
        subprocess.run([*lp, *sys.argv[2:], pdf], check=True)
        return

    print_pdf = Path(pdf).with_suffix(".with-cover.pdf")
    if print_pdf.is_file():
        print(f"Reusing existing {print_pdf}, skipping pdftk.", flush=True)
    else:
        config = load_config()
        zero_page = config.main_part_cover_page or config.main_book_cover_page
        print(
            f"Creating {print_pdf} with pdftk from {pdf}. "
            f"Prepending cover page {zero_page} so page 1 prints on the right.",
            flush=True,
        )
        subprocess.run(
            ["pdftk", pdf, "cat", str(zero_page), "1-end", "output", str(print_pdf)],
            check=True,
        )

    print(f"Sending {print_pdf} to lp with two pages per side.", flush=True)
    subprocess.run(
        [*lp, "-o", "number-up=2", *sys.argv[2:], str(print_pdf)],
        check=True,
    )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode if error.returncode > 0 else 128 - error.returncode)
    except (OSError, ValueError) as error:
        sys.exit(f"error: {error}")
