# Apply v0.1.5 through v0.2.2 — your repo is still on v0.1.4

> **Historical.** These instructions were applied on 2026-12-11; the repository is now on
> v0.3.0. Files named below as deleted no longer exist. See `README.md` and `CHANGELOG.md`.

Your GitHub `main` is at commit `aa91f62`, which is v0.1.4. The v0.1.5 archive was never
applied, so **this one archive takes you from v0.1.4 to v0.2.0 in a single step** and
contains both releases. Nothing from v0.1.5 is lost by skipping straight here.

Extract over the repository root. Then delete these four files on GitHub, which an archive
cannot do for you:

- `docs/BEOED_Companion_Guide_v0.4.pdf`
- `docs/BEOED_Companion_Methodology_and_Navigation_v0.4.pdf`
- `docs/BEOED_Companion_Guide_v0.4.tex`
- `APPLY_THESE_CHANGES.md`  (the v0.1.4 note, superseded by this file)

Then `python -m pytest -q`. It should report **119 passed**. No CI run is needed and none is
triggered by this; everything here runs locally.

New dependency: none. The tariff engine and the selection model use numpy, pandas and scipy,
all of which the project already required.

---

# Part 0 — v0.2.1: what to actually run, in order

```bash
python scripts/fetch_tariffs.py --dry-run     # 35 requests; review before running
python scripts/fetch_tariffs.py               # archives raw responses with SHA-256
python scripts/build_tariffs_pilot.py --live  # builds from the cache
```

Retrieval is cached and resumable, so re-running costs nothing for what you already hold and
a failure partway through does not discard the rest. It needs open outbound HTTPS to
wits.worldbank.org; it is not part of CI and does not need to be.

Then normalise the EU extract you downloaded, and run the gate against it:

```bash
python scripts/normalise_tariff_extract.py inspect data/external/tariffs/taric.xlsx
python scripts/normalise_tariff_extract.py convert data/external/tariffs/taric.xlsx \
    --year 2022 --destination EUN --destination-code 918 --nomenclature HS2017 \
    --source EU_TARIC --source-url https://ec.europa.eu/taxation_customs/dds2/taric/ \
    --product-code "Goods code" --duty "Duty expression" \
    --origin "Geographical area" --measure-type "Measure type" \
    --valid-from "Start date" --valid-to "End date" --country-map countries.csv \
    --out data/external/tariffs/eu_official.csv \
    --benchmark data/external/tariffs/eu_published_duties.csv
```

Run `inspect` first and check the proposed column map against your file. A wrong map does
not error; it produces a plausible table of wrong numbers, which is the worst outcome
available here.

Watch two numbers in the conversion report. `share_not_ad_valorem` is the fraction of the
schedule that is specific or compound and therefore has no percentage — quote it whenever
you quote an average duty for the market. And `unresolved_origin_groups` lists the country
groups whose membership you still need to evidence before any rate keyed to them can be
used.

Then the gate:

```bash
python scripts/build_tariffs_pilot.py --reconcile data/external/tariffs/eu_published_duties.csv
```

It exits non-zero if the engine's resolved rates disagree with the published duties by more
than a quarter of a percentage point. **Do not widen the extraction until it passes.** An
empty comparison is not a pass — that is the failure mode that would otherwise let a broken
chain through while every number on screen looked fine.

For the EU extract itself: TARIC is the right source, because it attaches preferential
duties to a geographical area, so the rate applicable to Bangladesh is a published fact
rather than an inference. The Commission distributes the raw data in Excel through CIRCABC,
and there is no public bulk API, so this is a periodic manual download feeding the file
adapter. That is fine for a research vintage and a poor fit for anything you describe as
live — worth deciding which you are claiming before you claim it.

---

# Part A — v0.2.0: the Trade Access & Tariff Engine

Read `docs/tariff_feasibility_audit.md` first. The short version is below; the audit is the
document that matters, because it records what each source was actually found to provide
rather than what it is reputed to provide.

## What is verified, and what is not

**Verified working.** UNCTAD TRAINS through the World Bank WITS SDMX API returns HS6 tariff
observations with the nomenclature (H0–H6), the tariff type, the underlying line counts and
the min and max rate attached. The dimension order was confirmed against the published data
structure rather than copied from an example. One retrieved observation is embedded in the
parser's test fixture and asserted on: United States, World, product 010120, year 2000,
simple-average MFN 2.825 per cent, nomenclature H1, four MFN lines.

**The binding finding.** Preferential rates in TRAINS are recorded against *beneficiary
groups* — `L50` and `L77` "LDC 51 Countries", `A22` "GSP for LDC Beneficiaries: USA 2014",
and so on — not against partner countries. Every query keyed on Bangladesh as partner
returns 404, across reporters, years and products. So a Bangladesh-applicable preferential
rate is not obtainable from this API path at all, and obtaining it elsewhere still requires
separate evidence that Bangladesh was in the relevant group in the relevant year. The group
names are themselves dated, which tells you membership is not stable.

