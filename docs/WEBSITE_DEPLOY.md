---
layout: default
title: "Deploying the website"
description: "GitHub Pages configuration for the /docs folder."
---

# Deploy the Roptani website with GitHub Pages

The product is called Roptani; BEOED remains the name of the research dataset, the
repository and the Python package. The site is the repository's `docs/` folder, served by
GitHub Pages from the `main` branch.

## What is in docs/

| File | Written by |
|---|---|
| `index.html`, `bn/index.html` | `scripts/build_site.py` (homepage, English and Bangla) |
| `research.html`, `bn/research.html` | `scripts/build_site.py` (research page) |
| `_layouts/default.html` | `scripts/build_site.py` (header and footer of the documentation pages) |
| `sitemap.xml`, `robots.txt`, `llms.txt` | `scripts/build_site.py` (files for search engines) |
| `<key>.txt` (32 hex characters) | IndexNow key for Bing; used by `.github/workflows/indexnow.yml` |
| `_data/site_facts.json` | `scripts/build_site.py` (every figure on the pages, with its source) |
| `_data/en.yml`, `_data/bn.yml` | by hand: all the site's text. Every Bangla string is in `bn.yml` |
| `*.md` | by hand: the documentation pages, in English, at their original addresses |
| `assets/` | stylesheet, explorer script, logo, social card, firm-registry JSON |
| `assets/logo/` | the Roptani logo masters, text as outlines: full badge (use at 64 px and above), icon without text (below 64 px; also the header mark, `favicon.svg`, `favicon.ico`, `favicon-32.png` and `apple-touch-icon.png`) and one-colour badge |
| `CNAME` | the custom domain |

## Rebuilding the pages

After a data build, so the figures follow the build outputs:

    .venv\Scripts\python.exe scripts/build_site.py

After editing text only (`_data/en.yml` or `_data/bn.yml`):

    .venv\Scripts\python.exe scripts/build_site.py --render-only

Do not edit the generated HTML files by hand; the next run overwrites them.

## Looking at the site locally

    .venv\Scripts\python.exe -m pip install markdown
    .venv\Scripts\python.exe scripts/preview_site.py --serve 8000

Then open `http://localhost:8000/`. This imitates the Pages build without Ruby or Jekyll.

## GitHub Pages settings

1. **Settings → Pages → Build and deployment**: Deploy from a branch, branch `main`,
   folder `/docs`.
2. **Custom domain**: `roptani.mangroveintel.com`. The file `docs/CNAME` carries the same
   name; with branch deployment GitHub reads it when `main` is published.
3. **Enforce HTTPS**: tick it once GitHub has issued the certificate (it can take up to
   an hour after the domain is set).

## DNS (Cloudflare, zone mangroveintel.com)

| Type | Name | Target | Proxy |
|---|---|---|---|
| CNAME | `roptani` | `syedbasher.github.io` | DNS only (grey cloud) |

Keep the record on "DNS only" at least until GitHub has issued the HTTPS certificate.

The old address, `https://syedbasher.github.io/bangladesh-export-execution-db/`, redirects
to the custom domain once it is set, so existing links to the documentation keep working.

## Firm-registry explorer
The research page embeds the firm registry seed. The JSON files are generated only from
the already-public, non-personal fields in the seed.

## Product-market explorer (not built)
Any product-market explorer on the site may show only free-tier content: the 25-row previews of each screening class. The full screening tables, entry probabilities, the durable-entry ranking and persistence probabilities are subscriber or private content and must not be loaded into the site or attached to a GitHub Release.

## Commercial boundary
Do not publish the private entry/survival probabilities, candidate-firm scores, constraint classifications or client-specific scenario outputs unless you make a deliberate release decision.

## Search engines

Google: the `mangroveintel.com` domain property in Search Console already covers this
subdomain, so no separate verification is needed. Submit `https://roptani.mangroveintel.com/sitemap.xml`
under that property's Sitemaps page.

Bing: the IndexNow workflow tells Bing about every page in the sitemap each time `docs/`
changes on `main`. In Bing Webmaster Tools, add the sitemap address under the
`mangroveintel.com` site (or add the subdomain by importing from Search Console).
