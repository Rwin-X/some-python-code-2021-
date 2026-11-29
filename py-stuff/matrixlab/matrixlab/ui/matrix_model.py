"""Model/View backing for matrix tables (editable input or read-only results)."""
from __future__ import annotations

from fractions import Fraction

import numpy as np
from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt, pyqtSignal
from PyQt6.QtGui import QColor

from ..core.errors import MatrixError
from ..core.numfmt import fmt, parse_cell
from . import theme


class MatrixModel(QAbstractTableModel):
    """Stores cell text. Invalid text in an editable model is tinted with the danger color."""

    edited = pyqtSignal()

    def __init__(self, rows: int = 3, cols: int = 3, *, editable: bool = True, name: str = "", parent=None):
        super().__init__(parent)
        self._editable = editable
        self._name = name
        self._cells: list[list[str]] = [["0"] * cols for _ in range(rows)]
        self._bad: set[tuple[int, int]] = set()

    # -- Qt model interface --
    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._cells)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() or not self._cells else len(self._cells[0])

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        r, c = index.row(), index.column()
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return self._cells[r][c]
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignCenter)
        if role == Qt.ItemDataRole.BackgroundRole and (r, c) in self._bad:
            color = QColor(theme.DANGER)
            color.setAlpha(90)
            return color
        return None

    def flags(self, index):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        return base | Qt.ItemFlag.ItemIsEditable if self._editable else base

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:
        if not self._editable or role != Qt.ItemDataRole.EditRole or not index.isValid():
            return False
        r, c = index.row(), index.column()
        self._cells[r][c] = str(value)
        self._validate(r, c)
        self.dataChanged.emit(index, index)
        self.edited.emit()
        return True

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            return str(section + 1)
        return None

    # -- helpers --
    def _validate(self, r: int, c: int) -> None:
        try:
            parse_cell(self._cells[r][c])
            self._bad.discard((r, c))
        except (ValueError, ZeroDivisionError):
            self._bad.add((r, c))

    def _revalidate_all(self) -> None:
        self._bad.clear()
        if self._editable:
            for r, row in enumerate(self._cells):
                for c in range(len(row)):
                    self._validate(r, c)

    # -- public API --
    def shape(self) -> tuple[int, int]:
        return self.rowCount(), self.columnCount()

    def resize(self, rows: int, cols: int) -> None:
        old_r, old_c = self.shape()
        self.beginResetModel()
        grid = [[(self._cells[i][j] if i < old_r and j < old_c else "0") for j in range(cols)] for i in range(rows)]
        self._cells = grid
        self._revalidate_all()
        self.endResetModel()
        self.edited.emit()

    def fill(self, fn) -> None:
        r, c = self.shape()
        self.beginResetModel()
        self._cells = [[fn(i, j) for j in range(c)] for i in range(r)]
        self._bad.clear()
        self.endResetModel()
        self.edited.emit()

    def set_array(self, M, prec: int = 10) -> None:
        M = np.atleast_2d(np.asarray(M))
        self.beginResetModel()
        self._cells = [[fmt(v, prec) for v in row] for row in M]
        self._revalidate_all()
        self.endResetModel()
        self.edited.emit()

    def clear_display(self) -> None:
        self.beginResetModel()
        self._cells = []
        self._bad.clear()
        self.endResetModel()

    def to_fractions(self) -> list[list[Fraction]]:
        out = []
        for i, row in enumerate(self._cells):
            vals = []
            for j, text in enumerate(row):
                try:
                    vals.append(parse_cell(text))
                except (ValueError, ZeroDivisionError):
                    raise MatrixError(f"Matrix {self._name}: invalid value '{text}' at row {i + 1}, column {j + 1}.")
            out.append(vals)
        return out

    def to_array(self) -> np.ndarray:
        return np.array([[float(v) for v in r] for r in self.to_fractions()], dtype=float)

    def to_text_rows(self) -> list[list[str]]:
        return [row[:] for row in self._cells]
