from pathlib import Path
from unittest.mock import patch
import pandas as pd
from beod.product_space import compute_latest_complexity


SYNTHETIC = pd.DataFrame({
  'country_code':[50,50,50,1,1,1,2,2,2,3,3,3],
  'hs6':['000001','000002','000003']*4,
  'export_value_usd':[100,50,5,20,300,10,200,40,100,10,20,400]
})


def test_product_space_synthetic():
    # The reporter-size filter is disabled here so the fixture's toy magnitudes survive.
    with patch('pandas.read_parquet', return_value=SYNTHETIC):
        c,p=compute_latest_complexity(Path('dummy.parquet'),bd_code=50,min_country_exports_usd=0)
    assert len(c)==4
    assert len(p)==3
    assert p['density_bd'].between(0,1).all()
    assert c['in_estimation_set'].all()


def test_micro_reporters_are_excluded_from_estimation_but_products_are_kept():
    frame = pd.DataFrame({
        'country_code':[50,50,1,1,2,2,9],
        'hs6':['000001','000002','000001','000002','000001','000002','000003'],
        'export_value_usd':[5e9,4e9,6e9,3e9,2e9,7e9,25.0],
    })
    with patch('pandas.read_parquet', return_value=frame):
        c,p=compute_latest_complexity(Path('dummy.parquet'),bd_code=50,min_country_exports_usd=1e9)
    # Country 9 exports USD 25 in total and must not reach the complexity matrix.
    assert 9 not in set(c['country_code'])
    # Its product still has to appear, or the screening file loses PCI coverage.
    assert set(p['hs6']) == {'000001','000002','000003'}


def test_bangladesh_is_never_filtered_out_of_its_own_index():
    frame = pd.DataFrame({
        'country_code':[50,50,1,1],
        'hs6':['000001','000002','000001','000002'],
        'export_value_usd':[10.0,5.0,6e9,3e9],
    })
    with patch('pandas.read_parquet', return_value=frame):
        c,p=compute_latest_complexity(Path('dummy.parquet'),bd_code=50,min_country_exports_usd=1e9)
    assert 50 in set(c['country_code'])
    assert 'rca_bd' in p.columns
