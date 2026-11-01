"""RIFT-135 Stage39 preregistered dev-only prequential risk calibration.

Only decodes two allowlisted 2020-24 development CSV members from a parent
Master. Never opens, fits, or evaluates 2025+ holdout data.
"""
from __future__ import annotations
import argparse, hashlib, io, json, math, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from scipy.stats import norm

SOURCE = '08_DERIVED/STAGE32/DYNAMIC_BENCHMARK_PREDICTIONS.csv'
REGIME_SOURCE = '08_DERIVED/STAGE31/DEV_FEATURE_LABEL_AUDIT.csv'
HORIZONS = (1, 3, 5)
YEARS = (2023, 2024)
COMPARATORS = ('raw_ridge', 'cal_vol20')
SUBSETS = {'QQQ': ('QQQ',), 'high_beta_proxy': ('AMD','NVDA','TSLA'),
           'megacap_proxy': ('AAPL','AMZN','AVGO','GOOGL','META','MSFT'), 'rest': ('NFLX',)}


def sha(b): return hashlib.sha256(b).hexdigest()


def load(master, prereg):
    breg = Path(prereg).read_bytes()
    p = yaml.safe_load(breg)
    assert p['status'] == 'PREREGISTERED_BEFORE_SCORING'
    assert p['source_members'] == [SOURCE, REGIME_SOURCE]
    assert p['no_access_to_2025_plus_holdout'] is True
    assert p['horizons'] == list(HORIZONS)
    with zipfile.ZipFile(master) as z:
        b = z.read(SOURCE)
        v = z.read(REGIME_SOURCE)
    d = pd.read_csv(io.BytesIO(b), parse_dates=['date'])
    f = pd.read_csv(io.BytesIO(v), parse_dates=['date'])
    assert len(d) == 24552 and set(d.year) == {2022, 2023, 2024}
    assert d.date.min() >= pd.Timestamp('2022-01-01') and d.date.max() < pd.Timestamp('2025-01-01')
    assert f.date.max() < pd.Timestamp('2025-01-01')
    assert set(d.horizon) == set(HORIZONS) and d.symbol.nunique() == 11
    assert not d.duplicated(['date','symbol','horizon']).any()
    assert np.isfinite(d[['realized_abs','ridge','cal_vol20']].to_numpy()).all()
    assert (d[['realized_abs','ridge','cal_vol20']] >= 0).all().all()
    assert (d.date.dt.year == d.year).all()
    q = f[f.symbol == 'QQQ'][['date','qqq_vol20']].drop_duplicates('date')
    assert q.date.is_unique and q.qqq_vol20.notna().sum() > 800
    d = d.merge(q, on='date', how='left', validate='many_to_one')
    assert d.qqq_vol20.notna().mean() > 0.99
    return d, {'prereg_sha256':sha(breg),'prediction_source_sha256':sha(b),
               'regime_source_sha256':sha(v),'prediction_rows':len(d),
               'source_max_date':str(d.date.max().date()), 'holdout_decoded':False}


def training_cut(d, year):
    # Fixed five-session embargo of each preceding calendar year, for all horizons.
    parts = []
    for yr in sorted(d.year.unique()):
        if yr >= year: continue
        block = d[d.year == yr]
        days = sorted(block.date.unique())
        assert len(days) > 200
        parts.append(block[block.date < days[-5]])
    out = pd.concat(parts, ignore_index=True)
    assert (out.year < year).all()
    return out


def hac(x, lag=10):
    a = np.asarray(x, float)
    assert len(a) > 50 and np.isfinite(a).all()
    n = len(a); mu = float(a.mean()); u = a-mu
    lr = float(u @ u / n)
    for k in range(1, min(lag, n-1)+1):
        lr += 2*(1-k/(lag+1))*float(u[k:] @ u[:-k] / n)
    se = math.sqrt(max(lr, 0)/n)
    return dict(n_days=n, mean_delta=mu, hac_se=se,
                p_two_sided=float(2*norm.sf(abs(mu/se))) if se > 0 else 1.,
                ci95_low=mu-1.96*se, ci95_high=mu+1.96*se)


