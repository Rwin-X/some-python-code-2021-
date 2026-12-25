"""OLS (with transforms) and logistic regression with inference and diagnostics."""
from dataclasses import dataclass, field

import numpy as np
from scipy import stats
from scipy.special import expit

LINEAR, POLY, LOG, EXP, POWER, LOGIT = (
    "Linear", "Polynomial", "Logarithmic", "Exponential", "Power", "Logistic")
MODELS = (LINEAR, POLY, LOG, EXP, POWER, LOGIT)
LOG_X, LOG_Y = (LOG, POWER), (EXP, POWER)


@dataclass
class Fit:
    model: str
    target: str
    predictors: list
    degree: int
    terms: list
    x: np.ndarray
    y: np.ndarray
    coef: np.ndarray
    cov: np.ndarray
    fitted: np.ndarray          # original scale
    resid: np.ndarray           # model scale (deviance residuals for logistic)
    std_resid: np.ndarray
    cooks: np.ndarray
    sigma2: float = 0.0
    dof: int = 0
    metrics: list = field(default_factory=list)
    anova: list = field(default_factory=list)
    vif: list = field(default_factory=list)
    dropped: int = 0

    @property
    def se(self):
        return np.sqrt(np.diag(self.cov))

    def inference(self):
        """Return statistic, p value and 95% interval bounds per coefficient."""
        dist = stats.norm if self.model == LOGIT else stats.t(self.dof)
        with np.errstate(divide="ignore", invalid="ignore"):
            stat = self.coef / self.se
        half = dist.ppf(0.975) * self.se
        return stat, 2 * dist.sf(np.abs(stat)), self.coef - half, self.coef + half


def design(model, x, degree):
    if model in LOG_X:
        if np.any(x <= 0):
            raise ValueError(f"{model} model requires all predictor values > 0.")
        x = np.log(x)
    if model == POLY:
        x = np.column_stack([x[:, 0] ** d for d in range(1, degree + 1)])
    return np.column_stack([np.ones(len(x)), x])


def _term_names(model, predictors, degree):
    if model == POLY:
        return ["Intercept"] + [f"{predictors[0]}^{d}" for d in range(1, degree + 1)]
    wrap = "ln({})" if model in LOG_X else "{}"
    return ["Intercept"] + [wrap.format(p) for p in predictors]


def fit(names, data, target, predictors, model=LINEAR, degree=2):
    if not predictors or target in predictors:
        raise ValueError("Select at least one predictor different from the target.")
    if model == POLY and len(predictors) != 1:
        raise ValueError("Polynomial model takes exactly one predictor.")
    cols = data[:, [names.index(n) for n in [*predictors, target]]]
    keep = ~np.isnan(cols).any(axis=1)
    x, y = cols[keep, :-1], cols[keep, -1]
    X = design(model, x, degree)
    n, p = X.shape
    if n <= p:
        raise ValueError(f"Need more than {p} complete rows, found {n}.")
    if np.ptp(y) == 0:
        raise ValueError("Target is constant.")
    norms = np.linalg.norm(X, axis=0)
    norms[norms == 0] = 1
    Xs = X / norms
    U, s, Vt = np.linalg.svd(Xs, full_matrices=False)
    if s[-1] <= s[0] * max(n, p) * np.finfo(float).eps:
        raise ValueError("Predictors are collinear or constant (rank deficient).")
    head = dict(model=model, target=target, predictors=list(predictors), degree=degree,
                terms=_term_names(model, predictors, degree), x=x, y=y,
                dropped=int((~keep).sum()))
    if model == LOGIT:
        result = _logistic(head, Xs, y, norms)
    else:
        result = _ols(head, X, y, U, s, Vt, norms)
    if p > 2:
        result.vif = list(np.diag(np.linalg.inv(np.corrcoef(X[:, 1:], rowvar=False))))
    else:
        result.vif = [1.0]
    return result


def _ols(head, X, y, U, s, Vt, norms):
    model = head["model"]
    if model in LOG_Y:
        if np.any(y <= 0):
            raise ValueError(f"{model} model requires all target values > 0.")
        z = np.log(y)
    else:
        z = y
    n, p = X.shape
    coef = Vt.T @ (U.T @ z / s) / norms
    e = z - X @ coef
    sse = float(e @ e)
    sst = float(((z - z.mean()) ** 2).sum())
    ssr, dof, dfm = sst - sse, n - p, p - 1
    sigma2 = sse / dof
    cov = sigma2 * (Vt.T / s**2) @ Vt / np.outer(norms, norms)
    h = np.clip((U**2).sum(axis=1), 0, 1 - 1e-12)
    std = e / np.sqrt(max(sigma2, 1e-300) * (1 - h))
    cooks = std**2 * h / ((1 - h) * p)
    fitted = X @ coef
    if model in LOG_Y:
        fitted = np.exp(fitted)
    r2 = 1 - sse / sst
    f = (ssr / dfm) / max(sigma2, 1e-300)
    safe = max(sse, 1e-300)
    loglik = -n / 2 * (np.log(2 * np.pi * safe / n) + 1)
    e2 = e**2
    aux = e2 - U @ (U.T @ e2)
    spread = ((e2 - e2.mean()) ** 2).sum()
    bp = max(n * (1 - aux @ aux / spread), 0) if spread > 0 else 0.0
    jb, jb_p = stats.jarque_bera(e)
    metrics = [
        ("Observations", n), ("R-squared", r2), ("Adjusted R-squared", 1 - (1 - r2) * (n - 1) / dof),
        ("Residual std. error", np.sqrt(sigma2)),
        ("RMSE (original scale)", np.sqrt(np.mean((y - fitted) ** 2))),
        ("MAE (original scale)", np.mean(np.abs(y - fitted))),
        ("F statistic", f), ("Prob (F)", stats.f.sf(f, dfm, dof)),
        ("AIC", 2 * p - 2 * loglik), ("BIC", p * np.log(n) - 2 * loglik),
        ("Durbin-Watson", np.sum(np.diff(e) ** 2) / safe),
        ("Jarque-Bera p", jb_p), ("Breusch-Pagan p", stats.chi2.sf(bp, dfm))]
    if model in LOG_Y:
        metrics.insert(3, ("R-squared (original scale)",
                           1 - ((y - fitted) ** 2).sum() / ((y - y.mean()) ** 2).sum()))
    anova = [("Regression", dfm, ssr), ("Residual", dof, sse), ("Total", n - 1, sst)]
    return Fit(**head, coef=coef, cov=cov, fitted=fitted, resid=e, std_resid=std,
               cooks=cooks, sigma2=sigma2, dof=dof, metrics=metrics, anova=anova)


