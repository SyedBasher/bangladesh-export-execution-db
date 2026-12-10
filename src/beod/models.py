from __future__ import annotations
from dataclasses import dataclass, asdict, is_dataclass
from pathlib import Path
import json, pickle
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, average_precision_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# ``market_cagr_5y_model`` rather than the published ``market_cagr_5y``: the public
# column reports raw growth even from a de minimis base, which is useful description but
# was never what the model was fitted on. See features.add_model_growth_feature.
FEATURES = [
    "log_market_usd","market_cagr_5y_model","supplier_hhi","top_supplier_share",
    "destination_familiarity","product_experience",
    "log_product_exports_usd","log_destination_exports_usd","log_product_destinations",
]

# Cohort y is labelled using outcomes observed in y+1..y+OUTCOME_HORIZON_YEARS. A test
# cohort must therefore be separated from the training cohorts by at least this many
# years, or the training labels are drawn from the test period.
OUTCOME_HORIZON_YEARS = 3


def required_embargo_years(outcome_horizon_years: int = OUTCOME_HORIZON_YEARS) -> int:
    """The embargo the validation split needs, derived from the outcome horizon.

    The rule: every training label must have resolved by the forecast date, and the
    forecast date is the panel's cohort year. For the entry panel that is the feature
    year. For the persistence panel it is the entry year, not the earlier feature year,
    because a pair cannot be known to be a fresh entrant before the year it enters.

    A training cohort ``y`` is labelled from outcomes in ``y+1..y+horizon``, so its label
    resolves at ``y + horizon``. The split keeps training cohorts with
    ``year <= test_year - 1 - embargo``, and ``y + horizon <= test_year`` is met exactly by
    ``embargo = horizon - 1``. Expressed in cohort years the same rule therefore applies to
    both models. Example, persistence with a three-year horizon: a 2018 entrant's label
    resolves in 2021, which someone forecasting for the 2021 entrants already knows, while
    the 2021 cohort's own outcomes (2022-2024) stay unseen.

    A larger embargo discards usable cohorts without removing any leakage; a smaller one
    trains on outcomes drawn from the test period. This is a rule, not a tunable, and is
    deliberately not a free number in the config.
    """
    horizon = int(outcome_horizon_years)
    if horizon < 1:
        raise ValueError("outcome horizon must be at least 1")
    return horizon - 1


# Replicates for the pair-clustered bootstrap interval reported with every holdout AUC.
AUC_BOOTSTRAP_REPS = 1000

PAIR_KEYS = ["hs6", "destination_code"]

# Feature blocks for the ablation. The question the ablation answers is uncomfortable and
# worth asking directly: how much of the model's performance comes from Bangladesh already
# trading heavily with a destination -- which is gravity and incumbency -- rather than from
# anything that deserves to be called execution capability. If the destination block alone
# reproduces most of the full AUC, the product is a relationship map, and the claim made
# for it should be narrowed accordingly.
FEATURE_BLOCKS = {
    "market_structure": ["log_market_usd", "market_cagr_5y_model", "supplier_hhi", "top_supplier_share"],
    "destination_gravity": ["destination_familiarity", "log_destination_exports_usd"],
    "product_capability": ["product_experience", "log_product_exports_usd", "log_product_destinations"],
}


@dataclass
class ModelReport:
    n_train: int
    n_test: int
    event_rate_train: float
    event_rate_test: float
    auc: float | None
    pr_auc: float | None
    brier: float | None
    brier_baseline: float | None
    brier_skill: float | None
    top_5pct_precision: float | None
    top_5pct_lift: float | None
    top_5pct_event_capture: float | None
    calibration_intercept: float | None
    calibration_slope: float | None
    ece_10bin: float | None
    train_years: str
    test_years: str
    # Pair-clustered bootstrap interval for ``auc``. With a single usable test year there
    # is no across-year spread to show how uncertain the holdout figure is, so the
    # interval is the only statement of its sampling error.
    auc_ci_low: float | None = None
    auc_ci_high: float | None = None
    auc_ci_level: float | None = None
    auc_ci_reps: int | None = None
    auc_ci_method: str | None = None
    # Same resamples, for the top-5% lift: the ranking metric quoted in public materials.
    top_5pct_lift_ci_low: float | None = None
    top_5pct_lift_ci_high: float | None = None


