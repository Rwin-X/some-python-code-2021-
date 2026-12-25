"""Single window: data and model on the left, results on the right."""
from pathlib import Path

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                             QSpinBox, QSplitter, QTabWidget, QVBoxLayout, QWidget)
from scipy import stats

from ..core import regression as rg
from ..core.data import parse
from ..core.report import report
from . import theme
from .frameless import FramelessWindow
from .plot import Plot

SAMPLE = """hours,sleep,score
1,7,52
2,6,55
3,8,63
4,7,66
5,6,68
6,8,78
7,7,79
8,6,83
9,8,92
10,7,94"""


def _text_view():
    view = QPlainTextEdit()
    view.setStyleSheet(f"font-family: {theme.FONT_MONO};")
    view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    return view


def _button(text, slot, role=""):
    button = QPushButton(text)
    button.setObjectName(role)
    button.clicked.connect(slot)
    return button


class MainWindow(FramelessWindow):
    def __init__(self):
        super().__init__("Regression Lab")
        self.result = None
        self.names, self.data = [], np.empty((0, 0))

        left = QWidget()
        side = QVBoxLayout(left)
        self.editor = _text_view()
        self.editor.setPlaceholderText("Paste CSV or tab-separated data")
        self.target, self.model = QComboBox(), QComboBox()
        self.model.addItems(rg.MODELS)
        self.predictors = QListWidget()
        self.degree = QSpinBox()
        self.degree.setRange(2, 8)
        self.degree.setPrefix("Degree ")
        self.degree.setEnabled(False)
        side.addWidget(_button("Open file", self.open_file))
        side.addWidget(self.editor, 3)
        for caption, widget in (("Model", self.model), ("Target", self.target),
                                ("Predictors", self.predictors)):
            side.addWidget(QLabel(caption))
            side.addWidget(widget, 1 if widget is self.predictors else 0)
        side.addWidget(self.degree)
        side.addWidget(_button("Fit", self.run_fit, "primary"))

        right = QWidget()
        main = QVBoxLayout(right)
        self.summary = _text_view()
        self.summary.setReadOnly(True)
        self.fit_plot, self.resid_plot, self.qq_plot = Plot(), Plot(), Plot()
        tabs = QTabWidget()
        for widget, title in ((self.summary, "Summary"), (self.fit_plot, "Fit"),
                              (self.resid_plot, "Residuals"), (self.qq_plot, "Q-Q")):
            tabs.addTab(widget, title)
        row = QHBoxLayout()
        self.inputs = QLineEdit()
        row.addWidget(self.inputs, 1)
        row.addWidget(_button("Predict", self.run_predict))
        row.addWidget(_button("Export", self.export))
        self.status = QLabel()
        self.status.setObjectName("secondary")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        main.addWidget(tabs, 1)
        main.addLayout(row)
        main.addWidget(self.status)

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([280, 800])
        self.body_layout.addWidget(split)
        self.resize(1100, 700)

        self.editor.textChanged.connect(self.load_columns)
        self.model.currentTextChanged.connect(self.model_changed)
        self.target.currentTextChanged.connect(self.fill_predictors)
        QShortcut(QKeySequence("Ctrl+Return"), self, self.run_fit)
        self.editor.setPlainText(SAMPLE)
        self.run_fit()

    def invalidate(self):
        self.result = None
        self.summary.clear()
        for plot in (self.fit_plot, self.resid_plot, self.qq_plot):
            plot.clear()

    def load_columns(self):
        self.invalidate()
        try:
            self.names, self.data = parse(self.editor.toPlainText())
            self.status.setText(f"{len(self.data)} rows, {len(self.names)} columns")
        except ValueError as error:
            self.names = []
            self.status.setText(str(error))
        if self.names != [self.target.itemText(i) for i in range(self.target.count())]:
            self.target.blockSignals(True)
            self.target.clear()
            self.target.addItems(self.names)
            self.target.setCurrentIndex(len(self.names) - 1)
            self.target.blockSignals(False)
            self.fill_predictors()

    def fill_predictors(self, *_):
        self.predictors.clear()
        for name in self.names:
            if name == self.target.currentText():
                continue
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.predictors.addItem(item)

    def model_changed(self, model):
        self.degree.setEnabled(model == rg.POLY)

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open data", "", "Data (*.csv *.tsv *.txt)")
        if not path:
            return
        try:
            if Path(path).stat().st_size > 5_000_000:
                raise ValueError("File is larger than 5 MB.")
            self.editor.setPlainText(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            self.status.setText(str(error))

    def run_fit(self):
        self.invalidate()
        items = [self.predictors.item(i) for i in range(self.predictors.count())]
        chosen = [i.text() for i in items if i.checkState() == Qt.CheckState.Checked]
        try:
            if not self.names:
                raise ValueError("Load valid data first.")
            self.result = rg.fit(self.names, self.data, self.target.currentText(), chosen,
                                 self.model.currentText(), self.degree.value())
        except (ValueError, np.linalg.LinAlgError) as error:
            self.status.setText(str(error))
            return
        self.summary.setPlainText(report(self.result))
        self.inputs.setPlaceholderText("New values: " + ", ".join(chosen))
        self.draw()
        self.status.setText("Model fitted.")

    def draw(self):
        r = self.result
        if len(r.predictors) == 1:
            x = r.x[:, 0]
            grid = np.linspace(x.min(), x.max(), 300)
            curve = rg.design(r.model, grid[:, None], r.degree) @ r.coef
            if r.model in rg.LOG_Y:
                curve = np.exp(curve)
            elif r.model == rg.LOGIT:
                curve = 1 / (1 + np.exp(-curve))
            self.fit_plot.set_data(x, r.y, r.predictors[0], r.target, (grid, curve))
        else:
            span = np.array([r.y.min(), r.y.max()])
            self.fit_plot.set_data(r.fitted, r.y, "Predicted", "Observed", (span, span))
        ends = np.array([r.fitted.min(), r.fitted.max()])
        self.resid_plot.set_data(r.fitted, r.resid, "Fitted",
                                 "Residual", (ends, np.zeros(2)))
        n = len(r.std_resid)
        q = stats.norm.ppf((np.arange(1, n + 1) - 0.375) / (n + 0.25))
        if r.model == rg.LOGIT:
            self.qq_plot.clear()
        else:
            self.qq_plot.set_data(q, np.sort(r.std_resid), "Normal quantile",
                                  "Standardized residual", (q[[0, -1]], q[[0, -1]]))

    def run_predict(self):
        if self.result is None:
            self.status.setText("Fit a model first.")
            return
        r = self.result
        try:
            values = [float(v) for v in self.inputs.text().split(",")]
            estimate, mean, single = rg.predict(r, values)
        except ValueError as error:
            self.status.setText(str(error))
            return
        text = f"Estimate {estimate:.6g}   95% CI [{mean[0]:.6g}, {mean[1]:.6g}]"
        if single:
            text += f"   95% PI [{single[0]:.6g}, {single[1]:.6g}]"
        if np.any(values < r.x.min(axis=0)) or np.any(values > r.x.max(axis=0)):
            text += "   Warning: extrapolation"
        self.status.setText(text)

    def export(self):
        if self.result is None:
            self.status.setText("Fit a model first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export report", "report.txt", "Text (*.txt)")
        if not path:
            return
        try:
            Path(path).write_text(report(self.result), encoding="utf-8")
            self.status.setText(f"Saved {path}")
        except OSError as error:
            self.status.setText(str(error))
