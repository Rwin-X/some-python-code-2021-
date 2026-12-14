import sys

from PyQt6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from .ui.theme import apply_theme
from .ui.workers import install

app = QApplication(sys.argv)
apply_theme(app)
install(app)
window = MainWindow()
window.show()
sys.exit(app.exec())
