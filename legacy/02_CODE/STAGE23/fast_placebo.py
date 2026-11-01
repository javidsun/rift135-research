#!/usr/bin/env python3
from pathlib import Path
import numpy as np,pandas as pd,statsmodels.api as sm,json
R=Path(__file__).parent;O=R/'outputs';H=(1,3,5);METHODS=['LOGISTIC_L2','RF_SHALLOW']
def hac(x):
 x=np.asarray(x,dtype=float);x=x[np.isfinite(x)];n=len(x)
 if n<30:return[n,np.nan,np.nan,np.nan,np.nan]
 res=sm.OLS(x,np.ones((n,1))).fit(cov_type='HAC',cov_kwds={'maxlags':15});m=float(res.params[0]);se=float(res.bse[0]);return[n,m,m-1.96*se,m+1.96*se,float(res.pvalues[0])]
def main():
 panel=pd.read_csv(R/'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv').sort_values(['symbol','session_date']).copy()
 panel['ok']=(panel.quality=='OK')&panel.rth_open_minute_exists&(panel.rth_coverage>=.98)&(panel.raw_open_rth>0)
 g=panel.groupby('symbol');base=panel[['symbol','session_date']].copy();pred=pd.read_csv(O/'EXANTE_UNIVERSE_PREDICTIONS_ALL.csv');pred=pred[pred.ticker!='QQQ']
 scores=[];rows=[]
 for h in H:
  e=g.raw_open_rth.shift(-1);x=g.raw_open_rth.shift(-(h+1));ef=g.split_factor_to_2026_09.shift(-1);xf=g.split_factor_to_2026_09.shift(-(h+1))
  valid=g.ok.shift(-1).fillna(False)&g.ok.shift(-(h+1)).fillna(False)
  base['ret']=(x*ef/(e*xf)-1).where(valid)
  Y=base.pivot(index='session_date',columns='symbol',values='ret')
  for method in METHODS:
   p=pred[(pred.horizon==h)&(pred.method==method)].pivot(index='session_date',columns='ticker',values='predicted_p_up')
   # restrict to OOS dates, common universe, no future access during score choice
   y=Y.reindex(index=p.index,columns=p.columns).to_numpy(dtype=float);probs=p.to_numpy(float)
   old=np.roll(probs,1,axis=0);old[0,:]=np.nan;old[~np.isfinite(probs)]=np.nan
   present=np.isfinite(probs).sum(axis=1);prevpresent=np.isfinite(old).sum(axis=1)
   top=np.argsort(-np.where(np.isfinite(probs),probs,-np.inf),axis=1)[:,:2]
   bottom=np.argsort(np.where(np.isfinite(probs),probs,np.inf),axis=1)[:,:2]
   stale=np.argsort(-np.where(np.isfinite(old),old,-np.inf),axis=1)[:,:2]
   rt=np.take_along_axis(y,top,axis=1);rb=np.take_along_axis(y,bottom,axis=1);rs=np.take_along_axis(y,stale,axis=1)
   ok=(present>=4)&(prevpresent>=2)&np.isfinite(rt).all(axis=1)&np.isfinite(rb).all(axis=1)&np.isfinite(rs).all(axis=1)
   diffa=rt.mean(axis=1)-rs.mean(axis=1);diffb=rt.mean(axis=1)-rb.mean(axis=1)
   overlaps=(top[:,:,None]==stale[:,None,:]).any(axis=(1,2)) # bool any not actual count
   for i in np.flatnonzero(ok):
    count=sum(int(t in stale[i]) for t in top[i]);rows.append({'horizon':h,'method':method,'day':str(p.index[i]),'top_minus_stale':float(diffa[i]),'top_minus_bottom':float(diffb[i]),'stale_overlap':count})
   for typ,val in [('TOP_MINUS_STALE',diffa[ok]),('TOP_MINUS_BOTTOM',diffb[ok])]:
    n,m,lo,hi,pv=hac(val);scores.append(dict(horizon=h,method=method,placebo=typ,n=n,mean=m,ci_low=lo,ci_high=hi,p_hac=pv,mean_stale_overlap=float(np.mean([sum(int(t in stale[i]) for t in top[i]) for i in np.flatnonzero(ok)])) if np.any(ok) else None))
 scores=pd.DataFrame(scores);scores.to_csv(O/'STALE_AND_INVERSE_PLACEBO_SCORECARD.csv',index=False)
 pd.DataFrame(rows).to_csv(O/'STALE_AND_INVERSE_PLACEBO_DAILY.csv',index=False)
 qc={'tests':[{'name':'12_placebo_results','passed':len(scores)==12},{'name':'placebo_min_obs','passed':(scores.n>=100).all()},{'name':'difference_finite','passed':np.isfinite(scores['mean']).all()}]}
 (O/'PLACEBO_TESTS.json').write_text(json.dumps(qc,indent=2,default=lambda x:bool(x))+'\n')
 print(scores.to_string(index=False));print(qc)
if __name__=='__main__':main()
