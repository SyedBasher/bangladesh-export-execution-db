from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd


def _read_any(path: Path) -> pd.DataFrame:
    suf = path.suffix.lower()
    if suf in {'.csv', '.gz'} or path.name.endswith('.csv.gz'):
        return pd.read_csv(path, dtype={'hs6': str})
    if suf == '.parquet':
        return pd.read_parquet(path)
    if suf == '.dta':
        return pd.read_stata(path, convert_categoricals=False)
    raise ValueError(f'Unsupported external format: {path}')


def normalize_hs6(s: pd.Series) -> pd.Series:
    return s.astype(str).str.replace(r'\.0$', '', regex=True).str.zfill(6)


def _merge_external(
    out: pd.DataFrame,
    src: pd.DataFrame,
    keys: list[str],
    keep: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    """Left-join an optional external source without ever silently renaming a build column.

    The complexity-layer build computes ``pci`` and ``density_bd`` internally and merges them before
    enrichment runs. A plain merge of an external file carrying the same column names
    produced ``pci_x``/``pci_y``, after which ``pci`` no longer existed and the build died
    on the next line that referenced it. Colliding external columns are therefore given an
    ``_external`` suffix, so both values survive and can be compared, and the internally
    derived column keeps its name.
    """
    src = src[keep].drop_duplicates(keys)
    collisions = [c for c in src.columns if c not in keys and c in out.columns]
    if collisions:
        src = src.rename(columns={c: f'{c}_external' for c in collisions})
    merged = out.merge(src, on=keys, how='left', validate='many_to_one')
    return merged, collisions


def _status(frame: pd.DataFrame, internal: str, loaded: bool) -> pd.Series | str:
    """Provenance flag that prefers the internally derived column, then the external one."""
    if not loaded:
        return 'source_not_loaded'
    col = internal if internal in frame.columns else f'{internal}_external'
    if col not in frame.columns:
        return 'missing'
    return pd.Series(
        np.where(frame[col].notna(), 'observed_or_derived', 'missing'), index=frame.index
    )


def add_v02_enrichments(base: pd.DataFrame, external_dir: Path) -> pd.DataFrame:
    """Join optional complexity-layer sources to the product-market snapshot.

    Expected optional files (CSV/Parquet/DTA):
      tariffs_hs6_destination.* : hs6, destination_code, tariff_year,
          mfn_tariff, preferential_tariff, preference_margin
      product_space.* : hs6, pci, density_bd, complexity_rank
      gravity.* : destination_code, gravity_year, trade_cost_index,
          distance_km, common_language, colonial_link

    Missing sources do not abort the build. Provenance flags make absence explicit, and a
    column that duplicates one the build already produced is suffixed rather than merged
    over the top of it.
    """
    out = base.copy()
    out['hs6'] = normalize_hs6(out['hs6'])
    collisions: dict[str, list[str]] = {}

    def first(stems):
        for stem in stems:
            for ext in ['parquet', 'csv', 'csv.gz', 'dta']:
                p = external_dir / f'{stem}.{ext}'
                if p.exists():
                    return p
        return None

    tpath = first(['tariffs_hs6_destination'])
    if tpath:
        t = _read_any(tpath)
        t['hs6'] = normalize_hs6(t['hs6'])
        keep = [c for c in ['hs6', 'destination_code', 'tariff_year', 'mfn_tariff',
                            'preferential_tariff', 'preference_margin', 'tariff_source'] if c in t]
        out, hit = _merge_external(out, t, ['hs6', 'destination_code'], keep)
        if hit:
            collisions['tariffs'] = hit
        out['tariff_data_status'] = _status(out, 'mfn_tariff', True)
    else:
        out['tariff_data_status'] = 'source_not_loaded'

    ppath = first(['product_space'])
    if ppath:
        p = _read_any(ppath)
        p['hs6'] = normalize_hs6(p['hs6'])
        keep = [c for c in ['hs6', 'pci', 'density_bd', 'complexity_rank',
                            'product_space_year', 'product_space_source'] if c in p]
        out, hit = _merge_external(out, p, ['hs6'], keep)
        if hit:
            collisions['product_space'] = hit
        out['product_space_external_status'] = _status(out, 'pci', True)
    else:
        out['product_space_external_status'] = 'source_not_loaded'

    gpath = first(['gravity'])
    if gpath:
        g = _read_any(gpath)
        keep = [c for c in ['destination_code', 'gravity_year', 'trade_cost_index', 'distance_km',
                            'common_language', 'colonial_link', 'gravity_source'] if c in g]
        out, hit = _merge_external(out, g, ['destination_code'], keep)
        if hit:
            collisions['gravity'] = hit
        out['gravity_data_status'] = _status(out, 'distance_km', True)
    else:
        out['gravity_data_status'] = 'source_not_loaded'

    out.attrs['external_column_collisions'] = collisions
    # Deliberately do not collapse these into a black-box score.
    return out
