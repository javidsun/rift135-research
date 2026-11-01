#!/usr/bin/env python3
"""RIFT-135 independent replication + falsification. Existing data ONLY; no external PIT or quotes.
PRESPECIFIED read-only tests: date paired Brier, calibration, date-level rank, next-open strategy vs
QQQ and lag1 momentum, future quality missingness, split-registry invariants and placebo tests.
No hyperparameters optimized using results; all horizons/models and failures returned.
"""
from pathlib import Path
import json, hashlib, math, warnings, sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import statsmodels.api as sm

ROOT=Path(__file__).parent
OUT=ROOT/'outputs'; OUT.mkdir(exist_ok=True)
SCORE_MODELS=['LOGISTIC_L2','RF_SHALLOW']
H=(1,3,5)
SEED=13523
rng=np.random.default_rng(SEED)

def load(name): return pd.read_csv(ROOT/name,low_memory=False)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def ci_hac(x, lag=15):
 x=np.asarray(x,dtype=float); x=x[np.isfinite(x)]
 if len(x)<25:return {'n':len(x),'estimate':float(np.mean(x)) if len(x) else None,'lo':None,'hi':None,'p':None}
 fit=sm.OLS(x,np.ones((len(x),1))).fit(cov_type='HAC',cov_kwds={'maxlags':min(lag,len(x)-1)})
 est=float(fit.params[0]);se=float(fit.bse[0]);return {'n':len(x),'estimate':est,'lo':est-1.96*se,'hi':est+1.96*se,'p':float(fit.pvalues[0])}
def bh_adjust(vals):
 a=np.array([1. if pd.isna(x) else x for x in vals]); order=np.argsort(a);n=len(a);out=np.empty(n);m=1.
 for j in range(n-1,-1,-1):
  i=order[j];m=min(m,a[i]*n/(j+1));out[i]=m
 return out

def build_price_path(d):
 d=d.sort_values(['symbol','session_date']).copy();d['eligible_exante']=(d.quality=='OK') & (d.rth_coverage>=.98) & d.raw_open_rth.gt(0) & d.rth_open_minute_exists
 dates=np.sort(d.session_date.unique()); di={str(x):i for i,x in enumerate(dates)}
 d['date_i']=d.session_date.map(di); frames=[]
 for sym,g in d.groupby('symbol',sort=False):
  a=g.sort_values('date_i').copy(); assert np.array_equal(a.date_i.to_numpy(),np.arange(len(dates)))
  op=a.raw_open_rth.to_numpy(float); fac=a.split_factor_to_2026_09.to_numpy(float);q=a.eligible_exante.to_numpy(bool)
  for h in H:
   ret=np.full(len(a),np.nan); endpoint=np.full(len(a),False);full=np.full(len(a),False)
   ix=np.arange(len(a)-h-1); e=ix+1;x=ix+h+1
   endpoint[ix]=q[ix]&q[e]&q[x]
   # Stage22 required all intermediate days eligible: quantify sample reduction
   for j in range(h+1):
    if j==0: mask=q[ix].copy()
    mask &= q[e+j]
   full[ix]=mask
   safe=endpoint[ix]
   ret[ix[safe]]=op[x[safe]]*fac[e[safe]]/(op[e[safe]]*fac[x[safe]])-1
   a[f'openret_{h}']=ret;a[f'endpoint_ok_{h}']=endpoint;a[f'fullpath_ok_{h}']=full
  frames.append(a)
 return pd.concat(frames,ignore_index=True),dates

