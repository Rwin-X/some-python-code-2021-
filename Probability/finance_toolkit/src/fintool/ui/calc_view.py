"""One generic view that renders any Calculator: input form on the left, results on the right."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                             QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from ..core.calculators import Calculator, Metric, Result, run
from ..core.finance import FinanceError
from .frameless import repolish
from .widgets import Card

FORM_WIDTH = 302
TOP = Qt.AlignmentFlag.AlignTop


def persian_label(text: str, name: str = "secondary", wrap: bool = True) -> QLabel:
    """Right-aligned, right-to-left label for Persian text."""
    label = QLabel(text)
    label.setObjectName(name)
    label.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    label.setAlignment(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter)
    label.setWordWrap(wrap)
    return label


def english_label(text: str, name: str = "", wrap: bool = True) -> QLabel:
    label = QLabel(text)
    if name:
        label.setObjectName(name)
    label.setWordWrap(wrap)
    return label


def bilingual_row(en: str, fa: str, en_name: str = "", fa_name: str = "secondary") -> QWidget:
    """English on the left, Persian on the right, on one line (wrapping when space is short)."""
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(12)
    layout.addWidget(english_label(en, en_name), 1)
    if fa:
        layout.addWidget(persian_label(fa, fa_name), 1)
    return row


class MetricTile(Card):
    """A single headline number with a bilingual caption."""

    def __init__(self, metric: Metric):
        super().__init__(padding=(14, 12, 14, 12), spacing=2)
        self.body.addWidget(english_label(metric.en, "secondary", wrap=False))
        if metric.fa:
            self.body.addWidget(persian_label(metric.fa, wrap=False))
        value = QLabel(metric.value)
        value.setObjectName("statValue")
        value.setProperty("tone", metric.tone)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.addSpacing(6)
        self.body.addWidget(value)
        repolish(value)


class CalcView(QWidget):
    """Live calculator: every edit recalculates after a short pause."""

    def __init__(self, calculator: Calculator, parent: QWidget | None = None):
        super().__init__(parent)
        self.calculator = calculator
        self._inputs: dict[str, QLineEdit | QComboBox] = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._recalc)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)
        root.addWidget(bilingual_row(calculator.en, calculator.fa, "heading", "heading"))
        split = QHBoxLayout()
        split.setSpacing(20)
        split.addWidget(self._build_form(), 0)
        split.addWidget(self._build_results(), 1)
        root.addLayout(split, 1)
        self._recalc()

    # Form -----------------------------------------------------------------------------------

    def _build_form(self) -> QWidget:
        holder = QWidget()
        holder.setFixedWidth(FORM_WIDTH)
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        card = Card(padding=(16, 14, 16, 14), spacing=12)
        for f in self.calculator.fields:
            card.body.addWidget(bilingual_row(f.en, f.fa))
            if f.kind == "choice":
                box = QComboBox()
                for value, en, fa in f.choices:
                    box.addItem(f"{en}  ·  {fa}", value)
                box.currentIndexChanged.connect(self._schedule)
                widget: QLineEdit | QComboBox = box
            else:
                edit = QLineEdit(f.default)
                if f.optional:
                    edit.setPlaceholderText("0")
                edit.textChanged.connect(self._schedule)
                widget = edit
            self._inputs[f.key] = widget
            card.body.addWidget(widget)
        card.body.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.viewport().setAutoFillBackground(False)
        scroll.setWidget(card)
        outer.addWidget(scroll, 1)

        reset = QPushButton("Reset  ·  بازنشانی")
        reset.clicked.connect(self._reset)
        outer.addWidget(reset)
        return holder

    def _raw(self) -> dict[str, str]:
        raw = {}
        for key, widget in self._inputs.items():
            if isinstance(widget, QComboBox):
                raw[key] = str(widget.currentData())
            else:
                raw[key] = widget.text()
        return raw

    def _reset(self) -> None:
        for f in self.calculator.fields:
            widget = self._inputs[f.key]
            if isinstance(widget, QComboBox):
                widget.setCurrentIndex(0)
            else:
                widget.setText(f.default)
        self._recalc()

    def _schedule(self, *_args) -> None:
        self._timer.start()

    # Results --------------------------------------------------------------------------------

    def _build_results(self) -> QWidget:
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        self._tiles_host = QWidget()
        self._tiles = QGridLayout(self._tiles_host)
        self._tiles.setContentsMargins(0, 0, 0, 0)
        self._tiles.setSpacing(12)
        layout.addWidget(self._tiles_host, 0, TOP)

        self._error_host = QWidget()
        error_layout = QVBoxLayout(self._error_host)
        error_layout.setContentsMargins(0, 0, 0, 0)
        error_layout.setSpacing(2)
        self._error_en = english_label("", "error")
        self._error_fa = persian_label("", "error")
        error_layout.addWidget(self._error_en)
        error_layout.addWidget(self._error_fa)
        layout.addWidget(self._error_host, 0, TOP)

        self._note_host = QWidget()
        note_layout = QVBoxLayout(self._note_host)
        note_layout.setContentsMargins(0, 0, 0, 0)
        note_layout.setSpacing(2)
        self._note_en = english_label("", "secondary")
        self._note_fa = persian_label("")
        note_layout.addWidget(self._note_en)
        note_layout.addWidget(self._note_fa)
        layout.addWidget(self._note_host, 0, TOP)

        self._table = QTableWidget()
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.setShowGrid(False)
        self._table.setAlternatingRowColors(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(30)
        self._table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self._table, 1)
        layout.addStretch(0)
        self._results_layout = layout
        self._table_index = layout.indexOf(self._table)
        self._spacer_index = layout.count() - 1
        return holder

    def _recalc(self) -> None:
        try:
            result = run(self.calculator, self._raw())
        except FinanceError as err:
            self._show_error(err.en, err.fa)
            return
        except (ArithmeticError, ValueError):
            self._show_error("These values cannot be calculated", "با این مقادیر محاسبه ممکن نیست")
            return
        self._show_result(result)

    def _set_table_visible(self, visible: bool) -> None:
        """The table takes the spare height when shown; otherwise a spacer does, keeping content at the top."""
        self._table.setVisible(visible)
        self._results_layout.setStretch(self._table_index, 1 if visible else 0)
        self._results_layout.setStretch(self._spacer_index, 0 if visible else 1)

    def _show_error(self, en: str, fa: str) -> None:
        self._clear_tiles()
        self._tiles_host.setVisible(False)
        self._set_table_visible(False)
        self._note_host.setVisible(False)
        self._error_en.setText(en)
        self._error_fa.setText(fa)
        self._error_fa.setVisible(bool(fa))
        self._error_host.setVisible(True)

    def _show_result(self, result: Result) -> None:
        self._error_host.setVisible(False)
        self._clear_tiles()
        self._tiles_host.setVisible(True)
        count = len(result.metrics)
        columns = 2 if count in (2, 4) else 3
        for i, metric in enumerate(result.metrics):
            self._tiles.addWidget(MetricTile(metric), i // columns, i % columns)
        for c in range(columns):
            self._tiles.setColumnStretch(c, 1)

        if result.note:
            self._note_en.setText(result.note[0])
            self._note_fa.setText(result.note[1])
        self._note_host.setVisible(bool(result.note))

        self._fill_table(result)

    def _clear_tiles(self) -> None:
        while self._tiles.count():
            item = self._tiles.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._tiles.invalidate()  # takeAt does not invalidate; without this a hidden view keeps stale height
        self._tiles_host.updateGeometry()

    def _fill_table(self, result: Result) -> None:
        if not result.rows or not result.headers:
            self._set_table_visible(False)
            return
        table = self._table
        table.setUpdatesEnabled(False)
        table.clear()
        table.setColumnCount(len(result.headers))
        table.setRowCount(len(result.rows))
        table.setHorizontalHeaderLabels([f"{en}\n{fa}" if fa else en for en, fa in result.headers])
        for r, row in enumerate(result.rows):
            for c, text in enumerate(row):
                item = QTableWidgetItem(text)
                align = Qt.AlignmentFlag.AlignLeft if c == 0 else Qt.AlignmentFlag.AlignRight
                item.setTextAlignment(align | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(r, c, item)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header.setMinimumSectionSize(98)
        header.setMinimumHeight(46)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeaderItem(0).setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        table.setUpdatesEnabled(True)
        self._set_table_visible(True)
