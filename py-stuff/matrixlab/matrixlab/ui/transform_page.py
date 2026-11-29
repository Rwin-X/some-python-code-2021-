"""2D Transform view: what a 2x2 matrix does to the plane."""
from __future__ import annotations

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout,
                             QWidget)

from ..core.errors import MatrixError
from ..core.transform import PRESETS, describe, rotation
from .calculator_page import CalculatorPage
from .charts import TransformView
from .widgets import Card, Toast


class TransformPage(QWidget):
    def __init__(self, calc: CalculatorPage):
        super().__init__()
        self.calc = calc
        self.view = TransformView()

        self.spins = [QDoubleSpinBox() for _ in range(4)]
        grid = QGridLayout()
        grid.setSpacing(8)
        for k, (spin, value) in enumerate(zip(self.spins, (1, 0, 0, 1))):
            spin.setRange(-100, 100)
            spin.setDecimals(3)
            spin.setSingleStep(0.1)
            spin.setValue(value)
            spin.valueChanged.connect(self._update)
            grid.addWidget(spin, k // 2, k % 2)

        self.angle = QSlider(Qt.Orientation.Horizontal)
        self.angle.setRange(-180, 180)
        self.angle.valueChanged.connect(self._on_angle)
        self.angle_label = QLabel("Rotation: 0 deg")
        self.angle_label.setObjectName("secondary")

        presets = QGridLayout()
        presets.setSpacing(8)
        for k, name in enumerate(PRESETS):
            b = QPushButton(name)
            b.setProperty("preset", name)
            b.clicked.connect(self._on_preset)
            presets.addWidget(b, k // 2, k % 2)

        load = QPushButton("Load top-left 2x2 of A")
        load.clicked.connect(self._from_a)
        self.info = QLabel("")
        self.info.setObjectName("mono")
        self.info.setWordWrap(True)
        legend = QLabel("accent arrow = i' (column 1)\nwhite arrow = j' (column 2)\ndashed = real eigen-directions")
        legend.setObjectName("tertiary")

        side = Card()
        title = QLabel("Matrix  [a b ; c d]")
        title.setObjectName("heading")
        side.body.addWidget(title)
        side.body.addLayout(grid)
        side.body.addWidget(self.angle_label)
        side.body.addWidget(self.angle)
        side.body.addLayout(presets)
        side.body.addWidget(load)
        side.body.addWidget(self.info)
        side.body.addWidget(legend)
        side.body.addStretch()
        side.setMaximumWidth(330)

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)
        root.addWidget(side)
        root.addWidget(self.view, 1)
        self._update()

    def matrix(self) -> np.ndarray:
        a, b, c, d = (s.value() for s in self.spins)
        return np.array([[a, b], [c, d]])

    def set_matrix(self, m) -> None:
        for spin, value in zip(self.spins, (m[0][0], m[0][1], m[1][0], m[1][1])):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        self._update()

    def _update(self, _value: float = 0.0) -> None:
        M = self.matrix()
        self.view.set_matrix(M)
        self.info.setText(describe(M))

    def _on_angle(self, deg: int) -> None:
        self.angle_label.setText(f"Rotation: {deg} deg")
        self.set_matrix(rotation(deg))

    def _on_preset(self, _checked: bool = False) -> None:
        self.set_matrix(PRESETS[self.sender().property("preset")])

    def _from_a(self, _checked: bool = False) -> None:
        try:
            A = self.calc.get_a()
        except MatrixError as e:
            Toast.show_message(self, str(e), kind="error")
            return
        if A.shape[0] < 2 or A.shape[1] < 2:
            Toast.show_message(self, "A must be at least 2x2.", kind="error")
            return
        self.set_matrix(A[:2, :2].tolist())
