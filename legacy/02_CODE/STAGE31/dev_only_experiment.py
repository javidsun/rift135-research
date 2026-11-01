"""RIFT-135 Stage31: preregistered development-only experiment.

Reads ONLY 2020..2024 annual raw SIP archives from the canonical parent ZIP.
No 2025+ member is opened, no quarantined macro values are used.
"""
from __future__ import annotations
import argparse, hashlib, io, json, os, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.stats import norm

SPLITS = {
 'AAPL':[('2020-08-31',4)], 'TSLA':[('2020-08-31',5),('2022-08-25',3)],
 'NVDA':[('2021-07-20',4),('2024-06-10',10)], 'AMZN':[('2022-06-06',20)],
 'GOOGL':[('2022-07-18',20)], 'AVGO':[('2024-07-15',10)]
}
FEATURES=['mom5','mom20','vol20','range5','volume_z20','qqq_mom20']
ABLATIONS={'full':FEATURES,'price_only':['mom5','mom20','vol20'],'range_volume_only':['range5','volume_z20']}
METHODS=['MOM20_TOP2','REV5_TOP2','VOL_SCALED_MOM20_TOP2','RIDGE_TOP2','RANDOM_TOP2_NEGATIVE_CONTROL','RIDGE_PRICE_ONLY','RIDGE_RANGE_VOLUME_ONLY']
RANDOM_SEED=13520261027

def read_raw_dev_only(master:Path, out:Path):
    all_daily=[]; receipts=[]
    with zipfile.ZipFile(master) as outer:
        for year in range(2020,2025):
            path=f'07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{year}.zip'
            # NEVER open annual archive 2025 or later.
            with zipfile.ZipFile(io.BytesIO(outer.read(path))) as inner:
                files=sorted(n for n in inner.namelist() if n.endswith('_1min.csv'))
                assert len(files)==12, (year,len(files))
                for n in files:
                    raw=inner.read(n)
                    receipt=json.loads(inner.read(n.replace('.csv','.receipt.json')))
                    sha=hashlib.sha256(raw).hexdigest()
                    assert sha==receipt['sha256'],(n,sha,receipt['sha256'])
                    df=pd.read_csv(io.BytesIO(raw),usecols=['symbol','timestamp_ny','open','high','low','close','volume'],dtype={'symbol':'category','timestamp_ny':'str','open':'float64','high':'float64','low':'float64','close':'float64','volume':'float64'})
                    assert len(df)==receipt['rows'], (n,len(df),receipt['rows'])
                    receipts.append({'year':year,'file':n,'rows':len(df),'sha256':sha})
                    df['date']=df.timestamp_ny.str.slice(0,10)
                    df['time']=df.timestamp_ny.str.slice(11,16)
                    df=df[(df.date.str[:4]==str(year))&(df.time>='09:30')&(df.time<'16:00')]
                    df=df.sort_values(['symbol','date','timestamp_ny'],kind='stable')
                    # Filter to dates with first regular-hours 09:30 bar. Missing 09:30 cannot be an entry price.
                    group=df.groupby(['symbol','date'],observed=True,sort=False)
                    daily=group.agg(open=('open','first'),close=('close','last'),high=('high','max'),low=('low','min'),volume=('volume','sum'),minutes=('close','size'),first_time=('time','first')).reset_index()
                    daily=daily[(daily.minutes>=180)&(daily.first_time=='09:30')]
                    all_daily.append(daily.drop(columns='first_time'))
    d=pd.concat(all_daily,ignore_index=True)
    # No duplicate session key is permitted; repeated monthly overlapping bars would invalidate this aggregation.
    assert not d.duplicated(['symbol','date']).any(), d[d.duplicated(['symbol','date'])].head().to_string()
    assert (d.date.str[:4].astype(int)<=2024).all()
    d.sort_values(['symbol','date'],inplace=True)
    d.to_csv(out/'DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv',index=False)
    pd.DataFrame(receipts).to_csv(out/'DEV_60_RAW_RECEIPTS.csv',index=False)
    return d,receipts

