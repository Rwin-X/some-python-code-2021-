"""Editable matrix card: size controls, fill actions, paste and CSV import/export."""
from __future__ import annotations

import csv
import re

import numpy as np
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QPushButton, QSpinBox,
                             QTableView)

from ..core.errors import MatrixError
from ..core.numfmt import parse_cell
from .icons import IconButton
from .matrix_model import MatrixModel
from .widgets import Card, Toast

MAX_DIM = 100


def configure_table(view: QTableView, cell_w: int = 66) -> None:
    view.horizontalHeader().setDefaultSectionSize(cell_w)
    view.verticalHeader().setDefaultSectionSize(28)
    view.setAlternatingRowColors(False)


class MatrixEditor(Card):
    changed = pyqtSignal()

    def __init__(self, name: str, rows: int = 3, cols: int = 3):
        super().__init__()
        self.name = name
        self.model = MatrixModel(rows, cols, editable=True, name=name, parent=self)
        self.model.edited.connect(self.changed)

        title = QLabel(f"Matrix {name}")
        title.setObjectName("heading")
        self.rows_spin, self.cols_spin = QSpinBox(), QSpinBox()
        for spin, value in ((self.rows_spin, rows), (self.cols_spin, cols)):
            spin.setRange(1, MAX_DIM)
            spin.setFixedWidth(68)
            spin.setValue(value)
            spin.valueChanged.connect(self._on_size)

        paste = IconButton("copy", tooltip="Paste matrix from clipboard")
        paste.clicked.connect(self.paste)
        load = IconButton("upload", tooltip="Import CSV")
        load.clicked.connect(self.import_csv)
        save = IconButton("download", tooltip="Export CSV")
        save.clicked.connect(self.export_csv)

        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(title)
        head.addStretch()
        head.addWidget(QLabel("Rows"))
        head.addWidget(self.rows_spin)
        head.addWidget(QLabel("Cols"))
        head.addWidget(self.cols_spin)
        head.addWidget(paste)
        head.addWidget(load)
        head.addWidget(save)
        self.body.addLayout(head)

        self.view = QTableView()
        self.view.setModel(self.model)
        configure_table(self.view)
        self.body.addWidget(self.view, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        for text, slot in (("Zeros", self.fill_zeros), ("Ones", self.fill_ones), ("Identity", self.fill_identity),
                           ("Random", self.fill_random), ("Transpose", self.transpose_in_place)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            actions.addWidget(b)
        self.body.addLayout(actions)

    # -- API --
    def get_fractions(self):
        return self.model.to_fractions()

    def get_array(self) -> np.ndarray:
        return self.model.to_array()

    def set_array(self, M) -> None:
        M = np.atleast_2d(np.asarray(M))
        if np.iscomplexobj(M):
            if not np.allclose(M.imag, 0):
                raise MatrixError("Complex matrices cannot be loaded into the editor.")
            M = M.real
        if M.shape[0] > MAX_DIM or M.shape[1] > MAX_DIM:
            raise MatrixError(f"The editor supports up to {MAX_DIM}x{MAX_DIM}.")
        for spin, value in ((self.rows_spin, M.shape[0]), (self.cols_spin, M.shape[1])):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        self.model.set_array(M)

    # -- slots --
    def _on_size(self, _value: int = 0) -> None:
        self.model.resize(self.rows_spin.value(), self.cols_spin.value())

    def fill_zeros(self, _checked: bool = False) -> None:
        self.model.fill(lambda i, j: "0")

    def fill_ones(self, _checked: bool = False) -> None:
        self.model.fill(lambda i, j: "1")

    def fill_identity(self, _checked: bool = False) -> None:
        self.model.fill(lambda i, j: "1" if i == j else "0")

    def fill_random(self, _checked: bool = False) -> None:
        r, c = self.model.shape()
        rnd = np.random.randint(-9, 10, (r, c))
        self.model.fill(lambda i, j: str(int(rnd[i, j])))

    def _error(self, text: str) -> None:
        Toast.show_message(self, text, kind="error")

    def transpose_in_place(self, _checked: bool = False) -> None:
        try:
            self.set_array(self.get_array().T)
        except MatrixError as e:
            self._error(str(e))

    @staticmethod
    def _rows_to_array(rows: list[list[str]]) -> np.ndarray:
        w = max(len(r) for r in rows)
        return np.array([[float(parse_cell(r[j])) if j < len(r) else 0.0 for j in range(w)] for r in rows])

    def paste(self, _checked: bool = False) -> None:
        txt = QApplication.clipboard().text().strip()
        txt = re.sub(r"\]\s*,?\s*\[", "\n", txt)
        txt = re.sub(r"[\[\]\(\)]", "", txt)
        rows = [[t for t in re.split(r"[\t;, ]+", ln.strip()) if t] for ln in txt.splitlines() if ln.strip()]
        if not rows:
            self._error("The clipboard is empty.")
            return
        try:
            self.set_array(self._rows_to_array(rows))
        except (ValueError, ZeroDivisionError, MatrixError):
            self._error("The clipboard does not contain a valid matrix.")

    def import_csv(self, _checked: bool = False) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import CSV", "", "CSV (*.csv *.txt)")
        if not path:
            return
        try:
            with open(path, newline="", encoding="utf-8") as f:
                rows = [r for r in csv.reader(f) if r]
            self.set_array(self._rows_to_array(rows))
        except (OSError, ValueError, ZeroDivisionError, MatrixError) as e:
            self._error(f"Import failed: {e}")

    def export_csv(self, _checked: bool = False) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", f"matrix_{self.name}.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(self.model.to_text_rows())
        except OSError as e:
            self._error(f"Export failed: {e}")
