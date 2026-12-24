import sys

from PyQt6.QtWidgets import QApplication

from lab.ui.main_window import MainWindow
from lab.ui.theme import apply_theme

app = QApplication(sys.argv)
apply_theme(app)
window = MainWindow()
window.show()
sys.exit(app.exec())
