"""Financial model: schedules and performance measures. Pure Python, no Qt.

Simplifications (stated so results can be judged):
- Cash flows are nominal; revenue and costs escalate with their own inflation rates.
- Loan draws follow the investment phasing; draws occur at year end, so interest
  during construction accrues on the opening balance and is capitalized into the loan.
- Capitalized interest is not added to the depreciation base.
- Equal-principal repayment after the grace period; loan not repaid within the horizon is flagged.
- Tax uses loss carry-forward without expiry; the project (unlevered) cash flow uses
  tax computed on EBIT, the equity cash flow uses actual tax after interest.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import accumulate
from typing import Optional

from . import finance as fin
from .model import Project


@dataclass(frozen=True)
class Scenario:
    """Multipliers applied on top of the project inputs (sensitivity analysis)."""
    price: float = 1.0
    volume: float = 1.0
    var_cost: float = 1.0
    fixed_cost: float = 1.0
    capex: float = 1.0


# Row keys per schedule. "rev:<i>" rows (one per product) are inserted after "util".
SCHEDULES: dict[str, list[str]] = {
    "sales": ["util", "rev_total", "var_cost", "fixed_cost", "ebitda"],
    "income": ["rev_total", "var_cost", "fixed_cost", "ebitda", "depreciation", "ebit",
               "interest", "ebt", "tax", "net_profit"],
    "debt": ["loan_draw", "idc", "loan_open", "principal", "interest", "loan_close",
             "debt_service", "cfads", "dscr"],
    "cashflow": ["ebitda", "unlev_tax", "capex", "d_nwc", "nwc_recovery", "salvage",
                 "pcf", "pcf_cum", "pcf_disc", "ecf", "ecf_cum"],
}


@dataclass
class Result:
    years: list
    rows: dict
    labels: dict          # dynamic row labels (product names)
    metrics: dict
    warnings: list
    first_operation_index: int


def _tax(base: list, rate: float) -> list:
    loss = 0.0
    out = []
    for b in base:
        if b < 0.0:
            loss += -b
            out.append(0.0)
        else:
            use = min(loss, b)
            loss -= use
            out.append((b - use) * rate)
    return out


def compute(p: Project, sc: Scenario = Scenario()) -> Result:
    errs = p.validate()
    if errs:
        raise ValueError(errs[0])
    H, C, N = p.horizon, p.construction_years, p.operation_years
    rng = range(H)
    years = [p.base_year + k for k in rng]
    pidx = [(1.0 + p.price_inflation) ** k for k in rng]
    cidx = [(1.0 + p.cost_inflation) ** k for k in rng]
    ph = p.normalized_phasing()
    warnings: list = []
    if not p.products:
        warnings.append("w.no_products")

    # Capacity utilization
    util = [0.0] * H
    for j in range(N):
        if p.ramp_years > 0 and j < p.ramp_years:
            u = p.util_first + (p.util_max - p.util_first) * j / p.ramp_years
        else:
            u = p.util_max
        util[C + j] = max(0.0, min(1.0, u))

    # Production and sales
    rows: dict = {}
    labels: dict = {}
    rev_total = [0.0] * H
    var_cost = [0.0] * H
    for i, pr in enumerate(p.products):
        key = f"rev:{i}"
        units = [pr.capacity * util[t] * sc.volume for t in rng]
        rows[key] = [units[t] * pr.price * sc.price * pidx[t] for t in rng]
        labels[key] = pr.name
        for t in rng:
            rev_total[t] += rows[key][t]
            var_cost[t] += units[t] * pr.var_cost * sc.var_cost * cidx[t]
    fixed_base = sum(o.amount for o in p.opex) * sc.fixed_cost
    fixed = [fixed_base * cidx[t] if t >= C else 0.0 for t in rng]

    # Investment and depreciation
    capex_total = sum(c.amount for c in p.capex) * (1.0 + p.contingency) * sc.capex
    capex = [capex_total * ph[t] if t < C else 0.0 for t in rng]
    dep = [0.0] * H
    for c in p.capex:
        if c.life > 0:
            base = c.amount * (1.0 + p.contingency) * sc.capex
            for j in range(min(c.life, N)):
                dep[C + j] += base / c.life

    # Loan
    loan_total = (1.0 - p.equity_share) * capex_total
    draw = [loan_total * ph[t] if t < C else 0.0 for t in rng]
    l_open, l_close = [0.0] * H, [0.0] * H
    idc, interest, principal = [0.0] * H, [0.0] * H, [0.0] * H
    bal = 0.0
    for t in range(C):
        l_open[t] = bal
        idc[t] = bal * p.loan_rate
        bal += draw[t] + idc[t]
        l_close[t] = bal
    start_bal = bal
    for j in range(N):
        t = C + j
        l_open[t] = bal
        interest[t] = bal * p.loan_rate
        pay = 0.0
        if p.repay_years > 0 and p.grace_years <= j < p.grace_years + p.repay_years:
            pay = min(bal, start_bal / p.repay_years)
        principal[t] = pay
        bal -= pay
        l_close[t] = bal
    if bal > 1e-6 * max(1.0, capex_total):
        warnings.append("w.loan_not_repaid")

    # Income statement
    ebitda = [rev_total[t] - var_cost[t] - fixed[t] for t in rng]
    ebit = [ebitda[t] - dep[t] for t in rng]
    ebt = [ebit[t] - interest[t] for t in rng]
    tax = _tax(ebt, p.tax_rate)
    unlev_tax = _tax(ebit, p.tax_rate)
    net = [ebt[t] - tax[t] for t in rng]

    # Working capital and terminal items
    nwc = [p.nwc_pct * rev_total[t] for t in rng]
    d_nwc = [nwc[t] - (nwc[t - 1] if t else 0.0) for t in rng]
    nwc_rec = [0.0] * H
    salvage = [0.0] * H
    if p.recover_nwc:
        nwc_rec[-1] = nwc[-1]
    salvage[-1] = p.salvage_pct * capex_total

    # Cash flows
    pcf = [ebitda[t] - unlev_tax[t] - capex[t] - d_nwc[t] + nwc_rec[t] + salvage[t] for t in rng]
    ecf = [ebitda[t] - interest[t] - tax[t] - capex[t] + draw[t] - principal[t]
           - d_nwc[t] + nwc_rec[t] + salvage[t] for t in rng]
    r = p.discount_rate
    pcf_disc = [pcf[t] / (1.0 + r) ** t for t in rng]
    debt_service = [principal[t] + interest[t] for t in rng]
    cfads = [ebitda[t] - tax[t] - d_nwc[t] for t in rng]
    dscr = [cfads[t] / debt_service[t] if debt_service[t] > 1e-9 else 0.0 for t in rng]
    dscr_vals = [dscr[t] for t in rng if debt_service[t] > 1e-9]

    rows.update({
        "util": util, "rev_total": rev_total, "var_cost": var_cost, "fixed_cost": fixed,
        "ebitda": ebitda, "depreciation": dep, "ebit": ebit, "interest": interest,
        "ebt": ebt, "tax": tax, "net_profit": net, "loan_draw": draw, "idc": idc,
        "loan_open": l_open, "principal": principal, "loan_close": l_close,
        "debt_service": debt_service, "cfads": cfads, "dscr": dscr,
        "unlev_tax": unlev_tax, "capex": capex, "d_nwc": d_nwc, "nwc_recovery": nwc_rec,
        "salvage": salvage, "pcf": pcf, "pcf_cum": list(accumulate(pcf)),
        "pcf_disc": pcf_disc, "ecf": ecf, "ecf_cum": list(accumulate(ecf)),
    })

    # Break-even utilization in the first year of full utilization
    s = C + min(max(p.ramp_years, 0), N - 1)
    contribution = sum(pr.capacity * (pr.price * sc.price * pidx[s] - pr.var_cost * sc.var_cost * cidx[s])
                       for pr in p.products)
    be: Optional[float] = (fixed[s] + dep[s] + interest[s]) / contribution if contribution > 0 else None

    pv_capex = sum(capex[t] / (1.0 + r) ** t for t in rng)
    npv_p = fin.npv(r, pcf)
    metrics = {
        "capex": capex_total,
        "loan": loan_total,
        "npv": npv_p,
        "irr": fin.irr(pcf),
        "mirr": fin.mirr(pcf, r, r),
        "payback": fin.payback(pcf),
        "payback_disc": fin.payback(pcf, r),
        "npv_equity": fin.npv(p.equity_discount_rate, ecf),
        "irr_equity": fin.irr(ecf),
        "dscr_min": min(dscr_vals) if dscr_vals else None,
        "dscr_avg": sum(dscr_vals) / len(dscr_vals) if dscr_vals else None,
        "break_even": be,
        "pi": 1.0 + npv_p / pv_capex if pv_capex > 0 else None,
    }
    return Result(years, rows, labels, metrics, warnings, C)
