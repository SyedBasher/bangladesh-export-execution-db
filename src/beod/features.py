from __future__ import annotations
import numpy as np
import pandas as pd

# Five-year growth rates can become economically meaningless when the base market is
# extremely small. BEOED still reports the raw CAGR, but the public attractiveness
# index treats sub-threshold bases as neutral rather than rewarding explosive growth
# from a de minimis starting point.
DEFAULT_GROWTH_BASE_MIN_USD = 1_000_000.0

# Below this value of Bangladesh exports a product is not treated as actively exported
# when product scale is ranked. Mirrors thresholds.active_product_min_usd in the config.
DEFAULT_ACTIVE_PRODUCT_MIN_USD = 100_000.0


def pct_rank(s: pd.Series) -> pd.Series:
    """Percentile rank on the observations supplied."""
    return s.rank(pct=True, method="average").clip(0, 1)


def safe_cagr(v0: pd.Series, v1: pd.Series, years: int) -> pd.Series:
    out = pd.Series(np.nan, index=v1.index, dtype=float)
    ok = (v0 > 0) & (v1 >= 0)
    out.loc[ok] = (v1.loc[ok] / v0.loc[ok]) ** (1 / years) - 1
    return out


def reliable_growth_for_model(
    v0: pd.Series,
    v1: pd.Series,
    years: int,
    min_base_usd: float = DEFAULT_GROWTH_BASE_MIN_USD,
) -> pd.Series:
    """Return CAGR only where the historical market base is economically meaningful."""
    g = safe_cagr(v0, v1, years)
    return g.where(pd.to_numeric(v0, errors="coerce") >= float(min_base_usd))


# The public snapshot reports the raw five-year CAGR because users asked for the
# descriptive number, while the predictive layer must never see growth computed off a
# de minimis base. Publishing one column and modelling on another silently changed the
# meaning of the feature between fitting and scoring, so the model input is now a named
# column of its own and both paths construct it with this single function.
MODEL_GROWTH_COL = "market_cagr_5y_model"


def add_model_growth_feature(
    df: pd.DataFrame,
    *,
    base_col: str,
    current_col: str = "destination_market_usd",
    years: int = 5,
    min_base_usd: float = DEFAULT_GROWTH_BASE_MIN_USD,
    base_price_index: float | None = None,
    current_price_index: float | None = None,
) -> pd.DataFrame:
    """Attach the growth feature the entry/persistence models are fitted and scored on.

    When both price indices are supplied the growth is real: each end of the five-year
    window is converted to base-year prices before the ratio is taken, so the feature
    measures volume growth rather than the sum of volume and world price movement. The
    de minimis base test is then applied to the *real* base, which keeps its meaning
    constant across cohorts instead of tightening as prices rise.

        g = ( (V_t / P_t) / (V_{t-k} / P_{t-k}) )^{1/k} - 1

    Rows whose historical base is missing or below ``min_base_usd`` receive NaN and are
    handled downstream by the model pipeline's median imputer. Training and scoring must
    call this function so that an unreliable base is represented identically in both.
    """
    out = df.copy()
    if base_col in out.columns:
        base = pd.to_numeric(out[base_col], errors="coerce")
    else:
        base = pd.Series(np.nan, index=out.index, dtype=float)
    current = pd.to_numeric(out[current_col], errors="coerce")

    if base_price_index is not None and current_price_index is not None:
        base = base / (float(base_price_index) / 100.0)
        current = current / (float(current_price_index) / 100.0)
        out["market_base_real_usd"] = base
        out["destination_market_real_usd"] = current

    out[MODEL_GROWTH_COL] = reliable_growth_for_model(
        base, current, years, min_base_usd=min_base_usd
    )
    return out


