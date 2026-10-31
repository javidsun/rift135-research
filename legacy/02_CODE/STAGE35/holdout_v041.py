#!/usr/bin/env python3
"""RIFT-135 Stage35 final one-shot 2025-2026 holdout test.

Preregistered before decoding holdout market data. Changes after seeing outcomes
are forbidden; scientific correctness checks are non-optimizing checks.
"""
from __future__ import annotations
import io, os, sys, json, hashlib, zipfile, argparse, time, math
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import yaml
from scipy.stats import norm
from sklearn.linear_model import Ridge

HERE=Path(__file__).resolve().parent
STAGE32=HERE.parent/'code'/'02_CODE'/'STAGE32'
STAGE34=HERE.parent/'code'/'02_CODE'/'STAGE34'
sys.path.insert(0,str(STAGE32));sys.path.insert(0,str(STAGE34))
import stage32_experiment as base
import stage32_risk_experiment as risk
from stage34_exposure_match import equal_total_exposure, orig_weights, hac, bh

HORIZONS=(1,3,5)
UNIVERSE=('AAPL','AMD','AMZN','AVGO','GOOGL','META','MSFT','NFLX','NVDA','QQQ','TSLA')
PATH_DEV='08_DERIVED/STAGE31/DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv'
PATH_PANEL='08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv'
REG_DATES='2025-01-01'


def sha(blob): return hashlib.sha256(blob).hexdigest()


def read_provenance(z, dev_sha):
    panel_bytes=z.read(PATH_PANEL)
    # Read only 2025+ rows from known-derived full panel; without selecting outcomes.
    f=pd.read_csv(io.BytesIO(panel_bytes),usecols=['symbol','session_date','raw_open_rth','raw_close_last_rth_bar',
        'split_only_close_ref_2026_09','split_factor_to_2026_09','observed_rth_minutes',
        'rth_coverage','rth_open_minute_exists','rth_last_minute_exists','quality',
        'split_adjustment_validated','dividend_adjustment'])
    f=f[f.session_date.ge('2025-01-01') & f.session_date.le('2026-09-30')].copy()
    assert len(f)>3000 and set(f.symbol)==set(UNIVERSE)
    assert not f.duplicated(['symbol','session_date']).any()
    return f,{'dev_sha256':dev_sha,'full_panel_sha256':sha(panel_bytes),'holdout_metadata_rows':int(len(f)),
      'holdout_date_min':f.session_date.min(),'holdout_date_max':f.session_date.max()}


def raw_months(z):
    rows=[]; receipts=[]
    for year in (2025,2026):
        path=f'07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{year}.zip'
        archive=z.read(path)
        with zipfile.ZipFile(io.BytesIO(archive)) as inner:
            names=sorted(n for n in inner.namelist() if n.endswith('_1min.csv'))
            assert len(names)==(12 if year==2025 else 9),(year,len(names))
            for fn in names:
                raw=inner.read(fn)
                rec=json.loads(inner.read(fn.replace('.csv','.receipt.json')))
                actual_hash=sha(raw)
                assert actual_hash==rec['sha256'],f'month hash mismatch {fn}'
                df=pd.read_csv(io.BytesIO(raw),usecols=['symbol','timestamp_ny','open','high','low','close','volume'],dtype={
                    'symbol':'category','timestamp_ny':'str','open':'float64','high':'float64','low':'float64',
                    'close':'float64','volume':'float64'})
                assert len(df)==rec['rows'],f'month rows mismatch {fn}'
                receipts.append({'year':year,'source':fn,'sha256':actual_hash,'rows':int(len(df)),'receipt_verified':True})
                df['date']=df.timestamp_ny.str.slice(0,10)
                df['time']=df.timestamp_ny.str.slice(11,16)
                # Official NYSE half-day calendar; 2025 holidays published in 2024.
                EARLY_2025={'2025-07-03','2025-11-28','2025-12-24'}
                cutoff=np.where(df.date.isin(EARLY_2025),'13:00','16:00')
                df=df[(df.date.str[:4]==str(year))&(df.time>='09:30')&(df.time<cutoff)]
                df=df.sort_values(['symbol','date','timestamp_ny'],kind='stable')
                g=df.groupby(['symbol','date'],observed=True,sort=False)
                daily=g.agg(open=('open','first'),close=('close','last'),high=('high','max'),
                            low=('low','min'),volume=('volume','sum'),minutes=('close','size'),
                            first_time=('time','first'),last_time=('time','last')).reset_index()
                daily=daily[(daily.minutes>=180)&(daily.first_time=='09:30')]
                rows.append(daily)
                print(f'RECEIPT year={year} month={fn} rows={len(df):,} clean-days={len(daily)}',flush=True)
    d=pd.concat(rows,ignore_index=True)
    assert not d.duplicated(['symbol','date']).any()
    assert set(d.symbol.astype(str))==set(UNIVERSE)
    return d,pd.DataFrame(receipts)


