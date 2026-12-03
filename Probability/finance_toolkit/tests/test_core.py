"""Plain pytest tests for the Qt-free core."""

import pytest

from fintool.core import calculators as calc
from fintool.core import finance as fin
from fintool.core.finance import FinanceError


def test_npv_and_irr():
    assert fin.npv(0.10, [-100, 110]) == pytest.approx(0.0)
    assert fin.irr([-100, 110]) == pytest.approx(0.10, abs=1e-9)
    flows = [-1000, 300, 400, 500, 600]
    r = fin.irr(flows)
    assert fin.npv(r, flows) == pytest.approx(0.0, abs=1e-6)


def test_irr_none_without_sign_change():
    assert fin.irr([100, 100]) is None
    assert fin.irr([-100, -50]) is None


def test_irr_negative_rate():
    r = fin.irr([-100, 50, 40])
    assert r < 0
    assert fin.npv(r, [-100, 50, 40]) == pytest.approx(0.0, abs=1e-6)


def test_payback():
    assert fin.payback_period([-100, 50, 50, 50]) == pytest.approx(2.0)
    assert fin.payback_period([-100, 60, 60]) == pytest.approx(1 + 40 / 60)
    assert fin.payback_period([-100, 10, 10]) is None
    assert fin.payback_period([-100, 60, 60], 0.5) is None


def test_break_even():
    r = fin.break_even(20000, 50, 30, 0, 1500)
    assert r["units"] == pytest.approx(1000)
    assert r["revenue"] == pytest.approx(50000)
    assert r["margin_of_safety_ratio"] == pytest.approx(1 / 3)
    with pytest.raises(FinanceError):
        fin.break_even(100, 10, 10, 0, 0)


def test_loan_annuity_and_equal_principal():
    rows, s = fin.loan_schedule(100000, 0.12, 5, 12, "annuity")
    assert s["first_payment"] == pytest.approx(2224.44, abs=0.01)
    assert rows[-1][4] == 0
    assert sum(r[3] for r in rows) == pytest.approx(100000)
    rows, s = fin.loan_schedule(1200, 0.0, 1, 12, "equal_principal")
    assert s["total_interest"] == pytest.approx(0)
    rows, s = fin.loan_schedule(12000, 0.12, 1, 12, "equal_principal")
    assert rows[0][3] == pytest.approx(1000)
    assert rows[0][2] == pytest.approx(120)


@pytest.mark.parametrize("method", fin.DEPRECIATION_METHODS)
def test_depreciation_reaches_salvage(method):
    rows = fin.depreciation_schedule(100000, 10000, 5, method)
    assert rows[-1][3] == pytest.approx(10000)
    assert sum(r[1] for r in rows) == pytest.approx(90000)


def test_progressive_tax():
    s = fin.tax_summary(100000, 0, 0, 0.0, [(0, 0.10), (50000, 0.20)], 0)
    assert s["payable"] == pytest.approx(5000 + 10000)
    flat = fin.tax_summary(120000, 20000, 0, 0.2, [], 1000)
    assert flat["taxable"] == 100000 and flat["payable"] == pytest.approx(19000)


def test_profit_loss_no_tax_on_loss():
    r = fin.profit_loss(100, 80, 30, 0, 0, 0.2)
    assert r["ebt"] == -10 and r["tax"] == 0 and r["net"] == -10


def test_roi():
    r = fin.roi(50000, 0, 60500, 2)
    assert r["roi"] == pytest.approx(0.21)
    assert r["annualized"] == pytest.approx(0.10)


def test_sensitivity_base_column_matches_project_npv():
    deltas, table = fin.sensitivity(100000, 60000, 25000, 0.2, 5, 0.1, 0.1)
    base = fin.project_npv(100000, 60000, 25000, 0.2, 5, 0.1)
    for values in table.values():
        assert values[2] == pytest.approx(base)
    assert table["revenue"][4] > table["revenue"][0]


def test_cash_flow_schedule_totals():
    rows = fin.cash_flow_schedule(100, 60, 20, 10, 0.2, 3, 0, 0, 5)
    assert rows[0][5] == -100
    assert rows[1][5] == pytest.approx((60 - 20 - 10) * 0.8 + 10)
    assert rows[-1][5] == pytest.approx((60 - 20 - 10) * 0.8 + 10 + 5)


def test_parsing_persian_digits_and_separators():
    assert calc.parse_number("۱٬۲۳۴٫۵") == pytest.approx(1234.5)
    assert calc.parse_number("−5") == -5
    assert calc.parse_series("-1000، ۳۰۰; 400 500") == [-1000, 300, 400, 500]
    assert calc.parse_brackets("0:10, 50000:20") == [(0, 0.10), (50000, 0.20)]


def test_parse_values_errors_name_the_field():
    c = calc.BY_KEY["npv"]
    with pytest.raises(FinanceError) as e:
        calc.parse_values(c.fields, {"rate": "abc", "flows": "1,2"})
    assert "Discount rate" in e.value.en and e.value.fa


@pytest.mark.parametrize("c", calc.CALCULATORS, ids=lambda c: c.key)
def test_every_calculator_runs_on_its_defaults(c):
    result = calc.run(c, {f.key: f.default for f in c.fields})
    assert result.metrics
    for row in result.rows:
        assert len(row) == len(result.headers)
