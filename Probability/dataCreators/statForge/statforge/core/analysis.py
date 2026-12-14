"""Worked answer key for each dataset. No Qt imports."""
from __future__ import annotations

import numpy as np
from scipy import optimize, stats

from .generators import CATALOG, summarize

# subgroup size: (A2, D3, D4)
SPC = {2: (1.880, 0, 3.267), 3: (1.023, 0, 2.574), 4: (0.729, 0, 2.282), 5: (0.577, 0, 2.114),
       6: (0.483, 0, 2.004), 7: (0.419, 0.076, 1.924), 8: (0.373, 0.136, 1.864),
       9: (0.337, 0.184, 1.816), 10: (0.308, 0.223, 1.777)}


def weibull_censored(t: np.ndarray, failed: np.ndarray) -> tuple[float, float]:
    r = failed.sum()
    if r < 2:
        raise ValueError("At least two failures are required.")
    top, logs = t.max(), np.log(t / t.max())
    def score(k):
        w = (t / top) ** k
        return (w * logs).sum() / w.sum() - 1 / k - logs[failed].mean()
    k = optimize.brentq(score, 0.02, 100)
    return k, top * (((t / top) ** k).sum() / r) ** (1 / k)


def _solve(kind, d, v, p) -> list[str]:
    n, mean, var = len(v), v.mean(), v.var(ddof=1)
    if kind == "Normal":
        t = stats.ttest_1samp(v, p[0])
        return [f"t-test H0 mean = {p[0]:g}: t = {t.statistic:.4f}, p = {t.pvalue:.4g}"]
    if kind == "Exponential":
        ks = stats.kstest(v, "expon", args=(0, mean))
        return [f"Rate estimate: {1 / mean:.5g}", f"KS D = {ks.statistic:.4f}, p (approximate) = {ks.pvalue:.4g}"]
    if kind == "Lognormal":
        logs = np.log(v[v > 0])
        return [f"Log mean {logs.mean():.4f}, log std {logs.std(ddof=1):.4f}"]
    if kind == "Gamma":
        return [f"Moments: shape {mean ** 2 / var:.4f}, scale {var / mean:.4f}"]
    if kind == "Weibull":
        k, _, c = stats.weibull_min.fit(v[v > 0], floc=0)
        return [f"MLE: shape {k:.4f}, scale {c:.4f}"]
    if kind == "Beta":
        c = mean * (1 - mean) / var - 1
        return [f"Moments: alpha {mean * c:.4f}, beta {(1 - mean) * c:.4f}"]
    if kind == "Geometric":
        return [f"p estimate: {1 / mean:.4f}"]
    if kind == "Binomial":
        m = int(p[0])
        pbar = mean / m
        half = 3 * np.sqrt(pbar * (1 - pbar) / m)
        return [f"p estimate {pbar:.4f}", f"p chart: LCL {max(0, pbar - half):.4f}, UCL {pbar + half:.4f}"]
    if kind == "Poisson":
        disp = (n - 1) * var / mean
        return [f"Rate estimate {mean:.4f}", f"Dispersion chi-square {disp:.2f}, df {n - 1}, "
                f"p = {stats.chi2.sf(disp, n - 1):.4g}"]
    if kind == "Quality control":
        size = max(2, int(p[2]))
        if size not in SPC:
            return ["Control limits are tabulated for subgroup sizes 2 to 10."]
        raw = d["value"][: len(d["value"]) // size * size].reshape(-1, size)
        keep = ~np.isnan(raw).any(axis=1)
        groups = raw[keep]
        means, ranges = groups.mean(axis=1), np.ptp(groups, axis=1)
        a2, d3, d4 = SPC[size]
        centre, rbar = means.mean(), ranges.mean()
        out = np.flatnonzero(keep)[(abs(means - centre) > a2 * rbar) | (ranges > d4 * rbar)
                                   | (ranges < d3 * rbar)] + 1
        return [f"X-bar: CL {centre:.4f}, LCL {centre - a2 * rbar:.4f}, UCL {centre + a2 * rbar:.4f}",
                f"R: CL {rbar:.4f}, LCL {d3 * rbar:.4f}, UCL {d4 * rbar:.4f}",
                f"Out-of-control subgroups: {out.tolist() or 'none'}"]
    if kind == "Reliability":
        ok = ~np.isnan(d["hours"]) & (d["hours"] > 0)
        k, c = weibull_censored(d["hours"][ok], d["failed"][ok] == 1)
        return [f"Censored MLE: shape {k:.4f}, scale {c:.2f}",
                f"B10 life: {c * (-np.log(0.9)) ** (1 / k):.2f} hours"]
    if kind == "Regression":
        ok = ~np.isnan(d["y"])
        fit = stats.linregress(d["x"][ok], d["y"][ok])
        return [f"y = {fit.intercept:.4f} + {fit.slope:.4f} x", f"R^2 {fit.rvalue ** 2:.4f}, slope p = {fit.pvalue:.4g}"]
    if kind in ("Multiple regression", "DOE 2x2 factorial"):
        ok = ~np.isnan(d["y"])
        cols = [d["x1"], d["x2"]] if "x1" in d else [d["A"], d["B"], d["A"] * d["B"]]
        x = np.column_stack([np.ones(len(ok)), *cols])[ok]
        y = d["y"][ok]
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        r2 = 1 - ((y - x @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        if "x1" in d:
            return [f"y = {beta[0]:.4f} + {beta[1]:.4f} x1 + {beta[2]:.4f} x2", f"R^2 {r2:.4f}"]
        return [f"Effect A {2 * beta[1]:.4f}, effect B {2 * beta[2]:.4f}, AB {2 * beta[3]:.4f}", f"R^2 {r2:.4f}"]
    if kind == "ANOVA (3 groups)":
        ok = ~np.isnan(d["value"])
        groups = [d["value"][ok & (d["group"] == g)] for g in "ABC"]
        f = stats.f_oneway(*groups)
        pv = stats.tukey_hsd(*groups).pvalue
        return [f"F = {f.statistic:.4f}, p = {f.pvalue:.4g}",
                f"Tukey p: A-B {pv[0, 1]:.4g}, A-C {pv[0, 2]:.4g}, B-C {pv[1, 2]:.4g}"]
    if kind == "Paired test":
        ok = ~np.isnan(d["after"])
        t = stats.ttest_rel(d["after"][ok], d["before"][ok])
        return [f"Mean difference {(d['after'][ok] - d['before'][ok]).mean():.4f}",
                f"t = {t.statistic:.4f}, p = {t.pvalue:.4g}"]
    if kind == "Time series":
        ok = ~np.isnan(d["value"])
        fit = stats.linregress(d["t"][ok], d["value"][ok])
        return [f"Trend {fit.slope:.4f} per step",
                f"Lag-1 autocorrelation {np.corrcoef(v[:-1], v[1:])[0, 1]:.4f}"]
    return []


def answer_key(kind: str, data: dict, params: list[float]) -> str:
    v = data[CATALOG[kind].measures[0]]
    v = v[~np.isnan(v)]
    s = summarize(v)
    lines = [f"Exercise: {CATALOG[kind].task}", ""]
    lines += [f"{name}: {value:.5g}" for name, value in s.items()]
    half = stats.t.ppf(0.975, s["n"] - 1) * s["std"] / np.sqrt(s["n"])
    lines.append(f"95% CI for mean: [{s['mean'] - half:.5g}, {s['mean'] + half:.5g}]")
    if 3 <= s["n"] <= 5000 and s["std"] > 0:
        lines.append(f"Shapiro-Wilk p: {stats.shapiro(v).pvalue:.4g}")
    try:
        with np.errstate(all="ignore"):
            lines += ["", *_solve(kind, data, v, params)]
    except (ValueError, ZeroDivisionError, RuntimeError) as error:
        lines += ["", f"Solution not available: {error}"]
    return "\n".join(lines)
