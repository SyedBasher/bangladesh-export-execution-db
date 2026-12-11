# Licensing and redistribution decisions

## CEPII BACI
CEPII states that BACI is distributed under the **Etalab Open Licence 2.0** and that any use is authorized provided the source is mentioned. BEOED pins the source vintage and attributes CEPII/BACI in documentation and release metadata.

Source: https://www.cepii.fr/DATA_DOWNLOAD/baci/doc/baci_webpage.html

## Bangladesh Export Promotion Bureau exporter records
The firm registry layer's seed uses factual company/factory/product-registration information displayed in EPB's public Exporter Database. The public BEOED seed deliberately omits personal names, telephone numbers and personal e-mail addresses.

Before a large-scale commercial redistribution of an EPB-derived registry, the maintainer should verify EPB site/database reuse terms or seek written permission if required. Until that check is complete, treat the seed as a research/provenance demonstration rather than an unrestricted bulk-resale licence.

Source: https://edb.epb.gov.bd/

## Tariffs, Gravity, TiVA and other enrichments
Do not assume one licence covers all complexity-layer and value-capture-layer sources. Each source adapter preserves source name/year and should have a recorded redistribution decision before its raw fields enter a public release. Derived research metrics may be distributed only where upstream terms permit.

## Commercial principle
The proprietary value of BEOED should come primarily from **manufactured diagnostics, model vintages, validation history, constraint analysis and client-specific execution layers**, not from reselling third-party raw data.

## Downstream licence for BEOED's own outputs — decided 2026-12-11

**Status: settled by the owner on 2026-12-11.** It applies to v0.3.0, the first public
data release, and later releases.

Owner's decision, 2026-12-11:

- **CC BY 4.0** (<https://creativecommons.org/licenses/by/4.0/>) for BEOED's own public
  outputs (the public data files attached to GitHub Releases) and for the open analytical
  extract (panels, model outputs, price index, documentation). Reuse must attribute BEOED
  and CEPII BACI, which CEPII distributes under the Etalab Open Licence 2.0.
- **Excluded from that grant:** the firm registry seed derived from the Bangladesh Export
  Promotion Bureau's public Exporter Database (`data/public/firm_registry/`,
  `docs/BEOED_Firm_Capability_Registry_Seed.xlsx`, `docs/assets/firm_registry.json`,
  `docs/assets/firm_product_links.json`). It is a research demonstration; its reuse is
  subject to EPB's terms (see the EPB section above).
- Source code stays under MIT (`LICENSE`).

Before this decision the two positions considered were CC BY 4.0 (maximises citation,
indexing and institutional reuse; permits commercial reuse by others) and CC BY-NC 4.0
(keeps commercial reuse gated; less well received by open-data aggregators). The decision
was first recorded as pending legal confirmation; on 2026-12-11 the owner settled it as
recorded above, with the EPB-derived firm registry seed excluded.
