from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from beod.deflation import (
    build_world_price_index, load_price_index, index_map, to_real, nominal_threshold,
)


def _write(root: Path, year: int, rows):
    d = root / f"year={year}"
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(d / "world_product.parquet", index=False)


def _panel(root: Path, years, inflation_per_year, n_products=300, seed=0):
    """World trade where every unit value rises at a known rate and volumes drift."""
    rng = np.random.default_rng(seed)
    base_u = rng.uniform(2, 20, size=n_products)
    base_q = rng.uniform(1_000, 50_000, size=n_products)
    for i, y in enumerate(years):
        u = base_u * (1 + inflation_per_year) ** i
        q = base_q * (1 + rng.normal(0, 0.02, size=n_products))
        value = u * q
        _write(root, y, [{
            "year": y, "hs6": f"{p:06d}", "world_value_usd": float(value[p]),
            "world_quantity": float(q[p]), "world_value_with_qty_usd": float(value[p]),
        } for p in range(n_products)])


def test_index_recovers_a_known_inflation_rate(tmp_path: Path):
    years = list(range(2012, 2019))
    _panel(tmp_path, years, inflation_per_year=0.05)
    idx = build_world_price_index(tmp_path, years, base_year=2012)
    assert idx.loc[idx.year.eq(2012), "price_index"].iloc[0] == pytest.approx(100.0)
    # Six years of 5% compounding.
    expected = 100 * 1.05 ** 6
    assert idx.loc[idx.year.eq(2018), "price_index"].iloc[0] == pytest.approx(expected, rel=1e-3)
    assert (idx["link_status"].isin({"ok", "chain_start"})).all()


def test_flat_prices_give_a_flat_index(tmp_path: Path):
    years = list(range(2012, 2017))
    _panel(tmp_path, years, inflation_per_year=0.0)
    idx = build_world_price_index(tmp_path, years, base_year=2012)
    assert idx["price_index"].max() == pytest.approx(100.0, rel=5e-3)
    assert idx["price_index"].min() == pytest.approx(100.0, rel=5e-3)


def test_products_with_thin_quantity_coverage_are_excluded(tmp_path: Path):
    years = [2012, 2013]
    for i, y in enumerate(years):
        rows = [{
            "year": y, "hs6": f"{p:06d}", "world_value_usd": 1_000_000.0,
            "world_quantity": 1_000.0 * (1.5 ** i if p == 0 else 1.0),
            # Product 0 reports quantity on only a sliver of its trade.
            "world_value_with_qty_usd": 10_000.0 if p == 0 else 1_000_000.0,
        } for p in range(150)]
        _write(tmp_path, y, rows)
    idx = build_world_price_index(tmp_path, years, base_year=2012, min_qty_coverage=0.6)
    # 149 products survive the coverage screen, not 150.
    assert idx.loc[idx.year.eq(2013), "matched_products"].iloc[0] == 149


def test_an_external_deflator_overrides_the_internal_one(tmp_path: Path):
    years = [2012, 2013]
    _panel(tmp_path, years, inflation_per_year=0.10)
    ext = tmp_path / "external"
    ext.mkdir()
    pd.DataFrame({"year": years, "price_index": [100.0, 130.0]}).to_csv(
        ext / "deflator.csv", index=False)
    idx = load_price_index(tmp_path, years, base_year=2012, external_dir=ext)
    assert idx.loc[idx.year.eq(2013), "price_index"].iloc[0] == 130.0
    assert idx["index_source"].iloc[0].startswith("external:")


def test_external_deflator_must_cover_every_build_year(tmp_path: Path):
    years = [2012, 2013]
    _panel(tmp_path, years, inflation_per_year=0.0)
    ext = tmp_path / "external"
    ext.mkdir()
    pd.DataFrame({"year": [2012], "price_index": [100.0]}).to_csv(ext / "deflator.csv", index=False)
    with pytest.raises(ValueError, match="no deflator"):
        load_price_index(tmp_path, years, base_year=2012, external_dir=ext)


def test_real_conversion_and_threshold_indexing():
    assert to_real(200.0, 200.0) == pytest.approx(100.0)
    assert to_real(100.0, 100.0) == pytest.approx(100.0)
    # A constant real threshold requires a rising nominal cut-off.
    assert nominal_threshold(100_000, 150.0) == pytest.approx(150_000.0)
    assert nominal_threshold(100_000, None) == pytest.approx(100_000.0)


def test_index_map_round_trip(tmp_path: Path):
    years = [2012, 2013, 2014]
    _panel(tmp_path, years, inflation_per_year=0.03)
    m = index_map(build_world_price_index(tmp_path, years, base_year=2012))
    assert set(m) == set(years)
    assert m[2012] == pytest.approx(100.0)
    assert m[2014] > m[2013] > m[2012]
