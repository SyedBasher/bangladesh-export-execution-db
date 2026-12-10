---
layout: default
title: "How BEOED is built"
description: "Construction of the trade core, the capability screen, and the entry and persistence models, with the validation design and interpretation limits."
---

# BEOED methodology — v0.1.5

## 1. Research objective

Most trade databases answer first-order questions: how much was exported, where demand is large, or which products have high RCA. BEOED deliberately separates three analytical layers rather than hiding them inside one score.

**Market layer:** How large, fast-growing and contestable is the destination-product market?

**Capability layer:** What evidence exists that Bangladesh already exports the product, exports related products, or has a nearby product-space capability?

**Execution layer:** Historically, how often do comparable product-market relationships cross a meaningful entry threshold and persist, and what firm/constraint evidence is still required before action?

A large market can therefore be attractive on the first dimension while remaining implausible on the second or third.

## 2. Source backbone

The historical backbone is CEPII BACI 202601, HS2012, 2012–2024. BACI reconciles exporter and importer reports from UN Comtrade and reports value and quantity for positive bilateral HS6 flows. Bangladesh is code 050 in the BACI numeric country coding.

For each year the pipeline derives compact tables for Bangladesh product-destination flows, destination-product market size and supplier structure, Bangladesh product totals/destination breadth, and Bangladesh destination totals. The latest year also retains the global country-product matrix needed for RCA and complexity calculations.

## 3. Public market and trade-history variables

### Bangladesh market share

`bd_market_share = Bangladesh exports to destination / destination imports from all suppliers`.

### Market growth and growth reliability

`market_cagr_5y` reports the five-year CAGR where a positive historical base exists. Very large percentage growth from a de minimis base can be economically misleading, so `market_growth_status` distinguishes:

- `stable_base`: five-year base at least USD 1 million;
- `small_base`: positive base below USD 1 million;
- `missing_base`: no usable base.

The raw CAGR remains visible, but `market_attractiveness` gives `small_base` and `missing_base` observations a neutral growth contribution rather than rewarding an explosive percentage increase from a tiny denominator.

### Supplier concentration

`supplier_hhi` is the sum of squared supplier shares in the destination-product market. `top_supplier_share` is retained separately.

### Destination familiarity

`destination_familiarity` is a percentile-scaled measure of Bangladesh's total merchandise exports to the destination. Percentiles are computed once across unique destinations and then merged back to product-market rows, so countries containing more qualifying HS6 markets do not receive extra statistical weight.

### Product experience

`product_experience` combines Bangladesh's global export value in the HS6 line and the number of destinations served. Ranks are computed across unique products rather than repeated product-market rows. Absolute `bd_product_exports_usd` and `bd_product_destinations` are also retained because a high percentile among many very small products does not by itself indicate substantial capability.

### Market attractiveness

`market_attractiveness = 50% market-size percentile + 30% reliable-growth percentile + 20% supplier-openness percentile`.

This is a **market-side screening measure**, not an export-potential score or investment recommendation.

### Trade familiarity

`trade_familiarity_index = 60% product experience + 40% destination familiarity`.

The previous label `readiness_index` has been retired. Observed trade history is useful evidence, but it does not establish machinery, certification, input availability, firm scale, finance, buyer qualification, or production economics.

## 4. v0.2 capability layer

The latest BACI country-product matrix is used to compute Balassa RCA, country/product complexity and Bangladesh product-space density. BEOED exposes the components rather than collapsing them into a proprietary-looking black-box opportunity score.

Bangladesh product-space density uses co-export proximity:

`phi_pq = cooccurrence(p,q) / max(ubiquity_p, ubiquity_q)`.

Density is the proximity-weighted share of related products in which Bangladesh has `RCA >= 1`, with self-proximity removed. Exact ECI/PCI levels/ranks remain an internal replication until benchmarked against an independent implementation.

### Capability status

The public screening layer uses transparent rules:

- `established_rca`: Bangladesh RCA >= 1;
- `emerging_observed`: RCA < 1 but Bangladesh exports at least USD 1 million globally;
- `adjacent_observed`: smaller observed exports (at least USD 100,000), RCA < 1 and product-space density percentile >= 0.75;
- `latent_adjacent`: less than USD 100,000 of observed exports but density percentile >= 0.75;
- `distant_or_unobserved`: none of the above.

`latent_adjacent` is **not** an opportunity classification. It means only that related export capabilities are present in the co-export network.

### Product groups and endowment caution

A coarse HS-chapter `product_group` separates manufacturing-like products from agriculture/food, minerals/fuels, precious metals/stones, restricted categories and other non-manufacturing tracks. This prevents a high product-space density for cocoa beans, ores, gold or another endowment-dependent product from being presented in the same way as adjacency in electrical equipment, fabricated metals or other manufacturing.

