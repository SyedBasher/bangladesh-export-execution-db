# Non-tariff measures (NTM) layer: feasibility audit

> **Owner's decision (2026-12-24): First step approved; nothing to be built yet.** See "Owner's decisions (2026-12-24)" at the end.

Status: **audit only, for the owner's decision. Nothing here is built, and no code or
config was changed.** Drafted 2026-12-12. The layer would be built in the round *after* the
tariff pilot is reconciled (`proposals/tariff_next_round.md`). It is not part of this round
("no new modules or features").

Why look at NTMs at all: whether Bangladesh can get into a market depends on standards,
testing, labelling, registration, and plant- and food-safety rules as well as on tariffs.
These rules may explain some of the gaps that capability and tariffs leave unexplained.

How this audit was checked. Every statement about a source comes from a page or file read
on 2026-12-12, listed in the Annex with its URL. Where a page could not be read, the audit
says so and marks the point **unverified**. Bangladesh's export figures come from the local
BACI 202601 build (`data/derived/annual/`), using two short scripts kept outside the
repository (Annex, section A3).

---

## 0. Licence and redistribution: read this first

### UNCTAD TRAINS (directly, and through WITS)

The current terms of use on the TRAINS portal (`trainsonline.unctad.org/disclaimer`, read
2026-12-12) say three things:

1. The database can be used freely by policy makers, researchers and businesses
   **"provided that the data are not put up for sale or otherwise commercially exploited"**.
2. The database must be acknowledged as the source ("UNCTAD TRAINS Database").
3. Users **may not disseminate "the data or parts of the database in other dissemination
   tools"** without written permission from the Chief of UNCTAD's Trade Information
   Section, Trade Analysis Branch.

The same wording appears in the PDF that the WITS FAQ links to as UNCTAD's terms of use
(`wits.worldbank.org/data/public/UNCTAD_TermsofUseandDisclaimer.pdf`). The WITS terms add
nothing of their own for TRAINS. They say access is free once you register with WITS, and
they point to UNCTAD's terms. The World Bank data catalogue lists TRAINS under a "Custom
License", not a Creative Commons one. **WITS is a different door to the same data under the
same terms. It is not a way around them.**

The researcher download page also asks users to tell UNCTAD about any publications that use
the data.

### ITC Market Access Map

**Not verified from the page itself.** macmap.org and intracen.org showed a bot-protection
check (HTTP 403) both to the automated fetcher and in the in-app browser. I did not try to
get past it. The host that serves ITC's terms page (`mas-admintools.intracen.org`) did not
resolve for the fetcher. Search-engine excerpts of that terms page say that, without ITC's
prior written authorisation, users must not "resell or redistribute the data". The same
excerpts say ITC can revoke access if the terms are broken and can change them at any time.
Excerpts of ITC's fees page say access is free for users in developing countries and that a
full one-year subscription costs US$ 900. These must be read on the live page before anyone
relies on them.

### What this means for BEOED

BEOED has two outlets: a free tier under CC BY 4.0, and paid subscriber files
(`proposals/subscription_tiers.md`, draft `proposals/subscriber_terms.md`).

**What cannot be published without UNCTAD's written permission:**

- **Raw records or measure lists** (regulation, NTM code, HS6, partner, dates). These are
  plainly "parts of the database".
- **Anything derived from TRAINS in the paid subscriber files.** Selling a table built from
  TRAINS is very likely "commercially exploited", even if the numbers are our own counts.
- **Fine-grained derived counts under CC BY 4.0.** CC BY lets anyone resell what we
  publish, which conflicts with UNCTAD's no-sale condition. Also, a count of measures by
  chapter for every HS6 x destination x year is close to a re-expression of the database,
  so it may count as "parts of the database".

**What could probably still be published without permission.** This is my reading, not
legal advice, and the terms say nothing explicit about derived statistics:

- research findings and model results, such as coefficients, the share of unexplained gaps
  in high-NTM cells, and charts at sector or chapter level, with UNCTAD TRAINS cited as the
  source;
- the code that builds the indicators, so that a user with their own TRAINS access can
  rebuild them.

