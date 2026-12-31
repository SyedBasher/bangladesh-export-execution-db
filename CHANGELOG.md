# Changelog

## Website: English typeface (31 December 2026)

Site only: no data, model or release file changed.

- **English text:** Source Serif 4 for headings, text and key figures; Inter for menus, buttons, labels, tables and the footer, as on the Mangrove corporate site. They replace Fraunces and Sora.
- **Text widths:** some limits are wider on English pages because the new typeface is narrower.
- **Small labels:** at least 12px, on the Bangla pages too. The Bangla typeface is unchanged.

## Website review (18 December 2026, branch `site-review-2026-12-18`)

Site only: no data, model or release file changed. Requests from the owner's `Mangrove3.docx`.

- **Bangla is the default landing page:** `/` is the Bangla homepage and `/en/` the English one; `/bn/` redirects to `/`. Other addresses are unchanged.
- **About page** in both languages, linked from the header and footer.
- **Header:** the links to homepage sections are gone; the section heading is now "How it works" / "যেভাবে কাজ করে".
- **Fonts:** every Bangla word and figure uses Noto Serif Bengali. The market count in the homepage example now shows Bangla digits.
- **Research page:** the owner's new Bangla text; validation notes in three full-width paragraphs; layers numbered.
- **Citation:** APA style with the version number, linked to the release.
- **Firm directory:** all collected firms are on the page with the filters, not in a scrolling box; every HS code is shown; a link to EPB's own database.

## Website review, brief 10 (16 December 2026, branch `site-review-2026-12`, not yet published)

Site only: no data, model or release file changed. `data/public` passes the private-column check in `scripts/stage_release.py`; the test suite passes (196).

- **Analytics (A1):** `scripts/build_site.py` puts the shared Tag Manager container (GTM-THQ56J67) in every page and in the documentation layout. Cloudflare Web Analytics is not added: it needs a site token from the owner.
- **404 page (A2):** `docs/404.html` from the shared template in Roptani's colours, written by `build_site.py`; links and assets are absolute so it works at any depth.
- **Header (A3):** "Roptani" / "রপ্তানি" beside the badge, then "A Mangrove Intelligence product" (Bangla: "ম্যানগ্রোভ ইন্টেলিজেন্সের একটি সেবা") linking to the corporate site.
- **Footer (A4, B1):** the version and BACI stamp are gone; the shared product list and a Privacy link are added; Research, Methodology, GitHub and e-mail links kept. `methodology.md` now opens its data section with "Trade data: CEPII BACI, January 2026 release, covering 2012 to 2024 (HS 2012 product codes)."
- **Asterisk (A5, check):** the footnote exists but on the research page (`#validation-notes`); not changed pending the owner's choice.
- **Privacy notice (B2):** `privacy.html` and `bn/privacy.html` from the shared drafts, dated 16 December 2026, text held in `_data/en.yml` and `_data/bn.yml`; both in the sitemap. Approved by the owner on 16 December 2026.

## v0.3.0 — first production build on BACI 202601 (not yet published)

The first release built end to end on CEPII BACI 202601 (HS2012, 2012-2024). The four
layers are now named rather than numbered (trade core, complexity, firm registry, value
capture) so they are not confused with release numbers. The value-capture layer is not
built (no documented priors), and the tariff layer stays a pilot outside the release.

**Release and publishing**
- Free/paid split. The GitHub Release carries the free tier: a 25-row preview of
  each screening class, the complexity tables, the open extract, the manifest and
  `SHA256SUMS`. The full screening tables and ranked lists, entry probabilities, the
  durable-entry ranking and product and sector briefs (prepared on request) are available
  to subscribers through Mangrove Intelligence (`proposals/subscription_tiers.md`). Nothing
  large is committed. `scripts/stage_release.py` stages an explicit allowlist and stops, staging
  nothing, if QA has not passed or if any public file or extract panel carries a private
  column.
