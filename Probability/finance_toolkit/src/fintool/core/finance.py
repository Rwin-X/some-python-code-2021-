"""Pure financial math. No Qt imports. All rates are fractions (0.10 means 10 percent)."""

from __future__ import annotations

from collections.abc import Sequence

MAX_YEARS = 100
MAX_PERIODS = 1200


class FinanceError(ValueError):
    """Inputs cannot produce a meaningful result. Carries an English and a Persian message."""

    def __init__(self, en: str, fa: str = ""):
        super().__init__(en)
        self.en = en
        self.fa = fa


def _check(condition: bool, en: str, fa: str = "") -> None:
    if not condition:
        raise FinanceError(en, fa)


def _check_years(years: int) -> None:
    _check(1 <= years <= MAX_YEARS, f"Years must be between 1 and {MAX_YEARS}",
           f"تعداد سال باید بین ۱ تا {MAX_YEARS} باشد")


# 1. Revenue ---------------------------------------------------------------------------------

def revenue_schedule(units: float, price: float, volume_growth: float, price_growth: float,
                     other_income: float, years: int) -> list[tuple[int, float, float, float, float]]:
    """Rows of (year, units, unit price, sales, total revenue including other income)."""
    _check_years(years)
    _check(units >= 0 and price >= 0, "Units and price cannot be negative", "تعداد و قیمت نمی‌تواند منفی باشد")
    rows = []
    for t in range(years):
        u = units * (1 + volume_growth) ** t
        p = price * (1 + price_growth) ** t
        rows.append((t + 1, u, p, u * p, u * p + other_income))
    return rows


# 2. Costs -----------------------------------------------------------------------------------

def cost_schedule(units: float, variable_cost: float, fixed_costs: float, volume_growth: float,
                  inflation: float, years: int) -> list[tuple[int, float, float, float, float]]:
    """Rows of (year, units, variable costs, fixed costs, total costs)."""
    _check_years(years)
    _check(min(units, variable_cost, fixed_costs) >= 0, "Costs and units cannot be negative",
           "هزینه‌ها و تعداد نمی‌تواند منفی باشد")
    rows = []
    for t in range(years):
        u = units * (1 + volume_growth) ** t
        variable = u * variable_cost * (1 + inflation) ** t
        fixed = fixed_costs * (1 + inflation) ** t
        rows.append((t + 1, u, variable, fixed, variable + fixed))
    return rows


# 3. Profit and loss -------------------------------------------------------------------------

def profit_loss(revenue: float, cogs: float, opex: float, depreciation: float, interest: float,
                tax_rate: float) -> dict[str, float | None]:
    """Income statement. Tax is zero when pre-tax profit is not positive."""
    _check(0 <= tax_rate < 1, "Tax rate must be between 0 and 100 percent", "نرخ مالیات باید بین ۰ تا ۱۰۰ درصد باشد")
    gross = revenue - cogs
    ebitda = gross - opex
    ebit = ebitda - depreciation
    ebt = ebit - interest
    tax = max(0.0, ebt) * tax_rate
    net = ebt - tax

    def margin(x: float) -> float | None:
        return x / revenue if revenue else None

    return {
        "gross_profit": gross, "ebitda": ebitda, "ebit": ebit, "ebt": ebt, "tax": tax, "net": net,
        "gross_margin": margin(gross), "ebit_margin": margin(ebit), "net_margin": margin(net),
    }


# 4. Total investment ------------------------------------------------------------------------

def total_investment(land_buildings: float, equipment: float, other_fixed: float, pre_operating: float,
                     working_capital: float, contingency: float) -> dict[str, float]:
    """Contingency is a fraction applied to fixed capital plus pre-operating costs."""
    _check(min(land_buildings, equipment, other_fixed, pre_operating, working_capital, contingency) >= 0,
           "Values cannot be negative", "مقادیر نمی‌تواند منفی باشند")
    fixed_capital = land_buildings + equipment + other_fixed
    contingency_amount = (fixed_capital + pre_operating) * contingency
    total = fixed_capital + pre_operating + contingency_amount + working_capital
    return {"fixed_capital": fixed_capital, "pre_operating": pre_operating,
            "contingency": contingency_amount, "working_capital": working_capital, "total": total}