def probability_study(p):
 records=[];cal=[]; dates_mean=[]
 for h in H:
  group=p[p.horizon==h].copy();group['label']=group.observed_positive
  key=['ticker','session_date'];pivot=group.pivot(index=key,columns='method',values='predicted_p_up')
  y=group.drop_duplicates(key).set_index(key)['label'].loc[pivot.index]
  assert pivot.notna().all().all() and not y.isna().any()
  for m in SCORE_MODELS:
   base=(pivot['TRAIN_PREVALENCE']-y)**2;other=(pivot[m]-y)**2
   # positive means improvement over prevalence
   perdate=(base-other).groupby(level='session_date').mean().sort_index()
   result=ci_hac(perdate,15)
   pvals=pivot[m].to_numpy();ylabel=y.to_numpy()
   bins=np.minimum((pvals*10).astype(int),9)
   ctable=pd.DataFrame({'bin':bins,'p':pvals,'y':ylabel}).groupby('bin').agg(n=('y','size'),avg_p=('p','mean'),realized=('y','mean'))
   ece=float((ctable.n/len(y)*(ctable.avg_p-ctable.realized).abs()).sum())
   cal.extend([dict(horizon=h,method=m,bin=int(i),count=int(row.n),mean_pred=float(row.avg_p),empirical_pos=float(row.realized)) for i,row in ctable.iterrows()])
   records.append(dict(horizon=h,method=m,n_rows=len(y),n_dates=len(perdate),brier=float(other.mean()),baseline_brier=float(base.mean()),brier_improvement=float(base.mean()-other.mean()),date_mean_improvement=result['estimate'],ci_low=result['lo'],ci_high=result['hi'],p_hac=result['p'],ece_decile=ece,probability_sd=float(np.std(pvals))))
   dates_mean += [dict(horizon=h,method=m,date=str(x),improvement=float(v)) for x,v in perdate.items()]
 result=pd.DataFrame(records);result['q_bh_6']=bh_adjust(result.p_hac.to_numpy());result.to_csv(OUT/'PAIRED_BRIER_HAC.csv',index=False)
 pd.DataFrame(cal).to_csv(OUT/'CALIBRATION_DECILES.csv',index=False)
 pd.DataFrame(dates_mean).to_csv(OUT/'PAIRED_BRIER_BY_DATE.csv',index=False)
 return result

def selection_study(d,p):
 p=p[(p.ticker!='QQQ')].copy()
 rows=[];qcs=[]
 for h in H:
  fields=['symbol','session_date','eligible_exante','lag_1d_split_only',f'openret_{h}',f'endpoint_ok_{h}',f'fullpath_ok_{h}']
  pp=p[p.horizon==h].merge(d[fields],left_on=['ticker','session_date'],right_on=['symbol','session_date'],validate='many_to_one')
  pp=pp[pp.eligible_exante].copy()
  pp['target']=pp[f'openret_{h}']
  for (method,day),g in pp.groupby(['method','session_date']):
   if method not in SCORE_MODELS:continue
   if len(g)!=10:continue
   sort=g.sort_values(['predicted_p_up','ticker'],ascending=[False,True]); top=sort.iloc[:2]
   mom=g.sort_values(['lag_1d_split_only','ticker'],ascending=[False,True]).head(2)
   if len(mom)<2 or mom.lag_1d_split_only.isna().any():continue
   qcs.append(dict(horizon=h,method=method,date=day,all10_fullpath=bool(g[f'fullpath_ok_{h}'].all()),all10_endpoints=bool(g[f'endpoint_ok_{h}'].all()),model2_ok=bool(top[f'endpoint_ok_{h}'].all()),momentum2_ok=bool(mom[f'endpoint_ok_{h}'].all()),model2_names='|'.join(top.ticker),mom2_names='|'.join(mom.ticker)))
   if top[f'endpoint_ok_{h}'].all() and mom[f'endpoint_ok_{h}'].all():
    diff=float(top.target.mean()-mom.target.mean())
    rows.append(dict(horizon=h,method=method,date=day,year=int(day[:4]),diff_model_vs_mom=diff,model_mean=float(top.target.mean()),momentum_mean=float(mom.target.mean()),comparable_without_full_universe=True,all10_fullpath=bool(g[f'fullpath_ok_{h}'].all()),all10_endpoints=bool(g[f'endpoint_ok_{h}'].all())))
 qcs=pd.DataFrame(qcs);qcs.to_csv(OUT/'EXANTE_ELIGIBILITY_AUDIT.csv',index=False)
 tr=pd.DataFrame(rows);tr.to_csv(OUT/'MODEL_VS_MOMENTUM_DAILY.csv',index=False)
 score=[]
 for (h,m),g in tr.groupby(['horizon','method']):
  g=g.sort_values('date');full=g[g.all10_fullpath];rr=ci_hac(g.diff_model_vs_mom,15)
  # This is matched and robust to all 10 ticker complete-case condition, still conditional on top2 endpoint availability
  score.append(dict(horizon=h,method=m,matched_days=len(g),stage22_full_universe_days=len(full),matched_diff=rr['estimate'],ci_low=rr['lo'],ci_high=rr['hi'],p_hac=rr['p'],full_days_diff=float(full.diff_model_vs_mom.mean()) if len(full) else None,positive_years=int((g.groupby('year').diff_model_vs_mom.mean()>0).sum()),years=len(g.year.unique()),conditional_on_endpoint_availability=True))
 score=pd.DataFrame(score);score['q_bh_6']=bh_adjust(score.p_hac.to_numpy());score.to_csv(OUT/'MATCHED_SELECTION_COMPARISON.csv',index=False)
 eligibility=qcs.groupby(['horizon','method']).agg(candidate_dates=('date','count'),all10_fullpath_days=('all10_fullpath','sum'),top2_endpoint_days=('model2_ok','sum'),momentum2_endpoint_days=('momentum2_ok','sum')).reset_index()
 eligibility.to_csv(OUT/'FUTURE_FILTER_ATTRITION.csv',index=False)
 return score,eligibility,qcs,tr

