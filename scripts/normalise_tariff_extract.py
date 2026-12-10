#!/usr/bin/env python3
"""Turn a downloaded tariff extract into the engine's canonical shape.

    # 1. see what your file contains and get a proposed column map
    python scripts/normalise_tariff_extract.py inspect data/external/tariffs/taric.xlsx

    # 2. normalise it, correcting the map where the proposal was wrong
    python scripts/normalise_tariff_extract.py convert data/external/tariffs/taric.xlsx \
        --year 2022 --destination EUN --destination-code 918 --nomenclature HS2017 \
        --source EU_TARIC --source-url https://ec.europa.eu/taxation_customs/dds2/taric/ \
        --product-code "Goods code" --duty "Duty expression" \
        --origin "Geographical area" --measure-type "Measure type" \
        --valid-from "Start date" --valid-to "End date" \
        --out data/external/tariffs/eu_official.csv \
        --benchmark data/external/tariffs/eu_published_duties.csv

Step 1 exists because guessing a column map is exactly how a plausible table of wrong
numbers gets made. Confirm the proposal against your file before running step 2.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from beod.tariffs import ColumnMap, inspect, normalise, to_benchmark  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("inspect")
    i.add_argument("path")
    i.add_argument("--sheet", default=0)

    c = sub.add_parser("convert")
    c.add_argument("path")
    c.add_argument("--sheet", default=0)
    c.add_argument("--year", type=int, required=True)
    c.add_argument("--destination", required=True, help="ISO3 of the importing market")
    c.add_argument("--destination-code", type=int, required=True)
    c.add_argument("--nomenclature", required=True, help="e.g. HS2017")
    c.add_argument("--source", required=True)
    c.add_argument("--source-url", required=True)
    c.add_argument("--product-code", required=True)
    c.add_argument("--duty", required=True)
    c.add_argument("--origin", required=True)
    c.add_argument("--measure-type", required=True)
    c.add_argument("--valid-from")
    c.add_argument("--valid-to")
    c.add_argument("--scheme")
    c.add_argument("--country-map", help="CSV of origin,iso3 to resolve named countries")
    c.add_argument("--benchmark-beneficiary", default="BGD")
    c.add_argument("--out", required=True)
    c.add_argument("--benchmark")

    args = ap.parse_args()

    if args.cmd == "inspect":
        print(json.dumps(inspect(Path(args.path), sheet=args.sheet), indent=2, default=str))
        return 0

    country_map = None
    if args.country_map:
        import pandas as pd
        cm = pd.read_csv(args.country_map, dtype=str)
        country_map = dict(zip(cm.iloc[:, 0], cm.iloc[:, 1]))

    official, report = normalise(
        Path(args.path),
        ColumnMap(product_code=args.product_code, duty_expression=args.duty,
                  origin=args.origin, measure_type=args.measure_type,
                  valid_from=args.valid_from, valid_to=args.valid_to,
                  scheme_name=args.scheme),
        year=args.year, destination_iso3=args.destination,
        destination_code=args.destination_code, hs_nomenclature=args.nomenclature,
        source=args.source, source_url=args.source_url, sheet=args.sheet,
        country_to_iso3=country_map,
    )
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    official.to_csv(args.out, index=False)
    if args.benchmark:
        bench = to_benchmark(official, args.benchmark_beneficiary)
        bench.to_csv(args.benchmark, index=False)
        report["benchmark_rows"] = int(len(bench))
        if len(bench) == 0:
            report["benchmark_warning"] = (
                f"No usable rows for {args.benchmark_beneficiary}. If the origin column "
                "carries country groups rather than named countries, supply --country-map "
                "or evidence the group's membership; the gate treats an empty comparison "
                "as a failure, not a pass.")
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
