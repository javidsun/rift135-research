"""RIFT-135 Stage36: preregistered DEV-only cross-sectional risk-ranking audit.

Reads exactly one allowlisted Stage32 2022-2024 prediction member. Never opens
2025+ data or uses it for fitting, selection, or evaluation. Not alpha research.
"""
from __future__ import annotations
import argparse, hashlib, io, json, math, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from scipy.stats import norm, rankdata

SOURCE='08_DERIVED/STAGE32/DYNAMIC_BENCHMARK_PREDICTIONS.csv'
FORECASTS=('ridge','cal_vol20','cal_range5','cal_ewma20')
COMPARATORS=('cal_vol20','cal_range5','cal_ewma20')
HORIZONS=(1,3,5)
YEARS=(2022,2023,2024)


def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()


def read_dev(master:Path,prereg:Path):
    reg=yaml.safe_load(prereg.read_bytes())
    assert reg['status']=='PREREGISTERED_BEFORE_SCORING'
    assert reg['source_member']==SOURCE
    assert reg['no_access_to_2025_plus_holdout'] is True
    assert reg['horizons']==list(HORIZONS) and reg['comparators']==list(COMPARATORS)
    with zipfile.ZipFile(master) as z:
        b=z.read(SOURCE)  # allowlist only; no other member decoded
    d=pd.read_csv(io.BytesIO(b),parse_dates=['date'])
    assert len(d)==24552, len(d)
    assert d.date.min()>=pd.Timestamp('2022-01-01') and d.date.max()<pd.Timestamp('2025-01-01')
    assert set(d.year)==set(YEARS) and set(d.horizon)==set(HORIZONS)
    assert d.symbol.nunique()==11 and 'QQQ' in set(d.symbol)
    assert not d.duplicated(['date','symbol','horizon']).any()
    assert (d.date.dt.year==d.year).all()
    assert np.isfinite(d[['realized_abs',*FORECASTS]].to_numpy()).all()
    assert (d[['realized_abs',*FORECASTS]]>=0).all().all()
    return d,{'source_sha256':sha(b),'prereg_sha256':sha(prereg.read_bytes()),'source_rows':len(d),'source_max_date':str(d.date.max().date())}


def corr(a,b):
    ra=rankdata(a,method='average');rb=rankdata(b,method='average')
    if np.std(ra)<1e-12 or np.std(rb)<1e-12:return np.nan
    return float(np.corrcoef(ra,rb)[0,1])


def daily_ranks(d):
    rows=[];cal=[]
    for (h,dt),g in d.groupby(['horizon','date'],sort=True):
        if g.symbol.nunique()<8:continue
        g=g.sort_values('symbol',kind='stable')
        y=g.realized_abs.to_numpy()
        if np.std(rankdata(y))<1e-12:continue
        v={'date':dt.date().isoformat(),'year':int(dt.year),'horizon':int(h),'n_symbols':len(g)}
        for f in FORECASTS:
            p=g[f].to_numpy()
            v[f'rank_{f}']=corr(p,y)
            top=np.argsort(-p,kind='stable')[:3]
            bottom=np.argsort(p,kind='stable')[:3]
            v[f'top3_realized_{f}']=float(y[top].mean())
            v[f'bottom3_realized_{f}']=float(y[bottom].mean())
            v[f'top3_tail_capture_{f}']=int(np.intersect1d(top,np.argsort(-y,kind='stable')[:3]).size)
            v[f'avg_pred_{f}']=float(p.mean())
        v['rank_ridge_cyclic_placebo']=corr(np.roll(g.ridge.to_numpy(),1),y)
        v['avg_realized']=float(y.mean())
        rows.append(v)
        for f in FORECASTS:
            cal.append({'horizon':int(h),'date':dt.date().isoformat(),'year':int(dt.year),'method':f,
                        'predicted_mean':float(g[f].mean()),'realized_mean':float(y.mean()),
                        'signed_bias':float((g[f]-g.realized_abs).mean()),
                        'top3_minus_bottom3_realized':v[f'top3_realized_{f}']-v[f'bottom3_realized_{f}'],
                        'top3_tail_capture':v[f'top3_tail_capture_{f}']})
    out=pd.DataFrame(rows).sort_values(['horizon','date']).reset_index(drop=True)
    assert not out.empty and set(out.horizon)==set(HORIZONS)
    assert (out.n_symbols>=8).all()
    return out,pd.DataFrame(cal)