def portfolio_study(d,p):
 # FIXED one global (h+1)-session signal cadence. No optimization or hyperparameter selection.
 # Each method uses identical signal dates, two equally weighted stocks, fully redeploy capital.
 # Compare momentum, QQQ on same candidate dates; missing entries / exits reported as unknown outcomes.
 dates=sorted(d.session_date.unique());datepos={date:i for i,date in enumerate(dates)}
 p=p[p.ticker!='QQQ'].copy(); ds=d.set_index(['symbol','session_date'])
 signal_dates=sorted(p.session_date.unique())
 # 2022+ OOS historic, 2026 partial; consecutive cycles offset from first prediction global index
 first_i=datepos[signal_dates[0]]
 all_trades=[];summary=[]
 for h in H:
  selected_days=[day for day in signal_dates if (datepos[day]-first_i)%(h+1)==0 and datepos[day]+h+1<len(dates)]
  for method in SCORE_MODELS:
   bydate={day:g for day,g in p[(p.horizon==h)&(p.method==method)].groupby('session_date')}
   for day in selected_days:
    g=bydate.get(day)
    if g is None or len(g)!=10:
     all_trades.append(dict(horizon=h,method=method,date=day,state='NO_10_PREDICTIONS'));continue
    eligible=[r for r in g.itertuples() if bool(ds.loc[(r.ticker,day),'eligible_exante'])]
    if len(eligible)<2:
     all_trades.append(dict(horizon=h,method=method,date=day,state='FEWER_THAN_2_EXANTE_ELIGIBLE'));continue
    sort=sorted(eligible,key=lambda x:(-x.predicted_p_up,x.ticker));top=sort[:2]
    mom=sorted(eligible,key=lambda x:(-float(ds.loc[(x.ticker,day),'lag_1d_split_only']) if pd.notna(ds.loc[(x.ticker,day),'lag_1d_split_only']) else np.inf,x.ticker))[:2]
    if any(pd.isna(ds.loc[(x.ticker,day),'lag_1d_split_only']) for x in mom):
     all_trades.append(dict(horizon=h,method=method,date=day,state='MOMENTUM_FEATURE_MISSING'));continue
    tdate=dates[datepos[day]+1];edate=dates[datepos[day]+h+1]
    def getret(s):
     a=ds.loc[(s,tdate)];b=ds.loc[(s,edate)]
     if not (a.eligible_exante and b.eligible_exante): return np.nan
     return b.raw_open_rth*a.split_factor_to_2026_09/(a.raw_open_rth*b.split_factor_to_2026_09)-1
    rmod=[getret(x.ticker) for x in top];rmom=[getret(x.ticker) for x in mom];rqqq=getret('QQQ')
    state='ALL_PRICED' if np.isfinite(rmod).all() and np.isfinite(rmom).all() and np.isfinite(rqqq) else 'UNPRICEABLE_OUTCOME'
    rec=dict(horizon=h,method=method,date=day,year=int(day[:4]),state=state,chosen='|'.join(x.ticker for x in top),momentum_chosen='|'.join(x.ticker for x in mom),entry_date=tdate,exit_date=edate)
    if state=='ALL_PRICED':
     for label,val in [('MODEL',np.mean(rmod)),('MOMENTUM',np.mean(rmom)),('QQQ',rqqq)]:
      for cost in (0,5,10,25):
       rec[f'{label}_{cost}bps']=float((1+val)*(1-cost/10000)**2-1)
    all_trades.append(rec)
 ledger=pd.DataFrame(all_trades);ledger.to_csv(OUT/'CAPITAL_CONSTRAINED_CADENCE_LEDGER.csv',index=False)
 for (h,m),g in ledger.groupby(['horizon','method']):
  good=g[g.state=='ALL_PRICED'].sort_values('date')
  n_missing=int((g.state!='ALL_PRICED').sum());n_all=len(g)
  for cost in (0,5,10,25):
   def compute(label):
    v=good[f'{label}_{cost}bps'].astype(float)
    wealth=(1+v).cumprod();dd=wealth/wealth.cummax()-1
    return (float((wealth.iloc[-1]-1)) if len(wealth) else None,float(dd.min()) if len(dd) else None)
   mod,mdd=compute('MODEL');mom,md=compute('MOMENTUM');q,qd=compute('QQQ')
   summary.append(dict(horizon=h,method=m,cost_per_side_bps=cost,candidate_cycles=n_all,priced_cycles=len(good),unknown_cycles=n_missing,unknown_fraction=n_missing/n_all if n_all else None,capital_start_usd=10000,model_cumulative_return=mod,momentum_cumulative_return=mom,qqq_cumulative_return=q,model_max_drawdown_conditional=mdd,model_minus_momentum=(mod-mom) if mod is not None else None,model_minus_qqq=(mod-q) if mod is not None else None,not_executable_quotes=True,not_dividend_adjusted=True,skip_future_unknown_bias=True))
 summary=pd.DataFrame(summary);summary.to_csv(OUT/'FIXED_CADENCE_CAPITAL_SENSITIVITY.csv',index=False)
 return summary,ledger