**Recommendation.** Before any build work starts, write to UNCTAD
(`trains@unctad.org` / `trains.online@unctad.org`). Ask for written permission covering:
(a) chapter-level counts and frequency and coverage ratios per HS6 x destination x year in
the free tier under CC BY 4.0, and (b) the same figures in paid subscriber files. If the
answer is no, or does not come, the layer stays **internal**. It would then feed the private
model files and the research write-up only, and nothing from it would go into `data/public`
or into subscriber files. Market Access Map should not be used as a data source at all,
because its terms (as excerpted) are stricter and it adds no NTM data that TRAINS lacks
(section 1.3).

---

## 1. Sources

### Bangladesh's main markets in the BACI build

The coverage tests below use the destinations that took most of Bangladesh's exports in
the BACI 202601 build, 2022-2024 combined (`sectors.out`). Total exports over those three
years were USD 182.37 bn.

| Market | Share 2022-24 | Cumulative |
|---|---|---|
| EU27 (pooled; NTMs are set at EU level) | 50.8% | 50.8% |
| United States | 15.9% | 66.7% |
| United Kingdom | 7.3% | 74.0% |
| India | 3.2% | 77.2% |
| Canada | 2.9% | 80.0% |
| Japan | 2.6% | 82.7% |
| Switzerland | 1.8% | 84.5% |
| China | 1.7% | 86.2% |
| Australia | 1.7% | 87.9% |
| Türkiye | 1.2% | 89.1% |

Taking member states one by one, the 2024 order is USA, Germany, France, UK, Poland, Spain,
India, Italy, the Netherlands and Canada. In TRAINS the EU is a single reporter (EUN), so the
EU27 line is the relevant unit. The EU27 grouping uses current membership for every year.

### 1.1 UNCTAD TRAINS NTM database (direct)

| Item | Finding |
|---|---|
| **Licence** | See section 0. Free, attribution required, no sale or commercial exploitation, no redistribution without written permission. |
| **Design** | NTMs in force **at the date of data collection**, recorded as snapshots. TRAINS' own words: "Data is not collected every year for every economy", and it is "an unbalanced panel dataset". Changes between two collections are not recorded. A measure that entered and left between two collections never appears. |
| **Years** | The portal's data availability table (`trainsonline.unctad.org/dataAvailabilityYears`, read 2026-12-12) gives the collection years. See the table below. |
| **Product detail** | HS6 for every measure, "sometimes up to the tariff line level" (UNCTAD 2024 guide, p. 9). The researcher file is at HS6. **The HS revision used in the researcher file was not confirmed.** It needs mapping to HS2012. |
| **Partner detail** | Bilateral. Each measure records the countries it affects, and the researcher file is keyed on reporter, partner, HS6, NTM code and collection year (guide, pp. 39 and 42). How "all countries" and country-group measures are coded in the file was not confirmed: the explanatory note returned 403 to a direct request. |
| **Classification** | International Classification of NTMs (MAST), 2012 version revised in 2019. Sixteen chapters, A to P (guide, Figure 2): **A** sanitary and phytosanitary (SPS); **B** technical barriers to trade (TBT); **C** pre-shipment inspection and other formalities; **D** contingent trade-protective measures; **E** non-automatic licensing, quotas, prohibitions and quantity controls; **F** price controls, including additional taxes and charges; **G** finance; **H** competition; **I** trade-related investment measures; **J** distribution; **K** post-sales services; **L** subsidies; **M** government procurement; **N** intellectual property; **O** rules of origin; **P** export-related measures. A to O apply to imports and P to exports. Codes nest like HS codes (for example A, then A8 conformity assessment for SPS, then A820 testing requirement). |
| **Access** | (i) TRAINS Online search with a download button. (ii) **Researcher file** in Stata or CSV, plus an explanatory note and an "NTM AVEs" file, on `trainsonline.unctad.org/bulkDataDownload`. The links point to `api-trains2.unctad.org/get-researcher-file/{1..4}`, which answered 403 to a plain `curl` request, so file sizes were not checked. (iii) Computed indicators (frequency index, coverage ratio, prevalence score) as a bulk download (guide, p. v). |
| **Source caveat** | TRAINS' disclaimer says the NTM data are collected by UNCTAD from official sources but are "not provided or verified by member states". Chapter D (anti-dumping and similar) comes from WTO notifications and the World Bank anti-dumping database. |

