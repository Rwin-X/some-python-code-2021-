"""2x2 transform helpers. No Qt imports."""
from __future__ import annotations

import math

import numpy as np

from .numfmt import fmt

PRESETS = {
    "Identity": [[1, 0], [0, 1]],
    "Scale x2": [[2, 0], [0, 2]],
    "Stretch x": [[2, 0], [0, 1]],
    "Shear x": [[1, 1], [0, 1]],
    "Reflect x-axis": [[1, 0], [0, -1]],
    "Reflect y = x": [[0, 1], [1, 0]],
    "Project on x": [[1, 0], [0, 0]],
    "Rotate 90 deg": [[0, -1], [1, 0]],
}


def rotation(deg: float) -> list[list[float]]:
    t = math.radians(deg)
    return [[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]]


def describe(M: np.ndarray) -> str:
    det = float(np.linalg.det(M))
    ev = np.linalg.eigvals(M)
    if det > 1e-12:
        orient = "preserves orientation"
    elif det < -1e-12:
        orient = "flips orientation"
    else:
        orient = "collapses the plane (singular)"
    return (f"det = {fmt(det, 5)}: area x {fmt(abs(det), 5)}, {orient}\n"
            f"trace = {fmt(np.trace(M), 5)}\n"
            f"eigenvalues: {', '.join(fmt(v, 4) for v in ev)}")
