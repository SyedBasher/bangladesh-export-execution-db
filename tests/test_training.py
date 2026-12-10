from pathlib import Path
import pandas as pd
import pytest
from beod.training import make_survival_panel, make_selection_panel, make_transition_panel


def _write_year(root: Path, year: int, market=None, flow=None, product=None, destination=None):
    ydir = root / f'year={year}'
    ydir.mkdir(parents=True, exist_ok=True)
    if market is not None:
        pd.DataFrame(market).to_parquet(ydir / 'market_structure.parquet', index=False)
    if flow is not None:
        pd.DataFrame(flow).to_parquet(ydir / 'bd_flows.parquet', index=False)
    if product is not None:
        pd.DataFrame(product).to_parquet(ydir / 'bd_product.parquet', index=False)
    if destination is not None:
        pd.DataFrame(destination).to_parquet(ydir / 'bd_destination.parquet', index=False)


def _flow(year, hs, dest, value):
    return [{'year': year, 'hs6': hs, 'destination_code': dest,
             'bd_exports_to_destination_usd': value, 'bd_export_qty': 1}]


def _fixture(tmp_path: Path, future_values, prev_export=50_000, entry_value=200_000):
    """Cohort entering at 2018, with the y+1..y+3 path supplied by the caller."""
    hs, dest = '123456', 276
    _write_year(tmp_path, 2012,
        market=[{'year': 2012, 'hs6': hs, 'destination_code': dest,
                 'destination_market_usd': 5_000_000, 'supplier_hhi': 0.4,
                 'top_supplier_code': 1, 'top_supplier_share': 0.5}],
        flow=_flow(2012, hs, dest, 0))
    _write_year(tmp_path, 2017,
        market=[{'year': 2017, 'hs6': hs, 'destination_code': dest,
                 'destination_market_usd': 10_000_000, 'supplier_hhi': 0.2,
                 'top_supplier_code': 1, 'top_supplier_share': 0.3}],
        flow=_flow(2017, hs, dest, prev_export),
        product=[{'year': 2017, 'hs6': hs, 'bd_product_exports_usd': 500_000,
                  'bd_product_destinations': 2}],
        destination=[{'year': 2017, 'destination_code': dest,
                      'bd_destination_exports_usd': 1_000_000}])
    _write_year(tmp_path, 2018, flow=_flow(2018, hs, dest, entry_value))
    for offset, value in zip((1, 2, 3), future_values):
        _write_year(tmp_path, 2018 + offset, flow=_flow(2018 + offset, hs, dest, value))
    return [2012, 2017, 2018, 2019, 2020, 2021]


def test_survival_features_are_pre_entry(tmp_path: Path):
    years = _fixture(tmp_path, future_values=(180_000, 160_000, 150_000))
    panel = make_survival_panel(tmp_path, years, entry_usd=100_000)
    assert len(panel) == 1
    r = panel.iloc[0]
    assert int(r['year']) == 2018
    assert int(r['feature_year']) == 2017
    assert r['destination_market_usd'] == 10_000_000
    assert r['bd_prev'] == 50_000
    assert r['bd_entry'] == 200_000
    assert r['active_after_3y'] == 1


def test_persistence_uses_k_of_n_not_the_endpoint_alone(tmp_path: Path):
    """A relationship that holds for two years and lapses in the third is not a failure.

    Under the pre-v0.1.5 endpoint rule this cohort scored zero, because only y+3 was
    inspected. Counting years in the window makes entry and persistence symmetric.
    """
    years = _fixture(tmp_path, future_values=(180_000, 160_000, 10_000))
    panel = make_selection_panel(tmp_path, years, entry_usd=100_000, persistence_min_years=2)
    r = panel.iloc[0]
    assert r['years_active_in_window'] == 2
    assert r['persisted'] == 1.0
    assert r['active_at_endpoint'] == 0.0

    strict = make_selection_panel(tmp_path, years, entry_usd=100_000, persistence_min_years=3)
    assert strict.iloc[0]['persisted'] == 0.0


def test_selection_panel_keeps_the_markets_that_did_not_enter(tmp_path: Path):
    """The frame the selection model needs contains non-entrants, the survival panel does not."""
    years = _fixture(tmp_path, future_values=(0, 0, 0), entry_value=10_000)
    panel = make_selection_panel(tmp_path, years, entry_usd=100_000)
    assert len(panel) == 1
    assert panel.iloc[0]['entered_at_y'] == 0
    assert pd.isna(panel.iloc[0]['persisted'])
    assert make_survival_panel(tmp_path, years, entry_usd=100_000).empty


def test_thresholds_move_with_the_price_index(tmp_path: Path):
    """An entry that clears a nominal cut-off can fail the same cut-off in real terms."""
    years = _fixture(tmp_path, future_values=(180_000, 160_000, 150_000), entry_value=110_000)
    nominal = make_selection_panel(tmp_path, years, entry_usd=100_000)
    assert nominal.iloc[0]['entered_at_y'] == 1

    # Prices doubled by 2018, so USD 100,000 of 2012 purchasing power is USD 200,000 then
    # and the 110,000 shipment no longer counts as an entry.
    index = {2012: 100.0, 2017: 190.0, 2018: 200.0, 2019: 205.0, 2020: 210.0, 2021: 215.0}
    real = make_selection_panel(tmp_path, years, entry_usd=100_000, price_index=index)
    assert real.iloc[0]['entered_at_y'] == 0
    assert real.iloc[0]['entry_threshold_usd'] == pytest.approx(200_000.0)


def test_transition_panel_labels_entry_over_the_whole_window(tmp_path: Path):
    years = _fixture(tmp_path, future_values=(0, 250_000, 0), prev_export=0, entry_value=0)
    panel = make_transition_panel(tmp_path, years, entry_usd=100_000, min_market_usd=1)
    row = panel[panel['year'].eq(2018)] if 'year' in panel else panel
    assert not panel.empty
    assert panel['entry_within_3y'].max() == 1


def test_panels_come_back_in_a_fixed_key_order(tmp_path: Path):
    """Row order must not depend on DuckDB: model folds and bootstrap draws follow it."""
    years = _fixture(tmp_path, future_values=(180_000, 160_000, 150_000))
    # A second pair in the same cohort, so there is an order to get wrong.
    for y in (2012, 2017):
        f = tmp_path / f"year={y}" / "market_structure.parquet"
        m = pd.read_parquet(f)
        extra = m.copy(); extra["hs6"] = "000001"
        pd.concat([m, extra]).to_parquet(f, index=False)
    for make in (make_selection_panel, make_transition_panel):
        panel = make(tmp_path, years, entry_usd=100_000, min_market_usd=1)
        keys = panel[["year", "hs6", "destination_code"]]
        assert len(panel) >= 2
        assert keys.equals(keys.sort_values(["year", "hs6", "destination_code"]).reset_index(drop=True))
        assert list(panel.index) == list(range(len(panel)))