# 5. Depreciation ----------------------------------------------------------------------------

DEPRECIATION_METHODS = ("straight_line", "double_declining", "sum_of_years")


def depreciation_schedule(cost: float, salvage: float, life: int, method: str) -> list[tuple[int, float, float, float]]:
    """Rows of (year, depreciation, accumulated, book value). Double declining is forced to
    land exactly on salvage value in the final year."""
    _check(cost > 0, "Asset cost must be positive", "بهای دارایی باید مثبت باشد")
    _check(0 <= salvage < cost, "Salvage value must be below the cost", "ارزش اسقاط باید کمتر از بهای دارایی باشد")
    _check_years(life)
    _check(method in DEPRECIATION_METHODS, "Unknown method", "روش نامعتبر")
    base = cost - salvage
    rows, accumulated, book = [], 0.0, cost
    for year in range(1, life + 1):
        if method == "straight_line":
            d = base / life
        elif method == "double_declining":
            d = book - salvage if year == life else min(book * 2 / life, book - salvage)
        else:
            d = base * (life - year + 1) / (life * (life + 1) / 2)
        accumulated += d
        book = cost - accumulated
        rows.append((year, d, accumulated, book))
    return rows


# 6. Cash flow -------------------------------------------------------------------------------

def cash_flow_schedule(initial: float, revenue: float, costs: float, depreciation: float, tax_rate: float,
                       years: int, revenue_growth: float, cost_growth: float, salvage: float
                       ) -> list[tuple[int, float, float, float, float, float, float]]:
    """Rows of (year, revenue, cash costs, depreciation, tax, net cash flow, cumulative).
    Year 0 holds the initial outlay. Salvage is added to the last year, untaxed."""
    _check_years(years)
    _check(0 <= tax_rate < 1, "Tax rate must be between 0 and 100 percent", "نرخ مالیات باید بین ۰ تا ۱۰۰ درصد باشد")
    rows = [(0, 0.0, 0.0, 0.0, 0.0, -initial, -initial)]
    cumulative = -initial
    for y in range(1, years + 1):
        rev = revenue * (1 + revenue_growth) ** (y - 1)
        cost = costs * (1 + cost_growth) ** (y - 1)
        ebit = rev - cost - depreciation
        tax = max(0.0, ebit) * tax_rate
        net = ebit - tax + depreciation + (salvage if y == years else 0.0)
        cumulative += net
        rows.append((y, rev, cost, depreciation, tax, net, cumulative))
    return rows


# 7. NPV -------------------------------------------------------------------------------------

def _check_flows(flows: Sequence[float]) -> None:
    _check(2 <= len(flows) <= 101, "Enter between 2 and 101 cash flows", "بین ۲ تا ۱۰۱ جریان نقدی وارد کنید")


def npv(rate: float, flows: Sequence[float]) -> float:
    """Net present value. flows[0] occurs at time zero."""
    _check(rate > -1, "Discount rate must be above -100 percent", "نرخ تنزیل باید بیشتر از ۱۰۰- درصد باشد")
    return sum(cf / (1 + rate) ** t for t, cf in enumerate(flows))


# 8. IRR -------------------------------------------------------------------------------------

def irr(flows: Sequence[float]) -> float | None:
    """Internal rate of return, or None when no sign change exists or no root is found.
    Scans upward from -90 percent for the first sign change, then bisects."""
    _check_flows(flows)
    if not (any(c < 0 for c in flows) and any(c > 0 for c in flows)):
        return None

    def f(r: float) -> float | None:
        try:
            return sum(cf / (1 + r) ** t for t, cf in enumerate(flows))
        except (OverflowError, ZeroDivisionError):
            return None

    grid = [-0.9 + 0.005 * i for i in range(1181)]
    r = 5.0
    while r < 1e4:
        r *= 1.1
        grid.append(r)
    prev_r, prev_f = grid[0], f(grid[0])
    for r in grid[1:]:
        cur = f(r)
        if cur is None:
            continue
        if cur == 0:
            return r
        if prev_f is not None and prev_f * cur < 0:
            lo, hi = prev_r, r
            for _ in range(200):
                mid = (lo + hi) / 2
                fm = f(mid)
                if fm is None:
                    break
                if prev_f * fm <= 0:
                    hi = mid
                else:
                    lo, prev_f = mid, fm
            return (lo + hi) / 2
        prev_r, prev_f = r, cur
    return None


