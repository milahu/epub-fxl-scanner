"""Keyboard and mouse review of vertical scanner artifacts."""

from bisect import bisect_left
from collections import Counter
import os
import signal
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QShortcut
from PySide6.QtWidgets import (
    QAbstractScrollArea, QApplication, QHBoxLayout, QLabel, QMessageBox,
    QPushButton, QVBoxLayout, QWidget,
)


def page_columns(run):
    # Several nearby lines on one page can belong to the same run.
    columns = {}
    for d in sorted(run.detections, key=lambda d: d["page_num"]):
        path = Path(d["filename"])
        left, right = int(d["x_start"]), int(d["x_end"]) + 1
        if path in columns:
            _, start, end = columns[path]
            left, right = min(left, start), max(right, end)
        label = str(d["page_num"]) + ("*" if d["recovered"] else "")
        columns[path] = label, left, right
    return columns


def read_strip(path, left, right):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        return None
    crop = image[:, max(0, left - 10):right + 10]
    # Only skip rows that are exactly white across every channel of the strip.
    # Keep up to ten rows per gap, and none of the trailing scanner padding.
    ink = np.flatnonzero(np.any(crop != 255, axis=(1, 2)))
    if not ink.size:
        return QImage()
    crop = crop[:ink[-1] + 1]
    previous = np.full(len(crop), -1, dtype=np.intp)
    previous[ink] = ink
    keep = np.arange(len(crop)) - np.maximum.accumulate(previous) <= 10
    crop = crop[keep]
    h, w, _ = crop.shape
    return QImage(crop.data, w, h, crop.strides[0], QImage.Format_BGR888).copy()