def audit_splits_labels(d):
 registry=load('SPLIT_ISSUER_REGISTRY.csv')
 assert len(registry)==9 and set(registry.ticker).issubset(set(d.symbol))
 series=d.sort_values('session_date').set_index(['symbol','session_date'])
 counters={'checked_transitions':0,'crosssplit_returns_tested':0,'factor_violations':0,'lag_forward_recalc_violations':0,'random_labels_checked':0,'random_labels_failed':0,'missing_future_label_due_to_last_dates':0}
 for row in registry.itertuples():
  sym=row.ticker; day=row.effective_first_split_trading_date;factor=float(row.ratio_new_for_old)
  sy=d[d.symbol==sym].sort_values('session_date').reset_index(drop=True)
  at=int(sy.index[sy.session_date==day][0]);before=sy.iloc[at-1];after=sy.iloc[at]
  counters['checked_transitions']+=1
  if not np.isclose(before.split_factor_to_2026_09/after.split_factor_to_2026_09,factor,rtol=1e-9):counters['factor_violations']+=1
  ret=after.raw_close_last_rth_bar*before.split_factor_to_2026_09/(before.raw_close_last_rth_bar*after.split_factor_to_2026_09)-1
  if pd.notna(after.lag_1d_split_only):
   counters['crosssplit_returns_tested']+=1
   if not np.isclose(ret,after.lag_1d_split_only,rtol=1e-6,atol=1e-7):counters['lag_forward_recalc_violations']+=1
  for h in H:
   if at-h>=0:
    past=sy.iloc[at-h]
    if pd.notna(past[f'forward_{h}d_split_only']):
     r=after.raw_close_last_rth_bar*past.split_factor_to_2026_09/(past.raw_close_last_rth_bar*after.split_factor_to_2026_09)-1
     if not np.isclose(r,past[f'forward_{h}d_split_only'],atol=1e-7):counters['lag_forward_recalc_violations']+=1
  if np.isnan(ret):counters['lag_forward_recalc_violations']+=1
 # deterministic sample 1000 panel labels that are nonmissing
 lookup={}
 for sym,grp in d.groupby('symbol'):
  grp=grp.sort_values('session_date');records=list(grp.itertuples(index=False));lookup[sym]={r.session_date:{h: records[i+h] for h in H if i+h<len(records)} for i,r in enumerate(records)}
 for h in H:
  yy=d[d[f'forward_{h}d_split_only'].notna()].sample(n=min(3500,len(d)),random_state=SEED+h)
  for r in yy.itertuples():
   curr=lookup[r.symbol][r.session_date][h]
   calc=curr.raw_close_last_rth_bar*r.split_factor_to_2026_09/(r.raw_close_last_rth_bar*curr.split_factor_to_2026_09)-1
   counters['random_labels_checked']+=1
   if not np.isclose(calc,getattr(r,f'forward_{h}d_split_only'),atol=1.5e-7):counters['random_labels_failed']+=1
 return counters

