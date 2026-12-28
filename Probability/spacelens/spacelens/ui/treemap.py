from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QToolTip, QWidget

from ..core.scan import TYPES, human, layout
from . import theme

KINDS = ["Folder", *TYPES, "Other"]


class TreeMap(QWidget):
    opened = pyqtSignal(object)
    picked = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.node, self.hover, self.cells = None, None, []
        self.setMouseTracking(True)

    def show_node(self, node):
        self.node, self.hover = node, None
        self._build()

    def _build(self):
        items = [c for c in self.node.children if c.size][:150] if self.node else []
        self.cells = [(n, QRectF(*r).adjusted(1, 1, -1, -1))
                      for n, r in layout(items, 0, 0, self.width(), self.height())]
        self.update()

    def resizeEvent(self, event):
        self._build()

    def paintEvent(self, event):
        p = QPainter(self)
        for node, rect in self.cells:
            base = QColor(theme.ACCENT)
            lead = node
            while lead.children:
                lead = lead.children[0]
            hue = (base.hsvHue() + KINDS.index(lead.kind) * 40) % 360
            p.fillRect(rect, QColor.fromHsv(hue, 120, 130 if node is self.hover else 95))
            if rect.width() > 60 and rect.height() > 34:
                p.setPen(QColor(theme.TEXT_PRIMARY))
                box = rect.adjusted(6, 4, -6, -4)
                name = p.fontMetrics().elidedText(node.name, Qt.TextElideMode.ElideMiddle, int(box.width()))
                p.drawText(box, Qt.AlignmentFlag.AlignTop, f"{name}\n{human(node.size)}")

    def _at(self, pos):
        return next((n for n, r in self.cells if r.contains(pos)), None)

    def mouseMoveEvent(self, event):
        node = self._at(event.position())
        if node is not self.hover:
            self.hover = node
            self.update()
            if node:
                QToolTip.showText(event.globalPosition().toPoint(), f"{node.path}\n{human(node.size)}", self)

    def mousePressEvent(self, event):
        node = self._at(event.position())
        if not node:
            return
        self.picked.emit(node)
        if node.is_dir and event.button() == Qt.MouseButton.LeftButton:
            self.opened.emit(node)