def add_experience_features(
    df: pd.DataFrame,
    product_col: str = "hs6",
    destination_col: str = "destination_code",
    product_exports_col: str = "bd_product_exports_usd",
    product_destinations_col: str = "bd_product_destinations",
    destination_exports_col: str = "bd_destination_exports_usd",
    active_product_min_usd: float = DEFAULT_ACTIVE_PRODUCT_MIN_USD,
) -> pd.DataFrame:
    """Add transparent Bangladesh product/destination experience measures.

    Product and destination characteristics are constant within product or destination
    in a given cross-section. Ranking repeated product-market rows would overweight
    products/destinations that happen to appear in more qualifying markets. We therefore
    rank unique entities first and merge those scores back.

    These are *trade familiarity* measures, not proof of production capability.

    Products Bangladesh does not actively export carry no product-scale evidence. About
    four in ten HS6 products have zero Bangladesh exports, so a percentile taken over all
    products put any positive amount, however small, high in the ranking. From the first
    production build (owner's decision, 2026-12-11):

    - ``product_scale_pct`` is 0 for a product whose exports are below
      ``active_product_min_usd`` (nominal USD, the same floor the screening layer uses for
      observed capability); products at or above it are ranked among themselves.
    - ``product_breadth_pct`` is 0 for a product with no destinations; products with at
      least one are ranked among themselves.
    """
    out = df.copy()

    d = (
        out[[destination_col, destination_exports_col]]
        .drop_duplicates(destination_col)
        .copy()
    )
    d["destination_familiarity"] = pct_rank(
        np.log1p(pd.to_numeric(d[destination_exports_col], errors="coerce").fillna(0))
    )
    out = out.drop(columns=["destination_familiarity"], errors="ignore").merge(
        d[[destination_col, "destination_familiarity"]],
        on=destination_col,
        how="left",
        validate="many_to_one",
    )

    p = (
        out[[product_col, product_exports_col, product_destinations_col]]
        .drop_duplicates(product_col)
        .copy()
    )
    exports = pd.to_numeric(p[product_exports_col], errors="coerce").fillna(0)
    active = exports >= float(active_product_min_usd)
    p["product_scale_pct"] = 0.0
    p.loc[active, "product_scale_pct"] = pct_rank(np.log1p(exports[active]))
    destinations = pd.to_numeric(p[product_destinations_col], errors="coerce").fillna(0)
    served = destinations > 0
    p["product_breadth_pct"] = 0.0
    p.loc[served, "product_breadth_pct"] = pct_rank(destinations[served])
    p["product_experience"] = (
        0.75 * p["product_scale_pct"] + 0.25 * p["product_breadth_pct"]
    ).clip(0, 1)
    out = out.drop(
        columns=["product_scale_pct", "product_breadth_pct", "product_experience"],
        errors="ignore",
    ).merge(
        p[[product_col, "product_scale_pct", "product_breadth_pct", "product_experience"]],
        on=product_col,
        how="left",
        validate="many_to_one",
    )
    return out


def add_absolute_model_features(
    df: pd.DataFrame,
    product_exports_col: str = "bd_product_exports_usd",
    product_destinations_col: str = "bd_product_destinations",
    destination_exports_col: str = "bd_destination_exports_usd",
) -> pd.DataFrame:
    """Add absolute-scale features used only by the private predictive layer."""
    out = df.copy()
    out["log_product_exports_usd"] = np.log1p(
        pd.to_numeric(out[product_exports_col], errors="coerce").fillna(0).clip(lower=0)
    )
    out["log_destination_exports_usd"] = np.log1p(
        pd.to_numeric(out[destination_exports_col], errors="coerce").fillna(0).clip(lower=0)
    )
    out["log_product_destinations"] = np.log1p(
        pd.to_numeric(out[product_destinations_col], errors="coerce").fillna(0).clip(lower=0)
    )
    return out


DEFAULT_ATTRACTIVENESS_WEIGHTS = (0.50, 0.30, 0.20)

# Alternative weightings used to show how much the ranking depends on the chosen ones.
# The baseline weights are a judgement, not an estimate, and a transparent index should
# demonstrate that its ordering is not an artefact of that judgement.
ALTERNATIVE_ATTRACTIVENESS_WEIGHTS = {
    "equal": (1 / 3, 1 / 3, 1 / 3),
    "size_heavy": (0.70, 0.20, 0.10),
    "growth_heavy": (0.30, 0.50, 0.20),
    "openness_heavy": (0.35, 0.20, 0.45),
    "size_only": (1.0, 0.0, 0.0),
}


def attractiveness_from_weights(df: pd.DataFrame, weights) -> pd.Series:
    w_size, w_growth, w_open = weights
    return 100 * (
        w_size * pd.to_numeric(df["market_size_pct"], errors="coerce")
        + w_growth * pd.to_numeric(df["market_growth_pct"], errors="coerce")
        + w_open * pd.to_numeric(df["supplier_openness_pct"], errors="coerce")
    )


