"""Selection-corrected estimation of the persistence equation.

The persistence model is estimated on realised entrants and then scored for markets
Bangladesh has never entered. Write the two latent equations:

    y1* = x'b + u1      selection:   d = 1{y1* > 0}          (entry at y)
    y2* = x'g + u2      outcome:     observed only if d = 1  (persistence)

    (u1, u2) ~ N(0, 0, 1, 1, rho)

Estimating g on the selected sample alone is consistent only when

    E[u2 | u1 > -x'b, x] = 0,   which holds when rho = 0.

rho = 0 cannot be assumed, and its sign is not obvious in advance: unobserved capability
or buyer relationships that carry a product-market over the entry threshold may also keep
it there (rho > 0), while entries that ride on a one-off order may not last (rho < 0).

Two estimators are provided. The two-step (Van de Ven and Van Praag) adds the inverse
Mills ratio to the outcome probit; its reported standard errors do not correct for the
generated regressor, so the t-statistic on the Mills term is indicative. The
maximum-likelihood bivariate probit estimates b, g and rho jointly. Inference on rho is a
Wald test from a sandwich variance clustered by hs6 x destination pair, built from the
analytic scores, because the same pair recurs across cohorts.

rho is identified only through an exclusion restriction, and the estimate is conditional
on it. ``offset_sensitivity`` shows how large a direct effect of the excluded variables on
persistence would have to be to bring rho to zero.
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


def _loglik_terms(theta: np.ndarray, xs: np.ndarray, d: np.ndarray,
                  y: np.ndarray, observed: np.ndarray,
                  xo: np.ndarray | None = None,
                  weights: np.ndarray | None = None,
                  offset: np.ndarray | None = None):
    """Per-observation log-likelihood and its derivatives with respect to the two indices.

    Returns ``(ll, da, dc, dr)``, each of length n and already multiplied by the weight:
    the log-likelihood contribution, its derivative with respect to the selection index
    ``a = xs'b``, with respect to the outcome index ``c = xo'g + offset``, and with respect
    to ``atanh(rho)``. The gradient and the per-observation scores are both built from
    these, so the sandwich variance uses exactly the derivatives the optimiser used.
    """
    xo = xs if xo is None else xo
    n = xs.shape[0]
    w = np.ones(n) if weights is None else np.asarray(weights, dtype=float)
    ks, ko = xs.shape[1], xo.shape[1]
    b, g = theta[:ks], theta[ks:ks + ko]
    rho = float(np.tanh(theta[-1]))
    s = np.sqrt(1.0 - rho * rho)
    a = xs @ b
    c = xo @ g
    if offset is not None:
        c = c + np.asarray(offset, dtype=float)

    yo = y[observed] == 1
    idx = np.where(observed)[0]
    pos, neg = idx[yo], idx[~yo]
    nsel = np.where(~observed)[0]

    ll = np.zeros(n)
    da = np.zeros(n)
    dc = np.zeros(n)
    dr = np.zeros(n)

    if nsel.size:
        an = a[nsel]
        wn = w[nsel]
        p0 = np.clip(norm.cdf(-an), 1e-300, None)
        ll[nsel] = wn * np.log(p0)
        da[nsel] = -wn * norm.pdf(an) / p0

    for rows, sign in ((pos, 1.0), (neg, -1.0)):
        if rows.size == 0:
            continue
        ar, cr = a[rows], sign * c[rows]
        rr = sign * rho
        wr = w[rows]
        p = bivariate_normal_cdf(ar, cr, rr)
        ll[rows] = wr * np.log(p)
        d_da = norm.pdf(ar) * norm.cdf((cr - rr * ar) / s)
        d_dc = norm.pdf(cr) * norm.cdf((ar - rr * cr) / s)
        d_dr = _bvn_density(ar, cr, rr, s)
        da[rows] = wr * d_da / p
        dc[rows] = wr * sign * d_dc / p
        dr[rows] = wr * sign * d_dr / p * (1.0 - rho * rho)
    return ll, da, dc, dr


def heckman_probit_nll(theta: np.ndarray, xs: np.ndarray, d: np.ndarray,
                       y: np.ndarray, observed: np.ndarray,
                       xo: np.ndarray | None = None,
                       weights: np.ndarray | None = None,
                       offset: np.ndarray | None = None) -> tuple[float, np.ndarray]:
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

    ``offset`` is added to the outcome index with its coefficient fixed at one. It is how
    the sensitivity analysis imposes an assumed direct effect of the excluded variables on
    persistence without estimating it.
    """
    xo = xs if xo is None else xo
    ll, da, dc, dr = _loglik_terms(theta, xs, d, y, observed, xo, weights, offset)
    grad = np.concatenate([xs.T @ da, xo.T @ dc, [dr.sum()]])
    return -float(ll.sum()), -grad


