# Build status

Schema target: **v0.1.5 QA build**.

The production pipeline is operational and v0.1.2 passed formal QA. v0.1.3 added economic-content safeguards identified during audit of the real screening samples: five-year capability persistence, product imports and import-dominance diagnostics, coarse production archetypes, and stricter semantics for established/emerging market-gap screens.

v0.1.4 is a correctness release covering the predictive layer rather than the screening content. It aligns the growth feature between fitting and scoring, embargoes the rolling validation by the full outcome horizon, adds a pair-blocked split, and filters micro-reporters out of complexity estimation. The published entry and persistence figures from earlier builds were produced under the pre-embargo design and should be regarded as superseded rather than merely revised; the QA thresholds in `config/build.yml` were set against those runs and need re-calibration against the first v0.1.4 build.

This remains a QA/research build. It should not yet be presented as a public ranked list of Bangladesh export opportunities.

v0.1.5 continues the correctness work. Thresholds and growth are now expressed in base-year
prices, persistence is measured over the same window as entry, the correlation between the
entry and persistence errors is estimated rather than assumed to be zero, and each release
reports how much of the model's discrimination survives when the destination-level features
are removed. Because the outcome definition and the thresholds have changed, entry and
persistence figures from v0.1.4 and earlier are superseded rather than revised, and the QA
thresholds in `config/build.yml` still need re-calibrating against the first clean run.

## First production build on BACI 202601 — log

Status: **in progress.** No real-data output exists yet. Nothing below is a result; it is
the record of what was changed to make the first build possible, and why.

### Known limit: five cohorts

BACI 202601 covers 2012-2024. With a five-year growth lookback and a three-year outcome
window, only five entry cohorts (2017-2021) and four persistence cohorts (2018-2021) can
be formed. The rule for the validation split is that every training label must have
resolved by the forecast date, which is the panel's cohort year: the feature year for
entry, the entry year for persistence (a pair cannot be known to be a fresh entrant before
it enters). In cohort years that is an embargo of horizon - 1 = 2 for both models.

- **Entry model:** exactly one out-of-time holdout is possible. It trains on 2017-2018 and
  tests on 2021. One test year cannot show year-to-year variation, so the holdout AUC is
  reported with a bootstrap confidence interval resampled by `hs6 x destination` pair,
  which covers sampling error within that year only.
- **Persistence model:** one out-of-time test is possible, on a single training cohort:
  train on 2018 entrants, test on 2021 entrants. It is labelled "out-of-time test on one
  training cohort" in the validation report and carries its bootstrap interval. The
  pair-blocked holdout is reported alongside with its own interval. The final model used
  for scoring, the selection correlation `rho` and the durable-entry score are fitted on
  all four cohorts (2018-2021). The persistence QA gate is applied unchanged to the
  one-cohort test; if it fails, it fails.
- The feature ablation for persistence uses the same one-training-cohort split, so it stays
  comparable with the headline persistence figure.

### Fixes and changes

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | Added `openpyxl` to `requirements.txt` and `pyproject.toml`; preflight now checks `openpyxl` and `scipy`. | Missing dependency: one test failed on a clean install and the v0.3 stage would have failed writing the firm workbook. | `tests/test_enrichment_and_value_capture.py::test_workbook_is_generated_with_every_sheet` (already existed; it was the failing test). |
| 2026-12-11 | Validation embargo is now derived from `outcome_horizon_years` (`required_embargo_years` in `src/beod/models.py`) instead of the free config value `embargo_years: 3`. Embargo = horizon - 1 = 2 for both models, counted in cohort years (feature year for entry, entry year for persistence). The build refuses a config that still sets `embargo_years`. | Owner's decision. The previous value was one year stricter than the no-leakage condition requires, and with five cohorts it made the validation impossible: the build would have stopped with "Insufficient cohort variation". | Tests in `tests/test_model_integrity.py`: the rule, the real entry cohort shape, a check that one year less leaks, and that the config carries no free embargo. |
| 2026-12-11 | Persistence validation allows a single training cohort (train 2018, test 2021), labelled as such; the final persistence model is fitted on all four cohorts; the ablation for persistence uses the same split. Two training cohorts remain the default everywhere else. | Owner's decision, after correcting the rule: the forecast date for persistence is the entry year, so the earlier extra year of embargo was not needed, and four cohorts allow exactly one test. | Four tests in `tests/test_model_integrity.py`: the single-cohort split, that the final fit sees all four cohorts and the pair-blocked interval is reported, that two cohorts remain the default, and the ablation. |
| 2026-12-11 | Every holdout AUC now carries a pair-clustered bootstrap interval (`auc_ci_low`, `auc_ci_high`); the validation report gains a `cohort_limit` statement built from the panel. | Owner's decision: with one test year, the interval is the only statement of the holdout's sampling error. | Three tests in `tests/test_model_integrity.py`. |
| 2026-12-11 | `.gitignore` now ignores everything under `data/private/` except its README. | The old rule covered only `data/private/*.parquet`, so `data/private/firm_matches/` and `data/private/tariffs/` would have been committed to a public repository. | Not a code path; checked with `git check-ignore`. |
| 2026-12-11 | Removed `data/private/tariffs/` as shipped in the v0.2.3 archive (never committed). | It held test-fixture tariff rates labelled as observed official data. | — |
| 2026-12-11 | Removed `PATCH_NOTES.md`, `PATCH_NOTES_v0.1.2.md`, `PATCH_NOTES_v0.1.3.md`, `PATCH_NOTES_v0.1.3a.md` after folding their content into `CHANGELOG.md` (v0.1.3a had no changelog entry; v0.1.1 and v0.1.2 were thinner than the notes). | Superseded. | — |

