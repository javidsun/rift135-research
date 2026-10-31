#!/usr/bin/env python3
"""Repair retrospective outcome-conditioned test-universe bug WITHOUT changing previously fitted models.
Training uses observed training labels (pre-test and embargoed); inference uses ONLY decision-time features.
Outputs predictions for ALL eligible test dates, including entries with missing future outcome labels.
This is an ex-ante universe repair, NOT independent performance validation or actual price execution.
"""
import argparse,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import brier_score_loss
H=(1,3,5)
FEATS=['lag_1d_split_only','lag_3d_split_only','lag_5d_split_only','rth_range_pct','log1p_rth_volume','qqq_lag_1d_split_only']
OUT=Path(__file__).parent/'outputs';OUT.mkdir(exist_ok=True)

def run(h):
 d=pd.read_csv(Path(__file__).parent/'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv',low_memory=False)
 d['year']=d['session_date'].str[:4].astype(int)
 d['log1p_rth_volume']=np.log1p(d['rth_volume'].astype(float))
 q=d[d.symbol=='QQQ'][['session_date','lag_1d_split_only']].set_index('session_date')['lag_1d_split_only']
 d['qqq_lag_1d_split_only']=d.session_date.map(q)
 dates=sorted(d.session_date.unique());pos={x:i for i,x in enumerate(dates)};d['pos']=d.session_date.map(pos)
 # Existing fit dataset: includes only rows with observed future label. Must remain precisely same.
 col=f'forward_{h}d_split_only';trainable=d.dropna(subset=FEATS+[col]).copy()
 trainable['y']=(trainable[col]>0).astype(int)
 # Critical repair: do not filter inference universe by future label.
 exante=d.dropna(subset=FEATS).copy()
 exante=exante[(exante.quality=='OK') & (exante.rth_open_minute_exists)].copy()
 results=[];receipt=[]
 for yr in range(2022,2027):
  start=min(i for i,x in enumerate(dates) if x[:4]==str(yr))
  tr=trainable[trainable.pos<start-5];te=exante[exante.year==yr]
  if len(tr)<400 or len(te)<100:continue
  Xtr=tr[FEATS].to_numpy(dtype=float);Xte=te[FEATS].to_numpy(dtype=float)
  ytr=tr.y.to_numpy(dtype=int);base=float(np.mean(ytr))
  models=[('TRAIN_PREVALENCE',np.full(len(te),base)),
     ('LOGISTIC_L2',make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=800,random_state=17))),
     ('RF_SHALLOW',RandomForestClassifier(n_estimators=60,max_depth=5,min_samples_leaf=75,random_state=17,n_jobs=2))]
  for method,item in models:
   if method=='TRAIN_PREVALENCE':v=item
   else:item.fit(Xtr,ytr);v=item.predict_proba(Xte)[:,1]
   for (row,pr) in zip(te.itertuples(index=False),v):
    results.append(dict(horizon=h,test_year=yr,method=method,ticker=row.symbol,session_date=row.session_date,observed_positive=(int(getattr(row,col)>0) if pd.notna(getattr(row,col)) else ''),label_observed=pd.notna(getattr(row,col)),predicted_p_up=round(float(pr),9)))
   print('h',h,'year',yr,'method',method,'n_predictions',len(te),'of_which_no_label',te[col].isna().sum(),flush=True)
  receipt.append(dict(horizon=h,year=yr,train_rows=len(tr),exante_inference_rows=len(te),no_future_label=int(te[col].isna().sum()),exante_ticker_dates=te.groupby('session_date').symbol.nunique().value_counts().to_dict()))
 df=pd.DataFrame(results)
 df.to_csv(OUT/f'EXANTE_UNIVERSE_PREDICTIONS_{h}D.csv',index=False)
 (OUT/f'EXANTE_INFERENCE_RECEIPT_{h}D.json').write_text(json.dumps(receipt,indent=2)+'\n')
 return df
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--h',type=int,required=True,choices=H);a=p.parse_args();run(a.h)
