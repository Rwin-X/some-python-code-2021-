"""Custom-painted views: heatmap, spectrum, singular values, 2D transform.

All colors come from theme.py.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QSizePolicy, QWidget

from ..core.numfmt import fmt
from . import theme


def qc(hex_color: str, alpha: int = 255) -> QColor:
    c = QColor(hex_color)
    c.setAlpha(alpha)
    return c


def lerp_color(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(int(a.red() + (b.red() - a.red()) * t),
                  int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


class _Canvas(QWidget):
    """Base: transparent-to-elevated painted area with an empty message."""

    def __init__(self, empty_text: str = "No data"):
        super().__init__()
        self._empty = empty_text
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def _begin(self) -> QPainter:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        return p

    def _paint_empty(self, p: QPainter) -> None:
        p.setPen(qc(theme.TEXT_TERTIARY))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._empty)


class HeatmapWidget(_Canvas):
    def __init__(self):
        super().__init__("No matrix")
        self.M = np.zeros((0, 0))
        self.setMinimumSize(240, 200)

    def set_matrix(self, M) -> None:
        self.M = np.real(np.atleast_2d(M))
        self.update()

    def paintEvent(self, _event) -> None:
        p = self._begin()
        r, c = self.M.shape
        if r == 0 or c == 0:
            self._paint_empty(p)
            return
        pad = 4
        s = min((self.width() - 2 * pad) / c, (self.height() - 2 * pad) / r)
        ox, oy = (self.width() - s * c) / 2, (self.height() - s * r) / 2
        mx = float(np.abs(self.M).max()) or 1.0
        zero, pos, neg = QColor(theme.BG_SUNKEN), QColor(theme.ACCENT), QColor(theme.DANGER)
        font = QFont()
        font.setPointSize(max(7, int(s / 4.5)))
        p.setFont(font)
        gap = 1 if s > 6 else 0
        for i in range(r):
            for j in range(c):
                v = self.M[i, j] / mx
                color = lerp_color(zero, pos if v >= 0 else neg, abs(v) * 0.85)
                rect = QRectF(ox + j * s, oy + i * s, s - gap, s - gap)
                p.fillRect(rect, color)
                if s >= 34:
                    p.setPen(qc(theme.TEXT_PRIMARY))
                    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, fmt(self.M[i, j], 3))


class SpectrumWidget(_Canvas):
    """Eigenvalues in the complex plane with the unit circle for reference."""

    def __init__(self):
        super().__init__("Square matrices only")
        self.ev = np.array([], dtype=complex)
        self.setMinimumSize(200, 160)

    def set_values(self, ev) -> None:
        self.ev = np.asarray(ev, dtype=complex)
        self.update()

    def paintEvent(self, _event) -> None:
        p = self._begin()
        if self.ev.size == 0:
            self._paint_empty(p)
            return
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        ext = max(1.2, float(np.abs(self.ev).max()) * 1.25)
        s = min(w, h) / (2 * ext)
        p.setPen(QPen(qc(theme.BORDER), 1))
        p.drawLine(0, int(cy), w, int(cy))
        p.drawLine(int(cx), 0, int(cx), h)
        p.setPen(QPen(qc(theme.TEXT_TERTIARY), 1, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), s, s)
        p.setPen(qc(theme.TEXT_TERTIARY))
        p.drawText(int(cx + s + 4), int(cy - 4), "|z|=1")
        p.setBrush(qc(theme.ACCENT))
        p.setPen(QPen(qc(theme.BG_BASE), 1))
        for z in self.ev:
            p.drawEllipse(QPointF(cx + z.real * s, cy - z.imag * s), 4.5, 4.5)


class BarWidget(_Canvas):
    def __init__(self):
        super().__init__("No data")
        self.v = np.array([])
        self.setMinimumSize(200, 140)

    def set_values(self, v) -> None:
        self.v = np.asarray(v, dtype=float)
        self.update()

    def paintEvent(self, _event) -> None:
        p = self._begin()
        n = self.v.size
        if n == 0:
            self._paint_empty(p)
            return
        w, h, pad = self.width(), self.height(), 22
        mx = float(self.v.max()) or 1.0
        bw = (w - 2 * pad) / n
        for i, val in enumerate(self.v):
            bh = (h - 2 * pad) * val / mx
            p.fillRect(QRectF(pad + i * bw + 2, h - pad - bh, max(2.0, bw - 4), bh), qc(theme.ACCENT, 200))
            if bw > 34:
                p.setPen(qc(theme.TEXT_PRIMARY))
                p.drawText(QRectF(pad + i * bw, h - pad - bh - 16, bw, 14), Qt.AlignmentFlag.AlignCenter, fmt(val, 3))
                p.setPen(qc(theme.TEXT_SECONDARY))
                p.drawText(QRectF(pad + i * bw, h - pad + 2, bw, 14), Qt.AlignmentFlag.AlignCenter, f"s{i + 1}")


def _arrow(p: QPainter, a: QPointF, b: QPointF, color: QColor, width: float = 2.2) -> None:
    p.setPen(QPen(color, width))
    p.drawLine(a, b)
    ang = math.atan2(b.y() - a.y(), b.x() - a.x())
    head = 10
    pts = [b, QPointF(b.x() - head * math.cos(ang - 0.4), b.y() - head * math.sin(ang - 0.4)),
           QPointF(b.x() - head * math.cos(ang + 0.4), b.y() - head * math.sin(ang + 0.4))]
    p.setBrush(color)
    p.drawPolygon(QPolygonF(pts))


class TransformView(_Canvas):
    """Shows how a 2x2 matrix maps the plane."""

    def __init__(self):
        super().__init__("")
        self.M = np.eye(2)
        self.setMinimumSize(380, 380)

    def set_matrix(self, M) -> None:
        self.M = np.array(M, dtype=float)
        self.update()

    def paintEvent(self, _event) -> None:
        p = self._begin()
        M, w, h = self.M, self.width(), self.height()
        cx, cy = w / 2, h / 2
        corners = M @ np.array([[0, 1, 1, 0], [0, 0, 1, 1]])
        ext = max(4.0, float(np.abs(corners).max()) * 1.4)
        s = min(w, h) / (2 * ext)

        def P(x: float, y: float) -> QPointF:
            return QPointF(cx + x * s, cy - y * s)

        n = int(math.ceil(ext))
        for i in range(-n, n + 1):  # original grid
            p.setPen(QPen(qc(theme.BORDER if i else theme.TEXT_TERTIARY), 1))
            p.drawLine(P(i, -ext), P(i, ext))
            p.drawLine(P(-ext, i), P(ext, i))
        span, n2 = ext * 3, min(60, int(ext * 3))
        p.setPen(QPen(qc(theme.ACCENT, 90), 1))  # transformed grid
        for i in range(-n2, n2 + 1):
            p.drawLine(P(*(M @ [i, -span])), P(*(M @ [i, span])))
            p.drawLine(P(*(M @ [-span, i])), P(*(M @ [span, i])))
        vals, vecs = np.linalg.eig(M)  # real eigen-directions
        for lam, v in zip(vals, vecs.T):
            if abs(np.imag(lam)) < 1e-9 and np.abs(np.imag(v)).max() < 1e-9:
                v = np.real(v)
                p.setPen(QPen(qc(theme.TEXT_SECONDARY), 1.2, Qt.PenStyle.DashLine))
                p.drawLine(P(*(-v * ext * 3)), P(*(v * ext * 3)))
                p.setPen(qc(theme.TEXT_SECONDARY))
                p.drawText(P(*(v * ext * 0.8)) + QPointF(6, -6), f"l={fmt(np.real(lam), 3)}")
        poly = QPolygonF([P(*corners[:, k]) for k in range(4)])  # unit square image
        p.setBrush(qc(theme.ACCENT, 50))
        p.setPen(QPen(qc(theme.ACCENT), 1.6))
        p.drawPolygon(poly)
        o = P(0, 0)
        _arrow(p, o, P(*M[:, 0]), qc(theme.ACCENT))
        _arrow(p, o, P(*M[:, 1]), qc(theme.TEXT_PRIMARY))
        p.setPen(qc(theme.ACCENT))
        p.drawText(P(*M[:, 0]) + QPointF(8, -8), "i'")
        p.setPen(qc(theme.TEXT_PRIMARY))
        p.drawText(P(*M[:, 1]) + QPointF(8, -8), "j'")
