"""Project input data. Pure Python, no Qt."""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any

MAX_HORIZON = 60
MAX_PRODUCTS = 20


@dataclass
class Product:
    name: str = "Product"
    unit: str = "unit"
    price: float = 0.0       # per unit, base-year prices
    capacity: float = 0.0    # units per year at 100% utilization
    var_cost: float = 0.0    # variable cost per unit, base-year prices


@dataclass
class CapexItem:
    name: str = "Item"
    amount: float = 0.0
    life: int = 0            # straight-line depreciation years; 0 = not depreciated


@dataclass
class OpexItem:
    name: str = "Item"
    amount: float = 0.0      # fixed cost per operation year, base-year prices


def _pick(cls: type, d: dict) -> dict:
    names = {f.name for f in fields(cls)}
    return {k: v for k, v in d.items() if k in names}


@dataclass
class Project:
    name: str = "New project"
    currency: str = "USD"
    base_year: int = 2027
    construction_years: int = 2
    operation_years: int = 10
    phasing: list = field(default_factory=lambda: [50.0, 50.0])  # percent per construction year
    discount_rate: float = 0.12
    equity_discount_rate: float = 0.15
    tax_rate: float = 0.20
    price_inflation: float = 0.02
    cost_inflation: float = 0.02
    contingency: float = 0.05
    nwc_pct: float = 0.15
    salvage_pct: float = 0.0
    recover_nwc: bool = True
    util_first: float = 0.6
    ramp_years: int = 3
    util_max: float = 0.9
    equity_share: float = 0.4
    loan_rate: float = 0.08
    grace_years: int = 2
    repay_years: int = 7
    products: list = field(default_factory=list)
    capex: list = field(default_factory=list)
    opex: list = field(default_factory=list)

    @property
    def horizon(self) -> int:
        return self.construction_years + self.operation_years

    def normalized_phasing(self) -> list:
        c = max(1, self.construction_years)
        vals = [max(0.0, float(v)) for v in list(self.phasing)[:c]]
        vals += [0.0] * (c - len(vals))
        total = sum(vals)
        if total <= 0.0:
            return [1.0 / c] * c
        return [v / total for v in vals]

    def validate(self) -> list:
        """Error codes (keys in i18n); empty list when the project can be computed."""
        errs = []
        if self.construction_years < 1 or self.operation_years < 1:
            errs.append("err.period")
        elif self.horizon > MAX_HORIZON:
            errs.append("err.horizon")
        if not 0.0 <= self.equity_share <= 1.0:
            errs.append("err.equity")
        return errs

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Project":
        simple = {k: v for k, v in _pick(cls, d).items() if k not in ("products", "capex", "opex")}
        p = cls(**simple)
        for name in ("base_year", "construction_years", "operation_years", "ramp_years",
                     "grace_years", "repay_years"):
            setattr(p, name, int(getattr(p, name)))
        p.recover_nwc = bool(p.recover_nwc)
        p.products = [Product(**_pick(Product, x)) for x in d.get("products", [])][:MAX_PRODUCTS]
        p.capex = [CapexItem(**_pick(CapexItem, x)) for x in d.get("capex", [])]
        for c in p.capex:
            c.life = int(c.life)
        p.opex = [OpexItem(**_pick(OpexItem, x)) for x in d.get("opex", [])]
        return p
