import sys

from PyQt6.QtWidgets import QApplication

from city.ui.main_window import MainWindow
from city.ui.theme import apply_theme

app = QApplication(sys.argv)
apply_theme(app)
window = MainWindow()
window.show()
sys.exit(app.exec())
