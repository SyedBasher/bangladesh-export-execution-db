from __future__ import annotations
from pathlib import Path
import pandas as pd
import numpy as np


# EPB records sector text as free entry, so the same activity arrives as "Leather",
# "Leather Goods", "Leather Shoe" and "Sandal". Left as-is it produces a filter list of
# near-duplicates in which no single choice returns all the relevant firms. The raw tags
# are preserved; this mapping only adds a controlled column beside them.
SECTOR_GROUPS = {
    'bicycle': 'Bicycles & parts',
    'bicycle parts': 'Bicycles & parts',
    'complete bicycle': 'Bicycles & parts',
    'ceramic goods': 'Ceramics',
    'jute': 'Jute goods',
    'jute goods': 'Jute goods',
    'pharmaceutical': 'Pharmaceuticals',
    'footwear': 'Leather & footwear',
    'leather': 'Leather & footwear',
    'leather goods': 'Leather & footwear',
    'leather shoe': 'Leather & footwear',
    'leather gloves': 'Leather & footwear',
    'leather bags': 'Leather & footwear',
    'sandal': 'Leather & footwear',
    'shoe': 'Leather & footwear',
    'bag': 'Leather & footwear',
    'pvc pipe': 'Plastics & melamine',
    'melamine': 'Plastics & melamine',
    'plastic goods': 'Plastics & melamine',
    'plastic products': 'Plastics & melamine',
    'plastic furniture': 'Plastics & melamine',
    'plastic hanger': 'Plastics & melamine',
    'plastic household': 'Plastics & melamine',
    'plastic houseware': 'Plastics & melamine',
    'plastic household apparel': 'Plastics & melamine',
    'woven apparel': 'Apparel',
}

UNMAPPED_SECTOR_GROUP = 'Other'


def sector_groups_for(tags: str) -> str:
    """Collapse one firm's free-text sector tags to a semicolon list of canonical groups."""
    parts = [t.strip().lower() for t in str(tags or '').replace(',', ';').split(';')]
    groups = []
    for part in parts:
        if not part:
            continue
        g = SECTOR_GROUPS.get(part, UNMAPPED_SECTOR_GROUP)
        if g not in groups:
            groups.append(g)
    return ';'.join(groups)


def load_seed_registry(seed_dir: Path):
    firms = pd.read_csv(seed_dir/'firm_registry_seed.csv')
    links = pd.read_csv(seed_dir/'firm_product_links_seed.csv', dtype={'observed_hs_code':str,'hs4':str,'hs2':str})
    # observed_hs_code is the registration string exactly as EPB published it and may be
    # HS4 or HS8; zero-padding it to width 4 would have implied a uniform grain it does not
    # have. hs4/hs2 remain the normalised join keys.
    links['observed_hs_code'] = links['observed_hs_code'].astype(str).str.replace(r'\.0$','',regex=True).str.strip()
    short = links['observed_hs_code'].str.len() < 4
    links.loc[short,'observed_hs_code'] = links.loc[short,'observed_hs_code'].str.zfill(4)
    links['observed_digits'] = links['observed_hs_code'].str.len()
    for c, width in (('hs4',4),('hs2',2)):
        links[c] = links[c].astype(str).str.replace(r'\.0$','',regex=True).str.zfill(width)
    return firms, links


def build_firm_capability_features(firms: pd.DataFrame, links: pd.DataFrame):
    """Manufacture conservative capability descriptors from observed EPB links.

    These are descriptive registry features, not production-capability claims.
    """
    x = links.copy()
    agg = (x.groupby('epb_exporter_id')
             .agg(observed_hs4_count=('hs4','nunique'), observed_hs2_count=('hs2','nunique'))
             .reset_index())
    out = firms.merge(agg,on='epb_exporter_id',how='left')
    out['sector_group'] = out['sector_tags'].map(sector_groups_for)
    out['observed_hs4_count'] = out['observed_hs4_count'].fillna(0).astype(int)
    out['observed_hs2_count'] = out['observed_hs2_count'].fillna(0).astype(int)
    out['capability_breadth_percentile'] = out['observed_hs4_count'].rank(pct=True, method='average')
    out['multi_chapter_observed'] = out['observed_hs2_count'].ge(2)
    out['capability_interpretation'] = np.where(
        out['multi_chapter_observed'],
        'observed registrations span multiple HS chapters; investigate transferable capability',
        'observed registrations concentrated in one HS chapter'
    )
    out['inference_limit'] = 'EPB registration indicates observed product linkage; it does not prove current capacity, scale, destination, or certification.'
    return out