def make_panel(d):
    d=d.copy();d['date']=pd.to_datetime(d.date)
    for col in ['open','close','high','low']:
        d['adj_'+col]=d[col].astype(float)
    for symbol, events in SPLITS.items():
        for when,ratio in events:
            mask=(d.symbol==symbol)&(d.date<pd.Timestamp(when))
            for col in ['open','close','high','low']:
                d.loc[mask,'adj_'+col]/=ratio
    d.sort_values(['symbol','date'],inplace=True)
    parts=[]
    for symbol,g in d.groupby('symbol',sort=False,observed=True):
        g=g.copy().sort_values('date')
        close=g.adj_close
        g['r1']=close.pct_change(fill_method=None)
        g['mom5']=close.pct_change(5,fill_method=None)
        g['mom20']=close.pct_change(20,fill_method=None)
        g['vol20']=g.r1.rolling(20,min_periods=20).std()
        g['range5']=((g.adj_high-g.adj_low)/g.adj_close).rolling(5,min_periods=5).mean()
        lv=np.log1p(g.volume)
        g['volume_z20']=(lv-lv.rolling(20,min_periods=20).mean())/lv.rolling(20,min_periods=20).std().replace(0,np.nan)
        g['next_open']=g.adj_open.shift(-1)
        g['next_open_date']=g.date.shift(-1)
        for h in (1,3,5):
            g[f'end_date_{h}']=g.date.shift(-h)
            g[f'ret_{h}']=g.adj_close.shift(-h)/g.next_open-1
        parts.append(g)
    p=pd.concat(parts,ignore_index=True)
    q=p[p.symbol=='QQQ'][['date','mom20','vol20']+[f'ret_{h}' for h in (1,3,5)]].copy()
    q.rename(columns={'mom20':'qqq_mom20','vol20':'qqq_vol20',**{f'ret_{h}':f'qqq_ret_{h}' for h in (1,3,5)}},inplace=True)
    p=p.merge(q,on='date',how='left',validate='many_to_one')
    for h in (1,3,5):p[f'excess_{h}']=p[f'ret_{h}']-p[f'qqq_ret_{h}']
    assert p.date.max()<=pd.Timestamp('2024-12-31')
    return p

def hac(x,lags):
    x=np.asarray(x,dtype=float);x=x[np.isfinite(x)];n=len(x)
    if n<20:return {'mean':float(np.mean(x)) if n else np.nan,'se':np.nan,'t':np.nan,'p':np.nan,'n':n}
    mu=x.mean();u=x-mu
    v=np.dot(u,u)/n
    for k in range(1,min(lags,n-1)+1):v+=2*(1-k/(lags+1))*np.dot(u[k:],u[:-k])/n
    se=np.sqrt(max(v,0)/n)
    t=mu/se if se>0 else np.nan
    return {'mean':float(mu),'se':float(se),'t':float(t),'p':float(2*norm.sf(abs(t))) if np.isfinite(t) else np.nan,'n':n}

def bh(p):
    p=np.asarray(p,dtype=float);n=len(p);order=np.argsort(p);q=np.empty(n)
    q[order]=np.minimum.accumulate((p[order]*n/np.arange(1,n+1))[::-1])[::-1].clip(0,1)
    return q

