#!/usr/bin/env python3
"""RIFT-135 Stage22: frozen cross-sectional stock-selection falsification diagnostic.
Existing predictions only; NOT a fresh holdout. Never claim executable quotes or causal alpha.
Prior day's after-close signal -> next-session first RTH bar -> +h sessions first RTH bar.
On each date selection uses CURRENT information only. The *whole date* is discarded if
ANY of the 10 stock outcomes fail future path quality; never select stocks using future availability.
This remains a conditional complete-case diagnostic, not a live tradable rule.
"""
import argparse, zipfile, io, os, math, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.api as sm

PANEL='08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv'
PRED='08_DERIVED/WALK_FORWARD_PREDICTIONS.csv'
HORIZONS=(1,3,5)
METHODS=('TRAIN_PREVALENCE','LOGISTIC_L2','RF_SHALLOW')
COST_BPS=5  # per side, only an assumed cost and not market impact
TOP_K=2
MIN_ELIGIBLE=10
MIN_COVERAGE=0.98

def hash_file(p):
 hasher=hashlib.sha256()
 with open(p,'rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):hasher.update(chunk)
 return hasher.hexdigest()

def inputs(master):
 with zipfile.ZipFile(master) as z:
  d=pd.read_csv(z.open(PANEL),low_memory=False)
  p=pd.read_csv(z.open(PRED),low_memory=False)
 return d,p

def build_execution_panel(d):
 required={'symbol','session_date','raw_open_rth','split_factor_to_2026_09',
 'quality','rth_open_minute_exists','rth_coverage','lag_1d_split_only'}
 assert required.issubset(d.columns)
 assert not d.duplicated(['symbol','session_date']).any()
 d=d.copy();d['session_date']=pd.to_datetime(d.session_date)
 d=d.sort_values(['symbol','session_date']);d['quality_endpoint']=(d.quality=='OK') & (d.rth_open_minute_exists.astype(str).str.lower()=='true') & (d.rth_coverage>=MIN_COVERAGE) & (d.raw_open_rth>0) & (d.split_factor_to_2026_09>0)
 # Important future status used only for outcome diagnostic eligibility, not as a feature.
 universe=sorted(d.session_date.unique())
 t_to_id={t:i for i,t in enumerate(universe)}
 d['session_index']=d.session_date.map(t_to_id)
 # strict all-intermediate endpoint check for each horizon
 for h in HORIZONS:
  out=[]
  for ticker,g in d.groupby('symbol',sort=False):
   gg=g.sort_values('session_index').copy()
   date_ix=gg.session_index.to_numpy()
   valid=gg.quality_endpoint.to_numpy(dtype=bool)
   raw=gg.raw_open_rth.to_numpy(dtype=float)
   sf=gg.split_factor_to_2026_09.to_numpy(dtype=float)
   # every symbol row has one record for every market date
   assert np.array_equal(np.diff(date_ix),np.ones(len(date_ix)-1,dtype=int))
   n=len(gg); ret=np.full(n,np.nan)
   ok=np.full(n,False)
   for i in range(n-h-1):
    entry=i+1;exit=entry+h
    if valid[i] and valid[entry:exit+1].all():
     ret[i]=raw[exit]*sf[entry]/(raw[entry]*sf[exit])-1
     ok[i]=True
   gg[f'open_to_open_{h}d']=ret
   gg[f'path_ok_{h}d']=ok
   out.append(gg)
  merged=pd.concat(out,ignore_index=True)
  d=d.merge(merged[['symbol','session_date',f'open_to_open_{h}d',f'path_ok_{h}d']],on=['symbol','session_date'],validate='one_to_one')
 return d

def hac_ci(x,lag):
 x=np.asarray(x,dtype=float);x=x[np.isfinite(x)]
 if len(x)<20:return dict(n=len(x),mean=float(np.mean(x)) if len(x) else None,se=None,p_two_sided=None,ci95_low=None,ci95_high=None)
 fit=sm.OLS(x,np.ones((len(x),1))).fit(cov_type='HAC',cov_kwds={'maxlags':lag})
 v=float(fit.params[0]);s=float(fit.bse[0])
 return dict(n=len(x),mean=v,se=s,p_two_sided=float(fit.pvalues[0]),ci95_low=v-1.96*s,ci95_high=v+1.96*s)

def run(master,out):
 out=Path(out);out.mkdir(exist_ok=True,parents=True)
 d,p=inputs(master);assert len(d)==24178 and len(p)==109956
 d=build_execution_panel(d)
 # Audit: no contemporaneous quote, first RTH minute is proxy; no dividend
 p['session_date']=pd.to_datetime(p.session_date)
 assert set(p.method)==set(METHODS)
 assert not p.duplicated(['horizon','method','ticker','session_date']).any()
 raw_rows=[]
 for h in HORIZONS:
  match=d[['symbol','session_date',f'open_to_open_{h}d',f'path_ok_{h}d','lag_1d_split_only','quality_endpoint']]
  mp=p[p.horizon==h].merge(match,left_on=['ticker','session_date'],right_on=['symbol','session_date'],validate='many_to_one')
  assert len(mp)==len(p[p.horizon==h])
  mp=mp[(mp.ticker!='QQQ')&(mp.quality_endpoint)].copy()
  mp['entry_return']=mp[f'open_to_open_{h}d']
  # historical model p supplied before choice; no decisions informed by future outcome
  for (method,day),g in mp.groupby(['method','session_date'],sort=True):
   if len(g)<MIN_ELIGIBLE:continue
   # Same ten-name universe; future path-quality gates applied to the entire DATE,
   # never used to pick which ticker has a higher score.
   assert len(g)==10
   if not g[f'path_ok_{h}d'].all(): continue
   g=g.sort_values(['predicted_p_up','ticker'],ascending=[False,True])
   top=g.head(TOP_K)
   ew=g.entry_return.mean()
   model=top.entry_return.mean()
   momentum=g.sort_values(['lag_1d_split_only','ticker'],ascending=[False,True]).head(TOP_K)
   if momentum.lag_1d_split_only.isna().any(): continue
   mom=momentum.entry_return.mean()
   # daily tranche assumptions: each signal-date launch is an independent h-day sleeve;
   # no realized capital budgeting for overlapping sleeves.
   net=lambda gross:(1+gross)*(1-COST_BPS/1e4)**2-1
   raw_rows.append(dict(horizon=h,method=method,signal_date=day.date().isoformat(),year=day.year,
     n_eligible=len(g),selected='|'.join(top.ticker),n_top=TOP_K,
     top2_gross=float(model),universe_gross=float(ew),momentum2_gross=float(mom),
     top2_net_5bps=float(net(model)),universe_net_5bps=float(net(ew)),momentum2_net_5bps=float(net(mom)),
     top2_minus_universe=float(net(model)-net(ew)),top2_minus_momentum=float(net(model)-net(mom))))
 df=pd.DataFrame(raw_rows)
 df.to_csv(out/'CROSS_SECTION_DAILY.csv',index=False)
 score=[]
 for (h,method),g in df.groupby(['horizon','method'],sort=True):
  g=g.sort_values('signal_date')
  # HAC handles modest serial dependence, horizon overlap, weekly regimes only approximately;
  # no multiplicity adjustment across h/m: exploratory.
  d_un=hac_ci(g.top2_minus_universe,max(h+5,10))
  d_mo=hac_ci(g.top2_minus_momentum,max(h+5,10))
  d_abs=hac_ci(g.top2_net_5bps,max(h+5,10))
  y=[dict(year=int(year),mean_excess=float(v.top2_minus_universe.mean()),n=int(len(v))) for year,v in g.groupby('year')]
  score.append(dict(horizon=int(h),method=method,days=len(g),top2_net_5bps_mean=float(g.top2_net_5bps.mean()),
    full_universe_net_5bps_mean=float(g.universe_net_5bps.mean()),
    top2_vs_universe=d_un['mean'],ci95_lo=d_un['ci95_low'],ci95_hi=d_un['ci95_high'],p_exploratory=d_un['p_two_sided'],
    top2_vs_momentum=d_mo['mean'],mom_ci95_lo=d_mo['ci95_low'],mom_ci95_hi=d_mo['ci95_high'],
    positive_years=int(sum(x['mean_excess']>0 for x in y)),years=int(len(y)),
    by_year=json.dumps(y,separators=(',',':')),no_new_holdout=True,uses_future_quality_for_sample=True,
    per_side_assumed_cost_bps=COST_BPS))
 sd=pd.DataFrame(score);sd.to_csv(out/'CROSS_SECTION_SCORECARD.csv',index=False)
 # Probability->realized open-return monotonicity without quantile search: one slope / ticker-day demeaned
 slope=[]
 for h in HORIZONS:
  g=p[p.horizon==h].merge(d[['symbol','session_date',f'open_to_open_{h}d',f'path_ok_{h}d']],left_on=['ticker','session_date'],right_on=['symbol','session_date'],validate='many_to_one')
  g=g[(g.ticker!='QQQ') & (g.quality_endpoint if 'quality_endpoint' in g.columns else True) & g[f'path_ok_{h}d']]
  for method,gg in g.groupby('method'):
   # within-day slope / Pearson corr where probability varies within day
   gg=gg.copy();gg['y']=gg[f'open_to_open_{h}d']
   gg['x_c']=gg.predicted_p_up-gg.groupby('session_date').predicted_p_up.transform('mean')
   gg['y_c']=gg.y-gg.groupby('session_date').y.transform('mean')
   valid=gg.x_c.abs()>1e-12
   corr=float(gg.loc[valid,['x_c','y_c']].corr().iloc[0,1]) if valid.sum()>10 else float('nan')
   slope.append(dict(horizon=h,method=method,rows=int(len(gg)),nonconstant_rows=int(valid.sum()),within_day_pearson_corr=corr))
 pd.DataFrame(slope).to_csv(out/'CROSS_SECTION_RANK_DIAGNOSTICS.csv',index=False)
 summ={'schema_version':'stage22.1','source_master_sha256':hash_file(master),
 'inputs':{'panel_rows':len(d),'existing_pred_rows':len(p),'methods':list(METHODS),'horizons':list(HORIZONS)},
 'predefined_method':'top2 daily vs same-day universe equal-weight and lag1 momentum top2; no threshold tuning',
 'estimated_cost_bps_per_side':COST_BPS,
 'diagnostics':{'tranche_days':len(df),'scorecard_rows':len(score),'one_sided_selection_sensitivity':'horizon overlap, no portfolio cash constraints',
  'cross_section_future_quality_selection':'NO: all 10 tickers picked by ex-ante scores before whole-day complete-case outcome gate',
  'multiple_tests':'3 horizons x 3 methods, exploratory p-values only',
  'holdout':'REUSED_EXPOSED_2022_2026',
  'corporate_actions':'SPLIT_ONLY; DIVIDEND_MISSING',
  'quotes':'NO', 'risk_adjusted_alpha':'NOT_ESTABLISHED'},
 'gate':'NOT_PROVEN' }
 (out/'STAGE22_AUDIT.json').write_text(json.dumps(summ,indent=2,ensure_ascii=False))
 print(sd.to_string(index=False,columns=['horizon','method','days','top2_vs_universe','ci95_lo','ci95_hi','p_exploratory','top2_vs_momentum','positive_years','years']))
 print('Rows',len(df),'source',len(d),len(p))
 return sd

if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--master',required=True);a.add_argument('--out',required=True);v=a.parse_args();run(v.master,v.out)