def _logistic(head, Xs, y, norms):
    if set(np.unique(y)) != {0.0, 1.0}:
        raise ValueError("Logistic regression requires a 0/1 target with both classes.")
    failed = "No stable solution: the classes are (quasi-)perfectly separated."

    def loglik(b):
        eta = Xs @ b
        return float(np.sum(y * eta - np.logaddexp(0, eta)))

    b = np.zeros(Xs.shape[1])
    try:
        for _ in range(100):
            prob = expit(Xs @ b)
            H = Xs.T @ (Xs * (prob * (1 - prob))[:, None])
            step = np.linalg.solve(H, Xs.T @ (y - prob))
            t = 1.0
            while loglik(b + t * step) < loglik(b) - 1e-12 and t > 1e-8:
                t /= 2
            b = b + t * step
            if np.max(np.abs(t * step)) < 1e-8 * (1 + np.max(np.abs(b))):
                break
        else:
            raise ValueError(failed)
        prob = expit(Xs @ b)
        w = prob * (1 - prob)
        inv = np.linalg.inv(Xs.T @ (Xs * w[:, None]))
    except np.linalg.LinAlgError:
        raise ValueError(failed) from None
    ll = loglik(b)
    if ll > -1e-6:
        raise ValueError(failed)
    n, p = Xs.shape
    n1 = int(y.sum())
    ll0 = n1 * np.log(n1 / n) + (n - n1) * np.log(1 - n1 / n)
    h = np.clip(w * np.einsum("ij,jk,ik->i", Xs, inv, Xs), 0, 1 - 1e-12)
    pearson = (y - prob) / np.sqrt(np.clip(w, 1e-12, None))
    dev = np.sign(y - prob) * np.sqrt(-2 * (y * np.log(np.clip(prob, 1e-300, 1))
                                          + (1 - y) * np.log(np.clip(1 - prob, 1e-300, 1))))
    hit = prob >= 0.5
    tp, tn = int((hit & (y == 1)).sum()), int((~hit & (y == 0)).sum())
    auc = (stats.rankdata(prob)[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (n - n1))
    lr = 2 * (ll - ll0)
    metrics = [
        ("Observations", n), ("Log-likelihood", ll), ("McFadden R-squared", 1 - ll / ll0),
        ("LR chi-square", lr), ("Prob (LR)", stats.chi2.sf(lr, p - 1)),
        ("AIC", 2 * p - 2 * ll), ("BIC", p * np.log(n) - 2 * ll),
        ("Accuracy (0.5)", (tp + tn) / n), ("AUC", auc),
        ("True positives", tp), ("True negatives", tn),
        ("False positives", n - n1 - tn), ("False negatives", n1 - tp)]
    return Fit(**head, coef=b / norms, cov=inv / np.outer(norms, norms), fitted=prob,
               resid=dev, std_resid=pearson / np.sqrt(1 - h),
               cooks=pearson**2 * h / (p * (1 - h) ** 2), metrics=metrics)


def predict(r, values):
    """Return estimate, 95% mean interval and 95% prediction interval (or None)."""
    x = np.asarray(values, float).reshape(1, -1)
    if x.shape[1] != len(r.predictors) or not np.isfinite(x).all():
        raise ValueError(f"Enter {len(r.predictors)} finite value(s).")
    row = design(r.model, x, r.degree)[0]
    eta = float(row @ r.coef)
    var = max(float(row @ r.cov @ row), 0)
    if r.model == LOGIT:
        half = 1.959964 * np.sqrt(var)
        return expit(eta), (expit(eta - half), expit(eta + half)), None
    crit = stats.t.ppf(0.975, r.dof)
    back = np.exp if r.model in LOG_Y else float
    bounds = [(back(eta - crit * np.sqrt(v)), back(eta + crit * np.sqrt(v)))
              for v in (var, var + r.sigma2)]
    return back(eta), bounds[0], bounds[1]
