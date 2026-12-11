import pandas as pd
from beod.features import add_transparent_indices, diagnostic_flags, add_experience_features


def test_indices_bounds_and_growth_base_neutralization():
    df = pd.DataFrame({
        "destination_market_usd": [5e6, 20e6, 100e6],
        "market_base_usd_5y": [2e6, 1000, None],
        "market_cagr_5y": [-0.02, 5.0, None],
        "supplier_hhi": [0.8, 0.3, 0.1],
        "product_experience": [0.1, 0.5, 0.9],
        "destination_familiarity": [0.2, 0.6, 0.8],
    })
    out = add_transparent_indices(df)
    assert out["market_attractiveness"].between(0, 100).all()
    assert out["trade_familiarity_index"].between(0, 100).all()
    assert list(out["market_growth_status"]) == ["stable_base", "small_base", "missing_base"]
    # Explosive growth from a USD 1,000 base is deliberately neutral in the index.
    assert out.loc[1,"market_growth_pct"] == 0.5
    assert out.loc[2,"market_growth_pct"] == 0.5


def test_flags():
    r = pd.Series({"market_cagr_5y":-0.1,"market_growth_status":"stable_base","top_supplier_share":0.7,"destination_familiarity":0.1,"product_experience":0.2,"bd_market_share":0.0,"bd_exports_to_destination_usd":0})
    f = diagnostic_flags(r)
    assert "declining_market" in f and "high_supplier_concentration" in f and "no_current_bd_exports" in f


def test_experience_ranks_unique_entities_not_repeated_rows():
    df = pd.DataFrame({
        'hs6':['A','A','A','B'],
        'destination_code':[1,2,3,3],
        'bd_product_exports_usd':[100,100,100,1000],
        'bd_product_destinations':[3,3,3,1],
        'bd_destination_exports_usd':[10,20,100,100],
    })
    out = add_experience_features(df)
    assert out.groupby('hs6')['product_experience'].nunique().max() == 1
    assert out.groupby('destination_code')['destination_familiarity'].nunique().max() == 1
    assert out.loc[out.destination_code.eq(3),'destination_familiarity'].iloc[0] == 1.0


def _products(exports, destinations):
    n = len(exports)
    return pd.DataFrame({
        'hs6': [f'{i:06d}' for i in range(n)],
        'destination_code': 1,
        'bd_product_exports_usd': exports,
        'bd_product_destinations': destinations,
        'bd_destination_exports_usd': 1e6,
    })


def test_products_below_the_active_floor_get_zero_scale():
    """Option C: a small positive export must not rank high because most products are zero."""
    exports = [0.0] * 6 + [50_000.0, 99_999.0, 100_000.0, 300_000.0, 5e6, 2e9]
    dests = [0] * 6 + [1, 2, 3, 4, 20, 90]
    out = add_experience_features(_products(exports, dests)).set_index('hs6')
    scale = out['product_scale_pct'].tolist()
    assert scale[:8] == [0.0] * 8                       # zero and below-floor exporters
    assert scale[8:] == [0.25, 0.5, 0.75, 1.0]          # ranked among active products only
    breadth = out['product_breadth_pct'].tolist()
    assert breadth[:6] == [0.0] * 6                     # no destinations, no breadth
    assert breadth[6:] == [i / 6 for i in range(1, 7)]  # ranked among products with any
    expected = [0.75 * a + 0.25 * b for a, b in zip(scale, breadth)]
    assert out['product_experience'].tolist() == expected
    # Under the old rule the USD 50,000 product outranked the six zero exporters and so
    # stood above the median; now it carries only its breadth.
    assert out['product_experience'].iloc[6] < 0.05


def test_active_floor_is_configurable_and_the_same_in_training_and_snapshot():
    import inspect
    from beod import training, build_core
    df = _products([50_000.0, 200_000.0, 900_000.0], [1, 2, 3])
    low = add_experience_features(df, active_product_min_usd=10_000)
    assert (low['product_scale_pct'] > 0).all()
    high = add_experience_features(df, active_product_min_usd=500_000)
    assert high['product_scale_pct'].tolist() == [0.0, 0.0, 1.0]
    for fn in (training.make_transition_panel, training.make_selection_panel,
               build_core.build_latest_snapshot):
        assert 'active_product_min_usd' in inspect.signature(fn).parameters