def make_holdout_panel(d, reference):
    d=d.copy();d['symbol']=d.symbol.astype(str)
    m=d.merge(reference,how='inner',left_on=['symbol','date'],right_on=['symbol','session_date'],validate='one_to_one')
    # Master reference is a provenance and quality gate, not a substitute for OHLC bars.
    assert len(m)>=.98*len(d),f'too many missing provenance rows {len(m)} / {len(d)}'
    discrepancy_counts={}; max_discrepancies={}; anomaly=[]
    for col,ground in [('open','raw_open_rth'),('close','raw_close_last_rth_bar')]:
        err=np.abs(m[col]-m[ground]);maxerr=float(err.max());mismatched=(err>=1e-6)
        discrepancy_counts[col]=int(mismatched.sum());max_discrepancies[col]=maxerr
        if mismatched.any():
            sub=m.loc[mismatched,['symbol','date',col,ground]].copy();sub['field']=col;sub['abs_delta']=err.loc[mismatched].values
            anomaly.append(sub.rename(columns={col:'original_minute_price',ground:'legacy_daily_price'}))
    if anomaly:
        pd.concat(anomaly,ignore_index=True).to_csv(HERE/'RAW_VS_DERIVED_DISCREPANCIES.csv',index=False)
    print('SOURCE_DIVERGENCE_AFTER_EARLY_CLOSE_FIX:',discrepancy_counts,max_discrepancies,flush=True)
    assert sum(discrepancy_counts.values())==0, 'Source divergence unresolved even after official early-close correction'
    m=m[(m.quality=='OK') & (m.rth_coverage>=.98) & m.rth_open_minute_exists & m.rth_last_minute_exists & (m.observed_rth_minutes>=180)].copy()
    assert (m.split_factor_to_2026_09>0).all()
    for col in ['open','close','high','low']:
        m['adj_'+col]=m[col].astype(float)/m.split_factor_to_2026_09.astype(float)
    referr=np.abs(m.adj_close-m.split_only_close_ref_2026_09)
    # The original minute bars (not previously derived daily reference) are source-of-truth; see POST_ACCESS_QA_AMENDMENT.md
    assert float(referr.max())<1e-4,'close/split factor disagreement after early-close fix'
    gparts=[]
    for sym,g in m.groupby('symbol'):
        g=g.sort_values('date').copy()
        # Identical feature definitions to Stage32 (not the misleading daily range_pct field).
        g['r1']=g.adj_close.pct_change(fill_method=None)
        g['vol20']=g.r1.rolling(20,min_periods=20).std()
        g['range5']=((g.adj_high-g.adj_low)/g.adj_close).rolling(5,min_periods=5).mean()
        g['next_open']=g.adj_open.shift(-1)
        for h in HORIZONS:
            g[f'exit_date_{h}']=pd.to_datetime(g.date.shift(-h))
            g[f'gross_{h}']=g.adj_close.shift(-h)/g.next_open-1
        gparts.append(g)
    panel=pd.concat(gparts,ignore_index=True)
    panel['date']=pd.to_datetime(panel.date)
    return panel,{'source_daily_rebuilt':len(d),'quality_gate_days':len(m),
       'raw_reference_discrepancy_counts':discrepancy_counts,
       'raw_reference_discrepancy_max':max_discrepancies,
       'adjusted_close_max_abs_error':float(referr.max()),
       'test_ref_split_status_counts':m.split_adjustment_validated.value_counts(dropna=False).to_dict(),
       'test_dividend_status_counts':m.dividend_adjustment.value_counts(dropna=False).to_dict()}


def annual_train_panel(dev):
    panel=base.make_panel(dev)
    assert len(panel)==13838
    assert panel.date.max()==pd.Timestamp('2024-12-31')
    return panel


