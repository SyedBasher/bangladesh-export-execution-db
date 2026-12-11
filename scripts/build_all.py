#!/usr/bin/env python3
from pathlib import Path
import sys
import numpy as np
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
    feature_ablation, required_embargo_years, holdout_by_group,
)
from beod.selection import estimate_selection, report_dict


def _cohort_limit(panel,rolling,horizon,embargo,years):
    """A plain statement of how few cohorts the source years allow, for the report."""
    cohorts=sorted(int(y) for y in panel['year'].dropna().unique())
    return (
        f"Source years {min(years)}-{max(years)} with a five-year growth lookback and a "
        f"{horizon}-year outcome window yield {len(cohorts)} usable cohorts ({cohorts}). "
        f"With a {embargo}-year embargo this leaves {len(rolling)} out-of-time holdout(s); "
        f"the latest trains on cohort(s) {rolling[-1].train_years} and tests on "
        f"{rolling[-1].test_years}. The holdout figures therefore rest on very few test "
        "years: the bootstrap interval shows sampling error across hs6 x destination "
        "pairs within the test year, not variation across years.")


def _holdout_label(rep):
    """Say in words how many training cohorts the headline out-of-time figure rests on."""
    n=len([y for y in str(rep.train_years).split(',') if y])
    words={1:'one',2:'two',3:'three',4:'four',5:'five'}
    return (f"out-of-time test on {words.get(n,str(n))} training cohort{'s' if n!=1 else ''} "
            f"(train {rep.train_years}; test {rep.test_years})")


