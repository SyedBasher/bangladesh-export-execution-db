import numpy as np
import pandas as pd
import pytest
from scipy.optimize import approx_fprime
from scipy.stats import multivariate_normal

from beod.selection import (
    bivariate_normal_cdf, heckman_probit_nll, estimate_selection,
)
from beod.models import FEATURES, FEATURE_BLOCKS, feature_ablation


def test_bivariate_cdf_matches_scipy():
    rng = np.random.default_rng(0)
    for rho in (-0.7, -0.2, 0.0, 0.35, 0.8):
        a, b = rng.normal(size=5), rng.normal(size=5)
        mine = bivariate_normal_cdf(a, b, rho)
        ref = np.array([
            multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]]).cdf([ai, bi])
            for ai, bi in zip(a, b)
        ])
        assert np.abs(mine - ref).max() < 1e-10


def test_analytic_gradient_matches_finite_differences():
    rng = np.random.default_rng(5)
    n = 500
    xs = np.column_stack([np.ones(n), rng.normal(size=(n, 3))])
    xo = np.column_stack([np.ones(n), rng.normal(size=(n, 2))])
    d = (xs @ np.array([0.3, 0.9, 0.5, 0.1]) + rng.normal(size=n) > 0).astype(int)
    y = np.where(d == 1, (xo @ np.array([-0.2, 0.6, -0.7]) + rng.normal(size=n) > 0).astype(float), np.nan)
    obs = d == 1
    f = lambda t: heckman_probit_nll(t, xs, d, y, obs, xo)[0]
    g = lambda t: heckman_probit_nll(t, xs, d, y, obs, xo)[1]
    for _ in range(3):
        t0 = rng.normal(scale=0.4, size=xs.shape[1] + xo.shape[1] + 1)
        num = approx_fprime(t0, f, 1e-6)
        rel = np.abs(num - g(t0)).max() / max(1.0, np.abs(num).max())
        assert rel < 1e-5


def _simulate(true_rho, n=40_000, seed=1):
    r = np.random.default_rng(seed)
    x = r.normal(size=(n, 3))
    u = r.multivariate_normal([0, 0], [[1, true_rho], [true_rho, 1]], size=n)
    d = (0.30 + x @ np.array([0.9, 0.5, 0.0]) + u[:, 0] > 0).astype(int)
    y = np.where(d == 1, (-0.20 + x @ np.array([0.6, 0.0, -0.7]) + u[:, 1] > 0).astype(float), np.nan)
    return pd.DataFrame({'x1': x[:, 0], 'x2': x[:, 1], 'x3': x[:, 2],
                         'entered_at_y': d, 'persisted': y})


def test_recovers_a_known_positive_rho():
    df = _simulate(0.5)
    rep = estimate_selection(df, ['x1', 'x2'], ['x1', 'x3'], max_ml_rows=len(df))
    assert rep.rho == pytest.approx(0.5, abs=0.06)
    assert rep.wald_p_value_rho_zero < 0.01
    assert rep.exclusion_restriction == ['x2']


def test_recovers_a_known_negative_rho():
    df = _simulate(-0.4)
    rep = estimate_selection(df, ['x1', 'x2'], ['x1', 'x3'], max_ml_rows=len(df))
    assert rep.rho == pytest.approx(-0.4, abs=0.06)
    assert rep.wald_p_value_rho_zero < 0.01


def test_no_false_positive_when_rho_is_zero():
    df = _simulate(0.0)
    rep = estimate_selection(df, ['x1', 'x2'], ['x1', 'x3'], max_ml_rows=len(df))
    assert abs(rep.rho) < 0.10
    assert rep.wald_p_value_rho_zero > 0.01


def test_missing_exclusion_restriction_is_flagged_in_the_report():
    """Identification off functional form alone must be stated, not left for the reader."""
    df = _simulate(0.0)
    rep = estimate_selection(df, ['x1', 'x2', 'x3'], max_ml_rows=len(df))
    assert rep.exclusion_restriction == []
    assert 'No exclusion restriction' in rep.identification


