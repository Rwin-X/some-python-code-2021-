"""Offscreen UI tests: every view builds, recalculates live, shows errors, and resets."""

import pytest
from PyQt6.QtWidgets import QComboBox, QLabel

from fintool.core.calculators import CALCULATORS
from fintool.ui.calc_view import CalcView
from fintool.ui.main_window import MainWindow
from fintool.ui.theme import apply_theme


@pytest.fixture
def window(qtbot, qapp):
    apply_theme(qapp)
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    return w


def test_every_view_builds_with_results(window):
    for calc in CALCULATORS:
        window._nav.set_current(calc.key)
        view = window._views[calc.key]
        assert view._tiles.count() > 0
        assert not view._error_host.isVisibleTo(view)


def test_invalid_input_shows_bilingual_error_then_recovers(window, qtbot):
    window._nav.set_current("npv")
    view = window._views["npv"]
    view._inputs["flows"].setText("abc")
    qtbot.waitUntil(lambda: view._error_host.isVisibleTo(view), timeout=2000)
    assert "Cash flows" in view._error_en.text()
    assert view._error_fa.text()
    assert view._tiles.count() == 0
    view._inputs["flows"].setText("-100, 60, 60")
    qtbot.waitUntil(lambda: not view._error_host.isVisibleTo(view), timeout=2000)
    assert view._tiles.count() > 0


def test_persian_digits_are_accepted(window):
    window._nav.set_current("breakeven")
    view = window._views["breakeven"]
    view._inputs["fixed_costs"].setText("۲۰٬۰۰۰")
    view._recalc()
    texts = [label.text() for label in view.findChildren(QLabel)]
    assert "1,000.00" in texts  # 20,000 / (50 - 30)


def test_reset_restores_defaults(window):
    window._nav.set_current("depreciation")
    view = window._views["depreciation"]
    calc = view.calculator
    view._inputs["cost"].setText("999")
    view._inputs["method"].setCurrentIndex(2)
    view._reset()
    assert view._inputs["cost"].text() == calc.fields[0].default
    assert isinstance(view._inputs["method"], QComboBox) and view._inputs["method"].currentIndex() == 0


def test_hidden_table_hands_stretch_to_spacer(window):
    window._nav.set_current("roi")  # ROI has no table
    view = window._views["roi"]
    assert not view._table.isVisibleTo(view)
    assert view._results_layout.stretch(view._spacer_index) == 1
    window._nav.set_current("loan")
    assert window._views["loan"]._table.isVisibleTo(window._views["loan"])
