"""Small scatter plot painted with theme colors."""
import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from . import theme


class Plot(QWidget):
    def __init__(self):
        super().__init__()
        self._data = None
        self.setMinimumSize(360, 280)

    def set_data(self, x, y, xlabel, ylabel, line=None):
        self._data = (np.asarray(x), np.asarray(y), xlabel, ylabel, line)
        self.update()

    def clear(self):
        self._data = None
        self.update()

    def paintEvent(self, _):
        if self._data is None:
            return
        x, y, xlabel, ylabel, line = self._data
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(64, 16, -16, -44)
        xs = x if line is None else np.concatenate([x, line[0]])
        ys = y if line is None else np.concatenate([y, line[1]])
        (x0, x1), (y0, y1) = [(a.min(), a.max()) if np.ptp(a) else (a.min() - 1, a.max() + 1)
                              for a in (xs, ys)]
        x0, x1 = x0 - (x1 - x0) * 0.04, x1 + (x1 - x0) * 0.04
        y0, y1 = y0 - (y1 - y0) * 0.06, y1 + (y1 - y0) * 0.06

        def at(px, py):
            return QPointF(area.left() + (px - x0) / (x1 - x0) * area.width(),
                           area.bottom() - (py - y0) / (y1 - y0) * area.height())

        for k in range(5):
            tx, ty = x0 + (x1 - x0) * k / 4, y0 + (y1 - y0) * k / 4
            a, b = at(tx, y0), at(x0, ty)
            painter.setPen(QPen(QColor(theme.BORDER), 1))
            painter.drawLine(b, QPointF(area.right(), b.y()))
            painter.setPen(QColor(theme.TEXT_TERTIARY))
            painter.drawText(QRectF(a.x() - 40, area.bottom() + 4, 80, 16),
                             Qt.AlignmentFlag.AlignCenter, f"{tx:.4g}")
            painter.drawText(QRectF(0, b.y() - 8, 56, 16), Qt.AlignmentFlag.AlignRight, f"{ty:.4g}")
        painter.drawText(QRectF(area.left(), area.bottom() + 22, area.width(), 18),
                         Qt.AlignmentFlag.AlignCenter, xlabel)
        painter.drawText(QRectF(area.left() + 6, area.top(), area.width(), 18), ylabel)
        painter.setPen(Qt.PenStyle.NoPen)
        dot = QColor(theme.TEXT_SECONDARY)
        dot.setAlpha(190)
        painter.setBrush(dot)
        step = max(1, len(x) // 4000)  # keep painting fast on large data
        for px, py in zip(x[::step], y[::step]):
            painter.drawEllipse(at(px, py), 3, 3)
        if line is not None:
            painter.setPen(QPen(QColor(theme.ACCENT), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolyline(QPolygonF([at(px, py) for px, py in zip(*line)]))
