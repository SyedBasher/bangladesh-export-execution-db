---
layout: default
title: "User guide"
description: "Getting the released files open in Stata, Python or DuckDB."
---

# User guide

## Which file should I use?

Free tier (GitHub Release):

- **`*_preview.csv`**: the top 25 rows of each screening class, ranked within that class.
- **`product_space_latest.parquet`, `eci_latest.parquet`**: product and country complexity.
- **Open analytical extract** (`.zip`): the model panels in Parquet and Stata `.dta`, the validation and QA reports, the price index and the code.
- **Excel firm registry explorer** (`docs/`): the EPB firm registry seed only.

Subscriber files (Mangrove Intelligence, info@mangroveintel.com): the full screening tables in Parquet, DuckDB, Stata `.dta` and CSV.GZ.

## Example question

> Which large and growing destination-product markets have low Bangladesh market share but relatively high trade familiarity?

With the full screening table (subscriber file), filter the latest snapshot for high `destination_market_usd`, positive `market_cagr_5y`, low `bd_market_share`, and then rank using the transparent `market_attractiveness` and `trade_familiarity_index` fields.

## Important distinction

`market_attractiveness` and `trade_familiarity_index` are descriptive screening indices. They are not forecasts. Private model fields such as `entry_probability_3y` are estimated separately and require out-of-time validation.
