from __future__ import annotations

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QWidget
from scipy import stats

from . import theme

MODES = ("Histogram", "Sequence", "Q-Q normal", "Scatter")


class Chart(QWidget):
    def __init__(self):
        super().__init__()
        self.data, self.measure, self.mode = {}, "", MODES[0]

    def set_data(self, data: dict, measure: str) -> None:
        self.data, self.measure = data, measure
        self.update()

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.update()

    def _points(self):
        y = self.data[self.measure]
        ok = ~np.isnan(y)
        if self.mode == "Sequence":
            return np.arange(1, len(y) + 1)[ok], y[ok], "index"
        if self.mode == "Q-Q normal":
            n = ok.sum()
            return stats.norm.ppf((np.arange(1, n + 1) - 0.5) / n), np.sort(y[ok]), "normal quantile"
        for name in ("x", "x1", "before", "t", "A"):
            if name in self.data:
                return self.data[name][ok], y[ok], name
        return y[ok][:-1], y[ok][1:], "previous value"

    def paintEvent(self, _event):
        if not self.data:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(8, 8, self.width() - 16, self.height() - 34)
        accent = QColor(theme.ACCENT)
        if self.mode == "Histogram":
            v = self.data[self.measure]
            v = v[~np.isnan(v)]
            counts, edges = np.histogram(v, int(np.clip(np.ceil(np.log2(len(v)) + 1), 5, 30)))
            step = area.width() / len(counts)
            for i, c in enumerate(counts):
                h = area.height() * c / counts.max()
                painter.fillRect(QRectF(area.left() + i * step + 1, area.bottom() - h, step - 2, h), accent)
            caption = f"{self.measure}: {edges[0]:.4g} to {edges[-1]:.4g}, peak count {counts.max()}"
        else:
            x, y, label = self._points()
            sx, sy = np.ptp(x) or 1, np.ptp(y) or 1
            px = area.left() + (x - x.min()) / sx * area.width()
            py = area.bottom() - (y - y.min()) / sy * area.height()
            pts = [QPointF(a, b) for a, b in zip(px[:5000], py[:5000])]
            painter.setPen(accent)
            if self.mode == "Sequence":
                painter.drawPolyline(pts)
            else:
                painter.setBrush(accent)
                for point in pts:
                    painter.drawEllipse(point, 2, 2)
            caption = f"x: {label} [{x.min():.4g}, {x.max():.4g}]    y: [{y.min():.4g}, {y.max():.4g}]"
            if len(x) > 5000:
                caption += "    first 5000 points"
        painter.setPen(QColor(theme.TEXT_SECONDARY))
        painter.drawText(QRectF(8, self.height() - 22, self.width() - 16, 20),
                         Qt.AlignmentFlag.AlignCenter, caption)
