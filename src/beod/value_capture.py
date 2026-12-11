from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

REQUIRED = [
    'mapping_key','mapping_level','domestic_value_added_share','imported_input_share',
    'direct_labor_share','energy_intensity_index','credit_intensity_index',
    'source_year','source_name','mapping_confidence'
]


def load_value_capture_priors(path: Path) -> pd.DataFrame:
    x = pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in x]
    if missing:
        raise ValueError(f'Missing value-capture fields: {missing}')
    for c in ['domestic_value_added_share','imported_input_share','direct_labor_share']:
        if ((x[c] < 0) | (x[c] > 1)).any():
            raise ValueError(f'{c} must lie in [0,1]')
    return x


def attach_value_capture(
    product_market: pd.DataFrame,
    priors: pd.DataFrame,
    benchmark_share: float | None = None,
) -> pd.DataFrame:
    """Attach sector/product priors without pretending they are firm-specific outcomes.

    Two quantities are produced and they answer different questions. The *current* figures
    apply the sector prior to exports Bangladesh already makes, which describes domestic
    value in existing flows. The *incremental* figures apply it to a stated counterfactual
    increase in destination-market share, which is what an opportunity database is actually
    asked about: not "how much value is in what we already ship" but "how much would be
    captured domestically if this market were entered at a given scale". The increment is a
    scenario keyed to ``benchmark_share`` and is not a forecast; the share it assumes is
    written into the output so no reader has to guess.
    """
    out = product_market.copy()
    out['hs2'] = out['hs6'].astype(str).str.zfill(6).str[:2]
    # The value-capture template supports HS2 priors first. HS4/HS6 mappings can be layered later.
    p = priors[priors['mapping_level'].eq('HS2')].copy()
    p['mapping_key'] = p['mapping_key'].astype(str).str.zfill(2)
    # A source revision that leaves two rows for one chapter would otherwise multiply the
    # product-market panel silently. validate= turns that into an error at the join.
    duplicated = p['mapping_key'].duplicated(keep=False)
    if duplicated.any():
        raise ValueError(
            'Value-capture priors contain more than one HS2 row for: '
            f"{sorted(p.loc[duplicated, 'mapping_key'].unique())}. "
            'Resolve the duplicate mapping before building the value-capture layer.'
        )
    collisions = [c for c in p.columns if c != 'mapping_key' and c in out.columns]
    if collisions:
        p = p.rename(columns={c: f'{c}_prior' for c in collisions})
    out = out.merge(
        p, left_on='hs2', right_on='mapping_key', how='left', validate='many_to_one'
    )

    dva = pd.to_numeric(out.get('domestic_value_added_share'), errors='coerce')
    imported = pd.to_numeric(out.get('imported_input_share'), errors='coerce')
    current = pd.to_numeric(out['bd_exports_to_destination_usd'], errors='coerce').fillna(0)

    out['expected_domestic_value_capture_usd'] = current * dva
    out['expected_imported_input_content_usd'] = current * imported

    if benchmark_share is not None:
        market = pd.to_numeric(out['destination_market_usd'], errors='coerce').fillna(0)
        increment = (float(benchmark_share) * market - current).clip(lower=0)
        out['scenario_benchmark_share'] = float(benchmark_share)
        out['scenario_export_increment_usd'] = increment
        out['scenario_incremental_domestic_value_usd'] = increment * dva
        out['scenario_incremental_imported_input_usd'] = increment * imported

    out['value_capture_status'] = np.where(
        dva.notna(), 'sector_prior_attached', 'no_prior')
    return out