def make_logit() -> Pipeline:
    prep = ColumnTransformer([
        ("num", Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), FEATURES)
    ])
    base = LogisticRegression(max_iter=2000, class_weight="balanced", C=0.5, random_state=42)
    return Pipeline([("prep", prep), ("model", base)])


def make_calibrated():
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    return CalibratedClassifierCV(make_logit(), method="sigmoid", cv=cv)


def _calibration_intercept_slope(y: np.ndarray, p: np.ndarray) -> tuple[float | None, float | None]:
    if len(np.unique(y)) < 2:
        return None, None
    eps = 1e-6
    pp = np.clip(p, eps, 1-eps)
    logit = np.log(pp / (1-pp)).reshape(-1, 1)
    try:
        m = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        m.fit(logit, y)
        return float(m.intercept_[0]), float(m.coef_[0][0])
    except Exception:
        return None, None


def _ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float | None:
    if len(y) == 0:
        return None
    d = pd.DataFrame({"y": y, "p": p})
    try:
        d["bin"] = pd.qcut(d["p"], q=min(bins, d["p"].nunique()), duplicates="drop")
    except ValueError:
        return None
    g = d.groupby("bin", observed=True).agg(n=("y","size"), obs=("y","mean"), pred=("p","mean"))
    if g.empty:
        return None
    return float(((g["n"] / g["n"].sum()) * (g["obs"] - g["pred"]).abs()).sum())


def _evaluate(y: np.ndarray, p: np.ndarray) -> dict:
    prevalence = float(np.mean(y)) if len(y) else np.nan
    auc = roc_auc_score(y, p) if len(np.unique(y)) > 1 else None
    pr = average_precision_score(y, p) if len(np.unique(y)) > 1 else None
    brier = brier_score_loss(y, p) if len(y) else None
    baseline = prevalence * (1-prevalence) if np.isfinite(prevalence) else None
    skill = (1 - brier / baseline) if brier is not None and baseline and baseline > 0 else None

    n_top = max(1, int(np.ceil(0.05 * len(y)))) if len(y) else 0
    if n_top:
        idx = np.argsort(-p)[:n_top]
        precision = float(np.mean(y[idx]))
        lift = precision / prevalence if prevalence > 0 else None
        capture = float(np.sum(y[idx]) / np.sum(y)) if np.sum(y) > 0 else None
    else:
        precision = lift = capture = None
    cint, cslope = _calibration_intercept_slope(y, p)
    return {
        "auc": float(auc) if auc is not None else None,
        "pr_auc": float(pr) if pr is not None else None,
        "brier": float(brier) if brier is not None else None,
        "brier_baseline": float(baseline) if baseline is not None else None,
        "brier_skill": float(skill) if skill is not None else None,
        "top_5pct_precision": precision,
        "top_5pct_lift": float(lift) if lift is not None else None,
        "top_5pct_event_capture": capture,
        "calibration_intercept": cint,
        "calibration_slope": cslope,
        "ece_10bin": _ece(y, p, 10),
    }


