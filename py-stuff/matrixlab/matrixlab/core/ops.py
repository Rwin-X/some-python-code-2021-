"""Matrix operations. Pure NumPy, no Qt imports.

Every operation takes an optional `check` callable that raises when the caller
cancelled the job (the UI passes ctx.check from run_task).
"""
from __future__ import annotations

import math
from typing import Callable

import numpy as np

from .errors import MatrixError
from .numfmt import fmt, poly_str, to_fractions
from .steps import gauss_jordan

Check = Callable[[], None]


def _noop() -> None:
    return None


class Result:
    """Outcome of an operation: a title, named matrices and a text summary."""

    def __init__(self, title: str, mats: list | None = None, text: str = ""):
        self.title = title
        self.mats = [(label, np.atleast_2d(np.array(m))) for label, m in (mats or [])]
        self.text = text


def need_square(M: np.ndarray, what: str) -> None:
    if M.shape[0] != M.shape[1]:
        raise MatrixError(f"{what} needs a square matrix (got {M.shape[0]}x{M.shape[1]}).")


def same_shape(A: np.ndarray, B: np.ndarray, op: str) -> None:
    if A.shape != B.shape:
        raise MatrixError(
            f"{op} needs equal shapes (A is {A.shape[0]}x{A.shape[1]}, B is {B.shape[0]}x{B.shape[1]}).")


def lu_decomp(M: np.ndarray, check: Check = _noop):
    """Partial-pivoting LU: returns P, L, U with P @ M = L @ U."""
    A = M.astype(float).copy()
    n = A.shape[0]
    P, L = np.eye(n), np.eye(n)
    for k in range(n - 1):
        check()
        p = int(np.argmax(np.abs(A[k:, k]))) + k
        if abs(A[p, k]) < 1e-14:
            continue
        if p != k:
            A[[k, p]] = A[[p, k]]
            P[[k, p]] = P[[p, k]]
            L[[k, p], :k] = L[[p, k], :k]
        L[k + 1:, k] = A[k + 1:, k] / A[k, k]
        A[k + 1:, k:] -= np.outer(L[k + 1:, k], A[k, k:])
    return P, L, np.triu(A)


# ---- unary operations: fn(M, k, check) -> Result ---------------------------
def u_transpose(M, k, check=_noop):
    return Result("Transpose", [("M^T", M.T)])


def u_det(M, k, check=_noop):
    need_square(M, "Determinant")
    d = np.linalg.det(M)
    note = "   (matrix is singular)" if abs(d) < 1e-10 else ""
    return Result("Determinant", [("det", [[d]])], f"det = {fmt(d, 10)}{note}")


def u_inverse(M, k, check=_noop):
    need_square(M, "Inverse")
    try:
        inv = np.linalg.inv(M)
    except np.linalg.LinAlgError:
        raise MatrixError("Matrix is singular: it has no inverse.")
    cond = np.linalg.cond(M)
    err = np.abs(M @ inv - np.eye(M.shape[0])).max()
    warn = "\nWarning: ill-conditioned, the result may be inaccurate." if cond > 1e12 else ""
    return Result("Inverse", [("M^-1", inv)], f"cond2 = {fmt(cond)}\nmax|M*M^-1 - I| = {err:.2e}{warn}")


def u_pinv(M, k, check=_noop):
    return Result("Pseudo-inverse (Moore-Penrose)", [("M+", np.linalg.pinv(M))])


def u_rank(M, k, check=_noop):
    r = int(np.linalg.matrix_rank(M))
    return Result("Rank and nullity", [("rank", [[r]])],
                  f"rank = {r}   nullity = {M.shape[1] - r}   (shape {M.shape[0]}x{M.shape[1]})")


def u_trace(M, k, check=_noop):
    need_square(M, "Trace")
    t = np.trace(M)
    return Result("Trace", [("trace", [[t]])], f"trace = {fmt(t, 10)}")


def u_power(M, k, check=_noop):
    need_square(M, "Matrix power")
    n = int(round(k))
    if abs(k - n) > 1e-9:
        raise MatrixError("The exponent n (k / n box) must be an integer.")
    try:
        P = np.linalg.matrix_power(M, n)
    except np.linalg.LinAlgError:
        raise MatrixError("A negative power needs an invertible matrix.")
    return Result(f"Power M^{n}", [(f"M^{n}", P)])