def score(panel,out,spf_dates):
    scores=[];trades=[];regimes=[];subsets=[];symbol_subsets=[];spf=[];nonoverlap=[]
    rng=np.random.default_rng(RANDOM_SEED)
    group_map={'AMD':'HIGH_BETA','AVGO':'HIGH_BETA','NVDA':'HIGH_BETA','TSLA':'HIGH_BETA','AAPL':'MEGACAP','AMZN':'MEGACAP','GOOGL':'MEGACAP','META':'MEGACAP','MSFT':'MEGACAP','NFLX':'REST'}
    for year in (2022,2023,2024):
        for h in (1,3,5):
            train=panel[(panel.date.dt.year<year)&(panel.date.dt.year>=2020)&(panel.symbol!='QQQ')].copy()
            test=panel[(panel.date.dt.year==year)&(panel.symbol!='QQQ')].copy()
            train=train[(train[f'end_date_{h}'].dt.year<year)&train[f'end_date_{h}'].notna()]
            test=test[(test[f'end_date_{h}'].dt.year==year)&test[f'end_date_{h}'].notna()]
            train=train.dropna(subset=FEATURES+[f'excess_{h}'])
            test=test.dropna(subset=FEATURES+[f'excess_{h}'])
            assert (train.date.dt.year<year).all() and (train[f'end_date_{h}'].dt.year<year).all()
            assert (test.date.dt.year==year).all() and (test[f'end_date_{h}'].dt.year==year).all()
            if train.empty or test.empty:raise ValueError(f'Empty fold {year} {h}')
            test=test.sort_values(['date','symbol']).copy()
            for kind,cols in ABLATIONS.items():
                model=make_pipeline(StandardScaler(),Ridge(alpha=10.0,fit_intercept=True))
                model.fit(train[cols].to_numpy(),train[f'excess_{h}'].to_numpy())
                test['pred_'+kind]=model.predict(test[cols].to_numpy())
            test['risk_mom']=test.mom20/(test.vol20+1e-4)
            regime_cutoff=float(panel[(panel.symbol=='QQQ')&(panel.date.dt.year<year)&(panel.date.dt.year>=2020)].qqq_vol20.dropna().median())
            test['regime']=np.where(test.qqq_vol20>=regime_cutoff,'HIGH_QQQ_VOL','LOW_QQQ_VOL')
            test['group']=test.symbol.map(group_map)
            test['random_score']=rng.random(len(test))
            test['rev_score']=-test.mom5
            date_counts=test.groupby('date').symbol.transform('size')
            test=test[date_counts>=8].copy()
            baseline=test.groupby('date').agg(universe_excess=(f'excess_{h}','mean'),qqq_gross=(f'qqq_ret_{h}','first'),n_universe=('symbol','size'),regime=('regime','first')).reset_index()
            baseline['spf_next_session']=baseline.date.dt.strftime('%Y-%m-%d').isin(spf_dates).astype(int)
            selectors={'MOM20_TOP2':'mom20','REV5_TOP2':'rev_score','VOL_SCALED_MOM20_TOP2':'risk_mom','RIDGE_TOP2':'pred_full','RANDOM_TOP2_NEGATIVE_CONTROL':'random_score','RIDGE_PRICE_ONLY':'pred_price_only','RIDGE_RANGE_VOLUME_ONLY':'pred_range_volume_only'}
            for method,col in selectors.items():
                rank=test.groupby('date')[col].rank(method='first',ascending=False)
                selected=test[rank<=2].copy()
                chosen=selected.groupby('date').agg(gross=(f'ret_{h}','mean'),excess_vs_qqq=(f'excess_{h}','mean'),symbols=('symbol',lambda x:'|'.join(sorted(x)))).reset_index()
                chosen=chosen.merge(baseline,on='date',validate='one_to_one')
                chosen['year']=year;chosen['horizon']=h;chosen['method']=method
                chosen['date']=chosen.date.dt.strftime('%Y-%m-%d')
                chosen['excess_vs_equal_universe']=chosen.excess_vs_qqq-chosen.universe_excess
                chosen['net_5bps']=chosen.gross-.001;chosen['net_10bps']=chosen.gross-.002;chosen['net_25bps']=chosen.gross-.005
                trades.append(chosen)
            # Secondary symbol subsets, preregistered but NOT in primary FDR family.
            for method,col in [('MOM20_TOP2','mom20'),('RIDGE_TOP2','pred_full')]:
                sub=test[test.group.isin(['HIGH_BETA','MEGACAP'])].copy()
                sub['rank']=sub.groupby(['date','group'])[col].rank(method='first',ascending=False)
                selected=sub[sub['rank']<=2].groupby(['date','group'])[f'excess_{h}'].mean().rename('selected_excess')
                universe=sub.groupby(['date','group'])[f'excess_{h}'].mean().rename('group_excess')
                joined=pd.concat([selected,universe],axis=1).reset_index()
                joined['year']=year;joined['horizon']=h;joined['method']=method
                joined['excess_vs_group']=joined.selected_excess-joined.group_excess
                symbol_subsets.append(joined)
            print(f'fold={year} horizon={h} train_rows={len(train)} test_rows={len(test)} test_dates={test.date.nunique()}',flush=True)
    trades=pd.concat(trades,ignore_index=True)
    for (h,method),g in trades.groupby(['horizon','method']):
        d=g.sort_values('date')
        primary=hac(d.excess_vs_equal_universe,max(5,h));q=hac(d.excess_vs_qqq,max(5,h))
        scores.append({'horizon':h,'method':method,**{'primary_'+k:v for k,v in primary.items()},**{'vs_qqq_'+k:v for k,v in q.items()},'positive_years':int(sum(x.excess_vs_equal_universe.mean()>0 for _,x in g.groupby('year'))),'net_5bps_mean':float(g.net_5bps.mean()),'net_10bps_mean':float(g.net_10bps.mean()),'net_25bps_mean':float(g.net_25bps.mean())})
        for year,yg in g.groupby('year'):
            yy=hac(yg.excess_vs_equal_universe,max(5,h))
            regimes.append({'horizon':h,'method':method,'year':year,'n':len(yg),'mean_vs_equal':yy['mean'],'p_exploratory':yy['p']})
        for regime,rg in g.groupby('regime'):
            yy=hac(rg.excess_vs_equal_universe,max(5,h))
            subsets.append({'horizon':h,'method':method,'regime':regime,'n':len(rg),'mean_vs_equal':yy['mean'],'p_exploratory':yy['p']})
        for spf_status,sg in g.groupby('spf_next_session'):
            spf.append({'horizon':h,'method':method,'spf_next_session':spf_status,'n':len(sg),'mean_vs_equal':float(sg.excess_vs_equal_universe.mean())})
        if h>1:
            for year,yg in g.groupby('year'):
                yg=yg.sort_values('date').iloc[::h]
                nonoverlap.append({'horizon':h,'method':method,'year':year,'n':len(yg),'mean_vs_equal':float(yg.excess_vs_equal_universe.mean()),'mean_net_10bps':float(yg.net_10bps.mean())})
    scores=pd.DataFrame(scores)
    mask=scores.method.isin(['MOM20_TOP2','REV5_TOP2','VOL_SCALED_MOM20_TOP2','RIDGE_TOP2'])
    scores['q_primary_BH_12']=np.nan
    scores.loc[mask,'q_primary_BH_12']=bh(scores.loc[mask,'primary_p'].to_numpy())
    trades.to_csv(out/'DEV_TRADE_LEDGER.csv',index=False)
    scores.to_csv(out/'DEV_PRIMARY_SCORECARD.csv',index=False)
    pd.DataFrame(regimes).to_csv(out/'DEV_YEAR_FOLD_SCORECARD.csv',index=False)
    pd.DataFrame(subsets).to_csv(out/'DEV_REGIME_SCORECARD.csv',index=False)
    pd.concat(symbol_subsets,ignore_index=True).to_csv(out/'DEV_SYMBOL_SUBSETS.csv',index=False)
    pd.DataFrame(spf).to_csv(out/'DEV_SPF_CALENDAR_PLACEBO.csv',index=False)
    pd.DataFrame(nonoverlap).to_csv(out/'DEV_NONOVERLAP_SECONDARY.csv',index=False)
    return scores,trades

