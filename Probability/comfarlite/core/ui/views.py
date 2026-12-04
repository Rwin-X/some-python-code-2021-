"""Content views. Each view reads and writes the shared AppState.project."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                             QTextBrowser, QVBoxLayout, QWidget)

from ..core.calc import SCHEDULES
from ..core.i18n import digits, fmt_num, fmt_pct, parse_numbers, tr
from ..core.model import MAX_PRODUCTS, CapexItem, OpexItem, Product
from ..core.report import build_report_html
from ..core.sensitivity import VARIABLES, run_sensitivity
from . import theme
from .forms import RIGHT, EditableTable, FormCard, Tile, pct_spin
from .state import AppState
from .widgets import Card, ProgressLine, Toast, Toggle
from .workers import run_process


class BaseView(QWidget):
    def __init__(self, state: AppState) -> None:
        super().__init__()
        self.state = state
        self._loading = False

    def T(self, key: str) -> str:
        return tr(key, self.state.lang)

    def load(self) -> None:
        """Project -> widgets."""

    def retranslate(self) -> None:
        """Texts for the current language."""


def _page_layout(view: QWidget) -> QVBoxLayout:
    lay = QVBoxLayout(view)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(12)
    return lay


def _table_card(title_key: str, table: EditableTable):
    card = Card()
    heading = QLabel()
    heading.setObjectName("heading")
    add, remove = QPushButton(), QPushButton()
    row = QHBoxLayout()
    row.addWidget(add)
    row.addWidget(remove)
    row.addStretch(1)
    card.body.addWidget(heading)
    card.body.addWidget(table)
    card.body.addLayout(row)
    return card, heading, add, remove


class ProjectView(BaseView):
    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.general = FormCard("s.general")
        self.rates = FormCard("s.rates")
        self.name = self.general.add("f.name", QLineEdit())
        self.currency = self.general.add("f.currency", QLineEdit())
        self.base_year = self.general.add("f.base_year", QSpinBox())
        self.base_year.setRange(1900, 2200)
        self.constr = self.general.add("f.constr", QSpinBox())
        self.constr.setRange(1, 30)
        self.oper = self.general.add("f.oper", QSpinBox())
        self.oper.setRange(1, 59)
        self.disc = self.rates.add("f.disc", pct_spin(100, -50))
        self.disc_eq = self.rates.add("f.disc_eq", pct_spin(100, -50))
        self.tax = self.rates.add("f.tax", pct_spin())
        self.pinfl = self.rates.add("f.pinfl", pct_spin(100, -50))
        self.cinfl = self.rates.add("f.cinfl", pct_spin(100, -50))
        self.cont = self.rates.add("f.cont", pct_spin())
        self.nwc = self.rates.add("f.nwc", pct_spin())
        self.salv = self.rates.add("f.salv", pct_spin())
        self.recover = self.rates.add("f.recover", Toggle())
        for w in (self.name, self.currency):
            w.textChanged.connect(self._apply)
        for w in (self.base_year, self.constr, self.oper, self.disc, self.disc_eq, self.tax,
                  self.pinfl, self.cinfl, self.cont, self.nwc, self.salv):
            w.valueChanged.connect(self._apply)
        self.recover.toggled.connect(self._apply)
        lay = _page_layout(self)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self.general, 1, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.rates, 1, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(row)
        lay.addStretch(1)
        self.load()
        self.retranslate()

    def load(self) -> None:
        p = self.state.project
        self._loading = True
        self.name.setText(p.name)
        self.currency.setText(p.currency)
        self.base_year.setValue(p.base_year)
        self.constr.setValue(p.construction_years)
        self.oper.setValue(p.operation_years)
        for w, v in ((self.disc, p.discount_rate), (self.disc_eq, p.equity_discount_rate),
                     (self.tax, p.tax_rate), (self.pinfl, p.price_inflation),
                     (self.cinfl, p.cost_inflation), (self.cont, p.contingency),
                     (self.nwc, p.nwc_pct), (self.salv, p.salvage_pct)):
            w.setValue(v * 100.0)
        self.recover.setChecked(p.recover_nwc)
        self._loading = False

    def retranslate(self) -> None:
        self.general.retranslate(self.state.lang)
        self.rates.retranslate(self.state.lang)

    def _apply(self, *_args) -> None:
        if self._loading:
            return
        p = self.state.project
        p.name = self.name.text()
        p.currency = self.currency.text().strip() or "USD"
        p.base_year = self.base_year.value()
        p.construction_years = self.constr.value()
        p.operation_years = self.oper.value()
        p.discount_rate = self.disc.value() / 100.0
        p.equity_discount_rate = self.disc_eq.value() / 100.0
        p.tax_rate = self.tax.value() / 100.0
        p.price_inflation = self.pinfl.value() / 100.0
        p.cost_inflation = self.cinfl.value() / 100.0
        p.contingency = self.cont.value() / 100.0
        p.nwc_pct = self.nwc.value() / 100.0
        p.salvage_pct = self.salv.value() / 100.0
        p.recover_nwc = self.recover.isChecked()
        if len(p.phasing) != p.construction_years:
            p.phasing = [100.0 / p.construction_years] * p.construction_years
            self.state.phasing_reset.emit()
        self.state.touch()


class ProductsView(BaseView):
    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.util = FormCard("s.util")
        self.util_first = self.util.add("f.util_first", pct_spin())
        self.ramp = self.util.add("f.util_ramp", QSpinBox())
        self.ramp.setRange(0, 30)
        self.util_max = self.util.add("f.util_max", pct_spin())
        self.table = EditableTable(["text", "text", "num", "num", "num"])
        self.card, self.heading, self.add_btn, self.rem_btn = _table_card("s.products", self.table)
        for w in (self.util_first, self.util_max):
            w.valueChanged.connect(self._apply)
        self.ramp.valueChanged.connect(self._apply)
        self.table.edited.connect(self._apply_table)
        self.add_btn.clicked.connect(self._add)
        self.rem_btn.clicked.connect(self.table.remove_current)
        lay = _page_layout(self)
        lay.addWidget(self.util)
        lay.addWidget(self.card, 1)
        self.load()
        self.retranslate()

    def load(self) -> None:
        p = self.state.project
        self._loading = True
        self.util_first.setValue(p.util_first * 100.0)
        self.ramp.setValue(p.ramp_years)
        self.util_max.setValue(p.util_max * 100.0)
        self.table.set_rows([[x.name, x.unit, x.price, x.capacity, x.var_cost] for x in p.products],
                            self.state.lang)
        self._loading = False

    def retranslate(self) -> None:
        self.util.retranslate(self.state.lang)
        self.heading.setText(self.T("s.products"))
        self.add_btn.setText(self.T("b.add"))
        self.rem_btn.setText(self.T("b.remove"))
        self.table.set_headers([self.T("c.name"), self.T("c.unit"), self.T("c.price"),
                                self.T("c.capacity"), self.T("c.varcost")])

    def _apply(self, *_args) -> None:
        if self._loading:
            return
        p = self.state.project
        p.util_first = self.util_first.value() / 100.0
        p.ramp_years = self.ramp.value()
        p.util_max = self.util_max.value() / 100.0
        self.state.touch()

    def _apply_table(self) -> None:
        if self._loading:
            return
        self.state.project.products = [Product(*row) for row in self.table.values()]
        self.state.touch()

    def _add(self) -> None:
        if self.table.rowCount() < MAX_PRODUCTS:
            self.table.add_blank([f"Product {self.table.rowCount() + 1}", "unit", 0, 0, 0])


class CostsView(BaseView):
    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.capex_table = EditableTable(["text", "num", "int"])
        self.opex_table = EditableTable(["text", "num"])
        self.capex_card, self.capex_head, self.capex_add, self.capex_rem = _table_card("s.capex", self.capex_table)
        self.opex_card, self.opex_head, self.opex_add, self.opex_rem = _table_card("s.opex", self.opex_table)
        self.phasing_card = FormCard("s.phasing")
        self.phasing = self.phasing_card.add("f.phasing", QLineEdit())
        self.capex_table.edited.connect(self._apply_capex)
        self.opex_table.edited.connect(self._apply_opex)
        self.phasing.textChanged.connect(self._apply_phasing)
        self.capex_add.clicked.connect(self._add_capex)
        self.capex_rem.clicked.connect(self.capex_table.remove_current)
        self.opex_add.clicked.connect(self._add_opex)
        self.opex_rem.clicked.connect(self.opex_table.remove_current)
        state.phasing_reset.connect(self._load_phasing)
        lay = _page_layout(self)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self.capex_card, 3)
        row.addWidget(self.opex_card, 2)
        lay.addLayout(row, 1)
        lay.addWidget(self.phasing_card)
        self.load()
        self.retranslate()

    def _load_phasing(self) -> None:
        self._loading = True
        text = ", ".join(f"{v:g}" for v in self.state.project.phasing)
        self.phasing.setText(digits(text, self.state.lang))
        self._loading = False

    def load(self) -> None:
        p = self.state.project
        self._loading = True
        self.capex_table.set_rows([[c.name, c.amount, c.life] for c in p.capex], self.state.lang)
        self.opex_table.set_rows([[o.name, o.amount] for o in p.opex], self.state.lang)
        self._loading = False
        self._load_phasing()

    def retranslate(self) -> None:
        self.phasing_card.retranslate(self.state.lang)
        self.capex_head.setText(self.T("s.capex"))
        self.opex_head.setText(self.T("s.opex"))
        for btn in (self.capex_add, self.opex_add):
            btn.setText(self.T("b.add"))
        for btn in (self.capex_rem, self.opex_rem):
            btn.setText(self.T("b.remove"))
        self.capex_table.set_headers([self.T("c.name"), self.T("c.amount"), self.T("c.life")])
        self.opex_table.set_headers([self.T("c.name"), self.T("c.amount")])

    def _apply_capex(self) -> None:
        if not self._loading:
            self.state.project.capex = [CapexItem(*row) for row in self.capex_table.values()]
            self.state.touch()

    def _apply_opex(self) -> None:
        if not self._loading:
            self.state.project.opex = [OpexItem(*row) for row in self.opex_table.values()]
            self.state.touch()

    def _apply_phasing(self, *_args) -> None:
        if not self._loading:
            self.state.project.phasing = parse_numbers(self.phasing.text())
            self.state.touch()

    def _add_capex(self) -> None:
        self.capex_table.add_blank([f"Item {self.capex_table.rowCount() + 1}", 0, 0])

    def _add_opex(self) -> None:
        self.opex_table.add_blank([f"Item {self.opex_table.rowCount() + 1}", 0])


class FinancingView(BaseView):
    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.card = FormCard("s.loan")
        self.equity = self.card.add("f.equity", pct_spin())
        self.rate = self.card.add("f.loan_rate", pct_spin())
        self.grace = self.card.add("f.grace", QSpinBox())
        self.grace.setRange(0, 30)
        self.repay = self.card.add("f.repay", QSpinBox())
        self.repay.setRange(0, 50)
        self.tiles = [Tile("m.capex"), Tile("m.loan"), Tile("rep.equity_amount")]
        for w in (self.equity, self.rate):
            w.valueChanged.connect(self._apply)
        for w in (self.grace, self.repay):
            w.valueChanged.connect(self._apply)
        state.result_ready.connect(self._on_result)
        lay = _page_layout(self)
        lay.addWidget(self.card)
        row = QHBoxLayout()
        row.setSpacing(12)
        for t in self.tiles:
            row.addWidget(t)
        lay.addLayout(row)
        lay.addStretch(1)
        self.load()
        self.retranslate()

    def load(self) -> None:
        p = self.state.project
        self._loading = True
        self.equity.setValue(p.equity_share * 100.0)
        self.rate.setValue(p.loan_rate * 100.0)
        self.grace.setValue(p.grace_years)
        self.repay.setValue(p.repay_years)
        self._loading = False

    def retranslate(self) -> None:
        self.card.retranslate(self.state.lang)
        for t in self.tiles:
            t.retranslate(self.state.lang)
        self._on_result(self.state.result)

    def _apply(self, *_args) -> None:
        if self._loading:
            return
        p = self.state.project
        p.equity_share = self.equity.value() / 100.0
        p.loan_rate = self.rate.value() / 100.0
        p.grace_years = self.grace.value()
        p.repay_years = self.repay.value()
        self.state.touch()

    def _on_result(self, r) -> None:
        lang = self.state.lang
        if r is None:
            for t in self.tiles:
                t.set_value("-")
            return
        m = r.metrics
        self.tiles[0].set_value(fmt_num(m["capex"], lang))
        self.tiles[1].set_value(fmt_num(m["loan"], lang))
        self.tiles[2].set_value(fmt_num(m["capex"] - m["loan"], lang))


class ResultsView(BaseView):
    TILES = [("m.npv", "npv"), ("m.irr", "irr"), ("m.mirr", "mirr"), ("m.payback", "payback"),
             ("m.dscr_min", "dscr_min"), ("m.be", "break_even")]

    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.tiles = [Tile(key) for key, _ in self.TILES]
        self.note = QLabel()
        self.note.setObjectName("tertiary")
        self.note.setWordWrap(True)
        self.combo = QComboBox()
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.combo.currentIndexChanged.connect(self._render)
        state.result_ready.connect(self._on_result)
        state.error.connect(self._on_error)
        self._error = ""
        lay = _page_layout(self)
        row = QHBoxLayout()
        row.setSpacing(12)
        for t in self.tiles:
            row.addWidget(t)
        lay.addLayout(row)
        lay.addWidget(self.note)
        top = QHBoxLayout()
        top.addWidget(self.combo)
        top.addStretch(1)
        lay.addLayout(top)
        lay.addWidget(self.table, 1)
        self.retranslate()

    def retranslate(self) -> None:
        for t in self.tiles:
            t.retranslate(self.state.lang)
        idx = max(0, self.combo.currentIndex())
        self.combo.blockSignals(True)
        self.combo.clear()
        for key in SCHEDULES:
            self.combo.addItem(self.T(f"sch.{key}"), key)
        self.combo.setCurrentIndex(idx)
        self.combo.blockSignals(False)
        self._on_result(self.state.result)

    def _on_error(self, key: str) -> None:
        self._error = key

    def _tile_text(self, metric: str, m: dict) -> str:
        lang = self.state.lang
        v = m[metric]
        if metric in ("irr", "mirr", "break_even"):
            return fmt_pct(v, lang)
        if metric == "payback":
            return fmt_num(v, lang, 1)
        if metric == "dscr_min":
            return fmt_num(v, lang, 2)
        return fmt_num(v, lang)

    def _on_result(self, r) -> None:
        if r is None:
            for t in self.tiles:
                t.set_value("-")
            self.note.setText(f"{self.T('msg.calc_error')}: {self.T(self._error)}" if self._error else "")
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            return
        self._error = ""
        for tile, (_, metric) in zip(self.tiles, self.TILES):
            tile.set_value(self._tile_text(metric, r.metrics))
        self.note.setText("  ".join(self.T(w) for w in r.warnings))
        self._render()

    def _render(self, *_args) -> None:
        r = self.state.result
        if r is None or self.combo.currentIndex() < 0:
            return
        lang = self.state.lang
        key = self.combo.currentData()
        keys = list(SCHEDULES[key])
        if key == "sales":
            keys[1:1] = [k for k in r.rows if k.startswith("rev:")]
        t = self.table
        t.setUpdatesEnabled(False)
        t.setRowCount(len(keys))
        t.setColumnCount(len(r.years))
        t.setHorizontalHeaderLabels([digits(str(y), lang) for y in r.years])
        t.setVerticalHeaderLabels([r.labels.get(k) or self.T(f"r.{k}") for k in keys])
        for i, k in enumerate(keys):
            for j, v in enumerate(r.rows[k]):
                if k == "util":
                    text = fmt_pct(v, lang, 0)
                elif k == "dscr":
                    text = fmt_num(v, lang, 2) if v else ""
                else:
                    text = fmt_num(v, lang)
                item = QTableWidgetItem(text)
                item.setTextAlignment(RIGHT)
                t.setItem(i, j, item)
        t.setUpdatesEnabled(True)


class SensitivityView(BaseView):
    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.progress = ProgressLine()
        self.hint = QLabel()
        self.hint.setObjectName("tertiary")
        self.hint.setWordWrap(True)
        self.npv_table = self._make_table()
        self.irr_table = self._make_table()
        self.npv_card, self.npv_head = self._card(self.npv_table)
        self.irr_card, self.irr_head = self._card(self.irr_table)
        self._data = None
        self._dirty = True
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._start)
        state.result_ready.connect(self._on_result)
        lay = _page_layout(self)
        lay.addWidget(self.progress)
        lay.addWidget(self.hint)
        lay.addWidget(self.npv_card, 1)
        lay.addWidget(self.irr_card, 1)
        self.retranslate()

    @staticmethod
    def _make_table() -> QTableWidget:
        t = QTableWidget()
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        return t

    @staticmethod
    def _card(table: QTableWidget):
        card = Card()
        head = QLabel()
        head.setObjectName("heading")
        card.body.addWidget(head)
        card.body.addWidget(table)
        return card, head

    def retranslate(self) -> None:
        self.hint.setText(f"{self.T('sens.hint')}  {self.T('sens.switch_hint')}")
        self.npv_head.setText(self.T("s.sens_npv"))
        self.irr_head.setText(self.T("s.sens_irr"))
        self._fill()

    def _on_result(self, _r) -> None:
        self._dirty = True
        if self.isVisible():
            self._timer.start()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._dirty:
            self._timer.start()

    def _start(self) -> None:
        if self.state.result is None:
            return
        self._dirty = False
        self.progress.set_indeterminate(True)
        run_process(run_sensitivity, self.state.project.to_dict(), on_result=self._got,
                    on_error=self._failed, on_done=self._finished, owner=self)

    def _got(self, data) -> None:
        self._data = data
        self._fill()

    def _failed(self, message: str) -> None:
        Toast.show_message(self, message, kind="error")

    def _finished(self) -> None:
        self.progress.set_indeterminate(False)

    def _fill(self) -> None:
        d = self._data
        if d is None:
            return
        lang = self.state.lang
        heads = [("+" if x > 0 else "") + fmt_pct(x, lang, 0) for x in d["deltas"]]
        names = [self.T(f"v.{v}") for v in VARIABLES]
        for table, extra in ((self.npv_table, True), (self.irr_table, False)):
            table.setRowCount(len(VARIABLES))
            table.setColumnCount(len(heads) + (1 if extra else 0))
            table.setHorizontalHeaderLabels(heads + ([self.T("c.switch")] if extra else []))
            table.setVerticalHeaderLabels(names)
        for i, var in enumerate(VARIABLES):
            entry = d["vars"][var]
            for j, (npv, irr) in enumerate(entry["points"]):
                self._set(self.npv_table, i, j, fmt_num(npv, lang))
                self._set(self.irr_table, i, j, fmt_pct(irr, lang))
            sw = entry["switching"]
            self._set(self.npv_table, i, len(heads), fmt_pct(sw, lang) if sw is not None else self.T("na"))

    @staticmethod
    def _set(table: QTableWidget, r: int, c: int, text: str) -> None:
        item = QTableWidgetItem(text)
        item.setTextAlignment(RIGHT)
        table.setItem(r, c, item)


class ReportView(BaseView):
    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.browser = QTextBrowser()
        self.export_btn = QPushButton()
        self.export_btn.setObjectName("primary")
        self.export_btn.clicked.connect(self._export)
        self._dirty = True
        state.result_ready.connect(self._on_result)
        lay = _page_layout(self)
        top = QHBoxLayout()
        top.addStretch(1)
        top.addWidget(self.export_btn)
        lay.addLayout(top)
        lay.addWidget(self.browser, 1)
        self.retranslate()

    def retranslate(self) -> None:
        self.export_btn.setText(self.T("rep.export"))

    def _on_result(self, _r) -> None:
        self._dirty = True
        if self.isVisible():
            self._refresh()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._dirty:
            self._refresh()

    def _refresh(self) -> None:
        self._dirty = False
        r = self.state.result
        if r is None:
            self.browser.setHtml("")
            return
        colors = {"fg": theme.TEXT_PRIMARY, "muted": theme.TEXT_SECONDARY,
                  "line": theme.BORDER, "head": theme.BG_ELEVATED}
        self.browser.setHtml(build_report_html(self.state.project, r, colors))

    def _export(self) -> None:
        r = self.state.result
        if r is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, self.T("rep.export"), "report.html", "HTML (*.html)")
        if path:
            Path(path).write_text(build_report_html(self.state.project, r), encoding="utf-8")
            Toast.show_message(self, self.T("rep.exported"))
