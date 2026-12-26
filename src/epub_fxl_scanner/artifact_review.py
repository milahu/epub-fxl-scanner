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
            _, start, end = columns[path]
            left, right = min(left, start), max(right, end)
        label = str(d["page_num"]) + ("*" if d["recovered"] else "")
        columns[path] = label, left, right
    return columns


def read_strip(path, left, right):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        return QImage()
    crop = image[:, max(0, left - 10):right + 10].copy()
    h, w, _ = crop.shape
    return QImage(crop.data, w, h, crop.strides[0], QImage.Format_BGR888).copy()


class Strips(QAbstractScrollArea):
    """Keep page numbers visible while panning through full-resolution scans."""

    def __init__(self):
        super().__init__()
        self.columns = []
        self.images = {}
        self.pitch = 48
        self.header = self.fontMetrics().height() + 12
        self.loader = QTimer(self)
        self.loader.setSingleShot(True)
        self.loader.timeout.connect(self.load_next)

    def set_run(self, run):
        self.columns = list(page_columns(run).items())
        self.images.clear()
        self.pitch = max(max(self.fontMetrics().horizontalAdvance(label) + 12,
                             right - left + 28)
                         for _, (label, left, right) in self.columns)
        self.horizontalScrollBar().setSingleStep(self.pitch)
        self.verticalScrollBar().setSingleStep(80)
        for bar in (self.horizontalScrollBar(), self.verticalScrollBar()):
            bar.setValue(0)
        self.update_ranges()
        self.viewport().update()

    def update_ranges(self):
        height = max((image.height() for image in self.images.values()), default=0)
        for bar, size, visible in (
            (self.horizontalScrollBar(), len(self.columns) * self.pitch, self.viewport().width()),
            (self.verticalScrollBar(), height, self.viewport().height() - self.header),
        ):
            bar.setPageStep(max(1, visible))
            bar.setRange(0, max(0, size - visible))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_ranges()

    def visible_columns(self):
        x = self.horizontalScrollBar().value()
        end = (x + self.viewport().width() + self.pitch - 1) // self.pitch
        return range(x // self.pitch, min(end, len(self.columns)))

    def load_next(self):
        # Decode only visible pages, retaining just the strips between repaints.
        for i in self.visible_columns():
            if i not in self.images:
                path, (_, left, right) = self.columns[i]
                self.images[i] = read_strip(path, left, right)
                self.update_ranges()
                self.viewport().update()
                break

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), QColor("#25282c"))
        for i in self.visible_columns():
            x = i * self.pitch - self.horizontalScrollBar().value()
            label = self.columns[i][1][0]
            painter.setPen(QColor("#ffce78" if label.endswith("*") else "#ffffff"))
            painter.drawText(QRect(x, 0, self.pitch, self.header), Qt.AlignCenter, label)
            image = self.images.get(i)
            if image is None:
                self.loader.start(0)
            elif image.isNull():
                painter.drawText(x + 4, self.header + 20, "Error")
            else:
                painter.save()
                painter.setClipRect(0, self.header, self.viewport().width(), self.viewport().height())
                painter.drawImage(x + (self.pitch - image.width()) // 2,
                                  self.header - self.verticalScrollBar().value(), image)
                painter.restore()

    def wheelEvent(self, event):
        delta = event.angleDelta()
        horizontal = self.horizontalScrollBar()
        across = horizontal.maximum() and not (event.modifiers() & Qt.ShiftModifier)
        bar = horizontal if across else self.verticalScrollBar()
        amount = delta.x() or delta.y()
        bar.setValue(bar.value() - round(amount * bar.singleStep() / 120))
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
            "* Weak match     Wheel / ← → across pages     Shift+wheel / ↑ ↓ vertically     PgUp / PgDown by screen"
        ))
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        for label, key, action in (
            ("Previous", "P", lambda: self.show_run(self.index - 1)),
            ("Next", "N", lambda: self.show_run(self.index + 1)),
            ("Good", "G", lambda: self.classify("Good")),
            ("Broken", "B", lambda: self.classify("Broken")),
            ("Clear", "U", lambda: self.classify("Unreviewed")),
            ("Apply & close", "Ctrl+Return", self.apply),
        ):
            button = QPushButton(f"{label.replace('&', '&&')} ({key})")
            button.clicked.connect(action)
            buttons.addWidget(button)
            QShortcut(key, self, activated=action)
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
