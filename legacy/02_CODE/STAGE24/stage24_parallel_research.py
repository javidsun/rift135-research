#!/usr/bin/env python3
"""RIFT-135 stage 24: real-data technical mathematical ablation; fundamentals gated independently.
Use only close-time causal inputs, 5-session train embargo, do not choose inference rows with future labels.
Results exploratory: 2022-2026 previously inspected; no genuine untouched holdout; SIP split-only prices.
"""
from pathlib import Path
import argparse, json, hashlib, math
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.metrics import brier_score_loss, log_loss
import statsmodels.api as sm

HORIZONS=(1,3,5)
PRESET_C=.1
BASE_FEATS=['lag_1d_split_only','lag_3d_split_only','lag_5d_split_only','rth_range_pct','log1p_rth_volume','qqq_lag_1d_split_only']
TECH_FEATS=BASE_FEATS+['mom10','mom20','mom60','rev2','vol5','vol20','rsi14','macd_hist','boll_z20','close_ema10_dev','volume_z20','range_z20','day_body','close_breakout20','close_breakdown20','gap_open','qqq_mom20','qqq_vol20']
KERNEL_FEATS=TECH_FEATS+['priceflow_exponential','priceflow_delayed','priceflow_mixed','priceflow_flat']
MATH_FEATS=KERNEL_FEATS+['mom5_x_vol20','rev2_x_high_vol','volume_x_body','momentum_x_market','momentum_zscore','trend_switch','risk_adjusted_mom5']
MODELS={'PREVALENCE':[], 'PRICE_L2':BASE_FEATS,'TECHNICAL_L2':TECH_FEATS,'MATH_KERNEL_L2':KERNEL_FEATS,'TECH_REGIME_L2':MATH_FEATS}

def _indicators(d):
    d=d.sort_values(['symbol','session_date']).copy()
    d['close']=d['split_only_close_ref_2026_09'].astype(float)
    d['open_split']=d['raw_open_rth']/d['split_factor_to_2026_09']
    g=d.groupby('symbol',sort=False,group_keys=False)
    d['lag_1d_split_only']=g['close'].pct_change(fill_method=None)
    for n in (3,5,10,20,60):d[f'mom{n}']=g['close'].pct_change(n,fill_method=None)
    d['log1p_rth_volume']=np.log1p(d['rth_volume'])
    d['rev2']=-d['mom3']+d['lag_1d_split_only'] # reversal of returns for t-2, t-1
    for n in (5,20): d[f'vol{n}']=g['lag_1d_split_only'].transform(lambda x:x.rolling(n,min_periods=n).std())
    delta=d['lag_1d_split_only'].clip(-.5,.5)
    d['up']=delta.clip(lower=0)
    d['dn']=(-delta).clip(lower=0)
    avgup=d.groupby('symbol',sort=False)['up'].transform(lambda x:x.ewm(alpha=1/14,adjust=False,min_periods=14).mean())
    avgdn=d.groupby('symbol',sort=False)['dn'].transform(lambda x:x.ewm(alpha=1/14,adjust=False,min_periods=14).mean())
    d['rsi14']=100*avgup/(avgup+avgdn).replace(0,np.nan)-50
    e12=g['close'].transform(lambda x:x.ewm(span=12,adjust=False,min_periods=26).mean())
    e26=g['close'].transform(lambda x:x.ewm(span=26,adjust=False,min_periods=26).mean())
    macd=(e12-e26)/d['close']
    sig=macd.groupby(d['symbol']).transform(lambda x:x.ewm(span=9,adjust=False,min_periods=9).mean())
    d['macd_hist']=macd-sig
    mean20=g['close'].transform(lambda x:x.rolling(20,min_periods=20).mean())
    std20=g['close'].transform(lambda x:x.rolling(20,min_periods=20).std())
    d['boll_z20']=(d['close']-mean20)/std20.replace(0,np.nan)
    ema10=g['close'].transform(lambda x:x.ewm(span=10,adjust=False,min_periods=10).mean())
    d['close_ema10_dev']=d['close']/ema10-1
    logvol=np.log1p(d['rth_volume'])
    vm=logvol.groupby(d.symbol).transform(lambda x:x.rolling(20,min_periods=20).mean())
    vs=logvol.groupby(d.symbol).transform(lambda x:x.rolling(20,min_periods=20).std())
    d['volume_z20']=(logvol-vm)/vs.replace(0,np.nan)
    rm=d.groupby('symbol',sort=False)['rth_range_pct'].transform(lambda x:x.rolling(20,min_periods=20).mean())
    rs=d.groupby('symbol',sort=False)['rth_range_pct'].transform(lambda x:x.rolling(20,min_periods=20).std())
    d['range_z20']=(d['rth_range_pct']-rm)/rs.replace(0,np.nan)
    d['day_body']=d['close']/d['open_split']-1
    prev_high=g['close'].transform(lambda x:x.shift(1).rolling(20,min_periods=20).max())
    prev_low=g['close'].transform(lambda x:x.shift(1).rolling(20,min_periods=20).min())
    d['close_breakout20']=d['close']/prev_high-1
    d['close_breakdown20']=d['close']/prev_low-1
    prevclose=g['close'].shift(1)
    d['gap_open']=d['open_split']/prevclose-1
    qq=d.loc[d.symbol=='QQQ',['session_date','lag_1d_split_only','mom20','vol20']].set_index('session_date')
    for a,b in [('lag_1d_split_only','qqq_lag_1d_split_only'),('mom20','qqq_mom20'),('vol20','qqq_vol20')]:d[b]=d.session_date.map(qq[a])
    # AEF-T mathematical kernel adapted solely to observed price/volume shocks.
    # NOT a news kernel: no fabricated sentiment, contract or analyst forecasts.
    q=(d['lag_1d_split_only']/(d['vol20']+1e-4)).clip(-3,3)*(1+d['volume_z20'].clip(-.9,3).clip(lower=0))
    qq=q.groupby(d['symbol'])
    lag=[qq.shift(k) for k in range(5)]
    imm=np.array([np.exp(-.8*k) for k in range(5)])
    slow=np.array([k/2*np.exp(1-k/2) for k in range(5)])
    d['priceflow_exponential']=sum(w*a for w,a in zip(imm,lag))/imm.sum()
    d['priceflow_delayed']=sum(w*a for w,a in zip(slow,lag))/slow.sum()
    d['priceflow_flat']=sum(lag)/5
    d['priceflow_mixed']=(d['priceflow_exponential']-d['priceflow_delayed'])/2
    d['mom5_x_vol20']=d.mom5*d.vol20
    d['rev2_x_high_vol']=d.rev2*(d.vol5>d.vol20).astype(float)
    d['volume_x_body']=d.volume_z20*d.day_body
    d['momentum_x_market']=d.mom5*d.qqq_mom20
    d['momentum_zscore']=d.mom5/d.vol20.replace(0,np.nan)
    d['trend_switch']=np.sign(d.mom5)*np.sign(d.qqq_mom20)
    d['risk_adjusted_mom5']=d.mom5/(d.vol5+1e-4)
    d.replace([np.inf,-np.inf],np.nan,inplace=True)
    return d

