"""Exact Steps view: Gauss-Jordan with fractions, run in a worker process."""
from __future__ import annotations

from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from ..core.errors import MatrixError
from ..core.steps import MODES, run_mode
from . import theme
from .calculator_page import CalculatorPage
from .widgets import ProgressLine, Toast
from .workers import run_process

HINT = ("Exact arithmetic with fractions: every row operation is shown.\n"
        "Enter entries such as 1/3 or 0.25 in matrix A (and B for systems), then press Show steps.\n"
        "Limited to 12x12 matrices.")


class StepsPage(QWidget):
    def __init__(self, calc: CalculatorPage):
        super().__init__()
        self.calc = calc
        self._running = False
        self.mode = QComboBox()
        self.mode.addItems(list(MODES))
        self.go = QPushButton("Show steps")
        self.go.setObjectName("primary")
        self.go.clicked.connect(self.run)
        self.progress = ProgressLine()
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setStyleSheet(f"font-family: {theme.FONT_MONO};")
        self.out.setPlainText(HINT)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(QLabel("Mode"))
        bar.addWidget(self.mode, 1)
        bar.addWidget(self.go)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)
        root.addLayout(bar)
        root.addWidget(self.progress)
        root.addWidget(self.out, 1)

    def run(self, _checked: bool = False) -> None:
        if self._running:
            return
        try:
            A = self.calc.A.get_fractions()
            B = self.calc.B.get_fractions()
        except MatrixError as e:
            Toast.show_message(self, str(e), kind="error")
            return
        self._running = True
        self.go.setEnabled(False)
        self.progress.set_indeterminate(True)
        run_process(run_mode, self.mode.currentIndex(), A, B, on_result=self.out.setPlainText,
                    on_error=self._on_error, on_done=self._on_done, owner=self)

    def _on_error(self, message: str) -> None:
        text = message.removeprefix("MatrixError: ")
        self.out.setPlainText(f"Error: {text}")
        Toast.show_message(self, text, kind="error")

    def _on_done(self) -> None:
        self._running = False
        self.go.setEnabled(True)
        self.progress.set_indeterminate(False)
