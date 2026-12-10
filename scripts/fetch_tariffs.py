#!/usr/bin/env python3
"""Retrieve tariff observations into the local cache, resumably.

    python scripts/fetch_tariffs.py --dry-run     # print the query plan, fetch nothing
    python scripts/fetch_tariffs.py               # fetch what is not already cached
    python scripts/fetch_tariffs.py --refresh     # re-fetch everything

Every raw response is archived under data/raw/tariffs with its SHA-256 recorded in a
manifest, so a released figure traces back to the bytes a publisher served. Re-running is
safe and cheap: a key already held with a 200 or a 404 is skipped.

This needs open outbound HTTPS to wits.worldbank.org. It does not run in CI and does not
need to: the cache is the input to the build, and the build reads the cache.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from beod.config import load_config  # noqa: E402
from beod.tariffs import CachingFetcher, build_plan, manifest_summary  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    ap.add_argument("--cache", default="data/raw/tariffs")
    args = ap.parse_args()

    cfg = load_config(ROOT / "config" / "tariffs.yml")
    pilot = cfg["pilot"]
    plans = build_plan(
        reporters=[d["wits_reporter"] for d in pilot["destinations"]],
        products=[p["hs6"] for p in pilot["products"]],
        years=pilot["years"],
        partner=cfg["sources"]["wits_trains"]["partner_world"],
        datatype=cfg["sources"]["wits_trains"]["datatype"],
    )

    if args.dry_run:
        print(f"{len(plans)} requests planned:")
        for p in plans:
            print(f"  {p.label:28s} {p.url}")
        return 0

    fetcher = CachingFetcher(cache_dir=ROOT / args.cache, delay_seconds=args.delay)
    manifest = fetcher.fetch(plans, refresh=args.refresh)
    summary = manifest_summary(manifest)
    print(json.dumps(summary, indent=2))
    if summary["responses_archived"] == 0:
        print("\nNothing was archived. If every status is 0, outbound HTTPS to "
              "wits.worldbank.org is blocked from this machine.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
