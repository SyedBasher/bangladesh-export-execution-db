---
layout: default
title: "Data dictionary"
description: "Tables, grains and the controlled vocabularies the build emits, keyed to config/variables.yml."
---

# Data dictionary

The canonical variable registry is `config/variables.yml`. Every field is tagged by layer, public status, definition and source.

## Main release tables

| Table/file | Grain | Purpose | Where |
|---|---|---|---|
| `beoed_public_latest.*` | 2024 HS6 × destination | Transparent trade/market screening layer | subscriber file |
| `beoed_public_screening_v02.*` | 2024 HS6 × destination | Trade screen plus RCA/PCI/product-space components | subscriber file |
| `beoed_public.duckdb` | portable database | Physical `public_latest` and `public_screening_v02` tables | subscriber file |
| `beoed_*_preview.csv` | 2024 HS6 × destination | Top 25 rows of one screening class, ranked within class; same columns as `beoed_public_screening_v02` | GitHub Release (free) |
| `product_space_latest.parquet` | HS6 | PCI, Bangladesh density/RCA and world product exports | GitHub Release (free) |
| `eci_latest.parquet` | economy | internally replicated ECI and diversity | GitHub Release (free) |
| `firm_registry_seed.*` | firm | public EPB seed registry, no personal contacts | repository (EPB terms) |
| `firm_product_links_seed.*` | firm × observed code | observed EPB firm-product registrations | repository (EPB terms) |
| `validation_report.json` | model/cohort | predictive validation diagnostics | open extract |
| `qa_report.json` | release | automated release-quality checks | open extract |

## Important interpretation

`market_attractiveness` ranks destination-product market conditions; it does not by itself measure whether Bangladesh can execute. `trade_familiarity_index` is closer to existing trade experience but remains descriptive. Use the complexity-layer capability fields and, for commissioned/internal work, the validated entry/persistence and firm/constraint layers.

### Levels are mirror-based: do not quote them as official totals

All trade values come from CEPII BACI, which reconciles exporter and importer reports and leans on importer (mirror) records. Bangladesh's total exports in BACI exceed the World Bank's official merchandise exports series by 9 to 30 per cent, and the gap has widened over time:

| Year | BACI (USD bn) | World Bank WDI (USD bn) | BACI minus WDI (USD bn) | BACI / WDI |
|---|---|---|---|---|
| 2012 | 28.15 | 25.13 | 3.03 | 1.12 |
| 2013 | 31.84 | 29.11 | 2.73 | 1.09 |
| 2014 | 33.55 | 30.41 | 3.15 | 1.10 |
| 2015 | 36.61 | 32.38 | 4.23 | 1.13 |
| 2016 | 38.99 | 34.89 | 4.09 | 1.12 |
| 2017 | 42.31 | 35.85 | 6.46 | 1.18 |
| 2018 | 46.14 | 39.25 | 6.89 | 1.18 |
| 2019 | 47.12 | 39.34 | 7.78 | 1.20 |
| 2020 | 41.49 | 33.61 | 7.88 | 1.23 |
| 2021 | 52.91 | 44.22 | 8.69 | 1.20 |
| 2022 | 65.87 | 51.41 | 14.46 | 1.28 |
| 2023 | 57.69 | 44.24 | 13.46 | 1.30 |
| 2024 | 58.81 | 47.25 | 11.56 | 1.25 |

Use BEOED for shares, rankings and comparisons, not as a source for Bangladesh's official export totals. The cause of the gap has not been established; possible causes are listed in the methodology. Garment share and the set of leading destinations agree with ADB and EPB figures, but Germany and Poland are much larger in BACI than in EPB's data. Details: [methodology, section 2](methodology.html).

### Destination codes: Taiwan and code 490