def _fast_auc(y: np.ndarray, p: np.ndarray) -> float | None:
    """ROC-AUC from average ranks (the Mann-Whitney identity); ties handled as sklearn does."""
    n1 = int(y.sum())
    n0 = int(len(y) - n1)
    if n1 == 0 or n0 == 0:
        return None
    ranks = rankdata(p)
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def pair_bootstrap_auc_ci(
    y: np.ndarray,
    p: np.ndarray,
    groups: np.ndarray,
    n_boot: int = AUC_BOOTSTRAP_REPS,
    level: float = 0.95,
    seed: int = 42,
) -> dict:
    """Percentile bootstrap interval for the AUC, resampling whole groups with replacement.

    ``groups`` identifies the ``hs6 x destination`` pair of each row. Resampling pairs
    rather than rows keeps every observation of a relationship together, so the interval
    does not treat repeated observations of one pair as independent evidence. It measures
    sampling error across pairs within the test cohorts supplied; it cannot show how the
    figure would vary across test years, because that needs more than one test year.
    """
    empty = {"auc_ci_low": None, "auc_ci_high": None, "auc_ci_level": None,
             "auc_ci_reps": None, "auc_ci_method": None,
             "top_5pct_lift_ci_low": None, "top_5pct_lift_ci_high": None}
    y = np.asarray(y).astype(int)
    p = np.asarray(p, dtype=float)
    if len(y) == 0 or len(np.unique(y)) < 2 or n_boot <= 0:
        return empty
    codes, _ = pd.factorize(np.asarray(groups), sort=False)
    n_groups = int(codes.max()) + 1
    order = np.argsort(codes, kind="stable")
    counts = np.bincount(codes, minlength=n_groups)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    rng = np.random.default_rng(seed)
    aucs, lifts = [], []
    for _ in range(int(n_boot)):
        g = rng.integers(0, n_groups, size=n_groups)
        c = counts[g]
        total = int(c.sum())
        offset = np.arange(total) - np.repeat(np.cumsum(c) - c, c)
        rows = order[np.repeat(starts[g], c) + offset]
        yr, pr = y[rows], p[rows]
        a = _fast_auc(yr, pr)
        if a is not None:
            aucs.append(a)
            # Top-5% lift on the resample, defined as in _evaluate.
            n_top = max(1, int(np.ceil(0.05 * len(yr))))
            top = np.argsort(-pr, kind="stable")[:n_top]
            lifts.append(float(yr[top].mean() / yr.mean()))
    if len(aucs) < max(10, int(0.5 * n_boot)):
        return empty
    alpha = (1.0 - level) / 2.0
    lo, hi = np.quantile(aucs, [alpha, 1.0 - alpha])
    llo, lhi = np.quantile(lifts, [alpha, 1.0 - alpha])
    return {
        "top_5pct_lift_ci_low": float(llo),
        "top_5pct_lift_ci_high": float(lhi),
        "auc_ci_low": float(lo),
        "auc_ci_high": float(hi),
        "auc_ci_level": float(level),
        "auc_ci_reps": int(len(aucs)),
        "auc_ci_method": "percentile bootstrap, resampling hs6 x destination pairs with replacement",
    }


def fit_out_of_time(train: pd.DataFrame, test: pd.DataFrame, outcome: str):
    model = make_calibrated()
    model.fit(train[FEATURES], train[outcome].astype(int))
    p = model.predict_proba(test[FEATURES])[:, 1]
    y = test[outcome].astype(int).to_numpy()
    metrics = _evaluate(y, p)
    keys = [k for k in PAIR_KEYS if k in test.columns]
    if len(keys) == len(PAIR_KEYS):
        groups = test[keys].astype(str).agg("|".join, axis=1).to_numpy()
        metrics.update(pair_bootstrap_auc_ci(y, p, groups))
    rep = ModelReport(
        n_train=len(train),
        n_test=len(test),
        event_rate_train=float(train[outcome].mean()),
        event_rate_test=float(test[outcome].mean()),
        train_years=",".join(map(str, sorted(train["year"].unique()))),
        test_years=",".join(map(str, sorted(test["year"].unique()))),
        **metrics,
    )
    return model, p, rep


def fit_all(df: pd.DataFrame, outcome: str):
    model = make_calibrated()
    model.fit(df[FEATURES], df[outcome].astype(int))
    return model


def rolling_temporal_validation(
    panel: pd.DataFrame,
    outcome: str,
    min_train_years: int = 2,
    embargo_years: int | None = None,
) -> list[ModelReport]:
    """Roll forward through cohorts, holding out one year at a time.

    Training cohorts are separated from the test cohort by ``embargo_years``. Without the
    embargo a cohort observed at ``test_year - 1`` carries a label that resolves at
    ``test_year + 2``, so the fitted model has already seen the test period's outcomes and
    the resulting AUC is not an out-of-time number in any useful sense. When
    ``embargo_years`` is not given it is derived by :func:`required_embargo_years`.
    """
    if embargo_years is None:
        embargo_years = required_embargo_years()
    years = sorted(panel["year"].dropna().astype(int).unique())
    reports = []
    for i in range(min_train_years, len(years)):
        test_year = years[i]
        train = panel[panel["year"] <= test_year - 1 - embargo_years].copy()
        test = panel[panel["year"] == test_year].copy()
        if train.empty or test.empty or train[outcome].nunique() < 2 or test[outcome].nunique() < 2:
            continue
        if train["year"].nunique() < min_train_years:
            continue
        _, _, rep = fit_out_of_time(train, test, outcome)
        reports.append(rep)
    return reports


