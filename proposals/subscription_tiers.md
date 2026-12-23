# Proposal: BEOED free and subscriber tiers

> **Owner's decision (2026-12-24): Partly decided.** See "Owner's decisions (2026-12-24)" at the end.

Status: **proposal for the owner's decision.** Drafted 2026-12-11. Only the free/paid split
of the GitHub Release is implemented (`scripts/stage_release.py`,
`.github/workflows/release.yml`). Nothing here adds payment handling, and none is proposed.

## Tiers

### Free (GitHub Release, CC BY 4.0)

Attached to each release; the build and the publishing workflow refuse anything else.

- Five previews of the complexity screening table: the top 25 rows of each class
  (established gaps, emerging products, adjacent manufacturing, process industry, recent
  export signals), ranked within that class.
- The complexity tables `product_space_latest.parquet` and `eci_latest.parquet`.
- The open analytical extract: the entry, selection and survival panels (identifiers, the
  nine model features, realised outcomes), the validation and QA reports, the price index,
  and the code of the release commit.
- `release_manifest.json` and `SHA256SUMS`.
- In the repository: the EPB-derived firm registry seed (not under CC BY; EPB's terms).

### Subscriber (Mangrove Intelligence, info@mangroveintel.com)

- The full screening tables: `beoed_public_latest` and `beoed_public_screening_v02`
  (171,260 HS6 x destination rows each; Parquet, CSV, Stata) and `beoed_public.duckdb`,
  plus the full per-class ranked lists (up to 1,000 rows each as built) and the 5,000-row
  cross-class screening sample.
- Entry probabilities (`entry_probability_3y`, from `data/private/product_market_latest.parquet`).
- The durable-entry ranking (`durable_entry_score`, 164,356 of 171,260 rows; the rest are
  pairs already at or above the entry threshold). Delivered with its label
  `uncorrected_for_selection` and the validation report.
- Product and sector briefs, prepared on request.

### Not offered in either tier (owner's decision needed to change)

- **Persistence probabilities.** Not on the subscriber list. The QA gate's one warning is
  the persistence model's calibration intercept of 0.63 on the out-of-time holdout
  (`models/qa_report.json`); its holdout AUC is 0.695 [0.663, 0.728]. If offered, they
  should carry that warning.
- **Candidate firm matches.** Private; also derived from EPB records, whose reuse terms
  are unverified.
- **Value capture** (not built: no documented priors) and **the tariff layer** (pilot,
  `pilot_unreconciled`).

## What is delivered by hand now

Nothing below needs new code; all of it exists after a local build.

| Item | Source after a build | Delivery |
|---|---|---|
| Full screening tables | `data/public/beoed_public_latest.*`, `beoed_public_screening_v02.*`, `beoed_public.duckdb` | Files sent per subscriber with the release's `release_manifest.json`, whose SHA-256 entries identify the exact files. |
| Entry probabilities and durable-entry ranking | `data/private/product_market_latest.parquet` | A column subset (keys, `entry_probability_3y`, `durable_entry_score`, `durable_entry_score_basis`) exported by hand. A small export script would reduce error; it is a new feature and is not written. |
| Briefs | Written by hand from the tables and the validation report | Per request. |

Each delivery should state the release version (v0.3.0), the BACI vintage (202601) and
the validation figures that apply, and should quote the pair-blocked figures, as the
release notes do.

## What would later need the Mangrove API gateway

- Filtered queries (one product, sector or destination) instead of whole files.
- Subscriber authentication and keys, and revocation.
- Usage logging per subscriber.
- Serving a new release to all subscribers when CEPII issues the next BACI vintage.
- Rate limits.

Payment would stay outside BEOED and outside the gateway's scope here.

## Points for the owner

1. **The open code can rebuild the subscriber files.** The extract's code and the
   CC BY panels let anyone with BACI rebuild the full screening tables and refit the
   entry model (the extract README says so, as agreed for the Hinrich commitment). The
   subscription therefore sells a maintained, checked build, the ranking and the briefs,
   not exclusive access to the method.
2. **Licence for subscriber files.** `LICENSING_DECISIONS.md` grants CC BY 4.0 to
   BEOED's own *public* outputs. The subscriber files are no longer public, so they need
   their own terms. BACI's Etalab Open Licence 2.0 permits commercial reuse with
   attribution (`LICENSING_DECISIONS.md`), so attribution to CEPII must appear on them too.
3. **Persistence probabilities**: offer or not (see above).
4. **Briefs** do not exist yet; the site, README and release notes describe them as
   "prepared on request".

## Owner's decisions (2026-12-24)

Persistence probabilities are **not** offered in either tier until the persistence
calibration warning (intercept 0.63) is resolved. Still open: whether to keep describing
briefs as "prepared on request" before any exist (point 4).
