"""Core tests: plain pytest, no Qt."""
from fractions import Fraction

import numpy as np
import pytest

from matrixlab.core import analysis, ops, steps
from matrixlab.core.errors import MatrixError
from matrixlab.core.numfmt import fmt, parse_cell, poly_str

RNG = np.random.default_rng(0)
M3 = np.array([[2.0, 1, 1], [1, 3, 2], [1, 0, 0]])


def F(rows):
    return [[Fraction(v) for v in r] for r in rows]


def test_parse_cell_variants():
    assert parse_cell("1/3") == Fraction(1, 3)
    assert parse_cell("-2.5") == Fraction(-5, 2)
    assert parse_cell("1,5") == Fraction(3, 2)
    assert parse_cell("") == 0
    with pytest.raises(ValueError):
        parse_cell("abc")
    with pytest.raises(ZeroDivisionError):
        parse_cell("1/0")


def test_fmt_and_poly():
    assert fmt(3.0) == "3" and fmt(1e-15) == "0" and fmt(0.5) == "0.5"
    assert fmt(1 + 2j) == "1+2i"
    assert poly_str([1, -3, 2]) == "x^2 - 3x + 2"


@pytest.mark.parametrize("name", [n for n in ops.UNARY_OPS if n != "Cholesky"])
def test_every_unary_op_runs(name):
    res = ops.UNARY_OPS[name](M3, 2.0)
    assert res.title


def test_inverse_det_rank():
    inv = ops.u_inverse(M3, 0).mats[0][1]
    assert np.allclose(M3 @ inv, np.eye(3))
    assert ops.u_det(M3, 0).mats[0][1][0, 0] == pytest.approx(np.linalg.det(M3))
    assert "rank = 3" in ops.u_rank(M3, 0).text


def test_singular_inverse_raises():
    with pytest.raises(MatrixError):
        ops.u_inverse(np.array([[1.0, 2], [2, 4]]), 0)


def test_lu_reconstructs():
    A = RNG.normal(size=(6, 6))
    P, L, U = ops.lu_decomp(A)
    assert np.allclose(P @ A, L @ U)
    assert np.allclose(L, np.tril(L)) and np.allclose(U, np.triu(U))


def test_cholesky_and_symmetric_eig():
    B = RNG.normal(size=(4, 4))
    S = B @ B.T + 4 * np.eye(4)
    L = ops.u_chol(S, 0).mats[0][1]
    assert np.allclose(L @ L.T, S)
    w = ops.u_eig(S, 0).mats[0][1].ravel()
    assert np.allclose(sorted(w), sorted(np.linalg.eigvalsh(S)))


def test_cofactor_both_paths():
    for A in (M3, np.array([[1.0, 2, 3], [4, 5, 6], [7, 8, 9]])):  # invertible and singular
        C = ops.u_cofactor(A, 0).mats[0][1]
        assert np.allclose(A @ C.T, np.linalg.det(A) * np.eye(3), atol=1e-9)


def test_binary_shape_errors_and_results():
    A, B = np.ones((2, 3)), np.ones((3, 2))
    assert ops.b_mul(A, B).mats[0][1].shape == (2, 2)
    with pytest.raises(MatrixError):
        ops.b_add(A, B)
    with pytest.raises(MatrixError):
        ops.b_mul(A, A)
    X = ops.b_solve(M3, np.eye(3)).mats[0][1]
    assert np.allclose(M3 @ X, np.eye(3))


def test_cancellation_is_honoured():
    class Stop(Exception):
        pass

    def check():
        raise Stop()

    with pytest.raises(Stop):
        ops.lu_decomp(RNG.normal(size=(5, 5)), check)


def test_exact_inverse_steps():
    A = F([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]])
    text = steps.run_mode(2, A, F([[1]] * 3))
    assert "[  4  3 -1 ]" in text and "A^-1" in text


def test_exact_det_and_rref_fractions():
    assert "= -1" in steps.run_mode(1, F([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]]), F([[0]] * 3))
    text = steps.run_mode(0, F([[1, 2], [3, 4]]), F([[0], [0]]))
    assert "rank = 2" in text
    assert "det(A) = 0" in steps.run_mode(1, F([[1, 2], [2, 4]]), F([[0], [0]]))


def test_solve_modes():
    unique = steps.run_mode(3, F([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]]), F([[8], [-11], [-3]]))
    assert "x1 = 2" in unique and "x2 = 3" in unique and "x3 = -1" in unique
    assert "inconsistent" in steps.run_mode(3, F([[1, 1], [1, 1]]), F([[1], [2]]))
    assert "free variable" in steps.run_mode(3, F([[1, 1], [2, 2]]), F([[2], [4]]))


def test_steps_size_limit():
    n = steps.MAX_EXACT_SIZE + 1
    with pytest.raises(MatrixError):
        steps.run_mode(0, F(np.eye(n, dtype=int).tolist()), F([[0]] * n))


def test_dashboard_flags_and_definiteness():
    d = analysis.compute_dash(np.eye(3)).stats
    assert "identity" in d["Properties"] and d["Definiteness"] == "positive definite"
    d = analysis.compute_dash(np.diag([1.0, -1.0])).stats
    assert d["Definiteness"] == "indefinite"
    d = analysis.compute_dash(np.ones((2, 3)))
    assert d.eigen.size == 0 and d.stats["Rank / Nullity"] == "1 / 2"
