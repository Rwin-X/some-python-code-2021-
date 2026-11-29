"""Main window: frameless shell, sidebar navigation, four views."""
from __future__ import annotations

from PyQt6.QtWidgets import QHBoxLayout, QStackedWidget, QWidget

from .calculator_page import CalculatorPage
from .dashboard_page import DashboardPage
from .frameless import FramelessWindow
from .settings import Settings
from .steps_page import StepsPage
from .transform_page import TransformPage
from .widgets import SidebarNav

PAGES = (
    ("calculator", "plus", "Calculator"),
    ("dashboard", "menu", "Dashboard"),
    ("steps", "chevron_right", "Exact Steps"),
    ("transform", "refresh", "2D Transform"),
)


class MainWindow(FramelessWindow):
    def __init__(self):
        super().__init__("MatrixLab")
        self.settings = Settings("MatrixLab")
        self.calc = CalculatorPage()
        self.dash = DashboardPage(self.calc)
        self.steps = StepsPage(self.calc)
        self.trans = TransformPage(self.calc)

        self.stack = QStackedWidget()
        self._keys = []
        for (key, _icon, _text), page in zip(PAGES, (self.calc, self.dash, self.steps, self.trans)):
            self._keys.append(key)
            self.stack.addWidget(page)

        self.nav = SidebarNav()
        for key, icon, text in PAGES:
            self.nav.add_item(key, icon, text)
        self.nav.changed.connect(self._on_page)

        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.nav)
        row.addWidget(self.stack, 1)
        self.body_layout.addWidget(host)

        self.resize(1280, 860)
        self.settings.restore_geometry(self)
        saved = self.settings.get("page", "calculator", str)
        self.nav.set_current(saved if saved in self._keys else "calculator")

    def show_page(self, key: str) -> None:
        self.nav.set_current(key)

    def _on_page(self, key: str) -> None:
        self.stack.setCurrentIndex(self._keys.index(key))
        if key == "dashboard":
            self.dash.refresh()

    def closeEvent(self, event) -> None:
        self.settings.save_geometry(self)
        self.settings.set("page", self._keys[self.stack.currentIndex()])
        super().closeEvent(event)