def pair_blocked_validation(
    panel: pd.DataFrame,
    outcome: str,
    holdout_fraction: float = 0.25,
    seed: int = 42,
) -> ModelReport | None:
    """Hold out whole product-destination pairs rather than whole years.

    The same ``hs6 x destination_code`` pair recurs across cohorts, so a purely temporal
    split still trains and tests on the same relationships and reports a more confident
    number than the data supports. Splitting on a hash of the pair keeps every cohort of a
    given pair on one side of the split, and the gap between this figure and the temporal
    one is the honest measure of how much of the fit is pair-specific memory.
    """
    keys = [k for k in PAIR_KEYS if k in panel.columns]
    if not keys or panel.empty:
        return None
    pair = panel[keys].astype(str).agg("|".join, axis=1)
    bucket = pd.util.hash_array(pair.to_numpy(dtype=object), hash_key=f"{seed:016d}") % 1000
    in_test = bucket < int(round(holdout_fraction * 1000))
    train = panel.loc[~in_test].copy()
    test = panel.loc[in_test].copy()
    if train.empty or test.empty or train[outcome].nunique() < 2 or test[outcome].nunique() < 2:
        return None
    _, _, rep = fit_out_of_time(train, test, outcome)
    return rep


def temporal_validate_and_refit(
    panel: pd.DataFrame,
    outcome: str,
    embargo_years: int | None = None,
    min_train_years: int = 2,
):
    """Embargoed out-of-time validation, a pair-blocked holdout, and a final fit on all cohorts.

    ``min_train_years`` is the fewest training cohorts an out-of-time test may rest on. The
    persistence panel built from BACI 2012-2024 has four cohorts and supports one test on a
    single training cohort, so the build passes 1 for it and labels the result as such.
    """
    if panel.empty:
        raise ValueError(f"No observations for {outcome}")
    if embargo_years is None:
        embargo_years = required_embargo_years()
    rolling = rolling_temporal_validation(
        panel, outcome, min_train_years=min_train_years, embargo_years=embargo_years)
    if not rolling:
        raise ValueError(
            "Insufficient cohort variation for embargoed rolling out-of-time validation; "
            f"the panel needs at least {embargo_years + min_train_years + 1} usable cohort years"
        )
    pair_blocked = pair_blocked_validation(panel, outcome)
    final = fit_all(panel, outcome)
    return final, rolling[-1], rolling, pair_blocked


def holdout_by_group(
    panel: pd.DataFrame,
    outcome: str,
    group: pd.Series,
    embargo_years: int | None = None,
    min_train_years: int = 2,
    n_boot: int = AUC_BOOTSTRAP_REPS,
) -> dict:
    """The latest embargoed holdout, refitted, with metrics reported separately by group.

    Used for the entry model to separate the two ways a pair crosses the threshold: a
    relationship already exporting below it that scales up, and one that starts from zero.
    The model is the same; only the reporting is split, so a high overall AUC cannot hide
    that it comes from telling the groups apart rather than ranking within them.
    """
    if embargo_years is None:
        embargo_years = required_embargo_years()
    years = sorted(panel["year"].dropna().astype(int).unique())
    if not years:
        return {"status": "empty_panel"}
    test_year = years[-1]
    train_mask = panel["year"] <= test_year - 1 - embargo_years
    test_mask = panel["year"] == test_year
    train, test = panel.loc[train_mask], panel.loc[test_mask]
    if (train["year"].nunique() < min_train_years or train[outcome].nunique() < 2
            or test[outcome].nunique() < 2):
        return {"status": "insufficient_cohorts"}
    _, p, _ = fit_out_of_time(train, test, outcome)
    y = test[outcome].astype(int).to_numpy()
    g = group.loc[test.index].astype(str).to_numpy()
    pairs = test[PAIR_KEYS].astype(str).agg("|".join, axis=1).to_numpy()
    total_events = int(y.sum())
    out = {"status": "ok", "test_year": int(test_year),
           "train_years": ",".join(map(str, sorted(train["year"].unique()))), "groups": {}}
    for name in sorted(set(g)):
        m = g == name
        yy, pp = y[m], p[m]
        auc = float(roc_auc_score(yy, pp)) if len(np.unique(yy)) > 1 else None
        entry = {
            "rows": int(m.sum()),
            "share_of_rows": float(m.mean()),
            "events": int(yy.sum()),
            "share_of_events": float(yy.sum() / total_events) if total_events else None,
            "event_rate": float(yy.mean()) if m.any() else None,
            "auc": auc,
        }
        entry.update(pair_bootstrap_auc_ci(yy, pp, pairs[m], n_boot=n_boot))
        out["groups"][name] = entry
    return out


