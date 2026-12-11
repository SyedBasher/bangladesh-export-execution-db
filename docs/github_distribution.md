---
layout: default
title: "Distribution through GitHub"
description: "How releases and large files are distributed."
---

# GitHub distribution architecture

## Public repository / GitHub Pages

Use the repository for documentation, the build pipeline (including the model code), the codebook, Stata examples and release notes. The Pages site should explain the data product and link to the free-tier assets of each GitHub Release.

Do **not** commit data outputs. The GitHub Release carries the free tier only (previews, complexity tables, open extract); the full Parquet/DuckDB/Stata tables are subscriber files and are never attached.

Suggested navigation:

1. Overview
2. Download the free tier of the latest release
3. User guide
4. Methodology
5. Data dictionary
6. Interpretation and cautions
7. Release history
8. Bespoke research / contact

## Internal repository

The model code is public (it is in the repository and in the open extract). Keep fitted model objects, entry/persistence scores, firm-capability matches and client-specific data in private storage, never in the repository or a release.

The public repository and the open extract allow the models to be refitted from BACI; the subscriber offer is the maintained, checked build, the full tables and rankings, and briefs.
