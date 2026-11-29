"""Parsing and formatting helpers. No Qt imports."""
from __future__ import annotations

import math
from fractions import Fraction

import numpy as np


def parse_cell(text: str) -> Fraction:
    """'3', '-2.5', '1/3', '1e-3' to an exact Fraction. Empty text is 0.

    Raises ValueError or ZeroDivisionError on invalid input.
    """
    t = text.strip().replace("\u2212", "-")
    if not t:
        return Fraction(0)
    if "/" not in t:
        t = t.replace(",", ".")
    return Fraction(t)


def fmt(x, prec: int = 6) -> str:
    """Compact number formatting for real and complex values."""
    if isinstance(x, (complex, np.complexfloating)):
        if abs(x.imag) < 1e-12:
            return fmt(x.real, prec)
        return f"{x.real:.{prec}g}{x.imag:+.{prec}g}i"
    x = float(x)
    if not math.isfinite(x):
        return str(x)
    if abs(x) < 1e-12:
        return "0"
    if abs(x - round(x)) < 1e-12 and abs(x) < 1e12:
        return str(int(round(x)))
    return f"{x:.{prec}g}"


def matrix_text(M, prec: int = 6) -> str:
    M = np.atleast_2d(M)
    if M.size == 0:
        return "[ ]"
    cells = [[fmt(v, prec) for v in row] for row in M]
    w = max(len(c) for row in cells for c in row)
    return "\n".join("[ " + "  ".join(c.rjust(w) for c in row) + " ]" for row in cells)


def frac_str(x: Fraction) -> str:
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def frac_mat_str(M: list[list[Fraction]], aug: int = 0) -> str:
    cells = [[frac_str(v) for v in r] for r in M]
    w = max(len(c) for r in cells for c in r)
    out = []
    for r in cells:
        parts = [c.rjust(w) for c in r]
        if aug:
            parts.insert(len(r) - aug, "|")
        out.append("[ " + " ".join(parts) + " ]")
    return "\n".join(out)


def poly_str(co, var: str = "x") -> str:
    """Polynomial from descending coefficients, e.g. 'x^2 - 3x + 2'."""
    n = len(co) - 1
    parts = []
    for i, c in enumerate(co):
        p, c = n - i, float(np.real(c))
        if abs(c) < 1e-12:
            continue
        a = abs(c)
        if p == 0:
            term = fmt(a)
        else:
            term = ("" if abs(a - 1) < 1e-12 else fmt(a)) + var + (f"^{p}" if p > 1 else "")
        parts.append(("-" if c < 0 else "+", term))
    if not parts:
        return "0"
    s = ("-" if parts[0][0] == "-" else "") + parts[0][1]
    for sign, term in parts[1:]:
        s += f" {sign} {term}"
    return s


def to_fractions(M: np.ndarray) -> list[list[Fraction]]:
    return [[Fraction(float(v)).limit_denominator(10**6) for v in row] for row in np.real(M)]
