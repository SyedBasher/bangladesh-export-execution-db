from __future__ import annotations
from pathlib import Path
import duckdb
import pandas as pd
import numpy as np
from .deflation import nominal_threshold
from .features import (
    safe_cagr,
    add_experience_features,
    add_absolute_model_features,
    add_model_growth_feature,
    DEFAULT_ACTIVE_PRODUCT_MIN_USD,
)

DEFAULT_HORIZON = 3
DEFAULT_PERSISTENCE_MIN_YEARS = 2


def _idx(price_index: dict[int, float] | None, year: int) -> float | None:
    if not price_index:
        return None
    return price_index.get(int(year))


def _add_model_features(df: pd.DataFrame, *, prod_usd: str, prod_dest: str, dest_usd: str,
                        active_product_min_usd: float = DEFAULT_ACTIVE_PRODUCT_MIN_USD) -> pd.DataFrame:
    out = add_experience_features(
        df,
        product_exports_col=prod_usd,
        product_destinations_col=prod_dest,
        destination_exports_col=dest_usd,
        active_product_min_usd=active_product_min_usd,
    )
    out = add_absolute_model_features(
        out,
        product_exports_col=prod_usd,
        product_destinations_col=prod_dest,
        destination_exports_col=dest_usd,
    )
    out["log_market_usd"] = np.log1p(out["destination_market_usd"].clip(lower=0))
    return out


PANEL_KEYS = ["year", "hs6", "destination_code"]


