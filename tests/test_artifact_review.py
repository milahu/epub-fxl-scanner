import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import cv2
import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from epub_fxl_scanner.artifact_review import Review, read_strip, trash_files


def run(paths):
    pages = [int(p.stem) for p in paths]
    return SimpleNamespace(
        filenames=paths, pages=pages, median_x=15,
        detections=[dict(filename=p, page_num=int(p.stem), x_start=15,
                         x_end=15, recovered=i == 1) for i, p in enumerate(paths)],
    )


class ReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.paths = [Path(directory.name) / f"{n:03}.tiff" for n in range(1, 82, 2)]
        image = np.full((1500, 40, 3), 255, np.uint8)
        image[1200:, 15] = (0, 0, 255)
        for path in self.paths:
            cv2.imwrite(str(path), image)

    def test_strip(self):
        strip = read_strip(self.paths[0], 15, 16)
        self.assertEqual((strip.width(), strip.height()), (21, 1500))
        self.assertEqual(strip.pixelColor(10, 1250).name(), "#ff0000")
        self.assertEqual(read_strip(self.paths[0], 0, 1).width(), 11)

    def test_review(self):
        a, b, c = self.paths[:3]
        window = Review([run(self.paths), run([a, b]), run([b, c])])
        window.show()
        QTest.qWaitForWindowExposed(window)
        for _ in range(100):
            QTest.qWait(10)
            if window.strips.images:
                break
        strips = window.strips
        QTest.keyClick(strips, Qt.Key_Right)
        QTest.keyClick(strips, Qt.Key_Down)
        self.assertGreater(strips.horizontalScrollBar().value(), 0)
        self.assertGreater(strips.verticalScrollBar().value(), 0)
        before = strips.horizontalScrollBar().value()
        wheel = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, -120),
                            Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)
        QApplication.sendEvent(strips.viewport(), wheel)
        self.assertGreater(strips.horizontalScrollBar().value(), before)
        QTest.keyClick(strips, Qt.Key_B)
        QTest.keyClick(strips, Qt.Key_P)
        QTest.keyClick(strips, Qt.Key_G)
        self.assertEqual(window.index, 1)
        next(btn for btn in window.findChildren(QPushButton) if btn.text().startswith("Broken")).click()
        QTest.keyClick(strips, Qt.Key_G)
        self.assertEqual(window.broken_files(), {a, b})
        self.assertTrue(a.exists())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            QTest.keyClick(strips, Qt.Key_Return, Qt.ControlModifier)
        for path in (a, b):
            self.assertFalse(path.exists())
            self.assertTrue((path.parent / "trash" / path.name).exists())
        self.assertTrue(c.exists())

    def test_conflict(self):
        a, b = self.paths[:2]
        target = b.parent / "trash" / b.name
        target.parent.mkdir()
        target.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            trash_files({a, b})
        self.assertTrue(a.exists() and b.exists())
        self.assertEqual(target.read_bytes(), b"old")