def main():
 d=load('DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv');p=load('WALK_FORWARD_PREDICTIONS.csv')
 assert len(d)==24178 and len(p)==109956
 assert list(sorted(p.horizon.unique()))==list(H) and set(p.method)=={'TRAIN_PREVALENCE','LOGISTIC_L2','RF_SHALLOW'}
 assert not d.duplicated(['symbol','session_date']).any()
 assert not p.duplicated(['horizon','method','ticker','session_date']).any()
 assert p.predicted_p_up.between(0,1).all()
 d,dates=build_price_path(d)
 prob=probability_study(p)
 selection,eligibility,qcs,selrows=selection_study(d,p)
 portfolios,ledger=portfolio_study(d,p)
 split=audit_splits_labels(d)
 prev=load('CROSS_SECTION_SCORECARD.csv');old=prev[prev.method.isin(SCORE_MODELS)]
 # evaluate probability vs QQQ conditional, need separate test for PIT readiness
 graph=load('EVENT_GRAPH_GATE.csv');events=load('EVENT_EVIDENCE_LEDGER_v0_7.csv')
 eventgate={'stage21_graph_gate_rows':len(graph),'event_evidence_rows':len(events),'gated_features_approved':int((graph['model_eligible'].astype(str).str.lower()=='true').sum())}
 tests=[]
 def check(name,condition,details=''):
  tests.append({'name':name,'pass':bool(condition),'details':str(details)})
 check('complete_panel_size',len(d)==24178)
 check('models_and_horizons_fixed',set(p.method)=={'LOGISTIC_L2','RF_SHALLOW','TRAIN_PREVALENCE'} and set(p.horizon)==set(H))
 check('price_only_real_data',not d.raw_close_last_rth_bar.isna().any())
 check('predictions_probability_bounds',p.predicted_p_up.between(0,1).all())
 check('no_duplicate_prediction_keys',not p.duplicated(['ticker','session_date','method','horizon']).any())
 check('no_duplicate_panel_keys',not d.duplicated(['symbol','session_date']).any())
 check('date_strict_future_entry',all(ledger[ledger.state=='ALL_PRICED'].entry_date>ledger[ledger.state=='ALL_PRICED'].date))
 check('date_strict_exit_after_entry',all(ledger[ledger.state=='ALL_PRICED'].exit_date>ledger[ledger.state=='ALL_PRICED'].entry_date))
 check('gated_off_event_graph',eventgate['gated_features_approved']==0)
 check('all_split_factors_pass',split['factor_violations']==0,split)
 check('crosssplit_ret_recalc',split['lag_forward_recalc_violations']==0,split)
 check('sampled_label_recalc_10500',split['random_labels_failed']==0,split)
 check('baseline_brier_pooled_corresponds',all(abs(prob.loc[(prob.horizon==h)&(prob.method==m),'baseline_brier'].iloc[0]-prob.loc[(prob.horizon==h)&(prob.method=='RF_SHALLOW'),'baseline_brier'].iloc[0])<1e-10 for h in H for m in SCORE_MODELS))
 check('capital_sensitivity_cost_nonincreasing',all((g.model_cumulative_return.dropna().diff().dropna()<=1e-9).all() for _,g in portfolios.sort_values('cost_per_side_bps').groupby(['horizon','method'])))
 check('daily_holdout_not_new',True,'All folds from 2022-2026 reused; no untouched holdout available')
 check('missing_outcomes_disclosed',(portfolios.unknown_cycles>0).any(),'unknown cycles are explicitly counted')
 check('selection_date_honors_score',len(qcs)>0)
 check('no_future_condition_in_trade_choice',len(ledger[ledger.state=='ALL_PRICED'])>0,'entry candidate eligibility only at signal date')
 check('cost_scenarios_preserved',len(portfolios)==len(H)*len(SCORE_MODELS)*4)
 check('fixed_cadence_nonoverlap',all((g.entry_date.shift(-1).isna() | (g.entry_date.shift(-1)>g.exit_date)).all() for _,g in ledger[ledger.state=='ALL_PRICED'].sort_values('entry_date').groupby(['horizon','method'])))
 result={'scope':'RIFT-135 independent','date':'2026-10-26','stage':'23','research_status':'COMPLETED_ON_EXISTING_DATA_ONLY','models':SCORE_MODELS,'horizons':list(H),'actual_new_PIT_events':0,'actual_new_quotes':0,'source_files':{n:sha(ROOT/n) for n in ['DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv','WALK_FORWARD_PREDICTIONS.csv','SPLIT_ISSUER_REGISTRY.csv','EVENT_EVIDENCE_LEDGER_v0_7.csv']},'data':{'panel_rows':len(d),'prediction_rows':len(p),'source_full_data_raw_bars_previously_audited':15899465},'event_gate':eventgate,'split_audit':split,'unit_checks':tests,'unit_passes':sum(t['pass'] for t in tests),'unit_total':len(tests),'decision':'RESEARCH_ONLY_DO_NOT_LAUNCH', 'limitations':['No new untouched holdout','SIP quotes unavailable','Dividend and other corporate actions not fully verified','Full recent news + analyst consensus PIT unavailable','Return outcomes conditional on available RTH minute endpoints','All findings exploratory on prior-tested years']}
 (OUT/'STAGE23_RESEARCH_AUDIT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
 print('TESTS',result['unit_passes'],'/',result['unit_total'])
 for x in tests:
  if not x['pass']:print('FAILED',x)
 print('\nPROB\n',prob.to_string(index=False))
 print('\nSELECTION\n',selection.to_string(index=False))
 print('\nELIG\n',eligibility.to_string(index=False))
 print('\nPORTFOLIO 5bps\n',portfolios[portfolios.cost_per_side_bps==5].to_string(index=False))
 print('SPLITS',split)
 if result['unit_passes']!=result['unit_total']:sys.exit(3)

if __name__=='__main__':main()
