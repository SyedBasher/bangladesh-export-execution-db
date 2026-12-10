"""Selection-corrected estimation of the persistence equation.

The persistence model is estimated on realised entrants and then scored for markets
Bangladesh has never entered. Write the two latent equations:

    y1* = x'b + u1      selection:   d = 1{y1* > 0}          (entry at y)
    y2* = x'g + u2      outcome:     observed only if d = 1  (persistence)

    (u1, u2) ~ N(0, 0, 1, 1, rho)

Estimating g on the selected sample alone is consistent only when

    E[u2 | u1 > -x'b, x] = 0,   which holds when rho = 0.

There is no reason to expect rho = 0 here: whatever unobserved capability, buyer
relationship or working capital pushes a product-market over the entry threshold is
plausibly the same thing that keeps it there, which implies rho > 0 and an upward-biased
persistence equation exactly where selection bites hardest.

Two estimators are provided. The two-step (Van de Ven and Van Praag) adds the inverse
Mills ratio to the outcome probit and tests its coefficient; it is cheap enough to run on
the full panel and its purpose here is diagnosis, not efficiency. Its reported standard
errors do not correct for the generated regressor, so the t-statistic on the Mills term
is indicative. The maximum-likelihood bivariate probit estimates b, g and rho jointly and
gives a likelihood-ratio test of rho = 0; it is the number to quote.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd
from scipy import optimize
from scipy.stats import norm, chi2

# Gauss-Legendre nodes for the bivariate normal CDF. Thirty-two nodes give roughly
# 1e-10 accuracy over the range that matters here and keep the likelihood vectorised.
_GL_NODES, _GL_WEIGHTS = np.polynomial.legendre.leggauss(32)


def bivariate_normal_cdf(a, b, rho: float):
    """P(X <= a, Y <= b) for standard bivariate normal with correlation rho.

    Evaluated as the one-dimensional integral

        Phi2(a, b, rho) = int_{-inf}^{a} phi(x) Phi( (b - rho x) / sqrt(1 - rho^2) ) dx

    with the infinite tail mapped onto a finite interval, which keeps the whole thing a
    vectorised numpy expression rather than a per-observation quadrature call.
    """
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    rho = float(np.clip(rho, -0.999, 0.999))
    s = np.sqrt(1.0 - rho * rho)

    lo = np.maximum(-8.0, np.minimum(a, -8.0))
    hi = a
    width = (hi - lo) / 2.0
    mid = (hi + lo) / 2.0
    x = mid[..., None] + width[..., None] * _GL_NODES
    integrand = norm.pdf(x) * norm.cdf((b[..., None] - rho * x) / s)
    out = (integrand * _GL_WEIGHTS).sum(axis=-1) * width
    # Below the truncation point the joint probability is bounded by Phi(a), which is
    # already negligible; clipping keeps the log-likelihood finite.
    return np.clip(out, 1e-300, 1.0)


def _bvn_density(a, c, rho, s):
    """phi2(a, c, rho): the bivariate normal density, and dPhi2/drho."""
    q = (a * a - 2.0 * rho * a * c + c * c) / (2.0 * s * s)
    return np.exp(-q) / (2.0 * np.pi * s)


def heckman_probit_nll(theta: np.ndarray, xs: np.ndarray, d: np.ndarray,
                       y: np.ndarray, observed: np.ndarray,
                       xo: np.ndarray | None = None,
                       weights: np.ndarray | None = None) -> tuple[float, np.ndarray]:
    """Negative log-likelihood and analytic gradient for the bivariate probit with selection.

    ``xs`` is the selection design and ``xo`` the outcome design; when ``xo`` is None the
    two equations share regressors, which identifies rho off functional form alone -- see
    ``estimate_selection`` for why that matters.

    ``theta`` is [b, g, atanh(rho)]. The gradient uses the standard derivatives

        dPhi2(a,c,r)/da = phi(a) Phi((c - r a)/s)
        dPhi2(a,c,r)/dc = phi(c) Phi((a - r c)/s)
        dPhi2(a,c,r)/dr = phi2(a, c, r),          s = sqrt(1 - r^2)

    with the y = 0 branch obtained by the (a, -c, -r) substitution, and a final chain-rule
    factor of (1 - rho^2) for the atanh parametrisation.

    ``weights`` multiplies each observation's log-likelihood contribution. It is used to
    undo choice-based sampling: when non-entrants are subsampled, each retained one stands
    for ``N_nonentrants / n_sampled`` of them, and without that weight the selection
    equation is fitted to an entry rate that is not the population's.
    """
    xo = xs if xo is None else xo
    w = np.ones(xs.shape[0]) if weights is None else np.asarray(weights, dtype=float)
    ks, ko = xs.shape[1], xo.shape[1]
    b, g = theta[:ks], theta[ks:ks + ko]
    rho = float(np.tanh(theta[-1]))
    s = np.sqrt(1.0 - rho * rho)
    a = xs @ b
    c = xo @ g

    yo = y[observed] == 1
    idx = np.where(observed)[0]
    pos, neg = idx[yo], idx[~yo]
    nsel = np.where(~observed)[0]

    gb = np.zeros(ks)
    gg = np.zeros(ko)
    grho = 0.0
    total = 0.0

    if nsel.size:
        an = a[nsel]
        wn = w[nsel]
        p0 = np.clip(norm.cdf(-an), 1e-300, None)
        total += float(np.sum(wn * np.log(p0)))
        gb += xs[nsel].T @ (-wn * norm.pdf(an) / p0)

    for rows, sign in ((pos, 1.0), (neg, -1.0)):
        if rows.size == 0:
            continue
        ar, cr = a[rows], sign * c[rows]
        rr = sign * rho
        wr = w[rows]
        p = bivariate_normal_cdf(ar, cr, rr)
        total += float(np.sum(wr * np.log(p)))
        d_da = norm.pdf(ar) * norm.cdf((cr - rr * ar) / s)
        d_dc = norm.pdf(cr) * norm.cdf((ar - rr * cr) / s)
        d_dr = _bvn_density(ar, cr, rr, s)
        gb += xs[rows].T @ (wr * d_da / p)
        gg += xo[rows].T @ (wr * sign * d_dc / p)
        grho += float(np.sum(wr * sign * d_dr / p))

    grho *= (1.0 - rho * rho)
    return -total, -np.concatenate([gb, gg, [grho]])


def _design(frame: pd.DataFrame, features: list[str]) -> np.ndarray:
    x = frame[features].astype(float).to_numpy()
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    return np.column_stack([np.ones(len(x)), x])


def _standardise(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Centre and scale the non-constant columns; probit converges poorly without it."""
    mu = x.mean(axis=0)
    sd = x.std(axis=0)
    mu[0], sd[0] = 0.0, 1.0
    sd = np.where(sd > 0, sd, 1.0)
    return (x - mu) / sd, mu, sd


