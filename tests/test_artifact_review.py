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
        image[:, 0] = 128
        image[:, 15] = (254, 255, 255)
        image[1200:, 15] = (0, 0, 255)
        for path in self.paths:
            cv2.imwrite(str(path), image)

    def test_strip(self):
        strip = read_strip(self.paths[0], 15, 16)
        self.assertEqual((strip.width(), strip.height()), (21, 1500))
        self.assertEqual(strip.pixelColor(10, 1250).name(), "#ff0000")
        self.assertEqual(read_strip(self.paths[0], 0, 1).width(), 11)

    def test_white_gaps_and_padding(self):
        image = np.full((200, 40, 3), 255, np.uint8)
        image[25, 5, 0] = 254
        image[100, 25, 2] = 254
        image[105:120] = 140
        image[140:, 0] = 0  # Outside the strip
        cv2.imwrite(str(self.paths[0]), image)
        strip = read_strip(self.paths[0], 15, 16)
        self.assertEqual(strip.height(), 41)
        self.assertEqual(strip.pixelColor(0, 10).blue(), 254)
        self.assertEqual(strip.pixelColor(20, 21).red(), 254)
        self.assertEqual(strip.pixelColor(10, 40).red(), 140)
        image[:] = 255
        cv2.imwrite(str(self.paths[0]), image)
        self.assertTrue(read_strip(self.paths[0], 15, 16).isNull())

    def test_review(self):
        a, b, c = self.paths[:3]
        window = Review([run(self.paths), run([a, b]), run([b, c])])
        window.show()
        QTest.qWaitForWindowExposed(window)
        for _ in range(100):
            QTest.qWait(10)
            if len(window.strips.images) == len(self.paths):
                break
        strips = window.strips
        self.assertEqual(strips.verticalScrollBar().maximum(), 0)
        self.assertEqual(strips.total_rows, 1500 * len(self.paths))
        for height in (420, 610):
            window.resize(900, height)
            self.app.processEvents()
            view = strips.viewport().grab().toImage()
            x = (strips.pitch - 21) // 2 + 10
            for row in range(3000):
                part, offset = divmod(row, strips.rows)
                color = view.pixelColor(x + part * strips.pitch, strips.header + offset)
                self.assertEqual(color.name(), "#ff0000" if row % 1500 >= 1200 else "#fffffe")
        QTest.keyClick(strips, Qt.Key_PageDown)
        self.assertGreater(strips.horizontalScrollBar().value(), 0)
        QTest.keyClick(strips, Qt.Key_PageUp)
        self.assertEqual(strips.horizontalScrollBar().value(), 0)
        before = strips.horizontalScrollBar().value()
        wheel = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, -120),
                            Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)
        QApplication.sendEvent(strips.viewport(), wheel)
        self.assertGreater(strips.horizontalScrollBar().value(), before)
        QTest.keyClick(strips, Qt.Key_Down)
        self.assertEqual(window.index, 1)
        QTest.keyClick(strips, Qt.Key_Right)
        self.assertEqual(window.index, 2)
        QTest.keyClick(strips, Qt.Key_Left)
        QTest.keyClick(strips, Qt.Key_Left)
        QTest.keyClick(strips, Qt.Key_Backspace)
        self.assertEqual(window.decisions[0], "Unreviewed")
        QTest.keyClick(strips, Qt.Key_Up)
        self.assertEqual(window.index, 1)
        next(btn for btn in window.findChildren(QPushButton) if btn.text().startswith("Broken")).click()
        QTest.keyClick(strips, Qt.Key_Up)
        self.assertEqual(window.broken_files(), {a, b})
        self.assertTrue(a.exists())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            QTest.keyClick(strips, Qt.Key_Return, Qt.ControlModifier)
        for path in (a, b):
            self.assertFalse(path.exists())
            self.assertTrue((path.parent / "trash" / path.name).exists())
        self.assertTrue(c.exists())

    def test_short_pages_share_column(self):
        for path in self.paths[:3]:
            cv2.imwrite(str(path), np.full((30, 40, 3), 140, np.uint8))
        window = Review([run(self.paths[:3])])
        window.resize(900, 450)
        window.show()
        QTest.qWaitForWindowExposed(window)
        strips = window.strips
        for _ in range(100):
            QTest.qWait(10)
            if len(strips.images) == 3:
                break
        self.assertEqual(strips.header, 3 * strips.line_height)
        self.assertGreater(strips.rows, 90)
        window.close()

    def test_zoom_labels_and_quit(self):
        window = Review([run(self.paths[:3])])
        window.resize(900, 450)
        window.show()
        QTest.qWaitForWindowExposed(window)
        strips = window.strips
        for _ in range(100):
            QTest.qWait(10)
            if len(strips.images) == 3:
                break
        view = strips.viewport().grab().toImage()
        def has_label(column):
            return any(view.pixelColor(x, y).name() != "#25282c"
                       for x in range(column * strips.pitch, (column + 1) * strips.pitch)
                       for y in range(strips.header))
        self.assertTrue(has_label(0))
        self.assertFalse(has_label(1))
        self.assertTrue(has_label(1500 // strips.rows))
        QTest.keyClick(strips, Qt.Key_Plus, Qt.ControlModifier)
        self.assertEqual(strips.zoom, 2)
        wheel = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, 120),
                            Qt.NoButton, Qt.ControlModifier, Qt.ScrollUpdate, False)
        QApplication.sendEvent(strips.viewport(), wheel)
        self.assertEqual(strips.zoom, 4)
        view = strips.viewport().grab().toImage()
        x = (strips.pitch - 21 * 4) // 2 + 40
        self.assertEqual([view.pixelColor(x + i, strips.header).name() for i in range(5)],
                         ["#fffffe"] * 4 + ["#ffffff"])
        QTest.keyClick(strips, Qt.Key_Minus, Qt.ControlModifier)
        self.assertEqual(strips.zoom, 2)
        QTest.keyClick(strips, Qt.Key_Q, Qt.ControlModifier)
        self.assertFalse(window.isVisible())

    def test_playback_uses_compressed_page_starts(self):
        for path in self.paths[:2]:
            image = np.full((1500, 40, 3), 255, np.uint8)
            image[:30] = 140
            cv2.imwrite(str(path), image)
        window = Review([run(self.paths)])
        window.resize(900, 450)
        window.show()
        self.addCleanup(window.close)
        QTest.qWaitForWindowExposed(window)
        strips = window.strips
        for _ in range(100):
            QTest.qWait(10)
            if len(strips.images) == len(self.paths):
                break
        strips.toggle_scroll()
        for page, start in enumerate((30, 60, 1560), 1):
            strips.advance_scroll()
            self.assertEqual(strips.playback_page, page)
            self.assertEqual(strips.horizontalScrollBar().value(),
                             start // strips.rows * strips.pitch)

    def test_pan_and_autoscroll(self):
        window = Review([run(self.paths), run(self.paths[:2])])
        window.resize(900, 450)
        window.show()
        QTest.qWaitForWindowExposed(window)
        self.addCleanup(window.close)
        strips = window.strips
        bar = strips.horizontalScrollBar()
        for _ in range(100):
            QTest.qWait(10)
            if len(strips.images) == len(self.paths):
                break
        QTest.keyClick(strips, Qt.Key_Space)
        self.assertEqual(strips.autoscroll.interval(), 200)
        strips.advance_scroll()
        self.assertEqual(bar.value(), (1500 // strips.rows) * strips.pitch)
        strips.advance_scroll()
        self.assertEqual(bar.value(), (3000 // strips.rows) * strips.pitch)
        QTest.keyClick(strips, Qt.Key_Space)
        paused = bar.value()
        QTest.qWait(60)
        self.assertEqual(bar.value(), paused)
        QTest.keyClick(strips, Qt.Key_Space)
        self.assertEqual(bar.value(), paused)
        view = strips.viewport()
        QTest.mousePress(view, Qt.LeftButton, pos=QPoint(300, 100))
        QTest.mouseMove(view, QPoint(200, 125))
        QTest.mouseRelease(view, Qt.LeftButton, pos=QPoint(200, 125))
        self.assertEqual(bar.value(), paused + 100)
        self.assertFalse(strips.autoscroll.isActive())
        bar.setValue(bar.maximum() - 1)
        strips.play_button.click()
        self.assertEqual(bar.maximum() % strips.pitch, 0)
        self.assertEqual(bar.value(), bar.maximum() - strips.pitch)
        QTest.qWait(strips.autoscroll.interval() + 100)
        self.assertEqual(bar.value(), bar.maximum())
        self.assertFalse(strips.autoscroll.isActive())
        QTest.keyClick(strips, Qt.Key_Space)
        self.assertEqual(bar.value(), 0)
        self.assertTrue(strips.autoscroll.isActive())
        QTest.keyClick(strips, Qt.Key_Right)
        self.assertFalse(strips.autoscroll.isActive())
        # A temporary right edge during loading must not stop playback.
        self.assertEqual(len(strips.images), 0)
        QTest.keyClick(strips, Qt.Key_Space)
        strips.advance_scroll()
        self.assertTrue(strips.autoscroll.isActive())
        QTest.qWait(strips.autoscroll.interval() + 100)
        self.assertFalse(strips.autoscroll.isActive())

    def test_conflict(self):
        a, b = self.paths[:2]
        target = b.parent / "trash" / b.name
        target.parent.mkdir()
        target.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            trash_files({a, b})
        self.assertTrue(a.exists() and b.exists())
        self.assertEqual(target.read_bytes(), b"old")
