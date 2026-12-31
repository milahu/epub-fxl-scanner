from concurrent.futures import Future
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from epub_fxl_scanner.scan_viewer import ScanViewer, preview, streaks


class ScanViewerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_streak_position(self):
        gray = np.full((300, 200), 180, np.uint8)
        gray[:50, 90] = 0
        gray[:, 40] = 150
        gray[:, 120:122] = 210
        self.assertEqual(streaks(gray), [0.2025, 0.605])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "page.png"
            image = QImage(gray.data, 200, 300, 200, QImage.Format_Grayscale8)
            self.assertTrue(image.save(str(path)))
            scanned, marks = preview(path)
            self.assertEqual(scanned.size(), image.size())
            self.assertEqual(marks, [0.2025, 0.605])
            gray[240:] = 255
            gray[239, 0] = 254
            self.assertTrue(image.save(str(path)))
            cropped, marks = preview(path)
            self.assertEqual(cropped.height(), 240)
            self.assertEqual(marks, [0.2025, 0.605])
            self.assertEqual(QImage(str(path)).height(), 300)

    def test_width_preserving_rotation(self):
        gray = np.full((150, 100), 180, np.uint8)
        gray[:, 20] = 80
        gray[0, 0] = 0
        gray[120:] = 255
        with TemporaryDirectory() as directory:
            path = Path(directory) / "page.png"
            image = QImage(gray.data, 100, 150, 100, QImage.Format_Grayscale8)
            self.assertTrue(image.save(str(path)))
            for edge in ("top", "bottom", "inside", "outside"):
                with self.subTest(edge=edge):
                    page, marks = preview(path, edge)
                    self.assertEqual((page.width(), page.height()), (100, 120))
                    corner = (99, 119) if edge == "bottom" else (0, 0)
                    self.assertEqual(page.pixelColor(*corner).red(), 0)
                    self.assertAlmostEqual(marks[0], 0.795 if edge == "bottom" else 0.205)

    def test_red_streak_on_equal_brightness_background(self):
        image = QImage(100, 150, QImage.Format_RGB32)
        image.fill(Qt.gray)
        for y in range(image.height()):
            image.setPixelColor(40, y, Qt.red)
        gray = np.full((150, 100), 128, np.uint8)
        self.assertEqual(streaks(gray, image), [0.405])

    def test_resume_review_and_stop(self):
        viewer = ScanViewer()
        self.addCleanup(viewer.close)
        with TemporaryDirectory() as directory:
            pattern = directory + "/%03d.png"
            image = QImage(100, 150, QImage.Format_RGB32)
            image.fill(Qt.white)
            for page in range(1, 5):
                self.assertTrue(image.save(pattern % page))
            existing = [Path(pattern % page) for page in range(1, 4)]
            with subprocess.Popen(["sleep", "5"]) as proc:
                QTimer.singleShot(150, lambda: QTest.keyClick(viewer, Qt.Key_Escape))
                code = viewer.monitor(proc, lambda p: p.wait(), existing, pattern, 4)
            self.assertNotEqual(code, 0)
            self.assertTrue(viewer.isFullScreen())
            self.assertEqual(viewer.front, 3)
            self.assertNotIn(5, viewer.paths)
            QTest.keyClick(viewer, Qt.Key_Left)
            self.assertEqual(viewer.front, 1)
            viewer.refresh()
            self.assertEqual(viewer.front, 1)
            QTest.keyClick(viewer, Qt.Key_Space)
            self.assertEqual(viewer.front, 3)
            self.assertTrue(viewer.live)

    def test_zoom_pan_and_fullscreen(self):
        viewer = ScanViewer()
        self.addCleanup(viewer.close)
        viewer.showFullScreen()
        QTest.keyClick(viewer, Qt.Key_F)
        self.assertFalse(viewer.isFullScreen())
        QTest.keyClick(viewer, Qt.Key_F)
        self.assertTrue(viewer.isFullScreen())
        center = viewer.zoom_center(QPointF(0, 0))
        anchor = center + QPointF(100, 50)
        wheel = QWheelEvent(anchor, anchor, QPoint(), QPoint(0, 120),
                            Qt.NoButton, Qt.ControlModifier, Qt.ScrollUpdate, False)
        QApplication.sendEvent(viewer, wheel)
        self.assertAlmostEqual(viewer.zoom, 1.2)
        self.assertEqual(viewer.pan, QPointF(-20, -10))
        QTest.mousePress(viewer, Qt.LeftButton, pos=QPoint(100, 100))
        QTest.mouseMove(viewer, QPoint(140, 130))
        QTest.mouseRelease(viewer, Qt.LeftButton, pos=QPoint(140, 130))
        self.assertEqual(viewer.pan, QPointF(20, 20))
        QTest.keyClick(viewer, Qt.Key_Return)
        self.assertEqual(viewer.pan, QPointF())
        self.assertEqual(viewer.zoom, 1)
        QTest.keyClick(viewer, Qt.Key_Up)
        self.assertAlmostEqual(viewer.zoom, 1.2)
        QTest.keyClick(viewer, Qt.Key_Minus, Qt.ControlModifier)
        self.assertAlmostEqual(viewer.zoom, 1)
        QTest.keyClick(viewer, Qt.Key_Down)
        QTest.mouseDClick(viewer, Qt.LeftButton)
        self.assertEqual(viewer.zoom, 1)

    def test_quit_during_scan(self):
        viewer = ScanViewer()
        self.addCleanup(viewer.close)
        with TemporaryDirectory() as directory, subprocess.Popen(["sleep", "5"]) as proc:
            QTimer.singleShot(100, lambda: QTest.keyClick(viewer, Qt.Key_Q))
            code = viewer.monitor(proc, lambda p: p.wait(), [], directory + "/%03d.png", 1)
        self.assertNotEqual(code, 0)
        self.assertFalse(viewer.isVisible())

    def test_theme_and_spread_handoff(self):
        viewer = ScanViewer()
        self.addCleanup(viewer.close)
        viewer.resize(800, 600)

        def finish(page, shade):
            image = QImage(100, 150, QImage.Format_Grayscale8)
            image.fill(shade)
            future = Future()
            future.set_result((image, []))
            viewer.receive(page, future)

        def frame():
            image = viewer.grab().toImage()
            return tuple(image.pixelColor(x, y).red() for x, y in ((5, 150), (400, 450), (400, 150)))

        def start(page):
            viewer.paths[page] = None
            viewer.pending.add(page)
            viewer.refresh()

        viewer.proc = object()
        self.addCleanup(setattr, viewer, "proc", None)
        start(1)
        finish(1, 60)
        self.assertEqual(viewer.displayed, (1,))
        start(2)
        finish(2, 40)
        self.assertEqual(viewer.displayed, (1, 2))
        viewer.proc = None
        viewer.refresh()
        self.assertEqual(viewer.displayed, (1, 2))
        original = frame()
        self.assertEqual(original[1:], (215, 195) if viewer.is_dark_mode() else (40, 60))
        QTest.keyClick(viewer, Qt.Key_L)
        self.assertEqual(frame(), tuple(255 - value for value in original))
        QTest.keyClick(viewer, Qt.Key_L)
        self.assertEqual(frame(), original)

        viewer.proc = object()
        start(3)
        finish(3, 120)
        self.assertEqual(frame(), original)
        start(4)
        self.assertEqual(frame(), original)
        finish(4, 100)
        self.assertEqual(viewer.displayed, (3, 4))
        self.assertEqual(frame()[1:], (155, 135) if viewer.is_dark_mode() else (100, 120))

        start(5)
        finish(5, 140)
        viewer.proc = None
        viewer.refresh()
        self.assertEqual(viewer.displayed, (5,))
        background, bottom, top = frame()
        self.assertEqual(bottom, background)
        self.assertNotEqual(top, background)

    def test_seek_bar_and_layout(self):
        viewer = ScanViewer(10)
        self.addCleanup(viewer.close)
        viewer.resize(900, 500)
        viewer.show()
        viewer.paths = dict.fromkeys(range(1, 7))
        viewer.cache = {p: (QImage(), []) for p in viewer.paths}
        viewer.refresh()
        self.assertEqual(viewer.progress.position, 0.6)
        self.assertLess(viewer.page_area(5).top(), viewer.page_area(6).top())
        QTest.mouseClick(viewer.progress, Qt.LeftButton, pos=QPoint(200, 5))
        self.assertFalse(viewer.live)
        self.assertEqual(viewer.displayed, (3, 4))
        self.assertEqual(viewer.progress.position, 0.4)
        QTest.mouseClick(viewer.progress, Qt.LeftButton, pos=QPoint(899, 5))
        self.assertEqual(viewer.displayed, (5, 6))
        viewer.resize(500, 900)
        self.assertLess(viewer.page_area(6).left(), viewer.page_area(5).left())
        self.assertEqual(viewer.progress.geometry().bottom(), 899)

    def test_preload_both_directions_without_rereading(self):
        viewer = ScanViewer()
        self.addCleanup(viewer.close)
        viewer.live = False
        viewer.front = 5
        with TemporaryDirectory() as directory:
            image = QImage(100, 150, QImage.Format_Grayscale8)
            for page in range(1, 11):
                path = Path(directory) / f"{page}.png"
                image.fill(page)
                self.assertTrue(image.save(str(path)))
                viewer.paths[page] = path
            viewer.refresh()
            for _ in range(200):
                if not viewer.pending:
                    break
                QTest.qWait(10)
            self.assertEqual(set(viewer.cache), set(viewer.paths))
            self.assertFalse(viewer.pending)

        # The files are gone. Each seek must still switch immediately.
        for step, front in [(-1, 3), (-1, 1), (1, 3), (1, 5), (1, 7), (1, 9)]:
            viewer.seek(step)
            self.assertEqual(viewer.displayed, (front, front + 1))
            self.assertFalse(viewer.cache[front][0].isNull())
            self.assertFalse(viewer.pending)

    def test_preload_budget_keeps_nearest_sheets(self):
        viewer = ScanViewer()
        self.addCleanup(viewer.close)
        viewer.cache_bytes = 6 * 100 * 100
        viewer.live = False
        viewer.front = 5
        for page in range(1, 11):
            viewer.paths[page] = None
            image = QImage(100, 100, QImage.Format_Grayscale8)
            viewer.cache[page] = (image, [])
            viewer.page_bytes[page] = image.sizeInBytes()
        viewer.refresh()
        self.assertEqual(set(viewer.cache), set(range(3, 9)))
        self.assertFalse(viewer.pending)
        viewer.refresh()
        self.assertFalse(viewer.pending)
