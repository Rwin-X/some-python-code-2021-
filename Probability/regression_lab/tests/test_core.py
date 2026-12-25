import numpy as np
import pytest
from scipy import stats

from regression_lab.core import regression as rg
from regression_lab.core.data import parse

RNG = np.random.default_rng(1)


def test_linear_matches_scipy():
    x = RNG.uniform(0, 10, 50)
    y = 2 + 3 * x + RNG.normal(0, 1, 50)
    r = rg.fit(["x", "y"], np.column_stack([x, y]), "y", ["x"])
    ref = stats.linregress(x, y)
    assert np.allclose(r.coef, [ref.intercept, ref.slope])
    assert np.isclose(r.se[1], ref.stderr)
    assert np.isclose(r.inference()[1][1], ref.pvalue)


def test_polynomial_and_power():
    x = np.arange(1.0, 11)
    r = rg.fit(["x", "y"], np.column_stack([x, 1 + x**2]), "y", ["x"], rg.POLY, 2)
    assert np.allclose(r.coef, [1, 0, 1], atol=1e-8)
    r = rg.fit(["x", "y"], np.column_stack([x, 2 * x**1.5]), "y", ["x"], rg.POWER)
    assert np.isclose(rg.predict(r, [4])[0], 16)


def test_logistic_score_is_zero_and_separation_rejected():
    x = RNG.normal(size=200)
    y = (RNG.random(200) < 1 / (1 + np.exp(-x))).astype(float)
    r = rg.fit(["x", "y"], np.column_stack([x, y]), "y", ["x"], rg.LOGIT)
    assert abs((x * (y - r.fitted)).sum()) < 1e-5
    with pytest.raises(ValueError):
        rg.fit(["x", "y"], np.column_stack([x, x > 0]), "y", ["x"], rg.LOGIT)


def test_parse_and_collinearity():
    names, data = parse("a,b,y\n1,2,3\n2,4,\n3,6,7\n4,8,9\n5,10,12")
    assert names == ["a", "b", "y"] and np.isnan(data[1, 2])
    with pytest.raises(ValueError):
        rg.fit(names, data, "y", ["a", "b"])
