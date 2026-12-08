"""Custom frameless title bar with procedurally drawn window controls."""
from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QPushButton, QWidget

from ui.style import DANGER, DANGER_HOVER, TEXT_PRIMARY, TEXT_SECONDARY


class WindowControlButton(QPushButton):
    def __init__(self, glyph: str) -> None:
        super().__init__()
        self._glyph = glyph
        self.setFixedSize(28, 28)
        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_glyph(self, glyph: str) -> None:
        self._glyph = glyph
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        is_close = self._glyph == "close"
        if self.underMouse():
            color = QColor(DANGER_HOVER if is_close else TEXT_PRIMARY)
        else:
            color = QColor(DANGER if is_close else TEXT_SECONDARY)
        painter.setPen(QPen(color, 1.2))

        cx, cy = self.width() // 2, self.height() // 2
        s = 5
        if self._glyph == "minimize":
            painter.drawLine(cx - s, cy, cx + s, cy)
        elif self._glyph == "maximize":
            painter.drawRect(cx - s, cy - s, s * 2, s * 2)
        elif self._glyph == "restore":
            painter.drawRect(cx - s + 2, cy - s, s * 2 - 2, s * 2 - 2)
            painter.drawRect(cx - s, cy - s + 2, s * 2 - 2, s * 2 - 2)
        elif is_close:
            painter.drawLine(cx - s, cy - s, cx + s, cy + s)
            painter.drawLine(cx - s, cy + s, cx + s, cy - s)


class TitleBar(QWidget):
    BAR_HEIGHT = 36

    def __init__(self, window: QMainWindow, title: str) -> None:
        super().__init__()
        self._window = window
        self._drag_offset: QPoint | None = None

        self.setObjectName("titleBar")
        self.setFixedHeight(self.BAR_HEIGHT)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(0)

        label = QLabel(title)
        label.setObjectName("secondaryLabel")
        layout.addWidget(label)
        layout.addStretch()

        self.minimize_btn = WindowControlButton("minimize")
        self.maximize_btn = WindowControlButton("maximize")
        self.close_btn = WindowControlButton("close")
        self.minimize_btn.clicked.connect(self._window.showMinimized)
        self.maximize_btn.clicked.connect(self._toggle_maximize)
        self.close_btn.clicked.connect(self._window.close)
        for btn in (self.minimize_btn, self.maximize_btn, self.close_btn):
            layout.addWidget(btn)

    def _toggle_maximize(self) -> None:
        if self._window.isMaximized():
            self._window.showNormal()
            self.maximize_btn.set_glyph("maximize")
        else:
            self._window.showMaximized()
            self.maximize_btn.set_glyph("restore")

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        # Prefer the compositor's native move (works on Wayland, X11, Windows);
        # fall back to manual offset tracking where it is unsupported.
        handle = self._window.windowHandle()
        if handle is not None and handle.startSystemMove():
            return
        self._drag_offset = event.globalPosition().toPoint() - self._window.pos()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None

    def mouseDoubleClickEvent(self, event) -> None:
        self._toggle_maximize()
