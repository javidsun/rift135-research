#!/usr/bin/env python3
"""Predeclared walk-forward *classification diagnostic*, not event alpha/tradable backtest.
One fold per future year, purge >= 5 trading sessions between training and test.
No validation-year model selection. Scores all candidates.
"""
import csv,json,hashlib,argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import brier_score_loss,accuracy_score,log_loss

H=(1,3,5)
FEATS=['lag_1d_split_only','lag_3d_split_only','lag_5d_split_only','rth_range_pct','log1p_rth_volume','qqq_lag_1d_split_only']

def build_features(csv_path):
 df=pd.read_csv(csv_path,low_memory=False)
 df['year']=df['session_date'].str.slice(0,4).astype(int)
 df['log1p_rth_volume']=np.log1p(df['rth_volume'].astype(float))
 q=df.loc[df.symbol=='QQQ',['session_date','lag_1d_split_only']].set_index('session_date')['lag_1d_split_only']
 df['qqq_lag_1d_split_only']=df['session_date'].map(q)
 dates=sorted(df['session_date'].unique()); pos={d:i for i,d in enumerate(dates)}
 df['pos']=df['session_date'].map(pos)
 return df, dates

def run(panel,out):
 df,dates=build_features(panel)
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 score=[];pred=[]
 for horizon in H:
  col=f'forward_{horizon}d_split_only'
  ds=df.dropna(subset=FEATS+[col]).copy()
  ds['y']=(ds[col]>0).astype(int)
  for yr in range(2022,2027):
   start=min(i for i,d in enumerate(dates) if d[:4]==str(yr))
   train=ds[(ds.pos<start-5)]
   test=ds[(ds.year==yr)]
   if len(train)<400 or len(test)<100:continue
   Xtr=train[FEATS].to_numpy(dtype=float);Xte=test[FEATS].to_numpy(dtype=float)
   ytr=train.y.to_numpy(dtype=int);yte=test.y.to_numpy(dtype=int)
   prevalence=float(np.mean(ytr))
   experiments=[('TRAIN_PREVALENCE',np.full(len(test),prevalence))]
   models=[
    ('LOGISTIC_L2',make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=800,random_state=17))),
    ('RF_SHALLOW',RandomForestClassifier(n_estimators=60,max_depth=5,min_samples_leaf=75,random_state=17,n_jobs=2))]
   for name,model in models:
    model.fit(Xtr,ytr)
    experiments.append((name,model.predict_proba(Xte)[:,1]))
   for name,probs in experiments:
    score.append(dict(horizon=horizon,test_year=yr,method=name,train_rows=len(train),test_rows=len(test),
      train_prevalence=prevalence,test_prevalence=float(np.mean(yte)),
      brier=float(brier_score_loss(yte,probs)),accuracy=float(accuracy_score(yte,probs>=.5)),
      logloss=float(log_loss(yte,np.clip(probs,1e-6,1-1e-6),labels=[0,1])),
      max_train_session=train.session_date.max(),first_test_session=test.session_date.min(),
      embargo_sessions_min=start-int(train.pos.max())-1,
      not_tradable=True))
    pred.extend(dict(horizon=horizon,test_year=yr,method=name,ticker=sym,session_date=d,
       observed_positive=int(y),predicted_p_up=round(float(pr),9)) for sym,d,y,pr in zip(test.symbol,test.session_date,yte,probs))
 with (out/'WALK_FORWARD_SCORECARD.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(score[0]));w.writeheader();w.writerows(score)
 with (out/'WALK_FORWARD_PREDICTIONS.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(pred[0]));w.writeheader();w.writerows(pred)
 dfscore=pd.DataFrame(score)
 # Aggregate via pooled Brier numerator, not arithmetic mean across years.
 summary=[]
 for (h,method),g in dfscore.groupby(['horizon','method']):
  pooled=float(np.average(g.brier,weights=g.test_rows))
  summary.append({'horizon':int(h),'method':method,'pooled_brier':round(pooled,8),
      'test_rows':int(g.test_rows.sum()),'fold_count':len(g),
      'weighted_accuracy':round(float(np.average(g.accuracy,weights=g.test_rows)),6)})
 result={'status':'PRELIMINARY_PRICE_ONLY_CLASSIFICATION_NOT_EVENT_ALPHA',
    'max_horizon':5,'purge_sessions':5,'oos_years':[2022,2023,2024,2025,2026],
    'feature_columns':FEATS,'dividend_adjustment':'NOT_APPLIED',
    'price_split_adjustment':'NINE_ISSUER_DOCUMENTED_EVENTS',
    'split_only_labels_not_executable_returns':True,
    'research_sample_not_independent':True,
    'candidate_selection_policy':'All tested methods reported; no selecting winners based on test years.',
    'predictions_count':len(pred),'scores':summary}
 (out/'OOS_DIAGNOSTIC_QC.json').write_text(json.dumps(result,indent=2))
 print(json.dumps(result,indent=2),flush=True)
 return result

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--panel',required=True);p.add_argument('--output',required=True)
 a=p.parse_args();run(a.panel,a.output)
