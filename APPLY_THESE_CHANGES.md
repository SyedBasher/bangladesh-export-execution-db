# v0.1.4 — what changed and how to apply it

Extract the archive over the repository root. Every file in it is either a replacement for
an existing file or a new one, so overwriting is safe. Then do the one thing an archive
cannot do for you:

**Delete `docs/index.md`.** It has been replaced by `docs/overview.md`. Both `index.md` and
`index.html` were claiming the site root; Jekyll served `index.html` and `index.md` sat
there as a second, silently unused landing page.

After extracting, run `python -m pytest -q`. It should report **18 passed**.

---

## Breaking change

`bd_product_log_export_import_ratio` is renamed **`bd_product_log_exp_imp_ratio`**. The old
name is 34 characters; Stata caps variable names at 32, so `pandas.to_stata` was silently
truncating it in every released `.dta` while the Parquet and CSV files kept the full name.
Anything reading the old column needs updating. The export now refuses to run if a released
column would be truncated or would collide with another at 32 characters, so this class of
error cannot recur silently.

---

## The three defects this release fixes

**The models were scored on a feature they were not fitted on.** `make_transition_panel`
built five-year growth with `reliable_growth_for_model`, which returns blank when the
historical market base is under USD 1 million, and the imputer filled those with the
training median. `build_latest_snapshot` built the same column with raw `safe_cagr`. A
market that moved from USD 20,000 to USD 6 million was therefore scored at a CAGR of 2.13
by a model that had only ever seen a median in that position. Growth now enters the models
through `market_cagr_5y_model`, built by a single function on both paths; the published
`market_cagr_5y` is unchanged and still reports raw growth for description.

**The out-of-time validation was not out of time.** A cohort observed at year `y` carries a
label that resolves at `y+3`, but training used every cohort before the test year, so the
cohort at `y_test - 1` was labelled with outcomes from `y_test + 2`. Training cohorts are
now separated from the test cohort by the full outcome horizon, configurable under
`validation.embargo_years`.

**Nothing separated the same relationship across cohorts.** Each `hs6 x destination` pair
recurs in many cohorts and appeared on both sides of a purely temporal split. Each model is
now also validated on a pair-blocked split, both figures go into
`models/validation_report.json`, and QA warns when they diverge by more than 0.05 of AUC.
Quote the pair-blocked number in anything external.

**The QA thresholds are now stale by construction.** `entry_min_auc: 0.80` and the rest
were calibrated against pre-embargo, pair-leaking runs. They have moved into
`config/build.yml` unchanged so you can see them; re-set them against the first clean
build rather than treating a failure as a regression.

---

## Everything else

**Model layer.** `persistence_probability_3y` is now blank on relationships already above
the entry threshold, matching what `entry_probability_3y` already did — the model is
estimated on fresh-entry cohorts and says nothing about incumbency.

**Complexity layer.** ECI, PCI and proximity are estimated on reporters above USD 1 billion
of total exports (`config/build.yml`, `product_space`). Micro-reporters reach RCA>=1 on a
handful of lines and inflate the ubiquity of exactly the products PCI is meant to treat as
rare. Every product is retained, so screening coverage is unaffected; `world_exports_usd`
still covers all reporters and `world_exports_estimation_set_usd` is new. Bangladesh is
never filtered out regardless of threshold. **Benchmark PCI against a published series
before you publish exact ranks** — that was already your note in the code and it still
stands.

**QA gate.** A new check fails the release when the build emits a `screening_class`,
`capability_status`, `capability_evidence_status` or `feasibility_archetype` outside the
documented vocabulary. This is what stops the data dictionary drifting behind the code the
way it did between v0.1.2 and v0.1.3. Also fixed: `np.nanmax` on an all-NaN share column
raised instead of reporting a QA failure.

**Firm registry.** A controlled `sector_group` column collapses the free-text EPB tags —
five separate leather variants, three bicycle variants, six plastic variants — into seven
canonical groups. Raw `sector_tags` are untouched and still searched. `observed_hs_code` is
no longer zero-padded to width 4, which had implied a uniform grain the column does not
have; `hs4` remains the join key and the two HS8 registrations keep their published form.

**Documentation.** `docs/methodology.md` is retitled v0.1.4, its section 4 now lists all
eleven screening classes the code actually emits rather than the four v0.1.2 names, and the
v0.1.3 appendix is folded in as a numbered section instead of contradicting section 4.
`docs/data_dictionary.md` carries the full controlled vocabularies, the two-growth-columns
explanation and the Stata naming rule.

**Licensing.** `LICENSE` (MIT) covers the code only and says so explicitly.
`CITATION.cff` is new. `LICENSING_DECISIONS.md` gains a "decision required" section on the
downstream data licence — CC BY 4.0 versus CC BY-NC 4.0 — which is a commercial decision,
not a technical one, and the one item here I have deliberately not made for you. The
reference to Gold River Analytics is removed.

---

## The website

Rebuilt on a light editorial palette, same structure, same typography, same sections. The
analytical-chain panel stays dark as the single focal object.

- Every text/background pair on the rendered page passes WCAG AA. The previous build failed
  at four places in the explorer, worst at 3.76:1 on the company sub-line.
- The methodology links used to open raw unstyled Markdown, because Jekyll copies a `.md`
  file verbatim when it has no front matter. Every documentation page now has front matter
  and a shared layout (`docs/_layouts/default.html`) matching the site, and the links point
  at `.html`. The `jekyll-theme-minimal` setting was doing nothing and is gone.
- Open Graph, Twitter card, canonical URL and a schema.org `Dataset` block are in the head.
  The Dataset markup is what gets a data product into Google Dataset Search. A 1200x630
  social card is at `docs/assets/social-card.png`.
- The hero headline breaks at the clause instead of at a hard `<br>` that fought the column
  width and pushed it to three ragged lines.
- Below 980px the navigation used to disappear entirely; there is now a disclosure menu
  that works without JavaScript.
- The explorer's sector filter uses the canonical groups and matches exactly, so "Bicycles
  & parts" no longer also catches unrelated firms by substring. The HS column is labelled
  "Observed HS4" and shows the normalised code with the original registration in the
  tooltip.
- `app.js` no longer defaults a missing confidence grade to "A". A missing grade renders as
  an em dash. All 28 firms currently carry grade A, so consider whether that column earns
  its place until the registry holds a B or C.
- Version and build stamp now appear in the footer.

Verified by rendering the page in Chromium at 1440, 1100, 900 and 390 pixels: no console
errors, explorer loads 28 firms and 104 links, zero contrast failures.

---

## What I could not verify

The full pipeline needs the CEPII BACI archive, so the changed model and complexity code is
covered by the unit and smoke tests rather than by a production run. The first full build
after this release should be treated as a fresh baseline: expect the entry AUC to fall now
that the embargo and the pair-blocked split are in place, and re-calibrate the thresholds in
`config/build.yml` from that run.

The Jekyll conversion of the documentation pages is done by GitHub Pages and cannot be run
here. The front matter parses and the layout renders correctly against locally converted
Markdown; confirm `methodology.html` after the first Pages build.