def heckman_probit_scores(theta: np.ndarray, xs: np.ndarray, d: np.ndarray,
                          y: np.ndarray, observed: np.ndarray,
                          xo: np.ndarray | None = None,
                          weights: np.ndarray | None = None,
                          offset: np.ndarray | None = None) -> np.ndarray:
    """Analytic score of each observation's log-likelihood, one row per observation."""
    xo = xs if xo is None else xo
    _, da, dc, dr = _loglik_terms(theta, xs, d, y, observed, xo, weights, offset)
    return np.column_stack([xs * da[:, None], xo * dc[:, None], dr])


CLUSTER_KEYS = ["hs6", "destination_code"]


def _cluster_codes(frame: pd.DataFrame, cluster_cols: list[str] | None) -> tuple[np.ndarray, str]:
    """Integer cluster id per row. Without the pair keys every row is its own cluster."""
    cols = [c for c in (cluster_cols or []) if c in frame.columns]
    if cluster_cols and len(cols) == len(cluster_cols):
        key = frame[cols].astype(str).agg("|".join, axis=1).to_numpy()
        codes, _ = pd.factorize(key, sort=False)
        return codes, "clustered by " + " x ".join(cols)
    return np.arange(len(frame)), "heteroskedasticity-robust, rows as clusters (no pair keys in the frame)"


def clustered_covariance(theta: np.ndarray, xs, d, y, observed, xo, weights, offset,
                         clusters: np.ndarray) -> np.ndarray | None:
    """Sandwich variance of theta, clustered: V = H^-1 (sum_g s_g s_g') H^-1.

    ``s_g`` is the sum of the analytic scores over the rows of cluster g, so repeated
    observations of one hs6 x destination pair count as one draw rather than several
    independent ones. ``H`` is the Hessian of the log-likelihood, obtained by central
    differences of the analytic gradient. The usual G/(G-1) small-sample factor is applied.
    """
    k = len(theta)
    scores = heckman_probit_scores(theta, xs, d, y, observed, xo, weights, offset)
    n_g = int(clusters.max()) + 1
    sums = np.column_stack([np.bincount(clusters, weights=scores[:, j], minlength=n_g)
                            for j in range(k)])
    meat = sums.T @ sums
    if n_g > 1:
        meat *= n_g / (n_g - 1.0)
    hess = np.zeros((k, k))
    for j in range(k):
        h = 1e-5 * max(1.0, abs(theta[j]))
        up, dn = theta.copy(), theta.copy()
        up[j] += h
        dn[j] -= h
        g_up = heckman_probit_nll(up, xs, d, y, observed, xo, weights, offset)[1]
        g_dn = heckman_probit_nll(dn, xs, d, y, observed, xo, weights, offset)[1]
        hess[:, j] = (g_up - g_dn) / (2.0 * h)
    hess = (hess + hess.T) / 2.0
    try:
        inv = np.linalg.inv(hess)
    except np.linalg.LinAlgError:
        return None
    cov = inv @ meat @ inv
    if not np.all(np.isfinite(cov)) or np.any(np.diag(cov) < 0):
        return None
    return cov