**Collection years for the main markets** (data availability table; full extract in
`trains_data_availability_20261212.txt`):

| Market | Collection years | Within the BEOED window 2012-2024 |
|---|---|---|
| EU (EUN) | 2010-2016, 2018-2026 | Every year except **2017** |
| United States | 2014, 2017, 2018, 2019 | **Nothing for 2012-13; nothing after 2019** |
| United Kingdom | 2010-2016, 2018 | **Nothing after 2018**, so no UK regime after it left the EU |
| India | 2017, 2024 | Nothing for 2012-16 |
| Canada | 2015, 2017, 2021, 2022 | Nothing for 2012-14 |
| Japan | 2015, 2016, 2022, 2024 | Gap from 2017 to 2021 |
| Switzerland | 2015, 2019 | Two points |
| China | 2016, 2024 | Two points |
| Australia | 2015, 2016, 2022, 2024 | Gap from 2017 to 2021 |
| Türkiye | 2016, 2020 | Two points |

This is the audit's central finding. **TRAINS is a dense annual panel only for the EU.**
For most other main markets it has two to four snapshots over 2012-2024, and for the UK it
has none after 2018. Any annual indicator outside the EU means carrying a snapshot forward,
and the result has to be labelled that way (section 2).

### 1.2 TRAINS through WITS

- **Same data and terms.** UNCTAD's 2024 guide (p. 21) says TRAINS Online, WITS and the
  Global Trade Helpdesk "provide access to the same NTM data". The WITS FAQ points to
  UNCTAD's terms for TRAINS.
- **Access.** Register and log in to WITS, then use Quick Search, "NTM - View and Export Raw
  Data" (`wits.worldbank.org/Data/Public/NTM/NTM_metadata.html`). The WITS catalogue entry
  also points to a "UNCTAD TRAINS API" (`wits.worldbank.org/witsapiintro.aspx`). The tariff
  pilot used that API for tariffs. **Whether it serves NTM records was not verified.**
- **Detail.** WITS says NTMs are collected at national tariff line and aggregated to HS6
  "for country comparison purposes". It publishes two simple indicators, number of measures
  and number of HS6 products affected. The WITS NTM notes page is old: it describes a 2012
  revamp and links to retired UNCTAD addresses.
- **Verdict.** WITS adds nothing for this purpose. The TRAINS researcher file is the better
  route: it is one file, already bilateral, and documented.

### 1.3 ITC Market Access Map

- **Content.** UNCTAD's dissemination page lists Market Access Map as the channel that
  carries TRAINS NTM data for private-sector users. Its NTM content is TRAINS data. Whether
  ITC adds measures of its own was not verified.
- **Coverage, years, product detail, access.** **Unverified.** The site blocked automated
  access (section 0). From UNCTAD's description, coverage and classification should be the
  same as TRAINS. Bulk or API access is not described in anything I could read.
- **Verdict.** Do not use it as a source. Its terms (as excerpted) forbid redistribution
  without written authorisation, and it adds no NTM data beyond TRAINS. At most it is a
  manual cross-check of the pilot by someone with a login.

### 1.4 Published ad valorem equivalents (AVEs)

| Source | What it is | Licence | Use for BEOED |
|---|---|---|---|
| **DAVE-NTM**, World Bank (`datacatalog.worldbank.org/search/dataset/0062862`) | AVEs "at detailed HS 6-digit level, with variations across importing and exporting countries", from Kee and Nicita (2022), "Trade Fraud and Non-Tariff Measures", *Journal of International Economics* 139, 103682. Catalogue entry last updated September 2022. The files listed are an 11.3 KB "AVE Estimation" item, a 1.6 GB Stata dataset ("data for AVE estimation"), a master do-file and two readmes. The AVE readme (downloaded, 1.4 KB) describes do-files that *produce* the AVE files. **A ready-made AVE table was not confirmed.** | **CC BY 4.0** | Usable with citation, and redistributable. AVEs would have to be re-estimated or extracted from the package. |
| **UNCTAD "NTM AVEs"** (TRAINS researcher page, file 4); UNCTAD GTAP-level AVEs of border NTMs and of technical and non-technical measures (versions 9 and 10) | UNCTAD's guide (p. 46) says these build on Kee and Nicita (2022), were first estimated at HS6, and are "to be interpreted as the cost associated with the compliance with NTMs at the border, given existing levels of trade as of 2017". Its footnote says the aggregation uses 2017 import weights. | TRAINS terms (presumably; not checked separately) | GTAP sectors are too coarse for HS6. The HS6 content of file 4 is unverified. |

