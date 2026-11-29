"""Exact Gauss-Jordan with Fractions, producing step-by-step text. No Qt imports.

`run_mode` is a top-level function with picklable arguments so the UI can run it
through run_process (pure-Python CPU work).
"""
from __future__ import annotations

from fractions import Fraction
from typing import Callable

from .errors import MatrixError
from .numfmt import frac_mat_str, frac_str

MODES = (
    "Row reduction (RREF) of A",
    "Determinant of A (exact)",
    "Inverse of A via [A | I]",
    "Solve A x = b  (b = first column of B)",
)
MAX_EXACT_SIZE = 12

Rows = list[list[Fraction]]


def gauss_jordan(M: Rows, ncoef: int | None = None, steps: list[str] | None = None,
                 check: Callable[[], None] = lambda: None):
    """Return (rref, pivot_columns, det_factor). Appends each operation to `steps`."""
    A = [row[:] for row in M]
    m, n = len(A), len(A[0])
    ncoef = n if ncoef is None else ncoef
    aug = n - ncoef
    log = steps.append if steps is not None else (lambda s: None)
    r, pivots, detf = 0, [], Fraction(1)
    log("Start\n" + frac_mat_str(A, aug))
    for c in range(ncoef):
        check()
        if r >= m:
            break
        p = next((i for i in range(r, m) if A[i][c] != 0), None)
        if p is None:
            log(f"Column {c + 1}: no pivot available (free column)")
            continue
        if p != r:
            A[r], A[p] = A[p], A[r]
            detf *= -1
            log(f"R{r + 1} <-> R{p + 1}\n" + frac_mat_str(A, aug))
        pv = A[r][c]
        if pv != 1:
            A[r] = [v / pv for v in A[r]]
            detf *= pv
            log(f"R{r + 1} <- R{r + 1} / ({frac_str(pv)})\n" + frac_mat_str(A, aug))
        for i in range(m):
            if i != r and A[i][c] != 0:
                f = A[i][c]
                A[i] = [a - f * b for a, b in zip(A[i], A[r])]
                log(f"R{i + 1} <- R{i + 1} - ({frac_str(f)}) * R{r + 1}\n" + frac_mat_str(A, aug))
        pivots.append(c)
        r += 1
    return A, pivots, detf


def lin_expr(const: Fraction, coeffs: dict[int, Fraction]) -> str:
    s = frac_str(const)
    for j, c in coeffs.items():
        if c == 0:
            continue
        sign = "-" if c > 0 else "+"
        mag = abs(c)
        s += f" {sign} t{j + 1}" if mag == 1 else f" {sign} ({frac_str(mag)}) * t{j + 1}"
    return s


def run_mode(mode: int, A: Rows, B: Rows) -> str:
    """Produce the full step log plus a conclusion for one of MODES."""
    m, n = len(A), len(A[0])
    if m > MAX_EXACT_SIZE or n > MAX_EXACT_SIZE:
        raise MatrixError(f"Exact steps are limited to {MAX_EXACT_SIZE}x{MAX_EXACT_SIZE} matrices.")
    steps: list[str] = []
    if mode == 0:
        R, piv, _ = gauss_jordan(A, steps=steps)
        tail = f"RREF:\n{frac_mat_str(R)}\npivot columns: {[p + 1 for p in piv]}   rank = {len(piv)}"
    elif mode == 1:
        if m != n:
            raise MatrixError("Determinant needs a square matrix.")
        _, piv, detf = gauss_jordan(A, steps=steps)
        if len(piv) == n:
            tail = f"det(A) = (-1)^(#swaps) * product of pivots = {frac_str(detf)}"
        else:
            tail = "det(A) = 0   (a column had no pivot)"
    elif mode == 2:
        if m != n:
            raise MatrixError("Inverse needs a square matrix.")
        aug = [A[r] + [Fraction(int(r == c)) for c in range(n)] for r in range(m)]
        R, piv, _ = gauss_jordan(aug, ncoef=n, steps=steps)
        if len([p for p in piv if p < n]) < n:
            tail = "A is singular: no inverse exists."
        else:
            tail = "A^-1 =\n" + frac_mat_str([row[n:] for row in R])
    elif mode == 3:
        if len(B) != m:
            raise MatrixError("Rows of B must equal rows of A.")
        aug = [A[r] + [B[r][0]] for r in range(m)]
        R, piv, _ = gauss_jordan(aug, ncoef=n, steps=steps)
        if any(all(v == 0 for v in row[:n]) and row[n] != 0 for row in R):
            tail = "No solution: the system is inconsistent."
        else:
            free = [j for j in range(n) if j not in piv]
            if not free:
                tail = "Unique solution:\n" + "\n".join(f"x{j + 1} = {frac_str(R[j][n])}" for j in range(n))
            else:
                lines = []
                for j in range(n):
                    if j in free:
                        lines.append(f"x{j + 1} = t{j + 1}   (free)")
                    else:
                        row = R[piv.index(j)]
                        lines.append(f"x{j + 1} = {lin_expr(row[n], {f: row[f] for f in free})}")
                s = "s" if len(free) > 1 else ""
                tail = f"Infinitely many solutions ({len(free)} free variable{s}):\n" + "\n".join(lines)
    else:
        raise MatrixError("Unknown mode.")
    body = "\n\n".join(f"Step {k}:  {s}" if k else s for k, s in enumerate(steps))
    return body + "\n\n" + tail