def _ordered(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Concatenate cohort frames in a fixed row order.

    DuckDB returns query results in no guaranteed order, and the order changes between
    runs. The calibrated models assign cross-validation folds by row position and the
    bootstrap draws by group order, so an unordered panel gave slightly different model
    outputs on identical data. Sorting on the panel keys makes the build reproducible.
    """
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    return out.sort_values(PANEL_KEYS, kind="mergesort").reset_index(drop=True)


def _future_pivot(agg_dir: Path, years: list[int]) -> str:
    """SQL that returns one column per future year rather than a single MAX.

    The old panel took MAX over the window inside SQL. That is only correct when the
    threshold is the same in every year of the window; once the cut-off is indexed to
    prices, each year has to be compared against its own threshold, and the k-of-n
    persistence rule needs the individual years in any case.
    """
    parts = []
    for y in years:
        p = agg_dir / f"year={y}" / "bd_flows.parquet"
        parts.append(
            f"SELECT hs6, destination_code, {y} AS fy, "
            f"bd_exports_to_destination_usd AS fv FROM read_parquet('{p}')"
        )
    union = " UNION ALL ".join(parts)
    cases = ", ".join(
        f"MAX(CASE WHEN fy={y} THEN fv END) AS future_{i+1}" for i, y in enumerate(years)
    )
    return f"SELECT hs6, destination_code, {cases} FROM ({union}) GROUP BY 1,2"


def make_transition_panel(
    agg_dir: Path,
    years: list[int],
    entry_usd: float = 100_000,
    price_index: dict[int, float] | None = None,
    min_market_usd: float = 5_000_000,
    horizon: int = DEFAULT_HORIZON,
    active_product_min_usd: float = DEFAULT_ACTIVE_PRODUCT_MIN_USD,
) -> pd.DataFrame:
    """Construct pre-entry product-market observations.

    Features are measured at cohort year y. The outcome is whether Bangladesh crosses the
    entry threshold in any of y+1..y+horizon. No future information enters the features.

    ``entry_usd`` and ``min_market_usd`` are expressed in base-year prices. When a price
    index is supplied each year's nominal cut-off is derived from it, so a cohort in 2013
    and a cohort in 2021 are held to the same real standard; without one the thresholds
    stay nominal and behave as they did before v0.1.5.
    """
    frames = []
    con = duckdb.connect()
    yearset = set(years)
    for y in years:
        if y - 5 not in yearset or y + horizon not in yearset:
            continue
        future_years = [y + k for k in range(1, horizon + 1)]
        market_cut = nominal_threshold(min_market_usd, _idx(price_index, y))
        yd = agg_dir / f"year={y}"
        y5 = agg_dir / f"year={y-5}"
        sql = f"""
          WITH cur AS (
            SELECT m.year,m.hs6,m.destination_code,m.destination_market_usd,m.supplier_hhi,m.top_supplier_share,
                   COALESCE(b.bd_exports_to_destination_usd,0) AS bd_now,
                   COALESCE(p.bd_product_exports_usd,0) AS prod_usd,
                   COALESCE(p.bd_product_destinations,0) AS prod_dest,
                   COALESCE(d.bd_destination_exports_usd,0) AS dest_usd
            FROM read_parquet('{yd/'market_structure.parquet'}') m
            LEFT JOIN read_parquet('{yd/'bd_flows.parquet'}') b USING(year,hs6,destination_code)
            LEFT JOIN read_parquet('{yd/'bd_product.parquet'}') p USING(year,hs6)
            LEFT JOIN read_parquet('{yd/'bd_destination.parquet'}') d USING(year,destination_code)
            WHERE m.destination_market_usd >= {market_cut}
          ), base AS (
            SELECT hs6,destination_code,destination_market_usd AS market_base
            FROM read_parquet('{y5/'market_structure.parquet'}')
          ), fut AS (
            {_future_pivot(agg_dir, future_years)}
          )
          SELECT cur.*, base.market_base,
                 {', '.join(f'COALESCE(fut.future_{k},0) AS future_{k}' for k in range(1, horizon+1))}
          FROM cur LEFT JOIN base USING(hs6,destination_code)
          LEFT JOIN fut USING(hs6,destination_code)
        """
        df = con.execute(sql).df()
        if df.empty:
            continue
        df["hs6"] = df["hs6"].astype(str).str.zfill(6)

        entry_cut_now = nominal_threshold(entry_usd, _idx(price_index, y))
        df = df.loc[df["bd_now"] < entry_cut_now].copy()
        if df.empty:
            continue

        crossed = np.zeros(len(df), dtype=bool)
        for k, fy in enumerate(future_years, start=1):
            cut = nominal_threshold(entry_usd, _idx(price_index, fy))
            crossed |= pd.to_numeric(df[f"future_{k}"], errors="coerce").fillna(0).to_numpy() >= cut
        df["entry_within_3y"] = crossed.astype(int)
        df["entry_threshold_usd"] = entry_cut_now
        df["market_threshold_usd"] = market_cut

        df["market_cagr_5y"] = safe_cagr(df["market_base"], df["destination_market_usd"], 5)
        df = add_model_growth_feature(
            df, base_col="market_base",
            base_price_index=_idx(price_index, y - 5),
            current_price_index=_idx(price_index, y),
        )
        df = _add_model_features(df, prod_usd="prod_usd", prod_dest="prod_dest", dest_usd="dest_usd",
                                 active_product_min_usd=active_product_min_usd)
        df["feature_year"] = y
        frames.append(df)
    con.close()
    return _ordered(frames)


def make_selection_panel(
    agg_dir: Path,
    years: list[int],
    entry_usd: float = 100_000,
    price_index: dict[int, float] | None = None,
    min_market_usd: float = 5_000_000,
    horizon: int = DEFAULT_HORIZON,
    persistence_min_years: int = DEFAULT_PERSISTENCE_MIN_YEARS,
    active_product_min_usd: float = DEFAULT_ACTIVE_PRODUCT_MIN_USD,
) -> pd.DataFrame:
    """Every market eligible to enter at y, whether or not it did, plus the persistence outcome.

    This is the frame the selection-corrected persistence model needs. The old survival
    panel returned only realised entrants, which is the selected sample; estimating the
    persistence equation on it and then scoring markets that never entered is valid only
    if the two error terms are uncorrelated. Keeping the non-entrants makes that testable
    rather than assumed: ``entered_at_y`` is the selection outcome over the whole frame,
    and ``persisted`` is observed only where ``entered_at_y`` is 1.

    All predictors are measured at y-1, before the entry, so the fitted equation can be
    applied ex ante to markets that have not entered.
    """
    frames = []
    con = duckdb.connect()
    yearset = set(years)
    for y in years:
        # Five-year market growth ending at the pre-entry feature year y-1 uses y-6.
        if y - 6 not in yearset or y - 1 not in yearset or y + horizon not in yearset:
            continue
        future_years = [y + k for k in range(1, horizon + 1)]
        market_cut = nominal_threshold(min_market_usd, _idx(price_index, y - 1))
        y_prev = agg_dir / f"year={y-1}"
        y_entry = agg_dir / f"year={y}"
        y_base = agg_dir / f"year={y-6}"
        sql = f"""
        WITH prev AS (
          SELECT m.hs6,m.destination_code,m.destination_market_usd,m.supplier_hhi,m.top_supplier_share,
                 COALESCE(b.bd_exports_to_destination_usd,0) AS bd_prev,
                 COALESCE(p.bd_product_exports_usd,0) AS prod_usd,
                 COALESCE(p.bd_product_destinations,0) AS prod_dest,
                 COALESCE(d.bd_destination_exports_usd,0) AS dest_usd
          FROM read_parquet('{y_prev/'market_structure.parquet'}') m
          LEFT JOIN read_parquet('{y_prev/'bd_flows.parquet'}') b USING(year,hs6,destination_code)
          LEFT JOIN read_parquet('{y_prev/'bd_product.parquet'}') p USING(year,hs6)
          LEFT JOIN read_parquet('{y_prev/'bd_destination.parquet'}') d USING(year,destination_code)
          WHERE m.destination_market_usd >= {market_cut}
        ), entry AS (
          SELECT hs6,destination_code,bd_exports_to_destination_usd AS bd_entry
          FROM read_parquet('{y_entry/'bd_flows.parquet'}')
        ), base AS (
          SELECT hs6,destination_code,destination_market_usd AS market_base
          FROM read_parquet('{y_base/'market_structure.parquet'}')
        ), fut AS (
          {_future_pivot(agg_dir, future_years)}
        )
        SELECT {y} AS year, {y-1} AS feature_year,
               prev.*, COALESCE(entry.bd_entry,0) AS bd_entry, base.market_base,
               {', '.join(f'COALESCE(fut.future_{k},0) AS future_{k}' for k in range(1, horizon+1))}
        FROM prev
        LEFT JOIN entry USING(hs6,destination_code)
        LEFT JOIN base USING(hs6,destination_code)
        LEFT JOIN fut USING(hs6,destination_code)
        """
        df = con.execute(sql).df()
        if df.empty:
            continue
        df["hs6"] = df["hs6"].astype(str).str.zfill(6)

        cut_prev = nominal_threshold(entry_usd, _idx(price_index, y - 1))
        cut_entry = nominal_threshold(entry_usd, _idx(price_index, y))
        df = df.loc[df["bd_prev"] < cut_prev].copy()
        if df.empty:
            continue
        df["entered_at_y"] = (df["bd_entry"] >= cut_entry).astype(int)

        # Persistence over the same window entry uses, rather than the single endpoint.
        # The old rule counted a relationship as failed if it was below the threshold in
        # y+3 alone, and counted a one-year blip in y+1 as an entry; measuring both over
        # y+1..y+horizon makes the pair symmetric.
        above = np.zeros(len(df), dtype=int)
        for k, fy in enumerate(future_years, start=1):
            cut = nominal_threshold(entry_usd, _idx(price_index, fy))
            above += (pd.to_numeric(df[f"future_{k}"], errors="coerce").fillna(0).to_numpy() >= cut).astype(int)
        df["years_active_in_window"] = above
        persisted = (above >= int(persistence_min_years)).astype(float)
        df["persisted"] = np.where(df["entered_at_y"].eq(1), persisted, np.nan)
        # Endpoint definition retained for continuity with pre-v0.1.5 releases.
        last_cut = nominal_threshold(entry_usd, _idx(price_index, future_years[-1]))
        df["active_at_endpoint"] = np.where(
            df["entered_at_y"].eq(1),
            (pd.to_numeric(df[f"future_{horizon}"], errors="coerce").fillna(0) >= last_cut).astype(float),
            np.nan,
        )
        df["entry_threshold_usd"] = cut_entry
        df["persistence_min_years"] = int(persistence_min_years)

        df["market_cagr_5y"] = safe_cagr(df["market_base"], df["destination_market_usd"], 5)
        df = add_model_growth_feature(
            df, base_col="market_base",
            base_price_index=_idx(price_index, y - 6),
            current_price_index=_idx(price_index, y - 1),
        )
        df = _add_model_features(df, prod_usd="prod_usd", prod_dest="prod_dest", dest_usd="dest_usd",
                                 active_product_min_usd=active_product_min_usd)
        frames.append(df)
    con.close()
    return _ordered(frames)


def make_survival_panel(agg_dir: Path, years: list[int], entry_usd: float = 100_000, **kwargs) -> pd.DataFrame:
    """Realised new entrants and their persistence outcome.

    Thin wrapper over :func:`make_selection_panel` that returns the selected subsample,
    so existing callers keep working. ``active_after_3y`` now carries the k-of-n rule;
    ``active_at_endpoint`` preserves the pre-v0.1.5 single-year definition.
    """
    panel = make_selection_panel(agg_dir, years, entry_usd, **kwargs)
    if panel.empty:
        return panel
    out = panel.loc[panel["entered_at_y"].eq(1)].copy()
    out["active_after_3y"] = out["persisted"].astype(int)
    return out