def prepare_model(train,test,h,syms):
    k=risk.select_inputs(train,h)
    k=k[(k.date.dt.year<=2024)&(k[f'exit_date_{h}'].dt.year<=2024)]
    v=risk.select_inputs(test,h)
    assert not k.empty and not v.empty
    assert k.date.max()<=pd.Timestamp('2024-12-31')
    assert v.date.min()>=pd.Timestamp('2025-01-01')
    # The entire scaler and regression model are calibrated strictly on dev data.
    cols=['vol20','range5'];means=k[cols].mean().to_numpy();std=k[cols].std(ddof=0).replace(0,1).to_numpy()
    def mat(x):
        return np.concatenate([np.clip((x[cols].to_numpy()-means)/std,-5,5),
            np.column_stack([(x.symbol==s).astype(float).to_numpy() for s in syms])],axis=1)
    model=Ridge(alpha=10.0,fit_intercept=True,solver='lsqr',tol=1e-8)
    model.fit(mat(k),k.abs_target.to_numpy())
    ridge=np.maximum(0,model.predict(mat(v)))
    ratio=k.groupby('symbol').abs_target.sum()/k.groupby('symbol').vol20.sum()
    assert v.symbol.isin(ratio.index).all()
    calvol=np.maximum(0,v.vol20.to_numpy()*v.symbol.map(ratio).to_numpy())
    out=v[['date','symbol','abs_target',f'gross_{h}','vol20','range5']].copy()
    out['horizon']=h;out['year']=out.date.dt.year
    out=out.rename(columns={'abs_target':'realized_abs',f'gross_{h}':'signed_gross_proxy'})
    out['ridge']=ridge;out['cal_vol20']=calvol
    out['training_n']=len(k)
    return out,{'horizon':h,'train_rows':len(k),'test_rows':len(out),'training_end':k.date.max().strftime('%Y-%m-%d'),
       'test_begin':out.date.min().strftime('%Y-%m-%d'),'test_end':out.date.max().strftime('%Y-%m-%d')}


def primary_eval(preds):
    groups=[];weights=[]
    for (date,h),g in preds.groupby(['date','horizon'],sort=True):
        r=orig_weights(g.ridge.to_numpy(),int(h));v=orig_weights(g.cal_vol20.to_numpy(),int(h))
        r=equal_total_exposure(r,v)
        q=g.copy()
        q['w_ridge']=r;q['w_calvol']=v
        q['exposure_gap']=abs(r.sum()-v.sum())
        goal=.015*np.sqrt(h)
        for tag,w in [('ridge',r),('baseline',v)]:
            q[f'{tag}_risk_loss']=(w*q.realized_abs.to_numpy()-goal)**2
            q[f'{tag}_risk_miss']=abs(w*q.realized_abs.to_numpy()-goal)
            q[f'{tag}_tail2x']=(w*q.realized_abs.to_numpy()>2*goal).astype(float)
            q[f'{tag}_gross_pnl']=w*q.signed_gross_proxy.to_numpy()
        q['paired_delta']=q.ridge_risk_loss-q.baseline_risk_loss
        weights.append(q)
    led=pd.concat(weights,ignore_index=True)
    assert led.exposure_gap.max()<1e-9
    results=[];annual=[];turn=[]
    for h,g in led.groupby('horizon'):
        days=g.groupby('date').paired_delta.mean().sort_index()
        s=hac(days.to_numpy(),10)
        mse0=g.baseline_risk_loss.mean();mse1=g.ridge_risk_loss.mean()
        yr={}
        for y,gg in g.groupby('year'):
            x=1-gg.ridge_risk_loss.mean()/gg.baseline_risk_loss.mean()
            yr[int(y)]=float(x)
            annual.append({'horizon':h,'year':int(y),'rows':len(gg),'days':gg.date.nunique(),
                'ridge_mse':gg.ridge_risk_loss.mean(),'baseline_mse':gg.baseline_risk_loss.mean(),
                'relative_improvement':x,'tail_ridge':gg.ridge_tail2x.mean(), 'tail_baseline':gg.baseline_tail2x.mean()})
        results.append({'horizon':h,'test_rows':len(g),'trade_decision_days':g.date.nunique(),
            'matched_risk_mse':mse1,'baseline_risk_mse':mse0,'risk_improvement_pct':100*(1-mse1/mse0),
            'p_two_sided':s['p_two_sided'],'mean_daily_delta':s['mean_daily_loss_delta'],
            'ci95_low':s['CI95_low'],'ci95_high':s['CI95_high'],
            'max_daily_notional_gap':g.exposure_gap.max(),
            'ridge_mae':g.ridge_risk_miss.mean(),'baseline_mae':g.baseline_risk_miss.mean(),
            'ridge_tail2x':g.ridge_tail2x.mean(),'baseline_tail2x':g.baseline_tail2x.mean(),
            'ridge_mean_weight':g.w_ridge.mean(),'baseline_mean_weight':g.w_calvol.mean(),
            **{f'improve_year_{y}_pct':yr.get(y,float('nan'))*100 for y in [2025,2026]}})
        x=g.sort_values(['symbol','date'])
        a=x.groupby('symbol').w_ridge.diff().abs();b=x.groupby('symbol').w_calvol.diff().abs()
        turn.append({'horizon':h,'turnover_proxy_ridge':a.mean(),'turnover_proxy_vol20':b.mean(),
            'turnover_ratio':a.mean()/b.mean(),
            'fraction_ridge_upper_cap':np.isclose(x.w_ridge,1.5).mean(),
            'fraction_vol20_upper_cap':np.isclose(x.w_calvol,1.5).mean()})
    score=pd.DataFrame(results).sort_values('horizon').reset_index(drop=True)
    mask=score.horizon.isin((1,3))
    score['q_bh2_primary']=np.nan
    score.loc[mask,'q_bh2_primary']=bh(score.loc[mask,'p_two_sided'].to_numpy())
    score['preregistered_holdout_pass']=mask & (score.risk_improvement_pct>0) & (score.q_bh2_primary<.05) & (score.improve_year_2025_pct>0) & (score.improve_year_2026_pct>0) & (score.max_daily_notional_gap<1e-9)
    return led,score,pd.DataFrame(annual),pd.DataFrame(turn)


