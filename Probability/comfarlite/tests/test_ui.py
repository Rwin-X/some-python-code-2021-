import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from comfar_lite.core.sample import sample_project
from comfar_lite.core.storage import load_project, save_project
from comfar_lite.ui.main_window import MainWindow
from comfar_lite.ui.settings import Settings


@pytest.fixture
def win(qtbot, tmp_path):
    w = MainWindow(settings=Settings("comfar_test", path=str(tmp_path / "s.ini")))
    qtbot.addWidget(w)
    yield w
    QApplication.setLayoutDirection(Qt.LayoutDirection.LeftToRight)


def test_initial_result(win):
    assert win.state.result is not None
    assert win.state.result.metrics["npv"] > 0
    assert win.views["results"].tiles[0].value.text() == "3,461,352"


def test_editing_a_product_price_changes_npv(win):
    base = win.state.result.metrics["npv"]
    win.views["products"].table.item(0, 2).setText("1300")
    win.state.recalc()
    assert win.state.project.products[0].price == 1300.0
    assert win.state.result.metrics["npv"] > base


def test_persian_digits_are_parsed_in_tables(win):
    win.views["costs"].opex_table.item(0, 1).setText("۲٬۰۰۰٬۰۰۰")
    assert win.state.project.opex[0].amount == 2_000_000.0


def test_language_switch_rtl_and_back(win):
    win._toggle_lang()
    assert win.state.lang == "fa"
    assert QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft
    assert win.settings.get("lang", "en", str) == "fa"
    assert win.views["financing"].tiles[0].value.text() == "۱۲٬۶۰۰٬۰۰۰"
    win._toggle_lang()
    assert QApplication.layoutDirection() == Qt.LayoutDirection.LeftToRight
    assert win.views["financing"].tiles[0].value.text() == "12,600,000"


def test_changing_construction_resets_phasing(win):
    win.views["project"].constr.setValue(3)
    assert len(win.state.project.phasing) == 3
    assert abs(sum(win.state.project.phasing) - 100.0) < 1e-9
    assert "33.3333" in win.views["costs"].phasing.text()


def test_invalid_horizon_is_reported(win):
    errors = []
    win.state.error.connect(errors.append)
    win.views["project"].constr.setValue(30)
    win.views["project"].oper.setValue(40)
    win.state.recalc()
    assert win.state.result is None and errors[-1] == "err.horizon"
    assert win.views["results"].tiles[0].value.text() == "-"


def test_save_open_roundtrip(win, tmp_path):
    path = tmp_path / "p.json"
    save_project(path, win.state.project)
    win.views["products"].table.item(0, 2).setText("1")
    win.state.replace_project(load_project(path))
    win._reload_views()
    assert win.state.project == sample_project()
    assert win.views["products"].table.item(0, 2).text() == "1200"
