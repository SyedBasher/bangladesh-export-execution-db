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
resolved by the test cohort's feature year.

- **Entry model:** exactly one out-of-time holdout is possible. It trains on 2017-2018 and
  tests on 2021. One test year cannot show year-to-year variation, so the holdout AUC is
  reported with a bootstrap confidence interval resampled by `hs6 x destination` pair,
  which covers sampling error within that year only.
- **Persistence model:** its features are observed the year before entry, so the same rule
  costs one more year and no out-of-time holdout is possible on four cohorts. As the code
  stands the build stops at this step with "Insufficient cohort variation". How to treat
  the persistence model is an open decision for the owner, not something the build should
  settle silently.

### Fixes and changes

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | Added `openpyxl` to `requirements.txt` and `pyproject.toml`; preflight now checks `openpyxl` and `scipy`. | Missing dependency: one test failed on a clean install and the v0.3 stage would have failed writing the firm workbook. | `tests/test_enrichment_and_value_capture.py::test_workbook_is_generated_with_every_sheet` (already existed; it was the failing test). |
| 2026-12-11 | Validation embargo is now derived from `outcome_horizon_years` (`required_embargo_years` in `src/beod/models.py`) instead of the free config value `embargo_years: 3`. Entry: horizon - 1 = 2. Persistence: one more, because its features precede the entry year. The build refuses a config that still sets `embargo_years`. | Owner's decision. The previous value was one year stricter than the no-leakage condition requires, and with five cohorts it made the validation impossible: the build would have stopped with "Insufficient cohort variation". | Seven tests in `tests/test_model_integrity.py`, including the rule, the real cohort shape, and a check that one year less leaks. |
| 2026-12-11 | Every holdout AUC now carries a pair-clustered bootstrap interval (`auc_ci_low`, `auc_ci_high`); the validation report gains a `cohort_limit` statement built from the panel. | Owner's decision: with one test year, the interval is the only statement of the holdout's sampling error. | Three tests in `tests/test_model_integrity.py`. |
| 2026-12-11 | `.gitignore` now ignores everything under `data/private/` except its README. | The old rule covered only `data/private/*.parquet`, so `data/private/firm_matches/` and `data/private/tariffs/` would have been committed to a public repository. | Not a code path; checked with `git check-ignore`. |
| 2026-12-11 | Removed `data/private/tariffs/` as shipped in the v0.2.3 archive (never committed). | It held test-fixture tariff rates labelled as observed official data. | — |
| 2026-12-11 | Removed `PATCH_NOTES.md`, `PATCH_NOTES_v0.1.2.md`, `PATCH_NOTES_v0.1.3.md`, `PATCH_NOTES_v0.1.3a.md` after folding their content into `CHANGELOG.md` (v0.1.3a had no changelog entry; v0.1.1 and v0.1.2 were thinner than the notes). | Superseded. | — |