def forecast_eval(led):
    score=[]
    for h,g in led.groupby('horizon'):
        mse_r=((g.ridge-g.realized_abs)**2).mean();mse_v=((g.cal_vol20-g.realized_abs)**2).mean()
        mae_r=(g.ridge-g.realized_abs).abs().mean();mae_v=(g.cal_vol20-g.realized_abs).abs().mean()
        score.append({'horizon':h,'forecast_ridge_mse':mse_r,'forecast_calvol_mse':mse_v,
          'mse_improvement_pct':100*(1-mse_r/mse_v),'forecast_ridge_mae':mae_r,'forecast_calvol_mae':mae_v})
    return pd.DataFrame(score)


def cost_proxy(led):
    # Secondary: not a tradable portfolio accounting. This is per-signal gross, not an equity curve.
    rows=[]
    for h,g in led.groupby('horizon'):
        day=g.assign(gross_diff=g.ridge_gross_pnl-g.baseline_gross_pnl).groupby('date').gross_diff.mean()
        stat=hac(day.to_numpy(),10)
        for bps in (0,5,10,25):
            rows.append({'horizon':h,'cost_each_side_bps':bps,
              'gross_return_ridge_per_signal':g.ridge_gross_pnl.mean(),
              'gross_return_baseline_per_signal':g.baseline_gross_pnl.mean(),
              'gross_diff_ridge_vs_base':g.ridge_gross_pnl.mean()-g.baseline_gross_pnl.mean(),
              'p_gross_diff_HAC10':stat['p_two_sided'],
              'illustrative_net_ridge_per_signal':g.ridge_gross_pnl.mean()-2*bps/10000*g.w_ridge.mean(),
              'illustrative_net_vol20_per_signal':g.baseline_gross_pnl.mean()-2*bps/10000*g.w_calvol.mean(),
              'true_fill_or_dividend_adjusted_profit_claim':False})
    return pd.DataFrame(rows)


