"""Regression tests for the defects found in the v0.1.3 audit.

Each test here corresponds to a way the pipeline could silently produce a number that
looks defensible and is not: a feature that changes meaning between fitting and scoring,
a holdout that has already seen its own outcomes, and a released variable name that the
Stata writer quietly shortens.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from beod.features import MODEL_GROWTH_COL, add_model_growth_feature
from beod.models import FEATURES, OUTCOME_HORIZON_YEARS, rolling_temporal_validation
from beod.export_formats import _check_stata_names


def test_model_growth_feature_is_blank_on_a_de_minimis_base():
    df = pd.DataFrame({
        "market_base_usd_5y": [2_000_000.0, 20_000.0, np.nan],
        "destination_market_usd": [4_000_000.0, 6_000_000.0, 9_000_000.0],
    })
    out = add_model_growth_feature(df, base_col="market_base_usd_5y")
    assert np.isfinite(out[MODEL_GROWTH_COL].iloc[0])
    # A 20k -> 6m move is a 213% CAGR that the model never saw in training.
    assert pd.isna(out[MODEL_GROWTH_COL].iloc[1])
    assert pd.isna(out[MODEL_GROWTH_COL].iloc[2])


def test_scoring_and_training_build_the_growth_feature_identically():
    """The snapshot and the training panel must agree column-for-column.

    Before this was fixed the snapshot passed a raw CAGR into a model fitted on a column
    that was NaN for exactly those rows, so every small-base market was scored on a value
    outside the fitted support.
    """
    shared = pd.DataFrame({
        "market_base_usd_5y": [5_000_000.0, 1_000.0],
        "destination_market_usd": [7_500_000.0, 8_000_000.0],
    })
    scoring_path = add_model_growth_feature(shared, base_col="market_base_usd_5y")
    training_path = add_model_growth_feature(
        shared.rename(columns={"market_base_usd_5y": "market_base"}), base_col="market_base"
    )
    pd.testing.assert_series_equal(
        scoring_path[MODEL_GROWTH_COL], training_path[MODEL_GROWTH_COL], check_names=False
    )
    assert MODEL_GROWTH_COL in FEATURES
    assert "market_cagr_5y" not in FEATURES


def _panel(years, n_per_year=400, seed=0):
    rng = np.random.default_rng(seed)
    frames = []
    for y in years:
        n = n_per_year
        signal = rng.normal(size=n)
        frames.append(pd.DataFrame({
            "year": y,
            "hs6": [f"{i%50:06d}" for i in range(n)],
            "destination_code": [i % 20 for i in range(n)],
            "log_market_usd": signal,
            MODEL_GROWTH_COL: rng.normal(size=n),
            "supplier_hhi": rng.random(n),
            "top_supplier_share": rng.random(n),
            "destination_familiarity": rng.random(n),
            "product_experience": rng.random(n),
            "log_product_exports_usd": rng.normal(size=n),
            "log_destination_exports_usd": rng.normal(size=n),
            "log_product_destinations": rng.normal(size=n),
            "y": (signal + rng.normal(scale=0.5, size=n) > 0.7).astype(int),
        }))
    return pd.concat(frames, ignore_index=True)


def test_rolling_validation_embargoes_the_outcome_window():
    years = list(range(2012, 2023))
    panel = _panel(years)
    reports = rolling_temporal_validation(panel, "y", embargo_years=OUTCOME_HORIZON_YEARS)
    assert reports, "expected at least one embargoed holdout"
    for rep in reports:
        train_years = [int(v) for v in rep.train_years.split(",")]
        test_years = [int(v) for v in rep.test_years.split(",")]
        gap = min(test_years) - max(train_years)
        assert gap > OUTCOME_HORIZON_YEARS, (
            f"training ends at {max(train_years)} and testing starts at {min(test_years)}; "
            "the label window overlaps the test period"
        )


def test_zero_embargo_reproduces_the_old_overlapping_split():
    """Guards the guard: with the embargo off the adjacent-year overlap reappears."""
    panel = _panel(list(range(2012, 2023)))
    reports = rolling_temporal_validation(panel, "y", embargo_years=0)
    gaps = []
    for rep in reports:
        train_years = [int(v) for v in rep.train_years.split(",")]
        test_years = [int(v) for v in rep.test_years.split(",")]
        gaps.append(min(test_years) - max(train_years))
    assert min(gaps) == 1


def test_stata_name_guard_rejects_a_name_that_would_be_truncated():
    too_long = "bd_product_log_export_import_ratio"  # 33 characters
    assert len(too_long) > 32
    with pytest.raises(ValueError, match="32-character"):
        _check_stata_names(pd.DataFrame({too_long: [1.0]}))


def test_stata_name_guard_rejects_a_truncation_collision():
    stem = "bd_product_log_export_import_rat"  # exactly 32 characters
    a = stem + "io"
    b = stem + "io_alt"
    with pytest.raises(ValueError, match="collide"):
        _check_stata_names(pd.DataFrame({a: [1.0], b: [2.0]}))


def test_public_columns_survive_stata_export():
    from beod.export_formats import PUBLIC_COLS, V02_PUBLIC_EXTRA
    _check_stata_names(pd.DataFrame({c: [0.0] for c in list(PUBLIC_COLS) + list(V02_PUBLIC_EXTRA)}))


# --- The embargo is a rule derived from the outcome horizon, not a free number -----------

from beod.models import (  # noqa: E402
    pair_bootstrap_auc_ci,
    required_embargo_years,
    temporal_validate_and_refit,
)

# The cohorts BACI 202601 (2012-2024) actually yields: a five-year growth lookback and a
# three-year outcome window leave 2017-2021 for entry and 2018-2021 for persistence.
ENTRY_COHORTS_202601 = [2017, 2018, 2019, 2020, 2021]
PERSISTENCE_COHORTS_202601 = [2018, 2019, 2020, 2021]


def _train_test_years(rep):
    return ([int(v) for v in rep.train_years.split(",")],
            [int(v) for v in rep.test_years.split(",")])


def test_embargo_is_the_outcome_horizon_minus_one():
    """One rule for both models, expressed in cohort years (the forecast date)."""
    for horizon in range(1, 7):
        assert required_embargo_years(horizon) == horizon - 1
    assert required_embargo_years() == OUTCOME_HORIZON_YEARS - 1
    with pytest.raises(ValueError):
        required_embargo_years(0)


def test_default_split_resolves_every_training_label_by_the_forecast_date():
    """The condition itself, checked on the entry cohorts the real archive yields."""
    panel = _panel(ENTRY_COHORTS_202601)
    reports = rolling_temporal_validation(panel, "y")  # embargo derived, not passed
    assert len(reports) == 1, "2012-2024 supports exactly one embargoed entry holdout"
    train_years, test_years = _train_test_years(reports[0])
    assert train_years == [2017, 2018]
    assert test_years == [2021]
    # The forecast date is the test cohort year, and the last training label resolves at
    # max(train) + horizon.
    assert max(train_years) + OUTCOME_HORIZON_YEARS <= min(test_years)


def test_an_embargo_one_year_shorter_than_the_rule_leaks():
    """Guards the rule from below: horizon - 2 trains on labels from the test period."""
    panel = _panel(list(range(2012, 2023)))
    reports = rolling_temporal_validation(
        panel, "y", embargo_years=required_embargo_years() - 1)
    assert reports
    leaks = []
    for rep in reports:
        train_years, test_years = _train_test_years(rep)
        leaks.append(max(train_years) + OUTCOME_HORIZON_YEARS > min(test_years))
    assert all(leaks)


def test_derived_embargo_never_leaks_on_a_long_panel():
    panel = _panel(list(range(2012, 2023)))
    reports = rolling_temporal_validation(panel, "y")
    assert reports
    for rep in reports:
        train_years, test_years = _train_test_years(rep)
        assert max(train_years) + OUTCOME_HORIZON_YEARS <= min(test_years)


def test_config_does_not_carry_a_free_embargo_number():
    from beod.config import load_config
    cfg = load_config(Path(__file__).resolve().parents[1] / "config" / "build.yml")
    validation = cfg.get("validation") or {}
    assert "embargo_years" not in validation
    assert int(validation["outcome_horizon_years"]) == OUTCOME_HORIZON_YEARS


def test_persistence_gets_one_out_of_time_test_on_one_training_cohort():
    """Persistence cohorts are entry years, and the forecast date is the entry year.

    A 2018 entrant's label resolves in 2021, which a forecaster at the 2021 entry date
    already knows; the 2021 cohort's own outcomes (2022-2024) stay unseen. With the four
    cohorts BACI 2012-2024 yields, that allows exactly one test: train 2018, test 2021.
    """
    panel = _panel(PERSISTENCE_COHORTS_202601)
    embargo = required_embargo_years()
    reports = rolling_temporal_validation(panel, "y", min_train_years=1, embargo_years=embargo)
    assert len(reports) == 1
    train_years, test_years = _train_test_years(reports[0])
    assert train_years == [2018]
    assert test_years == [2021]
    assert max(train_years) + OUTCOME_HORIZON_YEARS <= min(test_years)
    assert reports[0].auc_ci_low is not None


def test_persistence_refit_uses_all_cohorts_and_reports_pair_blocked_interval(monkeypatch):
    import beod.models as models
    seen = {}
    real_fit_all = models.fit_all

    def recording_fit_all(df, outcome):
        seen["years"] = sorted(int(y) for y in df["year"].unique())
        seen["rows"] = len(df)
        return real_fit_all(df, outcome)

    monkeypatch.setattr(models, "fit_all", recording_fit_all)
    panel = _panel(PERSISTENCE_COHORTS_202601)
    final, latest, rolling, pair_blocked = models.temporal_validate_and_refit(
        panel, "y", embargo_years=required_embargo_years(), min_train_years=1)
    assert latest.train_years == "2018" and latest.test_years == "2021"
    assert pair_blocked is not None
    assert pair_blocked.auc_ci_low is not None and pair_blocked.auc_ci_high is not None
    # The final model used for scoring is fitted on every cohort, not only the training one.
    assert seen["years"] == PERSISTENCE_COHORTS_202601
    assert seen["rows"] == len(panel)


def test_two_training_cohorts_remain_the_default_requirement():
    """Allowing one training cohort is an explicit choice for persistence, not a default."""
    panel = _panel(PERSISTENCE_COHORTS_202601)
    assert rolling_temporal_validation(panel, "y") == []
    with pytest.raises(ValueError, match="Insufficient cohort variation"):
        temporal_validate_and_refit(panel, "y")


def test_ablation_runs_on_one_training_cohort_when_allowed():
    from beod.models import feature_ablation
    panel = _panel(PERSISTENCE_COHORTS_202601)
    assert feature_ablation(panel, "y")["status"] == "insufficient_cohorts"
    out = feature_ablation(panel, "y", min_train_years=1)
    assert out["status"] == "ok"
    assert out["train_years"] == "2018" and out["test_year"] == 2021


# --- Bootstrap interval for the holdout AUC, resampled by hs6 x destination pair ---------

def test_holdout_auc_carries_a_pair_bootstrap_interval():
    panel = _panel(ENTRY_COHORTS_202601)
    rep = rolling_temporal_validation(panel, "y")[0]
    assert rep.auc_ci_low is not None and rep.auc_ci_high is not None
    assert rep.auc_ci_low < rep.auc_ci_high
    assert rep.auc_ci_low <= rep.auc <= rep.auc_ci_high
    assert rep.auc_ci_level == 0.95
    assert "pairs" in rep.auc_ci_method


def test_bootstrap_resamples_pairs_not_rows():
    """Repeating every pair's rows adds no information, so the interval must not narrow.

    A row-level bootstrap would treat the copies as independent observations and report
    an interval roughly 1/sqrt(k) as wide.
    """
    rng = np.random.default_rng(1)
    n = 300
    y = rng.integers(0, 2, size=n)
    p = np.clip(0.5 + 0.15 * (y - 0.5) + rng.normal(scale=0.25, size=n), 0, 1)
    groups = np.arange(n)
    once = pair_bootstrap_auc_ci(y, p, groups, n_boot=400, seed=7)
    k = 8
    many = pair_bootstrap_auc_ci(np.tile(y, k), np.tile(p, k), np.tile(groups, k),
                                 n_boot=400, seed=7)
    width_once = once["auc_ci_high"] - once["auc_ci_low"]
    width_many = many["auc_ci_high"] - many["auc_ci_low"]
    assert width_many == pytest.approx(width_once, rel=1e-9)


def test_bootstrap_declines_when_the_auc_is_undefined():
    out = pair_bootstrap_auc_ci(np.ones(20, dtype=int), np.linspace(0, 1, 20), np.arange(20))
    assert out["auc_ci_low"] is None and out["auc_ci_high"] is None


def test_holdout_by_group_reports_counts_rates_and_auc_per_group():
    from beod.models import holdout_by_group
    panel = _panel(ENTRY_COHORTS_202601)
    group = pd.Series(np.where(panel["log_market_usd"] > 0, "positive_below_threshold", "zero_exports"),
                      index=panel.index)
    out = holdout_by_group(panel, "y", group, n_boot=200)
    assert out["status"] == "ok" and out["test_year"] == 2021 and out["train_years"] == "2017,2018"
    g = out["groups"]
    assert set(g) == {"positive_below_threshold", "zero_exports"}
    test = panel[panel["year"] == 2021]
    assert sum(v["rows"] for v in g.values()) == len(test)
    assert sum(v["events"] for v in g.values()) == int(test["y"].sum())
    assert sum(v["share_of_events"] for v in g.values()) == pytest.approx(1.0)
    for v in g.values():
        if v["auc"] is not None:
            assert v["auc_ci_low"] <= v["auc"] <= v["auc_ci_high"]


def test_config_excludes_destination_gravity_from_the_persistence_equation():
    from beod.config import load_config
    from beod.models import FEATURE_BLOCKS
    cfg = load_config(Path(__file__).resolve().parents[1] / "config" / "build.yml")
    assert sorted(cfg["validation"]["selection_exclusion"]) == sorted(FEATURE_BLOCKS["destination_gravity"])


def test_holdout_reports_a_lift_interval_from_the_same_resamples():
    panel = _panel(ENTRY_COHORTS_202601)
    rep = rolling_temporal_validation(panel, "y")[0]
    assert rep.top_5pct_lift_ci_low is not None and rep.top_5pct_lift_ci_high is not None
    assert rep.top_5pct_lift_ci_low <= rep.top_5pct_lift <= rep.top_5pct_lift_ci_high