def attractiveness_weight_sensitivity(
    df: pd.DataFrame,
    alternatives: dict | None = None,
    top_n: int = 5000,
) -> dict:
    """How much does the ranking move if the index weights change?

    Reports the Spearman rank correlation between the published index and each alternative
    weighting, plus the overlap among the top ``top_n`` rows. A high correlation and a high
    overlap mean the ordering is driven by the underlying percentiles rather than by the
    particular weights, which is the claim a transparent index needs to be able to support.
    """
    needed = {"market_size_pct", "market_growth_pct", "supplier_openness_pct"}
    if not needed.issubset(df.columns):
        return {"status": "components_missing"}
    alternatives = alternatives or ALTERNATIVE_ATTRACTIVENESS_WEIGHTS
    base = attractiveness_from_weights(df, DEFAULT_ATTRACTIVENESS_WEIGHTS)
    base_rank = base.rank(pct=True)
    n_top = min(top_n, len(df))
    base_top = set(base.nlargest(n_top).index)

    out = {"status": "ok", "baseline_weights": list(DEFAULT_ATTRACTIVENESS_WEIGHTS),
           "top_n": int(n_top), "alternatives": {}}
    for name, w in alternatives.items():
        alt = attractiveness_from_weights(df, w)
        rho = float(base_rank.corr(alt.rank(pct=True), method="spearman"))
        overlap = len(base_top & set(alt.nlargest(n_top).index)) / n_top if n_top else float("nan")
        out["alternatives"][name] = {
            "weights": list(w),
            "spearman_vs_baseline": rho,
            "top_n_overlap": float(overlap),
        }
    rhos = [v["spearman_vs_baseline"] for v in out["alternatives"].values()]
    out["min_spearman"] = float(min(rhos)) if rhos else None
    return out


def add_transparent_indices(
    df: pd.DataFrame,
    *,
    base_col: str = "market_base_usd_5y",
    growth_base_min_usd: float = DEFAULT_GROWTH_BASE_MIN_USD,
) -> pd.DataFrame:
    """Add descriptive public indices with explicit limits.

    ``market_attractiveness`` summarizes market size, *reliably measured* five-year
    growth, and supplier openness. If a five-year base is absent or below the configured
    threshold, growth receives a neutral percentile rather than a top score.

    ``trade_familiarity_index`` summarizes Bangladesh's observed product export history
    and destination relationship. It deliberately avoids the word ``readiness`` because
    trade history alone does not establish technical or firm-level capability.
    """
    out = df.copy()
    log_market = np.log1p(pd.to_numeric(out["destination_market_usd"], errors="coerce").clip(lower=0))
    out["market_size_pct"] = pct_rank(log_market)

    growth = pd.to_numeric(out["market_cagr_5y"], errors="coerce")
    if base_col in out.columns:
        base = pd.to_numeric(out[base_col], errors="coerce")
        stable = base >= float(growth_base_min_usd)
        out["market_growth_status"] = np.select(
            [stable, base.gt(0) & ~stable],
            ["stable_base", "small_base"],
            default="missing_base",
        )
        ranked_growth = pct_rank(growth.where(stable))
        out["market_growth_pct"] = ranked_growth.fillna(0.5)
    else:
        out["market_growth_status"] = "base_not_supplied"
        fallback = growth.median() if growth.notna().any() else 0.0
        out["market_growth_pct"] = pct_rank(growth.fillna(fallback))

    out["supplier_openness_pct"] = pct_rank(
        (1 - pd.to_numeric(out["supplier_hhi"], errors="coerce")).clip(0, 1)
    )
    w_size, w_growth, w_open = DEFAULT_ATTRACTIVENESS_WEIGHTS
    out["market_attractiveness"] = 100 * (
        w_size * out["market_size_pct"]
        + w_growth * out["market_growth_pct"]
        + w_open * out["supplier_openness_pct"]
    )
    out["trade_familiarity_index"] = 100 * (
        0.60 * out["product_experience"] + 0.40 * out["destination_familiarity"]
    )
    return out


def diagnostic_flags(row: pd.Series) -> str:
    flags = []
    if pd.notna(row.get("market_cagr_5y")) and row["market_cagr_5y"] < 0:
        flags.append("declining_market")
    if row.get("market_growth_status") in {"small_base", "missing_base"}:
        flags.append("growth_base_unreliable")
    if row.get("top_supplier_share", 0) >= 0.60:
        flags.append("high_supplier_concentration")
    if row.get("destination_familiarity", 1) < 0.25:
        flags.append("low_destination_familiarity")
    if row.get("product_experience", 1) < 0.25:
        flags.append("low_product_experience")
    if row.get("bd_market_share", 0) >= 0.20:
        flags.append("already_high_share")
    if row.get("bd_exports_to_destination_usd", 0) == 0:
        flags.append("no_current_bd_exports")
    return ";".join(flags) if flags else "none"
