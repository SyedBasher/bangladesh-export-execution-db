"""The gate that must pass before the tariff engine is scaled beyond a pilot.

The engine computes a preference margin from two legs that come from different publishers.
If the arithmetic is right but a leg is misaligned -- a different nomenclature, a different
averaging basis, a rate quoted per unit rather than ad valorem, a scheme that turns out not
to apply -- the margin will still look perfectly reasonable. Nothing inside the engine can
detect that, because every input is internally consistent.

The only way to find it is to take a market where the granting authority publishes the
applicable duty itself, compare what the engine says against what the authority says, and
refuse to scale until they agree. That is what this module does. It is deliberately a gate
rather than a report: ``reconcile`` returns a pass/fail, and the pilot script is expected to
stop on a failure rather than carry a discrepancy into a wider extraction.

A tolerance is provided because the two sides are not always the same object. An HS6 figure
from TRAINS is an average over national tariff lines, while an authority's published duty is
a specific line. Where the underlying lines all carry the same rate the two coincide exactly;
where they do not, a small difference is expected and a large one is a misalignment. The
default tolerance is tight on purpose: a quarter of a percentage point admits rounding and
little else.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd

from .schema import TariffStatus

REQUIRED_BENCHMARK_COLUMNS = (
    "hs6", "destination_code", "year", "beneficiary_iso3",
    "published_rate_pct", "source", "source_url", "retrieved_at",
)


@dataclass
class ReconciliationResult:
    passed: bool
    compared: int
    matched: int
    mismatched: int
    engine_only: int
    benchmark_only: int
    tolerance_pp: float
    max_abs_difference_pp: float | None
    mean_abs_difference_pp: float | None
    worst_offenders: list
    note: str

    def to_dict(self) -> dict:
        return asdict(self)


def load_benchmark(path) -> pd.DataFrame:
    """An independent extract of applicable duties, used as the truth side of the check.

    This is not another copy of the engine's own source. It must come from the granting
    authority -- the EU's TARIC consultation or its raw extract, the UK Integrated Online
    Tariff, a national customs schedule -- so that agreement means two independent chains
    reached the same number, not that one chain was read twice.
    """
    d = pd.read_csv(path, dtype={"hs6": str})
    missing = [c for c in REQUIRED_BENCHMARK_COLUMNS if c not in d.columns]
    if missing:
        raise ValueError(
            f"benchmark extract is missing {missing}. A reconciliation source without its "
            "own provenance cannot settle a disagreement about provenance."
        )
    d["hs6"] = d["hs6"].astype(str).str.zfill(6)
    d["year"] = pd.to_numeric(d["year"], errors="coerce").astype("Int64")
    return d


def reconcile(applicable: pd.DataFrame, benchmark: pd.DataFrame,
              beneficiary_iso3: str = "BGD", tolerance_pp: float = 0.25,
              max_offenders: int = 20) -> tuple[pd.DataFrame, ReconciliationResult]:
    """Compare the engine's resolved applicable rate against a published duty.

    Only rows the engine considers usable are compared. A row the engine declined to resolve
    is not a mismatch -- it is the engine working -- and counting it as one would push a
    later maintainer toward loosening exactly the checks that make the output trustworthy.
    Those rows are reported separately as ``benchmark_only``.
    """
    eng = applicable.copy()
    # An engine frame that resolved nothing may arrive with no columns at all. Give it the
    # expected shape so the comparison reports "nothing compared" rather than raising: a
    # chain that produced no usable rate is a result the gate has to be able to state.
    for col in ("hs6", "destination_code", "year", "applicable_rate_pct"):
        if col not in eng.columns:
            eng[col] = pd.Series(dtype="object" if col == "hs6" else "float64")
    if "applicable_status" in eng.columns:
        eng = eng[eng["applicable_status"].eq(TariffStatus.OBSERVED.value)]
    eng = eng[["hs6", "destination_code", "year", "applicable_rate_pct"]].copy()
    eng["hs6"] = eng["hs6"].astype(str).str.zfill(6)
    eng["year"] = pd.to_numeric(eng["year"], errors="coerce").astype("Int64")

    bench = benchmark[benchmark["beneficiary_iso3"].eq(beneficiary_iso3)].copy()
    bench = bench[["hs6", "destination_code", "year", "published_rate_pct",
                   "source", "source_url"]]

    merged = eng.merge(bench, on=["hs6", "destination_code", "year"],
                       how="outer", indicator=True)
    both = merged["_merge"].eq("both")
    merged["difference_pp"] = np.where(
        both, merged["applicable_rate_pct"] - merged["published_rate_pct"], np.nan)
    # Nullable boolean: a row present on only one side is neither within tolerance nor
    # outside it, and collapsing that to False would count the engine's own refusals as
    # disagreements.
    merged["within_tolerance"] = pd.Series(
        merged["difference_pp"].abs().le(tolerance_pp), index=merged.index, dtype="boolean")
    merged.loc[~both, "within_tolerance"] = pd.NA

    compared = int(both.sum())
    matched = int(merged.loc[both, "within_tolerance"].fillna(False).sum())
    mismatched = compared - matched
    engine_only = int(merged["_merge"].eq("left_only").sum())
    benchmark_only = int(merged["_merge"].eq("right_only").sum())

    diffs = merged.loc[both, "difference_pp"].abs()
    offenders = (merged.loc[both & ~merged["within_tolerance"].fillna(False)]
                 .assign(abs_diff=lambda d: d["difference_pp"].abs())
                 .sort_values("abs_diff", ascending=False)
                 .head(max_offenders)[["hs6", "destination_code", "year",
                                       "applicable_rate_pct", "published_rate_pct",
                                       "difference_pp", "source"]]
                 .to_dict("records"))

    if compared == 0:
        note = ("Nothing could be compared. Either the engine resolved no applicable rate "
                "for this beneficiary, or the benchmark covers different product-markets. "
                "An empty comparison is not a pass.")
        passed = False
    elif mismatched == 0:
        note = (f"All {compared} comparable rates agree within {tolerance_pp} percentage "
                "points. The source chain is validated for this market and the extraction "
                "can be widened.")
        passed = True
    else:
        note = (f"{mismatched} of {compared} rates disagree by more than {tolerance_pp} "
                "percentage points. Do not widen the extraction: a systematic difference "
                "usually means a nomenclature, averaging basis or scheme mismatch rather "
                "than an arithmetic error, and it will be reproduced at scale.")
        passed = False

    result = ReconciliationResult(
        passed=passed, compared=compared, matched=matched, mismatched=mismatched,
        engine_only=engine_only, benchmark_only=benchmark_only,
        tolerance_pp=float(tolerance_pp),
        max_abs_difference_pp=float(diffs.max()) if len(diffs) and diffs.notna().any() else None,
        mean_abs_difference_pp=float(diffs.mean()) if len(diffs) and diffs.notna().any() else None,
        worst_offenders=offenders, note=note,
    )
    return merged.drop(columns=["_merge"]), result


def diagnose(merged: pd.DataFrame) -> dict:
    """Cheap hints about what a systematic disagreement is likely to be.

    A constant offset across many products points at a different averaging basis or a
    missing component of the duty. A difference that is zero for some products and equal to
    the whole published rate for others points at a preference that applies to part of the
    subheading. Neither is conclusive, and both are better than staring at a list.
    """
    d = merged.dropna(subset=["difference_pp"])
    if d.empty:
        return {"status": "nothing_to_diagnose"}
    diff = d["difference_pp"]
    out = {
        "n": int(len(d)),
        "median_difference_pp": float(diff.median()),
        "share_exact": float(diff.abs().le(1e-9).mean()),
        "share_engine_higher": float(diff.gt(0).mean()),
        "share_engine_lower": float(diff.lt(0).mean()),
    }
    if diff.abs().gt(1e-9).any():
        nonzero = diff[diff.abs().gt(1e-9)]
        out["nonzero_spread_pp"] = float(nonzero.max() - nonzero.min())
        out["constant_offset_suspected"] = bool(nonzero.std() < 0.05 and abs(nonzero.mean()) > 0.25)
        equals_published = (d["applicable_rate_pct"].sub(d["published_rate_pct"]).abs()
                            .sub(d["published_rate_pct"].abs()).abs().le(1e-9))
        out["partial_coverage_suspected"] = bool(equals_published.mean() > 0.2)
    return out


RECONCILIATION_LABELS = (
    "reconciled",                      # gate passed and this row matched the authority
    "unreconciled_gate_not_run",       # no benchmark was supplied
    "unreconciled_gate_failed",        # gate ran and failed: nothing in the run is validated
    "unreconciled_not_in_benchmark",   # gate passed, but the authority's extract lacks this row
)


def label_reconciliation(frame: pd.DataFrame, merged: pd.DataFrame | None,
                         passed: bool | None) -> pd.DataFrame:
    """Attach ``reconciliation_status`` to every row of an engine output.

    ``applicable_status`` says whether a publisher's rate was observed; it does not say the
    chain that produced it was checked. This label does. A row is ``reconciled`` only when
    the gate passed and the row itself was compared and matched. A failed gate leaves every
    row unreconciled, including the ones that happened to agree, because a failure means
    the chain is not validated for this market.
    """
    out = frame.copy()
    if merged is None or passed is None:
        out["reconciliation_status"] = "unreconciled_gate_not_run"
        return out
    if not passed:
        out["reconciliation_status"] = "unreconciled_gate_failed"
        return out
    ok = merged[merged["within_tolerance"].fillna(False).astype(bool)]
    keys = {(str(h).zfill(6), int(d), int(y))
            for h, d, y in zip(ok["hs6"], ok["destination_code"], ok["year"])}
    status = []
    for h, d, y in zip(out["hs6"], out["destination_code"], out["year"]):
        try:
            k = (str(h).zfill(6), int(d), int(y))
        except (TypeError, ValueError):
            k = None
        status.append("reconciled" if k in keys else "unreconciled_not_in_benchmark")
    out["reconciliation_status"] = status
    return out