def u_scalar(M, k, check=_noop):
    return Result(f"Scalar multiple {fmt(k)} * M", [("k*M", k * M)])


def u_rref(M, k, check=_noop):
    R, piv, _ = gauss_jordan(to_fractions(M), check=check)
    arr = np.array([[float(v) for v in r] for r in R])
    return Result("Reduced row-echelon form", [("RREF", arr)],
                  f"pivot columns: {[p + 1 for p in piv]}   rank = {len(piv)}")


def u_lu(M, k, check=_noop):
    need_square(M, "LU decomposition")
    P, L, U = lu_decomp(M, check)
    err = np.abs(P @ M - L @ U).max()
    return Result("LU decomposition  (P M = L U)", [("P", P), ("L", L), ("U", U)], f"max|PM - LU| = {err:.2e}")


def u_qr(M, k, check=_noop):
    Q, R = np.linalg.qr(M)
    return Result("QR decomposition  (M = Q R)", [("Q", Q), ("R", R)], f"max|M - QR| = {np.abs(M - Q @ R).max():.2e}")


def u_chol(M, k, check=_noop):
    need_square(M, "Cholesky")
    if not np.allclose(M, M.T):
        raise MatrixError("Cholesky needs a symmetric matrix.")
    try:
        L = np.linalg.cholesky(M)
    except np.linalg.LinAlgError:
        raise MatrixError("Matrix is not positive definite: Cholesky failed.")
    return Result("Cholesky  (M = L L^T)", [("L", L)], f"max|M - LL^T| = {np.abs(M - L @ L.T).max():.2e}")


def u_eig(M, k, check=_noop):
    need_square(M, "Eigen-decomposition")
    sym = np.allclose(M, M.T)
    w, V = np.linalg.eigh(M) if sym else np.linalg.eig(M)
    res = np.abs(M @ V - V * w).max()
    kind = "symmetric: real eigenvalues, orthonormal eigenvectors" if sym else "general matrix"
    lines = [f"l{i + 1} = {fmt(v, 8)}" for i, v in enumerate(w[:50])]
    if len(w) > 50:
        lines.append(f"... ({len(w) - 50} more)")
    return Result("Eigenvalues and eigenvectors",
                  [("eigenvalues", w.reshape(-1, 1)), ("eigenvectors (columns)", V)],
                  f"({kind})\n" + "\n".join(lines) + f"\nmax|MV - V diag(l)| = {res:.2e}")


def u_svd(M, k, check=_noop):
    U, S, Vt = np.linalg.svd(M)
    Sig = np.zeros(M.shape)
    Sig[:len(S), :len(S)] = np.diag(S)
    err = np.abs(M - U @ Sig @ Vt).max()
    shown = ", ".join(fmt(s, 8) for s in S[:20]) + (" ..." if len(S) > 20 else "")
    return Result("Singular value decomposition  (M = U S V^T)", [("U", U), ("S", Sig), ("V^T", Vt)],
                  f"singular values: {shown}\nmax|M - USV^T| = {err:.2e}")


def u_norms(M, k, check=_noop):
    s = np.linalg.svd(M, compute_uv=False)
    cond = s[0] / s[-1] if s[-1] > 1e-300 else math.inf
    rows = [("Frobenius", np.linalg.norm(M, "fro")), ("1-norm (max column sum)", np.linalg.norm(M, 1)),
            ("inf-norm (max row sum)", np.linalg.norm(M, np.inf)), ("2-norm (spectral)", s[0]),
            ("Nuclear", s.sum()), ("cond2", cond)]
    return Result("Norms and condition number", [], "\n".join(f"{n:<26}= {fmt(v, 8)}" for n, v in rows))