def main():
    cfg=load_config(ROOT/'config'/'build.yml')
    p=cfg['project']
    thr=cfg['thresholds']
    val=cfg.get('validation') or {}
    defl=cfg.get('deflation') or {}
    horizon=int(val.get('outcome_horizon_years',3))
    # The embargo is derived from the outcome horizon, never configured: every training
    # label must have resolved by the forecast date, which is the panel's cohort year
    # (the feature year for entry, the entry year for persistence). Expressed in cohort
    # years that is horizon - 1 for both models. See models.required_embargo_years.
    if 'embargo_years' in val:
        raise SystemExit(
            'config/build.yml sets validation.embargo_years, which is no longer a free '
            'parameter: it is derived from outcome_horizon_years. Remove the key.')
    entry_embargo=required_embargo_years(horizon)
    persistence_embargo=required_embargo_years(horizon)
    persistence_min=int(val.get('persistence_min_years',2))
    # Products exporting less than this are not ranked on product scale (see
    # features.add_experience_features). The same floor applies to fitting and scoring.
    active_floor=float(thr.get('active_product_min_usd',100_000))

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
        active_product_min_usd=active_floor,
    )

    entry_panel=make_transition_panel(
        agg,p['years'],thr['entry_usd'],price_index=pidx,
        min_market_usd=thr['min_destination_product_market_usd'],horizon=horizon,
        active_product_min_usd=active_floor,
    )
    selection_panel=make_selection_panel(
        agg,p['years'],thr['entry_usd'],price_index=pidx,
        min_market_usd=thr['min_destination_product_market_usd'],horizon=horizon,
        persistence_min_years=persistence_min,active_product_min_usd=active_floor,
    )
    survival_panel=(selection_panel.loc[selection_panel['entered_at_y'].eq(1)].copy()
                    if not selection_panel.empty else selection_panel)
    if not survival_panel.empty:
        survival_panel['active_after_3y']=survival_panel['persisted'].astype(int)

    model_dir=ROOT/'models'
    reports={}
    if len(entry_panel)>=thr['min_model_observations'] and entry_panel['entry_within_3y'].nunique()==2:
        entry_model,latest_rep,rolling,pair_blocked=temporal_validate_and_refit(
            entry_panel,'entry_within_3y',embargo_years=entry_embargo)
        reports['entry_probability_3y']={
            'cohort_limit':_cohort_limit(entry_panel,rolling,horizon,entry_embargo,p['years']),
            'latest_holdout_label':_holdout_label(latest_rep),
            'feature_timing':f'features observed at cohort year y; outcome is entry in y+1..y+{horizon}',
            'validation_design':(
                f'rolling out-of-time with a {entry_embargo}-year embargo (outcome horizon minus '
                'one), so every training label has resolved by the test cohort\'s feature '
                'year; the holdout AUC carries a bootstrap interval resampled by '
                'hs6 x destination pair; the pair-blocked holdout splits on '
                'hs6 x destination so no relationship appears on both sides'),
            'thresholds':('entry and market-size cut-offs are expressed in base-year prices and '
                          'converted to each cohort year using the BACI unit-value index'
                          if pidx else 'nominal thresholds; deflation disabled'),
            'latest_holdout':latest_rep,
            'rolling_holdouts':rolling,
            'pair_blocked_holdout':pair_blocked,
            'feature_ablation':feature_ablation(entry_panel,'entry_within_3y',embargo_years=entry_embargo),
            # Entry means crossing the threshold, which covers two different events: a
            # relationship already exporting below the threshold that scales up, and one
            # that starts from zero. The split is reported for the latest holdout.
            'holdout_by_prior_exports':holdout_by_group(
                entry_panel,'entry_within_3y',
                pd.Series(np.where(entry_panel['bd_now']>0,'positive_below_threshold','zero_exports'),
                          index=entry_panel.index),
                embargo_years=entry_embargo),
        }
        save_model(entry_model,model_dir/'entry_probability_3y.pkl')
        snap['entry_probability_3y']=score_model(entry_model,snap)
        snap.loc[snap['bd_exports_to_destination_usd']>=snap['entry_threshold_usd'],'entry_probability_3y']=pd.NA
    else:
        snap['entry_probability_3y']=pd.NA

    if len(survival_panel)>=max(100,thr['min_model_observations']//5) and survival_panel['active_after_3y'].nunique()==2:
        surv_model,latest_rep,rolling,pair_blocked=temporal_validate_and_refit(
            survival_panel,'active_after_3y',embargo_years=persistence_embargo,
            min_train_years=1)
        # The selection diagnostic runs on the unselected frame: every market eligible to
        # enter at y, not only those that did.
        exclusion=val.get('selection_exclusion') or []
        selection_report=estimate_selection(
            selection_panel,
            select_features=list(FEATURES),
            outcome_features=[f for f in FEATURES if f not in exclusion],
            max_ml_rows=int(val.get('selection_max_rows',200_000)),
            run_offset_sensitivity=bool(exclusion),
        )
        # The same model without the exclusion restriction, on the full frame, so the
        # report shows how much rho depends on it.
        selection_no_exclusion=(estimate_selection(
            selection_panel, select_features=list(FEATURES), outcome_features=list(FEATURES),
            max_ml_rows=None) if exclusion else None)
        reports['persistence_probability_3y']={
            'feature_timing':('features observed at y-1, before the new entry at y; outcome is '
                              f'at least {persistence_min} of the {horizon} years y+1..y+{horizon} '
                              'at or above the entry threshold'),
            'cohort_limit':_cohort_limit(survival_panel,rolling,horizon,persistence_embargo,p['years']),
            'latest_holdout_label':_holdout_label(latest_rep),
            'validation_design':(
                f'out-of-time with a {persistence_embargo}-year embargo in entry-year cohorts '
                '(outcome horizon minus one: the forecast date is the entry year, since a pair '
                'cannot be known to be a fresh entrant before it enters), allowing a single '
                'training cohort; bootstrap interval resampled by hs6 x destination pair; '
                'pair-blocked holdout on hs6 x destination with its own bootstrap interval; '
                'the final model, rho and the durable-entry score use all cohorts'),
            'final_model_cohorts':sorted(int(y) for y in survival_panel['year'].dropna().unique()),
            'latest_holdout':latest_rep,
            'rolling_holdouts':rolling,
            'pair_blocked_holdout':pair_blocked,
            'feature_ablation':feature_ablation(survival_panel,'active_after_3y',embargo_years=persistence_embargo,
                                              min_train_years=1),
            'selection':report_dict(selection_report),
            'selection_without_exclusion':(report_dict(selection_no_exclusion)
                                           if selection_no_exclusion is not None else None),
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
    # Private column. The score is not selection-corrected in this release: it uses the
    # persistence model fitted on realised entrants alone (owner's decision, 2026-12-11).
    snap['durable_entry_score_basis']='uncorrected_for_selection'
    snap['model_specification']=(
        'v0.3.0: market structure + absolute and entity-ranked Bangladesh product/destination '
        'experience; thresholds and growth are expressed in base-year prices using a chained '
        'Fisher unit-value index built from BACI; persistence predictors are pre-entry and the '
        'outcome is k-of-n years in the same window entry uses; validation is embargoed, '
        'pair-blocked and ablated; the durable-entry score is not corrected for selection '
        'between entry and persistence')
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