- New open analytical extract `beoed_v0.3.0_open_extract.zip`: the entry, selection and
  survival panels (Parquet and Stata), the validation and QA reports, the price index and
  the code of the release commit. Fitted model objects are not included.
- `full_build.yml` stays read-only and keeps the staged files as a run artifact. The new
  `release.yml` is manual: it takes the artifact of a named successful build run, re-checks
  checksums, the QA flag and the version, and creates a draft release with write
  permission in that job only. `build.yml` is retired.
- Licence: CC BY 4.0 for BEOED's own public outputs and the extract, attributing CEPII
  BACI; the EPB-derived firm registry seed is excluded from that grant. Settled by the
  owner on 2026-12-11 (`LICENSING_DECISIONS.md`).
- `release_manifest.json` lists only files that exist, with size and SHA-256, and carries
  the version from `pyproject.toml`. `run_local_build.py` reports the value-capture stage
  as skipped, not failed, when there are no priors.
- Version labels aligned at v0.3.0 (`pyproject.toml`, `CITATION.cff`, site, manifest). The
  site's links to a guide PDF that did not exist now point to the methodology page.

**Tariff engine (pilot; status `pilot_unreconciled`)**
- Duty parsing: TARIC compound and specific duties (`12.8 % + 176.8 EUR DTN`, agricultural
  components) are refused rather than read as their percentage.
- A preference whose eligibility is not evidenced gets no rate, with status
  `scheme_eligibility_unverified`.
- Every output row carries `reconciliation_status`; the gate runs before anything is
  written, and nothing is labelled reconciled unless the gate passed for that row.
- The WITS fetcher archives response bytes untouched (hashes now match on Windows) and
  carries no contact address unless `BEOED_CONTACT` is set; the pilot's `--live` reads
  that archive instead of re-querying; observation-level attributes in live WITS
  responses are parsed. Details in `BUILD_STATUS.md`.

