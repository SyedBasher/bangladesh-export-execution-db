# Licensing and redistribution decisions

## CEPII BACI
CEPII states that BACI is distributed under the **Etalab Open Licence 2.0** and that any use is authorized provided the source is mentioned. BEOED pins the source vintage and attributes CEPII/BACI in documentation and release metadata.

Source: https://www.cepii.fr/DATA_DOWNLOAD/baci/doc/baci_webpage.html

## Bangladesh Export Promotion Bureau exporter records
The v0.3 seed uses factual company/factory/product-registration information displayed in EPB's public Exporter Database. The public BEOED seed deliberately omits personal names, telephone numbers and personal e-mail addresses.

Before a large-scale commercial redistribution of an EPB-derived registry, the maintainer should verify EPB site/database reuse terms or seek written permission if required. Until that check is complete, treat the seed as a research/provenance demonstration rather than an unrestricted bulk-resale licence.

Source: https://edb.epb.gov.bd/

## Tariffs, Gravity, TiVA and other enrichments
Do not assume one licence covers all v0.2/v0.4 sources. Each source adapter preserves source name/year and should have a recorded redistribution decision before its raw fields enter a public release. Derived research metrics may be distributed only where upstream terms permit.

## Commercial principle
The proprietary value of BEOED should come primarily from **manufactured diagnostics, model vintages, validation history, constraint analysis and client-specific execution layers**, not from reselling third-party raw data.

## Downstream licence for BEOED's own outputs — decision required

Source code is licensed under MIT (see LICENSE). The licence for the *data* BEOED
publishes has not yet been set, and until it is, the public files carry no explicit grant.
The two workable positions are:

- **CC BY 4.0** on the public files. Maximises citation, dataset-search indexing and
  institutional reuse, and is the norm for research data products. It permits commercial
  reuse by others, so it protects the commissioned layers only insofar as those layers are
  never published.
- **CC BY-NC 4.0** on the public files. Keeps commercial reuse gated while leaving academic
  and policy use open. It is less well received by open-data aggregators and can complicate
  reuse by consultancies working for public clients.

CEPII distributes BACI under the Etalab Open Licence 2.0, which permits commercial reuse
with attribution and does not force either choice for derived work. This is a commercial
and legal decision rather than a technical one and should be confirmed with a lawyer before
the first public data release.