def make(d):
    d=_indicators(d)
    dates=sorted(d.session_date.unique());indices={v:i for i,v in enumerate(dates)}
    d['day_idx']=d.session_date.map(indices)
    d['year']=d.session_date.str[:4].astype(int)
    d['exante_eligible']=(d.quality=='OK') & d.rth_open_minute_exists & d.rth_last_minute_exists & (d['expected_rth_minutes']>0)
    # Indicator warmup (60 days) and current-day integrity; eligibility cannot depend on forward labels.
    d['exante_eligible'] &= d[TECH_FEATS].notna().all(axis=1)
    return d, dates

def walkforward(d, dates):
    out=[];folds=[]
    for horizon in HORIZONS:
        col=f'forward_{horizon}d_split_only'
        for year in range(2022,2027):
            first=min((i for i,dt in enumerate(dates) if dt.startswith(str(year))),default=None)
            if first is None:continue
            tr=d[(d.day_idx<first-5)&d.exante_eligible&d[col].notna()].copy()
            te=d[(d.year==year)&d.exante_eligible].copy()
            if len(tr)<1000 or len(te)==0:continue
            y=(tr[col]>0).astype(int)
            for model,feats in MODELS.items():
                if model=='PREVALENCE':p=np.full(len(te),float(y.mean()))
                else:
                    X=tr[feats].to_numpy(dtype=float)
                    XT=te[feats].to_numpy(dtype=float)
                    clf=make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=PRESET_C,max_iter=500,random_state=23))
                    clf.fit(X,y)
                    p=clf.predict_proba(XT)[:,1]
                part=te[['symbol','session_date','year','day_idx','quality','raw_open_rth', 'rth_coverage',col]].copy()
                part['horizon']=horizon;part['method']=model;part['prob']=p
                part['label_known']=part[col].notna()
                part['y']=np.where(part['label_known'],(part[col]>0).astype(float),np.nan)
                part['fwd_return']=part[col]
                out.append(part[['symbol','session_date','year','day_idx','horizon','method','prob','label_known','y','fwd_return','rth_coverage']])
                known=part[part.label_known]
                folds.append({'horizon':horizon,'year':year,'model':model,'train_n':len(tr),'inference_n':len(te),'labeled_n':len(known),'unknown_n':len(te)-len(known),'brier':float(np.mean((known.prob-known.y)**2)),'logloss':float(log_loss(known.y,known.prob,labels=[0,1]))})
            print('done',horizon,year,'inference',len(te),'train',len(tr),flush=True)
    return pd.concat(out,ignore_index=True),pd.DataFrame(folds)