### Screening classes

`screening_class` organizes product-market rows into descriptive questions. The eleven values below are the complete vocabulary the build emits, and the release QA gate fails if any other value appears, which is what keeps this list and the code from drifting apart. Section 10 defines the persistence-evidence and archetype terms used here.

- `excluded_regulated_product`: arms and ammunition (HS93), excluded from commercial screening and retained only as an underlying trade observation;
- `existing_strength_destination`: RCA>=1 with persistent export evidence and at least 1% of the destination-product market;
- `established_product_market_gap`: RCA>=1 with persistent export evidence but less than 1% of the destination-product market;
- `rca_signal_requires_validation`: RCA>=1 and a small destination share, but without five-year persistence behind the product exports, so the comparative-advantage signal may rest on a single year;
- `emerging_product_market_gap`: RCA<1 with persistent exports above USD 1 million, no import-dominance flag, and less than 0.5% destination share;
- `recent_export_signal_requires_validation`: exports above USD 1 million appear only recently rather than persistently, and the durability of the underlying capability is unestablished;
- `adjacent_downstream_manufacturing_requires_validation`: product-space adjacency in ordinary downstream manufacturing without established capability; firm, technology, standards and input feasibility must be checked;
- `adjacent_advanced_technology_requires_validation`: adjacency in semiconductors, aircraft and comparable advanced-technology lines, where statistical proximity is least informative about feasibility;
- `adjacent_process_industry_requires_validation`: adjacency in refining, smelting, basic chemicals and other continuous-process production, where feedstock, energy and scale dominate the decision;
- `latent_endowment_recycling_or_other_requires_validation`: adjacency in agri-food, scrap and recycling, or other endowment-dependent tracks, which must not be read as an executable manufacturing opportunity;
- `exploratory`: none of the above.

`complexity_upgrade_flag` identifies non-established downstream-manufacturing or advanced-technology products with at least median PCI and emerging/adjacent capability evidence, excluding import-dominant rows. It is a research filter, not a recommendation.

### Estimation set for the complexity layer

ECI, PCI and proximity are estimated on a filtered reporter set rather than on every economy in the source. An economy exporting only a few million dollars in total can reach RCA>=1 on a handful of lines and inflate the apparent ubiquity of exactly the products the index treats as rare. Economies below USD 1 billion of total merchandise exports, or with no product at RCA>=1, are therefore excluded from estimation; the thresholds sit in `config/build.yml` under `product_space`. Every product is retained, so the screening file's PCI coverage is unaffected, and `world_exports_usd` continues to be reported over all reporters with the estimation-set total available separately as `world_exports_estimation_set_usd`.

## 5. Prices, real thresholds and why they matter

Every value in BACI is nominal, and the panel runs from 2012 to 2024. Left alone that has
three consequences: the five-year growth term measures price and volume together, a fixed
USD 100,000 entry threshold is a materially different event at each end of the panel, and
the market-size feature is not comparable across cohorts. From v0.1.5 the build computes a
chained Fisher index of world unit values from the same BACI archive, so a release stays
reproducible from one pinned source:

```
u_pt = V_pt / Q_pt

L_t  = sum_p w_{p,t-1} (u_pt / u_{p,t-1})          Laspeyres link, base-period weights
P_t  = [ sum_p w_pt (u_{p,t-1} / u_pt) ]^-1        Paasche link, current weights
F_t  = sqrt(L_t * P_t)                             Fisher link, chained to the base year
```

Thresholds are stated in base-year prices and converted to each year's nominal equivalent;
the growth feature entering the models is real. What this is not: BACI quantity units are
heterogeneous across HS6 lines and missing for a share of flows, so a unit value is not a
price, and its movement mixes quality and composition change with price change. The index
is therefore built only from lines whose quantity coverage exceeds a stated share, extreme
year-on-year ratios are trimmed, and the coverage statistics are written alongside the
index in `data/derived/price_index.parquet`. An external series in
`data/external/deflator.csv` with columns `year` and `price_index` overrides it entirely.

Set `deflation.enabled: false` in `config/build.yml` to return to nominal thresholds.

## 6. Entry model

For cohort year `y`, eligible observations are destination-product markets above the minimum market-size threshold in which Bangladesh remains below the configured entry threshold. Features are observed at `y`. The outcome is whether Bangladesh crosses the threshold in any of `y+1...y+3`.

The private model uses market size, reliably measured five-year market growth, supplier HHI, top-supplier share, destination familiarity, product experience, and absolute Bangladesh product/destination trade-scale variables. Growth enters through `market_cagr_5y_model`, which is blank wherever the five-year base is missing or below the configured minimum and is imputed at the training median. The published `market_cagr_5y` reports raw growth for description and is deliberately a different column: scoring the model on the raw series would feed it values from outside the support it was fitted on, since those rows were blank during estimation. The baseline classifier is regularised logistic regression with imputation, standardisation, class weighting and probability calibration.