def _ablation_panel(n_per_year=500, seed=3):
    rng = np.random.default_rng(seed)
    frames = []
    for year in range(2012, 2023):
        n = n_per_year
        dest = rng.normal(size=n)
        rest = {f: rng.normal(size=n) for f in FEATURES}
        # The destination block carries all the signal by construction.
        rest['destination_familiarity'] = dest
        rest['log_destination_exports_usd'] = dest + rng.normal(scale=0.3, size=n)
        frames.append(pd.DataFrame({
            'year': year,
            'hs6': [f'{i%40:06d}' for i in range(n)],
            'destination_code': [i % 15 for i in range(n)],
            **rest,
            'y': (dest + rng.normal(scale=0.5, size=n) > 0.5).astype(int),
        }))
    return pd.concat(frames, ignore_index=True)


def test_ablation_identifies_which_block_carries_the_signal():
    panel = _ablation_panel()
    out = feature_ablation(panel, 'y', embargo_years=3)
    assert out['status'] == 'ok'
    share = out['block_only_share_of_full_lift']
    assert share['destination_gravity'] > 0.8
    assert share['destination_gravity'] > share['product_capability']
    # Dropping the block that carries the signal should cost more than dropping the others.
    loo = out['leave_one_out_auc']
    assert loo['destination_gravity'] < loo['product_capability']


def test_ablation_reports_insufficient_cohorts_rather_than_failing():
    panel = _ablation_panel()
    panel = panel[panel['year'] < 2015]
    assert feature_ablation(panel, 'y', embargo_years=3)['status'] == 'insufficient_cohorts'


# --- Choice-based sampling, weights, and the reporting of weak identification -----------

from beod.selection import bivariate_probit  # noqa: E402


def _rare_selection(true_rho, n, seed):
    """Entry rate about 3%, like the real panel's rare entry, with x2 only in selection."""
    r = np.random.default_rng(seed)
    x = r.normal(size=(n, 3))
    u = r.multivariate_normal([0, 0], [[1, true_rho], [true_rho, 1]], size=n)
    d = (-2.3 + x @ np.array([0.6, 0.4, 0.0]) + u[:, 0] > 0).astype(int)
    y = np.where(d == 1, (-0.2 + x @ np.array([0.6, 0.0, -0.7]) + u[:, 1] > 0).astype(float), np.nan)
    return pd.DataFrame({'x1': x[:, 0], 'x2': x[:, 1], 'x3': x[:, 2],
                         'entered_at_y': d, 'persisted': y})


def test_weighted_gradient_matches_finite_differences():
    rng = np.random.default_rng(8)
    n = 400
    xs = np.column_stack([np.ones(n), rng.normal(size=(n, 2))])
    xo = np.column_stack([np.ones(n), rng.normal(size=(n, 2))])
    d = (xs @ np.array([0.1, 0.8, 0.4]) + rng.normal(size=n) > 0).astype(int)
    y = np.where(d == 1, (xo @ np.array([0.2, 0.5, -0.6]) + rng.normal(size=n) > 0).astype(float), np.nan)
    obs = d == 1
    w = np.where(obs, 1.0, 7.5)
    f = lambda t: heckman_probit_nll(t, xs, d, y, obs, xo, w)[0]
    g = lambda t: heckman_probit_nll(t, xs, d, y, obs, xo, w)[1]
    t0 = rng.normal(scale=0.4, size=xs.shape[1] + xo.shape[1] + 1)
    num = approx_fprime(t0, f, 1e-6)
    assert np.abs(num - g(t0)).max() / max(1.0, np.abs(num).max()) < 1e-5
    # Unit weights reproduce the unweighted likelihood exactly.
    unweighted = heckman_probit_nll(t0, xs, d, y, obs, xo)[0]
    assert heckman_probit_nll(t0, xs, d, y, obs, xo, np.ones(n))[0] == pytest.approx(unweighted)


def test_weighted_subsample_tracks_the_full_frame():
    df = _rare_selection(0.5, n=150_000, seed=1)
    _, full = bivariate_probit(df, ['x1', 'x2'], ['x1', 'x3'], max_rows=None)
    _, wtd = bivariate_probit(df, ['x1', 'x2'], ['x1', 'x3'], max_rows=30_000, weighted=True)
    assert full['design'] == 'full_frame'
    assert wtd['design'] == 'weighted_subsample'
    n_rest = int(df['entered_at_y'].eq(0).sum())
    assert wtd['nonentrant_weight'] == pytest.approx(n_rest / wtd['nonentrants_used'])
    assert wtd['rho'] == pytest.approx(full['rho'], abs=0.03)