BACI follows UN Comtrade and reports Taiwan under country code 490, named "Other Asia, nes", with the non-standard ISO code `S19`. The build keeps the BACI code and name and sets `iso3` to `TWN` for it. This was checked against published figures: from 2013 to 2021, code 490's total imports in BACI track the WTO's Chinese Taipei import series (World Trade Statistical Review 2022, Table A59) within 3 to 6 per cent, and its leading export is integrated circuits (HS 8542).

One caveat applies to 2012 only. That year BACI places about USD 277 billion of Saudi and UAE crude oil (HS 270900) under code 490, nearly double Taiwan's total imports, which is Comtrade's residual for unallocated Asian partners rather than Taiwan. The public tables cover 2024 and are unaffected; 2012 enters the build only as a historical base, where it touches the crude-oil market for code 490.

### Controlled vocabularies

The build may emit only the values listed below. `scripts/run_qa.py` fails the release if any other value appears in these columns, so this section and `src/beod/screening.py` cannot drift apart. Full definitions are in [the methodology](methodology.html).

**`screening_class`**

| Value | Meaning |
|---|---|
| `excluded_regulated_product` | HS93 arms and ammunition; excluded from commercial screening |
| `existing_strength_destination` | RCA>=1, persistent evidence, at least 1% destination share |
| `established_product_market_gap` | RCA>=1, persistent evidence, under 1% destination share |
| `rca_signal_requires_validation` | RCA>=1 and small share, but without five-year persistence |
| `emerging_product_market_gap` | RCA<1, persistent exports above USD 1m, not import-dominant, under 0.5% share |
| `recent_export_signal_requires_validation` | Exports above USD 1m appear recently rather than persistently |
| `adjacent_downstream_manufacturing_requires_validation` | Adjacency in ordinary downstream manufacturing |
| `adjacent_advanced_technology_requires_validation` | Adjacency in advanced-technology lines |
| `adjacent_process_industry_requires_validation` | Adjacency in continuous-process or capital-intensive production |
| `latent_endowment_recycling_or_other_requires_validation` | Adjacency in agri-food, scrap/recycling or other endowment-dependent tracks |
| `exploratory` | None of the above |

**`capability_status`**: `established_rca`, `emerging_observed`, `adjacent_observed`, `latent_adjacent`, `distant_or_unobserved`.

**`capability_evidence_status`**: `persistent_large`, `persistent_small`, `recent_large`, `recent_small`, `minimal_or_none`.

**`feasibility_archetype`**: `regulated_excluded`, `recycling_scrap`, `process_capital_intensive`, `advanced_technology_requires_validation`, `downstream_manufacturing`, `agri_food_endowment_or_processing`, `other_or_endowment_dependent`.

### Two growth columns, deliberately

`market_cagr_5y` is the published descriptive five-year CAGR of destination imports and is reported even where the historical base is small, with `market_growth_status` recording whether that base is reliable. `market_cagr_5y_model` is the column the entry and persistence models are fitted and scored on; it is not in the public data files but is published in the panels of the open analytical extract, so the models can be refitted; it is blank wherever the base is missing or below the configured minimum. They are separate because the model must see the same construction at scoring time that it saw during estimation, while the public file should still carry the raw number.

### Real and nominal values

Published dollar values are nominal, as BACI reports them. Where a price index is built,
the snapshot also carries `destination_market_real_usd`, `bd_exports_to_destination_real_usd`,
`bd_product_exports_real_usd` and `bd_product_imports_real_usd` in base-year prices, along
with `price_index` for the release year and the `entry_threshold_usd` and
`market_threshold_usd` actually applied. Any comparison across years should use the real
columns; any reconciliation against BACI should use the nominal ones. The index itself,
with its coverage and trimming statistics, is written to `data/derived/price_index.parquet`.

### Stata variable names

Released `.dta` files are written with `version=118`, and Stata caps variable names at 32 characters. The export refuses to run if any released column exceeds that limit or would collide with another when truncated. `bd_product_log_export_import_ratio` was renamed `bd_product_log_exp_imp_ratio` in v0.1.4 for this reason; code reading the earlier column name needs updating.
