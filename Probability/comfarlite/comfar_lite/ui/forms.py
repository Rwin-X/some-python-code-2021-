"""Small form helpers used by the views."""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QDoubleSpinBox, QFormLayout, QHeaderView, QLabel,
                             QTableWidget, QTableWidgetItem)

from ..core.i18n import digits, parse_number, tr
from .widgets import Card

RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def pct_spin(maximum: float = 100.0, minimum: float = 0.0) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(minimum, maximum)
    s.setDecimals(1)
    s.setSingleStep(0.5)
    s.setSuffix(" %")
    return s


class FormCard(Card):
    """Card with a heading and a label/field form; labels follow the language."""

    def __init__(self, title_key: str) -> None:
        super().__init__()
        self.title_key = title_key
        self.title = QLabel()
        self.title.setObjectName("heading")
        self.body.addWidget(self.title)
        self.form = QFormLayout()
        self.form.setVerticalSpacing(8)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.body.addLayout(self.form)
        self._rows: list = []

    def add(self, key: str, widget):
        label = QLabel()
        self.form.addRow(label, widget)
        self._rows.append((key, label))
        return widget

    def retranslate(self, lang: str) -> None:
        self.title.setText(tr(self.title_key, lang))
        for key, label in self._rows:
            label.setText(tr(key, lang))


class Tile(Card):
    """Caption plus a large value."""

    def __init__(self, caption_key: str) -> None:
        super().__init__(padding=(14, 12, 14, 12), spacing=4)
        self.caption_key = caption_key
        self.caption = QLabel()
        self.caption.setObjectName("tertiary")
        self.caption.setWordWrap(True)
        self.value = QLabel("-")
        self.value.setObjectName("statValue")
        self.body.addWidget(self.caption)
        self.body.addWidget(self.value)

    def retranslate(self, lang: str) -> None:
        self.caption.setText(tr(self.caption_key, lang))

    def set_value(self, text: str) -> None:
        self.value.setText(text)


class EditableTable(QTableWidget):
    """A few hundred rows at most. kinds: 'text', 'num', 'int' per column."""

    edited = pyqtSignal()

    def __init__(self, kinds: list) -> None:
        super().__init__(0, len(kinds))
        self.kinds = kinds
        self.lang = "en"
        self._loading = False
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.itemChanged.connect(self._item_changed)

    def set_headers(self, labels: list) -> None:
        self.setHorizontalHeaderLabels(labels)

    def _text(self, kind: str, value) -> str:
        if kind == "text":
            return str(value)
        s = f"{float(value):.2f}".rstrip("0").rstrip(".")
        return digits(s if s not in ("", "-0") else "0", self.lang)

    def _append(self, row: list) -> None:
        r = self.rowCount()
        self.insertRow(r)
        for c, (kind, value) in enumerate(zip(self.kinds, row)):
            item = QTableWidgetItem(self._text(kind, value))
            if kind != "text":
                item.setTextAlignment(RIGHT)
            self.setItem(r, c, item)

    def set_rows(self, rows: list, lang: str) -> None:
        self.lang = lang
        self._loading = True
        self.setRowCount(0)
        for row in rows:
            self._append(row)
        self._loading = False

    def add_blank(self, defaults: list) -> None:
        self._loading = True
        self._append(defaults)
        self._loading = False
        self.edited.emit()

    def remove_current(self) -> None:
        r = self.currentRow()
        if r >= 0:
            self.removeRow(r)
            self.edited.emit()

    def values(self) -> list:
        out = []
        for r in range(self.rowCount()):
            row = []
            for c, kind in enumerate(self.kinds):
                item = self.item(r, c)
                text = item.text() if item else ""
                if kind == "text":
                    row.append(text.strip())
                else:
                    try:
                        v = parse_number(text)
                    except ValueError:
                        v = 0.0
                    row.append(int(v) if kind == "int" else v)
            out.append(row)
        return out

    def _item_changed(self, _item) -> None:
        if not self._loading:
            self.edited.emit()