def u_null(M, k, check=_noop):
    U, S, Vt = np.linalg.svd(M)
    tol = max(M.shape) * (S[0] if S.size else 0) * np.finfo(float).eps
    rank = int((S > tol).sum())
    N = Vt[rank:].T
    if N.shape[1] == 0:
        return Result("Null space", [], "The null space is {0} (full column rank).")
    return Result("Null space  (basis columns)", [("N", N)],
                  f"nullity = {N.shape[1]}   max|M N| = {np.abs(M @ N).max():.2e}")


def u_cofactor(M, k, check=_noop):
    need_square(M, "Cofactor matrix")
    n = M.shape[0]
    d = np.linalg.det(M)
    if abs(d) > 1e-10 * max(1.0, np.abs(M).max() ** n):
        C = d * np.linalg.inv(M).T
    else:
        C = np.zeros((n, n))
        for i in range(n):
            check()
            for j in range(n):
                minor = np.delete(np.delete(M, i, 0), j, 1)
                C[i, j] = (-1) ** (i + j) * (np.linalg.det(minor) if n > 1 else 1.0)
    return Result("Cofactor and adjugate", [("cofactor C", C), ("adjugate C^T", C.T)],
                  "M * adj(M) = det(M) * I")


def u_charpoly(M, k, check=_noop):
    need_square(M, "Characteristic polynomial")
    co = np.poly(M)
    return Result("Characteristic polynomial", [("coefficients", co.reshape(1, -1))],
                  f"p(x) = det(xI - M) = {poly_str(co)}")


UNARY_OPS = {
    "Transpose": u_transpose, "Determinant": u_det, "Inverse": u_inverse,
    "Pseudo-inverse": u_pinv, "Rank and nullity": u_rank, "Trace": u_trace,
    "Power M^n  (n = k box)": u_power, "Scalar multiple k * M": u_scalar,
    "RREF (row-reduced echelon)": u_rref, "LU decomposition": u_lu, "QR decomposition": u_qr,
    "Cholesky": u_chol, "Eigenvalues and eigenvectors": u_eig, "SVD": u_svd,
    "Norms and condition number": u_norms, "Null space": u_null,
    "Cofactor and adjugate": u_cofactor, "Characteristic polynomial": u_charpoly,
}


# ---- binary operations: fn(A, B, check) -> Result ---------------------------
def b_add(A, B, check=_noop):
    same_shape(A, B, "A + B")
    return Result("A + B", [("A+B", A + B)])


def b_sub(A, B, check=_noop):
    same_shape(A, B, "A - B")
    return Result("A - B", [("A-B", A - B)])


def b_mul(A, B, check=_noop):
    if A.shape[1] != B.shape[0]:
        raise MatrixError(
            f"A x B needs cols(A) = rows(B)  (A is {A.shape[0]}x{A.shape[1]}, B is {B.shape[0]}x{B.shape[1]}).")
    return Result("A x B", [("A*B", A @ B)], f"result shape {A.shape[0]}x{B.shape[1]}")


def b_had(A, B, check=_noop):
    same_shape(A, B, "Hadamard product")
    return Result("Hadamard product A o B", [("AoB", A * B)])


def b_kron(A, B, check=_noop):
    if A.size * B.size > 4_000_000:
        raise MatrixError("Kronecker product would be too large.")
    return Result("Kronecker product A (x) B", [("A(x)B", np.kron(A, B))])


def b_solve(A, B, check=_noop):
    if A.shape[0] != B.shape[0]:
        raise MatrixError("A X = B needs rows(A) = rows(B).")
    if A.shape[0] == A.shape[1]:
        try:
            X = np.linalg.solve(A, B)
            note = "unique solution (A square and invertible)"
        except np.linalg.LinAlgError:
            X = np.linalg.lstsq(A, B, rcond=None)[0]
            note = "A is singular: minimum-norm least-squares solution"
    else:
        X = np.linalg.lstsq(A, B, rcond=None)[0]
        note = "non-square system: least-squares solution"
    return Result("Solve A X = B", [("X", X)], f"{note}\nmax|A X - B| = {np.abs(A @ X - B).max():.2e}")


BINARY_OPS = {
    "A + B": b_add, "A - B": b_sub, "A x B": b_mul, "A o B  (Hadamard)": b_had,
    "A (x) B  (Kronecker)": b_kron, "Solve  A X = B": b_solve,
}
