"""Main window: sidebar of calculators on the left, one live view on the right."""

from __future__ import annotations

from PyQt6.QtWidgets import QHBoxLayout, QStackedWidget, QWidget

from ..core.calculators import BY_KEY, CALCULATORS
from .calc_view import CalcView
from .frameless import FramelessWindow
from .widgets import SidebarNav


class MainWindow(FramelessWindow):
    def __init__(self) -> None:
        super().__init__("Finance Toolkit  ·  ابزار مالی")
        self.resize(1360, 820)
        self.setMinimumSize(1160, 680)

        self._views: dict[str, CalcView] = {}
        self._nav = SidebarNav(width=300)
        for calc in CALCULATORS:
            self._nav.add_item(calc.key, "dot", f"{calc.en}  ·  {calc.fa}")
        self._stack = QStackedWidget()

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._nav)
        layout.addWidget(self._stack, 1)
        self.body_layout.addWidget(container)

        self._nav.changed.connect(self._show_view)
        self._nav.set_current(CALCULATORS[0].key)

    def _show_view(self, key: str) -> None:
        """Views are built on first visit and then kept, so inputs survive switching."""
        view = self._views.get(key)
        if view is None:
            view = CalcView(BY_KEY[key])
            self._views[key] = view
            self._stack.addWidget(view)
        self._stack.setCurrentWidget(view)
