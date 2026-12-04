import math

from comfar_lite.core import finance as fin
from comfar_lite.core.calc import SCHEDULES, Scenario, compute
from comfar_lite.core.model import Project
from comfar_lite.core.sample import sample_project
from comfar_lite.core.sensitivity import run_sensitivity


def test_irr_known_value():
    assert math.isclose(fin.irr([-100, 60, 60]), 0.130662, abs_tol=1e-5)
    assert fin.irr([100, 50]) is None


def test_npv_and_payback():
    assert math.isclose(fin.npv(0.1, [-100, 110]), 0.0, abs_tol=1e-9)
    assert math.isclose(fin.payback([-100, 60, 60]), 2 + 40 / 60)
    assert fin.payback([-100, 10, 10]) is None


def test_mirr_between_rates():
    m = fin.mirr([-100, 50, 50, 50], 0.1, 0.1)
    assert 0.0 < m < fin.irr([-100, 50, 50, 50])


def test_sample_runs_and_identities():
    p = sample_project()
    r = compute(p)
    H = p.horizon
    assert all(len(v) == H for v in r.rows.values())
    assert math.isclose(sum(r.rows["capex"]), r.metrics["capex"])
    assert math.isclose(sum(r.rows["loan_draw"]), r.metrics["loan"])
    assert r.rows["loan_close"][-1] < 1e-6
    assert r.metrics["npv"] > 0 and 0 < r.metrics["irr"] < 1
    for t in range(H):
        # profit identity
        assert math.isclose(r.rows["net_profit"][t],
                            r.rows["ebt"][t] - r.rows["tax"][t], abs_tol=1e-6)
    assert math.isclose(r.rows["pcf_cum"][-1], sum(r.rows["pcf"]))
    for keys in SCHEDULES.values():
        for k in keys:
            assert k in r.rows


def test_scenario_monotonic():
    p = sample_project()
    base = compute(p).metrics["npv"]
    assert compute(p, Scenario(price=1.1)).metrics["npv"] > base
    assert compute(p, Scenario(capex=1.1)).metrics["npv"] < base
    assert compute(p, Scenario(var_cost=1.1)).metrics["npv"] < base


def test_no_debt_means_no_dscr():
    p = sample_project()
    p.equity_share = 1.0
    m = compute(p).metrics
    assert m["dscr_min"] is None and m["loan"] == 0.0


def test_validation():
    p = Project(construction_years=30, operation_years=40)
    assert p.validate() == ["err.horizon"]


def test_roundtrip_dict():
    p = sample_project()
    q = Project.from_dict(p.to_dict())
    assert q == p


def test_sensitivity_switching_value_zeroes_npv():
    p = sample_project()
    out = run_sensitivity(p.to_dict())
    sw = out["vars"]["price"]["switching"]
    assert sw is not None and sw < 0
    npv = compute(p, Scenario(price=1 + sw)).metrics["npv"]
    assert abs(npv) < 1.0
    # the zero-delta column equals the base case
    assert math.isclose(out["vars"]["price"]["points"][2][0], out["base"]["npv"])
