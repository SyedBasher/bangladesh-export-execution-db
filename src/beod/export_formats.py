from __future__ import annotations
from pathlib import Path
import warnings
import pandas as pd
import duckdb

from .screening import sample_priority, UNRANKED_CLASSES

PUBLIC_COLS = [
    "year","hs6","product_name","destination_code","destination_name","iso3",
    "market_base_usd_5y","destination_market_usd","bd_exports_to_destination_usd",
    "bd_product_exports_usd","bd_product_destinations","bd_product_imports_usd","bd_product_import_origins",
    "bd_product_net_exports_usd","bd_product_log_exp_imp_ratio","bd_product_positive_years_5y",
    "bd_product_years_ge_100k_5y","bd_product_years_ge_1m_5y","bd_product_exports_5y_mean_usd",
    "bd_product_exports_5y_max_usd","bd_market_share","market_cagr_5y",
    "market_growth_status","supplier_hhi","top_supplier_share","destination_familiarity",
    "product_scale_pct","product_breadth_pct","product_experience","market_attractiveness",
    "trade_familiarity_index"
]

V02_PUBLIC_EXTRA = [
    "pci","pci_rank","pci_percentile","density_bd","density_bd_percentile",
    "rca_bd","bd_rca1","ubiquity_rca1","world_exports_usd","product_space_status",
    "product_group","manufacturing_screen","feasibility_archetype","commercial_screen_exclusion",
    "capability_status","capability_evidence_status","import_dominance_flag","complexity_upgrade_flag",
    "market_condition","screening_class"
]


STATA_MAX_NAME_LEN = 32


def _check_stata_names(df: pd.DataFrame) -> None:
    """Fail loudly rather than let pandas silently truncate a released variable name.

    ``to_stata`` shortens anything over 32 characters and only emits a warning, so two
    columns sharing a long prefix can quietly become one in the .dta while the Parquet and
    CSV releases still carry both. Any column added here must be short enough to survive.
    """
    # Collisions are reported first because they are the failure that actually loses data:
    # two distinct released variables becoming one column in the .dta.
    truncated = {}
    for c in df.columns:
        truncated.setdefault(str(c)[:STATA_MAX_NAME_LEN], []).append(str(c))
    collisions = {k: v for k, v in truncated.items() if len(v) > 1}
    if collisions:
        raise ValueError(f"Column names collide when truncated for Stata: {collisions}")
    long_names = [c for c in df.columns if len(str(c)) > STATA_MAX_NAME_LEN]
    if long_names:
        raise ValueError(
            "Column names exceed Stata's 32-character limit and would be truncated in the "
            f"released .dta: {sorted(long_names)}. Rename them at construction."
        )


def _stata_safe(df: pd.DataFrame) -> pd.DataFrame:
    """Return a Stata-safe copy while preserving analytical numeric values."""
    _check_stata_names(df)
    out = df.copy()
    if "hs6" in out.columns:
        out["hs6"] = out["hs6"].astype("string").fillna("").str.zfill(6).astype(str)
    for col in out.columns:
        if col == "hs6":
            continue
        if pd.api.types.is_object_dtype(out[col].dtype) or pd.api.types.is_string_dtype(out[col].dtype):
            out[col] = out[col].astype("string").fillna("").astype(str)
    return out


def _write_stata_optional(df: pd.DataFrame, path: Path):
    # A name that would be truncated is a schema defect, not a transient export problem,
    # so it is raised before the tolerant block below rather than downgraded to a warning.
    _check_stata_names(df)
    try:
        _stata_safe(df).to_stata(path, write_index=False, version=118)
    except (ValueError, TypeError, NotImplementedError) as exc:
        warnings.warn(
            f"Stata export skipped because pandas.to_stata rejected a column: {exc}. "
            "Parquet/CSV outputs remain canonical.",
            RuntimeWarning,
        )


