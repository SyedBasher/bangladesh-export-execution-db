---
layout: default
title: "Deploying the website"
description: "GitHub Pages configuration for the /docs folder."
---

# Deploy the BEOED website with GitHub Pages

This package is designed for GitHub Pages served from the repository's `/docs` folder.

## Install the site files
The site is the repository's `docs/` folder. `index.html` is the public landing page; the technical Markdown files are rendered as pages and linked from it. Superseded documents are kept, labelled, in `docs/archive/`.

## Enable GitHub Pages
1. On GitHub open **Settings** for `bangladesh-export-execution-db`.
2. In the left menu choose **Pages**.
3. Under **Build and deployment**, choose **Deploy from a branch**.
4. Branch: **main**.
5. Folder: **/docs**.
6. Click **Save**.

The public address should become:

`https://syedbasher.github.io/bangladesh-export-execution-db/`

## Current public explorer
The site currently embeds the firm registry seed (28 firms / 104 observed firm-product links). These JSON files are generated only from the already-public, non-personal fields in the seed.

## Product-market explorer (not built)
Any product-market explorer on the site may show only free-tier content: the 25-row previews of each screening class. The full screening tables, entry probabilities, the durable-entry ranking and persistence probabilities are subscriber or private content and must not be loaded into the site or attached to a GitHub Release.

## Commercial boundary
Do not publish the private entry/survival probabilities, candidate-firm scores, constraint classifications or client-specific scenario outputs unless you make a deliberate release decision.
