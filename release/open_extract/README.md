# BEOED v0.3.0 — open analytical extract

This is the open analytical extract of the Bangladesh Export Opportunity & Execution
Database (BEOED), release v0.3.0. It holds the panels the entry and persistence models
were estimated on, the models' validation and QA outputs, the price index used to
deflate thresholds, and the code of the release commit.

Source data: CEPII BACI, release 202601, HS2012, 2012-2024.

## Contents

| Path | What it is |
|---|---|
| `panels/entry_training_panel.{parquet,dta}` | Entry panel: one row per year x HS6 x destination where Bangladesh was below the entry threshold; features measured at `feature_year` and the realised outcome `entry_within_3y`. 826,680 rows. |
| `panels/selection_panel.{parquet,dta}` | Selection panel for the entry-then-persistence model: every eligible market, with `entered_at_y` (selection) and `persisted` (outcome, observed only for entrants). 661,684 rows. |
| `panels/survival_training_panel.{parquet,dta}` | The entrants of the selection panel, on which the persistence model is fitted (`persisted`, `active_after_3y`). 3,916 rows. |
| `model_outputs/validation_report.json` | Out-of-time and pair-blocked validation of both models (AUC, PR-AUC, Brier skill, top-5% lift, calibration), feature ablation, and the selection model (rho with pair-clustered interval, with and without the exclusion restriction). |
| `model_outputs/qa_report.json` | The release QA gate: checks run, the pass flag and the warnings. |
| `price_index/price_index.parquet` | The chained Fisher index of world unit values built from BACI, with its coverage statistics. |
| `code/` | The repository at the release commit (`code/COMMIT` names it), produced with `git archive`. |
| `panels/COLUMNS.txt` | The columns each panel keeps and the build columns left out. |
| `SHA256SUMS` | A checksum for every file above. |

Each panel is written through an explicit allow-list: the identifiers (`year`,
`feature_year`, `hs6`, `destination_code`), the nine model features and the realised
outcomes. No probability or score column is permitted, and the release build stops if a
panel carries one. Intermediate build columns (raw values, thresholds, percentile
components) are left out; `panels/COLUMNS.txt` lists what each panel keeps and leaves out,
and the code rebuilds the rest from BACI.

Variable definitions are in `code/docs/data_dictionary.md` and the method in
`code/docs/methodology.md`.

## What is not here, and why

The fitted model objects are not included. The panels and the code are enough to refit
both models: `code/scripts/build_all.py` fits them from BACI, and the estimation code is in
`code/src/beod/`. Where a paper or report based on BEOED shows a figure built from model
scores (entry probability, persistence probability or the durable-entry score), those
scores will be published for the rows that figure shows.

Not included either: the full annual panel files, candidate firm matches, the tariff layer
(a pilot that has not passed its reconciliation gate), and the value-capture layer (no
documented priors were supplied for this release).

## Interpretation

The models are predictive diagnostics, not causal estimates or investment
recommendations. The selection correlation (rho) is conditional on the exclusion
restriction stated in the validation report and should be read as such. Quote the
pair-blocked validation figures in external work: the same HS6 x destination pair recurs
across cohorts, so the temporal figures alone are optimistic.

## Licence and citation

See `LICENCE.md`. Cite BEOED as in `code/CITATION.cff`, and cite CEPII BACI
(Gaulier and Zignago, 2010).