def run(master,prereg_path,out):
    out.mkdir(exist_ok=True,parents=True)
    current_prereg=prereg_path.read_bytes();prereg=yaml.safe_load(current_prereg)
    assert prereg['status']=='FROZEN_AMENDED_BEFORE_HOLDOUT_DECODE'
    pr_sha=sha(current_prereg)
    # Tamper check against frozen review hash, not user-tunable afterwards.
    assert pr_sha=='61e3ccd2b2d7e09b340c21c986dd47f2639082f6496521de28ea652016670a9c'
    print('Frozen prereg:',pr_sha,flush=True)
    with zipfile.ZipFile(master) as z:
        devblob=z.read(PATH_DEV);dev=pd.read_csv(io.BytesIO(devblob))
        assert len(dev)==13838 and dev.date.max()=='2024-12-31'
        train=annual_train_panel(dev)
        audit,source=read_provenance(z,sha(devblob))
        # AFTER code & primary protocol freeze only: retrieve old untouched raw market archives.
        raw,receipts=raw_months(z)
    test,quality=make_holdout_panel(raw,audit)
    syms=sorted(dev.symbol.unique());assert syms==sorted(UNIVERSE)
    train_receipts=[];predictions=[]
    for h in HORIZONS:
        p,rr=prepare_model(train,test,h,syms)
        predictions.append(p);train_receipts.append(rr)
    preds=pd.concat(predictions,ignore_index=True).sort_values(['date','horizon','symbol'])
    assert not preds.duplicated(['date','symbol','horizon']).any()
    assert preds.date.min()>=pd.Timestamp('2025-01-01') and preds.date.max()<=pd.Timestamp('2026-09-30')
    assert preds[['ridge','cal_vol20','realized_abs','signed_gross_proxy']].notna().all().all()
    assert np.isfinite(preds[['ridge','cal_vol20','realized_abs','signed_gross_proxy']].to_numpy()).all()
    led,score,years,turn=primary_eval(preds)
    forecast=forecast_eval(led)
    costs=cost_proxy(led)
    receipts.to_csv(out/'RAW_2025_2026_VERIFIED_RECEIPTS.csv',index=False)
    preds.to_csv(out/'FROZEN_HOLDOUT_RISK_PREDICTIONS.csv',index=False)
    led.to_csv(out/'FROZEN_HOLDOUT_EQUAL_NOTIONAL_LEDGER.csv',index=False)
    score.to_csv(out/'PRIMARY_HOLDOUT_SCORECARD.csv',index=False)
    years.to_csv(out/'ANNUAL_HOLDOUT_SCORECARD.csv',index=False)
    turn.to_csv(out/'TURNOVER_SECONDARY.csv',index=False)
    forecast.to_csv(out/'RISK_FORECAST_SECONDARY.csv',index=False)
    costs.to_csv(out/'COST_STRESS_SECONDARY.csv',index=False)
    receipt={'schema_version':1,'experiment_id':prereg['experiment_id'], 'prereg_sha256':pr_sha,
        'parent_master':master.name,'parent_sha256':hashlib.file_digest(master.open('rb'),'sha256').hexdigest(),
        'source':source,'input_quality':quality,'monthly_original_raw_files_verified':len(receipts),
        'monthly_original_raw_rows_verified':int(receipts.rows.sum()),
        'train_and_test':train_receipts,'prediction_rows':len(preds),'prediction_days':preds.date.nunique(),
        'holdout_consumed_once':True,'postholdout_retraining':False,
        'primary_horizon_tests':2,'primary_pass_count':int(score.preregistered_holdout_pass.sum()),
        'holdout_is_now_consumed_do_not_retune':True,
        'macro_model_rows':0,'historical_verified_bidask_rows':0,'dividend_adjusted_total_return':False,
        'trading_live_approval':False,'status':'FINAL_HOLDOUT_COMPLETED_RISK_RESEARCH_NO_PROVEN_NET_ALPHA',
        'utc_completed':datetime.now(timezone.utc).isoformat()}
    (out/'HOLDOUT_EXECUTION_RECEIPT.json').write_text(json.dumps(receipt,indent=2,default=str,ensure_ascii=False)+'\n')
    print('PRIMARY:\n',score.to_string(index=False),flush=True)
    print('FORECAST SECONDARY:\n',forecast.to_string(index=False),flush=True)
    print('RECEIPT:',out/'HOLDOUT_EXECUTION_RECEIPT.json',flush=True)
    return receipt


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--master',required=True,type=Path)
    ap.add_argument('--prereg',required=True,type=Path);ap.add_argument('--out',required=True,type=Path)
    a=ap.parse_args()
    run(a.master,a.prereg,a.out)

if __name__=='__main__':main()