def hac_mean(x,lags=5):
    x=np.asarray(x,float);x=x[np.isfinite(x)]
    if len(x)<25:return {'mean':float(np.mean(x)) if len(x) else None,'p':None,'lo':None,'hi':None,'n':len(x)}
    z=sm.OLS(x,np.ones((len(x),1))).fit(cov_type='HAC',cov_kwds={'maxlags':lags})
    b=float(z.params[0]);se=float(z.bse[0]);return {'mean':b,'p':float(z.pvalues[0]),'lo':b-1.96*se,'hi':b+1.96*se,'n':len(x)}

def eval_results(p):
    score=[];selection=[];paired=[]
    for h in HORIZONS:
        s=p[p.horizon==h]
        for mod in MODELS:
            w=s[s.method==mod];k=w[w.label_known]
            score.append({'horizon':h,'method':mod,'prediction_n':len(w),'priced_n':len(k),'unknown_n':len(w)-len(k),
             'brier':float(np.mean((k.prob-k.y)**2)),'logloss':float(log_loss(k.y,k.prob,labels=[0,1]))})
        for a,b in [('TECHNICAL_L2','PREVALENCE'),('TECHNICAL_L2','PRICE_L2'),('MATH_KERNEL_L2','TECHNICAL_L2'),('MATH_KERNEL_L2','PRICE_L2'),('TECH_REGIME_L2','PRICE_L2'),('TECH_REGIME_L2','MATH_KERNEL_L2')]:
            sub=s[s.method.isin([a,b])].pivot(index=['session_date','symbol'],columns='method',values=['prob','y']).dropna()
            y=sub['y'][a]
            diff=(sub['prob'][a]-y)**2-(sub['prob'][b]-y)**2
            per_date=diff.groupby(level=0).mean()
            stat=hac_mean(per_date.values,h+5)
            paired.append({'horizon':h,'candidate':a,'benchmark':b,'obs_n':len(diff),'date_n':len(per_date),'mean_brier_delta_candidate_minus_benchmark':stat['mean'],'p_hac_exploratory':stat['p'],'ci_low':stat['lo'],'ci_high':stat['hi']})
        # All inference signals selected ex ante; no label observation filtering used to select top2.
        stocks=s[s.symbol!='QQQ']
        dates=stocks.session_date.unique()
        # Pure causal technical rankings computed from predictor scores. Tie baseline prevalence is not meaningful top2.
        for mod in ['PRICE_L2','TECHNICAL_L2','MATH_KERNEL_L2','TECH_REGIME_L2']:
            mm=stocks[stocks.method==mod].sort_values(['session_date','prob','symbol'],ascending=[True,False,True])
            top=mm.groupby('session_date',sort=False).head(2)
            q=s[(s.method==mod)&(s.symbol=='QQQ')][['session_date','fwd_return']].rename(columns={'fwd_return':'benchmark_return'})
            agg=top.groupby('session_date').agg(n_selected=('symbol','size'),priced=('label_known','sum'),selected_return=('fwd_return','mean')).reset_index().merge(q,on='session_date',how='left')
            agg['horizon']=h;agg['method']=mod
            agg['all_priced']=agg.n_selected.eq(2)&agg.priced.eq(2)&agg.benchmark_return.notna()
            agg['gross_excess']=np.where(agg.all_priced,agg.selected_return-agg.benchmark_return,np.nan)
            selection.append(agg)
    return pd.DataFrame(score),pd.DataFrame(paired),pd.concat(selection,ignore_index=True)