def _rho_inference(theta: np.ndarray, cov: np.ndarray | None) -> dict:
    """Wald inference on rho from the clustered variance, on the atanh scale."""
    empty = {"rho_se_clustered": None, "rho_ci_low": None, "rho_ci_high": None,
             "wald_z_rho_zero": None, "wald_p_value_rho_zero": None}
    if cov is None:
        return empty
    se_t = float(np.sqrt(cov[-1, -1]))
    if not np.isfinite(se_t) or se_t <= 0:
        return empty
    t = float(theta[-1])
    rho = float(np.tanh(t))
    z = t / se_t
    return {
        "rho_se_clustered": float(se_t * (1.0 - rho * rho)),
        # The interval is formed on the atanh scale and transformed, so it stays in (-1, 1).
        "rho_ci_low": float(np.tanh(t - 1.959963984540054 * se_t)),
        "rho_ci_high": float(np.tanh(t + 1.959963984540054 * se_t)),
        "wald_z_rho_zero": float(z),
        "wald_p_value_rho_zero": float(2.0 * norm.sf(abs(z))),
    }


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
    # Headline: the maximum-likelihood fit on the full selection frame, with inference from
    # a sandwich variance clustered by hs6 x destination pair.
    estimation_frame: str
    rho: float | None
    rho_se_clustered: float | None
    rho_ci_low: float | None
    rho_ci_high: float | None
    wald_z_rho_zero: float | None
    wald_p_value_rho_zero: float | None
    inference_method: str
    n_clusters: int | None
    headline_inference: str
    # Descriptive only. The likelihood-ratio statistic treats repeated observations of a
    # pair as independent, so no p-value is reported for it.
    lr_stat_rho_zero: float | None
    # The curvature-based Wald standard error is kept for transparency only. It holds every
    # other parameter fixed and ignores clustering.
    rho_wald_se_not_for_inference: float | None
    ml_converged: bool
    ml_sample_rows: int | None
    identification_strength: str
    identification: str
    interpretation: str
    # Standardised entry-equation coefficients on the excluded variables, with clustered
    # standard errors: the scale against which a direct effect on persistence is judged.
    exclusion_entry_coefficients: dict
    # rho re-estimated with an assumed direct effect of the excluded variables on
    # persistence; None when not requested or when there is no exclusion.
    offset_sensitivity: dict | None
    # Which persistence model the durable-entry score is built from.
    durable_entry_score_basis: str
    # The same model on a subsample of non-entrants, with and without inverse-probability
    # weights, so the effect of choice-based sampling on rho is visible.
    alternative_estimates: dict


DURABLE_ENTRY_SCORE_BASIS = (
    "uncorrected: the durable-entry score multiplies the entry probability by a persistence "
    "probability estimated on realised entrants alone, with no selection correction "
    "(owner's decision for this release, 2026-12-11)")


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


def _prepare(panel: pd.DataFrame, select_features, outcome_features, select_col, outcome_col,
             max_rows, seed, weighted, cluster_cols):
    """Frame, designs, weights and cluster ids for one estimation design."""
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
    clusters, method = _cluster_codes(frame, cluster_cols)
    base = {"design": design, "ml_sample_rows": int(len(frame)),
            "nonentrants_in_frame": n_rest_full, "nonentrants_used": n_rest_used,
            "nonentrant_weight": float(nonentrant_weight),
            "inference_method": "sandwich variance from analytic scores, " + method,
            "n_clusters": int(clusters.max()) + 1 if len(clusters) else 0}
    return {"xs": xs, "xo": xo, "d": d, "y": y, "observed": observed, "w": w,
            "clusters": clusters, "base": base}


def _ml_fit(data: dict, theta0: np.ndarray, offset: np.ndarray | None = None):
    def obj(theta):
        return heckman_probit_nll(theta, data["xs"], data["d"], data["y"], data["observed"],
                                  data["xo"], data["w"], offset)
    res = optimize.minimize(obj, theta0, jac=True, method="L-BFGS-B",
                            options={"maxiter": 5000, "maxfun": 20000,
                                     "ftol": 1e-14, "gtol": 1e-8})
    return res, obj