def _probit_fit(x: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> np.ndarray:
    """Probit by direct maximisation of the (optionally weighted) log-likelihood."""
    w = np.ones(len(y)) if w is None else np.asarray(w, dtype=float)

    def nll(beta):
        xb = x @ beta
        p = np.clip(norm.cdf(xb), 1e-12, 1 - 1e-12)
        return -np.sum(w * (y * np.log(p) + (1 - y) * np.log(1 - p)))

    def grad(beta):
        xb = x @ beta
        p = np.clip(norm.cdf(xb), 1e-12, 1 - 1e-12)
        lam = w * norm.pdf(xb) * (y - p) / (p * (1 - p))
        return -x.T @ lam

    start = np.zeros(x.shape[1])
    res = optimize.minimize(nll, start, jac=grad, method="BFGS",
                            options={"maxiter": 400, "gtol": 1e-6})
    return res.x


def _probit_se(x: np.ndarray, y: np.ndarray, beta: np.ndarray) -> np.ndarray:
    xb = x @ beta
    p = np.clip(norm.cdf(xb), 1e-12, 1 - 1e-12)
    w = (norm.pdf(xb) ** 2) / (p * (1 - p))
    info = (x * w[:, None]).T @ x
    try:
        cov = np.linalg.inv(info)
        return np.sqrt(np.clip(np.diag(cov), 0, None))
    except np.linalg.LinAlgError:
        return np.full(len(beta), np.nan)


@dataclass
class SelectionReport:
    n_selection: int
    n_selected: int
    selection_rate: float
    select_features: list
    outcome_features: list
    exclusion_restriction: list
    mills_coefficient: float | None
    mills_std_error: float | None
    mills_z: float | None
    mills_p_value: float | None
    # Headline: the maximum-likelihood fit on the full selection frame.
    estimation_frame: str
    rho: float | None
    lr_stat_rho_zero: float | None
    lr_p_value_rho_zero: float | None
    headline_inference: str
    # The curvature-based Wald standard error is kept for transparency only. It holds every
    # other parameter fixed, and with rho identified off functional form near the boundary
    # it is not a credible measure of uncertainty.
    rho_wald_se_not_for_inference: float | None
    ml_converged: bool
    ml_sample_rows: int | None
    identification_strength: str
    identification: str
    interpretation: str
    # The same model on a subsample of non-entrants, with and without inverse-probability
    # weights, so the effect of choice-based sampling on rho is visible.
    alternative_estimates: dict


def two_step(panel: pd.DataFrame, select_features: list[str],
             outcome_features: list[str] | None = None,
             select_col: str = "entered_at_y", outcome_col: str = "persisted"):
    """Van de Ven and Van Praag two-step. Returns (outcome coefficients, report fields).

    The standard errors below do not correct for the fact that the Mills ratio is a
    generated regressor, so the z-statistic is a signal that selection is present, not a
    number to report as inference. The ML estimator is the one to quote.
    """
    outcome_features = list(outcome_features or select_features)
    frame = panel.dropna(subset=[select_col]).copy()
    xs, _, _ = _standardise(_design(frame, select_features))
    xo, _, _ = _standardise(_design(frame, outcome_features))
    d = frame[select_col].astype(int).to_numpy()

    beta = _probit_fit(xs, d)
    xb = xs @ beta
    mills = norm.pdf(xb) / np.clip(norm.cdf(xb), 1e-12, None)

    sel = frame[select_col].eq(1).to_numpy() & frame[outcome_col].notna().to_numpy()
    x2 = np.column_stack([xo[sel], mills[sel]])
    y2 = frame.loc[sel, outcome_col].astype(int).to_numpy()
    if len(np.unique(y2)) < 2 or sel.sum() < xo.shape[1] + 5:
        return None, {"mills_coefficient": None, "mills_std_error": None,
                      "mills_z": None, "mills_p_value": None}

    gamma = _probit_fit(x2, y2)
    se = _probit_se(x2, y2, gamma)
    coef, coef_se = float(gamma[-1]), float(se[-1])
    z = coef / coef_se if coef_se and np.isfinite(coef_se) and coef_se > 0 else None
    return gamma, {
        "mills_coefficient": coef,
        "mills_std_error": coef_se,
        "mills_z": z,
        "mills_p_value": float(2 * (1 - norm.cdf(abs(z)))) if z is not None else None,
    }


def bivariate_probit(panel: pd.DataFrame, select_features: list[str],
                     outcome_features: list[str] | None = None,
                     select_col: str = "entered_at_y", outcome_col: str = "persisted",
                     max_rows: int | None = None, seed: int = 42,
                     weighted: bool = True):
    """Joint ML estimation of the selection and outcome equations with correlation rho.

    Log-likelihood, with a = x'b (selection index) and c = z'g (outcome index):

        d = 0            : log Phi(-a)
        d = 1, y = 1     : log Phi2( a,  c,  rho)
        d = 1, y = 0     : log Phi2( a, -c, -rho)

    ``max_rows=None`` fits the full frame, which is the default and the headline. When
    ``max_rows`` is set and the frame is larger, every entrant is kept and non-entrants are
    sampled at random. That is choice-based sampling: unweighted, it fits the selection
    equation to an inflated entry rate and can by itself distort rho. With ``weighted``
    each sampled non-entrant carries weight ``N_nonentrants / n_sampled``, which restores
    the population likelihood in expectation. A likelihood-ratio statistic computed from a
    weighted likelihood is not chi-squared distributed, so it is reported as descriptive.
    """
    outcome_features = list(outcome_features or select_features)
    frame = panel.dropna(subset=[select_col]).copy()
    n_rest_full = int(frame[select_col].ne(1).sum())
    design = "full_frame"
    if max_rows is not None and len(frame) > max_rows:
        sel_rows = frame[frame[select_col].eq(1)]
        rest = frame[frame[select_col].ne(1)]
        room = max(0, max_rows - len(sel_rows))
        if room and len(rest) > room:
            rest = rest.sample(room, random_state=seed)
        frame = pd.concat([sel_rows, rest], ignore_index=True)
        design = "weighted_subsample" if weighted else "unweighted_subsample"

    xs, _, _ = _standardise(_design(frame, select_features))
    xo, _, _ = _standardise(_design(frame, outcome_features))
    d = frame[select_col].astype(int).to_numpy()
    y = frame[outcome_col].to_numpy(dtype=float)
    observed = d == 1
    n_rest_used = int((~observed).sum())
    nonentrant_weight = 1.0
    if design == "weighted_subsample" and n_rest_used:
        nonentrant_weight = n_rest_full / n_rest_used
    w = np.where(observed, 1.0, nonentrant_weight)
    base = {"design": design, "ml_sample_rows": int(len(frame)),
            "nonentrants_in_frame": n_rest_full, "nonentrants_used": n_rest_used,
            "nonentrant_weight": float(nonentrant_weight)}
    if observed.sum() < xo.shape[1] + 5 or len(np.unique(y[observed])) < 2:
        return None, {**base, "rho": None, "rho_wald_se": None, "lr_stat_rho_zero": None,
                      "lr_p_value_rho_zero": None, "lr_is_chi2": False, "ml_converged": False}

    ks, ko = xs.shape[1], xo.shape[1]
    # With rho = 0 the likelihood separates into the two probits, so these are also the
    # restricted maximum-likelihood estimates for the LR test.
    beta0 = _probit_fit(xs, d, w)
    gamma0 = _probit_fit(xo[observed], y[observed].astype(int), w[observed])

    def obj(theta):
        return heckman_probit_nll(theta, xs, d, y, observed, xo, w)

    theta0 = np.concatenate([beta0, gamma0, [0.0]])
    res = optimize.minimize(obj, theta0, jac=True, method="L-BFGS-B",
                            options={"maxiter": 5000, "maxfun": 20000,
                                     "ftol": 1e-14, "gtol": 1e-8})
    rho = float(np.tanh(res.x[-1]))
    lr = max(float(2 * (-res.fun - -obj(theta0)[0])), 0.0)

    rho_se = None
    try:
        h = 1e-3
        f0 = obj(res.x)[0]
        up, dn = res.x.copy(), res.x.copy()
        up[-1], dn[-1] = res.x[-1] + h, res.x[-1] - h
        curvature = (obj(up)[0] - 2 * f0 + obj(dn)[0]) / (h * h)
        if curvature > 0:
            rho_se = float((1.0 / np.sqrt(curvature)) * (1 - rho ** 2))
    except Exception:
        rho_se = None

    return (res.x[:ks], res.x[ks:ks + ko]), {
        **base,
        "rho": rho,
        "rho_wald_se": rho_se,
        "lr_stat_rho_zero": lr,
        "lr_p_value_rho_zero": float(1 - chi2.cdf(lr, df=1)),
        "lr_is_chi2": design != "weighted_subsample",
        "ml_converged": bool(res.success),
    }


def estimate_selection(panel: pd.DataFrame, select_features: list[str],
                       outcome_features: list[str] | None = None,
                       select_col: str = "entered_at_y", outcome_col: str = "persisted",
                       max_ml_rows: int | None = 200_000) -> SelectionReport:
    """Run both estimators and return a report suitable for the validation JSON.

    The headline is the maximum-likelihood bivariate probit on the full selection frame,
    and its inference is the likelihood-ratio test of rho = 0. The same model is also fitted
    on a subsample of ``max_ml_rows`` with inverse-probability weights, and without them,
    so the sensitivity of rho to the sampling design is on the record.

    On identification. When the two equations carry the same regressors, rho is identified
    only through the normality assumption and the nonlinearity of the normal CDF. On
    simulated panels with a true rho of zero and no exclusion restriction this estimator
    returns about 0.10. Without an exclusion restriction the report therefore labels rho as
    weakly identified, and its magnitude should not be read as a point estimate.
    """
    outcome_features = list(outcome_features or select_features)
    exclusion = [f for f in select_features if f not in outcome_features]
    frame = panel.dropna(subset=[select_col])
    n_sel = int(frame[select_col].sum())

    _, ts = two_step(panel, select_features, outcome_features, select_col, outcome_col)
    _, ml = bivariate_probit(panel, select_features, outcome_features,
                             select_col, outcome_col, max_rows=None)
    alternatives = {}
    if max_ml_rows is not None and len(frame) > max_ml_rows:
        for weighted in (True, False):
            _, alt = bivariate_probit(panel, select_features, outcome_features,
                                      select_col, outcome_col, max_rows=max_ml_rows,
                                      weighted=weighted)
            alternatives[alt["design"]] = alt
    if "unweighted_subsample" in alternatives:
        alternatives["unweighted_subsample"]["note"] = (
            "Superseded design used up to the first build: non-entrants subsampled without "
            "weights (choice-based sampling). Shown only to make its effect visible.")
    if "weighted_subsample" in alternatives:
        alternatives["weighted_subsample"]["note"] = (
            "Non-entrants subsampled and weighted by the inverse sampling rate. The LR "
            "statistic from a weighted likelihood is not chi-squared; its p-value is descriptive.")

    rho = ml.get("rho")
    lr = ml.get("lr_stat_rho_zero")
    p = ml.get("lr_p_value_rho_zero")
    if exclusion:
        strength = "identified by exclusion restriction"
        ident = (f"Exclusion restriction in place: {exclusion} enter the entry equation "
                 "and are excluded from the persistence equation. The estimate is only as "
                 "good as that restriction: if these variables also affect persistence "
                 "directly, rho is biased.")
    else:
        strength = "weak: no exclusion restriction, identified by functional form alone"
        ident = ("No exclusion restriction: both equations use the same regressors, so rho "
                 "is identified off the normality assumption alone and is weakly identified. "
                 "In simulation it is biased upward by roughly 0.1 when the true rho is zero.")
    headline = ("Likelihood-ratio test of rho = 0 on the full selection frame. It treats rows "
                "as independent; the same hs6 x destination pair recurs across cohorts, so the "
                "p-value is likely to overstate significance.")

    if rho is None:
        note = ("Selection model did not estimate; treat the persistence equation as "
                "uncorrected and do not extrapolate it to markets that never entered.")
    else:
        verdict = ("rejects rho = 0 at the 5% level" if p is not None and p < 0.05
                   else "does not reject rho = 0 at the 5% level")
        note = f"rho = {rho:.3f}; the likelihood-ratio test {verdict} (LR = {lr:.2f}, p = {p:.4f}). "
        if not exclusion:
            note += ("Because rho is weakly identified, its size is not informative. Read the "
                     "test as evidence on whether selection may matter, not as a measure of how "
                     "much, and do not use the selection-corrected coefficients for ranking "
                     "until an exclusion restriction has been chosen.")
        elif p is not None and p < 0.05:
            direction = "upward" if rho > 0 else "downward"
            note += (f"Persistence estimated on realised entrants alone is biased {direction}, "
                     "and the durable-entry score inherits that bias most where selection is "
                     "strongest.")
        else:
            note += ("Estimating persistence on realised entrants alone is defensible for "
                     "this panel.")

    return SelectionReport(
        n_selection=int(len(frame)),
        n_selected=n_sel,
        selection_rate=float(n_sel / len(frame)) if len(frame) else float("nan"),
        select_features=list(select_features),
        outcome_features=list(outcome_features),
        exclusion_restriction=exclusion,
        mills_coefficient=ts.get("mills_coefficient"),
        mills_std_error=ts.get("mills_std_error"),
        mills_z=ts.get("mills_z"),
        mills_p_value=ts.get("mills_p_value"),
        estimation_frame=ml.get("design", "full_frame"),
        rho=rho,
        lr_stat_rho_zero=lr,
        lr_p_value_rho_zero=p,
        headline_inference=headline,
        rho_wald_se_not_for_inference=ml.get("rho_wald_se"),
        ml_converged=bool(ml.get("ml_converged", False)),
        ml_sample_rows=ml.get("ml_sample_rows"),
        identification_strength=strength,
        identification=ident,
        interpretation=note,
        alternative_estimates=alternatives,
    )


def report_dict(report: SelectionReport) -> dict:
    return asdict(report)