def export_public(snapshot: pd.DataFrame, out_dir: Path, sample_rows: int = 5000):
    """Write the full public snapshot. No sample is written here.

    Up to the first production build this also wrote ``beoed_public_sample.csv``, the top
    rows of the whole table by market attractiveness. That was a global ranked list in all
    but name, and most of it was exploratory rows with no Bangladesh exports to the
    destination. The single public sample is now the class-balanced one written by
    :func:`export_public_v02`. ``sample_rows`` is kept so existing callers keep working.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    cols = [c for c in PUBLIC_COLS if c in snapshot.columns]
    pub = snapshot[cols].copy()
    pub.to_parquet(out_dir / "beoed_public_latest.parquet", index=False, compression="zstd")
    pub.to_csv(out_dir / "beoed_public_latest.csv.gz", index=False, compression="gzip")
    # A sample left behind by an earlier build would no longer describe this one.
    (out_dir / "beoed_public_sample.csv").unlink(missing_ok=True)
    _write_stata_optional(pub, out_dir / "beoed_public_latest.dta")


# Sort order inside a screening class. There is no ordering across classes: the classes
# answer different questions and are not points on one scale.
WITHIN_CLASS_ORDER = ["market_attractiveness", "complexity_upgrade_flag",
                      "density_bd_percentile", "trade_familiarity_index"]


def _write_class_sample(pub: pd.DataFrame, cls: str, path: Path, n: int = 1000):
    if cls in UNRANKED_CLASSES:
        raise ValueError(f"{cls} is kept out of ranked lists and has no class sample")
    sub = pub.loc[pub["screening_class"].eq(cls)].copy()
    if sub.empty:
        # Do not leave a file from an earlier build standing in for an empty class.
        path.unlink(missing_ok=True)
        return
    sub = sub.sort_values(
        WITHIN_CLASS_ORDER, ascending=False, na_position="last", kind="mergesort",
    ).head(n)
    sub.to_csv(path, index=False)


def balanced_class_sample(pub: pd.DataFrame, sample_rows: int = 5000) -> pd.DataFrame:
    """The single public sample: rows ranked within screening class only.

    Classes in ``UNRANKED_CLASSES`` are left out. Every other class contributes its top
    rows by ``WITHIN_CLASS_ORDER``, an equal number per class; when a class has fewer rows
    than its share, the spare places go to the other classes in the order
    ``sample_priority`` gives them, each still in its own within-class order. The file is
    grouped by class. A row's position says where it stands inside its class and nothing
    about how it compares with a row of another class.
    """
    temp = pub.loc[~pub["screening_class"].isin(UNRANKED_CLASSES)].copy()
    if temp.empty:
        return temp
    temp["_priority"] = sample_priority(temp)
    order = ["_priority"] + WITHIN_CLASS_ORDER
    ascending = [True] + [False] * len(WITHIN_CLASS_ORDER)
    temp = temp.sort_values(order, ascending=ascending, na_position="last", kind="mergesort")
    temp["_pos"] = temp.groupby("screening_class", sort=False).cumcount()
    per_class = max(1, sample_rows // max(1, temp["screening_class"].nunique()))
    take = temp["_pos"] < per_class
    spare = sample_rows - int(take.sum())
    if spare > 0:
        extra = temp.loc[~take].head(spare).index
        take.loc[extra] = True
    sample = temp.loc[take].head(sample_rows)
    return sample.drop(columns=["_priority", "_pos"]).reset_index(drop=True)


def export_public_v02(snapshot_v02: pd.DataFrame, out_dir: Path, sample_rows: int = 5000):
    """Public transparent screening layer: no private model probabilities.

    There is no global ranked list. The one public sample is balanced across screening
    classes and ordered within class; class-specific extracts are written alongside.
    Exploratory, excluded and latent endowment/recycling rows appear in the full table but
    in no ranked list.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    cols = [c for c in PUBLIC_COLS + V02_PUBLIC_EXTRA if c in snapshot_v02.columns]
    pub = snapshot_v02[cols].copy()
    pub.to_parquet(out_dir / "beoed_public_screening_v02.parquet", index=False, compression="zstd")
    pub.to_csv(out_dir / "beoed_public_screening_v02.csv.gz", index=False, compression="gzip")

    balanced_class_sample(pub, sample_rows).to_csv(
        out_dir / "beoed_public_screening_v02_sample.csv", index=False)
    (out_dir / "beoed_public_sample.csv").unlink(missing_ok=True)

    _write_class_sample(pub, "established_product_market_gap", out_dir / "beoed_established_product_market_gaps_sample.csv")
    _write_class_sample(pub, "emerging_product_market_gap", out_dir / "beoed_emerging_products_sample.csv")
    _write_class_sample(pub, "adjacent_downstream_manufacturing_requires_validation", out_dir / "beoed_adjacent_manufacturing_sample.csv")
    _write_class_sample(pub, "recent_export_signal_requires_validation", out_dir / "beoed_recent_export_signals_sample.csv")
    _write_class_sample(pub, "adjacent_process_industry_requires_validation", out_dir / "beoed_process_industry_validation_sample.csv")
    _write_class_sample(pub, "adjacent_advanced_technology_requires_validation", out_dir / "beoed_advanced_technology_validation_sample.csv")

    _write_stata_optional(pub, out_dir / "beoed_public_screening_v02.dta")


def build_duckdb(data_dir: Path, db_path: Path):
    """Build a portable DuckDB containing physical tables, not external-path views."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    p1 = str(data_dir / "beoed_public_latest.parquet").replace("'", "''")
    con.execute(f"CREATE TABLE public_latest AS SELECT * FROM read_parquet('{p1}')")
    p2 = data_dir / "beoed_public_screening_v02.parquet"
    if p2.exists():
        qp2 = str(p2).replace("'", "''")
        con.execute(f"CREATE TABLE public_screening_v02 AS SELECT * FROM read_parquet('{qp2}')")
    con.close()
