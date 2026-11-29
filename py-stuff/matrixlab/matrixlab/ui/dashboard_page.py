"""Dashboard view: heatmap, spectrum, singular values and stat tiles for one matrix."""
from __future__ import annotations

import numpy as np
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from ..core.analysis import TILE_KEYS, WIDE_KEYS, DashData, compute_dash
from ..core.errors import MatrixError
from .calculator_page import CalculatorPage
from .charts import BarWidget, HeatmapWidget, SpectrumWidget
from .icons import IconButton
from .widgets import Card, EmptyState, ProgressLine, StatTile, Toast, Toggle
from .workers import run_task


def _make_job(M: np.ndarray):
    def job(ctx):
        return compute_dash(M, ctx.check)
    return job


def _titled(title: str, widget: QWidget) -> Card:
    card = Card()
    label = QLabel(title)
    label.setObjectName("heading")
    card.body.addWidget(label)
    card.body.addWidget(widget, 1)
    return card


class DashboardPage(QWidget):
    def __init__(self, calc: CalculatorPage):
        super().__init__()
        self.calc = calc
        self._job = None

        self.source = QComboBox()
        self.source.addItems(["Matrix A", "Matrix B", "Last result"])
        self.source.currentIndexChanged.connect(self.refresh)
        self.live = Toggle(True)
        refresh = IconButton("refresh", tooltip="Refresh now")
        refresh.clicked.connect(self.refresh)
        self.progress = ProgressLine()

        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(QLabel("Source"))
        bar.addWidget(self.source)
        bar.addSpacing(12)
        bar.addWidget(QLabel("Live update"))
        bar.addWidget(self.live)
        bar.addStretch()
        bar.addWidget(refresh)

        self.heat, self.spec, self.sv = HeatmapWidget(), SpectrumWidget(), BarWidget()
        right = QSplitter(Qt.Orientation.Vertical)
        right.addWidget(_titled("Eigenvalues (complex plane)", self.spec))
        right.addWidget(_titled("Singular values", self.sv))
        charts = QSplitter(Qt.Orientation.Horizontal)
        charts.addWidget(_titled("Heatmap  (accent = positive, red = negative)", self.heat))
        charts.addWidget(right)
        charts.setSizes([560, 420])

        self.tiles: dict[str, StatTile] = {}
        grid = QGridLayout()
        grid.setSpacing(8)
        for idx, key in enumerate(TILE_KEYS):
            self.tiles[key] = StatTile(key, "-")
            grid.addWidget(self.tiles[key], idx // 4, idx % 4)
        base = (len(TILE_KEYS) + 3) // 4
        for idx, key in enumerate(WIDE_KEYS):
            self.tiles[key] = StatTile(key, "-")
            grid.addWidget(self.tiles[key], base + idx, 0, 1, 4)
        tiles_host = QWidget()
        tiles_host.setLayout(grid)

        self.message = QLabel("")
        self.message.setObjectName("secondary")
        self.stack = QStackedWidget()
        self.stack.addWidget(EmptyState("info", "Nothing to analyse yet",
                                        "Run an operation in the Calculator, then choose Last result."))
        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(12)
        cl.addWidget(charts, 3)
        cl.addWidget(tiles_host)
        self.stack.addWidget(content)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)
        root.addLayout(bar)
        root.addWidget(self.progress)
        root.addWidget(self.message)
        root.addWidget(self.stack, 1)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.refresh)
        calc.matrices_changed.connect(self.schedule)
        calc.result_changed.connect(self.schedule)

    def schedule(self) -> None:
        """Debounced live refresh while this page is visible."""
        if self.live.isChecked() and self.isVisible():
            self._timer.start()

    def _fetch(self) -> np.ndarray | None:
        i = self.source.currentIndex()
        if i == 0:
            return self.calc.get_a()
        if i == 1:
            return self.calc.get_b()
        return self.calc.last_result

    def refresh(self, _arg=None) -> None:
        self.message.setText("")
        try:
            M = self._fetch()
        except MatrixError as e:
            self.message.setText(str(e))
            return
        if M is None:
            self.stack.setCurrentIndex(0)
            return
        if self._job is not None:
            self._job.cancel()
        self.progress.set_indeterminate(True)
        self._job = run_task(_make_job(M), on_result=self._show, on_error=self._on_error,
                             on_done=self._on_done, owner=self)

    def _on_done(self) -> None:
        self._job = None
        self.progress.set_indeterminate(False)

    def _on_error(self, message: str) -> None:
        self.message.setText(message)
        Toast.show_message(self, message, kind="error")

    def _show(self, data: DashData) -> None:
        self.stack.setCurrentIndex(1)
        self.heat.set_matrix(data.heat)
        self.sv.set_values(data.singular)
        self.spec.set_values(data.eigen)
        for key, tile in self.tiles.items():
            tile.set_value(data.stats.get(key, "-"))
