import pandas as pd
from beod.screening import add_capability_screen


def _base(**kw):
    x={
        'product_name':'generic manufactured product',
        'rca_bd':0.0,'bd_exports_usd':0.0,'bd_product_exports_usd':0.0,
        'bd_product_imports_usd':0.0,'bd_product_years_ge_100k_5y':0,
        'bd_product_years_ge_1m_5y':0,'density_bd_percentile':0.1,
        'pci_percentile':0.4,'bd_market_share':0.0,'top_supplier_share':0.2,
        'market_growth_status':'stable_base','market_cagr_5y':0.1,
        'destination_market_usd':1e9,
    }
    x.update(kw)
    return x


def test_capability_evidence_and_archetypes_are_not_overclaimed():
    df=pd.DataFrame([
        _base(hs6='870390',rca_bd=0.0003,bd_exports_usd=50_000,bd_product_exports_usd=50_000,
              density_bd_percentile=0.15,pci_percentile=0.89),
        _base(hs6='640399',product_name='footwear with leather uppers',rca_bd=3.3,
              bd_exports_usd=50_000_000,bd_product_exports_usd=50_000_000,
              bd_product_years_ge_100k_5y=5,bd_product_years_ge_1m_5y=5,
              density_bd_percentile=0.96,pci_percentile=0.17,bd_market_share=0.004),
        _base(hs6='854460',product_name='insulated electric conductors',rca_bd=0.00003,
              bd_exports_usd=20_000,bd_product_exports_usd=20_000,density_bd_percentile=0.83,
              pci_percentile=0.65),
        _base(hs6='740311',product_name='refined copper cathodes',rca_bd=0.0,
              density_bd_percentile=0.82,pci_percentile=0.4),
        _base(hs6='850440',product_name='electrical static converters',rca_bd=0.04,
              bd_exports_usd=8_000_000,bd_product_exports_usd=8_000_000,
              bd_product_years_ge_100k_5y=1,bd_product_years_ge_1m_5y=1,
              density_bd_percentile=0.7,pci_percentile=0.8),
        _base(hs6='930000',product_name='regulated product',rca_bd=2.0,
              bd_exports_usd=5_000_000,bd_product_exports_usd=5_000_000,
              bd_product_years_ge_100k_5y=5,bd_product_years_ge_1m_5y=5),
    ])
    out=add_capability_screen(df)
    car=out.loc[out.hs6.eq('870390')].iloc[0]
    shoe=out.loc[out.hs6.eq('640399')].iloc[0]
    cable=out.loc[out.hs6.eq('854460')].iloc[0]
    copper=out.loc[out.hs6.eq('740311')].iloc[0]
    converter=out.loc[out.hs6.eq('850440')].iloc[0]
    excluded=out.loc[out.hs6.eq('930000')].iloc[0]

    assert car.capability_status == 'distant_or_unobserved'
    assert car.screening_class == 'exploratory'
    assert shoe.capability_evidence_status == 'persistent_large'
    assert shoe.screening_class == 'established_product_market_gap'
    assert cable.screening_class == 'adjacent_downstream_manufacturing_requires_validation'
    assert bool(cable.complexity_upgrade_flag)
    assert copper.feasibility_archetype == 'process_capital_intensive'
    assert copper.screening_class == 'adjacent_process_industry_requires_validation'
    assert converter.capability_evidence_status == 'recent_large'
    assert converter.screening_class == 'recent_export_signal_requires_validation'
    assert excluded.screening_class == 'excluded_regulated_product'


def test_import_dominance_no_longer_needs_a_million_dollars_of_exports():
    """Cars: imports hundreds of times exports, exports well under USD 1 million."""
    df=pd.DataFrame([
        _base(hs6='870390',bd_exports_usd=292_275,bd_product_exports_usd=292_275,
              bd_product_imports_usd=229_610_808),
        # No exports at all: nothing to be dominated, so no flag.
        _base(hs6='870391',bd_product_imports_usd=229_610_808),
        # Imports below USD 5 million.
        _base(hs6='870392',bd_exports_usd=10_000,bd_product_exports_usd=10_000,
              bd_product_imports_usd=4_999_999),
        # Imports large but less than five times exports.
        _base(hs6='870393',bd_exports_usd=2_000_000,bd_product_exports_usd=2_000_000,
              bd_product_imports_usd=9_999_999),
        # The case the old rule already caught.
        _base(hs6='870394',bd_exports_usd=2_000_000,bd_product_exports_usd=2_000_000,
              bd_product_imports_usd=10_000_000),
    ])
    out=add_capability_screen(df).set_index('hs6')
    assert out['import_dominance_flag'].tolist() == [True, False, False, False, True]
    # The flag does not move a row into or out of a screening class on its own here.
    assert out.loc['870390','screening_class'] == 'exploratory'


def _public_frame():
    from beod.screening import SCREENING_CLASSES
    rows=[]
    for c,cls in enumerate(SCREENING_CLASSES):
        for i in range(30):
            rows.append({'hs6':f'{c:02d}{i:04d}','destination_code':c*100+i,'screening_class':cls,
                         'market_attractiveness':float((i*37+c*11)%100),
                         'complexity_upgrade_flag':False,'density_bd_percentile':0.5,
                         'trade_familiarity_index':float(i)})
    return pd.DataFrame(rows)


def test_public_sample_ranks_within_class_and_leaves_three_classes_out():
    from beod.export_formats import balanced_class_sample
    from beod.screening import UNRANKED_CLASSES, SCREENING_CLASSES
    assert set(UNRANKED_CLASSES) == {
        'exploratory','excluded_regulated_product',
        'latent_endowment_recycling_or_other_requires_validation'}
    pub=_public_frame()
    sample=balanced_class_sample(pub,sample_rows=80)
    ranked=[c for c in SCREENING_CLASSES if c not in UNRANKED_CLASSES]
    assert set(sample['screening_class']) == set(ranked)
    assert len(sample) == 80 and not sample.duplicated(['hs6','destination_code']).any()
    for cls,g in sample.groupby('screening_class'):
        # Each class is one contiguous block, in descending order of attractiveness,
        # and holds the top rows of its class.
        assert g.index.max()-g.index.min() == len(g)-1
        assert g['market_attractiveness'].is_monotonic_decreasing
        best=pub.loc[pub.screening_class.eq(cls),'market_attractiveness'].nlargest(len(g))
        assert sorted(g['market_attractiveness']) == sorted(best)
    # Asking for more rows than the ranked classes hold never pulls in an unranked class.
    everything=balanced_class_sample(pub,sample_rows=10_000)
    assert len(everything) == 30*len(ranked)
    assert not everything['screening_class'].isin(UNRANKED_CLASSES).any()


def test_no_global_ranked_sample_is_written(tmp_path):
    from beod.export_formats import export_public, export_public_v02
    pub=_public_frame()
    pub['year']=2024
    stale=tmp_path/'beoed_public_sample.csv'
    stale.write_text('left over from an earlier build',encoding='utf-8')
    export_public(pub,tmp_path,sample_rows=10)
    assert not stale.exists()
    export_public_v02(pub,tmp_path,sample_rows=40)
    assert not stale.exists()
    sample=pd.read_csv(tmp_path/'beoed_public_screening_v02_sample.csv')
    assert len(sample) == 40
    assert not sample['screening_class'].isin(
        ['exploratory','excluded_regulated_product',
         'latent_endowment_recycling_or_other_requires_validation']).any()
    written={f.name for f in tmp_path.glob('*_sample.csv')}
    assert 'beoed_public_sample.csv' not in written
    assert not any('exploratory' in n or 'latent' in n or 'excluded' in n for n in written)
