"""Matrix analysis for the dashboard. Pure NumPy, no Qt imports."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .numfmt import fmt

TILE_KEYS = (
    "Shape", "Rank / Nullity", "Min / Max", "Mean", "Zero entries", "Frobenius norm",
    "Spectral norm", "Cond2", "Trace", "Determinant", "Invertible", "Definiteness",
)
WIDE_KEYS = ("Properties", "Eigenvalues")


@dataclass
class DashData:
    heat: np.ndarray
    singular: np.ndarray
    eigen: np.ndarray
    stats: dict[str, str] = field(default_factory=dict)


def _definiteness(M: np.ndarray) -> str:
    ev = np.linalg.eigvalsh(M)
    t = 1e-10 * max(1.0, float(np.abs(ev).max()))
    if (ev > t).all():
        return "positive definite"
    if (ev >= -t).all():
        return "positive semi-definite"
    if (ev < -t).all():
        return "negative definite"
    if (ev <= t).all():
        return "negative semi-definite"
    return "indefinite"


def properties(M: np.ndarray) -> list[str]:
    r = M.shape[0]
    flags = []
    if np.allclose(M, M.T):
        flags.append("symmetric")
    if np.allclose(M, -M.T):
        flags.append("skew-symmetric")
    if np.allclose(M, np.diag(np.diag(M))):
        flags.append("diagonal")
    if np.allclose(M, np.triu(M)):
        flags.append("upper-triangular")
    if np.allclose(M, np.tril(M)):
        flags.append("lower-triangular")
    if np.allclose(M, np.eye(r)):
        flags.append("identity")
    if np.allclose(M @ M.T, np.eye(r)):
        flags.append("orthogonal")
    if np.allclose(M @ M, M):
        flags.append("idempotent")
    return flags


def compute_dash(M: np.ndarray, check=lambda: None) -> DashData:
    """Compute everything the dashboard shows. Safe to run in a worker thread."""
    M = np.atleast_2d(M)
    if np.iscomplexobj(M) and np.allclose(M.imag, 0):
        M = M.real
    r, c = M.shape
    sv = np.linalg.svd(M, compute_uv=False)
    stats = {"Shape": f"{r} x {c}"}
    if np.iscomplexobj(M):
        stats["Frobenius norm"] = fmt(np.linalg.norm(M), 8)
        stats["Rank / Nullity"] = f"{int(np.linalg.matrix_rank(M))} / {c - int(np.linalg.matrix_rank(M))}"
        eig = np.linalg.eigvals(M) if r == c else np.array([])
        return DashData(np.real(M), sv, eig, stats)
    check()
    rank = int(np.linalg.matrix_rank(M))
    stats.update({
        "Rank / Nullity": f"{rank} / {c - rank}",
        "Min / Max": f"{fmt(M.min())} / {fmt(M.max())}",
        "Mean": fmt(M.mean()),
        "Zero entries": f"{100 * np.mean(np.isclose(M, 0)):.0f}%",
        "Frobenius norm": fmt(np.linalg.norm(M), 8),
        "Spectral norm": fmt(sv[0], 8),
        "Cond2": fmt(sv[0] / sv[-1], 6) if sv[-1] > 1e-300 else "inf",
    })
    eig = np.array([])
    if r == c:
        check()
        eig = np.linalg.eigvals(M)
        stats["Trace"] = fmt(np.trace(M), 8)
        stats["Determinant"] = fmt(np.linalg.det(M), 8)
        stats["Invertible"] = "yes" if rank == r else "no (singular)"
        stats["Properties"] = ", ".join(properties(M)) or "none"
        if np.allclose(M, M.T):
            stats["Definiteness"] = _definiteness(M)
        stats["Eigenvalues"] = ", ".join(fmt(v, 4) for v in eig[:6]) + (" ..." if len(eig) > 6 else "")
    return DashData(M, sv, eig, stats)
