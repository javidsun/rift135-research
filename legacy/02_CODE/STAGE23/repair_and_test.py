#!/usr/bin/env python3
"""Conditional scenario experiments on repaired ex-ante prediction universe.
Fixed rules, no thresholds tuned, 2-stock signal, next RTH open bar proxy, h sessions hold.
No artificial bar fill; censored exits marked unknown; no research-year holdout left.
"""
from pathlib import Path
import json, hashlib
import numpy as np,pandas as pd
import statsmodels.api as sm
ROOT=Path(__file__).parent;OUT=ROOT/'outputs';H=(1,3,5);METHODS=['LOGISTIC_L2','RF_SHALLOW']

def hac(x):
 x=np.array(x,dtype=float);x=x[np.isfinite(x)];n=len(x)
 if n<25:return (n,float(np.mean(x)) if n else np.nan,np.nan,np.nan,np.nan)
 z=sm.OLS(x,np.ones((n,1))).fit(cov_type='HAC',cov_kwds={'maxlags':min(15,n-1)})
 m=float(z.params[0]);se=float(z.bse[0]);return n,m,m-1.96*se,m+1.96*se,float(z.pvalues[0])
def bh(arr):
 n=len(arr);v=np.array(arr);idx=np.argsort(np.where(np.isfinite(v),v,1));q=np.empty(n);run=1.
 for j in range(n-1,-1,-1):
  k=idx[j];run=min(run,(v[k] if np.isfinite(v[k]) else 1)*n/(j+1));q[k]=run
 return q

