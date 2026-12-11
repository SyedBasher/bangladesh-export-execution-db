---
layout: default
title: "Overview"
description: "What BEOED contains and where to start."
---

# Bangladesh Export Opportunity & Execution Database (BEOED)

BEOED is a versioned research data product for moving from **export opportunity** to **execution evidence**.

## Current build (v0.3.0, CEPII BACI 202601)
- Trade core layer: full HS6 x destination trade/execution pipeline, including out-of-time entry and persistence models.
- Complexity layer: internally replicated RCA/ECI/PCI and Bangladesh product-space density.
- Firm registry layer: **seed of 28 EPB firms and 104 observed firm-product links**.
- Value-capture layer: engine and documented-source template only; not built, because no documented priors were supplied.
- Tariff engine: a pilot (`pilot_unreconciled`), not part of the release.

## Start here
1. Read the [methodology](methodology.md).
2. Use the Excel firm registry explorer for the firm registry seed.
3. Download the free tier from the GitHub Release: 25-row previews of each screening class, the complexity tables and the open analytical extract. The full screening tables are available to subscribers through Mangrove Intelligence (info@mangroveintel.com).
4. Treat model probabilities and candidate firm matches as research diagnostics, not recommendations.

## Commercial boundary
The public layer demonstrates provenance and transparent diagnostics. Historical entry/persistence probabilities, candidate firm matching, constraint diagnosis, scenario analysis and client-specific execution layers remain private/commissioned.

See [Build status](https://github.com/SyedBasher/bangladesh-export-execution-db/blob/main/BUILD_STATUS.md), [methodology](methodology.md), [historical build notes](v01_v04_build_notes.md), and [commercial boundary](commercial_boundary.md).