# 9. Payback ---------------------------------------------------------------------------------

def payback_period(flows: Sequence[float], rate: float = 0.0) -> float | None:
    """Years until cumulative (optionally discounted) cash flow turns non-negative, with linear
    interpolation inside the year. None when it never does."""
    _check_flows(flows)
    _check(rate > -1, "Discount rate must be above -100 percent", "نرخ تنزیل باید بیشتر از ۱۰۰- درصد باشد")
    cumulative = 0.0
    for t, cf in enumerate(flows):
        value = cf / (1 + rate) ** t
        previous = cumulative
        cumulative += value
        if t == 0:
            if cumulative >= 0:
                return 0.0
            continue
        if previous < 0 <= cumulative:
            return (t - 1) + (-previous) / value
    return None


# 10. Break-even -----------------------------------------------------------------------------

def break_even(fixed_costs: float, price: float, variable_cost: float, target_profit: float,
               expected_units: float) -> dict[str, float | None]:
    _check(price > variable_cost, "Price must be higher than variable cost per unit",
           "قیمت فروش باید از هزینه متغیر هر واحد بیشتر باشد")
    _check(min(fixed_costs, variable_cost, target_profit, expected_units) >= 0, "Values cannot be negative",
           "مقادیر نمی‌تواند منفی باشند")
    contribution = price - variable_cost
    units = (fixed_costs + target_profit) / contribution
    result: dict[str, float | None] = {
        "contribution": contribution, "contribution_ratio": contribution / price,
        "units": units, "revenue": units * price, "margin_of_safety": None, "margin_of_safety_ratio": None,
    }
    if expected_units > 0:
        result["margin_of_safety"] = expected_units - units
        result["margin_of_safety_ratio"] = (expected_units - units) / expected_units
    return result


# 11. Loan -----------------------------------------------------------------------------------

def loan_schedule(principal: float, annual_rate: float, years: int, per_year: int, method: str
                  ) -> tuple[list[tuple[int, float, float, float, float]], dict[str, float]]:
    """Rows of (period, payment, interest, principal paid, balance) plus a summary.
    method: "annuity" (equal payments) or "equal_principal"."""
    _check(principal > 0, "Loan amount must be positive", "مبلغ وام باید مثبت باشد")
    _check(annual_rate >= 0, "Rate cannot be negative", "نرخ بهره نمی‌تواند منفی باشد")
    _check(per_year in (1, 2, 3, 4, 6, 12, 24, 52), "Payments per year must be 1, 2, 3, 4, 6, 12, 24 or 52",
           "تعداد اقساط در سال باید ۱، ۲، ۳، ۴، ۶، ۱۲، ۲۴ یا ۵۲ باشد")
    _check(years > 0, "Years must be positive", "تعداد سال باید مثبت باشد")
    n = round(years * per_year)
    _check(1 <= n <= MAX_PERIODS, f"Total payments must be between 1 and {MAX_PERIODS}",
           f"تعداد کل اقساط باید بین ۱ تا {MAX_PERIODS} باشد")
    _check(method in ("annuity", "equal_principal"), "Unknown method", "روش نامعتبر")
    i = annual_rate / per_year
    balance = principal
    level_payment = (principal / n) if i == 0 else principal * i / (1 - (1 + i) ** -n)
    rows = []
    for k in range(1, n + 1):
        interest = balance * i
        if method == "annuity":
            payment = level_payment
            paid = payment - interest
        else:
            paid = principal / n
            payment = paid + interest
        balance = 0.0 if k == n else balance - paid
        rows.append((k, payment, interest, paid, balance))
    total_paid = sum(r[1] for r in rows)
    return rows, {"first_payment": rows[0][1], "last_payment": rows[-1][1], "periods": float(n),
                  "total_paid": total_paid, "total_interest": total_paid - principal}


# 12. Tax ------------------------------------------------------------------------------------

