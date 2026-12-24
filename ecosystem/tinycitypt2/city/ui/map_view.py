from collections import Counter

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from . import theme
from ..core.world import H, W, is_road

PLACES = {"Home": "#3a3a42", "Office": "#3d5a80", "Hospital": "#8c4a4a", "School": "#8a7340",
          "University": "#6b548c", "Shop": "#3f7a6b", "Cafe": "#8a5a3c", "Park": "#3f6b3f"}
ACTIVITIES = {"Commuting": "#ffffff", "Queuing": "#ef6b63", "Patient": "#f2a0c0", "Working": "#6ea8fe", "Studying": "#c39bff", "Lunch": "#ffb454",
              "Leisure": "#5fd17a", "At home": "#a8a8b0", "Sleeping": "#5a5a66"}


class MapView(QWidget):
    picked = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.city, self.person, self.place, self.traffic = None, None, None, False

    def cell_size(self):
        return min(self.width() / W, self.height() / H)

    def point(self, cell):
        size = self.cell_size()
        left, top = (self.width() - size * W) / 2, (self.height() - size * H) / 2
        return QPointF(left + (cell[0] + 0.5) * size, top + (cell[1] + 0.5) * size)

    def spot(self, p):
        size = self.cell_size()
        spread = 0.1 if p.path else 0.34
        offset = QPointF((p.id * 7 % 11 / 10 - 0.5) * size * spread * 2,
                         (p.id * 5 % 13 / 12 - 0.5) * size * spread * 2)
        return self.point(p.pos) + offset

    def box(self, cell, scale):
        size, c = self.cell_size() * scale, self.point(cell)
        return QRectF(c.x() - size / 2, c.y() - size / 2, size, size)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.BG_SUNKEN))
        if not self.city:
            return
        painter.setPen(Qt.PenStyle.NoPen)
        load = Counter(p.pos for p in self.city.people if p.path)
        for x in range(W):
            for y in range(H):
                if is_road(x, y):
                    color = QColor("#1b1b20")
                    if self.traffic and load[x, y]:
                        color = QColor("#e5635a")
                        color.setAlpha(min(255, 60 + 50 * load[x, y]))
                    painter.fillRect(self.box((x, y), 1.02), color)
                    if (x, y) in self.city.closed:
                        painter.fillRect(self.box((x, y), 0.6), QColor("#8c2f2f"))
        for cell, kind in self.city.places.items():
            painter.setBrush(QColor(PLACES[kind]))
            painter.drawRoundedRect(self.box(cell, 0.86), 4, 4)
        radius = max(2.0, self.cell_size() * 0.09)
        for p in self.city.people:
            painter.setBrush(QColor(ACTIVITIES[p.activity]))
            painter.drawEllipse(self.spot(p), radius, radius)
        painter.setPen(QColor(ACTIVITIES["Queuing"]))
        for cell, queue in self.city.queues.items():
            if queue:
                painter.drawText(self.box(cell, 1.4).translated(0, -self.cell_size() * 0.7),
                                 Qt.AlignmentFlag.AlignCenter, str(len(queue)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(theme.ACCENT), 2))
        if self.place:
            painter.drawRoundedRect(self.box(self.place, 1.0), 5, 5)
        if self.person:
            painter.drawEllipse(self.spot(self.person), radius * 2.5, radius * 2.5)
            if self.person.path:
                painter.drawPolyline(QPolygonF([self.spot(self.person), *map(self.point, self.person.path)]))

    def mousePressEvent(self, event):
        if not self.city:
            return
        click = event.position()
        if event.button() == Qt.MouseButton.RightButton:
            road = next(((x, y) for x in range(W) for y in range(H)
                         if is_road(x, y) and self.box((x, y), 1.0).contains(click)), None)
            if road:
                self.city.toggle_road(road)
                self.update()
            return
        self.person = self.place = None
        near = min(self.city.people, key=lambda p: (self.spot(p) - click).manhattanLength(), default=None)
        if near and (self.spot(near) - click).manhattanLength() <= 9:
            self.person = near
        else:
            self.place = next((c for c in self.city.places if self.box(c, 1.0).contains(click)), None)
        self.picked.emit(self.person or self.place)
        self.update()


class Sparkline(QWidget):
    def __init__(self):
        super().__init__()
        self.values = []
        self.setFixedHeight(60)

    def paintEvent(self, event):
        if len(self.values) < 2:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.ACCENT), 1.5))
        top, step = max(max(self.values), 1), self.width() / 143
        painter.drawPolyline(QPolygonF([QPointF(i * step, self.height() - 2 - v / top * (self.height() - 4))
                                        for i, v in enumerate(self.values)]))