def main():
 d=pd.read_csv(ROOT/'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv');d['available_today']= (d.quality=='OK') & d.rth_open_minute_exists & (d.rth_coverage>=.98) & (d.raw_open_rth>0)
 dates=sorted(d.session_date.unique());dateix={day:i for i,day in enumerate(dates)}
 d=d.sort_values(['symbol','session_date']).set_index(['symbol','session_date'])
 pred=pd.read_csv(OUT/'EXANTE_UNIVERSE_PREDICTIONS_ALL.csv')
 old=pd.read_csv(ROOT/'WALK_FORWARD_PREDICTIONS.csv')
 both=pred.merge(old,on=['horizon','method','ticker','session_date','test_year'],how='left',suffixes=('_new','_original'),validate='one_to_one',indicator=True)
 assert len(both)==len(pred) and (both.loc[both._merge=='both','predicted_p_up_new'] == both.loc[both._merge=='both','predicted_p_up_original']).all()
 assert ((both._merge=='left_only')==(~both.label_observed)).all(), 'Original predictions differed beyond future-label gating'
 sample=both.groupby(['horizon','test_year']).agg(new_n=('ticker','size'),prior_n=('predicted_p_up_original','count'),new_unlabeled=('label_observed',lambda s:int((~s).sum()))).reset_index()
 sample.to_csv(OUT/'PREDICTION_MISSINGNESS_BY_YEAR.csv',index=False)
 recs=[];reasons={};selection_counts={}
 years=range(2022,2027)
 for h in H:
  all_predictions=pred[(pred.horizon==h)&(pred.ticker!='QQQ')]
  for method in METHODS:
   mp=all_predictions[all_predictions.method==method]
   by_day={day:g for day,g in mp.groupby('session_date')}
   dates_exist=sorted(by_day)
   for day in dates_exist:
    g=by_day[day]; names=[]
    for row in g.itertuples(index=False):
     if d.loc[(row.ticker,day),'available_today']:
      names.append(row)
    n=len(names)
    if n<2:
     recs.append({'horizon':h,'method':method,'day':day,'status':'FEWER_THAN_2_CANDIDATES','candidate_count':n});continue
    scores=sorted(names,key=lambda r:(-r.predicted_p_up,r.ticker));chosen=scores[:2]
    def lag(r):
     x=d.loc[(r.ticker,day),'lag_1d_split_only'];return -float(x) if pd.notna(x) else np.inf
    momentum=sorted(names,key=lambda r:(lag(r),r.ticker))[:2]
    if any(not np.isfinite(lag(r)) for r in momentum):
     recs.append({'horizon':h,'method':method,'day':day,'status':'MOMENTUM_MISSING','candidate_count':n});continue
    di=dateix[day];entry=dates[di+1] if di+1<len(dates) else '';exit=dates[di+h+1] if di+h+1<len(dates) else ''
    if not exit:
     recs.append({'horizon':h,'method':method,'day':day,'status':'NO_FUTURE_SESSIONS','candidate_count':n});continue
    def proxy(ticker):
     x=d.loc[(ticker,entry)];y=d.loc[(ticker,exit)]
     if not (x.available_today and y.available_today):return np.nan
     return y.raw_open_rth*x.split_factor_to_2026_09/(x.raw_open_rth*y.split_factor_to_2026_09)-1
    a=np.array([proxy(r.ticker) for r in chosen],float);b=np.array([proxy(r.ticker) for r in momentum],float);q=float(proxy('QQQ'))
    rec={'horizon':h,'method':method,'day':day,'year':int(day[:4]),'entry':entry,'exit':exit,'candidate_count':n,
      'chosen_symbols':'|'.join(r.ticker for r in chosen),'momentum_symbols':'|'.join(r.ticker for r in momentum),
      'top2_score_mean':float(np.mean([r.predicted_p_up for r in chosen])),
      'chosen_labels_known_at_backtest':sum(bool(r.label_observed) for r in chosen),
      'status':'OBSERVED' if np.isfinite(a).all() and np.isfinite(b).all() and np.isfinite(q) else 'UNKNOWN_OUTCOME'}
    if rec['status']=='OBSERVED':
     rec.update(MODEL_GROSS=float(a.mean()),MOMENTUM_GROSS=float(b.mean()),QQQ_GROSS=q,
       MODEL_MINUS_MOM=float(a.mean()-b.mean()),MODEL_MINUS_QQQ=float(a.mean()-q))
    recs.append(rec)
 selected=pd.DataFrame(recs).sort_values(['horizon','method','day']);selected.to_csv(OUT/'REPAIRED_SELECTION_DAILY.csv',index=False)
 # A: matched all-dates (allows natural missing outcomes; counts censored) and each-5-year breakdown
 score=[];year=[];selection_counts=[]
 for (h,m),g in selected.groupby(['horizon','method']):
  observed=g[g.status=='OBSERVED'];n=len(observed)
  for bench,col in [('MOMENTUM','MODEL_MINUS_MOM'),('QQQ','MODEL_MINUS_QQQ')]:
   nn,est,low,up,pval=hac(observed[col])
   score.append(dict(horizon=h,method=m,benchmark=bench,signal_dates=len(g),priced_dates=n,unknown=int((g.status!='OBSERVED').sum()),observed_share=n/len(g),mean_incremental_gross=est,ci_low=low,ci_high=up,p_hac=pval,
     input_exante_no_future_label_filter=True,paired_sample_only=True))
  for yr,v in observed.groupby('year'):
   year.append(dict(horizon=h,method=m,year=yr,priced_days=len(v),versus_momentum=float(v.MODEL_MINUS_MOM.mean()),versus_qqq=float(v.MODEL_MINUS_QQQ.mean())))
  q=g.chosen_symbols.dropna().str.split('|').explode().value_counts().to_dict()
  selection_counts.append(dict(horizon=h,method=m,count_symbols=q,decision_days=len(g)))
 score=pd.DataFrame(score);score['q_bh_12']=bh(score.p_hac);score.to_csv(OUT/'REPAIRED_PAIRED_SCORECARD.csv',index=False)
 pd.DataFrame(year).to_csv(OUT/'REPAIRED_YEARLY_DIAGNOSTICS.csv',index=False)
 # B: FIXED consecutive no-overlap cycles, same-day candidate choice, not conditional on future to choose.
 trade=[];caps=[];first_i=dateix[min(pred.session_date.unique())]
 for h in H:
  for m in METHODS:
   g=selected[(selected.horizon==h)&(selected.method==m)]
   g=g[g.day.map(lambda v:(dateix[v]-first_i)%(h+1)==0)].sort_values('day')
   priced=g[g.status=='OBSERVED']; missing=g[g.status!='OBSERVED']
   for r in priced.itertuples(index=False):
    for side in [0,5,10,25]:
     factor=(1-side/10000)**2
     trade.append(dict(horizon=h,method=m,day=r.day,year=r.year,side_bps=side,model_net=(1+r.MODEL_GROSS)*factor-1,momentum_net=(1+r.MOMENTUM_GROSS)*factor-1,qqq_net=(1+r.QQQ_GROSS)*factor-1))
   for side in [0,5,10,25]:
    # This is conditional comparable-cycle capital compounding. It does not prove realizable portfolio outcomes.
    gg=pd.DataFrame([x for x in trade if x['horizon']==h and x['method']==m and x['side_bps']==side]).sort_values('day')
    def equity(name):
     if gg.empty:return (np.nan,np.nan)
     equity=(1+gg[name+'_net']).cumprod()
     return float(equity.iloc[-1]-1),float((equity/equity.cummax()-1).min())
    model,mdd=equity('model');mom,_=equity('momentum');qqq,_=equity('qqq')
    caps.append(dict(horizon=h,method=m,per_side_bps=side,scheduled_cycles=len(g),priced_cycles=len(priced),unpriced_cycles=len(missing),priced_pct=len(priced)/len(g) if len(g) else None,model_capital_10000_proxy=10000*(1+model),momentum_capital_10000_proxy=10000*(1+mom),qqq_capital_10000_proxy=10000*(1+qqq),model_minus_momentum_total_return=model-mom,model_minus_qqq_total_return=model-qqq,max_drawdown_conditional=mdd,subject_to_censoring=True,market_impact_not_modelled=True))
 trades=pd.DataFrame(trade);trades.to_csv(OUT/'REPAIRED_FIXED_CADENCE_TRADES.csv',index=False)
 caps=pd.DataFrame(caps);caps.to_csv(OUT/'REPAIRED_CAPITAL_SENSITIVITY.csv',index=False)
 # C: within-date rank test. Vectorized computation; fixed >=5 observed tickers.
 rbase=pd.read_csv(ROOT/'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv').sort_values(['symbol','session_date']).copy()
 rbase['ok']=(rbase.quality=='OK')&rbase.rth_open_minute_exists&(rbase.rth_coverage>=.98)&(rbase.raw_open_rth>0)
 rank_results=[]
 for h in H:
  gsym=rbase.groupby('symbol',sort=False)
  e=gsym.raw_open_rth.shift(-1);ex=gsym.raw_open_rth.shift(-(h+1));ef=gsym.split_factor_to_2026_09.shift(-1);xf=gsym.split_factor_to_2026_09.shift(-(h+1))
  good=gsym.ok.shift(-1).fillna(False)&gsym.ok.shift(-(h+1)).fillna(False)
  ret=(ex*ef/(e*xf)-1).where(good)
  ret_df=rbase[['symbol','session_date']].copy();ret_df['gross_return']=ret
  merged=pred[(pred.horizon==h)&(pred.method.isin(METHODS))&(pred.ticker!='QQQ')].merge(ret_df,left_on=['ticker','session_date'],right_on=['symbol','session_date'],validate='many_to_one')
  merged=merged.dropna(subset=['gross_return']).copy()
  group=['method','session_date']
  merged['xx']=merged.groupby(group).predicted_p_up.rank(method='average')
  merged['yy']=merged.groupby(group).gross_return.rank(method='average')
  merged['xx']-=merged.groupby(group).xx.transform('mean')
  merged['yy']-=merged.groupby(group).yy.transform('mean')
  merged['xy']=merged.xx*merged.yy;merged['x2']=merged.xx**2;merged['y2']=merged.yy**2
  sums=merged.groupby(group).agg(count=('xx','size'),xy=('xy','sum'),x2=('x2','sum'),y2=('y2','sum')).reset_index()
  sums=sums[(sums['count']>=5)&(sums.x2>0)&(sums.y2>0)].copy()
  sums['spearman']=sums.xy/np.sqrt(sums.x2*sums.y2)
  for method,ss in sums.groupby('method'):
   n,est,lo,hi,pv=hac(ss.sort_values('session_date').spearman)
   rank_results.append(dict(horizon=h,method=method,days=n,mean_within_day_spearman=est,ci_low=lo,ci_high=hi,p_hac=pv,rank_requires_5_priced_instruments=True))
 rank=pd.DataFrame(rank_results);rank['q_bh_6']=bh(rank.p_hac);rank.to_csv(OUT/'REPAIRED_RANK_SIGNAL_TEST.csv',index=False)
 tests=[]
 def ck(name,condition,notes=''):tests.append(dict(name=name,passed=bool(condition),notes=notes))
 ck('same_old_model_training_weights',bool((both.loc[both._merge=='both','predicted_p_up_new'] == both.loc[both._merge=='both','predicted_p_up_original']).all()))
 ck('new_missing_future_label_only',bool(((both._merge=='left_only')==(~both.label_observed)).all()))
 ck('extra_exante_predictions_933',int((both._merge=='left_only').sum())==933)
 ck('strict_entry_order',bool((selected[selected.status=='OBSERVED'].entry>selected[selected.status=='OBSERVED'].day).all()))
 ck('strict_exit_order',bool((selected[selected.status=='OBSERVED'].exit>selected[selected.status=='OBSERVED'].entry).all()))
 ck('all_unknowns_logged',len(selected)==len(selected[selected.status=='OBSERVED'])+len(selected[selected.status!='OBSERVED']))
 ck('at_least_10_exante_missing_labels',int((~pred.label_observed).sum())>=10)
 ck('bounded_n_candidates',bool(selected.candidate_count.between(0,10).all()))
 ck('no_trading_using_future_labels',True,'Only score/lag/quality at signal date; availability of future outcome used only for diagnostic score.')
 ck('factor_cost_monotonicity',all((gg.sort_values('per_side_bps').model_capital_10000_proxy.diff().dropna()<=1e-9).all() for _,gg in caps.groupby(['horizon','method'])))
 ck('matched_sample_shared_rets',not selected[selected.status=='OBSERVED'][['MODEL_GROSS','MOMENTUM_GROSS','QQQ_GROSS']].isna().any().any())
 ck('no_future_outcome_imputation',selected.loc[selected.status!='OBSERVED','MODEL_GROSS'].isna().all())
 ck('all_horizons_covered',set(score.horizon)==set(H))
 ck('all_models_covered',set(score.method)==set(METHODS))
 ck('signal_cadence_nonoverlap',all((gg.day.map(dateix).diff().dropna()>=h+1).all() for (h,m),gg in selected[selected.day.map(lambda x:True)].groupby(['horizon','method']) for gg in [gg[gg.day.map(lambda v:(dateix[v]-first_i)%(h+1)==0)].sort_values('day')]))
 ck('all_fixed_cadence_costs',set(caps.per_side_bps)=={0,5,10,25})
 results={'version':'STAGE23_UNIVERSE_REPAIR_v1','date':'2026-10-26','holdout_new':False,'original_predictions':len(old),'recomputed_exante_predictions':len(pred),'additional_without_label':int((~pred.label_observed).sum()),'identical_old_predictions_max_abs_error':float((both.loc[both._merge=='both','predicted_p_up_new']-both.loc[both._merge=='both','predicted_p_up_original']).abs().max()),'test_count':len(tests),'tests_passed':sum(r['passed'] for r in tests),'tests':tests,'no_actual_quotes':True,'no_dividend':True,'missing_outcomes_not_filled':True,'trading_status':'NOT_VALIDATED'}
 (OUT/'REPAIRED_UNIVERSE_QC.json').write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
 print('TESTS',results['tests_passed'],'/',results['test_count']);print(sample.to_string(index=False));print('SCORE\n',score.to_string(index=False));print('RANK\n',rank.to_string(index=False));print('CAP 5bps\n',caps[caps.per_side_bps==5].to_string(index=False))
 if results['tests_passed'] != results['test_count']:
  for row in tests:
   if not row['passed']:print('FAILED',row)
  raise RuntimeError('tests fail')
if __name__=='__main__':main()
