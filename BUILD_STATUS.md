# Build status

## Current status (2026-12-11, release v0.3.0) — read this first

- **Release v0.3.0 is published** (2026-12-11, 09:15 UTC): tag `v0.3.0` on `38dbdf5`, 10
  assets, the free tier only: 25-row previews of each screening class, the complexity
  tables, the open analytical extract, the manifest and `SHA256SUMS`. The full tables are
  subscriber files (`proposals/subscription_tiers.md`). `main` is merged and the live site
  shows v0.3.0. See "Publication, merge and checks" at the end of this file.
- **Build:** the full build on BACI 202601 passes QA with one warning (persistence
  calibration intercept 0.63). It runs on GitHub's standard runner in about 15-19 minutes,
  including on `main`.
- **Licence:** CC BY 4.0 for the free tier and the extract, EPB seed excluded; settled by
  the owner on 2026-12-11. Subscriber terms are a draft (`proposals/subscriber_terms.md`).
- **Tariff layer:** pilot, `pilot_unreconciled`; not released
  (`proposals/tariff_next_round.md`).
- **Still open (next round):** extended gravity as the exclusion restriction (selection
  correction of the durable-entry score waits on it); the nominal active-product floor;
  entry calibration under the floor rule; the persistence calibration warning.
- **BACI is pinned to 202601**; see "BACI version is pinned" below for every place to update.

The sections below are a dated log. Text written before the first production build, or
before a later decision, is kept as written and labelled as superseded.

## Earlier handoff (written before Phase 4; superseded by "Current status" above)

**Where things stand.** Phases 1-3 of the first production build are done, on local branch
`apply-v0.2.3` (nothing pushed). The owner's decisions on the five open proposals were
applied on 2026-12-11 and the build was rerun; see "Phase 3, third round" at the end of
this file for what changed and the before/after figures. The full build on BACI 202601
runs and passes QA; the current output is from `logs/build_20261211T000649Z.log`. 152 tests pass. Data
outputs in `data/public/`, `data/private/` and `models/` are local and not committed.
Phase 3 diagnostics and their outputs are in `logs/phase3/` (local, not committed).

**One file needs regenerating before Phase 5.** `data/private/product_market_latest.parquet`
currently lacks the entry, persistence and durable-entry columns. A second, confirming
rebuild (`logs/build_20261211T002913Z.log`) was stopped by the system for low memory during
the core stage, after it had rewritten that file's first draft and before it scored it.
Every other output (models, both reports, all public files, `product_market_v02.parquet`)
is from the complete run. The stopped run would have changed no figure, only the wording
of one sentence in the report for the model without the exclusion (it now warns that the
Wald interval is unreliable there). To repair: `run_local_build.py --from core`, about
20 minutes, with other heavy jobs closed.

**Selection is not a finding.** `rho` = -0.51 holds only under the destination-gravity
exclusion, and a direct effect of gravity on persistence about half the size of its effect
on entry brings it to zero. Do not describe selection as present or absent anywhere until
the owner has reviewed the sensitivity analysis. The durable-entry score is uncorrected
and labelled so.

**Phase 4 starts here: the tariff layer pilot.** Nothing in Phase 4 has been run. Before
running anything, re-read the tariff findings from the Phase 1 review (below, "Tariff
engine: known defects"), because several of them bear directly on the pilot's output.
Then:

1. `.venv\Scripts\python.exe scripts/fetch_tariffs.py --dry-run`, then without
   `--dry-run`, for the seven pilot products in `config/tariffs.yml`.
2. Tell the owner exactly which TARIC extract to download and where to save it
   (`data/external/tariffs/`), then run `scripts/normalise_tariff_extract.py` and the
   reconciliation gate (`scripts/build_tariffs_pilot.py --reconcile ...`).
3. If the extract cannot be obtained, leave the layer marked pilot and unreconciled.
   Never present unreconciled rates as observed; never fall back from a missing
   preferential rate to MFN.

**Tariff engine: known defects found in the Phase 1 review (fixed 2026-12-11; see "Phase 4" at the end of this file).**
- Compound duties pass as ad valorem (`src/beod/tariffs/duty.py`): `12.8 % + 176.8 EUR DTN`
  parses as 12.8, breaking the "specific duties are refused" rule.
- With no eligibility file, a preferential rate keeps its value with status
  `scheme_eligibility_unverified` instead of being blanked (`indicators.py`); with a file
  that has no match the reason is lost.
- Nothing changes a rate's status after reconciliation, so unreconciled rates stay
  `observed`; outputs are written before the gate runs (`build_tariffs_pilot.py`).
- `--live` queries only partner 000, so the gate compares zero rows; `--live` also ignores
  the fetch cache.
- On Windows the archived file's SHA-256 does not match the recorded one (text re-encoded,
  newlines converted) (`fetch.py`).
- `concordance_note` embeds a pandas Series repr; sector competitor sets are ignored.
- The synthetic fixture outputs shipped in the v0.2.3 zip were deleted; they carried
  fixture rates labelled `observed`.

**Decided and applied (2026-12-11).** Percentile floor (option C), wider import-dominance
flag, within-class public samples, selection inference and sensitivity. Details below.

