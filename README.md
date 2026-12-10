# Bangladesh Export Opportunity & Execution Database (BEOED)

> **QA status (v0.1.5):** A correctness release for the predictive layer. The growth feature is now built identically at fitting and scoring time, rolling validation is embargoed by the full three-year outcome horizon, a pair-blocked split on `hs6 x destination` is reported alongside the temporal one, and complexity estimation excludes micro-reporters. Entry and persistence figures from builds before v0.1.4 were produced under the pre-embargo design and are superseded. v0.1.5 adds real thresholds from a BACI-derived price index, a symmetric persistence definition, an estimated selection correlation between the entry and persistence equations, and a feature ablation that reports how much of the model is destination gravity. This remains a research/QA build, not a public opportunity ranking.


BEOED is a research data product designed to move beyond **"where is export demand?"** toward the harder questions **"is a product-market relationship close to Bangladesh's observed capabilities, how often do comparable relationships enter and persist, which firms appear related to the capability, what may be blocking execution, and how much domestic value could be captured?"**

## Current status

The repository is in **QA / pre-release development**. The full BACI production pipeline has been run successfully, but the outputs should not yet be described as a public ranking of Bangladesh export opportunities. The build contains explicit QA gates and separates descriptive screening variables from private predictive execution variables.

| Layer | Grain | Status |
|---|---|---|
| v0.1 trade/execution core | latest HS6 × destination, with historical model panels | populated; rebuild required under the v0.1.4 validation design |
| v0.2 complexity/product-space screening | HS6 and HS6 × destination | populated from BACI; public transparent component fields only |
| v0.3 firm capability registry | firm × observed product | seed populated: 28 firms / 104 observed links |
| v0.4 value capture | sector prior × product-market | engine/template complete; requires documented source priors |

## What is differentiated

BEOED does **not** claim that a generic export-potential score is proprietary. ITC and other platforms already provide sophisticated export-potential analytics. BEOED's intended additional layer is execution:

`market screen -> capability proximity -> entry probability -> persistence -> observable constraint signatures -> candidate firm capability -> value capture`

The public files expose transparent descriptive components. Entry, persistence, durable-entry, firm-match and later constraint outputs remain research/commissioned layers unless explicitly released.

## Key interpretation rule

`market_attractiveness` is **not** an export-opportunity ranking. A large, fast-growing, contestable foreign market can score highly even when Bangladesh has little plausible production capability. The v0.2 product-space fields (`density_bd`, `rca_bd`, `pci`) are therefore kept separate rather than collapsed into a black-box public score.

## Build

```bash
pip install -r requirements.txt
python scripts/build_all.py     # v0.1 trade core + private entry/persistence models
python scripts/build_v02.py     # BACI RCA/ECI/PCI/density + transparent public screening file
python scripts/build_v03.py     # firm registry + private candidate firm matches
python scripts/build_v04.py     # only after documented value-capture priors are supplied
python scripts/run_qa.py        # release QA gate
python scripts/write_manifest.py
```

The automated GitHub workflow is `.github/workflows/full_build.yml`.

## Data provenance

Core trade data: CEPII BACI 202601, HS2012, 2012–2024. BACI reconciles exporter/importer reports from UN Comtrade. Firm seed data: Bangladesh Export Promotion Bureau public Exporter Database, retrieved 3 September 2026. Public firm outputs omit personal contact information.

## Model interpretation

The entry model asks whether a currently sub-threshold product-market relationship crosses the configured threshold within three years. The persistence model is conditional on entry and, from v0.1.1 onward, uses **pre-entry features measured at y-1**; from v0.1.4 it is left blank on relationships Bangladesh already sustains above the threshold, since it is estimated on fresh-entry cohorts only. Both are predictive diagnostics, not causal estimates or investment recommendations.

Validation reports ROC-AUC, PR-AUC, Brier skill, lift and calibration diagnostics on rolling out-of-time cohorts separated from the training window by the full three-year outcome horizon, and repeats the exercise on held-out product-destination pairs. Because the same `hs6 × destination` pair recurs across cohorts, the temporal figure alone is optimistic; quote the pair-blocked number in anything external.

## Trade Access & Tariff Engine (v0.2.0, feasibility pilot)

A market-access layer that measures Bangladesh's preference margin, its duty disadvantage
against the competitors who matter in each market, and what happens when an LDC-contingent
preference lapses. It joins the existing layers on `hs6 x destination_code x year`.

The MFN leg is verified against UNCTAD TRAINS through the World Bank WITS API. The
preferential leg is not yet obtainable programmatically, and every measure depending on it
is reported as missing rather than approximated — read `docs/tariff_feasibility_audit.md`
before using any output. Run the pilot with `python scripts/build_tariffs_pilot.py`.

## Licence and citation

Source code is MIT licensed (see `LICENSE`). The licence for the published data has not yet been set — see `LICENSING_DECISIONS.md`. Citation metadata is in `CITATION.cff`.

See `docs/methodology.md`, `docs/data_dictionary.md`, `models/qa_report.json` (after a full build), and `release_manifest.json` before use. The rendered documentation is at <https://syedbasher.github.io/bangladesh-export-execution-db/>.