**Model and screening changes (owner's decisions of 2026-12-11)**

- Product percentiles: `product_scale_pct` is 0 below the USD 100,000 active-product floor
  and `product_breadth_pct` is 0 with no destinations; the rest are ranked among
  themselves. Changes `product_experience` and `trade_familiarity_index`; the entry and
  persistence models were refitted and revalidated.
- `import_dominance_flag` no longer requires USD 1 million of exports. Informational in
  this release: no screening class changes.
- No global ranked list. `beoed_public_sample.csv` is dropped;
  `beoed_public_screening_v02_sample.csv` is the single public sample, ranked within
  screening class, without the exploratory, excluded and latent endowment/recycling classes.
- Selection model: pair-clustered sandwich inference replaces the likelihood-ratio
  p-value; a sensitivity analysis reports the direct effect of destination gravity on
  persistence at which `rho` reaches zero. `rho` is reported as conditional on the
  exclusion restriction, not as a finding. The durable-entry score is labelled uncorrected.
- Figures and the record of each change are in `BUILD_STATUS.md`.

## v0.2.2 — duty-expression parsing and extract normalisation

The step between downloading an EU extract and running the reconciliation gate. Both new
modules exist to stop the same class of error: a number that looks like a duty rate but is
not one.

- `src/beod/tariffs/duty.py` — parses published duty expressions. `12.00 %` and `Free`
  become rates; specific (`20.7 EUR / 100 kg`), compound (`6.5 % + 20.7 EUR / 100 kg`) and
  capped (`12 % MAX 17 EUR / 100 kg`) expressions are refused with
  `specific_duty_not_ad_valorem`, because converting them needs a unit value the source does
  not publish. Handles the EU comma decimal. `summarise` reports the share of a schedule
  that is not purely ad valorem.
- `src/beod/tariffs/normalise.py` — turns a downloaded extract into the canonical shape,
  driven by a column map rather than a hardcoded schema, since no two publishers lay their
  columns out the same way. Resolves origin explicitly (erga omnes to MFN, a named country
  to that country, a country group to an unresolved beneficiary), rejects quotas and trade
  remedies as not being ordinary duties, and respects validity dates. Unusable rows are kept
  with the status that explains them rather than dropped.
- `scripts/normalise_tariff_extract.py` with `inspect` and `convert`, and `to_benchmark`
  to emit the extract the reconciliation gate reads.
- 30 further tests, mostly of refusal.

## v0.2.1 — production retrieval and the reconciliation gate

The pieces that turn the v0.2.0 pilot into something that can be run for real and trusted
when it is.

- `src/beod/tariffs/fetch.py` — cached, resumable retrieval. Every raw response is archived
  with its SHA-256 in a manifest before anything parses it, so a released figure traces back
  to the bytes a publisher served rather than to a parser's reading of them. A key already
  held is skipped, a 404 is recorded as a finding and not retried, a network failure is
  picked up next run, and requests are rate limited by default.
- `src/beod/tariffs/reconcile.py` — the gate that must pass before the extraction is
  widened. It compares the engine's resolved applicable rates against an independent extract
  of published duties and returns pass or fail. An empty comparison is explicitly not a
  pass; rows the engine declined to resolve are reported separately rather than counted as
  disagreements. `diagnose` offers hints about what a systematic gap is: a constant offset
  suggests an averaging-basis mismatch, a difference equal to the whole published rate on
  some products suggests a preference covering part of the subheading.
- `scripts/fetch_tariffs.py` with `--dry-run`, `--refresh` and a configurable delay;
  `--reconcile` and `--tolerance` on the pilot, which now exits non-zero on a failed gate.
- 17 further tests, using a fake session so caching, resumability and provenance are
  asserted without a network.

**Source finding added to the audit.** EU TARIC is the right second leg — it attaches
preferential duties to a geographical area, so the rate applicable to an origin is published
rather than inferred — and the Commission distributes the raw data in Excel through CIRCABC
with no public bulk API. The EU leg is therefore a periodic manual download feeding the file
adapter, which is fine for a research vintage and a poor fit for anything described as live.

## v0.2.0 — Trade Access & Tariff Engine (feasibility pilot)

A new analytical layer, not a new product. It measures whether Bangladesh actually has
favourable access to a product-market and how that compares with the competitors who matter
there, and joins the existing layers on `hs6 x destination_code x year`. Nothing in the
trade, product-space, capability, firm or execution layers is duplicated or changed.

**Status: feasibility pilot.** The MFN leg is verified against a live source. The
preferential leg is not yet obtainable and every measure that depends on it is correctly
reported as missing. See `docs/tariff_feasibility_audit.md` before drawing any conclusion
from an output.

- `src/beod/tariffs/schema.py` — official record type, status vocabulary, and the two rules
  enforced in code: published and derived values never share a column, and unknown treatment
  produces a missing value with a reason rather than a plausible number.
- `src/beod/tariffs/sources.py` — UNCTAD TRAINS adapter via the World Bank WITS SDMX API,
  verified working, with the dimension order confirmed against the published data structure.
  File adapters for EU Access2Markets, the UK Integrated Online Tariff and national customs,
  each rejecting an extract that arrives without its scheme, source and retrieval date.
- `src/beod/tariffs/concordance.py` — HS revision handling that maps only one-to-one
  correspondences and drops the rest with a reason, rather than splitting a tariff across a
  revision boundary without the trade weights that would require.
- `src/beod/tariffs/indicators.py` — preference margin, competitor gap and worst binding
  rival, graduation impact under dated scenarios, year-on-year access change, input-tariff
  exposure, and the attractive-but-tariff-constrained flag. No composite score.
- `scripts/build_tariffs_pilot.py`, `config/tariffs.yml`, templates for the three inputs
  that must be supplied, `docs/tariff_engine.md`, `docs/tariff_feasibility_audit.md`.
- 26 tests, most of them testing refusal: that a missing preference never becomes MFN, that
  an unevidenced scheme yields no margin, that a coverage gap never reads as a tariff change.

**Findings that shaped the design.** Preferential rates in TRAINS are keyed to beneficiary
groups such as L50 and A22 rather than to partner countries, so a Bangladesh-applicable rate
cannot be obtained from a partner-keyed query and requires separate evidence of group
membership in the year concerned. Bangladesh's LDC graduation is scheduled for 24 November
2026 but the General Assembly has not acted on a recommended extension, so the date is
modelled as a cited scenario rather than compiled in as a constant.

## v0.1.5

Correctness and identification. Four defects fixed, three modelling decisions that were
implicit made explicit and testable, and the documentation brought back into line with the
code.

**Breaking**
- `bd_product_log_export_import_ratio` was renamed in v0.1.4; nothing further changes here.
- The persistence outcome is now at least `k` of the years y+1..y+3 (k=2 by default)
  rather than the endpoint year alone. Persistence figures are not comparable with earlier
  releases; `active_at_endpoint` preserves the old definition in the panel.
- Entry, market-size and growth-base thresholds are expressed in base-year prices. With
  deflation enabled the eligible universe and the entry labels differ from v0.1.4.

**Defects fixed**
- An external `product_space` file merged over the internally computed `pci` and
  `density_bd`, producing `pci_x`/`pci_y` and killing the v0.2 build on the next line.
  External columns are now suffixed `_external` and both values survive.
- Value-capture priors merged without a uniqueness check: two rows for one HS2 chapter
  would silently multiply the product-market panel. Duplicates now raise.
- `stata/02_example_analysis.do` used `keep if market_cagr_5y > 0`, which in Stata retains
  every row where growth is missing — a large share of the file by construction.
- `stata/04_firm_product_links.do` used `egen ... = nvals()`, which requires egenmore from
  SSC and errors on a stock Stata. Replaced with the tag-and-total idiom.

**Prices**
- New `beod.deflation`: a chained Fisher index of world unit values built from BACI itself,
  with quantity-coverage screening, trimming, and coverage statistics written alongside.
  An external `data/external/deflator.csv` overrides it. Real columns are published beside
  the nominal ones; the model growth feature is real.
- New annual aggregate `world_product.parquet` (world value and quantity by HS6).

**Identification**
- New `beod.selection`: maximum-likelihood bivariate probit with selection, analytic
  gradients, and a likelihood-ratio test of rho = 0, plus the two-step inverse-Mills
  diagnostic. Verified against scipy for the bivariate normal CDF and against simulated
  panels with known rho. The report states whether an exclusion restriction was used and
  what that means for the estimate.
- New `make_selection_panel` retains the markets that did not enter, which is the frame the
  selection model requires; `make_survival_panel` is now a wrapper over its selected subset.
- New `feature_ablation`: holdout AUC with each feature block removed and with each block
  alone, so the share of performance carried by destination gravity is visible.
- `market_attractiveness` weights are centralised, and the QA report carries a Spearman
  sensitivity table against five alternative weightings.

**Value capture**
- Alongside domestic value in current exports, the build now reports the value in a stated
  counterfactual increment to destination-market share, which is the question an
  opportunity database is actually asked. Labelled a scenario with its assumed share.

**Documentation and packaging**
- `BEOED_Companion_Guide_v0.4.pdf` and `BEOED_Companion_Methodology_and_Navigation_v0.4.pdf`
  were byte-identical duplicates, both two versions stale, and the site's main call to
  action pointed at one of them. Replaced by a single `BEOED_Companion_Guide_v0.1.5.pdf`
  rewritten to the current vocabulary and model description.
- The Excel workbook and the website's JSON extracts are generated by `build_v03.py`
  instead of being maintained by hand, which is why they had drifted.
- Stata examples note that they run from the repository root; the firm example surfaces
  `sector_group`.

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

## v0.1.3a
Source-download resilience patch, prompted by CEPII returning HTTP 403 to a GitHub-hosted
runner on 3 September 2026 while fetching `BACI_HS12_V202601.zip`. No change to analytical
semantics or to the v0.1.3 data schema.
- `src/beod/download.py`: browser-like request headers and CEPII landing-page session
  priming; HTTP 403 is retried rather than treated as an analytical failure; ZIP archives
  are validated before an existing or cached file is accepted; range-resume is retained;
  clearer failure message, and the `BEOED_BACI_URL` override remains available.
- `.github/workflows/full_build.yml`: restores the BACI 202601 ZIP from the GitHub Actions
  cache; if absent, downloads and validates it in a dedicated step and saves it immediately,
  before the analytical build steps, so later rebuilds need not contact CEPII.

## v0.1.3
Capability-evidence revision. The v0.1.2 build passed its technical checks, but the
economic-content audit found that a single latest-year export value could be mistaken for
durable capability, and that the chapter-level manufacturing screen treated very different
production technologies as comparable (fabricated steel structures beside refined copper,
primary polymers, fertilizer and scrap). These were interpretation problems, not BACI
arithmetic problems.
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
- Unchanged: `market_attractiveness` remains a descriptive market-condition index, not
  export potential; product-space density remains statistical adjacency, not proof of
  feasibility; entry and persistence probabilities remain private; no domestic-value-added
  claim is inferred from the export/import diagnostics.

## v0.1.2
Screening-semantics revision. The v0.1.1 build passed formal QA, but the top of the public
sample still showed very large foreign markets such as passenger vehicles and raw
commodities, because `market_attractiveness` is a market-side measure and the sample could
be misread as an opportunity ranking.
- Separated market conditions from capability and product-space adjacency.
- Renamed readiness index to trade familiarity (`readiness_index` became
  `trade_familiarity_index`): export history does not prove technical readiness.
- Added product-scale and destination-breadth information and more careful growth-base
  treatment: five-year growth from a base below USD 1 million contributes neutrally to the
  attractiveness index, with raw CAGR and `market_growth_status` still visible.
- Added transparent capability classes in place of any black-box opportunity score:
  `established_rca`, `emerging_observed`, `adjacent_observed`, `latent_adjacent`,
  `distant_or_unobserved`. `latent_adjacent` always means feasibility validation is required.
- Split product-space adjacency between manufacturing and resource/endowment-dependent
  products, and added `screening_class` (established-product market gaps, emerging-product
  market gaps, adjacent manufacturing requiring validation, existing strong positions,
  resource/endowment cases requiring validation, exploratory).
- The private model receives absolute product/destination trade-scale features in addition
  to the percentile experience measures.
- Renamed survival probability to persistence probability and execution probability to
  durable entry score (`survival_probability_3y` became `persistence_probability_3y`;
  `execution_probability` became `durable_entry_score`).
- QA enforces minimum predictive performance and reports classification counts and
  destinations with missing ISO3.

## v0.1.1
- Fixed ISO3 metadata mapping and text encoding: BACI `country_iso3` is recognised and
  validated, and common mojibake such as `TÃ¼rkiye` is repaired conservatively.
- Product and destination percentile features are ranked over unique products and
  destinations rather than repeated product-market rows.
- Persistence (then "survival") predictors moved to the pre-entry year `y-1`.
- Made DuckDB portable (physical tables, usable without adjacent Parquet files) and added
  formal QA/model-validation gates covering keys, metadata, encoding, arithmetic, bounds,
  v0.2 coverage and DuckDB portability.
- Stata export made optional so it cannot invalidate the canonical Parquet/CSV outputs.
- Rolling out-of-time validation with PR-AUC, Brier baseline and skill, top-5% lift and
  capture, calibration intercept and slope, and ECE.
- Public v0.2 screening dataset exposing RCA, PCI and product-space components separately,
  with no combined public "opportunity score"; richer release manifest.