def main():
    a=argparse.ArgumentParser();a.add_argument('--master',required=True);a.add_argument('--out',required=True);a.add_argument('--prereg',required=True);a.add_argument('--cached-daily',action='store_true');args=a.parse_args()
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    prereg=Path(args.prereg).read_bytes();prereg_sha=hashlib.sha256(prereg).hexdigest()
    assert yaml.safe_load(prereg)['status']=='PREREGISTERED_BEFORE_RESULTS'
    with zipfile.ZipFile(args.master) as z:
        raw=z.read('10_STAGE28_EXTERNAL_DATA_RETRY/SPF_OFFICIAL_NEWS_RELEASE_DATES_2018_2026.csv').decode()
    # Date-only calendar, not macro values. Limit to 2020-2024; 2025+ dates never used.
    spf_release_dates=[pd.Timestamp(r.news_release_date) for r in pd.read_csv(io.StringIO(raw)).itertuples() if 2020<=int(r.year)<=2024]
    if args.cached_daily:
        daily=pd.read_csv(out/'DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv')
        receipts=pd.read_csv(out/'DEV_60_RAW_RECEIPTS.csv').to_dict('records')
        assert len(receipts)==60 and all(2020<=int(x['year'])<=2024 for x in receipts)
    else:
        daily,receipts=read_raw_dev_only(Path(args.master),out)
    # Map date-only SPF news dates to strictly FOLLOWING OBSERVED QQQ SESSION,
    # not pandas BDay (which would include exchange holidays).
    qqq_sessions=sorted(pd.to_datetime(daily.loc[daily.symbol=='QQQ','date'].unique()))
    spf_dates=set()
    for release in spf_release_dates:
        following=next((d for d in qqq_sessions if d>release),None)
        if following is not None:spf_dates.add(following.date().isoformat())
    panel=make_panel(daily)
    panel[['symbol','date']+FEATURES+['qqq_vol20']+[f'excess_{h}' for h in (1,3,5)]].to_csv(out/'DEV_FEATURE_LABEL_AUDIT.csv',index=False)
    scores,trades=score(panel,out,spf_dates)
    report={'experiment_id':'RIFT135-DEV-20261027-01','prereg_sha256':prereg_sha,'raw_months_verified':len(receipts),'raw_rows_verified':int(sum(x['rows'] for x in receipts)),'daily_rows':len(daily),'symbols':sorted(daily.symbol.unique().tolist()),'date_min':daily.date.min(),'date_max':daily.date.max(),'folds':[2022,2023,2024],'horizons':[1,3,5],'primary_tests':12,'primary_q_significant_count':int((scores.q_primary_BH_12<0.05).sum()),'trade_rows':len(trades),'scope':'DEV_ONLY_NOT_HOLDOUT','2025_plus_opened':False,'macro_for_model':False,'verified_cost_model':False,'go_live':False}
    (out/'DEV_EXECUTION_RECEIPT.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(json.dumps(report,indent=2,ensure_ascii=False));print(scores[['horizon','method','primary_mean','primary_p','q_primary_BH_12','positive_years','vs_qqq_mean']].to_string(index=False))

if __name__=='__main__':main()