class Strips(QAbstractScrollArea):
    """Wrap each full-resolution strip down the viewport and then to the right."""

    def __init__(self):
        super().__init__()
        self.columns = []
        self.images = []
        self.total_rows = 0
        self.pitch = 32
        self.zoom = 1
        self.zoom_label = QLabel("100%")
        self.wheel_remainder = 0
        for key in ("Ctrl++", "Ctrl+=", "Ctrl+Shift++"):
            QShortcut(key, self, activated=lambda: self.change_zoom(1))
        QShortcut("Ctrl+-", self, activated=lambda: self.change_zoom(-1))
        self.setMouseTracking(True)
        self.drag_origin = None
        self.viewport().setCursor(Qt.OpenHandCursor)
        self.page_time = 0.2
        self.playback_page = None
        self.autoscroll = QTimer(self)
        self.autoscroll.setInterval(round(self.page_time * 1000))
        self.autoscroll.timeout.connect(self.advance_scroll)
        self.play_button = QPushButton("Play (Space)")
        self.play_button.clicked.connect(self.toggle_scroll)
        QShortcut("Space", self, activated=self.toggle_scroll).setAutoRepeat(False)
        self.horizontalScrollBar().sliderPressed.connect(self.pause_scroll)
        self.progress = QLabel()
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for key, direction in (("PgUp", -1), ("PgDown", 1)):
            QShortcut(key, self, activated=lambda step=direction: self.scroll_screen(step))
        self.line_height = self.fontMetrics().height() + 4
        self.header = self.line_height
        self.loader = QTimer(self)
        self.loader.setSingleShot(True)
        self.loader.timeout.connect(self.load_next)

    def pause_scroll(self):
        self.autoscroll.stop()
        self.play_button.setText("Play (Space)")

    def toggle_scroll(self):
        if self.autoscroll.isActive():
            self.pause_scroll()
            return
        bar = self.horizontalScrollBar()
        if bar.value() == bar.maximum() and len(self.images) == len(self.columns):
            if not bar.maximum():
                return
            bar.setValue(0)
            self.playback_page = None
        # A manual pan may have left the first column partly offscreen.
        bar.setValue(bar.value() // self.pitch * self.pitch)
        self.play_button.setText("Pause (Space)")
        self.autoscroll.start()

    def advance_scroll(self):
        bar = self.horizontalScrollBar()
        column = bar.value() // self.pitch
        # Keep a page cursor because several short pages may share a column.
        # Resynchronize after panning, zooming, or restarting at the left edge.
        page = self.playback_page
        if page is None or self.images[page][0] // self.rows != column:
            page = bisect_left(self.images, column * self.rows, key=lambda item: item[0])
            if page == len(self.images) or self.images[page][0] // self.rows > column:
                page -= 1
        if page + 1 < len(self.images):
            start = self.images[page + 1][0]
            target = start // self.rows * self.pitch
            if target > bar.maximum() and len(self.images) < len(self.columns):
                return
            self.playback_page = page + 1
            bar.setValue(target)
        elif len(self.images) == len(self.columns):
            bar.setValue(bar.maximum())
        # The right edge can still grow while strips are being decoded.
        if bar.value() == bar.maximum() and len(self.images) == len(self.columns):
            self.pause_scroll()

    def set_run(self, run):
        self.pause_scroll()
        self.playback_page = None
        self.columns = list(page_columns(run).items())
        self.images.clear()
        self.total_rows = 0
        self.strip_width = max(right - left + 20 for _, (_, left, right) in self.columns)
        self.label_width = max(self.fontMetrics().horizontalAdvance(label)
                               for _, (label, _, _) in self.columns)
        self.progress.setText("Loading…")
        self.loader.start(0)
        self.horizontalScrollBar().setValue(0)
        self.update_ranges()
        self.viewport().update()

    def scroll_screen(self, direction):
        self.pause_scroll()
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() + direction * bar.pageStep())

    def row_at(self, x, y):
        column = (x + self.horizontalScrollBar().value()) // self.pitch
        return column * self.rows + int(max(0, y - self.header) / self.zoom)

    def change_zoom(self, steps, anchor=None):
        zoom = min(8, max(0.5, self.zoom * 2 ** steps))
        if zoom == self.zoom:
            return
        if anchor is None:
            anchor = self.viewport().rect().topLeft()
        row = min(self.row_at(anchor.x(), anchor.y()), max(0, self.total_rows - 1))
        self.zoom = zoom
        self.zoom_label.setText(f"{zoom:.0%}")
        self.update_ranges()
        position = row // self.rows * self.pitch - anchor.x()
        if self.autoscroll.isActive():
            position = position // self.pitch * self.pitch
        self.horizontalScrollBar().setValue(position)
        self.viewport().update()

    def update_ranges(self):
        if not self.columns:
            return
        self.pitch = max(self.label_width, round(self.strip_width * self.zoom)) + 4
        # Short strips can start in the same column. Stack their labels in order.
        self.header = self.line_height
        while True:
            self.rows = max(1, int((self.viewport().height() - self.header) / self.zoom))
            starts = Counter(start // self.rows for start, image in self.images
                             if image is None or not image.isNull())
            needed = max(starts.values(), default=1) * self.line_height
            if needed <= self.header or self.rows == 1:
                break
            self.header += self.line_height
        count = (self.total_rows + self.rows - 1) // self.rows
        bar = self.horizontalScrollBar()
        bar.setSingleStep(self.pitch * 3)
        bar.setPageStep(self.viewport().width())
        # Leave room on the right so even the last stop is column-aligned.
        visible = self.viewport().width() // self.pitch
        bar.setRange(0, max(0, count - visible) * self.pitch)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_ranges()

    def load_next(self):
        # Append in page order so compression never shifts strips already shown.
        path, (_, left, right) = self.columns[len(self.images)]
        image = read_strip(path, left, right)
        self.images.append((self.total_rows, image))
        self.total_rows += image.height() if image is not None else self.line_height
        self.update_ranges()
        self.viewport().update()
        if len(self.images) < len(self.columns):
            self.progress.setText(f"Loading {len(self.images)}/{len(self.columns)}")
            self.loader.start(0)
        else:
            self.progress.setText("" if self.total_rows else "All strips are white")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.pause_scroll()
            self.drag_origin = self.horizontalScrollBar().value() + event.position().x()
            self.viewport().setCursor(Qt.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_origin = None
            self.viewport().setCursor(Qt.OpenHandCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_origin is not None:
            self.horizontalScrollBar().setValue(round(self.drag_origin - event.position().x()))
            event.accept()
            return
        row = self.row_at(int(event.position().x()), int(event.position().y()))
        tip = ""
        if row < self.total_rows:
            for i, (start, _) in enumerate(self.images):
                if start > row:
                    break
                tip = str(self.columns[i][0])
        self.viewport().setToolTip(tip)

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), QColor("#25282c"))
        scroll = self.horizontalScrollBar().value()
        labels = Counter()
        for i, (start, image) in enumerate(self.images):
            label = self.columns[i][1][0]
            painter.setPen(QColor("#ffce78" if label.endswith("*") else "#ffffff"))
            height = image.height() if image is not None else self.line_height
            source = 0
            while source < height:
                column, offset = divmod(start + source, self.rows)
                x = column * self.pitch - scroll
                if x >= self.viewport().width():
                    return
                rows = min(self.rows - offset, height - source)
                if x + self.pitch > 0:
                    y = self.header + round(offset * self.zoom)
                    bottom = self.header + round((offset + rows) * self.zoom)
                    if source == 0:
                        top = labels[column] * self.line_height
                        labels[column] += 1
                        painter.drawText(QRect(x, top, self.pitch, self.line_height),
                                         Qt.AlignCenter, label)
                        # Mark the page boundary in the gutter, outside the scan.
                        painter.fillRect(x, y, 2, min(bottom - y, 8), painter.pen().color())
                    if image is None:
                        painter.drawText(QRect(x, y, self.pitch, bottom - y), Qt.AlignCenter, "?")
                    else:
                        width = round(image.width() * self.zoom)
                        target = QRect(x + (self.pitch - width) // 2, y, width, bottom - y)
                        painter.drawImage(target, image, QRect(0, source, image.width(), rows))
                source += rows

    def wheelEvent(self, event):
        bar = self.horizontalScrollBar()
        pixels = event.pixelDelta()
        delta = event.angleDelta()
        if event.modifiers() & Qt.ControlModifier:
            self.wheel_remainder += delta.y() or delta.x()
            steps = int(self.wheel_remainder / 120)
            self.wheel_remainder -= steps * 120
            if steps:
                self.change_zoom(steps, event.position().toPoint())
            event.accept()
            return
        self.pause_scroll()
        distance = pixels.x() or pixels.y() or round(
            (delta.x() or delta.y()) * bar.singleStep() / 120
        )
        bar.setValue(bar.value() - distance)
        event.accept()


def trash_files(paths):
    # A same-directory hard link fails atomically if the name is taken.
    # Check the whole batch first so known conflicts leave all scans in place.
    moves = [(p, p.parent / "trash" / p.name) for p in sorted(paths)]
    for source, target in moves:
        if not source.is_file():
            raise FileNotFoundError(str(source))
        if os.path.lexists(target):
            raise FileExistsError(f"Already exists: {target}")
    for source, target in moves:
        target.parent.mkdir(exist_ok=True)
        os.link(source, target, follow_symlinks=False)
        source.unlink()
        print(f"{source} -> {target}")


class Review(QWidget):
    def __init__(self, runs):
        super().__init__()
        self.setWindowTitle("Scanner artifact review")
        QShortcut("Ctrl+Q", self, activated=self.close)
        self.runs = runs
        self.decisions = ["Unreviewed"] * len(runs)
        self.index = None
        self.info = QLabel()
        self.strips = Strips()
        layout = QVBoxLayout(self)
        heading = QHBoxLayout()
        heading.addWidget(self.info, 1)
        heading.addWidget(self.strips.progress)
        heading.addWidget(self.strips.zoom_label)
        heading.addWidget(self.strips.play_button)
        layout.addLayout(heading)
        layout.addWidget(self.strips)
        layout.addWidget(QLabel(
            "* Weak match     Read down, then right     Drag, wheel or PgUp / PgDown     Zoom with Ctrl+wheel or Ctrl+±"
        ))
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        for label, key, action in (
            ("Previous", "Left", lambda: self.show_run(self.index - 1)),
            ("Next", "Right", lambda: self.show_run(self.index + 1)),
            ("Good", "Up", lambda: self.classify("Good")),
            ("Broken", "Down", lambda: self.classify("Broken")),
            ("Clear", "Backspace", lambda: self.classify("Unreviewed")),
            ("Apply & close", "Ctrl+Return", self.apply),
        ):
            button = QPushButton(f"{label.replace('&', '&&')} ({key})")
            button.clicked.connect(action)
            buttons.addWidget(button)
            shortcut = QShortcut(key, self, activated=action)
            shortcut.setAutoRepeat(key in ("Left", "Right"))
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.show_run(0)

    def broken_files(self):
        return {Path(path) for run, decision in zip(self.runs, self.decisions)
                if decision == "Broken" for path in run.filenames}

    def show_run(self, index):
        previous = self.index
        self.index = index % len(self.runs)
        run = self.runs[self.index]
        parity = "Odd" if run.pages[0] % 2 else "Even"
        self.info.setText(
            f"Run {self.index + 1} of {len(self.runs)}    •    {parity} pages    •    "
            f"{len(set(run.filenames))} scans    •    x ≈ {run.median_x:g} px    •    "
            f"{self.decisions[self.index]}"
        )
        self.summary.setText(
            f"{self.decisions.count('Unreviewed')} unreviewed    •    "
            f"{len(self.broken_files())} scans marked for trash    •    "
            "A broken run takes priority on shared pages."
        )
        if previous != self.index:
            self.strips.set_run(run)
        self.strips.setFocus()

    def classify(self, decision):
        self.decisions[self.index] = decision
        if decision != "Unreviewed":
            for offset in range(1, len(self.runs)):
                index = (self.index + offset) % len(self.runs)
                if self.decisions[index] == "Unreviewed":
                    self.show_run(index)
                    return
        self.show_run(self.index)

    def apply(self):
        paths = self.broken_files()
        if paths:
            answer = QMessageBox.question(
                self, "Apply review",
                f"Move {len(paths)} scans to trash/ beside the originals?\n"
                "This includes every page in any broken run.",
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
            )
            if answer != QMessageBox.Yes:
                return
            try:
                trash_files(paths)
            except OSError as error:
                QMessageBox.critical(self, "Move failed", f"{error}\nCheck the terminal for completed moves.")
                return
        self.decisions.clear()
        self.close()

    def closeEvent(self, event):
        if self.broken_files() and QMessageBox.question(
            self, "Discard review", "Close without moving any marked scans?",
            QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel,
        ) != QMessageBox.Discard:
            event.ignore()
        else:
            self.strips.pause_scroll()
            self.strips.loader.stop()


def review(runs):
    app = QApplication([])
    window = Review(runs)
    window.showMaximized()
    # Let Python dispatch SIGINT even while Qt is idle in its native event loop.
    heartbeat = QTimer()
    heartbeat.timeout.connect(lambda: None)
    heartbeat.start(100)
    previous = signal.signal(signal.SIGINT, lambda *_: app.exit(130))
    try:
        status = app.exec()
    finally:
        signal.signal(signal.SIGINT, previous)
    if status:
        raise SystemExit(status)
