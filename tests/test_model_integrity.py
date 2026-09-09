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
