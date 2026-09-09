# Changelog

## v0.1.4
- Fixed a train/serve mismatch in the entry and persistence models: the snapshot scored the
  models on the raw five-year CAGR while they were fitted on a series that is blank below a
  USD 1 million base. Growth now enters through a dedicated `market_cagr_5y_model` column
  built by one function on both paths; the public `market_cagr_5y` is unchanged.
- Added an embargo to rolling out-of-time validation equal to the three-year outcome
  horizon, so training labels can no longer resolve inside the test period.
- Added a pair-blocked validation split on `hs6 x destination`, reported alongside the
  temporal holdout, with a QA warning when the two diverge by more than 0.05 of AUC.
- Masked `persistence_probability_3y` on relationships already above the entry threshold,
  matching the existing treatment of `entry_probability_3y`.
- Restricted ECI/PCI estimation to reporters above USD 1 billion of total exports, keeping
  every product so screening coverage is unchanged; added `world_exports_estimation_set_usd`.
- Renamed `bd_product_log_export_import_ratio` to `bd_product_log_exp_imp_ratio` and made
  the Stata export refuse any column name that would be truncated or collide at 32
  characters. **Breaking:** code reading the old column name must be updated.
- Added a controlled `sector_group` column to the firm registry and stopped the public
  explorer from defaulting a missing confidence grade to "A".
- Added a QA check that fails the release when the build emits a screening class,
  capability status, evidence status or feasibility archetype that the data dictionary does
  not define.
- Rebuilt the website on a light palette, added Open Graph, Twitter and schema.org Dataset
  metadata, and made the documentation pages render instead of serving raw Markdown.
- Added LICENSE (code) and CITATION.cff.
- Model and QA thresholds moved into `config/build.yml`.

## v0.1.3
- Added five-year product-export persistence evidence.
- Added Bangladesh product imports, import origins, net exports, and log export/import diagnostic.
- Added persistent/recent capability-evidence classes.
- Added import-dominance diagnostic to reduce re-export/import-dependence misinterpretation.
- Added production feasibility archetypes separating downstream manufacturing, process industry, advanced technology, scrap/recycling, and endowment-linked products.
- Required persistent evidence for established/emerging market-gap screens.
- Split adjacent manufacturing into downstream, process-industry, and advanced-technology validation questions.
- Added recent-export-signal validation class.
- Excluded regulated categories from commercial opportunity-style screening.
- Extended QA semantics checks and public class-specific samples.

## v0.1.2
- Separated market conditions from capability and product-space adjacency.
- Renamed readiness index to trade familiarity.
- Added product-scale and destination-breadth information and more careful growth-base treatment.
- Renamed survival probability to persistence probability and execution probability to durable entry score.

## v0.1.1
- Fixed ISO3 metadata mapping and text encoding.
- Made DuckDB portable and added formal QA/model-validation gates.