### Run 1 — 2026-12-10 19:11 UTC (log: `logs/build_20261210T191112Z.log`)

Run with `run_local_build.py --from core` after the test stage passed (133 tests) in the
preceding, stopped run. The BACI archive downloaded from CEPII without refusal.

| Stage | Result | Time |
|---|---|---|
| core | ok | 21.0 min |
| v02 | ok | 0.8 min |
| v03 | ok | 0.1 min |
| v04 | exited 1: no `data/external/value_capture_priors.csv`, which is expected; optional stage | 0.0 min |
| qa | ok, `qa_pass: true`, two warnings | 0.0 min |
| manifest | ok | 0.0 min |

No stage failed for a code reason, so no fix was needed during the run. The output has not
yet been checked as economics; that is the next step, and nothing is published until it is.

## Phase 3 — checks of the first build, and the fixes they led to

Every diagnostic script and its output is in `logs/phase3/` (local, not committed).

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | Selection model fitted on the full selection frame (661,684 rows) by default. A weighted subsample (inverse sampling rate) and the old unweighted subsample are reported alongside. LR test of rho = 0 is the headline inference; Wald SE kept but marked not for inference; rho labelled weakly identified without an exclusion restriction. | The old design subsampled non-entrants without weights (choice-based sampling). It made rho look significant: LR p = 0.035 unweighted against p = 0.121 on the full frame. | 4 tests in `tests/test_selection_and_ablation.py`. |
| 2026-12-11 | BACI code 490 ("Other Asia, nes", ISO S19) mapped to ISO3 `TWN`. | Its imports track the WTO's Chinese Taipei series within 3-6% in 2013-2021. 2012 is contaminated by about USD 277bn of Saudi and UAE crude assigned to 490; documented in `docs/data_dictionary.md`. | Assertion added to `tests/test_pipeline_smoke.py::test_mini_pipeline`. |
| 2026-12-11 | QA reads the attractiveness components from the private snapshot, and warns if the weight-sensitivity check cannot run. | The check had silently returned `components_missing` because the components are, correctly, not public. | `tests/test_pipeline_smoke.py::test_qa_reads_attractiveness_components_from_the_private_snapshot`. |
| 2026-12-11 | Training panels sorted on `year, hs6, destination_code`. | DuckDB row order changes between runs; the calibrated models assign folds by row position, so identical data gave different results (persistence calibration intercept 0.64 vs 0.67). After the fix the two builds' panels give identical holdout results. | `tests/test_training.py::test_panels_come_back_in_a_fixed_key_order`. |
| 2026-12-11 | `.gitignore` excludes `data/public/*.dta, *.duckdb, *.parquet, *.csv.gz`. | They go out as GitHub Release assets; the screening `.dta` is 132 MB, over GitHub's 100 MB file limit. | Checked with `git check-ignore`. |

Runs: `logs/build_20261210T194915Z.log` (after the first four fixes) and
`logs/build_20261210T200243Z.log` (after the ordering fix; this is the current output).
All required stages passed in both; QA passed with one warning, the persistence calibration
intercept of 0.64.

Remaining reproducibility limit: DuckDB sums in parallel, so aggregates can differ between
runs in the last floating-point bits (at most 4e-11 relative in the panels). This did not
change any reported figure once the panels were sorted.
