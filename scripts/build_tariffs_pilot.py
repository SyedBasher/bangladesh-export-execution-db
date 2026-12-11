#!/usr/bin/env python3
"""End-to-end pilot for the BEOED Trade Access & Tariff Engine.

Runs the whole chain on a small, deliberate set of products and markets: retrieve, parse,
concord to HS2012, resolve the rate each exporter actually faces, and derive the market
access measures. Its purpose is to prove the source chain, not to produce coverage.

    python scripts/build_tariffs_pilot.py              # offline, from the test fixture
    python scripts/fetch_tariffs.py                    # retrieve WITS into the cache
    python scripts/build_tariffs_pilot.py --live       # build from the fetch cache

Offline is the default deliberately. The fixture contains one observation retrieved from
the live endpoint and several synthetic series that exercise paths the live endpoint could
not be made to return; the synthetic rates are not real tariffs and the run labels them as
such in its own output. Fixture output goes to its own folder, never to the real one.

``--live`` reads the archive written by ``fetch_tariffs.py`` and makes no request of its own,
so the build traces to the exact bytes recorded in the cache manifest.

The reconciliation gate runs before anything is written, and every output row carries
``reconciliation_status``. Nothing is ``reconciled`` unless the gate passed and that row was
compared and matched; the run report's ``layer_status`` says the same for the layer.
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
    CachingFetcher, GraduationScenario, Regime, TariffStatus, parse_wits_sdmx,
    load_benchmark, reconcile, diagnose, label_reconciliation, restrict_to_competitor_sets,
    map_to_beoed_nomenclature, load_correspondence, usable,
    build_applicable_rates, mfn_rates, preference_margin, competitor_gaps,
    worst_competitor_gap, graduation_impact, market_access_change,
    input_tariff_exposure, flag_attractive_but_tariff_constrained,
    assert_no_calculated_in_official,
)

FIXTURE = ROOT / "tests" / "fixtures" / "wits_trains_sample.xml"
DEFAULT_CACHE = ROOT / "data" / "raw" / "tariffs"
SNAPSHOT_CANDIDATES = [ROOT / "data" / "private" / "product_market_v02.parquet",
                       ROOT / "data" / "private" / "product_market_latest.parquet"]


def default_out_dir(live: bool) -> Path:
    """Fixture rates are not real tariffs, so they never land beside real output."""
    return ROOT / "data" / "private" / ("tariffs" if live else "tariffs_fixture")


def competitor_sets_by_hs6(cfg: dict) -> dict[str, list[str]]:
    """Each pilot product's competitor set: its sector's, or the default."""
    comp = cfg["pilot"]["competitors"]
    by_sector = comp.get("by_sector") or {}
    return {str(p["hs6"]).zfill(6): list(by_sector.get(p.get("sector"), comp["default"]))
            for p in cfg["pilot"]["products"]}


def preferential_leg_note(official: pd.DataFrame, beneficiary_iso3: str) -> str:
    """Say plainly whether the engine has any preferential rate for the beneficiary."""
    if official.empty or "regime" not in official.columns:
        return "No official observations, so no preferential leg."
    pref = official[official["regime"].eq(Regime.PREFERENTIAL.value)]
    mine = pref[pref.get("beneficiary_iso3", pd.Series(dtype=object)).eq(beneficiary_iso3)]
    if pref.empty:
        return (f"No preferential observations at all: the sources loaded carry MFN rates "
                f"only, so no {beneficiary_iso3} applicable rate can be resolved and the "
                "reconciliation gate has nothing to compare. WITS SDMX serves the MFN "
                "schedule (partner 000); preferences need a group-keyed source or a "
                "national extract.")
    if mine.empty:
        return (f"Preferential observations exist ({len(pref)} rows) but none is attributed "
                f"to {beneficiary_iso3}; group membership must be mapped and evidenced.")
    return f"{len(mine)} preferential observations attributed to {beneficiary_iso3}."


def _load_optional(path: Path, **kw) -> pd.DataFrame | None:
    return pd.read_csv(path, **kw) if path.exists() else None


def collect(cfg: dict, live: bool, cache_dir: Path | None = None) -> pd.DataFrame:
    """Official observations from every enabled source."""
    frames = []
    dests = {d["wits_reporter"]: (int(d["baci_code"]), d["iso3"]) for d in cfg["pilot"]["destinations"]}

    if live and (cfg["sources"]["wits_trains"].get("enabled", True)):
        # Read the archive fetch_tariffs.py wrote; never re-query here. The cache manifest
        # is the provenance record, and a second retrieval would bypass it.
        fetcher = CachingFetcher(cache_dir=Path(cache_dir or DEFAULT_CACHE))
        got = fetcher.parse_cached(destination_lookup=dests)
        if not got.empty:
            frames.append(got)
    elif not live:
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
    ap.add_argument("--live", action="store_true",
                    help="build from the fetch cache (run fetch_tariffs.py first) instead of "
                         "the fixture")
    ap.add_argument("--cache", default=str(DEFAULT_CACHE),
                    help="fetch cache to read in --live mode")
    ap.add_argument("--out", default=None,
                    help="output folder (default data/private/tariffs, or "
                         "data/private/tariffs_fixture without --live)")
    ap.add_argument("--reconcile", metavar="CSV",
                    help="independent extract of published duties; the run fails if the "
                         "engine's applicable rates disagree with it")
    ap.add_argument("--tolerance", type=float, default=0.25,
                    help="percentage points of duty admitted as rounding (default 0.25)")
    args = ap.parse_args()

    cfg = load_config(ROOT / "config" / "tariffs.yml")
    out_dir = Path(args.out) if args.out else default_out_dir(args.live)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    official = collect(cfg, args.live, cache_dir=Path(args.cache))
    if official.empty:
        print("No official observations found. In --live mode run "
              "scripts/fetch_tariffs.py first. Nothing to derive.")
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

    sets_by_hs6 = competitor_sets_by_hs6(cfg)
    comp_sets = sorted({c for v in sets_by_hs6.values() for c in v})
    competitors = {iso: build_applicable_rates(work, iso, eligibility=elig) for iso in comp_sets}
    gaps = restrict_to_competitor_sets(competitor_gaps(bd, competitors), sets_by_hs6)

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
    # --- the gate, before anything is written ---------------------------------
    reconciliation, merged, passed = None, None, None
    if args.reconcile:
        merged, res = reconcile(bd, load_benchmark(Path(args.reconcile)),
                                tolerance_pp=args.tolerance)
        passed = bool(res.passed)
        reconciliation = res.to_dict()
        reconciliation["diagnosis"] = diagnose(merged)

    def _label(frame: pd.DataFrame) -> pd.DataFrame:
        return label_reconciliation(frame, merged, passed)

    bd, margins, gaps, access = _label(bd), _label(margins), _label(gaps), _label(access)
    grad = {name: _label(frame) for name, frame in grad.items()}
    layer_status = "pilot_reconciled" if passed else "pilot_unreconciled"

    snap_path = next((p for p in SNAPSHOT_CANDIDATES if p.exists()), None)
    joined = None
    if snap_path is not None:
        snap = pd.read_parquet(snap_path)
        snap["hs6"] = snap["hs6"].astype(str).str.zfill(6)
        joined = flag_attractive_but_tariff_constrained(
            snap, margins, gaps,
            attractiveness_percentile=cfg["indicators"]["attractiveness_percentile"],
            disadvantage_threshold_pp=cfg["indicators"]["disadvantage_threshold_pp"])
        joined["tariff_layer_status"] = layer_status
        joined.to_parquet(out_dir / "product_market_tariff_view.parquet", index=False)

    # --- write ----------------------------------------------------------------
    official.to_parquet(out_dir / "tariff_official.parquet", index=False)
    bd.to_parquet(out_dir / "tariff_applicable_bgd.parquet", index=False)
    margins.to_parquet(out_dir / "tariff_margins.parquet", index=False)
    gaps.to_parquet(out_dir / "tariff_competitor_gaps.parquet", index=False)
    access.to_parquet(out_dir / "tariff_market_access_change.parquet", index=False)
    for name, frame in grad.items():
        frame.to_parquet(out_dir / f"tariff_graduation_{name}.parquet", index=False)

    if merged is not None:
        merged.to_parquet(out_dir / "tariff_reconciliation.parquet", index=False)

    report = {
        "mode": "live" if args.live else "fixture",
        "layer_status": layer_status,
        "layer_status_note": (
            "Reconciliation gate passed. Only rows labelled 'reconciled' were checked "
            "against the authority's published duty." if passed else
            "Pilot, unreconciled. No rate in this run has been checked against the "
            "granting authority; do not present any as observed."),
        "preferential_leg": preferential_leg_note(work, "BGD"),
        "reconciliation_status_counts": margins["reconciliation_status"].value_counts().to_dict(),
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
