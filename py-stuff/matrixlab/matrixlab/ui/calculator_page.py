"""Calculator view: two editable matrices, operations, result table and log."""
from __future__ import annotations


import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QSplitter, QStackedWidget, QTableView, QVBoxLayout, QWidget)

from ..core.errors import MatrixError
from ..core.numfmt import fmt, matrix_text
from ..core.ops import BINARY_OPS, UNARY_OPS, Result
from . import theme
from .editor import MatrixEditor, configure_table
from .icons import IconButton
from .matrix_model import MatrixModel
from .widgets import Card, EmptyState, ProgressLine, Toast
from .workers import run_task

QUICK = (
    ("A + B", "b", "A + B"), ("A - B", "b", "A - B"), ("A x B", "b", "A x B"),
    ("det", "u", "Determinant"), ("inverse", "u", "Inverse"), ("transpose", "u", "Transpose"),
    ("rank", "u", "Rank and nullity"), ("eigen", "u", "Eigenvalues and eigenvectors"),
    ("RREF", "u", "RREF (row-reduced echelon)"),
)


def _make_job(fn, args):
    """Build a run_task job that forwards ctx.check to the core operation."""
    def job(ctx):
        return fn(*args, ctx.check)
    return job


class CalculatorPage(QWidget):
    matrices_changed = pyqtSignal()
    result_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.last_result: np.ndarray | None = None
        self._result: Result | None = None
        self._job = None

        self.A, self.B = MatrixEditor("A"), MatrixEditor("B")
        self.A.changed.connect(self.matrices_changed)
        self.B.changed.connect(self.matrices_changed)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)
        root.addWidget(self._build_ops())

        editors = QWidget()
        row = QHBoxLayout(editors)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        row.addWidget(self.A)
        row.addWidget(self.B)

        bottom = QSplitter(Qt.Orientation.Horizontal)
        bottom.addWidget(self._build_result())
        bottom.addWidget(self._build_log())
        bottom.setSizes([520, 520])

        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(editors)
        split.addWidget(bottom)
        split.setSizes([330, 300])
        root.addWidget(split, 1)

    # -- construction --
    def _build_ops(self) -> Card:
        card = Card()
        self.src = QComboBox()
        self.src.addItems(["A", "B", "Last result"])
        self.k = QDoubleSpinBox()
        self.k.setRange(-1e9, 1e9)
        self.k.setDecimals(6)
        self.k.setValue(2)
        self.unary = QComboBox()
        self.unary.addItems(list(UNARY_OPS))
        self.binary = QComboBox()
        self.binary.addItems(list(BINARY_OPS))
        self.run_u, self.run_b = QPushButton("Run"), QPushButton("Run")
        for b in (self.run_u, self.run_b):
            b.setObjectName("primary")
        self.run_u.clicked.connect(self._on_run_unary)
        self.run_b.clicked.connect(self._on_run_binary)
        self.stop = IconButton("stop", tooltip="Cancel the running operation")
        self.stop.clicked.connect(self._on_stop)
        self.stop.setEnabled(False)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        for w in (QLabel("Unary op on"), self.src, QLabel("k / n"), self.k):
            r1.addWidget(w)
        r1.addWidget(self.unary, 1)
        r1.addWidget(self.run_u)
        r1.addWidget(self.stop)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        r2.addWidget(QLabel("Binary op (A, B)"))
        r2.addWidget(self.binary, 1)
        r2.addWidget(self.run_b)

        r3 = QHBoxLayout()
        r3.setSpacing(6)
        cap = QLabel("Quick")
        cap.setObjectName("secondary")
        r3.addWidget(cap)
        self._quick_buttons: list[QPushButton] = []
        for label, kind, name in QUICK:
            b = QPushButton(label)
            b.setProperty("kind", kind)
            b.setProperty("opname", name)
            b.clicked.connect(self._on_quick)
            self._quick_buttons.append(b)
            r3.addWidget(b)
        r3.addStretch()

        self.progress = ProgressLine()
        for layout in (r1, r2, r3):
            card.body.addLayout(layout)
        card.body.addWidget(self.progress)
        return card

    def _build_result(self) -> Card:
        card = Card()
        title = QLabel("Result")
        title.setObjectName("heading")
        self.res_combo = QComboBox()
        self.res_combo.currentIndexChanged.connect(self._show_selected)
        to_a, to_b = QPushButton("To A"), QPushButton("To B")
        to_a.clicked.connect(self._send_to_a)
        to_b.clicked.connect(self._send_to_b)
        copy = IconButton("copy", tooltip="Copy result as tab-separated text")
        copy.clicked.connect(self._copy)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(title)
        head.addWidget(self.res_combo, 1)
        head.addWidget(to_a)
        head.addWidget(to_b)
        head.addWidget(copy)
        card.body.addLayout(head)

        self.res_model = MatrixModel(0, 0, editable=False, parent=self)
        self.res_model.clear_display()
        self.res_view = QTableView()
        self.res_view.setModel(self.res_model)
        configure_table(self.res_view, 84)
        self.res_stack = QStackedWidget()
        self.res_stack.addWidget(EmptyState("play", "No result yet", "Run an operation to see it here."))
        self.res_stack.addWidget(self.res_view)
        card.body.addWidget(self.res_stack, 1)
        return card

    def _build_log(self) -> Card:
        card = Card()
        title = QLabel("Log")
        title.setObjectName("heading")
        clear = QPushButton("Clear")
        clear.clicked.connect(self._clear_log)
        head = QHBoxLayout()
        head.addWidget(title)
        head.addStretch()
        head.addWidget(clear)
        card.body.addLayout(head)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setStyleSheet(f"font-family: {theme.FONT_MONO};")
        card.body.addWidget(self.log_view, 1)
        return card

    # -- inputs --
    def get_a(self) -> np.ndarray:
        return self.A.get_array()

    def get_b(self) -> np.ndarray:
        return self.B.get_array()

    def _unary_source(self) -> np.ndarray:
        s = self.src.currentIndex()
        if s == 0:
            return self.get_a()
        if s == 1:
            return self.get_b()
        if self.last_result is None:
            raise MatrixError("No result yet: run an operation first.")
        if np.iscomplexobj(self.last_result) and not np.allclose(self.last_result.imag, 0):
            raise MatrixError("The last result is complex; operations on it are not supported.")
        return np.real(self.last_result)

    # -- running --
    def _on_run_unary(self, _checked: bool = False) -> None:
        self._start("u", self.unary.currentText(), quick=False)

    def _on_run_binary(self, _checked: bool = False) -> None:
        self._start("b", self.binary.currentText(), quick=False)

    def _on_quick(self, _checked: bool = False) -> None:
        b = self.sender()
        self._start(b.property("kind"), b.property("opname"), quick=True)

    def _on_stop(self, _checked: bool = False) -> None:
        if self._job is not None:
            self._job.cancel()

    def _start(self, kind: str, name: str, quick: bool) -> None:
        if self._job is not None:
            return
        try:
            if kind == "u":
                fn = UNARY_OPS[name]
                args = (self.get_a() if quick else self._unary_source(), self.k.value())
            else:
                fn = BINARY_OPS[name]
                args = (self.get_a(), self.get_b())
        except MatrixError as e:
            self._fail(name, str(e))
            return
        self._current_name = name
        self._set_busy(True)
        self._job = run_task(_make_job(fn, args), on_result=self._on_result, on_error=self._on_error,
                             on_done=self._on_done, owner=self)

    def _set_busy(self, busy: bool) -> None:
        self.progress.set_indeterminate(busy)
        self.stop.setEnabled(busy)
        for b in (self.run_u, self.run_b, *self._quick_buttons):
            b.setEnabled(not busy)

    def _on_done(self) -> None:
        self._job = None
        self._set_busy(False)

    def _on_error(self, message: str) -> None:
        self._fail(self._current_name, message.removeprefix("MatrixError: "))

    def _fail(self, name: str, text: str) -> None:
        self._log(f"Error in {name}: {text}", error=True)
        Toast.show_message(self, text, kind="error")

    def _on_result(self, res: Result) -> None:
        self._result = res
        self.last_result = res.mats[0][1] if res.mats else None
        self.res_combo.blockSignals(True)
        self.res_combo.clear()
        self.res_combo.addItems([label for label, _ in res.mats])
        self.res_combo.blockSignals(False)
        self._show_selected()
        body = res.text + ("\n" if res.text and res.mats else "")
        for label, m in res.mats:
            if m.size > 1:
                body += f"{label} =\n{matrix_text(m)}\n"
        self._log(f"{res.title}\n{body.rstrip()}")
        self.result_changed.emit()

    # -- result panel --
    def _selected(self):
        i = self.res_combo.currentIndex()
        if self._result is not None and 0 <= i < len(self._result.mats):
            return self._result.mats[i][1]
        return None

    def _show_selected(self, _index: int = 0) -> None:
        M = self._selected()
        if M is None:
            self.res_stack.setCurrentIndex(0)
            return
        self.res_model.set_array(M, 8)
        self.res_stack.setCurrentIndex(1)
        self.last_result = M
        self.result_changed.emit()

    def _send(self, editor: MatrixEditor) -> None:
        M = self._selected()
        if M is None:
            return
        try:
            editor.set_array(M)
        except MatrixError as e:
            Toast.show_message(self, str(e), kind="error")

    def _send_to_a(self, _checked: bool = False) -> None:
        self._send(self.A)

    def _send_to_b(self, _checked: bool = False) -> None:
        self._send(self.B)

    def _copy(self, _checked: bool = False) -> None:
        M = self._selected()
        if M is not None:
            QApplication.clipboard().setText("\n".join("\t".join(fmt(v, 10) for v in r) for r in M))
            Toast.show_message(self, "Copied")

    # -- log --
    def _log(self, text: str, error: bool = False) -> None:
        self.log_view.appendPlainText(text + "\n")

    def _clear_log(self, _checked: bool = False) -> None:
        self.log_view.clear()
