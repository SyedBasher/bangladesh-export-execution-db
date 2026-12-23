# Roptani homepage: English text

> **Owner's decision (2026-12-24): Superseded: in use on the live site.** See "Owner's decisions (2026-12-24)" at the end.

Status: draft for the owner's review (site brief, Checkpoint 1). This is the full English
text of the new homepage. Every figure is read from a build output by
`scripts/build_site.py`; the source file is named beside each one. Nothing here is typed
by hand into the page.

## Page title and description

- Title: Roptani | Where Bangladesh's exports can grow next
- Description: Roptani shows which markets Bangladeshi products can grow into next, and
  how likely Bangladesh is to break in and stay. A Mangrove Intelligence product.

## Header

Roptani (plain text wordmark until a logo is chosen) · small text link "Mangrove Intelligence" to https://www.mangroveintel.com/
Menu: How it works · Access · Research · EN | বাংলা

## 1. Promise

**Where can Bangladesh's exports grow next?**

Roptani shows which markets Bangladeshi products can grow into, and how likely Bangladesh
is to break in and stay.

Buttons: [See what is free] [Contact us]

## 2. Scale

Source: `models/qa_report.json` (`public_summary`); years from `release_manifest.json`
and the build configuration.

- **4,914** products
- **222** markets
- **171,260** product-market pairs
- **2012–2024** trade data

## 3. Performance

Source: `models/validation_report.json`, `entry_probability_3y.pair_blocked_holdout`,
`top_5pct_lift` = 12.21 (95% interval 11.66 to 12.75).

**How good is the prediction?**

We tested the model on product-market pairs it had not seen. The top 5 percent of markets
it flagged were about 12 times more likely than average to see Bangladesh enter.

This is a test on past data. It is a prediction, not a guarantee.

Link: See the validation details → (research page, validation section)

## 4. Example card

Source: `release/staged/beoed_established_product_market_gaps_preview.csv` (free tier).

How the row is chosen (rule in `scripts/build_site.py`, no hand picking):

1. Take the free preview of the "established product, market gap" class (25 rows).
2. Keep rows whose market base is reliable (`market_growth_status` = `stable_base`) and
   where Bangladesh already sells something (so "current share" means something).
3. Choose the row whose five-year growth is closest to the median growth of the whole
   class. The class median is 4.6% a year (middle half of the class: -2.1% to 12.8%),
   computed over the 6,506 stable-base rows of the class in the full screening table.

The preview holds the top-ranked rows of the class, so its growth rates run from 8.5% to
33.2% a year. The rule picks the lowest of them: footwear to Spain at 8.5%, which is
inside the middle half of the class. The earlier candidate, footwear to Türkiye, grew
27.9% a year and was among the most extreme rows.

Growth is nominal: it compares imports in current US dollars in 2019 and 2024 and is not
adjusted for prices (`market_cagr_5y`, built in `src/beod/build_core.py` from
`market_base_usd_5y` and `destination_market_usd`). The card says so.

**An example from the free preview**

**Footwear → Spain**

HS 640399 · Footwear: n.e.c. in heading no. 6403, (not covering the ankle), outer soles
of rubber, plastics or composition leather, uppers of leather

| | |
|---|---|
| Spain's imports of this product, 2024 | USD 1.19 billion |
| Growth, 2019 to 2024 | 8.5% a year (current US dollars, not adjusted for prices) |
| Bangladesh's share of that market | 0.8% (USD 9.4 million) |
| Bangladesh's capability | Established: exports USD 298 million of this product to 99 markets |
| Screening class | Established product, market gap |

Bangladesh already makes and sells this product at scale. Spain buys a lot of it, and
very little comes from Bangladesh.

A screening result, not a recommendation. It does not cover tariffs, standards or buyers.

## 5. How it works

**Three questions, in order**

1. **Opportunity.** Where is the demand? Market size, growth and who supplies it now.
2. **Entry.** Can Bangladesh get in? The likelihood, based on how Bangladesh has entered
   markets before.
3. **Survival.** Does the trade last? Whether new exports are still going three years on.

**Planned, not yet available: Execution.** Which firms can deliver, and what holds them
back.

## 6. Access

**Free**

- 25-row previews of each screening class
- Complexity tables
- Open extract: model data, validation reports and code
- Methodology

Button: [Download from GitHub]

**Subscriber**

- Full screening tables: every product and market
- Entry probabilities
- Ranking of markets where entry is likely to last* (the marker links to the validation notes on the research page, which keep the "uncorrected for selection" wording)
- Product and sector briefs, prepared on request

**Commissioned**

- Custom analysis for a sector, a market or an institution
- Planned, not yet available: certification, financing, constraint analysis and value
  capture

One contact for all three. Button: [Email info@mangroveintel.com]

## 7. Footer

Roptani · a Mangrove Intelligence product

Roptani is built on BEOED, the Bangladesh Export Opportunity & Execution Database.

v0.3.0 · BACI 202601 · Independent analysis, not an official government database.

Links: Research · Methodology · GitHub · Mangrove Intelligence

## Owner's decisions (2026-12-24)

The text was carried into `docs/_data/en.yml` and is live on
https://roptani.mangroveintel.com/. Later wording changes are made there, not here.
