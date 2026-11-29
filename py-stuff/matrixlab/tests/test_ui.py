"""UI behaviour tests (offscreen)."""
import numpy as np
import pytest
from PyQt6.QtWidgets import QLabel

from matrixlab.core.errors import MatrixError
from matrixlab.ui import theme, workers
from matrixlab.ui.main_window import MainWindow
from matrixlab.ui.matrix_model import MatrixModel


@pytest.fixture(autouse=True)
def themed(qapp):
    theme.apply_theme(qapp)


@pytest.fixture(scope="module", autouse=True)
def _join_workers():
    yield
    workers.shutdown()


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    w = MainWindow()
    qtbot.addWidget(w)
    w.resize(1280, 860)
    w.show()
    qtbot.waitExposed(w)
    return w


def test_model_validation_and_conversion():
    m = MatrixModel(2, 2, name="A")
    idx = m.index(0, 1)
    m.setData(idx, "1/2")
    m.setData(m.index(1, 0), "x")
    assert (1, 0) in m._bad
    with pytest.raises(MatrixError):
        m.to_array()
    m.setData(m.index(1, 0), "3")
    assert np.allclose(m.to_array(), [[0, 0.5], [3, 0]])


def test_resize_preserves_values():
    m = MatrixModel(2, 2)
    m.setData(m.index(1, 1), "7")
    m.resize(3, 3)
    assert m.to_text_rows()[1][1] == "7" and m.to_text_rows()[2][2] == "0"


def test_run_determinant_via_task(win, qtbot):
    calc = win.calc
    calc.A.set_array([[2, 1], [1, 3]])
    calc._start("u", "Determinant", quick=False)
    qtbot.waitUntil(lambda: calc._job is None and calc._result is not None, timeout=4000)
    assert calc.last_result[0, 0] == pytest.approx(5.0)
    assert "det = 5" in calc.log_view.toPlainText()


def test_error_is_reported_not_raised(win, qtbot):
    calc = win.calc
    calc.A.set_array([[1, 2, 3], [4, 5, 6]])
    calc._start("u", "Determinant", quick=False)
    qtbot.waitUntil(lambda: "square matrix" in calc.log_view.toPlainText(), timeout=4000)
    qtbot.waitUntil(lambda: calc._job is None, timeout=4000)
    assert calc.last_result is None


def test_invalid_cell_blocks_run(win):
    calc = win.calc
    calc.A.model.setData(calc.A.model.index(0, 0), "abc")
    calc._start("u", "Transpose", quick=True)
    assert "invalid value" in calc.log_view.toPlainText()


def test_send_result_to_b(win, qtbot):
    calc = win.calc
    calc.A.set_array([[1, 2], [3, 4]])
    calc._start("u", "Transpose", quick=True)
    qtbot.waitUntil(lambda: calc._job is None and calc._result is not None, timeout=4000)
    calc._send_to_b()
    assert np.allclose(calc.B.get_array(), [[1, 3], [2, 4]])


def test_dashboard_updates_and_empty_state(win, qtbot):
    win.calc.A.set_array(np.eye(3))
    win.show_page("dashboard")
    qtbot.waitUntil(lambda: win.dash.stack.currentIndex() == 1 and win.dash._job is None, timeout=4000)
    texts = [lbl.text() for lbl in win.dash.tiles["Definiteness"].findChildren(QLabel)]
    assert "positive definite" in texts
    win.dash.source.setCurrentIndex(2)  # no result yet
    assert win.dash.stack.currentIndex() == 0


def test_exact_steps_through_process(win, qtbot):
    win.calc.A.set_array([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]])
    win.calc.B.set_array([[8], [-11], [-3]])
    win.steps.mode.setCurrentIndex(3)
    win.steps.run()
    qtbot.waitUntil(lambda: not win.steps._running, timeout=8000)
    assert "x2 = 3" in win.steps.out.toPlainText()


def test_transform_info_and_presets(win):
    t = win.trans
    t.set_matrix([[0, 1], [1, 0]])
    assert "flips orientation" in t.info.text()
    t._on_angle(90)
    assert np.allclose(t.matrix(), [[0, -1], [1, 0]], atol=1e-3)


def test_navigation_persists_page(win, qtbot):
    win.show_page("transform")
    assert win.stack.currentIndex() == 3
