"""RIFT-135 Stage34: frozen, DEV-only daily-notional matched risk and proxy-PnL audit.

All incoming market/forecast inputs are immutable members of independent Master v0.39.
No 2025+ input ZIP members decoded. No trading/paper execution or true quotes implied.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import io, zipfile, hashlib, json, math
import numpy as np
import pandas as pd
from scipy.stats import norm
import yaml

FORECAST='08_DERIVED/STAGE32/DYNAMIC_BENCHMARK_PREDICTIONS.csv'
DAILY='08_DERIVED/STAGE31/DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv'
HORIZONS=(1,3,5)
COMPARATORS=('cal_vol20','cal_range5')
LOW,HIGH=0.5,1.5

def digest(blob): return hashlib.sha256(blob).hexdigest()

def read_inputs(master:Path,prereg:Path):
    reg=yaml.safe_load(prereg.read_bytes()); assert reg['status']=='FIXED_BEFORE_STAGE34_SCORING'
    assert reg['project']=='RIFT-135' and reg['holdout'].startswith('2025+')
    assert reg['new_test']['primary_tests']==6
    with zipfile.ZipFile(master) as z:
        a=z.read(FORECAST); b=z.read(DAILY)
    assert digest(a)==reg['source_pred_sha256']
    data=pd.read_csv(io.BytesIO(a),parse_dates=['date'])
    daily=pd.read_csv(io.BytesIO(b),parse_dates=['date'])
    assert len(data)==24552 and data.horizon.isin(HORIZONS).all()
    assert list(sorted(data.year.unique()))==[2022,2023,2024]
    assert data.date.max()<pd.Timestamp('2025-01-01') and daily.date.max()<pd.Timestamp('2025-01-01')
    assert not data.duplicated(['date','symbol','horizon']).any()
    assert not daily.duplicated(['date','symbol']).any()
    assert set(data.symbol)==set(daily.symbol)
    assert np.isfinite(data[['realized_abs','ridge','cal_vol20','cal_range5','cal_ewma20']].to_numpy()).all()
    assert (data[['realized_abs','ridge','cal_vol20','cal_range5','cal_ewma20']]>=0).all().all()
    return data,daily,reg,{'source_prediction_sha256':digest(a),'source_daily_sha256':digest(b),'preregistration_sha256':digest(prereg.read_bytes()),'prediction_rows':len(data),'daily_rows':len(daily)}

def orig_weights(forecast,h):
    return np.clip(0.015*np.sqrt(h)/np.maximum(np.asarray(forecast,dtype=float),0.002),LOW,HIGH)

def equal_total_exposure(candidate,base,eps=1e-11):
    """Single scalar rescale of candidate; same-day ex ante only; robust under caps."""
    candidate=np.asarray(candidate,dtype=float);base=np.asarray(base,dtype=float)
    if not len(candidate) or not np.isfinite(candidate).all() or (candidate<=0).any(): raise ValueError('invalid weights')
    if len(candidate)!=len(base) or (base<LOW-1e-12).any() or (base>HIGH+1e-12).any(): raise ValueError('invalid comparator')
    target=float(base.sum())
    lo=0.;hi=max(1.,HIGH/float(candidate.min())*2)
    for _ in range(100):
        mid=(lo+hi)*.5
        clipped=np.clip(candidate*mid,LOW,HIGH)
        if clipped.sum()<target:lo=mid
        else:hi=mid
    adjusted=np.clip(candidate*(lo+hi)/2,LOW,HIGH)
    if abs(adjusted.sum()-target)>eps:raise AssertionError('daily notional could not be matched')
    return adjusted

def hac(x,lags=10):
    x=np.asarray(x,dtype=float);n=len(x); assert n>lags+15
    mean=float(x.mean());z=x-mean
    v=float(z@z/n)
    for k in range(1,lags+1):v+=2*(1-k/(lags+1))*float(z[k:]@z[:-k]/n)
    se=math.sqrt(max(0,v)/n)
    p=float(2*norm.sf(abs(mean/se))) if se>0 else 1.
    return {'mean_daily_loss_delta':mean,'se_HAC10':se,'p_two_sided':p,'CI95_low':mean-1.96*se,'CI95_high':mean+1.96*se,'daily_clusters':n}

def bh(ps):
    p=np.asarray(ps,dtype=float);idx=np.argsort(p);q=np.ones(len(p));minv=1.
    for rank in range(len(p),0,-1):
        i=idx[rank-1];minv=min(minv,float(p[i])*len(p)/rank);q[i]=minv
    return q

def evaluate(data):
    blocks=[]
    for (dt,h),g in data.groupby(['date','horizon'],sort=True):
        for comp in COMPARATORS:
            d=g[['date','year','symbol','horizon','realized_abs','ridge',comp]].copy()
            d=d.rename(columns={comp:'comparator_forecast'})
            d['comparator']=comp
            w0=orig_weights(g.ridge.to_numpy(),int(h));wb=orig_weights(g[comp].to_numpy(),int(h))
            wm=equal_total_exposure(w0,wb)
            d['ridge_original_weight']=w0
            d['ridge_matched_weight']=wm
            d['baseline_weight']=wb
            d['daily_total_exposure_abs_error']=abs(wm.sum()-wb.sum())
            target=.015*np.sqrt(int(h));real=g.realized_abs.to_numpy()
            d['risk_target']=target
            for prefix,w in [('ridge_original',w0),('ridge_matched',wm),('baseline',wb)]:
                d[f'{prefix}_loss']=(w*real-target)**2
                d[f'{prefix}_miss']=abs(w*real-target)
                d[f'{prefix}_tail_breach']=(w*real>2*target).astype(int)
            blocks.append(d)
    led=pd.concat(blocks,ignore_index=True)
    assert len(led)==2*len(data) and led.daily_total_exposure_abs_error.max()<1e-9
    res=[];yearrows=[];other=[]
    for (h,comp),g in led.groupby(['horizon','comparator'],sort=True):
        bydate=g.assign(delta=g.ridge_matched_loss-g.baseline_loss).groupby('date').delta.mean()
        stat=hac(bydate.to_numpy())
        loss_r=g.ridge_matched_loss.mean();loss_b=g.baseline_loss.mean()
        ystats={}
        for year,y in g.groupby('year'):
            yr=1-y.ridge_matched_loss.mean()/y.baseline_loss.mean()
            ystats[int(year)]=yr
            yearrows.append({'horizon':h,'comparator':comp,'year':int(year),'rows':len(y),'relative_improvement':yr,'matched_risk_MSE':y.ridge_matched_loss.mean(),'baseline_risk_MSE':y.baseline_loss.mean(),'matched_avg_exposure':y.ridge_matched_weight.mean(),'baseline_avg_exposure':y.baseline_weight.mean(),'matched_tail_breach':y.ridge_matched_tail_breach.mean(),'baseline_tail_breach':y.baseline_tail_breach.mean()})
        res.append({'horizon':h,'comparator':comp,'n':len(g),
                    'MSE_ridge_matched':loss_r,'MSE_baseline':loss_b,'relative_improvement':1-loss_r/loss_b,
                    'MSE_ridge_original':g.ridge_original_loss.mean(),
                    'original_unfair_relative_improvement':1-g.ridge_original_loss.mean()/loss_b,
                    'MAE_ridge_matched':g.ridge_matched_miss.mean(),'MAE_baseline':g.baseline_miss.mean(),
                    'tail_breach_ridge_matched':g.ridge_matched_tail_breach.mean(),'tail_breach_baseline':g.baseline_tail_breach.mean(),
                    'mean_exposure_ridge_matched':g.ridge_matched_weight.mean(),'mean_exposure_baseline':g.baseline_weight.mean(),
                    'max_daily_total_exposure_gap':g.groupby('date').daily_total_exposure_abs_error.max().max(),
                    **{f'improvement_{y}':v for y,v in ystats.items()},**stat})
        # Exposure turnover computed only on development dates; no cost claims
        x=g.sort_values(['symbol','date'])
        wm=x.groupby('symbol').ridge_matched_weight.diff().abs()
        wb=x.groupby('symbol').baseline_weight.diff().abs()
        other.append({'horizon':h,'comparator':comp,'mean_abs_weight_change_ridge':float(wm.mean()),'mean_abs_weight_change_baseline':float(wb.mean()),'turnover_ratio':float(wm.mean()/wb.mean()),'weight_at_lower_cap_ridge':float(np.isclose(x.ridge_matched_weight,LOW).mean()),'weight_at_upper_cap_ridge':float(np.isclose(x.ridge_matched_weight,HIGH).mean()),'weight_at_lower_cap_baseline':float(np.isclose(x.baseline_weight,LOW).mean()),'weight_at_upper_cap_baseline':float(np.isclose(x.baseline_weight,HIGH).mean())})
    scores=pd.DataFrame(res).sort_values(['horizon','comparator']).reset_index(drop=True)
    scores['q_BH_6']=bh(scores.p_two_sided)
    scores['all_years_positive']=scores[[f'improvement_{y}' for y in [2022,2023,2024]]].gt(0).all(axis=1)
    scores['promote']=scores.q_BH_6.lt(.05)&scores.all_years_positive&scores.relative_improvement.gt(0)&scores.max_daily_total_exposure_gap.lt(1e-9)
    return led,scores,pd.DataFrame(yearrows),pd.DataFrame(other)

def add_signed_proxy(led,daily):
    """Optional gross PnL question distinct from risk prediction: values signed via past development OHLC; no true fills/dividends."""
    # Historical corporate actions VERIFIED from investor/SEC sources, first post-split trading date.
    # The five events are used for realized-label arithmetic only, never for model features.
    splits={
        'AMZN': ('2022-06-06',20), 'GOOGL':('2022-07-18',20),
        'TSLA':('2022-08-25',3), 'NVDA':('2024-06-10',10), 'AVGO':('2024-07-15',10)
    }
    r=[]
    for sym,g in daily.groupby('symbol'):
        g=g.sort_values('date').reset_index(drop=True)
        for h in HORIZONS:
            new=g[['date','symbol']].copy();new['horizon']=h
            new['entry_date']=g.date.shift(-1);new['exit_date']=g.date.shift(-h)
            raw_ratio=g.close.shift(-h)/g.open.shift(-1)
            new['crossed_verified_split']=False
            new['split_ratio_applied']=1
            if sym in splits:
                first_split_day,ratio=splits[sym]
                crossed=(new.entry_date<pd.Timestamp(first_split_day))&(new.exit_date>=pd.Timestamp(first_split_day))
                new.loc[crossed,'split_ratio_applied']=ratio
                new.loc[crossed,'crossed_verified_split']=True
            new['signed_proxy']=raw_ratio*new.split_ratio_applied-1
            r.append(new)
    signed=pd.concat(r,ignore_index=True)
    m=led.merge(signed,on=['date','symbol','horizon'],validate='many_to_one',how='left')
    assert not m.signed_proxy.isna().any(), 'outcome boundary or symbol mismatch'
    absolute=np.abs(m.signed_proxy.to_numpy())
    mismatch=np.abs(absolute-m.realized_abs.to_numpy())>5e-9
    assert not mismatch.any(),f'Corporate-action-adjusted signed proxy disagrees with prior risk labels on {mismatch.sum()} rows'
    m.attrs['verified_split_crossings']=m.loc[m.crossed_verified_split,['date','symbol','horizon','entry_date','exit_date','split_ratio_applied','signed_proxy','realized_abs','comparator']].copy()
    assert len(m.attrs['verified_split_crossings'])==60
    assert len(m.attrs['verified_split_crossings'].drop_duplicates(['date','symbol','horizon']))==30
    m['ridge_gross_proxy']=m.ridge_matched_weight*m.signed_proxy
    m['baseline_gross_proxy']=m.baseline_weight*m.signed_proxy
    m['pnl_diff']=m.ridge_gross_proxy-m.baseline_gross_proxy
    out=[]
    for (h,comp),g in m.groupby(['horizon','comparator']):
        avg=g.groupby('date').pnl_diff.mean().sort_index()
        stat=hac(avg.to_numpy())
        out.append({'horizon':h,'comparator':comp,'n_rows':len(g),'mean_daily_proxy_return_ridge':g.ridge_gross_proxy.mean(),'mean_daily_proxy_return_baseline':g.baseline_gross_proxy.mean(),'avg_daily_proxy_diff':g.pnl_diff.mean(),
                    'p_two_sided':stat['p_two_sided'],'CI95_low':stat['CI95_low'],'CI95_high':stat['CI95_high'],
                    'year_2022':g[g.year==2022].pnl_diff.mean(),'year_2023':g[g.year==2023].pnl_diff.mean(),'year_2024':g[g.year==2024].pnl_diff.mean(),
                    'costs_5bps_per_side_scenario_net_gross_ridge':g.ridge_gross_proxy.mean()-0.001*g.ridge_matched_weight.mean(),
                    'costs_10bps_per_side_scenario_net_gross_ridge':g.ridge_gross_proxy.mean()-0.002*g.ridge_matched_weight.mean(),
                    'costs_25bps_per_side_scenario_net_gross_ridge':g.ridge_gross_proxy.mean()-0.005*g.ridge_matched_weight.mean(),
                    'can_claim_tradable_profit':False})
    return pd.DataFrame(out),m

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--master',type=Path,required=True);parser.add_argument('--prereg',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);a=parser.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    data,daily,reg,metadata=read_inputs(a.master,a.prereg)
    led,scores,years,turn=evaluate(data)
    proxy,m=add_signed_proxy(led,daily)
    assert len(led)==49104 and len(m)==49104
    m.attrs['verified_split_crossings'].to_csv(a.out/'VERIFIED_SPLIT_CROSSING_LABEL_FIXES.csv',index=False)
    for name,df in [('EXPOSURE_MATCHED_LEDGER',led),('EXPOSURE_MATCHED_SCORECARD',scores),('EXPOSURE_MATCHED_BY_YEAR',years),('WEIGHT_TURNOVER_CAPS',turn),('SIGNED_PNL_OHLC_PROXY',proxy)]:df.to_csv(a.out/f'{name}.csv',index=False)
    metadata.update({'experiment_id':reg['experiment_id'],'rows_ledger':len(led),'calendar_days':led.date.nunique(),'significance_promoted':int(scores.promote.sum()),'max_total_exposure_error':float(scores.max_daily_total_exposure_gap.max()),'signed_proxy_rows_reconciled_using_verified_splits':60,'unique_split_crossing_decisions':30,'signed_proxy_amendment':'POST_ERROR_DISCOVERY_CORPORATE_ACTION_FIX_SECONDARY_ONLY_WITH_EXTERNAL_PROVENANCE','stat_tests':6,'status':'DEV_ONLY_NO_TRADING_CLAIM','holdout':'LOCKED_NOT_READ'})
    metadata['metrics']={'scores':scores.to_dict(orient='records'),'pnl_proxy':proxy.to_dict(orient='records')}
    (a.out/'EXECUTION_RECEIPT.json').write_text(json.dumps(metadata,indent=2,default=str))
    print(scores[['horizon','comparator','relative_improvement','q_BH_6','improvement_2022','improvement_2023','improvement_2024','promote']].to_string(index=False))
    print('\nSIGNED OHLC PROXY (NOT TRADEABLE):\n',proxy[['horizon','comparator','avg_daily_proxy_diff','p_two_sided']].to_string(index=False))
    print('RECEIPT',a.out/'EXECUTION_RECEIPT.json')

if __name__=='__main__':main()