def bh(ps):
    p = np.asarray(ps, float)
    ix = np.argsort(p); out = np.ones(len(p)); v=1.
    for k in range(len(p)-1,-1,-1):
        j=ix[k]; v=min(v,float(p[j])*len(p)/(k+1));out[j]=v
    return out


def run(master, prereg, out):
    out = Path(out);out.mkdir(parents=True,exist_ok=True)
    d, meta = load(master, prereg)
    forecasts=[]; factors=[]
    for year in YEARS:
        train=training_cut(d,year)
        test=d[d.year==year].copy()
        scalars={}
        for h in HORIZONS:
            tr=train[train.horizon==h]
            assert len(tr)>2000 and (tr.ridge>0).all()
            raw_ratio=float(tr.realized_abs.sum()/tr.ridge.sum())
            scale=float(np.clip(raw_ratio,0.5,2.0))
            scalars[h]=scale
            factors.append(dict(eval_year=year,horizon=h,n_train=len(tr),
                                max_train_date=str(tr.date.max().date()),
                                raw_ratio=raw_ratio,scale=scale,clipped=(scale!=raw_ratio)))
        for h in HORIZONS:
            t=test[test.horizon==h].copy()
            t['corrected_ridge']=t.ridge*scalars[h]
            t['wrong_horizon_placebo']=t.ridge*scalars[{1:3,3:5,5:1}[h]]
            qtrain=train[train.horizon==1][['date','qqq_vol20']].drop_duplicates('date')
            cutoff=float(qtrain.qqq_vol20.median())
            assert np.isfinite(cutoff)
            t['regime']='high' # as-of QQQ 20-session volatility only
            t.loc[t.qqq_vol20 < cutoff,'regime']='low'
            t['regime_threshold']=cutoff
            t['subset']=t.symbol.map({s:g for g,ss in SUBSETS.items() for s in ss})
            assert t.subset.notna().all()
            forecasts.append(t)
    x=pd.concat(forecasts,ignore_index=True)
    assert set(x.year)==set(YEARS) and x.date.max()<pd.Timestamp('2025-01-01')
    assert (x.corrected_ridge>=0).all()
    # positive scalar preserves cross-sectional ranking of the frozen Ridge model
    for (date,h), g in x.groupby(['date','horizon']):
        assert np.array_equal(np.argsort(g.ridge.to_numpy(),kind='stable'),
                              np.argsort(g.corrected_ridge.to_numpy(),kind='stable'))
    for method in ('corrected_ridge','ridge','cal_vol20','wrong_horizon_placebo'):
        x[f'ae_{method}']=abs(x[method]-x.realized_abs)
        x[f'se_{method}']=(x[method]-x.realized_abs)**2
    x['date_str']=x.date.dt.strftime('%Y-%m-%d')
    daily=x.groupby(['year','horizon','date_str'],as_index=False).agg(
        mae_corrected=('ae_corrected_ridge','mean'),mae_raw=('ae_ridge','mean'),
        mae_vol20=('ae_cal_vol20','mean'),mae_placebo=('ae_wrong_horizon_placebo','mean'),
        n_symbols=('symbol','nunique'))
    assert (daily.n_symbols>=8).all()
    primary=[]; annual=[]
    for h in HORIZONS:
        g=daily[daily.horizon==h].sort_values('date_str')
        for comp,col in [('raw_ridge','mae_raw'),('cal_vol20','mae_vol20')]:
            delta=g.mae_corrected.to_numpy()-g[col].to_numpy()
            res=hac(delta)
            byyear={str(yr):float((g[g.year==yr].mae_corrected-g[g.year==yr][col]).mean()) for yr in YEARS}
            primary.append(dict(horizon=h,comparator=comp,
                                mae_corrected=float(g.mae_corrected.mean()),
                                mae_comparator=float(g[col].mean()),
                                year2023_delta=byyear['2023'],year2024_delta=byyear['2024'],**res))
            for yr in YEARS:
                gy=g[g.year==yr]
                annual.append(dict(horizon=h,year=yr,comparator=comp,n_days=len(gy),
                                   mean_delta=float((gy.mae_corrected-gy[col]).mean()),
                                   mae_corrected=float(gy.mae_corrected.mean()),
                                   mae_comparator=float(gy[col].mean())))
    p=pd.DataFrame(primary)
    p['q_BH6']=bh(p.p_two_sided.to_numpy())
    p['dev_accepted']=((p.mean_delta<0)&(p.q_BH6<.05)&(p.year2023_delta<0)&(p.year2024_delta<0))
    diag=[]
    for (h,yr),g in x.groupby(['horizon','year']):
        for method in ('corrected_ridge','ridge','cal_vol20','wrong_horizon_placebo'):
            diag.append(dict(horizon=h,year=yr,method=method,n=len(g),
                mae=float(g[f'ae_{method}'].mean()),mse=float(g[f'se_{method}'].mean()),
                signed_bias=float((g[method]-g.realized_abs).mean()),
                underprediction_rate=float((g[method]<g.realized_abs).mean()),
                mean_forecast=float(g[method].mean()),mean_realized=float(g.realized_abs.mean())))
    sub=[]
    for (h,yr,group,regime),g in x.groupby(['horizon','year','subset','regime']):
        sub.append(dict(horizon=h,year=yr,subset=group,regime=regime,n=len(g),
                        mae_corrected=float(g.ae_corrected_ridge.mean()),
                        mae_raw=float(g.ae_ridge.mean()),
                        mae_vol20=float(g.ae_cal_vol20.mean()),
                        delta_corrected_vs_raw=float((g.ae_corrected_ridge-g.ae_ridge).mean())))
    placebo=[]
    for h in HORIZONS:
        g=daily[daily.horizon==h].sort_values('date_str')
        res=hac(g.mae_corrected-g.mae_placebo)
        placebo.append(dict(horizon=h,mae_corrected=float(g.mae_corrected.mean()),
                            mae_wrong_horizon=float(g.mae_placebo.mean()),**res))
    tables={'DEV_PRIMARY_SCORECARD.csv':p,'DEV_ANNUAL_SCORECARD.csv':pd.DataFrame(annual),
            'DEV_CALIBRATION_FACTORS.csv':pd.DataFrame(factors),
            'DEV_CALIBRATION_DIAGNOSTICS.csv':pd.DataFrame(diag),
            'DEV_SUBSET_REGIME_SCORECARD.csv':pd.DataFrame(sub),
            'DEV_WRONG_HORIZON_PLACEBO.csv':pd.DataFrame(placebo),
            'DEV_DAILY_PAIRED_ERRORS.csv':daily}
    for n,t in tables.items(): t.to_csv(out/n,index=False,float_format='%.12g')
    result={**meta,'experiment_id':'RIFT135-DEV-20261029-09','scope':'DEV_ONLY_REPEATED_RESEARCH',
            'training_years':[2022,2023],'evaluation_years':[2023,2024],
            'evaluation_rows':len(x),'primary_tests':len(p),
            'dev_accepted':int(p.dev_accepted.sum()),'dev_q_lt_05':int((p.q_BH6<.05).sum()),
            'no_2025_plus_data_decoded':True,'real_trading':'NO_GO',
            'source_files_sha256':{n:sha((out/n).read_bytes()) for n in tables}}
    (out/'DEV_EXECUTION_RECEIPT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'receipt':result,'primary':p.to_dict('records'),
                      'factors':factors,'placebo':placebo},ensure_ascii=False,indent=2))
    return result

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--master',required=True);a.add_argument('--prereg',required=True);a.add_argument('--out',required=True)
    args=a.parse_args();run(args.master,args.prereg,args.out)
