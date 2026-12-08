"""Main window: category list, record table, entry form, import/export."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PyQt6.QtCore import QThreadPool, Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizeGrip,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from core.formats import FORMATS, export_records, format_for_path, import_records
from core.models import DEFAULT_CATEGORY, Record, Store, category_counts
from ui.table_model import CONTENT_COLUMN, CategoryFilterProxy, RecordTableModel
from ui.widgets.title_bar import TitleBar
from ui.workers import TaskRunnable

APP_TITLE = "Data Saver"
_KEY_ROLE = Qt.ItemDataRole.UserRole          # casefolded category, "" for All
_NAME_ROLE = Qt.ItemDataRole.UserRole + 1     # display name of the category


class MainWindow(QMainWindow):
    def __init__(self, store: Store) -> None:
        super().__init__()
        self._store = store
        self._pool = QThreadPool.globalInstance()
        self._pending: dict[int, tuple[TaskRunnable, object]] = {}
        self._next_token = 0

        self.setWindowTitle(APP_TITLE)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)

        self._model = RecordTableModel(store.records, self)
        self._proxy = CategoryFilterProxy(self)
        self._proxy.setSourceModel(self._model)

        self._build_ui()
        self._model.changed.connect(self._on_data_changed)
        self._refresh_categories()
        self.resize(1000, 620)

    # --- construction -----------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(TitleBar(self, APP_TITLE))

        body = QHBoxLayout()
        body.setContentsMargins(16, 16, 16, 8)
        body.setSpacing(16)
        body.addLayout(self._build_sidebar())
        body.addLayout(self._build_main_column(), 1)
        root.addLayout(body, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(16, 0, 4, 4)
        self._status = QLabel("")
        self._status.setObjectName("tertiaryLabel")
        footer.addWidget(self._status)
        footer.addStretch()
        footer.addWidget(QSizeGrip(self))
        root.addLayout(footer)

        self.setCentralWidget(central)

    def _build_sidebar(self) -> QVBoxLayout:
        layout = QVBoxLayout()
        layout.setSpacing(8)
        caption = QLabel("CATEGORIES")
        caption.setObjectName("tertiaryLabel")
        self._category_list = QListWidget()
        self._category_list.setFixedWidth(200)
        self._category_list.currentRowChanged.connect(self._apply_filter)
        layout.addWidget(caption)
        layout.addWidget(self._category_list, 1)
        return layout

    def _build_main_column(self) -> QVBoxLayout:
        column = QVBoxLayout()
        column.setSpacing(12)

        toolbar = QHBoxLayout()
        self._import_btn = QPushButton("Import")
        self._export_btn = QPushButton("Export")
        self._delete_btn = QPushButton("Delete selected")
        self._delete_btn.setObjectName("destructiveAction")
        self._import_btn.clicked.connect(self._import)
        self._export_btn.clicked.connect(self._export)
        self._delete_btn.clicked.connect(self._delete_selected)
        toolbar.addWidget(self._import_btn)
        toolbar.addWidget(self._export_btn)
        toolbar.addStretch()
        toolbar.addWidget(self._delete_btn)
        column.addLayout(toolbar)

        self._table = QTableView()
        self._table.setModel(self._proxy)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        self._table.setShowGrid(False)
        self._table.setWordWrap(False)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(CONTENT_COLUMN, QHeaderView.ResizeMode.Stretch)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)  # keep insertion order until clicked
        self._table.setSortingEnabled(True)
        self._table.setColumnWidth(0, 200)
        self._table.setColumnWidth(1, 140)
        self._table.setColumnWidth(3, 175)
        column.addWidget(self._table, 1)

        form = QHBoxLayout()
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("Title")
        self._category_combo = QComboBox()
        self._category_combo.setEditable(True)
        self._category_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self._category_combo.lineEdit().setPlaceholderText("Category")
        self._content_edit = QLineEdit()
        self._content_edit.setPlaceholderText("Content")
        add_btn = QPushButton("Add")
        add_btn.setObjectName("primaryAction")
        add_btn.clicked.connect(self._add_record)
        self._title_edit.returnPressed.connect(self._add_record)
        self._content_edit.returnPressed.connect(self._add_record)
        form.addWidget(self._title_edit, 2)
        form.addWidget(self._category_combo, 1)
        form.addWidget(self._content_edit, 3)
        form.addWidget(add_btn)
        column.addLayout(form)
        return column

    # --- categories and filtering -----------------------------------------

    def _selected_key(self) -> str:
        item = self._category_list.currentItem()
        return item.data(_KEY_ROLE) if item else ""

    def _refresh_categories(self) -> None:
        current_key = self._selected_key()
        counts = category_counts(self._store.records)

        self._category_list.blockSignals(True)
        self._category_list.clear()
        entries = [("", "", f"All  ({len(self._store.records)})")]
        entries += [(name.casefold(), name, f"{name}  ({count})") for name, count in counts]
        selected_row = 0
        for row, (key, name, label) in enumerate(entries):
            item = QListWidgetItem(label)
            item.setData(_KEY_ROLE, key)
            item.setData(_NAME_ROLE, name)
            self._category_list.addItem(item)
            if key == current_key:
                selected_row = row
        self._category_list.setCurrentRow(selected_row)
        self._category_list.blockSignals(False)

        typed = self._category_combo.currentText()
        self._category_combo.clear()
        self._category_combo.addItems([name for name, _ in counts])
        self._category_combo.setCurrentText(typed)

        self._apply_filter()

    def _apply_filter(self, *_args) -> None:
        item = self._category_list.currentItem()
        name = item.data(_NAME_ROLE) if item else ""
        self._proxy.set_category(name or None)
        if name:
            self._category_combo.setCurrentText(name)
        self._update_status()

    def _update_status(self) -> None:
        shown, total = self._proxy.rowCount(), len(self._store.records)
        self._status.setText(f"{shown} of {total} records shown")

    def _set_status(self, message: str) -> None:
        self._status.setText(message)

    # --- editing ----------------------------------------------------------

    def _add_record(self) -> None:
        title = self._title_edit.text().strip()
        content = self._content_edit.text()
        if not title and not content.strip():
            return
        category = self._category_combo.currentText().strip() or DEFAULT_CATEGORY
        self._model.add_records([Record(title or "Untitled", category, content)])
        self._title_edit.clear()
        self._content_edit.clear()
        self._title_edit.setFocus()

    def _delete_selected(self) -> None:
        rows = {
            self._proxy.mapToSource(index).row()
            for index in self._table.selectionModel().selectedRows()
        }
        if not rows:
            return
        answer = QMessageBox.question(
            self,
            "Delete records",
            f"Delete {len(rows)} selected record(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._model.remove_rows(rows)

    def _on_data_changed(self) -> None:
        try:
            self._store.save()
        except OSError as exc:
            self._set_status(f"Autosave failed: {exc}")
        self._refresh_categories()

    # --- import / export --------------------------------------------------

    def _visible_records(self) -> list[Record]:
        """Records currently shown, in the table's sort order."""
        rows = (self._proxy.mapToSource(self._proxy.index(r, 0)).row() for r in range(self._proxy.rowCount()))
        return [self._model.records[row] for row in rows]

    def _export(self) -> None:
        visible = self._visible_records()
        if not visible:
            self._set_status("Nothing to export.")
            return
        entries = {fmt.filter: fmt for fmt in FORMATS}
        path, chosen = QFileDialog.getSaveFileName(self, "Export", "records", ";;".join(entries))
        if not path:
            return
        fmt = format_for_path(path)
        if fmt is None:
            fmt = entries.get(chosen, FORMATS[0])
            path += fmt.primary
        snapshot = [replace(r) for r in visible]  # the worker must not see live edits
        name = Path(path).name
        self._run_task(
            export_records,
            (path, snapshot, fmt),
            lambda count: self._set_status(f"Exported {count} record(s) to {name}"),
        )

    def _import(self) -> None:
        readable = [fmt for fmt in FORMATS if fmt.reader]
        patterns = " ".join("*" + ext for fmt in readable for ext in fmt.extensions)
        file_filter = ";;".join(
            [f"Supported files ({patterns})"] + [fmt.filter for fmt in readable] + ["All files (*)"]
        )
        path, _ = QFileDialog.getOpenFileName(self, "Import", "", file_filter)
        if path:
            self._run_task(import_records, (path,), self._on_imported)

    def _on_imported(self, records: list[Record]) -> None:
        if not records:
            self._set_status("No records found. Expected columns: title, category, content, created_at.")
            return
        self._model.add_records(records)
        self._set_status(f"Imported {len(records)} record(s)")

    # --- background tasks -------------------------------------------------

    def _run_task(self, fn, args: tuple, on_done) -> None:
        token = self._next_token
        self._next_token += 1
        task = TaskRunnable(token, fn, *args)
        task.signals.done.connect(self._on_task_done)
        task.signals.failed.connect(self._on_task_failed)
        self._pending[token] = (task, on_done)
        self._set_busy(True)
        self._pool.start(task)

    def _finish_task(self, token: int):
        _task, callback = self._pending.pop(token)
        self._set_busy(bool(self._pending))
        return callback

    def _on_task_done(self, token: int, result) -> None:
        self._finish_task(token)(result)

    def _on_task_failed(self, token: int, message: str) -> None:
        self._finish_task(token)
        self._set_status("Operation failed.")
        QMessageBox.warning(self, APP_TITLE, message)

    def _set_busy(self, busy: bool) -> None:
        self._import_btn.setEnabled(not busy)
        self._export_btn.setEnabled(not busy)

    def closeEvent(self, event) -> None:
        self._pool.waitForDone(3000)
        try:
            self._store.save()
        except OSError:
            pass
        super().closeEvent(event)
