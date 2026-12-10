# Build status

## Handoff — read this first (2026-12-11)

**Where things stand.** Phases 1-3 of the first production build are done, on local branch
`apply-v0.2.3` (nothing pushed). The full build on BACI 202601 runs and passes QA; the
current output is from `logs/build_20261210T233712Z.log`. 142 tests pass. Data outputs in
`data/public/`, `data/private/` and `models/` are local and not committed. Phase 3
diagnostics and their outputs are in `logs/phase3/` (local, not committed).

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

**Tariff engine: known defects found in the Phase 1 review (not yet fixed).**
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

**Proposals awaiting the owner's decision (not applied).**
1. *Near-zero exporters in the percentiles.* 42% of products have zero Bangladesh exports,
   so any positive amount ranks high: cars (HS 870390, USD 0.29m exported) sit at the 85th
   percentile of product scale. Options, measured on the current snapshot
   (`logs/phase3/proposal_percentiles_import_dominance.out`):
   (A) zero exporters get 0 and positives are ranked among exporters only: cars 0.74;
   116,526 rows move more than 10 points on `trade_familiarity_index`.
   (B) value-weighted percentile (share of Bangladesh's export value in products no larger):
   cars 0.001; 171,029 rows move.
   (C) products below the USD 100k active-product floor get 0: cars 0.24; 158,577 rows move.
   No screening class changes under any option (classes do not use these percentiles), but
   `product_experience` is an entry and persistence model feature, so any option needs a
   refit and revalidation.
2. *Import dominance below USD 1m of exports.* HS 870390 imports are 786 times exports, but
   the flag requires exports of at least USD 1m. Dropping that floor (flag any positive
   exporter with imports of at least USD 5m and at least five times exports) raises flagged
   rows from 5,717 to 51,784 (products 70 to 808). Zero rows change screening class and
   zero lose `complexity_upgrade_flag` (the newly flagged adjacent rows all have PCI below
   the median). The change would be informational in this release.
3. *Ordering of public ranked displays.* `beoed_public_sample.csv` is ranked on market
   attractiveness alone: 3,786 of its 5,000 rows are `exploratory` and 77% have zero
   Bangladesh exports to the destination. Proposal: no global ranked list; rank within
   screening class only; keep `exploratory` and `excluded_regulated_product` out of ranked
   lists (43,422 of 171,260 rows remain eligible); either drop `beoed_public_sample.csv` or
   restrict it to non-exploratory rows ranked within class. The balanced v0.2 sample already
   works this way and could become the single public sample. Optionally also keep
   `latent_endowment_recycling_or_other_requires_validation` out of ranked lists.
4. *Durable-entry score and the selection correction.* With the destination-gravity
   exclusion, rho = -0.54 (LR = 48.7). The durable-entry score still uses the uncorrected
   persistence model. Whether to switch it to the selection-corrected coefficients is open.
5. *Next round, not this one:* extended gravity (Morales, Sheu and Zahler 2019, "Extended
   gravity", Review of Economic Studies 86(6)) as a better-founded exclusion restriction.
6. *Phase 5 leftovers already known:* `release_manifest.json` records sizes but no hashes
   and says schema `v0.1.3`; the site still links to a non-existent
   `BEOED_Companion_Guide_v0.2.2.pdf`; the v0.2.3 version label says v0.2.2 throughout;
   the v0.4 stage reports `FAILED` when it is merely skipped for lack of priors;
   `.github/workflows/full_build.yml` publishing proposal.

---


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
