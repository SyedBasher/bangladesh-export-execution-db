# Bangladesh Export Opportunity & Execution Database (BEOED)

> **Release v0.3.0 — first production build on CEPII BACI 202601 (HS2012, 2012–2024).**
> A research release, not a public ranking of export opportunities. The free data files are
> attached to the GitHub Release, not committed to this repository; the full tables are
> available to subscribers (see "Full access"). The tariff layer is a
> pilot that has not passed its reconciliation gate and is not part of the release.

BEOED is a research data product designed to move beyond **"where is export demand?"** toward the harder questions **"is a product-market relationship close to Bangladesh's observed capabilities, how often do comparable relationships enter and persist, which firms appear related to the capability, what may be blocking execution, and how much domestic value could be captured?"**

## Layers

BEOED is built in four layers. They are named, not numbered, so that they are not confused
with release numbers.

| Layer | Grain | Status in v0.3.0 |
|---|---|---|
| Trade core | latest HS6 × destination, with historical model panels | built from BACI 202601; model panels released in the open extract; full table to subscribers |
| Complexity | HS6 and HS6 × destination | built from BACI (RCA, ECI, PCI, product-space density); complexity tables and 25-row previews of each class released; full screening table to subscribers |
| Firm registry | firm × observed product | seed: 28 firms and 104 observed links from the EPB Exporter Database |
| Value capture | sector prior × product-market | engine and template only; not built, because no documented priors were supplied |

The tariff engine (market access) is a separate pilot; see below.

## What is in the release

Attached to the GitHub Release `v0.3.0` (the free tier; each file is checksummed in
`SHA256SUMS` and in `release_manifest.json`):

- five previews of the complexity screening table: the top 25 rows of each screening
  class, ranked within that class. The full ranked lists are in the subscriber tables;
- the complexity tables `product_space_latest.parquet` and `eci_latest.parquet`;
- **the open analytical extract** `beoed_v0.3.0_open_extract.zip`: the entry, selection
  and survival panels (Parquet and Stata), the validation and QA reports, the price index,
  and the code of the release commit. The fitted model objects are not included; the panels
  and code allow the models to be refitted. See the README inside the extract.

The firm registry seed is in this repository under `data/public/firm_registry/`.

## Full access

The following are available to subscribers through Mangrove Intelligence (contact
info@mangroveintel.com):

- the full screening tables (all HS6 × destination rows, in Parquet, CSV, Stata and DuckDB);
- entry probabilities;
- the durable-entry ranking (labelled uncorrected for selection; see the validation report);
- product and sector briefs, prepared on request.

Persistence probabilities and candidate firm matches are not released. The release build
stops if a file attached to a release carries a probability, a score or a firm match, or
if a full screening table is staged.

## What is differentiated

BEOED does **not** claim that a generic export-potential score is proprietary. ITC and other platforms already provide sophisticated export-potential analytics. BEOED's intended additional layer is execution:

`market screen -> capability proximity -> entry probability -> persistence -> observable constraint signatures -> candidate firm capability -> value capture`

The public files expose transparent descriptive components. Entry, persistence, durable-entry, firm-match and later constraint outputs remain research/commissioned layers unless explicitly released.

## Key interpretation rule

`market_attractiveness` is **not** an export-opportunity ranking. A large, fast-growing, contestable foreign market can score highly even when Bangladesh has little plausible production capability. The complexity fields (`density_bd`, `rca_bd`, `pci`) are therefore kept separate rather than collapsed into a black-box public score. The public sample is ranked within screening class, never as one global list.

## Model interpretation

The entry model asks whether a currently sub-threshold product-market relationship crosses the configured threshold within three years. The persistence model is conditional on entry and uses pre-entry features; it is left blank on relationships Bangladesh already sustains above the threshold. Both are predictive diagnostics, not causal estimates or investment recommendations.

Validation reports ROC-AUC, PR-AUC, Brier skill, top-5% lift and calibration on out-of-time cohorts separated from the training window by an embargo, and repeats the exercise on held-out product-destination pairs. Because the same `hs6 × destination` pair recurs across cohorts, the temporal figure alone is optimistic; quote the pair-blocked number in anything external. The selection correlation between entry and persistence (rho) is reported conditional on its exclusion restriction, not as a finding, and the durable-entry score is labelled as uncorrected for selection. Figures are in `models/validation_report.json` (in the extract) and `BUILD_STATUS.md`.

## Build

```bash
pip install -r requirements.txt
python scripts/run_local_build.py          # all stages; --check for preflight, --from STAGE to resume
```

or stage by stage:

```bash
python scripts/build_all.py       # trade core + private entry/persistence models
python scripts/build_v02.py       # complexity layer + transparent public screening file
python scripts/build_v03.py       # firm registry layer + private candidate firm matches
python scripts/build_v04.py       # value-capture layer, only with documented priors
python scripts/run_qa.py          # release QA gate
python scripts/write_manifest.py
python scripts/stage_release.py   # release files, open extract and SHA256SUMS in release/staged/
```

On GitHub, `.github/workflows/full_build.yml` builds and checks a release with read-only
permissions and keeps the staged files as a run artifact. `.github/workflows/release.yml`
is run by hand: it takes the files of a named, successful build run, checks them again and
creates a **draft** GitHub Release, which the owner reviews and publishes.

## Data provenance

Core trade data: CEPII BACI 202601, HS2012, 2012–2024. BACI reconciles exporter/importer reports from UN Comtrade. Firm seed data: Bangladesh Export Promotion Bureau public Exporter Database, retrieved 3 September 2026. Public firm outputs omit personal contact information.

## Trade Access & Tariff Engine (pilot, not released)

A market-access layer that measures Bangladesh's preference margin, its duty disadvantage
against the competitors who matter in each market, and what happens when an LDC-contingent
preference lapses. It joins the other layers on `hs6 x destination_code x year`.

In v0.3.0 it is a pilot with status `pilot_unreconciled`: the MFN leg was fetched from
UNCTAD TRAINS through the World Bank WITS API for seven pilot products, but no
preferential leg and no HS correspondence table are loaded, so its reconciliation gate has
nothing to compare. No tariff output is part of the release. The proposal for the next
round is `proposals/tariff_next_round.md`; read `docs/tariff_feasibility_audit.md` before
using any output. Run the pilot with `python scripts/build_tariffs_pilot.py`.

## Licence and citation

Source code: MIT (see `LICENSE`). BEOED's own public data outputs and the open analytical
extract: CC BY 4.0, attributing BEOED and CEPII BACI (Etalab Open Licence 2.0). The
EPB-derived firm registry seed is excluded from that grant: it is a research demonstration
whose reuse is subject to EPB's terms. The decision is recorded in
`LICENSING_DECISIONS.md` (settled 2026-12-11). Citation
metadata is in `CITATION.cff`.

See `docs/methodology.md`, `docs/data_dictionary.md`, `CHANGELOG.md` and `release_manifest.json` before use. The rendered documentation is at <https://syedbasher.github.io/bangladesh-export-execution-db/>.
