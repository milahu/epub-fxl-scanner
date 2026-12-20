import runpy
import unittest
from pathlib import Path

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