def progressive_tax(taxable: float, brackets: Sequence[tuple[float, float]]
                    ) -> tuple[float, list[tuple[float, float | None, float, float, float]]]:
    """brackets: (threshold, rate fraction) meaning the rate applies from the threshold upward.
    Returns total tax and rows of (from, to or None, rate, amount taxed, tax)."""
    _check(len(brackets) > 0, "Enter at least one bracket", "حداقل یک پله مالیاتی وارد کنید")
    ordered = sorted(brackets)
    rows, total = [], 0.0
    for idx, (low, rate) in enumerate(ordered):
        _check(low >= 0 and 0 <= rate < 1, "Bracket values are invalid", "مقادیر پله‌های مالیاتی نامعتبر است")
        high = ordered[idx + 1][0] if idx + 1 < len(ordered) else None
        top = taxable if high is None else min(taxable, high)
        amount = max(0.0, top - low)
        tax = amount * rate
        total += tax
        rows.append((low, high, rate, amount, tax))
    return total, rows


def tax_summary(income: float, deductions: float, allowance: float, flat_rate: float,
                brackets: Sequence[tuple[float, float]], credits: float) -> dict:
    """Flat tax when no brackets are given, progressive otherwise."""
    _check(min(income, deductions, allowance, credits) >= 0, "Values cannot be negative",
           "مقادیر نمی‌تواند منفی باشند")
    taxable = max(0.0, income - deductions - allowance)
    if brackets:
        gross_tax, rows = progressive_tax(taxable, brackets)
    else:
        _check(0 <= flat_rate < 1, "Tax rate must be between 0 and 100 percent",
               "نرخ مالیات باید بین ۰ تا ۱۰۰ درصد باشد")
        gross_tax, rows = taxable * flat_rate, []
    payable = max(0.0, gross_tax - credits)
    return {"taxable": taxable, "gross_tax": gross_tax, "payable": payable,
            "effective_rate": payable / taxable if taxable else None,
            "after_tax": income - payable, "rows": rows}


# 13. ROI ------------------------------------------------------------------------------------

def roi(cost: float, extra_costs: float, final_value: float, years: float) -> dict[str, float | None]:
    _check(cost > 0, "Investment must be positive", "مبلغ سرمایه‌گذاری باید مثبت باشد")
    _check(extra_costs >= 0 and final_value >= 0 and years >= 0, "Values cannot be negative",
           "مقادیر نمی‌تواند منفی باشند")
    invested = cost + extra_costs
    gain = final_value - invested
    annual = (final_value / invested) ** (1 / years) - 1 if years > 0 and final_value > 0 else None
    return {"invested": invested, "gain": gain, "roi": gain / invested, "annualized": annual}


# 14. Sensitivity ----------------------------------------------------------------------------

def project_npv(investment: float, revenue: float, costs: float, tax_rate: float, years: int, rate: float) -> float:
    """Simple project model: straight-line depreciation of the investment, tax on positive EBIT."""
    d = investment / years
    ebit = revenue - costs - d
    cash = ebit - max(0.0, ebit) * tax_rate + d
    return npv(rate, [-investment] + [cash] * years)


SENSITIVITY_VARIABLES = ("revenue", "costs", "investment", "rate")


def sensitivity(investment: float, revenue: float, costs: float, tax_rate: float, years: int, rate: float,
                step: float) -> tuple[list[float], dict[str, list[float]]]:
    """NPV after changing one variable at a time by -2*step, -step, 0, +step, +2*step (relative)."""
    _check_years(years)
    _check(investment > 0, "Investment must be positive", "مبلغ سرمایه‌گذاری باید مثبت باشد")
    _check(0 <= tax_rate < 1, "Tax rate must be between 0 and 100 percent", "نرخ مالیات باید بین ۰ تا ۱۰۰ درصد باشد")
    _check(0 < step <= 0.45, "Step must be between 0 and 45 percent", "گام باید بین ۰ تا ۴۵ درصد باشد")
    deltas = [-2 * step, -step, 0.0, step, 2 * step]
    table: dict[str, list[float]] = {}
    for name in SENSITIVITY_VARIABLES:
        values = []
        for dlt in deltas:
            args = {"investment": investment, "revenue": revenue, "costs": costs, "rate": rate}
            args[name] *= 1 + dlt
            values.append(project_npv(args["investment"], args["revenue"], args["costs"], tax_rate, years,
                                      args["rate"]))
        table[name] = values
    return deltas, table
