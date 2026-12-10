#!/usr/bin/env python3
"""End-to-end pilot for the BEOED Trade Access & Tariff Engine.

Runs the whole chain on a small, deliberate set of products and markets: retrieve, parse,
concord to HS2012, resolve the rate each exporter actually faces, and derive the market
access measures. Its purpose is to prove the source chain, not to produce coverage.

    python scripts/build_tariffs_pilot.py              # offline, from the test fixture
    python scripts/build_tariffs_pilot.py --live       # query WITS for real

Offline is the default deliberately. The fixture contains one observation retrieved from
the live endpoint and several synthetic series that exercise paths the live endpoint could
not be made to return; the synthetic rates are not real tariffs and the run labels them as
such in its own output.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from beod.config import load_config  # noqa: E402
from beod.tariffs import (  # noqa: E402
    GraduationScenario, TariffStatus, WitsTrainsAdapter, parse_wits_sdmx,
    load_benchmark, reconcile, diagnose,
    map_to_beoed_nomenclature, load_correspondence, usable,
    build_applicable_rates, mfn_rates, preference_margin, competitor_gaps,
    worst_competitor_gap, graduation_impact, market_access_change,
    input_tariff_exposure, flag_attractive_but_tariff_constrained,
    assert_no_calculated_in_official,
)

FIXTURE = ROOT / "tests" / "fixtures" / "wits_trains_sample.xml"


def _load_optional(path: Path, **kw) -> pd.DataFrame | None:
    return pd.read_csv(path, **kw) if path.exists() else None


def collect(cfg: dict, live: bool) -> pd.DataFrame:
    """Official observations from every enabled source."""
    frames = []
    dests = {d["wits_reporter"]: (int(d["baci_code"]), d["iso3"]) for d in cfg["pilot"]["destinations"]}

    if live and (cfg["sources"]["wits_trains"].get("enabled", True)):
        adapter = WitsTrainsAdapter()
        years = cfg["pilot"]["years"]
        for d in cfg["pilot"]["destinations"]:
            for prod in cfg["pilot"]["products"]:
                got = adapter.fetch(reporter=d["wits_reporter"], year_from=min(years),
                                    year_to=max(years), product=prod["hs6"],
                                    partner=cfg["sources"]["wits_trains"]["partner_world"],
                                    destination_lookup=dests)
                if not got.empty:
                    frames.append(got)
    else:
        frames.append(parse_wits_sdmx(
            FIXTURE.read_text(encoding="utf-8"),
            source_url=f"fixture://{FIXTURE.name}",
            retrieved_at="2026-09-23T00:00:00+00:00",
            destination_lookup=dests,
            # L50 is the TRAINS group "LDC 51 Countries". Mapping it to Bangladesh is an
            # assertion about membership, so it is recorded here and then must be evidenced
            # by the eligibility file before any rate derived from it is used.
            beneficiary_for_partner={"L50": "BGD"},
        ))

    for key, adapter_name in (("eu_access2markets", "EU_ACCESS2MARKETS"),
                              ("uk_trade_tariff", "UK_TRADE_TARIFF"),
                              ("national_customs", "NATIONAL_CUSTOMS")):
        spec = cfg["sources"].get(key) or {}
        if spec.get("enabled") and Path(ROOT / spec["path"]).exists():
            from beod.tariffs import REGISTRY
            frames.append(REGISTRY[adapter_name].fetch(ROOT / spec["path"]))

    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not out.empty:
        assert_no_calculated_in_official(out.columns)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="query WITS instead of the fixture")
    ap.add_argument("--out", default="data/private/tariffs")
    ap.add_argument("--reconcile", metavar="CSV",
                    help="independent extract of published duties; the run fails if the "
                         "engine's applicable rates disagree with it")
    ap.add_argument("--tolerance", type=float, default=0.25,
                    help="percentage points of duty admitted as rounding (default 0.25)")
    args = ap.parse_args()

    cfg = load_config(ROOT / "config" / "tariffs.yml")
    out_dir = ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    official = collect(cfg, args.live)
    if official.empty:
        print("No official observations retrieved. Nothing to derive.")
        return 1

    # --- HS revision handling: concord or drop, never approximate --------------
    corr_path = ROOT / cfg["concordance"]["correspondence_path"]
    corr = load_correspondence(corr_path) if corr_path.exists() else None
    official = map_to_beoed_nomenclature(official, corr)
    keep = usable(official)
    dropped = official.loc[~keep]
    work = official.loc[keep].copy()
    work["hs6"] = work["hs6_beoed"]

    # --- resolve what each exporter actually faces ----------------------------
    elig = _load_optional(ROOT / cfg["sources"]["eligibility"]["path"])
    bd = build_applicable_rates(work, "BGD", eligibility=elig)
    mfn = mfn_rates(work)
    margins = preference_margin(bd, mfn)

    comp_sets = sorted({c for v in cfg["pilot"]["competitors"]["by_sector"].values() for c in v}
                       | set(cfg["pilot"]["competitors"]["default"]))
    competitors = {iso: build_applicable_rates(work, iso, eligibility=elig) for iso in comp_sets}
    gaps = competitor_gaps(bd, competitors)

    scenarios = {s["name"]: GraduationScenario(
        name=s["name"], graduation_date=s["graduation_date"],
        preference_end_date=s.get("preference_end_date"), source_url=s["source_url"],
        stated_on=s["stated_on"], note=s.get("note", "")) for s in cfg["graduation_scenarios"]}
    grad = {}
    for name, sc in scenarios.items():
        if sc.graduation_date == "UNRESOLVED":
            # No date exists, so no loss is computed. Recording the scenario without a
            # number is the honest output; inventing a date to fill the column is not.
            continue
        grad[name] = graduation_impact(margins, sc)

    access = market_access_change(margins)

    link = _load_optional(ROOT / cfg["sources"]["input_linkage"]["path"])
    bd_imports = None  # Bangladesh's own import tariffs: a separate WITS reporter query.
    exposure = input_tariff_exposure(work[["hs6"]].drop_duplicates(), link, bd_imports)

    # --- join to the BEOED product-market layer, if a build exists -------------
    snap_path = ROOT / "data" / "private" / "product_market_v02.parquet"
    if not snap_path.exists():
        snap_path = ROOT / "data" / "private" / "product_market_latest.parquet"
    joined = None
    if snap_path.exists():
        snap = pd.read_parquet(snap_path)
        snap["hs6"] = snap["hs6"].astype(str).str.zfill(6)
        joined = flag_attractive_but_tariff_constrained(
            snap, margins, gaps,
            attractiveness_percentile=cfg["indicators"]["attractiveness_percentile"],
            disadvantage_threshold_pp=cfg["indicators"]["disadvantage_threshold_pp"])
        joined.to_parquet(out_dir / "product_market_tariff_view.parquet", index=False)

    # --- write ----------------------------------------------------------------
    official.to_parquet(out_dir / "tariff_official.parquet", index=False)
    margins.to_parquet(out_dir / "tariff_margins.parquet", index=False)
    gaps.to_parquet(out_dir / "tariff_competitor_gaps.parquet", index=False)
    access.to_parquet(out_dir / "tariff_market_access_change.parquet", index=False)
    for name, frame in grad.items():
        frame.to_parquet(out_dir / f"tariff_graduation_{name}.parquet", index=False)

    # --- the gate: do we agree with the authority that publishes the duty? ------
    reconciliation = None
    if args.reconcile:
        merged, res = reconcile(bd, load_benchmark(Path(args.reconcile)),
                                tolerance_pp=args.tolerance)
        merged.to_parquet(out_dir / "tariff_reconciliation.parquet", index=False)
        reconciliation = res.to_dict()
        reconciliation["diagnosis"] = diagnose(merged)

    report = {
        "mode": "live" if args.live else "fixture",
        "fixture_warning": None if args.live else (
            "Run used tests/fixtures/wits_trains_sample.xml. One series in it was retrieved "
            "from the live WITS endpoint; the rest are synthetic and their rates are not "
            "real tariffs."),
        "official_rows": int(len(official)),
        "rows_usable_after_concordance": int(keep.sum()),
        "rows_dropped_by_concordance": int((~keep).sum()),
        "concordance_drop_reasons": dropped["concordance_status"].value_counts().to_dict(),
        "applicable_status_counts": bd["applicable_status"].value_counts().to_dict(),
        "preference_margin_computed": int(margins["bd_preference_margin_pp"].notna().sum()),
        "competitor_gap_computed": int(gaps["tariff_gap_vs_competitor_pp"].notna().sum()) if not gaps.empty else 0,
        "graduation_scenarios_run": sorted(grad),
        "graduation_scenarios_skipped_no_date": sorted(
            n for n, s in scenarios.items() if s.graduation_date == "UNRESOLVED"),
        "input_exposure_status": exposure["input_exposure_status"].value_counts().to_dict(),
        "joined_to_beoed_snapshot": bool(joined is not None),
        "eligibility_file_supplied": bool(elig is not None),
        "hs_correspondence_supplied": bool(corr is not None),
        "reconciliation": reconciliation,
    }
    (out_dir / "tariff_pilot_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if reconciliation is not None and not reconciliation["passed"]:
        print("\nRECONCILIATION FAILED — do not widen the extraction.\n"
              + reconciliation["note"])
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
