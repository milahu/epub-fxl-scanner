"""Live duplex scan previews. Only the GUI thread touches widgets."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import signal
import sys

import numpy as np
from PySide6.QtCore import QEventLoop, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPolygon, QTransform
from PySide6.QtWidgets import QApplication

from .zoom_canvas import BookProgressBar, ZoomCanvas


def streak_columns(rows):
    # Sample rows, retaining full horizontal resolution for single-pixel dirt.
    # Require consistent contrast on both sides to reject text and page edges.
    rows = rows.astype(np.int16, copy=False)
    center = rows[:, 5:-5]
    left = center - rows[:, :-10]
    right = center - rows[:, 10:]
    dark = (left <= -8) & (right <= -8)
    light = (left >= 8) & (right >= 8)
    return np.maximum(dark.mean(axis=0), light.mean(axis=0)) >= 0.55


def streaks(gray, image=None):
    step = max(1, len(gray) // 512)
    hits = streak_columns(gray[::step])
    if image is not None and not image.isGrayscale():
        # A red streak can have the same luminance as the surrounding paper.
        rgba = image.convertToFormat(QImage.Format_RGBA8888)
        rows = np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape(
            rgba.height(), rgba.width(), 4
        )[::step]
        redness = rows[:, :, 0].astype(np.int16) - rows[:, :, 1]
        hits |= streak_columns(redness)
    edges = np.flatnonzero(np.diff(np.r_[False, hits, False]))
    return [(5 + (a + b) / 2) / gray.shape[1]
            for a, b in edges.reshape(-1, 2) if b - a <= 8]


def preview(path, scan_top_edge="top"):
    image = QImage(str(path))
    if image.isNull():
        raise ValueError(f"Cannot read {path}")
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    pixels = np.frombuffer(gray.constBits(), dtype=np.uint8).reshape(
        gray.height(), gray.bytesPerLine()
    )
    # Ignore QImage row padding. Trim only contiguous pure-white rows at
    # the feed end, and preserve a completely blank page.
    pixels = pixels[:, :gray.width()]
    content = np.flatnonzero(pixels.min(axis=1) < 255)
    if content.size and content[-1] + 1 < image.height():
        height = int(content[-1]) + 1
        image = image.copy(0, 0, image.width(), height)
        pixels = pixels[:height]
    marks = streaks(pixels, image)
    # Only a half-turn preserves the full scanner width. Crop and detect
    # streaks in scanner coordinates before turning the preview upright.
    if scan_top_edge == "bottom":
        image = image.transformed(QTransform().rotate(180))
        marks = [1 - x for x in marks]
    return image, marks


def sheet_front(page):
    """The odd front and following even back belong to one physical sheet."""
    return page if page % 2 else page - 1


class ScanViewer(ZoomCanvas):
    loaded = Signal(int, object)
    preload_sheets = 6  # in each direction
    cache_bytes = 512 * 1024**2

    def __init__(self, num_pages=0, scan_top_edge="top"):
        super().__init__()
        self.scan_top_edge = scan_top_edge
        self.num_pages = num_pages
        self.progress = None
        if num_pages > 0:
            self.progress = BookProgressBar(self)
            self.progress.setFixedHeight(10)
            self.progress.clicked.connect(self.seek_position)
        self.paths = {}
        self.cache = {}
        self.inverted = set()
        self.pending = set()
        self.neighbors = []
        self.page_bytes = {}
        # The scan progress reader occupies one worker. Leave another free
        # for foreground requests even while a speculative read is running.
        self.pool = ThreadPoolExecutor(max_workers=3)
        self.loaded.connect(self.receive)
        self.closing = False
        self.live = True
        self.front = None
        self.displayed = ()
        self.dark_override = None
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.proc = None
        self.status = "Scanning"
        self.resize(1100, 800)
        QApplication.styleHints().colorSchemeChanged.connect(self.update)

    def monitor(self, proc, read_progress, existing, pattern, first):
        self.proc = proc
        self.paths = {int(p.stem): p for p in existing}
        self.showFullScreen()
        self.refresh()
        loop = QEventLoop()
        timer = QTimer(self)
        reader = self.pool.submit(read_progress, proc)

        def poll():
            nonlocal first
            # scanimage writes a .part file and renames it on completion.
            # Its --batch-print output can be block buffered in a pipe.
            done = reader.done()
            while (path := Path(pattern % first)).is_file():
                self.paths[first] = path
                if not self.live:
                    self.request(first)
                first += 1
                self.refresh()
            if done:
                loop.quit()

        timer.timeout.connect(poll)
        timer.start(100)
        try:
            loop.exec()
        finally:
            timer.stop()
            self.stop()
            self.proc = None
        code = reader.result()
        if self.status == "Stopping":
            self.status = "Stopped"
        else:
            self.status = "Finished" if not code else f"Scan failed ({code})"
        self.refresh()
        if self.closing:
            self.close()
        return code

    def stop(self):
        if self.proc and self.proc.poll() is None and self.status != "Stopping":
            self.status = "Stopping"
            self.proc.send_signal(signal.SIGINT)
            QTimer.singleShot(3000, self.proc.kill)
            self.refresh()

    def closeEvent(self, event):
        if self.proc is not None:
            self.closing = True
            self.stop()
            event.ignore()
            return
        self.closing = True
        self.pool.shutdown(wait=False, cancel_futures=True)
        event.accept()

    def request(self, page):
        if page in self.paths and page not in self.pending and page not in self.cache:
            self.pending.add(page)
            task = self.pool.submit(preview, self.paths[page], self.scan_top_edge)
            task.add_done_callback(lambda future: self.loaded.emit(page, future) if not future.cancelled() else None)

    def receive(self, page, future):
        self.pending.remove(page)
        if self.closing:
            return
        try:
            self.cache[page] = future.result()
        except Exception as error:
            print(error, file=sys.stderr)
            self.cache[page] = (QImage(), [])
        self.page_bytes[page] = self.cache[page][0].sizeInBytes()
        if page in self.target_pages():
            self.update_sheet()
        else:
            self.preload_nearby(self.target_pages())

    def update_sheet(self):
        # Navigation can outrun decoding. Keep painting the previous sheet
        # until every existing page in the requested sheet is ready.
        target = self.target_pages()
        # Keep a complete sheet visible until both sides of the next one
        # arrive. Show an unpaired front at startup or when the feeder stops.
        waiting_for_back = (
            self.live and self.proc is not None and len(self.displayed) == 2
            and target == (self.front,)
        )
        if not waiting_for_back and all(p in self.cache for p in target):
            self.displayed = target
            if self.progress and target:
                self.progress.set_position(max(target) / self.num_pages)

        self.preload_nearby(target)
        self.update()

    def preload_nearby(self, target):
        # Reserve the visible and incoming sheets, then keep the closest
        # complete neighbors that fit. Stop at the first over-budget sheet
        # so a large scan cannot cause repeated reads and evictions.
        keep = set(self.displayed).union(target)
        remaining = self.cache_bytes - sum(
            self.page_bytes.get(p, 0) for p in keep
        )
        next_page = None
        for pages in self.neighbors:
            remaining -= sum(self.page_bytes.get(p, 0) for p in pages if p not in keep)
            if remaining < 0:
                break
            keep.update(pages)
            if next_page is None:
                next_page = next((p for p in pages if p not in self.cache), None)

        for page in self.cache.keys() - keep:
            del self.cache[page]
            self.inverted.discard(page)

        # Re-evaluate the next read after each completion instead of queuing
        # obsolete work when the user jumps to a different part of the book.
        if next_page is not None and not self.pending and not self.closing:
            self.request(next_page)

    def nearby_sheets(self):
        sheets = sorted({sheet_front(p) for p in self.paths})
        center = sheets.index(self.front)
        for distance in range(1, self.preload_sheets + 1):
            for index in (center - distance, center + distance):
                if 0 <= index < len(sheets):
                    front = sheets[index]
                    yield tuple(p for p in (front, front + 1) if p in self.paths)

    def target_pages(self):
        return tuple(p for p in (self.front, self.front + 1) if p in self.paths)

    def refresh(self):
        if self.live and self.paths:
            self.front = sheet_front(max(self.paths))
        if self.front is not None:
            self.neighbors = list(self.nearby_sheets())
            for page in self.target_pages():
                self.request(page)
            self.update_sheet()
        else:
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.progress:
            height = self.progress.height()
            self.progress.setGeometry(0, self.height() - height, self.width(), height)

    def seek_position(self, position):
        if self.paths:
            page = 1 + round(position * (self.num_pages - 1))
            nearest = min(self.paths, key=lambda p: (abs(p - page), p))
            self.front = sheet_front(nearest)
            self.live = False
            self.refresh()

    def seek(self, step):
        sheets = sorted({sheet_front(p) for p in self.paths})
        if sheets:
            index = sheets.index(self.front) + step
            if 0 <= index < len(sheets):
                self.live = False
                self.front = sheets[index]
                self.refresh()

    def keyPressEvent(self, event):
        key = event.key()
        if self.handle_zoom_key(event):
            return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self.fit_pages()
        elif key == Qt.Key_L:
            self.dark_override = not self.is_dark_mode()
            self.update()
        elif key == Qt.Key_Q:
            self.close()
        elif key == Qt.Key_F:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()
        elif key == Qt.Key_Escape:
            if self.proc is None:
                self.close()
            else:
                self.stop()
        elif key == Qt.Key_Space:
            self.live = True
            self.refresh()
        elif key in (Qt.Key_Left, Qt.Key_Right):
            self.seek(-1 if key == Qt.Key_Left else 1)
        else:
            super().keyPressEvent(event)

    def is_dark_mode(self):
        if self.dark_override is not None:
            return self.dark_override
        scheme = QApplication.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Unknown:
            return self.palette().window().color().lightness() < 128
        return scheme == Qt.ColorScheme.Dark

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        dark = self.is_dark_mode()
        shade = 13 if dark else 242
        painter.fillRect(self.rect(), QColor(shade, shade, shade))
        painter.setPen(Qt.white if dark else Qt.black)
        mode = "Live" if self.live else "Review"
        self.setWindowTitle(f"{self.status} — {len(self.paths)} pages — {mode}")
        painter.drawText(0, 0, self.width(), 28, Qt.AlignCenter,
                         f"{self.status}   ·   {mode}   ·   ← → Review    Space Live    L Theme    F Fullscreen    Esc Stop    Q Quit")
        for page in self.displayed:
            self.draw_page(painter, page, dark)

    def page_area(self, page):
        # Keep scanner columns horizontal across the screen. Each landscape
        # slot shows a full-width strip centered along the feed direction.
        area = QRectF(self.rect()).adjusted(0, 28, 0, -28)
        if self.width() > self.height():
            area.setHeight(area.height() / 2)
            if page % 2 == 0:
                area.translate(0, area.height())
        else:
            area.setWidth(area.width() / 2)
            if page % 2:
                area.translate(area.width(), 0)
        return area

    def zoom_center(self, anchor):
        # The two strips share pan and scale, each around its own center.
        if self.width() > self.height():
            side = int(anchor.y() < self.height() / 2)
        else:
            side = int(anchor.x() >= self.width() / 2)
        return self.page_area(side).adjusted(16, 38, -16, -2).center()

    def draw_page(self, painter, page, dark):
        area = self.page_area(page)
        viewport = area.adjusted(16, 38, -16, -2)
        if viewport.isEmpty():
            return
        image, marks = self.cache[page]
        label = str(page) if not image.isNull() else f"{page}   Preview unavailable"
        painter.drawText(QRectF(area.x(), area.y(), area.width(), 34), Qt.AlignCenter, label)
        if image.isNull():
            return
        scale = viewport.width() * self.zoom / image.width()
        rect = QRectF(0, 0, image.width() * scale, image.height() * scale)
        rect.moveCenter(viewport.center() + self.pan)
        if dark != (page in self.inverted):
            image.invertPixels()
            self.inverted.symmetric_difference_update({page})
        painter.save()
        painter.setClipRect(viewport)
        painter.drawImage(rect, image)
        painter.restore()

        painter.save()
        painter.setClipRect(area)
        painter.setPen(Qt.NoPen)
        painter.setBrush(Qt.red)
        for pos in marks:
            x = rect.left() + pos * rect.width()
            if viewport.left() <= x <= viewport.right():
                painter.save()
                painter.translate(x, max(viewport.top(), rect.top()))
                painter.drawPolygon(QPolygon([QPoint(x, y) for x, y in (
                    (0, -1), (-13, -19), (-5, -19), (-5, -36),
                    (5, -36), (5, -19), (13, -19)
                )]))
                painter.restore()
        painter.restore()
