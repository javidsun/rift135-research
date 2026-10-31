"""RIFT-135 Stage33: fixed, preregistered, downstream risk-budget evaluation.

No 2025+ market data, ALFRED values, direction forecasts, or trading claims.
"""
from __future__ import annotations
import argparse, hashlib, io, json, math, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm
import yaml

SOURCE = '08_DERIVED/STAGE32/DYNAMIC_BENCHMARK_PREDICTIONS.csv'
FORECASTS = ('ridge', 'cal_vol20', 'cal_range5')
COMPARES = ('cal_vol20', 'cal_range5')
HORIZONS=(1,3,5)
YEARS=(2022,2023,2024)


def validate_prereg(path:Path)->dict:
    raw=path.read_bytes();p=yaml.safe_load(raw)
    assert p['status']=='PREREGISTERED_PRE_SCORE'
    assert p['project']=='RIFT-135'
    assert p['horizons']==list(HORIZONS)
    assert p['oos_development_years']==list(YEARS)
    assert p['primary']['comparators']==list(COMPARES)
    assert p['primary']['tests']==6
    assert p['sizing_policy']['max_exposure']==1.5
    assert p['sizing_policy']['min_exposure']==0.5
    return {'prereg':p,'prereg_sha256':hashlib.sha256(raw).hexdigest()}


def read_approved_source(master:Path,prereg:dict):
    with zipfile.ZipFile(master) as z:
        assert SOURCE in z.namelist()
        raw=z.read(SOURCE)
    sha=hashlib.sha256(raw).hexdigest()
    assert sha==prereg['source_sha256'],f'Source hash mismatch: {sha}'
    data=pd.read_csv(io.BytesIO(raw), parse_dates=['date'])
    expected={'date','symbol','year','horizon','realized_abs','ridge','cal_vol20','cal_range5','cal_ewma20'}
    assert set(data.columns)==expected
    assert not data.duplicated(['date','symbol','horizon']).any()
    assert data.year.isin(YEARS).all() and data.horizon.isin(HORIZONS).all()
    assert (data.date.dt.year==data.year).all()
    assert data.date.max()<pd.Timestamp('2025-01-01')
    for c in ['realized_abs','ridge','cal_vol20','cal_range5','cal_ewma20']:
        assert np.isfinite(data[c]).all(), f'nonfinite: {c}'
        assert (data[c]>=0).all(), f'negative magnitude: {c}'
    assert set(data.year.unique())==set(YEARS)
    assert set(data.horizon.unique())==set(HORIZONS)
    assert set(data.symbol.unique())=={'AAPL','AMD','AMZN','AVGO','GOOGL','META','MSFT','NFLX','NVDA','QQQ','TSLA'}
    return data,sha


def sizing(p:np.ndarray,h:int)->np.ndarray:
    assert h in HORIZONS
    target=.015*math.sqrt(h)
    return np.clip(target/np.maximum(np.asarray(p,dtype=float),.002),.5,1.5)


def nw_hac(x:np.ndarray,lags:int=10):
    x=np.asarray(x,dtype=float);n=len(x);assert n>lags+15
    mean=float(x.mean());u=x-mean
    var=float(u@u/n)
    for j in range(1,lags+1):var+=2*(1-j/(lags+1))*float((u[j:]@u[:-j])/n)
    se=math.sqrt(max(0,var)/n)
    return {'mean_daily_diff':mean,'se':se,'p_two_sided':float(2*norm.sf(abs(mean/se))) if se>0 else 1.0,
      'ci95_lo':mean-1.96*se,'ci95_hi':mean+1.96*se,'days':n}


def bh(pvalues):
    p=np.asarray(pvalues,dtype=float);n=len(p);order=np.argsort(p)
    q=np.ones(n);small=1.
    for k in range(n-1,-1,-1):
        i=order[k];small=min(small,p[i]*n/(k+1));q[i]=small
    return q