def test_report_headline_is_full_frame_and_rho_is_labelled_weak_without_exclusion():
    df = _rare_selection(0.0, n=60_000, seed=4)
    rep = estimate_selection(df, ['x1', 'x2', 'x3'], max_ml_rows=20_000)
    assert rep.estimation_frame == 'full_frame'
    assert rep.ml_sample_rows == len(df)
    assert set(rep.alternative_estimates) == {'weighted_subsample', 'unweighted_subsample'}
    assert rep.identification_strength.startswith('weak')
    assert 'weakly identified' in rep.interpretation
    # Inference is the sandwich Wald test; the likelihood-ratio statistic carries no p-value.
    assert rep.headline_inference.startswith('Wald test of rho = 0')
    assert not hasattr(rep, 'lr_p_value_rho_zero')
    # A weakly identified rho must not be presented as licence to use corrected coefficients.
    assert 'Use the corrected coefficients' not in rep.interpretation


def test_report_with_exclusion_is_not_labelled_weak():
    df = _rare_selection(0.5, n=60_000, seed=5)
    rep = estimate_selection(df, ['x1', 'x2'], ['x1', 'x3'], max_ml_rows=None)
    assert rep.identification_strength == 'conditional on the exclusion restriction'
    assert rep.alternative_estimates == {}


# --- Pair-clustered inference, the offset sensitivity, and the wording of the report -----

from beod.selection import (  # noqa: E402
    heckman_probit_scores, clustered_covariance, offset_sensitivity, DURABLE_ENTRY_SCORE_BASIS,
)


def test_scores_sum_to_the_gradient_with_weights_and_an_offset():
    rng = np.random.default_rng(11)
    n = 400
    xs = np.column_stack([np.ones(n), rng.normal(size=(n, 2))])
    xo = np.column_stack([np.ones(n), rng.normal(size=(n, 2))])
    d = (xs @ np.array([0.1, 0.8, 0.4]) + rng.normal(size=n) > 0).astype(int)
    y = np.where(d == 1, (xo @ np.array([0.2, 0.5, -0.6]) + rng.normal(size=n) > 0).astype(float), np.nan)
    obs = d == 1
    w = np.where(obs, 1.0, 3.0)
    off = rng.normal(scale=0.3, size=n)
    t0 = rng.normal(scale=0.4, size=xs.shape[1] + xo.shape[1] + 1)
    nll, grad = heckman_probit_nll(t0, xs, d, y, obs, xo, w, off)
    scores = heckman_probit_scores(t0, xs, d, y, obs, xo, w, off)
    assert scores.shape == (n, len(t0))
    assert np.allclose(scores.sum(axis=0), -grad, rtol=1e-10, atol=1e-10)
    # The offset is part of the outcome index: the gradient still matches finite differences.
    f = lambda t: heckman_probit_nll(t, xs, d, y, obs, xo, w, off)[0]
    num = approx_fprime(t0, f, 1e-6)
    assert np.abs(num - grad).max() / max(1.0, np.abs(num).max()) < 1e-5
    # A zero offset changes nothing.
    assert heckman_probit_nll(t0, xs, d, y, obs, xo, w, np.zeros(n))[0] == pytest.approx(
        heckman_probit_nll(t0, xs, d, y, obs, xo, w)[0])


def test_clustering_by_pair_does_not_count_repeated_pairs_as_independent():
    """Four identical copies of each pair carry the information of one copy.

    Clustered by pair, the standard error of rho on the stacked frame must equal the
    standard error on a single copy; treating the rows as independent would halve it.
    """
    df = _simulate(0.4, n=6_000, seed=2)
    df['hs6'] = [f'{i:06d}' for i in range(len(df))]
    df['destination_code'] = 1
    stacked = pd.concat([df] * 4, ignore_index=True)
    _, one = bivariate_probit(df, ['x1', 'x2'], ['x1', 'x3'])
    _, by_pair = bivariate_probit(stacked, ['x1', 'x2'], ['x1', 'x3'])
    _, by_row = bivariate_probit(stacked, ['x1', 'x2'], ['x1', 'x3'], cluster_cols=None)
    assert by_pair['n_clusters'] == len(df) and by_row['n_clusters'] == len(stacked)
    assert 'clustered by hs6 x destination_code' in by_pair['inference_method']
    assert by_pair['rho'] == pytest.approx(one['rho'], abs=1e-4)
    assert by_pair['rho_se_clustered'] == pytest.approx(one['rho_se_clustered'], rel=0.01)
    assert by_row['rho_se_clustered'] == pytest.approx(one['rho_se_clustered'] / 2, rel=0.01)
    assert by_pair['rho_ci_low'] < by_pair['rho'] < by_pair['rho_ci_high']