Two points matter for the model. First, these AVEs are **one cross-section** (trade as of
about 2017), not a series. Second, they are **estimates from a gravity-type model**, not
observations. Section 2 treats them accordingly. UNCTAD's guide (Figure 16) reports a
trade-weighted average AVE of about 4.7% and a simple average of 8.1%, which gives a sense
of scale but nothing more. Cadot, Gourdon and van Tongeren (2018, OECD) and the wiiw series
were not checked: both pages returned 403.

---

## 2. Indicators per HS6 x destination x year

### 2.1 Observed: derived directly from TRAINS records

These are deterministic counts of the source's records. They are observed in the same sense
as an official tariff, but they are **observed for the collection year, not necessarily for
the year in the row**. Each row therefore carries its collection year and a status.

| Proposed variable (Stata name, at most 32 characters) | Definition |
|---|---|
| `ntm_n_a_sps`, `ntm_n_b_tbt`, `ntm_n_c_psi`, `ntm_n_e_qr`, `ntm_n_o_roo`, … | Number of **distinct** NTM codes in force on this HS6 from this importer that apply to Bangladesh (bilateral or all-partner), by chapter. This is UNCTAD's "no repetitions" option. |
| `ntm_any_a_sps`, `ntm_any_b_tbt`, … | 1 if at least one measure of that chapter applies. |
| `ntm_fullcount_a_sps`, … | Count including repetitions (UNCTAD's "full count"), kept for reference. |
| `ntm_n_a8_conformity`, `ntm_n_b8_conformity` | SPS and TBT conformity assessment (testing, certification, inspection) as a separate count. These are the measures most likely to fall on the exporter shipment by shipment. Exact code groups to be fixed in the pilot. |
| `ntm_collection_year` | The TRAINS collection year the row's values come from. |
| `ntm_vintage_gap` | Row year minus collection year (0 = collected that year). |
| `ntm_status` | `observed_in_year`, `carried_forward`, or `no_collection` (missing, never zero). |

**Frequency and coverage ratios** (UNCTAD guide, pp. 40-42). At a single HS6 x destination
cell the frequency index is just the 0/1 "any measure" flag, and the prevalence score is the
distinct count. Both ratios mean something only over a group of products. BEOED would report
them at HS2, HS4 or sector x destination x year:

- **Frequency index:** the share of traded HS6 lines in the group with at least one measure
  of the chapter.
- **Coverage ratio:** the share of trade value in the group subject to a measure. Following
  UNCTAD, this would use the destination's imports from the world (BACI, three-year average
  ending in the feature year), **not Bangladesh's own exports**, which are the outcome.
