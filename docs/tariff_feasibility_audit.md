---
layout: default
title: "Tariff engine: feasibility audit"
description: "What each tariff source was actually found to provide, the schema that follows from it, and what a production build would still need."
---

# Trade Access & Tariff Engine — feasibility audit

> **Status at v0.3.0 (2026-12-11):** the layer is a pilot, `pilot_unreconciled`. The MFN leg
> has been fetched from WITS for the seven pilot products; no preferential leg and no HS
> correspondence table are loaded, so the reconciliation gate has compared nothing. No
> tariff output is part of the release. Next steps: `proposals/tariff_next_round.md`.
> The audit below is dated 23 September 2026 and describes the sources, not results.

This is the audit that precedes the extraction, not a summary of one. Every statement below
about what a source provides was checked against the live endpoint on 23 September 2026;
where a source could not be reached, that is recorded as a limitation of the check rather
than as a property of the source.

## 1. Sources, and what each one actually gives

**UNCTAD TRAINS through the World Bank WITS SDMX API — verified working.** The dataflow
`DF_WITS_Tariff_TRAINS` returns tariff observations at HS6 keyed on
`FREQ.REPORTER.PARTNER.PRODUCTCODE.DATATYPE`, with `startperiod` and `endperiod`. The
dimension order was confirmed against the published data structure for
`WBG_WITS/TARIFF_TRAINS` rather than inferred from an example. Each observation carries the
attributes that make it usable as evidence: `TARIFFTYPE` (MFN or preferential),
`NOMENCODE` (H0 to H6, so the nomenclature is stated rather than guessed),
`OBS_VALUE_MEASURE` (simple or weighted average), `MIN_RATE`, `MAX_RATE`,
`TOTALNOOFLINES`, `NBR_MFN_LINES` and `NBR_PREF_LINES`. A retrieved example, reproduced in
the parser's test fixture: reporter 840, partner 000, product 010120, year 2000, simple
average MFN 2.825 per cent, nomenclature H1, four MFN lines.

The line counts matter more than they look. An HS6 figure is an average over national
tariff lines, and `NBR_PREF_LINES` against `NBR_MFN_LINES` tells you how much of that
average rests on a preference — which is the difference between a product where the
preference is general and one where it covers a fraction of the subheadings.