def hac(x,lags=10):
    a=np.asarray(x,dtype=float)
    assert len(a)>lags+20 and np.isfinite(a).all()
    n=len(a);m=float(a.mean());u=a-m
    var=float(u@u/n)
    for k in range(1,min(lags,n-1)+1):var+=2*(1-k/(lags+1))*float(u[k:]@u[:-k]/n)
    se=math.sqrt(max(var,0)/n)
    return {'n_days':n,'mean_delta':m,'hac_se':se,'p_two_sided':float(2*norm.sf(abs(m/se))) if se>0 else 1.,
            'ci95_lo':m-1.96*se,'ci95_hi':m+1.96*se}


def bh(p):
    p=np.asarray(p,dtype=float);assert len(p)==9
    order=np.argsort(p);q=np.ones(len(p));v=1.
    for k in range(len(p)-1,-1,-1):
        idx=order[k];v=min(v,float(p[idx])*len(p)/(k+1));q[idx]=v
    return q


def score(daily,cal):
    primary=[];annual=[];secondary=[]
    for h in HORIZONS:
        f=daily[daily.horizon==h].sort_values('date')
        for c in COMPARATORS:
            g=f[['date','year','rank_ridge',f'rank_{c}']].dropna()
            delta=g.rank_ridge.to_numpy()-g[f'rank_{c}'].to_numpy()
            x=hac(delta)
            primary.append({'horizon':h,'comparator':c,'ridge_mean_rank_corr':float(g.rank_ridge.mean()),
                            'comparator_mean_rank_corr':float(g[f'rank_{c}'].mean()),**x})
            for year,sub in g.groupby('year'):
                annual.append({'horizon':h,'comparator':c,'year':year,'n_days':len(sub),
                               'mean_delta':float((sub.rank_ridge-sub[f'rank_{c}']).mean())})
        secondary.append({'horizon':h,'n_dates':len(f),
            'ridge_vs_cyclic_placebo_mean_rank_delta':float((f.rank_ridge-f.rank_ridge_cyclic_placebo).mean()),
            'ridge_mean_rank_corr':float(f.rank_ridge.mean()),
            'placebo_mean_rank_corr':float(f.rank_ridge_cyclic_placebo.mean())})
    out=pd.DataFrame(primary)
    out['q_BH9']=bh(out.p_two_sided.to_numpy())
    out['dev_only_q_lt_05']=out.q_BH9.lt(.05)
    bycal=cal.groupby(['horizon','method','year'],as_index=False).agg(n_days=('date','nunique'),
        mean_predicted=('predicted_mean','mean'),mean_realized=('realized_mean','mean'),
        mean_signed_bias=('signed_bias','mean'),mean_top_bottom_spread=('top3_minus_bottom3_realized','mean'),
        top3_tail_capture_rate=('top3_tail_capture',lambda x:float(x.mean()/3)))
    return out,pd.DataFrame(annual),bycal,pd.DataFrame(secondary)


def run(master:Path,prereg:Path,out:Path):
    out.mkdir(parents=True,exist_ok=True)
    d,meta=read_dev(master,prereg)
    daily,cal=daily_ranks(d)
    primary,annual,bycal,placebo=score(daily,cal)
    for name,df in [('DEV_RANK_DAILY.csv',daily),('DEV_PRIMARY_RANK_SCORECARD.csv',primary),
                    ('DEV_ANNUAL_RANK_SCORECARD.csv',annual),('DEV_CALIBRATION_BY_YEAR.csv',bycal),
                    ('DEV_CYCLIC_PLACEBO.csv',placebo)]:df.to_csv(out/name,index=False,float_format='%.12g')
    result={**meta,'scope':'DEV_ONLY_2022_2024','experiment_id':'RIFT135-DEV-20261028-07',
        'n_dates_per_horizon':{str(h):int((daily.horizon==h).sum()) for h in HORIZONS},
        'primary_tests':len(primary),'primary_dev_significant_q05':int(primary.dev_only_q_lt_05.sum()),
        'holdout_decoded':False,'real_trading':'NO_GO','calibrated_probability_model_claim':False,
        'statistical_claim':'EXPLORATORY_DEV_ONLY_REPEATED_RESEARCH',
        'files':{p.name:sha(p.read_bytes()) for p in out.glob('*.csv')}}
    (out/'DEV_EXECUTION_RECEIPT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'summary':result,'primary':primary.to_dict('records')},indent=2,default=str))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--prereg',required=True);p.add_argument('--out',required=True)
    a=p.parse_args();run(Path(a.master),Path(a.prereg),Path(a.out))
