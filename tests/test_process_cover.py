import os
import runpy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
cover = runpy.run_path(str(ROOT / "bin/016-process-cover.py"))


class ProcessCoverTest(unittest.TestCase):
    def test_ruler_beside_dark_cover(self):
        image = np.full((800, 600, 3), 24, np.uint8)
        corners = np.int32([[25, 30], [505, 26], [512, 706], [32, 710]])
        cv2.fillConvexPoly(image, corners, (43, 43, 43))
        cv2.rectangle(image, (525, 0), (575, 660), (210, 210, 210), -1)
        detected, _ = cover["detect_cover_edges"](image, (490, 680))
        np.testing.assert_allclose(detected, corners, atol=4)

    def test_local_cover_scans(self):
        scans = {
            "1797599835-front.tiff": [[236, 225], [4364, 191], [4412, 5966], [265, 5994]],
            "1797600346-back.tiff": [[145, 202], [4257, 171], [4300, 5936], [203, 5979]],
        }
        for filename, corners in scans.items():
            with self.subTest(filename=filename):
                path = ROOT / "010-scan-cover" / filename
                if not path.exists():
                    self.skipTest("local cover scan unavailable")
                scan = cover["inspect_scan"](path, cover_size_mm=(178, 244))
                width, height = scan.size
                crop = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
                source = cv2.perspectiveTransform(crop[None], np.linalg.inv(scan.matrix))
                # Allow for the inset applied to exclude the scanner backing.
                np.testing.assert_allclose(source[0], corners, atol=25)

    def test_incremental_outputs(self):
        write = cover["write_outputs"]
        image = np.zeros((10, 8, 3), np.uint8)
        with TemporaryDirectory() as directory, patch.dict(
                write.__globals__, prepare_cover=lambda *args: image):
            root = Path(directory)
            dst, merge = root / "covers", root / "pages"
            selected = {}
            for name in (*cover["COVER_NAMES"], "front-flap"):
                path = root / f"{name}.png"
                path.touch()
                os.utime(path, (10, 10))
                selected[name] = SimpleNamespace(path=path)
            pages = {"front": "1.tiff", "backspine": "2.png"}
            args = selected, SimpleNamespace(cv2_imwrite_params=[]), dst, merge, pages
            write(*args)
            outputs = set(dst.iterdir()) | set(merge.iterdir())
            self.assertEqual(len(outputs), 7)
            for path in outputs:
                os.utime(path, (10, 10))
            os.utime(selected["spine"].path, (20, 20))
            write(*args)
            self.assertEqual({p for p in outputs if p.stat().st_mtime > 10},
                             {dst / "spine.tiff", dst / "backspine.tiff", merge / "2.png"})
            front_page = merge / "1.tiff"
            front_page.unlink()
            write(*args)
            self.assertEqual(front_page.read_bytes(), (dst / "front.tiff").read_bytes())
            self.assertEqual((dst / "front.tiff").stat().st_mtime, 10)
            write(*args, force=True)
            self.assertTrue(all(p.stat().st_mtime > 20 for p in outputs))
