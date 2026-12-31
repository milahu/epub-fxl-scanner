"""Mouse and keyboard controls for centered Qt image canvases."""

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget


class ZoomCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.zoom = 1.0
        self.pan = QPointF()
        self.dragging = False
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)

    def fit_pages(self):
        self.zoom = 1.0
        self.pan = QPointF()
        self.update()

    def zoom_center(self, anchor):
        return QPointF(self.width() / 2, self.height() / 2)

    def set_zoom(self, zoom, anchor=None):
        zoom = max(0.01, min(20.0, float(zoom)))
        if zoom == self.zoom:
            return
        # Keep the image point under the cursor fixed as the scale changes.
        offset = anchor - self.zoom_center(anchor) if anchor is not None else QPointF()
        self.pan = offset + (self.pan - offset) * (zoom / self.zoom)
        self.zoom = zoom
        self.update()

    def zoom_in(self, anchor=None):
        self.set_zoom(self.zoom * 1.2, anchor)

    def zoom_out(self, anchor=None):
        self.set_zoom(self.zoom / 1.2, anchor)

    def handle_zoom_key(self, event):
        key = event.key()
        ctrl = event.modifiers() & Qt.ControlModifier
        if key == Qt.Key_Up or (ctrl and key in (Qt.Key_Plus, Qt.Key_Equal)):
            self.zoom_in()
        elif key == Qt.Key_Down or (ctrl and key in (Qt.Key_Minus, Qt.Key_Underscore)):
            self.zoom_out()
        else:
            return False
        event.accept()
        return True

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.drag_start = event.position()
            self.pan_start = self.pan
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.pan = self.pan_start + (event.position() - self.drag_start)
            self.update()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            self.unsetCursor()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta:
            if event.modifiers() & Qt.ControlModifier:
                zoom = self.zoom_in if delta > 0 else self.zoom_out
                zoom(event.position())
            else:
                self.seek(-1 if delta > 0 else 1)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.reset_view()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def reset_view(self):
        self.fit_pages()

    def seek(self, step):
        raise NotImplementedError


class BookProgressBar(QWidget):
    clicked = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.position = 0.0
        self.setFixedHeight(4)
        self.setCursor(Qt.PointingHandCursor)

    def set_position(self, position):
        self.position = max(0.0, min(1.0, float(position)))
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.seek_at(event)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self.seek_at(event)
        else:
            super().mouseMoveEvent(event)

    def seek_at(self, event):
        position = event.position().x() / max(1, self.width() - 1)
        self.clicked.emit(max(0.0, min(1.0, position)))
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.white)
        painter.fillRect(0, 0, round(self.width() * self.position), self.height(), Qt.black)
