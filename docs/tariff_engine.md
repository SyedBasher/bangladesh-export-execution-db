---
layout: default
title: "Trade Access & Tariff Engine"
description: "Schema, resolution rules and integration points for BEOED's market-access layer."
---

# Trade Access & Tariff Engine

> **Status at v0.3.0 (2026-12-11): pilot, `pilot_unreconciled`.** No rate has passed the
> reconciliation gate and no tariff output is part of the release. In the status
> vocabulary below, `observed` means a source published the rate; it does not mean the rate
> has been reconciled. Every output row also carries `reconciliation_status`, which is
> `reconciled` only for a row the gate compared and passed; until then it is
> `unreconciled_gate_not_run`, `unreconciled_gate_failed` or
> `unreconciled_not_in_benchmark`. Next steps: `proposals/tariff_next_round.md`.

An additional BEOED analytical layer that measures whether Bangladesh actually has
favourable market access to a product-market, and how that compares with the competitors who
matter there. It is not a separate platform: it joins the existing product, destination,
trade, capability and execution layers on `hs6 × destination_code × year` and adds nothing
that duplicates them.

The feasibility work behind it, including what each source was found to provide, is in
[the feasibility audit](tariff_feasibility_audit.html).

## Where it sits

```
product capability -> HS6 -> destination demand -> competition
    -> tariff and preference conditions -> execution probability
```

## Grain and the two governing rules

The official table is keyed `hs6 × hs_revision × destination × beneficiary × year × regime ×
scheme`. Regime is the legal basis on which a rate applies — MFN, preferential, or unknown —
and it stays in the key so that one product-market can carry an MFN rate, a Bangladesh
applicable rate and several competitors' rates without any of them overwriting another.

**Official and calculated never share a column.** `TariffRecord` refuses construction with a
calculated value class; `assert_no_calculated_in_official` refuses a frame carrying a derived
column into the official table. Derived measures live on separate frames produced by
`indicators.py`.

**The engine fails closed.** Where treatment is unknown, ambiguous, or rests on an HS
concordance that is not one-to-one, the rate is missing and a status says why. In particular
a missing preferential observation never becomes the MFN rate.

## Status vocabulary

| Status | Meaning |
|---|---|
| `observed` | A tariff authority published this rate (see `reconciliation_status` for whether it has been reconciled) |
| `no_observation` | The source was queried and returned nothing for this key |
| `ambiguous_multiple_bases` | Two or more rates apply and the source does not resolve which |
| `hs_concordance_ambiguous` | The code does not map one-to-one into HS2012 |
| `hs_revision_mismatch` | Another nomenclature, and no correspondence table supplied |
| `scheme_eligibility_unverified` | A preferential rate exists but membership is not evidenced |
| `source_not_loaded` | The input this measure needs has not been supplied |
| `specific_duty_not_ad_valorem` | The duty does not reduce to a percentage without a unit value |

## Running the pilot

```bash
python scripts/build_tariffs_pilot.py          # offline, from the parser fixture
python scripts/build_tariffs_pilot.py --live   # build from the fetch cache (run fetch_tariffs.py first)
```

Offline is the default. The fixture contains one observation retrieved from the live WITS
endpoint and several synthetic series that exercise paths the live endpoint would not
return; the synthetic rates are not real tariffs, and the run says so in its own report.

Outputs land in `data/private/tariffs/`: the official table, the margins, the competitor
gaps, the year-on-year access change, one file per graduation scenario that has a date, and
a JSON run report recording how many rows survived each gate and why the rest did not.

## Retrieval

```bash
python scripts/fetch_tariffs.py --dry-run   # print the query plan, fetch nothing
python scripts/fetch_tariffs.py             # fetch what is not already cached
python scripts/fetch_tariffs.py --refresh   # re-fetch everything
```

Every raw response is archived under `data/raw/tariffs` with its SHA-256 in a manifest, so a
released figure traces back to the bytes a publisher served. Re-running is cheap: a key
already held with a 200 or a 404 is skipped, and a network failure is retried next time.
Requests are rate limited by default, because the publishers are public institutions serving
this for free. This needs open outbound HTTPS and is not part of CI.

## Normalising a downloaded extract

The EU leg is a manual download and every publisher lays its columns out differently, so
the normaliser is driven by a column map rather than a hardcoded schema.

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

`inspect` prints the columns, a row sample and a proposed map; confirm it before
converting, because a wrong map produces a plausible table of wrong numbers rather than an
error. Four things the conversion does that matter:

**Duty expressions are parsed, not coerced.** `12.00 %` and `Free` become rates. A specific
duty (`20.7 EUR / 100 kg`), a compound duty (`6.5 % + 20.7 EUR / 100 kg`) and a capped one
(`12 % MAX 17 EUR / 100 kg`) do not, because expressing them as a percentage needs a unit
value the source does not supply. They are kept as rows carrying their raw expression, their
kind, and the status `specific_duty_not_ad_valorem`. The run report gives the share of the
schedule that is not purely ad valorem, which is the number to look at before describing a
market's average duty.

**Origin is resolved explicitly.** `Erga omnes` becomes an MFN row. A named country becomes
a preferential row for that country. A country group becomes a preferential row whose
beneficiary is unresolved until membership is evidenced — the same rule the WITS beneficiary
groups get, for the same reason.

**Quotas and trade remedies are not ordinary duties.** A row whose measure type mentions a
quota, anti-dumping, countervailing, safeguard or a prohibition is flagged rather than
recorded as the rate on ordinary imports.

**Validity dates are respected.** A measure that ended before the build year does not apply
to it, and one beginning mid-year is flagged rather than averaged across the year.

## The reconciliation gate

```bash
python scripts/build_tariffs_pilot.py --reconcile data/external/tariffs/eu_published_duties.csv
```

The engine computes a margin from two legs published by different bodies. If a leg is
misaligned — a different nomenclature, a different averaging basis, a scheme that turns out
not to apply — the margin still looks reasonable, and nothing inside the engine can detect
it, because every input is internally consistent. The only check that works is against the
authority that publishes the duty itself.

The gate compares the engine's resolved rates against an independent extract and exits
non-zero on a failure. An empty comparison is not a pass. Rows the engine declined to
resolve are reported separately rather than counted as mismatches. Widen the extraction only
after it passes.

## What must be supplied

Three inputs are templates in `data/templates/` rather than shipped data, because each is
either third-party licensed or an assertion that needs evidence:

- `hs_correspondence.csv` — WCO or UNSD correspondence tables, to carry observations from
  another nomenclature into HS2012.
- `scheme_eligibility.csv` — one row per beneficiary, scheme and year, each with a link to
  the granting authority's published beneficiary list. Without it every preferential rate is
  `scheme_eligibility_unverified`.
- `input_linkage.csv` — output-to-input mapping with weights summing to one per product,
  from an input-output table, a SAM, or a documented bill of materials.

Preferential rate extracts from EU Access2Markets, the UK Integrated Online Tariff or a
national customs authority go to `data/external/tariffs/` and are enabled in
`config/tariffs.yml`. The file adapter rejects any extract missing its scheme, source and
retrieval date.
