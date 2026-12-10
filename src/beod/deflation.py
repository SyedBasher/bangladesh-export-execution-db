"""A reproducible price index built from BACI itself, and the helpers that use it.

Every dollar figure in BACI is nominal. Pooling cohorts from 2012 to 2024 without a
deflator means the five-year growth term mixes price and volume, the fixed USD 100,000
entry threshold is a materially different event at each end of the panel, and the market
size feature is not comparable across cohorts. The index here removes the largest part of
that problem without introducing an external dependency: it is computed from the same
archive the rest of the build uses, so a release is reproducible from one pinned source.

The construction is a chained Fisher index of world unit values. For consecutive years,
each HS6 line contributes the ratio of its world unit value, weighted by its share of
world trade; the Laspeyres link uses base-period weights, the Paasche link uses current
weights, and the Fisher link is their geometric mean.

    u_pt = V_pt / Q_pt

    L_t = Σ_p w_{p,t-1} (u_pt / u_{p,t-1}),   w_{p,t-1} = V_{p,t-1} / Σ_q V_{q,t-1}

    P_t = [ Σ_p w_pt (u_{p,t-1} / u_pt) ]^{-1},   w_pt = V_pt / Σ_q V_qt

    F_t = sqrt(L_t · P_t),   and the level is chained:  I_t = I_{t-1} · F_t

What this is not: BACI quantity units are heterogeneous across HS6 lines and are missing
for a share of flows, so a unit value is not a price and its movement confounds quality
and composition change with price change. That is why the index is built only from lines
whose quantity coverage passes a threshold, why extreme year-on-year ratios are trimmed,
and why the coverage statistics travel with the index in the output. Anyone who prefers an
external deflator can supply ``data/external/deflator.csv`` with columns ``year`` and
``price_index`` and it will be used instead, unchanged.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_TRIM = (0.25, 4.0)
DEFAULT_MIN_QTY_COVERAGE = 0.60
DEFAULT_MIN_PRODUCTS = 100


def _year_frame(agg_dir: Path, year: int) -> pd.DataFrame | None:
    path = agg_dir / f"year={year}" / "world_product.parquet"
    if not path.exists():
        return None
    d = pd.read_parquet(path)
    d["hs6"] = d["hs6"].astype(str).str.zfill(6)
    return d


def _usable(d: pd.DataFrame, min_qty_coverage: float) -> pd.DataFrame:
    """Keep products whose reported-quantity flows cover enough of their world trade."""
    out = d.copy()
    value = pd.to_numeric(out["world_value_usd"], errors="coerce")
    with_qty = pd.to_numeric(out.get("world_value_with_qty_usd"), errors="coerce")
    qty = pd.to_numeric(out["world_quantity"], errors="coerce")
    coverage = np.where(value > 0, with_qty / value, np.nan)
    ok = (qty > 0) & (with_qty > 0) & (coverage >= float(min_qty_coverage))
    out = out.loc[ok, ["hs6"]].assign(
        # The unit value must use the value of the flows that actually reported a
        # quantity, not total world value, or it is deflated by the missing share.
        unit_value=with_qty[ok] / qty[ok],
        weight_value=with_qty[ok],
    )
    return out.replace([np.inf, -np.inf], np.nan).dropna()


def build_world_price_index(
    agg_dir: Path,
    years: list[int],
    base_year: int,
    trim: tuple[float, float] = DEFAULT_TRIM,
    min_qty_coverage: float = DEFAULT_MIN_QTY_COVERAGE,
    min_products: int = DEFAULT_MIN_PRODUCTS,
) -> pd.DataFrame:
    """Chained Fisher unit-value index, ``base_year`` = 100.

    Returns one row per year with the index level, the two links that produced it, the
    number of matched products and the share of world trade those products represent.
    A year whose match is too thin to trust carries ``link_status`` = ``insufficient`` and
    is chained forward at 1.0 rather than on a number built from a handful of lines.
    """
    years = sorted(int(y) for y in years)
    if base_year not in years:
        raise ValueError(f"base_year {base_year} is not in the build years {years}")

    frames = {y: _year_frame(agg_dir, y) for y in years}
    missing = [y for y, f in frames.items() if f is None]
    if missing:
        raise FileNotFoundError(
            f"world_product.parquet missing for {missing}. Rebuild the annual aggregates: "
            "this file was added in v0.1.5 and earlier builds do not have it."
        )
    usable = {y: _usable(frames[y], min_qty_coverage) for y in years}

    rows = []
    links: dict[int, float] = {}
    for prev, cur in zip(years[:-1], years[1:]):
        a = usable[prev].rename(columns={"unit_value": "u0", "weight_value": "v0"})
        b = usable[cur].rename(columns={"unit_value": "u1", "weight_value": "v1"})
        m = a.merge(b, on="hs6", how="inner")
        m["ratio"] = m["u1"] / m["u0"]
        # A unit-value ratio far from one is nearly always a unit or coverage change
        # rather than a price movement, and a single such line can move a weighted mean
        # a long way. Trimming is a bias-variance trade made explicit in the output.
        kept = m[(m["ratio"] >= trim[0]) & (m["ratio"] <= trim[1])].copy()
        n = len(kept)
        if n < min_products or kept["v0"].sum() <= 0 or kept["v1"].sum() <= 0:
            links[cur] = 1.0
            rows.append({
                "year": cur, "laspeyres": np.nan, "paasche": np.nan, "fisher": 1.0,
                "matched_products": n, "trimmed_products": len(m) - n,
                "matched_value_share": np.nan, "link_status": "insufficient",
            })
            continue
        w0 = kept["v0"] / kept["v0"].sum()
        w1 = kept["v1"] / kept["v1"].sum()
        laspeyres = float((w0 * kept["ratio"]).sum())
        paasche = float(1.0 / (w1 * (1.0 / kept["ratio"])).sum())
        fisher = float(np.sqrt(laspeyres * paasche))
        links[cur] = fisher
        total_value = pd.to_numeric(frames[cur]["world_value_usd"], errors="coerce").sum()
        rows.append({
            "year": cur, "laspeyres": laspeyres, "paasche": paasche, "fisher": fisher,
            "matched_products": n, "trimmed_products": len(m) - n,
            "matched_value_share": float(kept["v1"].sum() / total_value) if total_value else np.nan,
            "link_status": "ok",
        })

    level = {years[0]: 100.0}
    for prev, cur in zip(years[:-1], years[1:]):
        level[cur] = level[prev] * links.get(cur, 1.0)
    rebase = level[base_year] / 100.0
    index = {y: v / rebase for y, v in level.items()}

    out = pd.DataFrame({"year": years})
    out["price_index"] = out["year"].map(index)
    detail = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["year"])
    out = out.merge(detail, on="year", how="left")
    out.loc[out["year"].eq(years[0]), "link_status"] = "chain_start"
    out["base_year"] = base_year
    out["index_source"] = "baci_world_unit_value_fisher_chained"
    return out


def load_price_index(
    agg_dir: Path,
    years: list[int],
    base_year: int,
    external_dir: Path | None = None,
    **kwargs,
) -> pd.DataFrame:
    """Use ``external_dir/deflator.csv`` when present, otherwise build from BACI."""
    if external_dir is not None:
        path = external_dir / "deflator.csv"
        if path.exists():
            d = pd.read_csv(path)
            need = {"year", "price_index"}
            if not need.issubset(d.columns):
                raise ValueError(f"{path} must contain columns {sorted(need)}")
            d = d[["year", "price_index"]].copy()
            d["year"] = d["year"].astype(int)
            d["base_year"] = base_year
            d["index_source"] = f"external:{path.name}"
            d["link_status"] = "external"
            covered = set(d["year"])
            gap = [y for y in years if y not in covered]
            if gap:
                raise ValueError(f"{path} has no deflator for {gap}")
            return d
    return build_world_price_index(agg_dir, years, base_year, **kwargs)


def index_map(price_index: pd.DataFrame) -> dict[int, float]:
    return {int(r.year): float(r.price_index) for r in price_index.itertuples()}


def to_real(values, index_level: float):
    """Convert nominal values to base-year prices. ``index_level`` is 100 at the base."""
    if index_level is None or not np.isfinite(index_level) or index_level <= 0:
        return values
    return values / (index_level / 100.0)


def nominal_threshold(real_threshold: float, index_level: float | None) -> float:
    """The nominal cut-off at a given year that equals a constant real threshold."""
    if index_level is None or not np.isfinite(index_level) or index_level <= 0:
        return float(real_threshold)
    return float(real_threshold) * (float(index_level) / 100.0)