def _fit_score_subset(train: pd.DataFrame, test: pd.DataFrame, outcome: str,
                      features: list[str]) -> float | None:
    """Fit the standard pipeline on a feature subset and return test AUC."""
    if not features:
        return None
    prep = ColumnTransformer([
        ("num", Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), features)
    ])
    base = LogisticRegression(max_iter=2000, class_weight="balanced", C=0.5, random_state=42)
    pipe = Pipeline([("prep", prep), ("model", base)])
    pipe.fit(train[features], train[outcome].astype(int))
    p = pipe.predict_proba(test[features])[:, 1]
    y = test[outcome].astype(int).to_numpy()
    if len(np.unique(y)) < 2:
        return None
    return float(roc_auc_score(y, p))


def feature_ablation(panel: pd.DataFrame, outcome: str,
                     embargo_years: int | None = None,
                     blocks: dict[str, list[str]] | None = None,
                     min_train_years: int = 2) -> dict:
    """How much of the fit survives when each block of features is removed, or used alone.

    Uses the same embargoed temporal split as the headline validation, so the numbers are
    comparable with it. ``leave_one_out`` drops a block; ``block_only`` keeps just that
    block. A destination-gravity ``block_only`` figure close to the full model is the
    finding that should change how the product is described.
    """
    blocks = blocks or FEATURE_BLOCKS
    if embargo_years is None:
        embargo_years = required_embargo_years()
    years = sorted(panel["year"].dropna().astype(int).unique())
    if len(years) < embargo_years + min_train_years + 1:
        return {"status": "insufficient_cohorts"}
    test_year = years[-1]
    train = panel[panel["year"] <= test_year - 1 - embargo_years]
    test = panel[panel["year"] == test_year]
    if train["year"].nunique() < min_train_years:
        return {"status": "insufficient_cohorts"}
    if train.empty or test.empty or train[outcome].nunique() < 2 or test[outcome].nunique() < 2:
        return {"status": "insufficient_variation"}

    full = _fit_score_subset(train, test, outcome, list(FEATURES))
    leave_one_out, block_only = {}, {}
    for name, cols in blocks.items():
        keep = [f for f in FEATURES if f not in cols]
        present = [f for f in cols if f in FEATURES]
        leave_one_out[name] = _fit_score_subset(train, test, outcome, keep)
        block_only[name] = _fit_score_subset(train, test, outcome, present)

    share = {}
    if full is not None and full > 0.5:
        for name, auc in block_only.items():
            share[name] = (auc - 0.5) / (full - 0.5) if auc is not None else None
    return {
        "status": "ok",
        "train_years": ",".join(map(str, sorted(train["year"].unique()))),
        "test_year": int(test_year),
        "full_auc": full,
        "leave_one_out_auc": leave_one_out,
        "block_only_auc": block_only,
        "block_only_share_of_full_lift": share,
    }


def score_model(model, df: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(df[FEATURES])[:, 1]


def save_model(model, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump(model, f)


def _jsonable(value):
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def save_reports(reports: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_jsonable(reports), indent=2), encoding="utf-8")