**The preferential leg is not obtainable from a partner-keyed query.** This is the
audit's central finding. Queries with Bangladesh (050) as partner return 404 for every
reporter, year and product combination tried, including years where the MFN series is
dense. The reason is visible in the WITS country list: preferences are recorded against
*beneficiary groups*, not individual partners. The list contains entries such as `L50` and
`L77` ("LDC 51 Countries"), `L38` ("LDC Beneficiaries"), `A17` and `A18` ("LDC
Beneficiaries in 2014"), and granter-specific groups including `A20` ("GSP for LDC
Beneficiaries: Japan 2014"), `A22` ("GSP for LDC Beneficiaries: USA 2014") and `A24`
(Norway). All are marked `ispartner=1`, `isreporter=0`.

Two consequences follow, and the engine is built around both. Establishing the rate
Bangladesh faces requires the preferential observation for the right group *and* evidence
that Bangladesh was in that group in that year — the group names are themselves dated, which
tells you the membership is not stable. And group-keyed queries on the SDMX dataflow were
also refused in testing, so even the first half is not available through the API path that
serves MFN. The practical route to preferences is the WITS bulk download or the UI export,
or a national source.

**EU TARIC — the authoritative EU source, retrievable but not through an API.** The
Commission's Taxation and Customs Union pages state that TARIC raw data is freely available
in Excel format through a CIRCABC distribution, alongside the TARIC consultation interface
at `https://ec.europa.eu/taxation_customs/dds2/taric/taric_consultation.jsp`, and that the
data is transmitted daily to national administrations. No public web service or bulk API is
documented. TARIC records tariff preferences as measures, which is what makes it the right
second leg: a preferential duty in TARIC is attached to a geographical area, so the rate
applicable to an origin is a published fact rather than an inference.

The practical consequence is that the EU leg is a periodic manual download feeding the file
adapter, not an automated pull. That is acceptable for a quarterly or annual research
vintage and is a poor fit for anything claiming to be live, which is worth being explicit
about before the engine is described to anyone.

The EU Open Data Portal listing for the same dataset could not be read from this
environment: the portal is a client-rendered application and the fetcher receives only the
page shell. That is a limitation of the audit environment, not a statement about the
dataset.

**EU Access2Markets and the UK Integrated Online Tariff — documented, not auto-retrieved.**
Both publish applicable preferential duties by product and origin, which is exactly the
second leg. Neither was retrievable from this environment: the UK API is disallowed to the
fetcher by the service's `robots.txt`, and Access2Markets is a query interface rather than a
bulk endpoint, with its open-data listing on the EU portal. Note the distinction — this is a
limitation of the audit environment and of automated access terms, not evidence that the
data is unavailable. Both are wired as file adapters with a required provenance column set,
so supplying an extract is the only remaining step.

**What was deliberately not used.** No tariff is inferred from trade values anywhere in the
engine. Implied duty computed from customs revenue over import value is a tempting fallback
and a thoroughly unreliable one: it confounds exemptions, specific duties, valuation
practice and preference utilisation, and it would produce exactly the kind of number this
database exists not to publish.

## 2. Schema

The grain is `hs6 × destination × year × regime`, where regime is the legal basis on which
a rate applies. Keeping regime in the key rather than collapsing it is what lets one
product-market carry an MFN rate, a Bangladesh applicable rate and several competitors'
rates without any overwriting another.

Two rules are enforced in code rather than by convention. Published values and derived
values never share a column: `TariffRecord` refuses construction with a `CALCULATED` value
class, and `assert_no_calculated_in_official` refuses a frame carrying a derived column into
the official table. And the engine fails closed: where treatment is unknown, ambiguous, or
rests on a concordance that is not one-to-one, the rate is missing and a status says why.

Official fields: `rate_ad_valorem_pct`, `rate_measure`, `rate_min_pct`, `rate_max_pct`,
`tariff_lines_total`, `tariff_lines_preferential`, `tariff_lines_mfn`, `scheme_name`,
`beneficiary_group_code`, `effective_from`, `effective_to`, `source`, `source_url`,
`source_vintage`, `retrieved_at`, `hs_revision`, `value_class`, `status`.

Derived fields, on a separate frame: `bd_preference_margin_pp`,
`tariff_gap_vs_competitor_pp`, `worst_competitor_gap_pp`, `post_graduation_rate_pct`,
`graduation_margin_loss_pp`, `market_access_change_pp`, `input_tariff_exposure_pct`,
`attractive_but_tariff_constrained`.

Status codes: `observed`, `no_observation`, `ambiguous_multiple_bases`,
`hs_concordance_ambiguous`, `hs_revision_mismatch`, `scheme_eligibility_unverified`,
`source_not_loaded`, `specific_duty_not_ad_valorem`.

## 3. HS versions and concordance

BEOED's trade core is HS2012. Tariff observations arrive in whatever nomenclature the
reporter used, and TRAINS states it per observation. A 2022 observation is typically HS2017
or HS2022 and cannot be pasted onto an HS2012 product.

The strategy is deliberately narrow. Codes already in HS2012 pass through. Codes in another
revision are mapped only where an official correspondence table makes the relationship
one-to-one in both directions. Everything else is dropped with
`hs_concordance_ambiguous`, because splitting a tariff across a revision boundary requires
trade weights the tariff source does not supply, and averaging across a split would put a
fabricated rate into a database whose entire claim is provenance. Where no correspondence
table has been supplied at all, the status is `hs_revision_mismatch` — a different problem
with a different fix, so it gets its own code rather than being folded into ambiguity.

The correspondence table itself is not shipped: WCO and UNSD publish these under their own
terms. `data/templates/hs_correspondence.csv` carries the required columns.

## 4. Bangladesh applicable tariffs

The resolution rule, in `build_applicable_rates`, is the part of the engine most likely to
be got wrong elsewhere, so it is worth stating exactly. A preferential rate is used only
when there is an official preferential observation for Bangladesh **and** membership of that
scheme in that year is evidenced. Absent either, the applicable rate is missing.

It never falls back to MFN. Bangladesh faces MFN in some markets and a preference in others;
assuming the former would erase the margin the engine exists to measure while looking like a
finding. This is tested directly: with an EU preferential observation present but no
membership evidence, the margin is `NaN` and the status reads
`scheme_eligibility_unverified`; with evidence supplied, the same data yields a margin.

Eligibility is also not the same as usability, and the schema keeps them apart. Rules of
origin, documentary requirements, product exclusions and quota arrangements all sit between
a country appearing on a beneficiary list and an exporter actually landing goods at the
preferential rate. The engine records what was checked in `eligibility_evidence` and makes
no claim beyond it. Rules of origin in particular are kept conceptually separate from rates
and are not modelled as a number.

## 5. Competitor tariffs

Identical machinery, run per competitor. The competitor set is a deliberate choice rather
than every exporter in the market: an average over all suppliers would be dominated by
countries that ship nothing and would hide the single rival whose access actually binds.
Sets are configured per sector in `config/tariffs.yml` — Vietnam, India, Turkey and Cambodia
for knitwear; India, Vietnam, China and Indonesia for leather goods, and so on.

## 6. The calculations

Preference margin, in percentage points:

```
bd_preference_margin_pp = mfn_rate_pct - applicable_rate_pct
```

computed only where both legs are official observations for the same product, market and
year. Zero is a real answer, not a missing one: a preference worth nothing in a market is a
finding.

Duty disadvantage against a competitor:

```
tariff_gap_vs_competitor_pp = bd_applicable_rate_pct - competitor_applicable_rate_pct
```

Positive means Bangladesh pays more. `worst_competitor_gap_pp` takes the maximum across the
configured set and names the rival.

Graduation impact under a scenario:

```
graduation_margin_loss_pp = post_graduation_rate_pct - applicable_rate_pct
```

Market access change between adjacent observed years:

```
market_access_change_pp = applicable_rate_pct(t) - applicable_rate_pct(t-1)
```

computed only where both years are observed and genuinely adjacent, so a gap in coverage
never reads as a tariff change.

Input-tariff exposure:

```
input_tariff_exposure_pct = sum_i w_i * bd_import_tariff_i,     sum_i w_i = 1
```

computed only against a supplied output-to-input mapping whose weights sum to one, and only
where every input in the mapping has a tariff. A partial exposure is not the exposure, so it
is returned missing. HS proximity is explicitly not accepted as a linkage: two products
sharing a chapter tells you nothing about whether one is an input to the other.

There is no composite market-access score. Each measure above has a unit and an
interpretation — percentage points of duty — and an index would discard exactly that.

## 7. LDC graduation

Bangladesh's graduation is scheduled for 24 November 2026 under General Assembly resolution
76/8. On 18 February 2026 Bangladesh requested an extension of the preparatory period under
the crisis-response provision; the Committee for Development Policy concluded that an
extension "would be appropriate, provided that Bangladesh makes significant progress during
this period on domestic reforms"; and on 21 July 2026 ECOSOC adopted a decision recommending
that the General Assembly act before 24 November 2026. As of this audit the Assembly has not
acted.

A date that may be changed by act of the General Assembly is a scenario with a citation, not
a constant to compile into an engine. `config/tariffs.yml` therefore carries named
scenarios, each with its own source URL and the date it was recorded. Two ship: the
scheduled date, and the recommended extension, which deliberately carries no date at all and
which the pilot skips rather than filling in — the run reports it under
`graduation_scenarios_skipped_no_date`.

Where the successor treatment is published — a standard GSP rate, or a transition
arrangement — it is used. Where it is not, the successor defaults to MFN, which is the legal
floor for an exporter with no preference, and the row is marked
`assumed_mfn_no_successor_published` so a default is never mistaken for a published rate.

## 8. Integration with BEOED

The engine adds a layer and duplicates nothing. It joins to the existing product-market
records on `hs6 × destination_code × year` and slots into the chain the database is built
around:

```
product capability -> HS6 -> destination demand -> competition
    -> tariff and preference conditions -> execution probability
```

The immediate join is `flag_attractive_but_tariff_constrained`, which brings
`market_attractiveness` and `capability_status` from the complexity screening layer together with
the worst competitor gap. It fires where a product-market is in the top quantile of
attractiveness, is not capability-distant, and faces a disadvantage of at least a configured
number of percentage points. A product-market with no tariff data is not flagged as
unconstrained — it is recorded as not assessed, which is a different thing and has its own
status column.

The natural next integration, deliberately not done yet, is to let the tariff variables
enter the entry and persistence models. They should not until coverage is wide enough that
their absence is not itself correlated with the outcome.

## 9. Gaps and limitations

The preferential leg is the binding gap. Until an Access2Markets, UK Tariff or national
extract is supplied, the engine reports MFN rates and no Bangladesh applicable rate, and
every downstream measure is correctly missing. That is the design working, but it means the
pilot presently demonstrates the machinery rather than measuring Bangladesh's market access.

Scheme eligibility by year is a second gap, currently a template file. Rules of origin are a
third and are not modelled at all: they are a legal test, not a rate, and folding them into a
number would misrepresent them.

An HS6 tariff is an average over national tariff lines, and an average duty is not the duty
on a consignment. Specific and compound duties do not reduce to an ad valorem rate without
a unit value, which is why the status vocabulary carries `specific_duty_not_ad_valorem` and
why `duty.py` refuses them rather than converting. A specific duty of 20.7 euro per 100
kilograms is a 2 per cent duty on goods worth 1,000 euro per 100 kg and a 20 per cent duty
on goods worth 100; choosing between those requires a unit value the tariff source does not
publish. The normaliser reports the share of a schedule that is not purely ad valorem, and
that share should be quoted whenever an average duty for a market is quoted. Quotas, seasonal rates and trade remedies are outside the
current scope and would need their own fields rather than adjustments to these.

Finally, this audit could not reach the UK and EU endpoints from its own environment. Their
suitability is assessed from their published documentation and access terms, which is a
weaker basis than the direct verification behind the WITS findings, and it should be
confirmed on a machine with open egress before either is relied on.

## 10. Path to production

Prove the second leg before widening anything. Take one destination where the preferential
rate is obtainable — the EU is the obvious first, given EBA and the TARIC extract — pull the
applicable duties for the seven pilot products, and confirm that the rates the engine
resolves match what the granting authority publishes.

That reconciliation is now a gate rather than an intention. `src/beod/tariffs/reconcile.py`
compares the engine's resolved applicable rates against an independent extract of published
duties and returns a pass or a fail; the pilot exits non-zero on a failure. Three of its
behaviours matter. A tolerance of a quarter of a percentage point admits rounding and
little else. Rows the engine declined to resolve are reported separately rather than counted
as disagreements, so nobody is pushed toward loosening the checks that make the output
worth having. And an empty comparison is explicitly not a pass — which is the failure mode
that would otherwise let a broken chain through while every number on screen looked fine.

`diagnose` offers cheap hints about what a systematic disagreement is: a constant offset
across many products usually means a different averaging basis or a missing component of the
duty, while a difference that is zero for some products and equal to the whole published rate
for others usually means a preference covering part of the subheading.

Then add the eligibility file with its evidence links, and the HS correspondence table, which
together unlock the fail-closed paths that are currently holding most rows back. Widen to the
five pilot destinations, then to the product set that covers the bulk of Bangladesh's export
value, and only then to full HS6 coverage.

Retrieval itself is now cached and resumable. `scripts/fetch_tariffs.py` archives every raw
response with its SHA-256 in a manifest before anything parses it, so a released figure
traces back to bytes a publisher served rather than to a parser's reading of them; a key
already held is skipped, a 404 is recorded as a finding and not retried, and a network
failure is picked up on the next run. The pilot's 35 requests are one per reporter-product
pair across the whole year range, because WITS returns a year range in one response.

Two operational notes. Tariff data is a vintage product: rates change mid-year and are
revised retrospectively, so releases should pin a retrieval date and never silently
overwrite an earlier vintage — the schema already carries the fields for this. And the
quantity of requests involved in full coverage is large enough that it should be run against
a cached bulk download rather than by iterating the API, which is both faster and better
manners toward the publisher.
