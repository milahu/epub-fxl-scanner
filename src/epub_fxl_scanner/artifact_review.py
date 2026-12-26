"""Keyboard and mouse review of vertical scanner artifacts."""

import os
from pathlib import Path

import cv2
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
            _, start, end, _ = columns[path]
            left, right = min(left, start), max(right, end)
        label = str(d["page_num"]) + ("*" if d["recovered"] else "")
        columns[path] = label, left, right, d["page_height"]
    return columns


def read_strip(path, left, right):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        return QImage()
    crop = image[:, max(0, left - 10):right + 10].copy()
    h, w, _ = crop.shape
    return QImage(crop.data, w, h, crop.strides[0], QImage.Format_BGR888).copy()


class Strips(QAbstractScrollArea):
    """Wrap each full-resolution strip down the viewport and then to the right."""

    def __init__(self):
        super().__init__()
        self.columns = []
        self.images = {}
        self.groups = []
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for key, direction in (("PgUp", -1), ("PgDown", 1)):
            QShortcut(key, self, activated=lambda step=direction: self.scroll_screen(step))
        self.header = self.fontMetrics().height() + 12
        self.loader = QTimer(self)
        self.loader.setSingleShot(True)
        self.loader.timeout.connect(self.load_next)

    def set_run(self, run):
        self.columns = list(page_columns(run).items())
        self.images.clear()
        self.horizontalScrollBar().setValue(0)
        self.update_ranges()
        self.viewport().update()

    def scroll_screen(self, direction):
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() + direction * bar.pageStep())

    def update_ranges(self):
        # Detection already read the page dimensions. Reserve the exact space
        # before decoding visible strips so the scrollbar stays stable.
        self.rows = max(1, self.viewport().height() - self.header)
        self.groups = []
        x = 0
        for _, (label, left, right, height) in self.columns:
            count = (height + self.rows - 1) // self.rows
            pitch = right - left + 20 + 3
            width = max(count * pitch, self.fontMetrics().horizontalAdvance(label)) + 12
            self.groups.append((x, width, count, pitch))
            x += width
        bar = self.horizontalScrollBar()
        bar.setSingleStep(72)
        bar.setPageStep(self.viewport().width())
        bar.setRange(0, max(0, x - self.viewport().width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_ranges()

    def visible_columns(self):
        start = self.horizontalScrollBar().value()
        for i, (x, width, _, _) in enumerate(self.groups):
            if x >= start + self.viewport().width():
                break
            if x + width > start:
                yield i

    def load_next(self):
        for i in self.visible_columns():
            if i not in self.images:
                path, (_, left, right, _) = self.columns[i]
                self.images[i] = read_strip(path, left, right)
                self.viewport().update()
                break

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), QColor("#25282c"))
        for i in self.visible_columns():
            x, width, count, pitch = self.groups[i]
            x -= self.horizontalScrollBar().value()
            label = self.columns[i][1][0]
            painter.setPen(QColor("#ffce78" if label.endswith("*") else "#ffffff"))
            painter.drawText(QRect(x, 0, width, self.header), Qt.AlignCenter, label)
            image = self.images.get(i)
            if image is None:
                self.loader.start(0)
            elif image.isNull():
                painter.drawText(x + 4, self.header + 20, "Error")
            else:
                x += (width - (count - 1) * pitch - image.width()) // 2
                for part in range(count):
                    y = part * self.rows
                    rows = min(self.rows, image.height() - y)
                    painter.drawImage(x + part * pitch, self.header, image,
                                      0, y, image.width(), rows)

    def wheelEvent(self, event):
        bar = self.horizontalScrollBar()
        pixels = event.pixelDelta()
        delta = event.angleDelta()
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
        self.runs = runs
        self.decisions = ["Unreviewed"] * len(runs)
        self.index = None
        self.info = QLabel()
        self.strips = Strips()
        layout = QVBoxLayout(self)
        layout.addWidget(self.info)
        layout.addWidget(self.strips)
        layout.addWidget(QLabel(
            "* Weak match     Read down, then right     Scroll horizontally with wheel or PgUp / PgDown"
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


def review(runs):
    app = QApplication([])
    window = Review(runs)
    window.showMaximized()
    app.exec()
