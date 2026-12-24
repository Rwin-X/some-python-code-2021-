from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from . import theme

LATE = "#ef6b63"


class QueueView(QWidget):
    def __init__(self):
        super().__init__()
        self.sim, self.target = None, 5.0

    def paintEvent(self, event):
        if not self.sim:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.BG_SUNKEN))
        per_row = max(1, (self.width() - 40) // 52)
        for i, finish in enumerate(self.sim.busy):
            box = QRectF(20 + i % per_row * 52, 20 + i // per_row * 52, 40, 40)
            painter.setPen(QPen(QColor(theme.ACCENT if finish else theme.BORDER), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(box, 8, 8)
            if finish:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(theme.ACCENT))
                painter.drawEllipse(box.center(), 8, 8)
        top = 40 + ((len(self.sim.busy) - 1) // per_row + 1) * 52
        columns = max(1, (self.width() - 40) // 22)
        room = columns * max(1, int((self.height() - top - 30) // 22))
        painter.setPen(QColor(theme.TEXT_SECONDARY))
        painter.drawText(20, top - 6, f"Waiting line: {len(self.sim.queue)}"
                         + (" (first shown)" if len(self.sim.queue) > room else ""))
        painter.setPen(Qt.PenStyle.NoPen)
        for i, (arrived, _) in enumerate(self.sim.queue):
            if i >= room:
                break
            row, column = divmod(i, columns)
            if row % 2:  # snake the line
                column = columns - 1 - column
            late = self.sim.time - arrived > self.target
            painter.setBrush(QColor(LATE if late else theme.TEXT_PRIMARY))
            painter.drawEllipse(QPointF(28 + column * 22, top + 12 + row * 22), 7, 7)


class Chart(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []
        self.setFixedHeight(90)

    def paintEvent(self, event):
        if len(self.values) < 2:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.ACCENT), 1.5))
        top, step = max(max(self.values), 1), self.width() / 239
        painter.drawPolyline(QPolygonF([QPointF(i * step, self.height() - 2 - v / top * (self.height() - 4))
                                        for i, v in enumerate(self.values)]))
        painter.setPen(QColor(theme.TEXT_SECONDARY))
        painter.drawText(2, 12, f"peak {max(self.values)}")