## 7. Persistence model, selection, and the durable-entry score

A new entry at `y` is a relationship below the threshold at `y-1` and at/above it at `y`. All persistence predictors are measured at `y-1`, before the entry occurs.

From v0.1.5 the outcome is measured over the same window entry uses: at least `k` of the years `y+1..y+3` at or above the threshold, with `k = 2` by default and configurable as `validation.persistence_min_years`. The earlier definition inspected `y+3` alone, which counted a relationship that held for two years and lapsed in the third as a complete failure while counting a single-year blip as an entry. Measuring both over the same window makes the pair symmetric. The endpoint definition is retained in the panel as `active_at_endpoint` for continuity with earlier releases.

### Selection between entry and persistence

The persistence equation is estimated on realised entrants and then scored for markets Bangladesh has never entered. Write the two latent equations:

```
y1* = x'b + u1      selection:  d = 1{y1* > 0}          (entry at y)
y2* = x'g + u2      outcome:    observed only if d = 1  (persistence)

(u1, u2) ~ N(0, 0, 1, 1, rho)
```

Estimating `g` on the selected sample alone is consistent only when

```
E[u2 | u1 > -x'b, x] = 0,   which holds when rho = 0.
```

There is no reason to assume that. Whatever unobserved capability, buyer relationship or working capital carries a product-market over the entry threshold plausibly also keeps it there, which implies `rho > 0` and a persistence equation biased upward exactly where selection bites hardest. From v0.1.5 the build estimates `rho` rather than assuming it away: a maximum-likelihood bivariate probit with a likelihood-ratio test of `rho = 0`, alongside a two-step inverse-Mills diagnostic whose z-statistic is indicative only because it does not correct for the generated regressor. Both appear under `selection` in `models/validation_report.json`.

On identification. When both equations carry the same regressors, `rho` is identified only through the normality assumption and the nonlinearity of the normal CDF. On simulated panels with a true `rho` of zero and no exclusion restriction this estimator returns about 0.10; adding one variable to the entry equation that is absent from the persistence equation brings that to about 0.02 and improves recovery at non-zero `rho` as well. Without an exclusion restriction the report labels `rho` as weakly identified, and its magnitude should not be read as a point estimate. `validation.selection_exclusion` records which variables, if any, were excluded, and the report states plainly which case applies.

On estimation and inference. The model is fitted by maximum likelihood on the full selection frame: every market eligible to enter, entrants and non-entrants alike. Entry is rare, so subsampling non-entrants is tempting, but doing so without weights is choice-based sampling: it fits the selection equation to an inflated entry rate and can by itself move `rho`. The report therefore also shows the same model on a subsample with inverse-probability weights, and the superseded unweighted design, so the effect of the sampling choice is visible. The headline inference is the likelihood-ratio test of `rho = 0`. The curvature-based Wald standard error is reported only for transparency: it holds the other parameters fixed and is not credible when `rho` is identified by functional form near the boundary. The likelihood-ratio test treats rows as independent although the same `hs6 x destination` pair recurs across cohorts, so its p-value is likely to overstate significance.

`durable_entry_score = P(entry within 3 years) × P(persists | entry)`.

This multiplication is retained only as a **composite ranking diagnostic**. It is not described as one fixed-horizon calibrated probability because the entry itself may occur at different points within the three-year entry window.

**Persistence is presented as a ranking, not a probability.** In anything public-facing the persistence model's output is described by its ordering of markets, not by its level. The share of fresh entrants that persisted was 35 per cent in the 2018 cohort and 49 per cent in the 2021 cohort, so the level the model learns from earlier cohorts does not carry over to later ones: on the 2021 out-of-time test its calibration intercept was 0.64, a material underprediction. The ordering held up better (holdout AUC 0.70). The intercept is deliberately not recalibrated on the test cohort, because that would use the outcomes the test exists to keep unseen.

## 8. Validation

Validation is rolling and out-of-time, and the training cohorts are separated from the test cohort by an embargo. A cohort observed at year `y` carries a label that only resolves at `y+3`, so training on every cohort up to `y_test - 1` would fit the model on outcomes drawn from the test period. The rule is that every training label must have resolved by the forecast date, and the forecast date is the panel's cohort year: the feature year for entry, and the entry year for persistence, because a pair cannot be known to be a fresh entrant before the year it enters. Expressed in cohort years the same embargo applies to both models, and it is derived from the outcome horizon rather than configured: horizon minus one, so training uses cohorts up to `y_test - 3`. For example, a 2018 entrant's persistence label resolves in 2021, which someone forecasting for the 2021 entrants already knows, while the 2021 cohort's own outcomes (2022-2024) remain unseen.

