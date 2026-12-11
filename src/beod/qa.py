from __future__ import annotations
from pathlib import Path
import json
import re
import duckdb
import numpy as np
import pandas as pd

from .features import attractiveness_weight_sensitivity
from .screening import (
    SCREENING_CLASSES,
    CAPABILITY_STATUSES,
    CAPABILITY_EVIDENCE_STATUSES,
    FEASIBILITY_ARCHETYPES,
)

BAD_TEXT_RE = re.compile(r"Ã|Â|â€|ðŸ")


def _rate(s: pd.Series) -> float:
    return float(s.mean()) if len(s) else 0.0


def _bounds_fail(s: pd.Series, lo: float, hi: float, tol: float = 1e-9) -> int:
    x = pd.to_numeric(s, errors="coerce")
    return int(((x < lo-tol) | (x > hi+tol)).sum())


def _check_model_quality(
    validation: dict | None,
    failures: list[str],
    warnings: list[str],
    thresholds: dict | None = None,
) -> dict | None:
    if not validation:
        warnings.append("validation report missing")
        return None
    t = thresholds or {}
    out = {}
    specs = {
        "entry_probability_3y": {
            "min_auc": float(t.get("entry_min_auc", 0.80)),
            "min_lift": float(t.get("entry_min_lift", 5.0)),
            "slope": (0.70, 1.30),
        },
        "persistence_probability_3y": {
            "min_auc": float(t.get("persistence_min_auc", 0.60)),
            "min_lift": float(t.get("persistence_min_lift", 1.20)),
            "slope": (0.60, 1.50),
        },
    }
    for key, rule in specs.items():
        block = validation.get(key)
        if not block:
            warnings.append(f"{key} validation block missing")
            continue
        latest = block.get("latest_holdout", {})
        pair = block.get("pair_blocked_holdout") or {}
        out[key] = {
            "auc": latest.get("auc"),
            "pr_auc": latest.get("pr_auc"),
            "brier_skill": latest.get("brier_skill"),
            "top_5pct_lift": latest.get("top_5pct_lift"),
            "calibration_intercept": latest.get("calibration_intercept"),
            "calibration_slope": latest.get("calibration_slope"),
            "ece_10bin": latest.get("ece_10bin"),
            "pair_blocked_auc": pair.get("auc"),
            "pair_blocked_pr_auc": pair.get("pr_auc"),
        }
        # A temporal split still trains and tests on the same hs6 x destination pairs, so a
        # large gap against the pair-blocked figure means the headline number is carried by
        # relationship-specific memory rather than by transferable structure.
        if not pair:
            warnings.append(f"{key} has no pair-blocked holdout; temporal AUC may be optimistic")
        elif latest.get("auc") is not None and pair.get("auc") is not None:
            gap = float(latest["auc"]) - float(pair["auc"])
            out[key]["temporal_minus_pair_blocked_auc"] = gap
            if gap > 0.05:
                warnings.append(
                    f"{key} temporal AUC exceeds pair-blocked AUC by {gap:.3f}; "
                    "report the pair-blocked figure alongside any external claim"
                )
        auc = latest.get("auc")
        skill = latest.get("brier_skill")
        lift = latest.get("top_5pct_lift")
        cint = latest.get("calibration_intercept")
        slope = latest.get("calibration_slope")
        if auc is None or auc < rule["min_auc"]:
            failures.append(f"{key} latest holdout AUC below {rule['min_auc']:.2f}")
        if skill is None or skill <= 0:
            failures.append(f"{key} has non-positive Brier skill on latest holdout")
        if lift is not None and lift < rule["min_lift"]:
            warnings.append(f"{key} top-5% lift {lift:.2f} is below preferred {rule['min_lift']:.2f}")
        if cint is not None and abs(cint) > 0.50:
            warnings.append(f"{key} calibration intercept {cint:.2f} indicates material level miscalibration")
        if slope is not None and not (rule["slope"][0] <= slope <= rule["slope"][1]):
            warnings.append(f"{key} calibration slope {slope:.2f} lies outside preferred range {rule['slope']}")
    return out