def bivariate_probit(panel: pd.DataFrame, select_features: list[str],
                     outcome_features: list[str] | None = None,
                     select_col: str = "entered_at_y", outcome_col: str = "persisted",
                     max_rows: int | None = None, seed: int = 42,
                     weighted: bool = True,
                     cluster_cols: list[str] | None = CLUSTER_KEYS,
                     return_fit: bool = False):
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
    the population likelihood in expectation.

    Inference on rho is a Wald test from a sandwich variance clustered on ``cluster_cols``
    (hs6 x destination by default), built from the analytic scores. The same pair recurs
    across cohorts, so a variance that treats rows as independent overstates precision.
    The likelihood-ratio statistic is still returned, as a description of fit only.
    """
    outcome_features = list(outcome_features or select_features)
    data = _prepare(panel, select_features, outcome_features, select_col, outcome_col,
                    max_rows, seed, weighted, cluster_cols)
    xs, xo, d, y, observed, w = (data[k] for k in ("xs", "xo", "d", "y", "observed", "w"))
    base = data["base"]
    if observed.sum() < xo.shape[1] + 5 or len(np.unique(y[observed])) < 2:
        out = {**base, "rho": None, "rho_wald_se": None, "lr_stat_rho_zero": None,
               "ml_converged": False, **_rho_inference(np.zeros(1), None)}
        return (None, out, None) if return_fit else (None, out)

    ks, ko = xs.shape[1], xo.shape[1]
    # With rho = 0 the likelihood separates into the two probits, so these are also the
    # restricted maximum-likelihood estimates for the likelihood-ratio statistic.
    beta0 = _probit_fit(xs, d, w)
    gamma0 = _probit_fit(xo[observed], y[observed].astype(int), w[observed])
    theta0 = np.concatenate([beta0, gamma0, [0.0]])
    res, obj = _ml_fit(data, theta0)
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

    cov = clustered_covariance(res.x, xs, d, y, observed, xo, w, None, data["clusters"])
    out = {
        **base,
        "rho": rho,
        **_rho_inference(res.x, cov),
        "rho_wald_se": rho_se,
        "lr_stat_rho_zero": lr,
        "log_likelihood": float(-res.fun),
        "ml_converged": bool(res.success),
    }
    coefs = (res.x[:ks], res.x[ks:ks + ko])
    if return_fit:
        return coefs, out, {"data": data, "theta": res.x, "cov": cov}
    return coefs, out


# Assumed direct effects of the gravity index on persistence, as multiples of its
# coefficient in the entry equation.
OFFSET_GRID_MULTIPLES = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0)


def offset_sensitivity(fit: dict, select_features: list[str], exclusion: list[str],
                       multiples=OFFSET_GRID_MULTIPLES, refine: bool = True) -> dict:
    """How large a direct effect of the excluded variables on persistence removes rho?

    The exclusion restriction says the excluded variables act on entry only. This relaxes
    it without trying to estimate what it cannot identify. The excluded variables are
    combined into one index using their own entry-equation coefficients,

        G = sum_j b_j z_j,   rescaled to mean 0 and standard deviation 1 over the frame,

    so that G enters the entry index with coefficient kappa = sd(sum_j b_j z_j). The
    persistence index then becomes  z'g + delta * G  with delta fixed, not estimated, and
    the model is refitted for each delta on a grid. delta = 0 is the headline model. The
    report gives rho at each delta and the delta at which rho reaches zero, next to kappa:
    if a direct effect that is small beside kappa is enough to remove rho, the estimate
    rests heavily on the restriction.
    """
    data, theta_hat = fit["data"], fit["theta"]
    xs = data["xs"]
    ks = xs.shape[1]
    cols = [1 + select_features.index(f) for f in exclusion]   # column 0 is the constant
    raw = xs[:, cols] @ theta_hat[cols]
    kappa = float(raw.std())
    if not np.isfinite(kappa) or kappa <= 0:
        return {"status": "no_gravity_variation"}
    g = (raw - raw.mean()) / kappa

    cache: dict[float, dict] = {}
    last_theta = [theta_hat.copy()]

    def run(delta: float) -> dict:
        key = round(float(delta), 10)
        if key in cache:
            return cache[key]
        offset = delta * g
        res, _ = _ml_fit(data, last_theta[0], offset)
        last_theta[0] = res.x.copy()
        cov = clustered_covariance(res.x, xs, data["d"], data["y"], data["observed"],
                                   data["xo"], data["w"], offset, data["clusters"])
        inf = _rho_inference(res.x, cov)
        cache[key] = {
            "direct_effect": float(delta),
            "multiple_of_entry_coefficient": float(delta / kappa),
            "rho": float(np.tanh(res.x[-1])),
            "rho_ci_low": inf["rho_ci_low"],
            "rho_ci_high": inf["rho_ci_high"],
            "wald_p_value_rho_zero": inf["wald_p_value_rho_zero"],
            "log_likelihood": float(-res.fun),
            "ml_converged": bool(res.success),
        }
        return cache[key]

    grid = [run(m * kappa) for m in multiples]
    zero = None
    status = "rho_does_not_reach_zero_on_the_grid"
    for lo, hi in zip(grid[:-1], grid[1:]):
        if lo["rho"] == 0.0:
            zero = lo["direct_effect"]
        elif lo["rho"] * hi["rho"] < 0:
            if refine:
                last_theta[0] = theta_hat.copy()
                zero = float(optimize.brentq(
                    lambda dl: run(dl)["rho"], lo["direct_effect"], hi["direct_effect"],
                    xtol=0.002 * kappa, maxiter=25))
            else:
                t = lo["rho"] / (lo["rho"] - hi["rho"])
                zero = float(lo["direct_effect"] + t * (hi["direct_effect"] - lo["direct_effect"]))
        if zero is not None:
            status = "ok"
            break

    return {
        "status": status,
        "gravity_index": ("entry-equation linear combination of " + ", ".join(exclusion)
                          + ", standardised to unit standard deviation over the selection frame"),
        "entry_coefficient_on_gravity_index": kappa,
        "direct_effect_at_rho_zero": zero,
        "direct_effect_at_rho_zero_as_multiple_of_entry_coefficient":
            (zero / kappa) if zero is not None else None,
        "units": ("probit index units per one standard deviation of the gravity index; the "
                  "direct effect is imposed as a fixed offset in the persistence equation, "
                  "not estimated"),
        "grid": grid,
        "refinement_points": sorted(
            (v for k, v in cache.items()
             if not any(abs(k - m * kappa) < 1e-9 for m in multiples)),
            key=lambda r: r["direct_effect"]),
    }


def _fmt(x, spec=".3f"):
    return "n/a" if x is None else format(x, spec)


def estimate_selection(panel: pd.DataFrame, select_features: list[str],
                       outcome_features: list[str] | None = None,
                       select_col: str = "entered_at_y", outcome_col: str = "persisted",
                       max_ml_rows: int | None = 200_000,
                       cluster_cols: list[str] | None = CLUSTER_KEYS,
                       run_offset_sensitivity: bool = False) -> SelectionReport:
    """Run both estimators and return a report suitable for the validation JSON.

    The headline is the maximum-likelihood bivariate probit on the full selection frame.
    Its inference is a Wald test of rho = 0 from a sandwich variance clustered by
    hs6 x destination pair. The same model is also fitted on a subsample of
    ``max_ml_rows`` with inverse-probability weights, and without them, so the sensitivity
    of rho to the sampling design is on the record.

    On identification. When the two equations carry the same regressors, rho is identified
    only through the normality assumption and the nonlinearity of the normal CDF, and the
    report labels it weakly identified. With an exclusion restriction rho is identified,
    but only conditionally on that restriction, and the report says so rather than
    presenting rho as a finding. ``run_offset_sensitivity`` adds the analysis in
    :func:`offset_sensitivity`, which shows how much the estimate leans on the restriction.
    """
    outcome_features = list(outcome_features or select_features)
    exclusion = [f for f in select_features if f not in outcome_features]
    frame = panel.dropna(subset=[select_col])
    n_sel = int(frame[select_col].sum())

    _, ts = two_step(panel, select_features, outcome_features, select_col, outcome_col)
    coefs, ml, fit = bivariate_probit(panel, select_features, outcome_features,
                                      select_col, outcome_col, max_rows=None,
                                      cluster_cols=cluster_cols, return_fit=True)
    alternatives = {}
    if max_ml_rows is not None and len(frame) > max_ml_rows:
        for weighted in (True, False):
            _, alt = bivariate_probit(panel, select_features, outcome_features,
                                      select_col, outcome_col, max_rows=max_ml_rows,
                                      weighted=weighted, cluster_cols=cluster_cols)
            alternatives[alt["design"]] = alt
    if "unweighted_subsample" in alternatives:
        alternatives["unweighted_subsample"]["note"] = (
            "Superseded design used up to the first build: non-entrants subsampled without "
            "weights (choice-based sampling). Shown only to make its effect visible.")
    if "weighted_subsample" in alternatives:
        alternatives["weighted_subsample"]["note"] = (
            "Non-entrants subsampled and weighted by the inverse sampling rate.")

    rho = ml.get("rho")
    lo, hi = ml.get("rho_ci_low"), ml.get("rho_ci_high")
    z, p = ml.get("wald_z_rho_zero"), ml.get("wald_p_value_rho_zero")

    entry_coefs = {}
    if fit is not None and exclusion:
        se = np.sqrt(np.diag(fit["cov"])) if fit["cov"] is not None else None
        for f in exclusion:
            j = 1 + select_features.index(f)
            entry_coefs[f] = {
                "coefficient_per_sd": float(fit["theta"][j]),
                "se_clustered": float(se[j]) if se is not None else None,
            }

    sensitivity = None
    if run_offset_sensitivity and fit is not None and exclusion:
        sensitivity = offset_sensitivity(fit, list(select_features), exclusion)

    if exclusion:
        strength = "conditional on the exclusion restriction"
        ident = (f"Exclusion restriction in place: {exclusion} enter the entry equation "
                 "and are excluded from the persistence equation. The estimate is only as "
                 "good as that restriction: if these variables also affect persistence "
                 "directly, rho is biased.")
    else:
        strength = "weak: no exclusion restriction, identified by functional form alone"
        ident = ("No exclusion restriction: both equations use the same regressors, so rho "
                 "is identified off the normality assumption alone and is weakly identified. "
                 "In simulation it is biased upward by roughly 0.1 when the true rho is zero.")
    headline = ("Wald test of rho = 0 on the full selection frame, from a "
                f"{ml.get('inference_method')}. The likelihood-ratio statistic is reported as "
                "a description of fit only: it treats repeated observations of a pair as "
                "independent, so no p-value is attached to it.")

    if rho is None:
        note = ("Selection model did not estimate; treat the persistence equation as "
                "uncorrected and do not extrapolate it to markets that never entered.")
    else:
        p_text = "n/a" if p is None else ("p < 0.0001" if p < 1e-4 else f"p = {p:.4f}")
        note = (f"rho = {rho:.3f} (95% interval {_fmt(lo)} to {_fmt(hi)}; Wald z = "
                f"{_fmt(z, '.2f')}, {p_text}; {ml.get('inference_method')}). ")
        if not exclusion:
            note += ("Because rho is weakly identified, neither its size nor its sign is "
                     "informative, and the selection-corrected coefficients should not be "
                     "used for ranking. The Wald interval is not reliable here either: it "
                     "assumes a likelihood that is close to quadratic around the estimate, "
                     "which fails under weak identification. Compare it with the "
                     f"likelihood-ratio statistic of {_fmt(ml.get('lr_stat_rho_zero'), '.2f')} "
                     "for the same hypothesis.")
        else:
            note += (f"This estimate holds only under the exclusion restriction, that "
                     f"{exclusion} affect entry and not persistence. ")
            if rho < 0:
                note += ("The main threat to that restriction runs in the direction of the "
                         "estimate. If the excluded variables raise persistence directly, for "
                         "example through buyer networks, the omitted effect is absorbed as a "
                         "negative rho, because with rho < 0 persistence among entrants rises "
                         "with the entry index. ")
            else:
                note += ("If the excluded variables affect persistence directly, the estimate "
                         "is biased. ")
            if sensitivity and sensitivity.get("status") == "ok":
                note += (
                    "Sensitivity: with a direct effect of the gravity index on persistence "
                    f"of {sensitivity['direct_effect_at_rho_zero']:.3f} per standard deviation, "
                    "rho is zero; the same index has a coefficient of "
                    f"{sensitivity['entry_coefficient_on_gravity_index']:.3f} in the entry "
                    "equation, so the direct effect needed is "
                    f"{sensitivity['direct_effect_at_rho_zero_as_multiple_of_entry_coefficient']:.2f} "
                    "times the entry effect. ")
            elif sensitivity:
                note += ("Sensitivity: rho did not reach zero for any direct effect on the "
                         "grid; see offset_sensitivity. ")
            note += ("The estimate is reported as conditional on the restriction and is not "
                     "to be read as a finding that selection is present or absent.")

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
        rho_se_clustered=ml.get("rho_se_clustered"),
        rho_ci_low=lo,
        rho_ci_high=hi,
        wald_z_rho_zero=z,
        wald_p_value_rho_zero=p,
        inference_method=ml.get("inference_method"),
        n_clusters=ml.get("n_clusters"),
        headline_inference=headline,
        lr_stat_rho_zero=ml.get("lr_stat_rho_zero"),
        rho_wald_se_not_for_inference=ml.get("rho_wald_se"),
        ml_converged=bool(ml.get("ml_converged", False)),
        ml_sample_rows=ml.get("ml_sample_rows"),
        identification_strength=strength,
        identification=ident,
        interpretation=note,
        exclusion_entry_coefficients=entry_coefs,
        offset_sensitivity=sensitivity,
        durable_entry_score_basis=DURABLE_ENTRY_SCORE_BASIS,
        alternative_estimates=alternatives,
    )


def report_dict(report: SelectionReport) -> dict:
    return asdict(report)
