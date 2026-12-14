"""Dataset generation for engineering statistics. No Qt imports."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from typing import Callable

import numpy as np

STYLES = ("Clean", "Noisy", "Outliers", "Drift", "Rounded", "Missing", "Autocorrelated")


@dataclass(frozen=True)
class Spec:
    params: tuple  # (label, default) pairs
    build: Callable  # (rng, n, *params) -> dict of columns
    measures: tuple  # columns the style is applied to
    task: str
    positive: bool = False
    discrete: bool = False


def _one(fn):
    return lambda rng, n, *p: {"value": fn(rng, n, *p)}


def _groups(rng, n, mean, sd, shift):
    group = np.arange(n) % 3
    return {"group": np.array(["A", "B", "C"])[group],
            "value": rng.normal(mean + shift * group, sd)}


def _regression(rng, n, b0, b1, sd):
    x = np.sort(rng.uniform(0, 100, n))
    return {"x": x, "y": b0 + b1 * x + rng.normal(0, sd, n)}


def _spc(rng, n, mean, sd, size):
    size = max(2, int(size))
    return {"subgroup": np.arange(n) // size + 1, "value": rng.normal(mean, sd, n)}


def _paired(rng, n, mean, sd, effect):
    before = rng.normal(mean, sd, n)
    return {"before": before, "after": before + rng.normal(effect, sd / 3, n)}


def _reliability(rng, n, shape, scale, limit):
    return {"unit": np.arange(1, n + 1), "hours": scale * rng.weibull(shape, n),
            "limit": np.full(n, limit)}


def _multiple(rng, n, b0, b1, b2, sd):
    x1, x2 = rng.uniform(0, 50, n), rng.uniform(0, 20, n)
    return {"x1": np.round(x1, 3), "x2": np.round(x2, 3), "y": b0 + b1 * x1 + b2 * x2 + rng.normal(0, sd, n)}


def _factorial(rng, n, a, b, ab, sd):
    i = np.arange(n)
    fa, fb = 2 * (i % 2) - 1, 2 * (i // 2 % 2) - 1
    return {"A": fa, "B": fb, "y": 50 + (a * fa + b * fb + ab * fa * fb) / 2 + rng.normal(0, sd, n)}


def _series(rng, n, base, trend, season, sd):
    t = np.arange(1, n + 1)
    return {"t": t, "value": base + trend * t + season * np.sin(2 * np.pi * t / 12) + rng.normal(0, sd, n)}


CATALOG: dict[str, Spec] = {
    "Weibull": Spec((("Shape", 2), ("Scale", 100)), _one(lambda r, n, k, c: c * r.weibull(k, n)),
                    ("value",), "Estimate shape and scale by maximum likelihood.", True),
    "Beta": Spec((("Alpha", 2), ("Beta", 5)), _one(lambda r, n, a, b: r.beta(a, b, n)),
                 ("value",), "Estimate alpha and beta by the method of moments.", True),
    "Triangular": Spec((("Low", 2), ("Mode", 5), ("High", 12)),
                       _one(lambda r, n, a, c, b: r.triangular(a, c, b, n)),
                       ("value",), "Compare the sample mean with (a + b + c) / 3."),
    "Geometric": Spec((("Probability", 0.2),), _one(lambda r, n, p: r.geometric(p, n)),
                      ("value",), "Estimate the success probability.", True, True),
    "Student t": Spec((("Degrees of freedom", 5),), _one(lambda r, n, df: r.standard_t(df, n)),
                      ("value",), "Study heavy tails with a Q-Q plot."),
    "Multiple regression": Spec((("Intercept", 5), ("Slope x1", 1.2), ("Slope x2", -0.7), ("Error std", 4)),
                                _multiple, ("y",), "Fit y on x1 and x2 and report R squared."),
    "DOE 2x2 factorial": Spec((("Effect A", 6), ("Effect B", 3), ("Interaction", 2), ("Error std", 2)),
                              _factorial, ("y",), "Estimate main effects and the interaction."),
    "Time series": Spec((("Base", 100), ("Trend", 0.3), ("Season amplitude", 8), ("Noise std", 3)),
                        _series, ("value",), "Estimate the trend and lag-1 autocorrelation."),
    "Normal": Spec((("Mean", 50), ("Std dev", 5)), _one(lambda r, n, m, s: r.normal(m, s, n)),
                   ("value",), "Test normality and build a 95% confidence interval for the mean."),
    "Uniform": Spec((("Low", 0), ("High", 10)), _one(lambda r, n, a, b: r.uniform(a, b, n)),
                    ("value",), "Compare sample mean and variance with theory."),
    "Exponential": Spec((("Mean", 20),), _one(lambda r, n, m: r.exponential(m, n)),
                        ("value",), "Estimate the rate and run a goodness-of-fit test.", True),
    "Lognormal": Spec((("Log mean", 3), ("Log std", 0.5)), _one(lambda r, n, m, s: r.lognormal(m, s, n)),
                      ("value",), "Fit a lognormal model and compare mean with median.", True),
    "Gamma": Spec((("Shape", 2), ("Scale", 5)), _one(lambda r, n, k, t: r.gamma(k, t, n)),
                  ("value",), "Estimate parameters by the method of moments.", True),
    "Binomial": Spec((("Trials", 20), ("Probability", 0.1)), _one(lambda r, n, m, p: r.binomial(int(m), p, n)),
                     ("value",), "Estimate p and draw a p control chart.", True, True),
    "Poisson": Spec((("Rate", 4),), _one(lambda r, n, lam: r.poisson(lam, n)),
                    ("value",), "Run a chi-square fit test for the Poisson model.", True, True),
    "Quality control": Spec((("Mean", 100), ("Std dev", 2), ("Subgroup size", 5)), _spc,
                            ("value",), "Build X-bar and R charts and find out-of-control subgroups."),
    "Reliability": Spec((("Weibull shape", 1.8), ("Weibull scale", 1000), ("Test limit", 1500)), _reliability,
                        ("hours",), "Fit a Weibull model to right-censored data and estimate B10 life.", True),
    "Regression": Spec((("Intercept", 10), ("Slope", 0.8), ("Error std", 6)), _regression,
                       ("y",), "Fit a least-squares line, test the slope and check residuals."),
    "ANOVA (3 groups)": Spec((("Base mean", 40), ("Std dev", 4), ("Group shift", 2)), _groups,
                             ("value",), "Run one-way ANOVA and a post-hoc comparison."),
    "Paired test": Spec((("Mean", 70), ("Std dev", 6), ("Effect", 2)), _paired,
                        ("after",), "Run a paired t-test on before and after."),
}


def _apply_style(rng, v: np.ndarray, style: str, level: float) -> np.ndarray:
    v = v.astype(float)
    n, sd = len(v), float(np.std(v)) or 1.0
    k = max(1, round(n * level))
    if style == "Noisy":
        v = v + rng.normal(0, sd * level * 5, n)
    elif style == "Outliers":
        idx = rng.choice(n, k, replace=False)
        v[idx] += rng.choice([-1, 1], k) * sd * rng.uniform(4, 7, k)
    elif style == "Drift":
        v[n // 2:] += sd * level * 20
    elif style == "Rounded":
        v = np.round(v / (sd / 2)) * (sd / 2)
    elif style == "Autocorrelated":
        e = rng.normal(0, sd * level * 5, n)
        for i in range(1, n):
            e[i] += 0.8 * e[i - 1]
        v = v + e
    elif style == "Missing":
        v[rng.choice(n, k, replace=False)] = np.nan
    return v


def generate(kind: str, n: int, params: list[float], style: str = "Clean",
             level: float = 0.05, seed: int = 1) -> dict[str, np.ndarray]:
    if style not in STYLES:
        raise ValueError(f"Unknown style: {style}")
    if n < 2 or not 0 < level <= 0.5:
        raise ValueError("Sample size must be at least 2 and level in (0, 0.5].")
    spec, rng = CATALOG[kind], np.random.default_rng(seed)
    data = spec.build(rng, n, *params)
    for name in spec.measures:
        v = _apply_style(rng, data[name], style, level)
        if spec.positive:
            v = np.where(v < 0, 0, v)
        data[name] = np.round(v) if spec.discrete else np.round(v, 3)
    if kind == "Reliability":
        limit = data.pop("limit")
        data["failed"] = np.where(np.isnan(data["hours"]), np.nan, data["hours"] <= limit)
        data["hours"] = np.minimum(data["hours"], limit)
    return data


def summarize(values: np.ndarray) -> dict[str, float]:
    v = values[~np.isnan(values)]
    sd = float(np.std(v, ddof=1))
    q1, med, q3 = np.percentile(v, [25, 50, 75])
    skew = float(np.mean((v - v.mean()) ** 3) / np.std(v) ** 3) if sd else 0.0
    return {"n": len(v), "mean": float(v.mean()), "std": sd, "min": float(v.min()),
            "Q1": float(q1), "median": float(med), "Q3": float(q3),
            "max": float(v.max()), "skew": skew}


def cell(x) -> str:
    if isinstance(x, str):
        return x
    return "" if np.isnan(x) else f"{x:.10g}"


def write_csv(path: str, data: dict[str, np.ndarray]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(data)
        writer.writerows([cell(x) for x in row] for row in zip(*data.values()))