def audit_release(
    public_path: Path,
    v02_path: Path | None,
    duckdb_path: Path,
    annual_bd_flows_path: Path | None,
    eci_path: Path | None,
    validation_path: Path | None,
    min_market_usd: float,
    model_thresholds: dict | None = None,
    private_snapshot_path: Path | None = None,
) -> dict:
    pub = pd.read_parquet(public_path)
    # The weight-sensitivity check needs the three component percentiles, which are
    # deliberately not published. Read them from the private snapshot, never from the
    # public file, so the check runs without widening the public schema.
    components = ["market_size_pct", "market_growth_pct", "supplier_openness_pct"]
    if private_snapshot_path is not None and Path(private_snapshot_path).exists():
        sens_frame = pd.read_parquet(private_snapshot_path, columns=components)
        sens_source = "private_snapshot"
    else:
        sens_frame = pub
        sens_source = "public_file"
    sensitivity = attractiveness_weight_sensitivity(sens_frame)
    sensitivity["components_source"] = sens_source
    failures: list[str] = []
    warnings: list[str] = []

    keys = ["year","hs6","destination_code"]
    duplicate_rows = int(pub.duplicated(keys).sum())
    iso_blank = pub["iso3"].isna() | pub["iso3"].astype("string").str.strip().eq("") if "iso3" in pub else pd.Series(True,index=pub.index)
    iso_missing = _rate(iso_blank)
    invalid_iso = int((~pub["iso3"].astype("string").fillna("").str.match(r"^(|[A-Z]{3})$")).sum()) if "iso3" in pub else len(pub)
    dest_missing = _rate(pub["destination_name"].isna()) if "destination_name" in pub else 1.0
    product_missing = _rate(pub["product_name"].isna()) if "product_name" in pub else 1.0
    bad_text = 0
    for c in ["destination_name","product_name"]:
        if c in pub:
            bad_text += int(pub[c].astype("string").fillna("").str.contains(BAD_TEXT_RE).sum())

    share_gap = np.abs(
        pd.to_numeric(pub["bd_market_share"], errors="coerce").to_numpy(float)
        - (
            pd.to_numeric(pub["bd_exports_to_destination_usd"], errors="coerce").to_numpy(float)
            / pd.to_numeric(pub["destination_market_usd"], errors="coerce").replace(0,np.nan).to_numpy(float)
        )
    )
    # np.nanmax raises on an all-NaN slice, which would turn an empty or fully missing
    # column into a crash rather than a reported QA failure.
    share_identity = float(np.nanmax(share_gap)) if np.isfinite(share_gap).any() else np.nan

    missing_iso_destinations = []
    if "destination_name" in pub and iso_blank.any():
        m = (pub.loc[iso_blank, ["destination_code","destination_name"]]
             .value_counts(dropna=False).reset_index(name="row_count")
             .sort_values("row_count",ascending=False).head(25))
        missing_iso_destinations = m.to_dict("records")

    growth_counts = pub["market_growth_status"].value_counts(dropna=False).to_dict() if "market_growth_status" in pub else {}
    summary = {
        "row_count": int(len(pub)),
        "years": sorted(map(int, pd.Series(pub["year"].dropna().unique()).tolist())),
        "hs6_count": int(pub["hs6"].astype(str).nunique()),
        "destination_count": int(pub["destination_code"].nunique()),
        "duplicate_key_rows": duplicate_rows,
        "iso3_missing_rate": iso_missing,
        "iso3_invalid_count": invalid_iso,
        "iso3_missing_destinations": missing_iso_destinations,
        "destination_name_missing_rate": dest_missing,
        "product_name_missing_rate": product_missing,
        "mojibake_row_cells": bad_text,
        "share_identity_max_abs_error": share_identity if np.isfinite(share_identity) else None,
        "zero_bd_export_share": float((pd.to_numeric(pub["bd_exports_to_destination_usd"],errors="coerce").fillna(0)==0).mean()),
        "screening_bd_exports_usd": float(pd.to_numeric(pub["bd_exports_to_destination_usd"],errors="coerce").fillna(0).sum()),
        "market_growth_status_counts": {str(k):int(v) for k,v in growth_counts.items()},
        # The published index weights are a judgement. This records how far the ranking
        # moves under alternative weightings so the judgement can be defended or revised.
        "attractiveness_weight_sensitivity": sensitivity,
    }

    if annual_bd_flows_path and annual_bd_flows_path.exists():
        annual = pd.read_parquet(annual_bd_flows_path)
        all_bd = float(pd.to_numeric(annual["bd_exports_to_destination_usd"],errors="coerce").fillna(0).sum())
        summary["all_bd_exports_usd"] = all_bd
        summary["screening_export_coverage"] = summary["screening_bd_exports_usd"] / all_bd if all_bd > 0 else None

    if len(pub) < 100_000:
        failures.append("public row count unexpectedly below 100,000")
    if summary["hs6_count"] < 3_000:
        failures.append("HS6 coverage unexpectedly below 3,000 products")
    if summary["destination_count"] < 150:
        failures.append("destination coverage unexpectedly below 150 economies")
    if duplicate_rows:
        failures.append(f"{duplicate_rows} duplicate year-HS6-destination rows")
    if iso_missing > 0.05:
        failures.append(f"ISO3 missing rate {iso_missing:.1%} exceeds 5%")
    elif iso_missing > 0:
        warnings.append("Some BACI destinations have no standard ISO3 code; inspect iso3_missing_destinations rather than imputing one")
    if invalid_iso:
        failures.append(f"{invalid_iso} nonblank ISO3 values are not three uppercase letters")
    if dest_missing > 0.01:
        failures.append(f"destination-name missing rate {dest_missing:.1%} exceeds 1%")
    if product_missing > 0.01:
        failures.append(f"product-name missing rate {product_missing:.1%} exceeds 1%")
    if bad_text:
        failures.append(f"{bad_text} text cells retain common mojibake markers")
    sens = summary.get("attractiveness_weight_sensitivity") or {}
    if sens.get("status") != "ok":
        warnings.append(
            "market_attractiveness weight-sensitivity check did not run "
            f"(status: {sens.get('status')}); the index is unverified against alternative weights")
    if sens.get("status") == "ok" and sens.get("min_spearman") is not None and sens["min_spearman"] < 0.80:
        warnings.append(
            f"market_attractiveness ranking is weight-sensitive: the worst alternative "
            f"weighting correlates at rho={sens['min_spearman']:.2f}; publish the "
            "sensitivity table alongside the index")
    if summary["share_identity_max_abs_error"] is not None and summary["share_identity_max_abs_error"] > 1e-9:
        failures.append("Bangladesh market-share arithmetic identity fails tolerance")

    for col,lo,hi in [
        ("bd_market_share",0,1), ("supplier_hhi",0,1), ("top_supplier_share",0,1),
        ("destination_familiarity",0,1), ("product_experience",0,1),
        ("market_attractiveness",0,100), ("trade_familiarity_index",0,100),
    ]:
        if col not in pub:
            failures.append(f"required public field missing: {col}")
            continue
        n = _bounds_fail(pub[col],lo,hi)
        if n:
            failures.append(f"{col}: {n} values outside [{lo},{hi}]")
    below_market = int((pd.to_numeric(pub["destination_market_usd"],errors="coerce") < min_market_usd-1).sum())
    if below_market:
        failures.append(f"{below_market} rows below configured destination-product market threshold")

    v02_summary = None
    if v02_path and v02_path.exists():
        v = pd.read_parquet(v02_path)
        class_counts = v["screening_class"].value_counts(dropna=False).to_dict() if "screening_class" in v else {}
        capability_counts = v["capability_status"].value_counts(dropna=False).to_dict() if "capability_status" in v else {}
        evidence_counts = v["capability_evidence_status"].value_counts(dropna=False).to_dict() if "capability_evidence_status" in v else {}
        archetype_counts = v["feasibility_archetype"].value_counts(dropna=False).to_dict() if "feasibility_archetype" in v else {}
        import_dom = int(v["import_dominance_flag"].fillna(False).sum()) if "import_dominance_flag" in v else 0
        v02_summary = {
            "row_count": int(len(v)),
            "pci_coverage": float(v["pci"].notna().mean()) if "pci" in v else 0.0,
            "density_bd_coverage": float(v["density_bd"].notna().mean()) if "density_bd" in v else 0.0,
            "rca_bd_coverage": float(v["rca_bd"].notna().mean()) if "rca_bd" in v else 0.0,
            "screening_class_counts": {str(k):int(val) for k,val in class_counts.items()},
            "capability_status_counts": {str(k):int(val) for k,val in capability_counts.items()},
            "capability_evidence_counts": {str(k):int(val) for k,val in evidence_counts.items()},
            "feasibility_archetype_counts": {str(k):int(val) for k,val in archetype_counts.items()},
            "import_dominance_rows": import_dom,
            "complexity_upgrade_rows": int(v["complexity_upgrade_flag"].fillna(False).sum()) if "complexity_upgrade_flag" in v else 0,
        }
        if len(v) != len(pub):
            failures.append("complexity screening row count differs from the trade core public snapshot")
        for c in ["pci_coverage","density_bd_coverage","rca_bd_coverage"]:
            if v02_summary[c] < 0.95:
                failures.append(f"complexity layer {c} below 95%")
        if "density_bd" in v and _bounds_fail(v["density_bd"],0,1):
            failures.append("density_bd has values outside [0,1]")
        for col in [
            "capability_status","capability_evidence_status","screening_class","product_group",
            "feasibility_archetype","commercial_screen_exclusion","market_condition","import_dominance_flag"
        ]:
            if col not in v or v[col].isna().any():
                failures.append(f"complexity classification field missing/incomplete: {col}")

        # Semantics checks: outward-facing gap classes require persistent observed export evidence.
        if "capability_evidence_status" in v and "screening_class" in v:
            persistent = v["capability_evidence_status"].isin(["persistent_large","persistent_small"])
            bad_est = int((v["screening_class"].eq("established_product_market_gap") & ~persistent).sum())
            if bad_est:
                failures.append(f"{bad_est} established market-gap rows lack persistent export evidence")
            bad_emg = int((v["screening_class"].eq("emerging_product_market_gap") & ~v["capability_evidence_status"].eq("persistent_large")).sum())
            if bad_emg:
                failures.append(f"{bad_emg} emerging market-gap rows lack persistent-large export evidence")
        if "import_dominance_flag" in v and "screening_class" in v:
            bad_import = int((v["screening_class"].eq("emerging_product_market_gap") & v["import_dominance_flag"].fillna(False)).sum())
            if bad_import:
                failures.append(f"{bad_import} emerging market-gap rows are import-dominant")
        # Any value the build emits that is not in the canonical vocabulary is a released
        # category with no published definition, which is how the data dictionary fell
        # behind the code between v0.1.2 and v0.1.3.
        vocab = {
            "screening_class": SCREENING_CLASSES,
            "capability_status": CAPABILITY_STATUSES,
            "capability_evidence_status": CAPABILITY_EVIDENCE_STATUSES,
            "feasibility_archetype": FEASIBILITY_ARCHETYPES,
        }
        for col, allowed in vocab.items():
            if col in v:
                seen = set(v[col].dropna().astype(str).unique())
                unknown = sorted(seen - set(allowed))
                if unknown:
                    failures.append(f"{col} emits values absent from the documented vocabulary: {unknown}")
        v02_summary["undocumented_category_values"] = {
            col: sorted(set(v[col].dropna().astype(str).unique()) - set(allowed))
            for col, allowed in vocab.items() if col in v
        }

        if "commercial_screen_exclusion" in v and "screening_class" in v:
            excluded = v["commercial_screen_exclusion"].ne("none")
            allowed = v["screening_class"].eq("excluded_regulated_product")
            leaked = int((excluded & ~allowed).sum())
            if leaked:
                failures.append(f"{leaked} excluded regulated rows leaked into commercial screening classes")

    duckdb_summary = {"exists": duckdb_path.exists()}
    if duckdb_path.exists():
        con = duckdb.connect(str(duckdb_path), read_only=True)
        try:
            table_count = int(con.execute("SELECT COUNT(*) FROM public_latest").fetchone()[0])
            physical = int(con.execute("SELECT COUNT(*) FROM duckdb_tables() WHERE table_name='public_latest'").fetchone()[0])
            views = int(con.execute("SELECT COUNT(*) FROM duckdb_views() WHERE view_name='public_latest'").fetchone()[0])
            v02_table = int(con.execute("SELECT COUNT(*) FROM duckdb_tables() WHERE table_name='public_screening_v02'").fetchone()[0])
        finally:
            con.close()
        duckdb_summary.update({"public_latest_rows":table_count,"physical_table":bool(physical),"view_count":views,"v02_physical_table":bool(v02_table)})
        if table_count != len(pub):
            failures.append("DuckDB public_latest row count differs from Parquet")
        if not physical or views:
            failures.append("DuckDB public_latest is not a self-contained physical table")
        if v02_path and v02_path.exists() and not v02_table:
            failures.append("DuckDB public_screening_v02 physical table missing")
    else:
        failures.append("DuckDB output missing")

    eci_summary = None
    if eci_path and eci_path.exists():
        e = pd.read_parquet(eci_path)
        eci_summary = {
            "country_count": int(len(e)),
            "eci_missing_rate": float(e["eci"].isna().mean()) if "eci" in e else 1.0,
        }
        if len(e) < 150:
            warnings.append("ECI table contains fewer than 150 economies; inspect country coverage")

    validation = json.loads(validation_path.read_text(encoding="utf-8")) if validation_path and validation_path.exists() else None
    model_quality = _check_model_quality(validation, failures, warnings, model_thresholds)

    return {
        "qa_pass": len(failures) == 0,
        "critical_failures": failures,
        "warnings": warnings,
        "public_summary": summary,
        "v02_summary": v02_summary,
        "duckdb_summary": duckdb_summary,
        "eci_summary": eci_summary,
        "model_quality_summary": model_quality,
        "validation": validation,
    }


def write_qa_report(report: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