def score(data:pd.DataFrame):
    ledger=data[['date','year','symbol','horizon','realized_abs','ridge','cal_vol20','cal_range5','cal_ewma20']].copy()
    for name in FORECASTS:
        ledger['exposure_'+name]=np.nan
        ledger['loss_'+name]=np.nan
        ledger['miss_'+name]=np.nan
        ledger['breach_'+name]=False
    for h,g in data.groupby('horizon'):
        ii=g.index
        target=.015*math.sqrt(h)
        for name in FORECASTS:
            exposure=sizing(g[name].to_numpy(),int(h))
            realized_move=exposure*g.realized_abs.to_numpy()
            ledger.loc[ii,'exposure_'+name]=exposure
            ledger.loc[ii,'loss_'+name]=(realized_move-target)**2
            ledger.loc[ii,'miss_'+name]=np.abs(realized_move-target)
            ledger.loc[ii,'breach_'+name]=realized_move>2*target
    rows=[]
    for h,g in ledger.groupby('horizon'):
        for against in COMPARES:
            a=g.copy()
            a['delta']=a['loss_ridge']-a['loss_'+against]
            bydate=a.groupby('date')['delta'].mean().sort_index()
            nw=nw_hac(bydate.to_numpy())
            mean_c=float(a['loss_'+against].mean());mean_r=float(a.loss_ridge.mean())
            e_r=float(a.exposure_ridge.mean());e_c=float(a['exposure_'+against].mean())
            yearly={int(y):float(1-g1.loss_ridge.mean()/g1['loss_'+against].mean()) for y,g1 in a.groupby('year')}
            rows.append({'horizon':h,'candidate':'ridge','comparator':against,'rows':len(a),
                'MSE_ridge':mean_r,'MSE_comparator':mean_c,'relative_risk_tracking_improvement':1-mean_r/mean_c,
                'MAE_ridge':float(a.miss_ridge.mean()),'MAE_comparator':float(a['miss_'+against].mean()),
                'exposure_ridge':e_r,'exposure_comparator':e_c,'exposure_ratio':e_r/e_c,
                'breach2x_ridge':float(a.breach_ridge.mean()),'breach2x_comparator':float(a['breach_'+against].mean()),
                **nw, **{'relative_improvement_'+str(y):yearly.get(y, np.nan) for y in YEARS}})
    scorecard=pd.DataFrame(rows).sort_values(['horizon','comparator']).reset_index(drop=True)
    scorecard['q_BH_6']=bh(scorecard.p_two_sided)
    year_cols=['relative_improvement_'+str(y) for y in YEARS]
    scorecard['promote_budget_candidate']=(scorecard.q_BH_6<.05)&(scorecard[year_cols].gt(0).all(axis=1))&(scorecard.exposure_ratio>=.98)&(scorecard.relative_risk_tracking_improvement>0)
    summary=[]
    for (h,year),g in ledger.groupby(['horizon','year']):
        summary.append({'horizon':h,'year':year,'n':len(g),'days':g.date.nunique(),
         **{f'avg_exposure_{name}':float(g[f'exposure_{name}'].mean()) for name in FORECASTS},
         **{f'breach_rate_{name}':float(g[f'breach_{name}'].mean()) for name in FORECASTS},
         **{f'mse_{name}':float(g[f'loss_{name}'].mean()) for name in FORECASTS}})
    return ledger,scorecard,pd.DataFrame(summary)


def placebo(ledger:pd.DataFrame):
    # Predict at t using lagged Ridge forecast from 20 earlier sessions for the same symbol.
    # Negative-control diagnostic only; cannot be used to retune primary policy.
    series=[]
    for (h,s),g in ledger.groupby(['horizon','symbol']):
        g=g.sort_values('date').copy()
        g['lagged_ridge']=g.ridge.shift(20)
        g=g.dropna(subset=['lagged_ridge'])
        g['placebo_exposure']=sizing(g.lagged_ridge.to_numpy(),h)
        target=.015*math.sqrt(h)
        g['placebo_loss']=(g.placebo_exposure*g.realized_abs-target)**2
        series.append(g)
    out=pd.concat(series,ignore_index=True)
    a=[]
    for h,g in out.groupby('horizon'):
        a.append({'horizon':h,'n':len(g),'mse_ridge':float(g.loss_ridge.mean()),'mse_lagged_placebo':float(g.placebo_loss.mean()),
                 'ridge_improvement_over_lagged':1-float(g.loss_ridge.mean()/g.placebo_loss.mean())})
    return pd.DataFrame(a)


def forecast_calibration(data:pd.DataFrame):
    summary=[]
    for h,g in data.groupby('horizon'):
        for model in FORECASTS:
            t=g.copy()
            t['bin']=pd.qcut(t[model].rank(method='first'),5,labels=False)
            for b,v in t.groupby('bin'):
                summary.append({'horizon':h,'model':model,'risk_quintile':int(b)+1,'n':len(v),'mean_predicted':float(v[model].mean()),'mean_realized_abs':float(v.realized_abs.mean())})
    return pd.DataFrame(summary)


def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--prereg',required=True);p.add_argument('--out',required=True)
    args=p.parse_args(argv);pre=validate_prereg(Path(args.prereg));src=pre['prereg']
    df,source_sha=read_approved_source(Path(args.master),src)
    ledger,scorecard,yearly=score(df);lag=placebo(ledger);calibration=forecast_calibration(df)
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    ledger.to_csv(out/'RISK_BUDGET_LEDGER.csv',index=False)
    scorecard.to_csv(out/'RISK_BUDGET_PRIMARY_SCORECARD.csv',index=False)
    yearly.to_csv(out/'RISK_BUDGET_BY_YEAR.csv',index=False)
    lag.to_csv(out/'RISK_BUDGET_LAG_PLACEBO.csv',index=False)
    calibration.to_csv(out/'RISK_FORECAST_CALIBRATION_QUINTILES.csv',index=False)
    receipt={'project':'RIFT-135','experiment_id':src['experiment_id'],'source_master':'v0.38','prereg_sha256':pre['prereg_sha256'],
        'prediction_source_sha256':source_sha,'prediction_rows':len(df),'years':list(YEARS),'horizons':list(HORIZONS),
        'primary_comparisons':len(scorecard),'primary_passed':int(scorecard.promote_budget_candidate.sum()),
        'inputs_2025plus_decoded':False,'source_2025plus_price_decoded':False,'ALFRED_in_model':False,
        'real_quotes_or_dividends':False,'trading_permission':False,'scorecard_sha256':hashlib.sha256((out/'RISK_BUDGET_PRIMARY_SCORECARD.csv').read_bytes()).hexdigest()}
    (out/'EXECUTION_RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
    print(scorecard.to_string(index=False))
    return receipt,scorecard

if __name__=='__main__':main()