def math_tests():
    # AEF event-measure kernel must use only events released at or before cutoff.
    from datetime import datetime,timezone
    def kernel(d,a=.7,b=-.3,lmb=.8,tau=2):
        assert d>=0 and lmb>0 and tau>0
        return a*np.exp(-lmb*d)+b*d/tau*np.exp(1-d/tau)
    def memory(events, cutoff):
        return sum(weight*kernel(cutoff-ts) for ts,weight in events if 0<=cutoff-ts<=5)
    events=[(-6,100),(-1,2),(0,1),(1,1e9)]
    assert np.isclose(memory(events,0),2*kernel(1)+kernel(0))
    assert np.isclose(kernel(0),.7)
    assert np.isclose(kernel(2),.7*np.exp(-1.6)-.3)
    assert all(np.isfinite(kernel(x)) for x in np.arange(0,5,.1))
    # Scale-gate identifiability: scale cannot be independently interpreted.
    H=memory(events,0);assert np.isclose(H*1.2,(H*3)*(1.2/3))
    return 5

def main():
    pa=argparse.ArgumentParser();pa.add_argument('--input',required=True);pa.add_argument('--out',required=True)
    args=pa.parse_args();out=Path(args.out);out.mkdir(exist_ok=True,parents=True)
    inp=Path(args.input)
    d=pd.read_csv(inp)
    assert len(d)==24178 and len(d.symbol.unique())==11
    d,dates=make(d)
    # Confirm no future label enters feature matrix.
    assert not any('forward' in n or 'label' in n for n in MATH_FEATS)
    assert (d.groupby('symbol')['session_date'].apply(lambda s:s.is_monotonic_increasing)).all()
    tests=math_tests()
    print('panel',len(d),'exante',int(d.exante_eligible.sum()), 'math_tests',tests,flush=True)
    x,folds=walkforward(d,dates)
    scores,paired,selected=eval_results(x)
    # Sensitivity: no missing future label row was dropped from inference universe.
    assert len(x[x.method=='PRICE_L2'])==len(x[x.method=='TECHNICAL_L2'])==len(x[x.method=='MATH_KERNEL_L2'])==len(x[x.method=='TECH_REGIME_L2'])
    assert x.groupby(['session_date','horizon','method']).symbol.nunique().max()<=11
    assert x[~x.label_known].shape[0]>0
    # Paired comparisons on same symbol-date => no reweighting by different outcome coverage.
    assert len(paired)==18
    x.to_csv(out/'EXANTE_TECHNICAL_OOS_PREDICTIONS.csv',index=False)
    folds.to_csv(out/'CHRONOLOGICAL_FOLD_SCORECARD.csv',index=False)
    scores.to_csv(out/'GLOBAL_BRIER_SCORECARD.csv',index=False)
    paired.to_csv(out/'PAIRED_BRIER_HAC.csv',index=False)
    selected.to_csv(out/'EXANTE_TOP2_VS_QQQ_DAILY.csv',index=False)
    subset=d[['symbol','session_date','exante_eligible']+MATH_FEATS]
    subset.to_csv(out/'CAUSAL_TECHNICAL_FEATURES_2018_2026.csv',index=False)
    results=[]
    for (h,m),grp in selected.groupby(['horizon','method']):
        priced=grp[grp.all_priced]
        stat=hac_mean(priced.gross_excess.values,lags=h+5)
        results.append({'horizon':h,'method':m,'signal_dates':len(grp),'priced_dates':len(priced),'unknown_dates':len(grp)-len(priced),'mean_top2_gross_excess_vs_qqq':stat['mean'],'ci_low':stat['lo'],'ci_high':stat['hi'],'p_hac':stat['p'],'costs_applied':False})
    pd.DataFrame(results).to_csv(out/'TOP2_SELECTION_SCORECARD.csv',index=False)
    receipt={'status':'EXPLORATORY_NO_FRESH_HOLDOUT','input_sha256':hashlib.sha256(inp.read_bytes()).hexdigest(),
        'rows':len(d),'symbols':11,'exante_panel_rows':int(d.exante_eligible.sum()),'inference_rows':len(x),
        'math_tests_passed':tests,'constraints':['real Alpaca SIP split-only prices','no dividends/spreads','previously examined 2022-2026','no PIT-approved fundamental data','no future label filter for inference'],
        'feature_columns':MATH_FEATS,'models':list(MODELS),'timestamp_policy':'after session close; next session price execution NOT demonstrated'}
    (out/'RESEARCH_RECEIPT.json').write_text(json.dumps(receipt,indent=2))
    print('\nGLOBAL SCORES\n',scores.to_string(index=False),flush=True)
    print('\nPAIRED\n',paired.to_string(index=False),flush=True)
    print('\nSELECTION\n',pd.DataFrame(results).to_string(index=False),flush=True)
if __name__=='__main__':main()
