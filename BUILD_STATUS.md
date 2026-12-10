# Build status

Schema target: **v0.1.5 QA build**.

The production pipeline is operational and v0.1.2 passed formal QA. v0.1.3 added economic-content safeguards identified during audit of the real screening samples: five-year capability persistence, product imports and import-dominance diagnostics, coarse production archetypes, and stricter semantics for established/emerging market-gap screens.

v0.1.4 is a correctness release covering the predictive layer rather than the screening content. It aligns the growth feature between fitting and scoring, embargoes the rolling validation by the full outcome horizon, adds a pair-blocked split, and filters micro-reporters out of complexity estimation. The published entry and persistence figures from earlier builds were produced under the pre-embargo design and should be regarded as superseded rather than merely revised; the QA thresholds in `config/build.yml` were set against those runs and need re-calibration against the first v0.1.4 build.

This remains a QA/research build. It should not yet be presented as a public ranked list of Bangladesh export opportunities.

v0.1.5 continues the correctness work. Thresholds and growth are now expressed in base-year
prices, persistence is measured over the same window as entry, the correlation between the
entry and persistence errors is estimated rather than assumed to be zero, and each release
reports how much of the model's discrimination survives when the destination-level features
are removed. Because the outcome definition and the thresholds have changed, entry and
persistence figures from v0.1.4 and earlier are superseded rather than revised, and the QA
thresholds in `config/build.yml` still need re-calibrating against the first clean run.