- **Prevalence score:** the mean number of distinct measures per traded line, including lines
  with no measures (UNCTAD's stated choice).

Each choice of denominator and repetition rule is stated in the data dictionary, because
UNCTAD shows that the choice changes the level (guide, p. 41).

### 2.2 Calculated: estimates, kept apart

| Proposed variable | Definition and label |
|---|---|
| `ntm_ave_kn2022_est` | Kee-Nicita (2022) AVE for HS6 x importer (x exporter, if the file gives it), in percent. **Estimate.** One reference period (about 2017). Source and method recorded in the manifest. |
| `ntm_ave_kn2022_ref_year` | Reference year of the AVE estimate. |

The rule that already governs the tariff layer applies here too: **observed and calculated
values are never merged into one column**, an estimate is never shown as an observation,
and a missing value is never filled from another source. A missing NTM record is
`no_collection`. It is not zero: no data is not the same as no measures.

### 2.3 A count of measures is not a cost

This needs saying plainly wherever these figures appear. A measure count tells you how many
distinct legal requirements an importer has written for a product. It does not tell you how
costly or how hard they are to meet. One residue limit that a Bangladeshi laboratory cannot
certify may matter more than ten labelling rules. Counts also partly reflect *how* a country
drafts its law, so the EU's dense, codified regime scores high partly for that reason.
UNCTAD itself calls these inventory measures that "do not measure the restrictiveness or
economic burden of NTMs" (guide, p. 40). The AVEs try to measure cost, but they are model
estimates with their own uncertainty, for one period. The data dictionary and the site should
carry this caveat next to every NTM column.

---

## 3. Fit with the models

### 3.1 Timing rule (no leakage)

In the current models the entry panel's features are measured at cohort year *y*, and the
outcome comes from *y+1..y+3* (`src/beod/training.py`, `make_transition_panel`). The
persistence (selection) panel uses `feature_year = y-1` for entrants in year *y*
(`make_selection_panel`). An NTM feature must be **known no later than the feature year**.

- **Rule:** use the most recent TRAINS collection with `collection_year <= feature_year`.
  Carry it forward, with `ntm_status = carried_forward` and the gap recorded.
- **Never back-fill from a later collection.** It is tempting to rebuild the 2015 regime
  from the 2019 snapshot by using each measure's entry-into-force date, but that would leak
  in two ways. It uses a document that did not exist at the forecast date. And it shows only
  the measures that *survived* to 2019, so measures dropped between 2015 and 2019 are
  invisible. TRAINS warns about exactly this when it distinguishes the collection date from
  the date a regulation took effect. At most, a back-filled version could be a sensitivity
  check, labelled as such and kept out of the headline model.
- **Missing collections:** under this rule, entry cohorts with no earlier collection are
  missing. That means USA 2012-13, India 2012-16, Canada 2012-14, China 2012-15, Türkiye
  2012-15, Japan, Australia and Switzerland 2012-14, and nothing missing for the EU. The
  pipeline imputes missing feature values today. For NTMs it would need an explicit
  `no_collection` indicator, so that "no data" cannot be read as "no measures". That is a
  design change for the owner to approve when the layer is built.
- **AVEs:** estimated on trade around 2017, so they draw on information from after the
  earlier cohorts. They could enter only cohorts from 2017 on, or serve as descriptive
  context outside the predictive models. My recommendation is the second.
- **Test that would catch a breach:** a unit test asserting that `ntm_collection_year <=
  feature_year` for every row of both training panels and the scoring snapshot.

### 3.2 Where each piece goes

**Screening table.** Add the observed chapter counts, the status and the collection year as
**descriptive columns**. They would not change screening classes in the first release. A
cell flagged as an "established product-market gap" that also carries heavy SPS or TBT
conformity requirements is useful information for a reader. Using NTMs to *change* a class
would be a design decision for later, once the pilot shows the counts mean something.
Publication of these columns depends on section 0.

**Entry model.** Add a small, pre-chosen set of features: `ntm_n_a_sps`, `ntm_n_b_tbt`,
the conformity-assessment count, and the status indicator. Keep the number small. NTM counts
vary mostly *across products* (agri-food products carry far more than manufactures; UNCTAD
guide, Figure 14), and the model already sees product-level experience and market structure.

**Persistence model and the selection correction.** NTMs plausibly affect **both** entry and
survival. Some requirements are one-off and largely sunk, such as registration, approval or
initial certification, and should matter most for entry. Others recur shipment by shipment,
such as testing and inspection, and should also affect survival. So NTM variables belong in
**both** equations, and none of them can serve as the exclusion restriction. The current
exclusion (destination gravity) is unaffected.

### 3.3 Helping explain the unexplained gaps

The question to ask: among cells where Bangladesh has the capability and the market is
large, but entry did not happen (or did not last), are NTMs heavier than in comparable cells
where it did?

- **Comparison within products.** NTM counts differ enormously between, say, shrimp and
  T-shirts, so a raw comparison mostly picks up product type. The useful variation is the
  *same HS6 across destinations and years*, with product fixed effects, and ideally
  destination fixed effects too, to absorb each importer's drafting style.
- **Confounding with market size.** UNCTAD (guide, Figure 15) shows NTM incidence rising
  with income per head, and rich markets are also the large, attractive ones. The comparison
  must hold `log_market_usd` and the gravity block fixed, otherwise "more NTMs" will simply
  mean "bigger, richer market".
- **Reverse causation.** Some measures respond to imports, chapter D (anti-dumping) most
  obviously. Leave chapter D out of the explanatory set, or report it separately.
- **What the analysis can claim:** an association between residual gaps and NTM intensity,
  conditional on the model, with an interval. It cannot claim that NTMs *caused* the gap.
  A null result is an acceptable finding and is reported as such.

---

## 4. Where it matters most for Bangladesh

All export figures are from the BACI 202601 build, averaged over 2022-24 (`top_hs6.out`,
`sectors.out`). Shares are of total Bangladesh exports. Sector definitions are by HS chapter
and are mine, for this audit only.

| Sector (HS) | Exports, USD m per year | Share of exports | HS6 lines exported | Main markets |
|---|---|---|---|---|
| Garments (61-62) | 52,285 | 86.01% | 218 | EU27 55%, USA 16%, UK 8% |
| Leather and footwear (41-43, 64) | 2,299 | 3.78% | 80 | EU27 43%, USA 18%, India 7% |
| Fish and seafood (03, 1604-05) | 451 | 0.74% | 115 | EU27 42%, China 14%, India 13%, UK 12% |
| Processed food (16-21 excluding 1604-05) | 174 | 0.29% | 110 | (by line, below) |
| Pharmaceuticals (30) | 162 | 0.27% | 31 | Sri Lanka 16%, Myanmar 12%, USA 12%, Philippines 11% |

**Fish and seafood (SPS-heavy).** Frozen warm-water shrimp (030617) is the core line, at
USD 258 m a year, going 68% to the EU27, 16% to the UK and 7% to the USA. The sector's share
of exports fell from 1.97% in 2012-14 to 0.74% in 2022-24. Its value over three years fell
from USD 1.845 bn to USD 1.354 bn while total exports nearly doubled. That decline is what
an SPS-focused layer should help explain, or rule out. This is where chapter A (food safety,
residue limits, and A8 conformity assessment such as testing and inspection) should matter
most, and where the EU's annual TRAINS coverage is best. The UK, the second market, has no
TRAINS collection after 2018.

**Processed food (SPS and TBT).** Small and spread across markets. Bakers' wares (190590)
USD 36 m a year (India 26%, USA 20%, UK 17%); 190531 USD 21 m (Saudi Arabia 42%); pasta
(190230) USD 21 m (EU27 71%). The markets that matter here, India, the Gulf and the UK, are
the ones TRAINS covers worst: India 2017 and 2024, Saudi Arabia and the UAE 2016 or 2015 and
2020, the UK not after 2018.

**Pharmaceuticals (registration and TBT).** Almost all of it is one line, medicaments n.e.c.
(300490, USD 142 m a year). It goes mainly to other developing markets: Sri Lanka 16%, USA
13%, Myanmar 12%, Philippines 11%. Market access here turns on product registration and
quality or manufacturing approvals. Which classification codes capture these best is to be
confirmed in the pilot. Coverage for these markets is patchy: Sri Lanka 2016 only, Myanmar
2015, 2018, 2022 and 2024, the Philippines 2015, 2018 and 2024. With 31 lines, any
statistical result will rest on few cells.

**Leather and footwear (TBT, plus SPS for hides).** The biggest of the non-garment sectors.
640391 USD 506 m a year (EU27 40%, USA 34%); 640419 USD 354 m (EU27 60%, India 18%); 640399
USD 296 m (EU27 53%, USA 14%, Japan 13%). Chemical-content limits and labelling (chapter B)
are the likely channel for finished goods, and SPS rules for raw hides and skins (chapter
41). Coverage is good for the EU and partial for the USA (ends 2019) and Japan.

**Garments: much less.** In UNCTAD's 2024 guide (Figure 14), coverage ratios are high for
almost every product group, textiles included, but the prevalence score, the number of
measures per product, is several times higher for agri-food groups than for textiles. For
garments, then, NTMs are near-universal but light, and probably similar across destinations.
That leaves little variation to explain anything. Tariffs, preferences and rules of origin
are the live issues for garments. Rules of origin are chapter O of the same classification,
but they are bound up with preference schemes, which the parallel preference-erosion
proposal covers. I would include two garment lines in the pilot only as a contrast case.
The expectation is that NTMs add little there, and the pilot should report whether that
holds.

---

## 5. Effort, risks, and a recommended pilot

### 5.1 Effort (my rough judgement, not a measured figure)

| Step | Work | Rough effort |
|---|---|---|
| 0 | Written permission request to UNCTAD; wait for the answer | Days to write; the wait is outside our control |
| 1 | Download the researcher file and explanatory note; document fields, partner coding and HS revision | 1-2 days |
| 2 | HS revision to HS2012. This is the same correspondence problem as the tariff layer; reuse that table once it exists | 2-4 days if the table exists, more if not |
| 3 | Partner filter: measures that apply to Bangladesh (bilateral, all-partner, group) | 1-2 days |
| 4 | Vintage alignment (latest collection no later than the feature year), status flags, leakage test | 2-3 days |
| 5 | Indicators, reconciliation gate against UNCTAD's published indicators, data dictionary | 3-5 days |
| 6 | Model runs (entry, persistence) with and without NTM features; gap analysis | 3-5 days |

That is roughly three to five weeks of work for a full layer after permission is granted,
and less for the pilot alone. These are estimates for planning only.

### 5.2 Risks

1. **Licence (highest).** Without UNCTAD's written permission nothing derived can be sold
   or published at fine grain. Only an internal layer and research findings remain.
2. **Snapshot coverage.** Annual data only for the EU; two to four points for most other
   markets; nothing for the UK after 2018 or the USA after 2019. Carried-forward values can
   be years stale.
3. **A count is not a cost.** Results may reflect legal drafting rather than burden
   (section 2.3).
4. **Leakage by back-filling** from later snapshots (section 3.1). The rule and the test
   address it.
5. **HS revision and partner coding** not yet confirmed (section 1.1).
6. **Confounding and reverse causation** (section 3.3).
7. **Thin cells** in pharmaceuticals and processed food. Few lines and few markets mean
   wide intervals.
8. **Privacy.** NTM-based features enter models whose probabilities are already private.
   Nothing about entry or persistence probabilities changes. The NTM columns themselves fall
   under section 0, not under the private-file rule.

### 5.3 Recommended pilot

- **Products (6):** 030617 frozen shrimp; 190590 bakers' wares; 300490 medicaments; 640399
  leather footwear; 610910 and 620342 as the garment contrast. Four of these (610910,
  620342, 640399, 300490) are already tariff pilot products (`config/tariffs.yml`), so the
  NTM and tariff layers can be read side by side for the same cells.
- **Destinations (6):** EU (EUN), USA, Japan, India, China, and the Philippines (a top
  pharmaceutical market with three collections). The UK is left out deliberately because
  TRAINS has no collection for it after 2018. That gap is recorded rather than worked
  around.
- **Years:** every BEOED cohort year, with each value's collection year and status shown.

**What would count as success.** All of these are decided before results are seen:

1. **Permission settled.** UNCTAD's written answer is on file, and the publication rule for
   the layer follows it.
2. **Reconciliation gate.** Our recomputed latest-year import indicators for each pilot
   destination reproduce UNCTAD's published figures (guide, Annex I, pp. 47-49), using
   UNCTAD's stated choices. Examples from that annex: EU frequency index 0.986, coverage
   ratio 0.970, prevalence score 9.391; USA 0.759, 0.836, 4.455; Japan 0.963, 0.977, 6.017;
   India 0.485, 0.742, 3.764. The tolerance is for the owner to set once the differences are
   shown. Like the tariff gate, the layer stays a pilot until the gate passes.
3. **Spot check.** For a sample of pilot product x destination x collection-year cells,
   counts by chapter match what TRAINS Online shows for the same search.
4. **Coverage table.** The share of pilot cells and cohort years that are observed in year,
   carried forward, or have no collection, published with the pilot.
5. **Leakage test passes.** No feature uses a collection after its feature year.
6. **An answer to the substantive question, whatever it is.** Within product and holding
   market size and gravity fixed, do SPS and TBT counts differ between entered pairs and
   unexplained gaps? Report the estimate with its interval. Success means a clear answer. It
   does not have to be a positive finding: "NTM counts add nothing beyond capability and
   tariffs for these cells" is a successful pilot result. For garments the expectation is
   exactly that.

If the pilot meets 1 to 5, and 6 shows that the counts carry information for the
SPS-heavy sectors, the case for a full layer is made. If 6 shows nothing, or permission is
refused, the sensible outcome is to stop at an internal research note.

---

## Annex. Evidence

### A1. Pages and files read (2026-12-12)

- TRAINS terms of use: `https://trainsonline.unctad.org/disclaimer` (in-app browser), and
  `http://wits.worldbank.org/data/public/UNCTAD_TermsofUseandDisclaimer.pdf` (same text).
- TRAINS researcher page: `https://trainsonline.unctad.org/bulkDataDownload`.
- TRAINS data availability: `https://trainsonline.unctad.org/dataAvailabilityYears`. The
  table's CSV export was captured in the browser; the extract is
  `trains_data_availability_20261212.txt`.
- UNCTAD (2024), *Making sense of non-tariff measures: a user's guide to accessing and
  analysing the data*, UNCTAD/DITC/TAB/2024/6:
  `https://unctad.org/system/files/official-document/ditctab2024d6_en.pdf`. Pages cited:
  v, 9, 13-16, 21, 39-46, Annex I pp. 47-52.
- UNCTAD NTM dissemination and data-collection pages: `https://unctad.org/topic/trade-analysis/non-tariff-measures/NTMs-data-dissemination`,
  `.../NTMs-data-collection`.
- WITS: `https://wits.worldbank.org/wits/registration/TermsAndCondtions.aspx`,
  `https://wits.worldbank.org/faqs.html`, `https://wits.worldbank.org/Data/Public/NTM/NTM_metadata.html`,
  `https://datacatalog.worldbank.org/search/dataset/0040255`.
- DAVE-NTM: `https://datacatalog.worldbank.org/search/dataset/0062862` and its
  `_README_ave.txt` (1.4 KB).
- ITC: macmap.org and intracen.org returned a bot check (403). ITC terms and fees known only
  from search-engine excerpts of `mas-admintools.intracen.org/Accounts/TermsConditions.aspx`
  and `.../OptionsFees.aspx`. **Unverified.**

### A2. Not verified, to check at the start of the pilot

- The HS revision of the researcher file, and how all-partner and group measures are coded
  (explanatory note).
- Whether the WITS API serves NTM records.
- Whether DAVE-NTM or UNCTAD's file 4 contains a ready HS6 x importer AVE table, and its
  reference year.
- Market Access Map's terms, coverage and access, read on the live site.

### A3. Reproducing the export figures

The two scripts and their outputs are kept outside the repository, in the shared notes
folder for this group of sessions (`ntm_audit_evidence/`): `sectors.py` / `sectors.out`
(market and sector shares) and `top_hs6.py` / `top_hs6.out` (leading HS6 lines per sector).
Both read only `data/derived/annual/year=*/bd_flows.parquet` and
`data/derived/metadata/countries.parquet`, and take the repository path as their argument.
For example:

```powershell
.venv\Scripts\python.exe -I <path-to>\sectors.py C:\Research\BEOED\bangladesh-export-execution-db
```

## Owner's decisions (2026-12-24)

Approved: the owner writes to UNCTAD asking for written permission to use TRAINS-derived
figures, as set out in section 0 (free tier under CC BY 4.0, and subscriber files).
Nothing is built until UNCTAD answers. If permission is refused or no answer comes, the
layer stays internal.