**Consequence you should expect when you run it.** The pilot currently produces MFN rates
and *no* Bangladesh applicable rate, and therefore no preference margins. That is the design
working, not a bug. The engine refuses to fall back to MFN, because assuming Bangladesh pays
the MFN rate would erase the entire margin the engine exists to measure while looking like a
finding.

**Not verified.** The EU Access2Markets and UK Integrated Online Tariff endpoints could not
be reached from this environment — the UK API is disallowed to the fetcher by the service's
robots.txt, and Access2Markets is a query interface rather than a bulk endpoint. That is a
limitation of my environment and of automated-access terms, not evidence the data is
unavailable. Both are wired as file adapters; supplying an extract is the only step left.

## The design rules, enforced in code rather than in comments

Published values and derived values never share a column. `TariffRecord` refuses
construction with a calculated value class, and `assert_no_calculated_in_official` refuses a
frame carrying a derived column into the official table.

The engine fails closed. Unknown, ambiguous or non-concordable treatment produces a missing
value and a status code saying which, from a fixed vocabulary of eight. A product-market
with no tariff data is recorded as *not assessed*, which is a different thing from
unconstrained and has its own column.

HS revisions are mapped only where the correspondence is one-to-one in both directions.
Anything else is dropped with `hs_concordance_ambiguous`, because splitting a tariff across
a revision boundary needs trade weights the tariff source does not provide.

There is no composite market-access score. Each measure is in percentage points of duty and
means something; an index would throw that away.

## LDC graduation

I checked the current position rather than assuming it. Graduation is scheduled for 24
November 2026 under General Assembly resolution 76/8, but on 18 February 2026 Bangladesh
requested an extension, the CDP concluded one "would be appropriate", and on 21 July 2026
ECOSOC recommended the General Assembly act before 24 November 2026. The Assembly has not
acted.

A date that the General Assembly may change is not a constant. `config/tariffs.yml` carries
named scenarios, each with its source URL and the date recorded. The `extension_recommended`
scenario deliberately has no date, and the pilot skips it rather than inventing one — you
will see it under `graduation_scenarios_skipped_no_date` in the run report.

## Three inputs you must supply

Templates are in `data/templates/`, each with a header row and an explicitly marked example
row that is not data:

- `hs_correspondence.csv` — WCO or UNSD correspondence tables. Third-party licensed, so not
  shipped. Without it, observations in any nomenclature other than HS2012 are dropped.
- `scheme_eligibility.csv` — one row per beneficiary, scheme and year with a link to the
  granting authority's own beneficiary list. Without it every preferential rate is
  `scheme_eligibility_unverified` and no margin is computed.
- `input_linkage.csv` — output-to-input weights summing to one, from an IO table, a SAM or a
  documented bill of materials. HS proximity is refused as a substitute.

## The order I would go in

Prove the second leg before widening anything. Take the EU, pull applicable duties for the
seven pilot products, and confirm the margins the engine computes match what the Commission
publishes. If that reconciliation fails, nothing downstream is worth scaling. Then add the
eligibility and correspondence files, then the five pilot destinations, then the products
covering the bulk of export value, and only then full HS6.

Do not let the tariff variables into the entry and persistence models yet. Coverage is
currently correlated with which markets have preferences, and a feature whose missingness
correlates with the outcome will flatter the model.

---

# Part B — v0.1.5, included here because you skipped it

## What breaks compared with v0.1.4

**Persistence is redefined.** It now counts at least 2 of the 3 years y+1..y+3 at or above
the threshold, rather than inspecting y+3 alone. A relationship that held for two years and
lapsed in the third used to score as a complete failure while a single-year blip counted as
an entry. Persistence numbers are not comparable with earlier releases; the old definition
survives in the panel as `active_at_endpoint` if you want to compare.

**Thresholds are real, not nominal.** Entry, market size and the growth base are expressed
in base-year prices and converted to each year's nominal equivalent. With deflation on, the
eligible universe and the entry labels differ from v0.1.4. Set `deflation.enabled: false`
in `config/build.yml` to reproduce the old behaviour.

---

## The four breakages, fixed

The external `product_space` file merged over the internally computed `pci` and
`density_bd`, producing `pci_x`/`pci_y`, after which `pci` no longer existed and the v0.2
build died on the next line. External columns are now suffixed `_external`; both values
survive so they can be compared.

Value-capture priors merged with no uniqueness check, so two rows for one HS2 chapter would
silently multiply the product-market panel. Duplicates now raise before the join.