**Still open.**
1. *Next round, not this one:* extended gravity (Morales, Sheu and Zahler 2019, "Extended
   gravity", Review of Economic Studies 86(6)) as a better-founded exclusion restriction.
   Correcting the durable-entry score for selection waits on it.
2. *The active-product floor is nominal.* The USD 100,000 floor behind `product_scale_pct`
   is applied as measured in the proposal, in current dollars, in every cohort and in the
   snapshot. The entry threshold, by contrast, is converted from base-year prices, and the
   price index moves between 85 and 112 over 2012-2024. Converting the floor too would be
   a one-line change but was not part of the decision.
3. *Entry calibration got worse under the floor rule* (intercept 0.25 to 0.40, Brier skill
   0.165 to 0.132) while ranking was nearly unchanged. Entry probabilities are private and
   the QA gate did not flag it, but it should be looked at before any probability is quoted.
4. *Phase 5 leftovers already known:* `release_manifest.json` records sizes but no hashes
   and says schema `v0.1.3`; the site still links to a non-existent
   `BEOED_Companion_Guide_v0.2.2.pdf`; the v0.2.3 version label says v0.2.2 throughout;
   the v0.4 stage reports `FAILED` when it is merely skipped for lack of priors;
   `.github/workflows/full_build.yml` publishing proposal. New: `.github/workflows/build.yml`
   and `release.yml` still name `data/public/beoed_public_sample.csv`, which is no longer
   written; `release.yml` would fail at the upload step. Left untouched for Phase 5.

---


## Status notes written before the first production build (superseded)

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

## Phase 3, second round — owner's decisions applied (2026-12-11)

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | Selection model: destination-gravity block excluded from the persistence equation, kept in the entry equation; the report also carries the same model without the exclusion. | Owner's decision (exclusion restriction). Without one, rho is identified by functional form only; simulation: true rho 0.5 estimated anywhere from -0.33 to 0.80 (`logs/phase3/sim_identification.out`). | `test_config_excludes_destination_gravity_from_the_persistence_equation`. |
| 2026-12-11 | Entry validation reports `holdout_by_prior_exports`: counts, entry rates and AUC with interval for pairs already exporting below the threshold and pairs starting from zero. | Owner's decision; no model change. | `test_holdout_by_group_reports_counts_rates_and_auc_per_group`. |
| 2026-12-11 | Pair-bootstrap interval for the top-5% lift, alongside the AUC interval. | Owner's decision: public materials report ranking metrics with intervals. | `test_holdout_reports_a_lift_interval_from_the_same_resamples`. |
| 2026-12-11 | Docs: entry defined as crossing the threshold; exclusion restriction with its justification, risk, both rho estimates and the simulation; persistence as ranking metrics only; BACI levels against WDI, with the garment-share and destination checks. | Owner's decisions. | — |

Run: `logs/build_20261210T233712Z.log`. All required stages passed; QA passed with one
warning (persistence calibration intercept 0.64). Key figures:

- Entry, out-of-time (train 2017-18, test 2021): AUC 0.923 [0.917, 0.930], top-5% lift
  13.51 [13.11, 13.87]. Pair-blocked: AUC 0.907 [0.898, 0.916], lift 12.25 [11.69, 12.81].
- Entry split, 2021 test cohort: already exporting below threshold 7.6% of rows, 73.6% of
  entries, AUC 0.802 [0.790, 0.814]; starting from zero 92.4% of rows, 26.4% of entries,
  AUC 0.837 [0.820, 0.854].
- Persistence, out-of-time on one training cohort (train 2018, test 2021): AUC 0.702
  [0.671, 0.733], lift 1.24 [0.96, 1.49]. The lift interval includes 1. Pair-blocked:
  AUC 0.690 [0.657, 0.724], lift 1.48 [1.12, 1.79].
- Selection, full frame: with the exclusion rho = -0.54, LR = 48.7, p < 0.001 (the LR
  p-value treats repeated pairs as independent). Without it rho = 0.85, LR = 2.4, p = 0.12.
- Public/private boundary: re-checked on all 18 public files; no private columns.

## Phase 3, third round — owner's decisions on the open proposals (2026-12-11)

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | Percentiles, option C as measured: `product_scale_pct` is 0 below the USD 100,000 active-product floor (`thresholds.active_product_min_usd`, now wired into the build) and ranked among active products above it; `product_breadth_pct` is 0 with no destinations and ranked among products with any. Applied identically in both training panels and the snapshot. | Owner's decision. 42% of products have zero Bangladesh exports, so any positive amount ranked high (cars at the 85th percentile of scale). | `test_products_below_the_active_floor_get_zero_scale`, `test_active_floor_is_configurable_and_the_same_in_training_and_snapshot`. |
| 2026-12-11 | `import_dominance_flag`: the USD 1m export floor is dropped. Flag = positive exports, imports at least USD 5m and at least five times exports. Informational in this release. | Owner's decision. Cars (imports 786 times exports) carried no flag. | `test_import_dominance_no_longer_needs_a_million_dollars_of_exports`. |
| 2026-12-11 | Public displays: no global ranked list. `beoed_public_sample.csv` is no longer written and a stale copy is deleted by the build. `beoed_public_screening_v02_sample.csv` is the single public sample, ranked within class only. `exploratory`, `excluded_regulated_product` and `latent_endowment_recycling_or_other_requires_validation` are in no sample (`UNRANKED_CLASSES`). The manifest lists the sample. | Owner's decision. | `test_public_sample_ranks_within_class_and_leaves_three_classes_out`, `test_no_global_ranked_sample_is_written`. |
| 2026-12-11 | Selection inference: the independence-based LR p-value is removed. `rho` now carries a Wald test and interval from a sandwich variance clustered by `hs6 x destination`, built from the analytic scores. The LR statistic stays as a description of fit. | Owner's decision. The same pair recurs across cohorts. | `test_scores_sum_to_the_gradient_with_weights_and_an_offset`, `test_clustering_by_pair_does_not_count_repeated_pairs_as_independent`. |
| 2026-12-11 | Selection sensitivity: gravity enters the persistence equation as a fixed offset over a grid of direct effects; `rho` is re-estimated at each and the direct effect at which it reaches zero is reported next to the gravity coefficient in the entry equation (`selection.offset_sensitivity`). | Owner's decision. | `test_a_violated_exclusion_shows_up_as_negative_rho_and_the_offset_finds_it`, `test_offset_sensitivity_is_off_by_default_and_absent_without_an_exclusion`. |
| 2026-12-11 | Interpretation text rewritten: `rho` is stated as conditional on the exclusion, with the direction of the main threat; no verdict on selection. The durable-entry score is labelled uncorrected (`durable_entry_score_basis` in the private snapshot and the report). | Owner's decision. | `test_report_states_rho_as_conditional_and_never_as_a_finding`. |

Two choices made in applying the decisions, for the owner to confirm or change:

- *One gravity index.* The exclusion covers two variables. The sensitivity analysis combines
  them into one index with their own entry-equation coefficients, scaled to unit standard
  deviation, so that there is a single direct effect to vary and a single entry coefficient
  to compare it with.
- *Positive exporters only.* The import-dominance flag requires exports above zero, as in
  the measured proposal. A product with no exports at all is not flagged.

Run: `logs/build_20261211T000649Z.log`. All required stages passed; QA passed with one warning
(persistence calibration intercept 0.63). Before is `logs/build_20261210T233712Z.log`.
The comparison is `logs/phase3/compare_before_after_optionC.out`.

| | Before | After |
|---|---|---|
| Entry, out-of-time AUC (train 2017-18, test 2021) | 0.923 [0.917, 0.930] | 0.921 [0.914, 0.927] |
| Entry, out-of-time top-5% lift | 13.51 [13.11, 13.87] | 13.21 [12.80, 13.60] |
| Entry, pair-blocked AUC | 0.907 [0.898, 0.916] | 0.906 [0.897, 0.915] |
| Entry, pair-blocked top-5% lift | 12.25 [11.69, 12.81] | 12.21 [11.66, 12.75] |
| Entry, calibration intercept / Brier skill | 0.251 / 0.165 | 0.400 / 0.132 |
| Entry split: already exporting below threshold, AUC | 0.802 [0.790, 0.814] | 0.791 [0.778, 0.802] |
| Entry split: starting from zero, AUC | 0.837 [0.820, 0.854] | 0.836 [0.817, 0.853] |
| Persistence, out-of-time AUC (train 2018, test 2021) | 0.702 [0.671, 0.733] | 0.695 [0.663, 0.728] |
| Persistence, out-of-time top-5% lift | 1.24 [0.96, 1.49] | 1.32 [0.99, 1.57] |
| Persistence, pair-blocked AUC | 0.690 [0.657, 0.724] | 0.690 [0.656, 0.724] |
| Persistence, pair-blocked top-5% lift | 1.48 [1.12, 1.79] | 1.48 [1.15, 1.78] |
| `rho`, with the gravity exclusion | -0.542 | -0.513 |
| pair-clustered 95% interval | not computed | [-0.628, -0.376] |
| LR statistic (descriptive) | 48.7 | 39.6 |
| `rho`, without the exclusion | 0.846 | 0.780 |
| LR statistic (descriptive) | 2.4 | 2.4 |

The entry split's shares are unchanged: pairs already exporting are 7.6% of rows and 73.6%
of entries (entry rate 12.82%); pairs starting from zero are 92.4% of rows and 26.4% of
entries (entry rate 0.38%). The persistence out-of-time lift interval still includes 1.

Selection sensitivity. The gravity index has a coefficient of 0.439 in the entry equation.
`rho` reaches zero at a direct effect on persistence of 0.237 per standard deviation of
the index, 0.54 times the entry coefficient. The interval for `rho` already includes zero
at 0.4 times. The log-likelihood is -20125.4 under the exclusion and -20123.2 where `rho`
is zero, so the data do not favour the exclusion. The full grid is in
`docs/methodology.md` section 7.

For the model without the exclusion the clustered Wald statistic (z = 9.9) and the LR
statistic (2.4) disagree sharply. That is a symptom of weak identification, and the Wald
interval for that model should not be used; the report says so.

Screening layer, before and after: 0 of 171,260 rows change screening class.
`import_dominance_flag` rows go from 5,717 to 51,784 (products 70 to 808);
`complexity_upgrade_flag` rows stay at 2,233 with none lost. `trade_familiarity_index`
moves by more than 10 points on 158,577 rows (median change -25.4). 3,934 of 4,914
products now have a scale percentile of 0. HS 870390: scale 0.847 to 0.235, experience
0.785 to 0.252, import-dominance flag now raised.

Public samples: `beoed_public_screening_v02_sample.csv` has 5,000 rows in seven classes
(established gap 1,708; emerging gap, adjacent downstream, adjacent process and existing
strength 714 each; recent export signal 418; RCA signal 18). 34,593 of 171,260 rows are
eligible for ranked lists. `beoed_public_sample.csv` no longer exists.

## Phase 4 — tariff engine fixes and the WITS fetch (2026-12-11)

Every new test is in `tests/test_tariff_defects.py`. Before the fixes 19 of its 22 tests
failed (`logs/phase4/defect_tests_before_fix.out`; the three that passed are guard cases the
old parser already handled). The observation-attribute test was added after the fetch and
failed before its fix. After all fixes the file has 23 tests, all passing
(`logs/phase4/defect_tests_after_fix.out`); full suite 175 passed.

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | `duty.py`: a duty is pure ad valorem only if it is a single percentage and nothing else. Monetary amounts are recognised whatever the unit notation (`176.8 EUR DTN`, `EUR 2.5 / kg`); TARIC agricultural components (`EA`, `ADSZ`, `ADFM` and variants) make a duty compound. | `12.8 % + 176.8 EUR DTN` parsed as 12.8 because `DTN` was not in the unit list. | `test_taric_compound_duties_are_refused`, `test_taric_specific_duties_are_specific`, `test_a_percentage_with_unexplained_text_is_not_pure_ad_valorem` |
| 2026-12-11 | `indicators.build_applicable_rates`: a preference whose eligibility is not evidenced gets no rate and status `scheme_eligibility_unverified`, with its scheme named, whether or not an eligibility file was supplied. | Without a file the rate was kept; with a file that had no match the row fell through to `no_observation` and the reason was lost. | `test_without_an_eligibility_file_a_preferential_rate_is_blanked`, `test_with_an_eligibility_file_that_has_no_match_the_reason_is_kept` |
| 2026-12-11 | `reconcile.label_reconciliation` and the pilot script: the gate runs before anything is written; every output row carries `reconciliation_status` (`reconciled` only if the gate passed and that row matched); the report carries `layer_status` (`pilot_unreconciled` unless the gate passed). The BGD applicable rates are now written too (`tariff_applicable_bgd.parquet`). `applicable_status` is unchanged. | Unreconciled rates were written, labelled `observed`, before the gate ran. | `test_without_a_gate_no_rate_is_labelled_reconciled`, `test_a_failed_gate_leaves_every_rate_unreconciled`, `test_a_passed_gate_reconciles_only_the_rows_it_compared`, `test_pilot_outputs_carry_the_reconciliation_label_and_layer_status` |
| 2026-12-11 | Pilot `--live` reads the archive written by `fetch_tariffs.py` (`--cache`) and makes no request; the report states whether any preferential leg exists (`preferential_leg`). | `--live` re-queried WITS, bypassing the cache and its hashes. It queries partner 000 only, so the gate compares zero rows; that is now stated in the report rather than left to be discovered. Getting a preferential leg is a design question for the owner. | `test_live_mode_reads_the_fetch_cache_and_makes_no_request`, `test_live_mode_reports_why_nothing_could_be_reconciled` |
| 2026-12-11 | Fixture mode writes to `data/private/tariffs_fixture/` by default, never to `data/private/tariffs/`. | Running the pilot without arguments would have recreated the deleted fixture outputs (fixture rates labelled `observed`) in the real output folder. | `test_fixture_mode_never_writes_to_the_real_output_folder` |
| 2026-12-11 | `fetch.py`: archives the response bytes untouched and hashes those bytes; `parse_cached` refuses a file whose hash no longer matches. | On Windows the text was re-encoded and newlines converted, so the archived file did not match its recorded SHA-256. | `test_archived_file_hash_matches_the_manifest_byte_for_byte` |
| 2026-12-11 | `concordance.py`: the note names the row's nomenclature. Pilot: competitor gaps kept only against the product's sector set (`restrict_to_competitor_sets`, `competitor_sets_by_hs6`). | The note embedded a pandas Series repr; every product was compared with the union of all competitor sets. | `test_concordance_note_names_the_nomenclature_not_a_pandas_repr`, `test_gaps_are_kept_only_for_the_products_own_competitor_set`, `test_pilot_maps_each_product_to_its_sector_competitors` |
| 2026-12-11 | `sources.parse_wits_sdmx` reads attributes attached to each observation as well as to the series. A real response is now a fixture (`tests/fixtures/wits_trains_live_918_610910.xml`). | Found on the first real fetch: the live service puts `TARIFFTYPE`, `NOMENCODE` and line counts on each observation, so all 175 rows parsed as regime `UNKNOWN` and would have been dropped. | `test_parser_reads_attributes_attached_to_each_observation` |

**Fetch.** `fetch_tariffs.py` plan: 35 requests (7 products x 5 markets, partner 000,
2018-2022), `logs/phase4/fetch_dry_run.out`. Run 2026-12-11 with a generic User-Agent
(the repository default carries a personal contact address; not sent pending the owner's
decision): 35 of 35 returned 200, 177,306 bytes archived, 35 distinct hashes
(`logs/phase4/fetch_run.out`). Parsed: 175 rows, all MFN, all `observed`; per market 28 rows
in HS2017 (2018-2021) and 7 in HS2022 (2022), none in HS2012
(`logs/phase4/fetch_cache_summary.out`).

**Consequences for the pilot, not yet acted on.** (1) Without an HS2017/HS2022 to HS2012
correspondence table every row is dropped as `hs_revision_mismatch`. (2) The cache holds no
preferential rate, so the engine resolves no BGD applicable rate and the gate will compare
zero rows whatever benchmark is supplied. The layer stays pilot and unreconciled.


**Owner's decision (2026-12-11).** The tariff layer stays `pilot_unreconciled` for this
release and does not hold up Phase 5. The next-round proposal (MFN reconciliation against the
annual CN regulations, a partner-050 test, scheme rules as a separate legal-entitlement value
class, UNSD correspondence) is `proposals/tariff_next_round.md`. Not implemented.

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | `fetch.py`: no contact address in code. The User-Agent is `BEOED tariff engine (research)`, plus `; contact ...` only when the environment variable `BEOED_CONTACT` is set. | Owner's decision: a personal address was hard-coded and sent with every request. | `test_user_agent_carries_no_contact_unless_one_is_set` |
| 2026-12-11 | `run_local_build.py`: the v0.4 stage is reported `skipped` (with the reason) when `data/external/value_capture_priors.csv` is absent, instead of being run and reported `FAILED`. | It misstated what happened; `full_build.yml` already skipped it. | `test_v04_is_skipped_not_failed_without_priors` |
| 2026-12-11 | `write_manifest.py`: lists only files that exist, each with size and SHA-256; adds the screening table's `.csv.gz` and `.dta`. Schema label and release status left unchanged pending the owner's version decision. | The manifest listed files that do not exist and recorded no hashes, while the build summary said it did. | `test_manifest_lists_only_existing_files_with_their_hashes` |

**Snapshot repair run** (`logs/build_20261211T011755Z.log`, `--from core`): core ok (16.4 min), v02 ok, v03 ok, v04
skipped for lack of priors (reported FAILED by the old runner in this run), QA pass with one
warning (persistence calibration intercept 0.63), manifest ok. Every headline figure equals
the third-round run. `product_market_latest.parquet` (171,260 rows) now carries
`entry_probability_3y`, `persistence_probability_3y`, `durable_entry_score` (164,356
non-missing) and `durable_entry_score_basis`. The 6,904 missing rows are all pairs already
at or above the entry threshold. Public/private boundary re-checked on the rewritten public
files: no private columns. Tests: 178 passed.

## Phase 5 — release v0.3.0 prepared, not pushed (2026-12-11)

**Owner's decisions (2026-12-11).** Version v0.3.0; the four parts are called layers
(trade core, complexity, firm registry, value capture), not v0.1-v0.4. Data licence CC BY
4.0 for BEOED's own public outputs and the open extract, attributing CEPII BACI; the
EPB-derived firm registry seed excluded from the grant; recorded in
`LICENSING_DECISIONS.md`, pending legal confirmation before the first public push. Open
extract without the `.pkl` model objects. Publishing proposal implemented; `build.yml`
retired, `release.yml` replaced.

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | `scripts/stage_release.py`: stages an allowlist of public files, the manifest, the open extract and `SHA256SUMS` in `release/staged/`. Stops, staging nothing, if `qa_pass` is not true or if any file under `data/public/` or any extract panel carries a private column (the Phase 3 boundary pattern, now in code rather than in `logs/`). | Owner's decision: publish from a checked, checksummed allowlist. | `tests/test_stage_release.py` (5 tests) |
| 2026-12-11 | Open extract `beoed_v0.3.0_open_extract.zip`: three panels (Parquet and Stata), validation and QA reports, price index, `git archive` of the release commit, README and licence note from `release/open_extract/`. No `.pkl`. | Hinrich commitment: panel, model outputs and code published openly. | `test_staging_publishes_only_the_allowlist_and_checksums_it`, `test_extract_refuses_a_scored_panel` |
| 2026-12-11 | `full_build.yml` runs `stage_release.py` after the manifest and uploads `release/staged/` as artifact `beoed-release`; still `contents: read`. `release.yml` is now manual only: takes a named successful build run's artifact, re-checks checksums, `qa_pass`, version and contents, and creates a draft release; `contents: write` in that job only. `build.yml` deleted. | Owner's decision on `proposals/full_build_publishing.md`. | Not testable locally; the shell checks are in the workflow. |
| 2026-12-11 | `write_manifest.py` takes the version from `pyproject.toml` (`beoed_version`, replacing `beoed_schema_version: v0.1.3`) and states the release status, including that the tariff layer is not released and value capture is not built. | Version labels disagreed (0.1.0, v0.1.4, v0.2.2, v0.1.3). | `test_manifest_lists_only_existing_files_with_their_hashes` (now also checks the version) |
| 2026-12-11 | Version v0.3.0 in `pyproject.toml`, `CITATION.cff` (licence added; `date-released` removed until the release is published), the site (stamp, JSON-LD, layer names) and the manifest. The site's two links to `BEOED_Companion_Guide_v0.2.2.pdf`, which does not exist, now point to the methodology page. | Labels must describe what exists. | — |
| 2026-12-11 | `.gitignore`: staged release files, the sample CSVs and the model reports are release assets, not committed. | Consistent with the existing rule that built outputs go to Releases. | — |
| 2026-12-11 | Firm registry seed files rebuilt by the repair run were restored to their committed versions: the CSV/JSON differed only in line endings, the `.dta`/`.xlsx` only in embedded timestamps. | Keep rebuild noise out of the push. | — |

**Owner's decisions on the staging stop (2026-12-11).** The first staging run stopped:
the boundary pattern flagged `market_cagr_5y_model` (a model feature, not a score) in all
three panels (`logs/phase5/` console). Decided: keep it; replace any exemption with an
explicit allow-list. Contact address stays as published (`CITATION.cff`, site). The v0.1.5
companion guide is not published as current.

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | `stage_release.py`: extract panels are written through an allow-list — identifiers, the nine model features (`beod.models.FEATURES`) and the realised outcomes (`entry_within_3y`, `future_1..3`, `bd_entry`, `entered_at_y`, `persisted`, `years_active_in_window`, `active_at_endpoint`, `active_after_3y`). Staging stops if a source panel has any probability or score column, or lacks a model feature. `panels/COLUMNS.txt` in the extract lists kept and left-out columns. The `data/public` boundary check is unchanged. | Owner's decision. | `test_extract_panels_keep_only_the_allow_list`, `test_extract_refuses_a_panel_without_the_model_features`, `test_extract_refuses_a_scored_panel` |
| 2026-12-11 | `docs/BEOED_Companion_Guide_v0.1.5.{pdf,tex}` moved to `docs/archive/`, with a page labelling them "describes v0.1.5, superseded by docs/methodology.md". The site links only to the methodology page. | Owner's decision: not presented as current. | — |
| 2026-12-11 | `docs/data_dictionary.md`: `market_cagr_5y_model` is not in the public files but is published in the extract panels. | Follows the allow-list decision. | — |

**Push and publish order (owner's decision).** 1. Push the branch `apply-v0.2.3`. 2. Build
the draft release from that branch (`full_build.yml` on the branch, then `release.yml`
with the tag and that run's ID); the owner checks and publishes it. 3. Only then merge to
`main`, so the site never says "released" before the release exists. 4. After the merge,
run `full_build.yml` once by hand on `main` to confirm the GitHub runner copes (memory, the
180-minute timeout, a cold BACI download). Not yet done.

**BACI version is pinned to 202601.** It is set in `config/build.yml` (`baci_version`),
`src/beod/download.py` (`DEFAULT_BACI_URL`, `BACI_HS12_V202601.zip`) and
`.github/workflows/full_build.yml` (cache key `baci-hs12-v202601` and the archive path),
as defaults in `src/beod/build_core.py` (`version="202601"`) and `scripts/build_v02.py`
(`derived_from_BACI_202601`), and stated in `config/variables.yml`, `write_manifest.py`,
`README.md`, `CITATION.cff` and the site. All of these
must be updated together when CEPII issues the next BACI release.

**Branch pushed and draft release built (2026-12-11, owner's yes).** `apply-v0.2.3` pushed at
`8aa65bd`. Extract check rerun with the placeholder note `code/data/private/README.md`
allowed (text, under 1 KB; nothing else under `code/data/private`, `code/data/raw` or
`code/models` is): all 22 checks pass (`logs/phase5/extract_check.out`).

`full_build.yml` on the branch, run 48710358494: success in 17.6 minutes (04:03:23 to
04:21:01 UTC). Tests 185 passed (1.3 min); BACI 202601 downloaded, no cache yet (2.6 min),
now cached; trade core 12.6 min; complexity 0.3 min; firm registry, value capture (skipped),
QA and manifest under 0.1 min each; staging 0.1 min; upload 0.2 min. QA passed with the same
one warning (persistence calibration intercept 0.63). No memory error; GitHub does not report
memory use on its standard runners. Only log warning: actions forced from Node.js 20 to 24.
Its artifact matches the local build: panels, complexity tables and the sample's rows are
identical; the public files differ in one `market_cagr_5y` value by 1.8e-15; the validation
reports differ only in calibration intercepts at the 15th decimal (`logs/phase5/ci_vs_local.out`).

`release.yml`, run 48715529542 (tag v0.3.0, build run 48710358494): success. Draft release
"BEOED v0.3.0", target `8aa65bd`, 18 assets, notes from `release_notes/v0.3.0.md` with the
licence marked pending legal confirmation. Not published. The tag is created only when the
draft is published. Merge to `main` and the hand-run on `main` remain to be done after it is.

**Licence settled (2026-12-11, owner's decision).** CC BY 4.0 as recorded, with the
EPB-derived firm registry seed excluded. "Pending legal confirmation" removed from
`LICENSING_DECISIONS.md` (status now "settled by the owner on 2026-12-11"), the extract's
`LICENCE.md`, `release_notes/v0.3.0.md`, `README.md` and `CHANGELOG.md`. Earlier entries in
this log keep the wording they had at the time. The draft release is rebuilt from the
updated commit; the first draft (built from `8aa65bd`) is replaced. Not published; no merge
to `main` until the owner says so.

**Free/paid split (2026-12-11, owner's decision).** The draft stays unpublished.

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | `stage_release.py` stages only the free tier: the per-class samples, `product_space_latest`, `eci_latest`, the open extract, the manifest and `SHA256SUMS`. The full public tables (`beoed_public_latest.*`, `beoed_public_screening_v02.*`, `beoed_public.duckdb`) are subscriber files; staging stops if one is staged (`SUBSCRIBER_ONLY`). The 5,000-row `beoed_public_screening_v02_sample.csv` is also a subscriber file: 3,560 of its rows are already in the per-class samples, and the other 1,440 go deeper into the full table (1,708 established-gap rows against 1,000 in that sample; 714 existing-strength rows; 18 RCA-signal rows). | Owner's decision. | `test_full_public_tables_are_never_staged`; `test_staging_publishes_only_the_allowlist_and_checksums_it` updated to the free tier |
| 2026-12-11 | `release.yml` refuses any staged file not on an explicit free-tier list of names. | Same split enforced at publication. | Regex checked by hand against allowed and refused names. |
| 2026-12-11 | README, release notes, CHANGELOG and the site name the subscriber offer (Mangrove Intelligence, info@mangroveintel.com): full screening tables, entry probabilities, the durable-entry ranking, product and sector briefs. No prices. The site's enquiry button and `CITATION.cff`'s contact are info@mangroveintel.com; the personal address is removed from both. | Owner's decision. | — |
| 2026-12-11 | `proposals/subscription_tiers.md`: the tiers, what is delivered by hand now, what would need the Mangrove API gateway. Proposal only. | Owner's request. | — |

**Draft rebuilt with the free tier (2026-12-11).** Build run 48728362643 on `bbe9b56`:
success in 15.0 minutes, QA passed with the same one warning. Run 48725840501 (on `78472f8`,
superseded by the split) was cancelled. The earlier draft, which still carried the full
tables, was deleted and replaced: `release.yml` run 48730498852 created draft "BEOED v0.3.0",
target `bbe9b56`, 10 assets (five per-class samples, `product_space_latest.parquet`,
`eci_latest.parquet`, the open extract, `release_manifest.json`, `SHA256SUMS`); every
checksum re-checked and every name on the free-tier list. Not published; no merge to `main`.

**Pre-publication fixes (2026-12-11, owner's instructions).** Draft not published; no merge.

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | Free samples become previews: `stage_release.py` writes the first 25 rows of each per-class sample (build's within-class order, cell text unchanged) as `*_preview.csv`; any `*_sample.csv` is now a subscriber file and staging stops if one is staged. `release.yml` allows only `*_preview.csv` names and refuses a preview over 25 rows. | The free tier must not give away the ranked lists. | `test_previews_hold_the_top_rows_of_each_class_sample_unchanged`, `test_full_public_tables_are_never_staged` |
| 2026-12-11 | Audit of public copies of paid-tier content. Repository, site (`docs/`, `docs/assets/*.json`, what `app.js` loads: the two firm-registry JSON files) and the extract's `code/` snapshot: no rows of the screening tables, no entry, durable-entry or persistence values (only the firm seed, empty templates and aggregate QA/validation metrics). **Removed:** two GitHub Actions artifacts named `beoed-release`, downloadable by any signed-in GitHub user from this public repository: run 48710358494 (full public tables, 5,000-row and 1,000-row samples) and run 48728362643 (1,000-row samples). The unpublished draft is replaced below. | Owner's instruction to remove copies found. | — |
| 2026-12-11 | Briefs worded "product and sector briefs, prepared on request" (release notes, README, site, CHANGELOG, tiers proposal). `proposals/subscriber_terms.md` drafted, marked "draft, not approved", not linked from the site. | Owner's instruction. | — |
| 2026-12-11 | Consistency sweep. Version labels: site layout stamp v0.2.2 → v0.3.0 (`docs/_layouts/default.html`); `config/build.yml` `release` v0.2.2 → v0.3.0; private `model_specification` label v0.1.5 → v0.3.0 (`build_all.py`, takes effect at the next build); `docs/methodology.md` title v0.1.5 → v0.3.0. Layers named, not numbered, in `docs/methodology.md`, `overview.md`, `data_dictionary.md`, `tariff_feasibility_audit.md`, `v01_v04_build_notes.md` (now titled historical, with a superseded note), `WEBSITE_DEPLOY.md`, and in messages and comments of `build_v02.py`, `build_v04.py`, `run_local_build.py`, `qa.py`, `enrichments.py`, `product_space.py`, `value_capture.py`. Links: `docs/overview.md` linked `../BUILD_STATUS.md`, outside the Pages site; now the GitHub URL; no link to a missing guide PDF remains (mentions in `CHANGELOG.md`, `APPLY_v0.2.2.md` and `RUN_THE_BUILD.md` are historical text, not links). Statements: tariff docs gain a v0.3.0 status note (`pilot_unreconciled`; `observed` is not reconciled); docs describing the release as full tables (`user_guide.md`, `release_policy.md`, `github_distribution.md`, `data_dictionary.md`, `overview.md`, `WEBSITE_DEPLOY.md`) now describe the free and subscriber tiers; `RUN_THE_BUILD.md` and `APPLY_v0.2.2.md` marked historical, test count updated; this file gains a current-status section and labels its pre-build text superseded. Not changed, awaiting the owner: two "v0.3 seed" / "v0.2/v0.4 sources" layer labels in `LICENSING_DECISIONS.md`. | Owner's instruction. | Link and label sweeps by script; test suite and extract check below. |

**Draft rebuilt with previews (2026-12-11).** Tests 187 passed; extract check all pass,
including the five previews (25 rows each, identical to the top of each class sample)
(`logs/phase5/extract_check_previews.out`). Build run 48738611192 on `49eed91`: success
(07:42:59 to 08:02:51 UTC); its artifact holds only free-tier files. The previous draft was
deleted and replaced: `release.yml` run 48741422584 created draft "BEOED v0.3.0", target
`49eed91`, 10 assets; it re-checked every checksum, every name against the free-tier list,
and 25 rows in each preview. Downloaded and re-counted: previews 25 rows each,
`product_space_latest` 5,198, `eci_latest` 157; extract panels 826,680 / 661,684 / 3,916
rows, price index 13, no `.pkl`. Not published; no merge.

**Final fixes before publication (2026-12-11, owner's instructions).**

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | `release_manifest.json` describes the release: each file carries a `tier` (`public_release`, `subscriber`, `open_extract`, `repository`, explained under `tiers`); the five previews are listed with size and SHA-256; the full tables, the 5,000-row sample (`screening_sample_5000`) and the DuckDB file are `subscriber`; the 1,000-row class samples are no longer listed. `stage_release.py` regenerates it after writing the previews, keeping the build time from the build's manifest, so staging twice gives the same file; it writes the staged copy and the repository copy. `SHA256SUMS` regenerated with it. | Owner's instruction. | `test_manifest_marks_tiers_lists_previews_and_drops_class_samples`, `test_staged_manifest_describes_the_staged_files_and_is_repeatable` |
| 2026-12-11 | `LICENSING_DECISIONS.md`: "v0.3 seed" → "firm registry layer's seed"; "v0.2/v0.4 sources" → "complexity-layer and value-capture-layer sources". The licence decision is unchanged. | Owner's instruction. | — |

**Draft rebuilt from `38dbdf5` (2026-12-11).** Tests 189 passed; extract check 29 of 29
(`logs/phase5/extract_check_final.out`); restaging left the committed manifest unchanged.
Build run 48745057390: success (08:27:56 to 08:46:16 UTC). Compared with the local build
(`logs/phase5/ci_vs_local_final.out`): previews, complexity tables, panels and price index
identical (no difference beyond 1e-9 relative; same rows in the same order); manifest keys
and tiers identical; every figure quoted in the release notes identical. The validation
reports differ only in floating-point noise: 153 numbers, the largest the Wald z for rho in
the diagnostic model without the exclusion restriction (9.9497 against 9.9435, which the
report already calls unreliable there; its interpretation sentence prints 9.95 against
9.94); the next largest is 0.00026. The previous draft was deleted and replaced:
`release.yml` run 48748497723, draft "BEOED v0.3.0", target `38dbdf5`, 10 assets,
byte-identical to that build's artifact. The draft's manifest carries the GitHub build's
time and hashes; the repository copy carries the local build's. Not published; no merge.

## Publication, merge and checks (2026-12-11, owner's instructions)

- **Publication.** The draft was found still unpublished on the owner's first request
  (draft, no tag, public page 404), so nothing was merged then. On the owner's instruction
  the draft was published at 09:15:11 UTC: tag `v0.3.0` → commit `38dbdf5`, 10 assets. The
  release page loads signed out; all 10 assets downloaded signed out and every checksum in
  `SHA256SUMS` matched.
- **Merge.** `99fac7f` pushed to `apply-v0.2.3`; `main` fast-forwarded from `aa91f62` to
  `99fac7f` (no conflicts) and pushed. The push triggered `pages-build-deployment`
  (success, 09:17:18 UTC) and `Test BEOED` (success).
- **Build on `main`, by hand** (`full_build.yml`, run 48752571269): success, 09:16:46 to
  09:35:23 UTC (18.6 minutes); every step succeeded; 189 tests passed; BACI from cache;
  QA passed with the same one warning (persistence calibration intercept 0.63); headline
  figures as released (entry AUC 0.921, pair-blocked 0.906; persistence AUC 0.695; rho
  -0.513 [-0.628, -0.376]). The standard runner copes. Its artifact holds the free tier only.
- **Live site check** (`https://syedbasher.github.io/bangladesh-export-execution-db/`):
  home page, methodology and data dictionary load with the v0.3.0 stamp; methodology is
  titled "BEOED methodology — v0.3.0"; the data dictionary shows the preview and
  subscriber-file rows; the Full access section is present (four subscriber items, briefs
  "prepared on request", info@mangroveintel.com) and the enquiry button uses
  info@mangroveintel.com; no personal address and no link to the old guide PDF. All 14
  documentation pages, the archive page and the archived PDF return 200; every internal
  link on them (pages, stylesheet, script, icons, social card, the two firm-registry JSON
  files loaded by the explorer) returns 200; the five outbound links (repository,
  releases, `BUILD_STATUS.md` on GitHub, the two firm-registry CSVs) return 200.

## Roptani website (2026-12-11, branch `site-roptani`, not pushed)

Owner's brief: `ROPTANI_site_brief.md` (kept outside the repository). The product is now
called Roptani; BEOED stays the name of the dataset, the repository, the package and the
release files. No data, model or release file was changed, and the v0.3.0 release is
untouched.

| Date | What | Why | Test |
|---|---|---|---|
| 2026-12-11 | `scripts/build_site.py` writes the homepage and research page in English and Bangla (`docs/index.html`, `docs/bn/index.html`, `docs/research.html`, `docs/bn/research.html`), the documentation layout and `docs/_data/site_facts.json`. All text is in `docs/_data/en.yml` and `docs/_data/bn.yml`. | Owner's brief: plain-language homepage for exporters, research material on its own page, separate pages per language, figures read from build outputs. | `tests/test_build_site.py` (5 tests) |
| 2026-12-11 | Homepage figures: 4,914 products, 222 markets, 171,260 pairs (`models/qa_report.json`); top-5% lift 12.21 [11.66, 12.75] from the pair-blocked entry holdout (`models/validation_report.json`), stated as "about 12 times". No other accuracy claim on the homepage; persistence probabilities are in no offer. | Owner's brief. | `test_pages_offer_no_persistence_probability_and_carry_one_accuracy_claim` |
| 2026-12-11 | Example card: chosen by rule from the free preview of the established-gap class: stable market base, positive Bangladesh exports, five-year growth closest to the class median (4.6% a year over 6,506 stable-base rows of the class; middle half -2.1% to 12.8%). The rule picks HS 640399 to Spain, 8.5% a year, the lowest growth in the preview (preview range 8.5% to 33.2%). Growth is labelled nominal: `market_cagr_5y` compares current-dollar imports in 2019 and 2024 and is not deflated. | Owner's instruction: a typical row, not the most extreme, and the growth basis stated. | `test_example_row_is_the_stable_positive_row_closest_to_the_class_median` |
| 2026-12-11 | `docs/assets/app.js` finds its JSON beside the script, so the explorer works from `bn/` as well. `docs/assets/site.css` rewritten to the Mangrove palette and type. Social card, favicon and page titles renamed. `docs/CNAME` added (`roptani.mangroveintel.com`). `scripts/preview_site.py` renders the site locally without Jekyll. | Owner's brief. | Screenshots at desktop and phone width, both languages; no console errors; no sideways scrolling. |
| 2026-12-11 | Three logo concepts in `docs/assets/logo_concepts/`. Concept C is a placeholder in the header, favicon and social card until the owner chooses. | Owner's instruction. | — |

Waiting on the owner: review of every Bangla string in `docs/_data/bn.yml`, the logo
choice, approval to push, and later approval to merge. The custom domain takes effect at
the merge, through `docs/CNAME`; no GitHub setting has been changed.

**Second round (2026-12-11, owner's instructions).** Branch pushed at `ecb2a75`; not merged.
The first three logo concepts were rejected and removed; three stand-alone concepts are in
`docs/assets/logo_concepts/` for the owner's choice. Until then the header is a plain text
wordmark, the favicon a plain letter R and the social card text only; the Mangrove logo is
out of the header, which keeps a small text link "Mangrove Intelligence". Bangla text and
headings use Noto Serif Bengali, the face of Mangrove Financial Literacy
(finlit.mangroveintel.com), in place of Hind Siliguri. Three Bangla wordings changed as
instructed. The subscriber list says "Ranking of markets where entry is likely to last" with
a footnote marker to the validation notes on the research page, which keep "uncorrected for
selection".

**Logo chosen (2026-12-11, owner's decision).** The Roptani logo is a badge: three sails
(coral, white, gold) on blue, the Bangla wordmark in white and ROPTANI beneath in gold
(`docs/assets/logo/roptani-badge.svg`). The text-free tile is the header mark and favicon
(`roptani-icon.svg`); a one-colour badge is alongside. The concept sheets were removed. The
social card shows the badge.

**Merged and live (2026-12-11, owner's approval).** `main` fast-forwarded to `2b3647e` and
pushed; Pages built; the custom domain `roptani.mangroveintel.com` was taken from
`docs/CNAME`, the certificate issued and Enforce HTTPS switched on. Both homepages, both
research pages and the documentation pages return 200 on the new domain, and the old
`syedbasher.github.io` address redirects to it.

**Logo masters (2026-12-11, owner's decision; not yet pushed).** The official logo is the
full badge. `docs/assets/logo/roptani-badge.svg` already matched it (ROPTANI in gold, all
text as outlines). The site uses the icon for the header mark and favicon
(`favicon.svg`, `favicon.ico`, `favicon-32.png`, `apple-touch-icon.png`) and the full
badge on the social card and the research page, in both languages. A copy of the masters
with PNG exports, `favicon.ico` and a README is in `C:\Mangrove\Logo\Roptani`.

**Site address, Bangla wording and homepage logo (2026-12-11, owner's instructions; not
pushed).** `README.md` and `CITATION.cff` (`url:`) now give https://roptani.mangroveintel.com/;
`repository-code` still points to GitHub. Eighteen Bangla strings in `docs/_data/bn.yml`
were reworded to read less technically, as chosen by the owner (among them: "স্ক্রিনিং" →
"বাছাই", "পণ্য-বাজার জোড়া" → "পণ্য ও বাজারের সমন্বয়"; "value capture" is no longer
rendered as "মূল্য সংযোজন", and "briefs prepared on request" no longer reads as products
made to order). The full badge (`C:\Mangrove\Logo\Roptani\Roptani_Badge_256px.png`, copied
to `docs/assets/logo/roptani-badge-256.png`) now appears in the homepage hero in both
languages, at 160 px beside the heading on desktop and 104 px above it on phones
(`scripts/build_site.py`, `docs/assets/site.css`). Site re-rendered with `--render-only`;
194 tests pass; checked in a local browser at desktop and phone width, both languages, no
console errors, no sideways scrolling.

**Pushed (2026-12-11, owner's approval).** `main` pushed at `4c5c9a3`; Pages built that
commit. On https://roptani.mangroveintel.com/ the badge file returns 200 and the Bangla
homepage carries the homepage badge and the new wording.

**Header logo (2026-12-11, owner's instruction).** The full badge
(`docs/assets/logo/roptani-badge-256.png`) replaces the sail icon and the text wordmark at
the top left of the header on every page (56 px; 48 px on phones). The footer is unchanged.
Checked locally at desktop and phone width, both languages, no sideways scrolling.

**Homepage layout (2026-12-11, owner's instructions; not pushed).** The large badge beside
the homepage heading is removed (the header badge stays). Header border stronger, after the
Mangrove sites: 5 px colour stripe on top, a 3 px navy rule and a gold line beneath. The
footer has the same navy-and-gold strip on top. The free example card moves up to sit right
under the heading, with a gold "free preview" tag, a stronger frame and two links: the
25-row CSV it comes from (the `v0.3.0` release asset
`beoed_established_product_market_gaps_preview.csv`) and the release's file list. New
strings `example.download` and `example.all_free` in both `en.yml` and `bn.yml`. Spacing
between blocks reduced (sections 76 → 48 px, hero 84/52 → 44/30 px, phones 52 → 36 px).
No PDF of the free results exists; one would be a new feature and is not built.

**Header colour, block dividers, spacing (2026-12-11, owner's instructions; not pushed).**
The header is filled with the Mangrove main-site gradient (dark green to deep blue) with a
gold line beneath; links and the language switch are light, the mobile menu panel stays
white. Consecutive blocks are separated by a thin line with a short gold mark (the "how it
works" and explorer bands keep their own top and bottom lines). Spacing loosened from the
previous round: sections 48 → 60 px, hero 44/30 → 56/40 px, phones 36 → 44 px. Checked
locally at desktop and phone width in both languages, including the phone menu.

**Graduation date (2026-12-24, owner's instruction; not pushed).** `config/tariffs.yml`
now carries one graduation scenario, `scheduled_2029` (24 November 2029), citing draft
resolution A/81/L.8, operative paragraph 3, whose adoption on 29 October 2026 is recorded in
UN press release GA/12802 (read 2026-12-24). The superseded scenarios `scheduled_2026` and
`extension_recommended` are removed. Markets' own transition dates were set before the
extension and still need re-reading (`proposals/preference_erosion_scenarios.md`). The
tariff layer remains `pilot_unreconciled`. 50 tariff tests pass.

**Owner's decisions on the proposals (2026-12-24; not pushed).** Recorded at the top and
end of each file in `proposals/`. In short: preference erosion and the tariff next round
are next-round work (drop the MFN default in `graduation_impact` for `successor_unresolved`;
add Pakistan to Knitwear; Section 301 as a sensitivity, scope to confirm; low-margin
thresholds on hold); NTM: the owner writes to UNCTAD for permission, nothing built until it
answers; persistence probabilities not offered until their calibration warning is fixed;
subscriber terms go to a lawyer; full-build publishing is implemented; the English homepage
text is live. No code changed.
