from __future__ import annotations
from dataclasses import dataclass, asdict, is_dataclass
from pathlib import Path
import json, pickle
import numpy as np
import pandas as pd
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


def fit_out_of_time(train: pd.DataFrame, test: pd.DataFrame, outcome: str):
    model = make_calibrated()
    model.fit(train[FEATURES], train[outcome].astype(int))
    p = model.predict_proba(test[FEATURES])[:, 1]
    y = test[outcome].astype(int).to_numpy()
    metrics = _evaluate(y, p)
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
    embargo_years: int = OUTCOME_HORIZON_YEARS,
) -> list[ModelReport]:
    """Roll forward through cohorts, holding out one year at a time.

    Training cohorts are separated from the test cohort by ``embargo_years``. Without the
    embargo a cohort observed at ``test_year - 1`` carries a label that resolves at
    ``test_year + 2``, so the fitted model has already seen the test period's outcomes and
    the resulting AUC is not an out-of-time number in any useful sense.
    """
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
    embargo_years: int = OUTCOME_HORIZON_YEARS,
):
    if panel.empty:
        raise ValueError(f"No observations for {outcome}")
    rolling = rolling_temporal_validation(panel, outcome, min_train_years=2, embargo_years=embargo_years)
    if not rolling:
        raise ValueError(
            "Insufficient cohort variation for embargoed rolling out-of-time validation; "
            f"the panel needs at least {embargo_years + 3} usable cohort years"
        )
    pair_blocked = pair_blocked_validation(panel, outcome)
    final = fit_all(panel, outcome)
    return final, rolling[-1], rolling, pair_blocked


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
                     embargo_years: int = OUTCOME_HORIZON_YEARS,
                     blocks: dict[str, list[str]] | None = None) -> dict:
    """How much of the fit survives when each block of features is removed, or used alone.

    Uses the same embargoed temporal split as the headline validation, so the numbers are
    comparable with it. ``leave_one_out`` drops a block; ``block_only`` keeps just that
    block. A destination-gravity ``block_only`` figure close to the full model is the
    finding that should change how the product is described.
    """
    blocks = blocks or FEATURE_BLOCKS
    years = sorted(panel["year"].dropna().astype(int).unique())
    if len(years) < embargo_years + 3:
        return {"status": "insufficient_cohorts"}
    test_year = years[-1]
    train = panel[panel["year"] <= test_year - 1 - embargo_years]
    test = panel[panel["year"] == test_year]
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