`stata/02_example_analysis.do` used `keep if market_cagr_5y > 0`. Stata treats missing as
larger than any number, so that retained every row with missing growth — a large share of
the file by construction. Fixed, with the reason in a comment so it does not come back.

`stata/04_firm_product_links.do` used `egen ... = nvals()`, which ships in Nick Cox's
egenmore on SSC and errors on a stock Stata. Replaced with tag-and-total.

---

## Prices

`src/beod/deflation.py` builds a chained Fisher index of world unit values from the same
BACI archive the rest of the build uses, so a release stays reproducible from one pinned
source. A new annual aggregate, `world_product.parquet`, carries world value and quantity
by HS6.

The honest caveat is in the module docstring and the methodology: BACI quantity units are
heterogeneous and missing for part of world trade, so a unit value is not a price. The
index uses only lines whose quantity coverage clears a threshold, trims extreme year-on-year
ratios, and writes its coverage statistics alongside itself in
`data/derived/price_index.parquet`. If you would rather use an external series, drop
`data/external/deflator.csv` with columns `year` and `price_index` and it is used verbatim.

Verified by construction: on synthetic world trade inflating at a known 5% a year, the
index recovers 100 × 1.05⁶ to within 0.1%; on flat prices it stays at 100.

---

## The selection problem

`src/beod/selection.py` estimates the correlation between the entry and persistence errors
rather than assuming it is zero. Both estimators are there: the Van de Ven–Van Praag
two-step with the inverse Mills ratio, and a maximum-likelihood bivariate probit with
analytic gradients and a likelihood-ratio test of ρ = 0. The ML figure is the one to quote.

`make_selection_panel` is new and is what the model needs: every market eligible to enter at
y, including those that did not, with the persistence outcome observed only where entry
occurred. `make_survival_panel` is now a wrapper over its selected subset.

Verification, because this is the part where a subtle error would be invisible: the
bivariate normal CDF matches scipy to 1e-15; the analytic gradient matches finite
differences to 1e-6; and on simulated panels the estimator recovers ρ = 0.5 as 0.508,
ρ = −0.4 as −0.392, and ρ = 0 as 0.022 with p = 0.43.

**One thing you need to decide.** Those recovery figures are with an exclusion restriction.
With the same regressors in both equations — which is the default, because there is no
obviously defensible exclusion here — ρ at a true zero comes back as about 0.10 rather than
0.02, because identification then rests on functional form alone. The report says which case
applies and the methodology explains it, but the estimate would be materially better if you
can justify one variable that plausibly affects entry and not persistence-given-entry.
`supplier_hhi` and `top_supplier_share` are the candidates I would consider; the config key
is `validation.selection_exclusion`. I have deliberately left it empty rather than choose
for you.

---

## How much of the model is gravity

`feature_ablation` refits on the same embargoed split with each block of features removed,
and with each block alone, reporting each block's share of the full model's lift over 0.5.
The blocks are market structure, destination gravity and product capability. This runs on
every build and lands in `models/validation_report.json`.

If destination gravity alone reproduces most of the lift, the accurate description of the
product is narrower than "execution probability". Better to find that out from your own
report than from a client.

---

## Smaller things

Value capture now reports domestic value in a stated counterfactual increment to
destination-market share, beside the existing figure for current exports — the first is what
an opportunity database is actually asked. It is labelled a scenario with its assumed share
attached, and the share sits in `config/build.yml`.

`market_attractiveness` weights are centralised in one constant, and the QA report carries a
Spearman sensitivity table against five alternative weightings, with a warning if the worst
alternative correlates below 0.80. That turns "why these weights?" from a soft spot into a
demonstration.

The Excel workbook and the website's two JSON extracts are now generated by
`scripts/build_v03.py`. They had drifted precisely because they were maintained by hand.

The QA gate also gained a controlled-vocabulary check in v0.1.4 that still applies: any
screening class, capability status, evidence status or feasibility archetype the build emits
that the data dictionary does not define fails the release.

---

## Still not verified

The full pipeline needs the CEPII BACI archive, so everything above is covered by 46 unit
and smoke tests rather than by a production run. The first full build after this release
should be treated as a fresh baseline: expect entry AUC to move again now that thresholds
are real and the eligible universe has changed, and re-calibrate the thresholds in
`config/build.yml` from that run rather than treating a failure as a regression.

On the BACI download: `src/beod/download.py` still sends a fabricated Chrome user-agent and
primes the CEPII landing page to get past 403s. I have not changed it, because changing it
would break your CI, but it remains the one thing in the repository I would not want to have
to explain to CEPII. Caching the archive from a machine that is entitled to it, or a short
email asking about programmatic access, removes the question.