BACI 202601 covers 2012-2024. With a five-year growth lookback and a three-year outcome window that leaves five entry cohorts (2017-2021) and four persistence cohorts (2018-2021), so the embargoed design has very few test years to work with. The entry model gets one out-of-time test, training on 2017-2018 and testing on 2021. The persistence model gets one out-of-time test on a single training cohort, training on 2018 and testing on 2021, and is labelled as such in the report; its pair-blocked holdout is reported alongside, and the final persistence model, the selection correlation `rho` and the durable-entry score are fitted on all four cohorts. The persistence QA gate is applied unchanged to the one-cohort test. Each holdout AUC is reported with a bootstrap confidence interval that resamples whole `hs6 x destination` pairs; it measures sampling error within the test year and cannot show variation across years. The cohort count behind each figure is stated in `models/validation_report.json` under `cohort_limit`.

A purely temporal split still trains and tests on the same `hs6 x destination` relationships, because each pair recurs across cohorts. Each model is therefore also validated on a pair-blocked split that assigns whole product-destination pairs to one side or the other, and both figures are written to `models/validation_report.json`. The gap between them measures how much of the apparent performance is relationship-specific memory rather than transferable structure, and the QA report raises a warning when it exceeds 0.05 of AUC. Any externally communicated performance claim should quote the pair-blocked figure.

### How much of this is gravity?

Two of the nine features are destination-level measures of how much Bangladesh already trades with a market, which is incumbency and distance rather than execution capability. Each release therefore reports an ablation under `feature_ablation`: the embargoed holdout AUC with each block of features removed, and with each block used alone, expressed as a share of the full model's lift over 0.5. The blocks are market structure, destination gravity and product capability. If destination gravity alone reproduces most of the full model's lift, the accurate description of the product is narrower than "execution probability" and the claim made for it should be narrowed to match.

The report includes:

- ROC-AUC;
- precision-recall AUC, important because entry is rare;
- Brier score and constant-prevalence Brier benchmark;
- Brier skill score;
- top-5% precision, lift and event capture;
- calibration intercept/slope and 10-bin expected calibration error;
- event rates and exact train/test cohort years.

The QA gate fails if the latest entry AUC falls below 0.80, the latest persistence AUC below 0.60, or either model has non-positive Brier skill. These thresholds now live in `config/build.yml` and were set against pre-embargo runs; they should be re-calibrated against the first embargoed, pair-blocked build rather than carried forward unexamined. Calibration/lift thresholds generate warnings. Private probability fields should not be communicated externally without reviewing the complete validation report.

## 9. QA gate

Every full build runs `scripts/run_qa.py`. Critical checks include key uniqueness, HS6/destination coverage, ISO3 validity, names and mojibake, market-share arithmetic, variable bounds, minimum market threshold, v0.2 merge/classification coverage, DuckDB portability and minimum predictive performance.

Missing ISO3 is not automatically imputed for BACI aggregate/non-ISO destinations. The QA report lists the affected destinations explicitly.

The workflow fails if critical checks do not pass. A machine-readable `models/qa_report.json` is included with every artifact.

## 10. Firm capability and constraints

EPB product registration is an observed registry relationship, not proof of current capacity, scale, destination, certification or profitability. Candidate firm matching therefore starts conservatively and is reserved for deeper investigation.

Later execution layers may add tariff disadvantage, logistics, certification/NTM intensity, machinery, input structure, financing, domestic-value capture and client-supplied firm information. A product-space signal becomes actionable only after these execution constraints are investigated.

## 11. Persistence evidence, import dominance and feasibility archetypes

The latest-year export value is not treated as sufficient evidence of productive capability. BEOED now carries five-year product-export persistence measures: the number of years above USD 100,000 and USD 1 million, the five-year mean, and the latest five-year maximum. Public screening classes that use the words *established* or *emerging market gap* require persistent export evidence rather than a one-year spike.

The latest BACI matrix is also used to compare Bangladesh exports and imports of the same HS6 product. `import_dominance_flag` is raised when current exports are at least USD 1 million while imports are at least USD 5 million and at least five times exports. This is only a diagnostic for import dependence or possible re-export contamination; it is not proof of re-exporting and does not measure domestic value added.

Product-space adjacency is now interpreted jointly with a coarse `feasibility_archetype`. The archetypes distinguish downstream manufacturing from process/capital-intensive production, advanced technology, recycling/scrap, agri-food/endowment-linked products, and other cases. These categories are intentionally broad and are not substitutes for sector engineering, firm-level capability, certification, energy, feedstock, or cost analysis.

Opportunity-style outward screening excludes regulated categories rather than ranking them. The underlying trade observations may remain in source/backbone tables, but they are not surfaced as commercial candidates.