def write_firm_workbook(firms: pd.DataFrame, links: pd.DataFrame, path: Path) -> Path:
    """Generate the Excel explorer from the build rather than maintaining it by hand.

    The workbook shipped in docs/ had drifted from the CSV and the DTA, leaving three
    copies of one seed disagreeing about its own schema. Producing it here means it cannot
    fall behind again: it is an output of the pipeline like every other release format.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    districts = (firms.groupby("district", dropna=False)
                 .size().reset_index(name="firms")
                 .sort_values("firms", ascending=False))
    overview = pd.DataFrame({
        "Metric": ["Firms", "Observed firm-product links", "Districts",
                   "Firms with links in more than one HS chapter", "Source", "Retrieved"],
        "Value": [
            len(firms), len(links), int(firms["district"].nunique()),
            int(pd.Series(firms.get("multi_chapter_observed", pd.Series(dtype=bool))).fillna(False).sum()),
            "Export Promotion Bureau (Bangladesh) Exporter Database",
            str(firms["source_retrieved_date"].iloc[0]) if len(firms) else "",
        ],
    })
    interpretation = pd.DataFrame({
        "Field / concept": [
            "Observed EPB registration", "Capability breadth index", "sector_group",
            "observed_hs_code", "confidence_grade",
        ],
        "Meaning": [
            "The EPB exporter record lists the firm against the stated HS code.",
            "A descriptive transform of the number of observed HS4 registrations.",
            "Controlled sector grouping derived from the free-text EPB sector tags.",
            "The registration string exactly as EPB published it: usually HS4, occasionally HS8.",
            "Evidence grade for the registry link itself.",
        ],
        "Do not interpret as": [
            "Proof of current production volume, destination, profitability, or technical capability.",
            "A productivity or quality score.",
            "An official industrial classification.",
            "A uniform-grain product code; join on hs4.",
            "A credit rating or a measure of firm quality.",
        ],
    })
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        overview.to_excel(xl, sheet_name="Overview", index=False)
        districts.to_excel(xl, sheet_name="Overview", index=False, startrow=0, startcol=4)
        firms.to_excel(xl, sheet_name="Firms", index=False)
        links.to_excel(xl, sheet_name="Observed Product Links", index=False)
        interpretation.to_excel(xl, sheet_name="Interpretation", index=False)
        pd.DataFrame({
            "Item": ["Source", "Retrieval date", "Privacy scope", "Generated by"],
            "Value": [
                "Export Promotion Bureau (Bangladesh) Exporter Database",
                str(firms["source_retrieved_date"].iloc[0]) if len(firms) else "",
                "Company/factory data only; personal contacts excluded",
                "scripts/build_v03.py",
            ],
        }).to_excel(xl, sheet_name="Provenance", index=False)
    return path


def candidate_firm_matches(product_market: pd.DataFrame, firms: pd.DataFrame, links: pd.DataFrame):
    """Generate conservative HS4 firm matches for commissioned investigation.

    Match status is 'observed_related_hs4', never 'can_produce'.
    """
    pm = product_market.copy()
    pm['hs4'] = pm['hs6'].astype(str).str.zfill(6).str[:4]
    l = links[['epb_exporter_id','hs4']].drop_duplicates()
    m = pm.merge(l,on='hs4',how='inner').merge(
        firms[['epb_exporter_id','company_name','district','confidence_grade']],
        on='epb_exporter_id',how='left'
    )
    m['firm_match_status'] = 'observed_related_hs4'
    m['firm_match_claim'] = 'candidate for investigation, not verified production capability'
    return m
