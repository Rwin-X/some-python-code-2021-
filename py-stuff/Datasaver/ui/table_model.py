"""Qt table model over the store's record list, plus the category filter."""
from __future__ import annotations

from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QSortFilterProxyModel,
    Qt,
    pyqtSignal,
)

from core.models import DEFAULT_CATEGORY, Record

COLUMNS = (
    ("Title", "title"),
    ("Category", "category"),
    ("Content", "content"),
    ("Created", "created_at"),
)
CONTENT_COLUMN = 2


class RecordTableModel(QAbstractTableModel):
    """Edits the given list in place; emits `changed` after every mutation."""

    changed = pyqtSignal()

    def __init__(self, records: list[Record], parent=None) -> None:
        super().__init__(parent)
        self._records = records

    @property
    def records(self) -> list[Record]:
        return self._records

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._records)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return COLUMNS[section][0]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        value = getattr(self._records[index.row()], COLUMNS[index.column()][1])
        if role == Qt.ItemDataRole.DisplayRole:
            return value.replace("\r", " ").replace("\n", " ")
        if role in (Qt.ItemDataRole.EditRole, Qt.ItemDataRole.ToolTipRole):
            return value
        return None

    def flags(self, index):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.isValid() and COLUMNS[index.column()][1] != "created_at":
            base |= Qt.ItemFlag.ItemIsEditable
        return base

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:
        if role != Qt.ItemDataRole.EditRole or not index.isValid():
            return False
        name = COLUMNS[index.column()][1]
        text = str(value) if name == "content" else str(value).strip()
        if name == "title" and not text:
            return False
        if name == "category" and not text:
            text = DEFAULT_CATEGORY
        setattr(self._records[index.row()], name, text)
        self.dataChanged.emit(index, index)
        self.changed.emit()
        return True

    def add_records(self, new_records: list[Record]) -> None:
        if not new_records:
            return
        first = len(self._records)
        self.beginInsertRows(QModelIndex(), first, first + len(new_records) - 1)
        self._records.extend(new_records)
        self.endInsertRows()
        self.changed.emit()

    def remove_rows(self, rows) -> None:
        # Delete from the bottom so earlier indexes stay valid.
        for row in sorted(set(rows), reverse=True):
            self.beginRemoveRows(QModelIndex(), row, row)
            del self._records[row]
            self.endRemoveRows()
        self.changed.emit()


class CategoryFilterProxy(QSortFilterProxyModel):
    """Exact (case-insensitive) category filter; None shows everything."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._key: str | None = None

    def set_category(self, name: str | None) -> None:
        self._key = name.casefold() if name else None
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent) -> bool:
        if self._key is None:
            return True
        record = self.sourceModel().records[source_row]
        return record.category.casefold() == self._key
