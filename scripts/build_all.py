#!/usr/bin/env python3
from pathlib import Path
import sys
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))

from beod.config import load_config
from beod.download import download_file, BACI_URL
from beod.build_core import build_metadata, build_annual_aggregates, build_latest_snapshot
from beod.deflation import load_price_index, index_map
from beod.export_formats import export_public, build_duckdb
from beod.training import make_transition_panel, make_selection_panel
from beod.models import (
    FEATURES, temporal_validate_and_refit, score_model, save_model, save_reports,
    feature_ablation,
)
from beod.selection import estimate_selection, report_dict


def main():
    cfg=load_config(ROOT/'config'/'build.yml')
    p=cfg['project']
    thr=cfg['thresholds']
    val=cfg.get('validation') or {}
    defl=cfg.get('deflation') or {}
    embargo=int(val.get('embargo_years',3))
    horizon=int(val.get('outcome_horizon_years',3))
    persistence_min=int(val.get('persistence_min_years',2))

    raw=ROOT/'data'/'raw'/f"BACI_HS12_V{p['baci_version']}.zip"
    download_file(BACI_URL,raw)
    agg=ROOT/'data'/'derived'/'annual'
    metadata=ROOT/'data'/'derived'/'metadata'
    build_metadata(raw,ROOT/'data'/'tmp',metadata)
    build_annual_aggregates(raw,ROOT/'data'/'tmp',agg,p['years'],p['bangladesh_baci_code'],p['baci_version'])

    # Price index first: the thresholds, the growth feature and the snapshot all depend on
    # it, and every real figure downstream is expressed relative to the base year it sets.
    price=None
    if defl.get('enabled',True):
        price=load_price_index(
            agg,p['years'],int(defl.get('base_year',min(p['years']))),
            external_dir=ROOT/'data'/'external',
            trim=(float(defl.get('trim_low',0.25)),float(defl.get('trim_high',4.0))),
            min_qty_coverage=float(defl.get('min_quantity_coverage',0.60)),
            min_products=int(defl.get('min_products',100)),
        )
        derived=ROOT/'data'/'derived'; derived.mkdir(parents=True,exist_ok=True)
        price.to_parquet(derived/'price_index.parquet',index=False,compression='zstd')
        print('price index:\n',price[['year','price_index','link_status','matched_products']].to_string(index=False))
    pidx=index_map(price) if price is not None else None

    snap=build_latest_snapshot(
        agg,ROOT/'data'/'private'/'product_market_latest.parquet',
        latest_year=max(p['years']),base_year=max(p['years'])-5,
        min_market_usd=thr['min_destination_product_market_usd'],
        growth_base_min_usd=thr.get('growth_base_min_usd',1_000_000),
        metadata_dir=metadata,price_index=pidx,entry_usd=thr['entry_usd'],
    )

    entry_panel=make_transition_panel(
        agg,p['years'],thr['entry_usd'],price_index=pidx,
        min_market_usd=thr['min_destination_product_market_usd'],horizon=horizon,
    )
    selection_panel=make_selection_panel(
        agg,p['years'],thr['entry_usd'],price_index=pidx,
        min_market_usd=thr['min_destination_product_market_usd'],horizon=horizon,
        persistence_min_years=persistence_min,
    )
    survival_panel=(selection_panel.loc[selection_panel['entered_at_y'].eq(1)].copy()
                    if not selection_panel.empty else selection_panel)
    if not survival_panel.empty:
        survival_panel['active_after_3y']=survival_panel['persisted'].astype(int)

    model_dir=ROOT/'models'
    reports={}
    if len(entry_panel)>=thr['min_model_observations'] and entry_panel['entry_within_3y'].nunique()==2:
        entry_model,latest_rep,rolling,pair_blocked=temporal_validate_and_refit(
            entry_panel,'entry_within_3y',embargo_years=embargo)
        reports['entry_probability_3y']={
            'feature_timing':f'features observed at cohort year y; outcome is entry in y+1..y+{horizon}',
            'validation_design':(
                f'rolling out-of-time with a {embargo}-year embargo so training labels cannot '
                'resolve inside the test period; the pair-blocked holdout splits on '
                'hs6 x destination so no relationship appears on both sides'),
            'thresholds':('entry and market-size cut-offs are expressed in base-year prices and '
                          'converted to each cohort year using the BACI unit-value index'
                          if pidx else 'nominal thresholds; deflation disabled'),
            'latest_holdout':latest_rep,
            'rolling_holdouts':rolling,
            'pair_blocked_holdout':pair_blocked,
            'feature_ablation':feature_ablation(entry_panel,'entry_within_3y',embargo_years=embargo),
        }
        save_model(entry_model,model_dir/'entry_probability_3y.pkl')
        snap['entry_probability_3y']=score_model(entry_model,snap)
        snap.loc[snap['bd_exports_to_destination_usd']>=snap['entry_threshold_usd'],'entry_probability_3y']=pd.NA
    else:
        snap['entry_probability_3y']=pd.NA

    if len(survival_panel)>=max(100,thr['min_model_observations']//5) and survival_panel['active_after_3y'].nunique()==2:
        surv_model,latest_rep,rolling,pair_blocked=temporal_validate_and_refit(
            survival_panel,'active_after_3y',embargo_years=embargo)
        # The selection diagnostic runs on the unselected frame: every market eligible to
        # enter at y, not only those that did.
        exclusion=val.get('selection_exclusion') or []
        selection_report=estimate_selection(
            selection_panel,
            select_features=list(FEATURES),
            outcome_features=[f for f in FEATURES if f not in exclusion],
            max_ml_rows=int(val.get('selection_max_rows',200_000)),
        )
        reports['persistence_probability_3y']={
            'feature_timing':('features observed at y-1, before the new entry at y; outcome is '
                              f'at least {persistence_min} of the {horizon} years y+1..y+{horizon} '
                              'at or above the entry threshold'),
            'validation_design':f'rolling out-of-time with a {embargo}-year embargo; pair-blocked holdout on hs6 x destination',
            'latest_holdout':latest_rep,
            'rolling_holdouts':rolling,
            'pair_blocked_holdout':pair_blocked,
            'feature_ablation':feature_ablation(survival_panel,'active_after_3y',embargo_years=embargo),
            'selection':report_dict(selection_report),
        }
        print('selection diagnostic:',selection_report.interpretation)
        save_model(surv_model,model_dir/'persistence_probability_3y.pkl')
        snap['persistence_probability_3y']=score_model(surv_model,snap)
        # Estimated on fresh-entry cohorts only, so it carries no meaning for a relationship
        # Bangladesh already sustains above the threshold.
        snap.loc[snap['bd_exports_to_destination_usd']>=snap['entry_threshold_usd'],'persistence_probability_3y']=pd.NA
    else:
        snap['persistence_probability_3y']=pd.NA

    snap['durable_entry_score']=snap['entry_probability_3y'].astype('Float64')*snap['persistence_probability_3y'].astype('Float64')
    snap['model_specification']=(
        'v0.1.5: market structure + absolute and entity-ranked Bangladesh product/destination '
        'experience; thresholds and growth are expressed in base-year prices using a chained '
        'Fisher unit-value index built from BACI; persistence predictors are pre-entry and the '
        'outcome is k-of-n years in the same window entry uses; validation is embargoed, '
        'pair-blocked and ablated; selection between entry and persistence is estimated rather '
        'than assumed away')
    snap.to_parquet(ROOT/'data'/'private'/'product_market_latest.parquet',index=False,compression='zstd')
    if reports:
        save_reports(reports,model_dir/'validation_report.json')
    entry_panel.to_parquet(ROOT/'data'/'private'/'entry_training_panel.parquet',index=False,compression='zstd')
    selection_panel.to_parquet(ROOT/'data'/'private'/'selection_panel.parquet',index=False,compression='zstd')
    survival_panel.to_parquet(ROOT/'data'/'private'/'survival_training_panel.parquet',index=False,compression='zstd')

    export_public(snap,ROOT/'data'/'public',cfg['public_release']['max_sample_rows'])
    build_duckdb(ROOT/'data'/'public',ROOT/'data'/'public'/'beoed_public.duckdb')
    print(f"Built {len(snap):,} latest-year product-market rows; entry cohorts={len(entry_panel):,}; "
          f"selection frame={len(selection_panel):,}; entrants={len(survival_panel):,}")
    for k,r in reports.items():
        print(k,r['latest_holdout'])
        ab=r.get('feature_ablation') or {}
        if ab.get('status')=='ok':
            print('   ablation full AUC',ab['full_auc'],'| block-only',ab['block_only_auc'])

if __name__=='__main__':
    main()