def _direct_effect_panel(direct, n=60_000, seed=6):
    """True rho is zero; x2 shifts entry and also has a direct effect on persistence."""
    r = np.random.default_rng(seed)
    x = r.normal(size=(n, 3))
    u = r.normal(size=(n, 2))
    d = (0.30 + x @ np.array([0.9, 0.5, 0.0]) + u[:, 0] > 0).astype(int)
    y = np.where(d == 1, (-0.20 + x @ np.array([0.6, direct, -0.7]) + u[:, 1] > 0).astype(float), np.nan)
    return pd.DataFrame({'x1': x[:, 0], 'x2': x[:, 1], 'x3': x[:, 2],
                         'entered_at_y': d, 'persisted': y})


def test_a_violated_exclusion_shows_up_as_negative_rho_and_the_offset_finds_it():
    """The threat the report describes, reproduced on data where the truth is known.

    There is no selection (true rho = 0), but the excluded variable raises persistence
    directly by 0.3. With it wrongly excluded the estimator returns a negative rho. The
    sensitivity analysis must bring rho back to zero at a direct effect of about 0.3, and
    report the entry coefficient of about 0.5 for scale.
    """
    df = _direct_effect_panel(0.3)
    rep = estimate_selection(df, ['x1', 'x2'], ['x1', 'x3'], max_ml_rows=None,
                             run_offset_sensitivity=True)
    assert rep.rho < -0.15
    sens = rep.offset_sensitivity
    assert sens['status'] == 'ok'
    assert sens['entry_coefficient_on_gravity_index'] == pytest.approx(0.5, abs=0.05)
    assert sens['direct_effect_at_rho_zero'] == pytest.approx(0.3, abs=0.06)
    assert sens['direct_effect_at_rho_zero_as_multiple_of_entry_coefficient'] == pytest.approx(0.6, abs=0.15)
    assert sens['grid'][0]['direct_effect'] == 0.0
    assert sens['grid'][0]['rho'] == pytest.approx(rep.rho, abs=1e-3)
    # Up to the point where rho changes sign, a larger assumed direct effect raises rho.
    # (Far beyond the true effect the imposed model is badly wrong and rho need not keep
    # rising, so the claim is made only for the range that brackets the crossing.)
    rhos = [g['rho'] for g in sens['grid']]
    first_positive = next(i for i, r in enumerate(rhos) if r > 0)
    assert rhos[:first_positive + 1] == sorted(rhos[:first_positive + 1])
    # The likelihood is higher near the true direct effect than at zero.
    assert max(g['log_likelihood'] for g in sens['grid']) > sens['grid'][0]['log_likelihood']
    assert rep.exclusion_entry_coefficients['x2']['coefficient_per_sd'] == pytest.approx(0.5, abs=0.05)
    assert rep.exclusion_entry_coefficients['x2']['se_clustered'] > 0


def test_offset_sensitivity_is_off_by_default_and_absent_without_an_exclusion():
    df = _simulate(0.0, n=20_000)
    assert estimate_selection(df, ['x1', 'x2'], ['x1', 'x3'], max_ml_rows=None).offset_sensitivity is None
    rep = estimate_selection(df, ['x1', 'x2', 'x3'], max_ml_rows=None, run_offset_sensitivity=True)
    assert rep.offset_sensitivity is None and rep.exclusion_entry_coefficients == {}


def test_report_states_rho_as_conditional_and_never_as_a_finding():
    df = _direct_effect_panel(0.3, n=40_000)
    rep = estimate_selection(df, ['x1', 'x2'], ['x1', 'x3'], max_ml_rows=None,
                             run_offset_sensitivity=True)
    text = rep.interpretation
    assert 'holds only under the exclusion restriction' in text
    assert 'absorbed as a negative rho' in text
    assert 'persistence among entrants rises with the entry index' in text
    assert 'not to be read as a finding' in text
    for banned in ('rejects rho = 0', 'is biased downward', 'is biased upward',
                   'selection is present', 'evidence of selection'):
        assert banned not in text.replace('that selection is present or absent', '')
    assert rep.durable_entry_score_basis == DURABLE_ENTRY_SCORE_BASIS
    assert rep.durable_entry_score_basis.startswith('uncorrected')
