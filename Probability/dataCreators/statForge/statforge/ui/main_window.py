from __future__ import annotations

from functools import partial

from PyQt6.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
                             QHeaderView, QLabel, QPlainTextEdit, QPushButton, QSpinBox,
                             QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..core.analysis import answer_key
from ..core.export import export
from ..core.generators import CATALOG, STYLES, cell, generate
from .charts import MODES, Chart
from .frameless import FramelessWindow
from .settings import Settings
from .widgets import SidebarNav, Toast
from .workers import run_task

PREVIEW_ROWS = 500
FILTERS = "CSV (*.csv);;JSON (*.json);;Exercise sheet with answers (*.md)"


def build(kind, n, params, style, level, seed, _ctx):
    data = generate(kind, n, params, style, level, seed)
    return kind, data, answer_key(kind, data, params)


def save(path, data, report, _ctx):
    return export(path, data, report)


class MainWindow(FramelessWindow):
    def __init__(self):
        super().__init__("StatForge")
        self.resize(1140, 720)
        self.settings = Settings("StatForge")
        self.data, self.report, self.task = {}, "", None

        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 16, 0)
        row.setSpacing(16)
        self.body_layout.addWidget(root)

        nav = SidebarNav(width=150)
        for key, icon, text in (("data", "file", "Data"), ("charts", "search", "Charts"),
                                ("answers", "check", "Answer key")):
            nav.add_item(key, icon, text)
        row.addWidget(nav)

        side = QWidget()
        side.setFixedWidth(290)
        form = QFormLayout(side)
        form.setContentsMargins(0, 16, 0, 16)
        self.kind, self.style_box = QComboBox(), QComboBox()
        self.kind.addItems(CATALOG)
        self.style_box.addItems(STYLES)
        self.size, self.level, self.seed = QSpinBox(), QSpinBox(), QSpinBox()
        self.size.setRange(10, 100000)
        self.level.setRange(1, 50)
        self.level.setSuffix(" %")
        self.seed.setRange(0, 999999)
        for label, widget in (("Dataset", self.kind), ("Style", self.style_box), ("Rows", self.size),
                              ("Style level", self.level), ("Seed", self.seed)):
            form.addRow(label, widget)
        self.params = []
        for _ in range(4):
            label, spin = QLabel(), QDoubleSpinBox()
            spin.setRange(-1e6, 1e6)
            spin.setDecimals(3)
            form.addRow(label, spin)
            self.params.append((label, spin))
        for text, slot in (("Generate", self.run), ("New seed", self.next_seed), ("Export", self.save_file)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            form.addRow(button)
        row.addWidget(side)

        self.pages = QStackedWidget()
        self.table = QTableWidget()
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        charts = QWidget()
        column = QVBoxLayout(charts)
        mode, self.chart = QComboBox(), Chart()
        mode.addItems(MODES)
        mode.currentTextChanged.connect(self.chart.set_mode)
        column.addWidget(mode)
        column.addWidget(self.chart, 1)
        self.answers = QPlainTextEdit()
        self.answers.setReadOnly(True)
        for page in (self.table, charts, self.answers):
            self.pages.addWidget(page)
        row.addWidget(self.pages, 1)
        nav.changed.connect(self.show_page)
        nav.set_current("data")

        get = self.settings.get
        self.size.setValue(get("rows", 200, int))
        self.level.setValue(get("level", 5, int))
        self.seed.setValue(get("seed", 1, int))
        self.style_box.setCurrentText(get("style", "Clean", str))
        self.kind.setCurrentText(get("kind", "Normal", str))
        self.settings.restore_geometry(self)
        self.kind.currentTextChanged.connect(self.load_params)
        self.load_params(self.kind.currentText())

    def show_page(self, key: str) -> None:
        self.pages.setCurrentIndex(("data", "charts", "answers").index(key))

    def load_params(self, kind: str) -> None:
        spec = CATALOG[kind]
        for i, (label, spin) in enumerate(self.params):
            used = i < len(spec.params)
            label.setVisible(used)
            spin.setVisible(used)
            if used:
                label.setText(spec.params[i][0])
                spin.setValue(spec.params[i][1])
        self.run()

    def next_seed(self) -> None:
        self.seed.setValue((self.seed.value() + 1) % 1000000)
        self.run()

    def run(self) -> None:
        if self.task:
            self.task.cancel()
        kind = self.kind.currentText()
        params = [spin.value() for _, spin in self.params[:len(CATALOG[kind].params)]]
        job = partial(build, kind, self.size.value(), params, self.style_box.currentText(),
                      self.level.value() / 100, self.seed.value())
        self.task = run_task(job, on_result=self.show_result, on_error=self.show_error, owner=self)

    def show_result(self, result) -> None:
        kind, self.data, self.report = result
        self.answers.setPlainText(self.report)
        self.chart.set_data(self.data, CATALOG[kind].measures[0])
        rows = min(PREVIEW_ROWS, len(next(iter(self.data.values()))))
        self.table.setColumnCount(len(self.data))
        self.table.setRowCount(rows)
        self.table.setHorizontalHeaderLabels(list(self.data))
        for c, values in enumerate(self.data.values()):
            for r in range(rows):
                self.table.setItem(r, c, QTableWidgetItem(cell(values[r])))

    def show_error(self, error) -> None:
        self.data = {}
        self.table.setRowCount(0)
        self.chart.set_data({}, "")
        self.answers.setPlainText(f"Invalid parameters: {error}")
        Toast.show_message(self, "Generation failed. Check the parameters.", kind="error")

    def save_file(self) -> None:
        if not self.data:
            return
        path, chosen = QFileDialog.getSaveFileName(self, "Export", "dataset", FILTERS)
        if not path:
            return
        suffix = chosen[chosen.index("*") + 1:-1]
        if not path.lower().endswith(suffix):
            path += suffix
        run_task(partial(save, path, self.data, self.report), on_result=self.saved,
                 on_error=self.save_failed, owner=self)

    def saved(self, name: str) -> None:
        Toast.show_message(self, f"Saved {name}")

    def save_failed(self, error) -> None:
        Toast.show_message(self, f"Could not save: {error}", kind="error")

    def closeEvent(self, event):
        for key, value in (("rows", self.size.value()), ("level", self.level.value()), ("seed", self.seed.value()),
                           ("style", self.style_box.currentText()), ("kind", self.kind.currentText())):
            self.settings.set(key, value)
        self.settings.save_geometry(self)
        super().closeEvent(event)
