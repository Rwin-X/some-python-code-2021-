"""Background task runner so file I/O never blocks the UI thread."""
from __future__ import annotations

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal


class TaskSignals(QObject):
    done = pyqtSignal(int, object)    # token, result
    failed = pyqtSignal(int, str)     # token, error message


class TaskRunnable(QRunnable):
    """Runs fn(*args) on the thread pool and reports through signals.

    The owner keeps a reference until a signal arrives (auto-delete is off),
    so the signal QObject is always destroyed on the main thread.
    """

    def __init__(self, token: int, fn, *args) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.token = token
        self.signals = TaskSignals()
        self._fn = fn
        self._args = args

    def run(self) -> None:
        try:
            result = self._fn(*self._args)
        except Exception as exc:  # reported to the UI, never raised in the pool
            self.signals.failed.emit(self.token, f"{type(exc).__name__}: {exc}")
            return
        self.signals.done.emit(self.token, result)
