"""Data Saver entry point. Run: python main.py"""
import sys

from PyQt6.QtWidgets import QApplication

from core.models import Store
from ui.main_window import MainWindow
from ui.style import build_stylesheet


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Data Saver")
    app.setStyleSheet(build_stylesheet())

    store = Store()
    store.load()

    window = MainWindow(store)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
