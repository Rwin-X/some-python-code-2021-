"""Plain text report."""
from .regression import LOG_Y, LOGIT


def report(r):
    out = [f"{r.model.upper()} REGRESSION   target: {r.target}", ""]
    if r.dropped:
        out += [f"Skipped {r.dropped} row(s) with missing or non-numeric values.", ""]
    if r.model in LOG_Y:
        out += ["Coefficients, tests and ANOVA are on the ln(target) scale.", ""]
    stat, p, low, high = r.inference()
    kind = "z" if r.model == LOGIT else "t"
    width = max(12, *(len(t) for t in r.terms))
    out.append(f"{'Term':<{width}} {'Coef':>12} {'Std err':>11} {kind:>9} {'P>|' + kind + '|':>9}"
               f" {'CI 2.5%':>12} {'CI 97.5%':>12}")
    for i, term in enumerate(r.terms):
        out.append(f"{term:<{width}} {r.coef[i]:>12.5g} {r.se[i]:>11.4g} {stat[i]:>9.3f}"
                   f" {p[i]:>9.4f} {low[i]:>12.5g} {high[i]:>12.5g}")
    out += [""] + [f"{name:<28} {value:.6g}" for name, value in r.metrics]
    if r.anova:
        out += ["", f"{'ANOVA':<12} {'df':>6} {'SS':>14} {'MS':>14}"]
        out += [f"{n:<12} {df:>6} {ss:>14.6g} {ss / df:>14.6g}" for n, df, ss in r.anova]
    out += ["", "VIF"] + [f"{t:<{width}} {v:.3f}" for t, v in zip(r.terms[1:], r.vif)]
    flagged = [str(i + 1) for i, d in enumerate(r.cooks) if d > 4 / len(r.y)]
    out += ["", "Influential rows (Cook's D > 4/n, numbered after skipping): "
            + (", ".join(flagged[:30]) or "none")]
    return "\n".join(out)
