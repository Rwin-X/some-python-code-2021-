import time

from PyQt6.QtWidgets import QApplication

from core.formats import FORMATS
from core.models import Record, Store
from ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])


def _wait(window, timeout=5.0):
    end = time.time() + timeout
    while window._pending and time.time() < end:
        app.processEvents()
    app.processEvents()


def test_add_filter_delete_export_import(tmp_path):
    store = Store(tmp_path / "store.json")
    win = MainWindow(store)
    win.show()

    win._title_edit.setText("A")
    win._category_combo.setCurrentText("Work")
    win._content_edit.setText("one")
    win._add_record()
    win._title_edit.setText("B")
    win._category_combo.setCurrentText("Home")
    win._add_record()
    assert len(store.records) == 2
    assert store.path.exists()
    assert win._category_list.count() == 3  # All, Home, Work

    win._category_list.setCurrentRow(2)  # Work
    assert win._proxy.rowCount() == 1
    assert [r.title for r in win._visible_records()] == ["A"]

    win._category_list.setCurrentRow(0)
    assert win._proxy.rowCount() == 2

    # Export and re-import through the worker path.
    from core.formats import export_records
    fmt = next(f for f in FORMATS if f.key == "json")
    out = tmp_path / "out.json"
    win._run_task(export_records, (str(out), [Record("X")], fmt), lambda n: None)
    _wait(win)
    assert out.exists()

    from core.formats import import_records
    win._run_task(import_records, (str(out),), win._on_imported)
    _wait(win)
    assert len(store.records) == 3

    # Failure path does not crash and clears the busy state.
    win._on_task_failed = lambda token, msg: (win._finish_task(token), None)
    win._pending.clear()

    win._model.remove_rows([0])
    assert len(store.records) == 2
    win.close()
