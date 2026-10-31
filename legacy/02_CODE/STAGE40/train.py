import os
os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import argparse,json,hashlib,platform,importlib.metadata
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score,brier_score_loss,log_loss,mean_absolute_error
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sun_model import SUN
from data_pipeline import FEATURES,HORIZONS

def metrics(y,p):
    y=np.asarray(y);p=np.clip(np.asarray(p),1e-6,1-1e-6);bins=np.minimum((p*10).astype(int),9)
    ece=sum(np.mean(bins==b)*abs(y[bins==b].mean()-p[bins==b].mean()) for b in range(10) if (bins==b).any())
    return dict(n=len(y),positives=int(y.sum()),positive_rate=float(y.mean()),auc=float(roc_auc_score(y,p)) if len(np.unique(y))>1 else None,brier=float(brier_score_loss(y,p)),log_loss=float(log_loss(y,p,labels=[0,1])),ece=float(ece))
def partition(f,name):
    year=int(name[-4:]);c0=f'{year-1}-07-01';c1=f'{year}-01-01';c2=f'{year+1}-01-01'
    tr=f[(f.date<c0)&(f.exit_date_5<c0)].copy().iloc[:-5]
    ca=f[(f.date>=c0)&(f.date<c1)&(f.exit_date_5<c1)].copy().iloc[:-5]
    te=f[(f.date>=c1)&(f.date<c2)&(f.exit_date_5<c2)].copy()
    assert tr.exit_date_5.max()<ca.date.min() and ca.exit_date_5.max()<te.date.min()
    return tr,ca,te

def run(panel,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);(out/'checkpoints').mkdir(exist_ok=True)
    f=pd.read_csv(panel,dtype={'date':str,**{f'exit_date_{h}':str for h in HORIZONS}})
    assert f.date.max()<'2025-01-01'
    records=[];splits=[];traces=[];calibrators=[];registry=[];repro=[]
    for year in (2022,2023,2024,2025):
        final=year==2025; name='final_2024' if final else f'wf{year}'
        tr,ca,te=partition(f,f'wf{year}') if not final else (f[(f.date<'2024-07-01')&(f.exit_date_5<'2024-07-01')].copy().iloc[:-5],f[f.date>='2024-07-01'].copy(),f.iloc[:0])
        y=tr[[f'y_{h}' for h in HORIZONS]].to_numpy();risk=abs(tr[[f'return_{h}' for h in HORIZONS]].to_numpy())
        X=tr[FEATURES].to_numpy();sun=SUN().fit(X,y,risk)
        ck=out/'checkpoints'/f'SUN_v0.1_{name}.npz';sun.save(ck)
        again=SUN().fit(X,y,risk)
        reloaded=SUN.load(ck)
        exact=all(np.array_equal(sun.w[k],again.w[k]) for k in sun.w)
        assert exact and np.array_equal(sun.predict(X)[0],reloaded.predict(X)[0])
        repro.append(dict(fold=name,retrain_bitwise_equal=exact,reload_predictions_equal=True,weights_sha256=sun.weights_digest()))
        for row in sun.trace:traces.append({'fold':name,**row})
        for role,d in [('train',tr),('calibration',ca),('validation',te)]:
            if len(d):splits.append(dict(fold=name,role=role,n=len(d),start=d.date.min(),end=d.date.max(),last_label=d.exit_date_5.max()))
        registry.append(dict(fold=name,checkpoint=str(ck.relative_to(out)),sha256=hashlib.sha256(ck.read_bytes()).hexdigest(),weights_sha256=sun.weights_digest(),mode='SHADOW_ONLY',ensemble_weight=0,training_rows=len(tr),calibration_rows=len(ca),validation_rows=len(te)))
        # Permutation control has identical architecture but no coherent training targets.
        perm=np.random.default_rng(40).permutation(len(tr));null=SUN().fit(X,y[perm],risk[perm]) if not final else None
        models={h:{} for h in HORIZONS}
        xtr=sun.transform(X)
        for i,h in enumerate(HORIZONS):
            models[h]={'logistic_regression':LogisticRegression(C=1,max_iter=2000,random_state=40),
            'xgboost':XGBClassifier(n_estimators=100,max_depth=2,learning_rate=.03,reg_lambda=10,n_jobs=1,random_state=40,eval_metric='logloss'),
            'lightgbm':LGBMClassifier(n_estimators=100,num_leaves=4,max_depth=2,learning_rate=.03,reg_lambda=10,min_child_samples=40,n_jobs=1,random_state=40,verbosity=-1,deterministic=True,force_col_wise=True),
            'random_forest':RandomForestClassifier(n_estimators=200,max_depth=3,min_samples_leaf=30,n_jobs=1,random_state=40)}
            for model in models[h].values():model.fit(xtr,y[:,i])
        # Save actual comparator weights too; trusted local artifacts only.
        import joblib
        joblib.dump(models,out/'checkpoints'/f'four_models_{name}.joblib')
        pred={}
        for role,d in [('train',tr),('calibration',ca),('validation',te)]:
            if not len(d):continue
            xd=d[FEATURES].to_numpy();p,r=sun.predict(xd)
            for i,h in enumerate(HORIZONS):
                pred[(role,h,'sun_raw')]=p[:,i]
                for key,m in models[h].items():pred[(role,h,key+'_raw')]=m.predict_proba(sun.transform(xd))[:,1].astype(np.float64)
                pred[(role,h,'fixed_0.5')]=np.full(len(d),.5)
                pred[(role,h,'train_prevalence')]=np.full(len(d),y[:,i].mean())
                pred[(role,h,'momentum_fixed')]=np.where(d.ret20>0,.55,.45)
                if null is not None:pred[(role,h,'sun_permuted_control')]=null.predict(xd)[0][:,i]
                pred[(role,h,'risk_sun')]=r[:,i]
        for h in HORIZONS:
            for method in ['sun','logistic_regression','xgboost','lightgbm','random_forest']:
                p=np.asarray(pred[('calibration',h,method+'_raw')],dtype=np.float64)
                fit=LogisticRegression(C=1,max_iter=2000).fit(logit(np.clip(p,1e-6,1-1e-6)).reshape(-1,1),ca[f'y_{h}'])
                calibrators.append(dict(fold=name,horizon=h,model=method,coef=float(fit.coef_[0,0]),intercept=float(fit.intercept_[0]),n=len(ca)))
                for role,d in [('train',tr),('calibration',ca),('validation',te)]:
                    if len(d):pred[(role,h,method+'_calibrated')]=fit.predict_proba(logit(np.clip(np.asarray(pred[(role,h,method+'_raw')],dtype=np.float64),1e-6,1-1e-6)).reshape(-1,1))[:,1]
        cut=float(tr.vol20.median())
        for role,d in [('train',tr),('calibration',ca),('validation',te)]:
            if not len(d):continue
            for h in HORIZONS:
                # Ensemble only includes the four original models. SUN weight is zero.
                for version in ['raw','calibrated']:
                    pred[(role,h,'four_ensemble_'+version)]=np.mean([pred[(role,h,m+'_'+version)] for m in models[h]],axis=0)
                methods=[key[2] for key in pred if key[0]==role and key[1]==h and key[2]!='risk_sun']
                for j,row in enumerate(d.itertuples()):
                    rec=dict(fold=name,role=role,date=row.date,horizon=h,y=getattr(row,f'y_{h}'),gross_return=getattr(row,f'return_{h}'),exit_date=getattr(row,f'exit_date_{h}'),regime='HIGH_VOL' if row.vol20>=cut else 'LOW_VOL',risk_sun=pred[(role,h,'risk_sun')][j],risk_mean=risk[:,HORIZONS.index(h)].mean(),risk_vol=row.vol20*np.sqrt(h)*np.sqrt(2/np.pi))
                    rec.update({m:pred[(role,h,m)][j] for m in methods});records.append(rec)
        if final:
            last=f.iloc[-1];request={'feature_record':{k:float(last[k]) for k in FEATURES},'decision_at':last.decision_at,'feature_cutoff_at':last.feature_cutoff_at}
            (out/'INFERENCE_EXAMPLE_INPUT.json').write_text(json.dumps(request,indent=2))
            (out/'INFERENCE_EXAMPLE_OUTPUT.json').write_text(json.dumps(sun.infer(**request),indent=2))
        print(name,'train',len(tr),'cal',len(ca),'validation',len(te),'repro',exact,flush=True)
    pred=pd.DataFrame(records);pred.to_csv(out/'ALL_PREDICTIONS.csv',index=False)
    pd.DataFrame(splits).to_csv(out/'SPLITS.csv',index=False);pd.DataFrame(traces).to_csv(out/'TRAINING_CURVES.csv',index=False)
    pd.DataFrame(calibrators).to_csv(out/'CALIBRATORS.csv',index=False)
    (out/'MODEL_REGISTRY.json').write_text(json.dumps({'model':'SUN_MARKET_ONLY','version':'0.1','parameter_count':sum(v.size for v in sun.w.values()),'records':registry,'reproducibility':repro,'historical_PIT_verified':False,'promotion':'FORBIDDEN','final_checkpoint_independently_evaluated':False},indent=2))
    methods=[m for m in pred.columns if m.endswith(('_raw','_calibrated'))]+['fixed_0.5','train_prevalence','momentum_fixed','sun_permuted_control']
    scores=[]
    for (fold,role,h),g in pred.groupby(['fold','role','horizon']):
        for m in methods:
            if g[m].notna().all():scores.append(dict(fold=fold,role=role,horizon=h,model=m,**metrics(g.y,g[m])))
    pd.DataFrame(scores).to_csv(out/'FOLD_METRICS.csv',index=False)
    val=pred[pred.role=='validation'].copy();primary=[];groups=[];risk_scores=[];nonoverlap=[];ci=[]
    for h,g in val.groupby('horizon'):
        g=g.sort_values('date')
        for m in methods:primary.append(dict(horizon=h,model=m,**metrics(g.y,g[m])))
        for (fold,regime),a in g.groupby(['fold','regime']):
            for m in methods:groups.append(dict(horizon=h,fold=fold,regime=regime,model=m,**metrics(a.y,a[m])))
        for m in ['risk_sun','risk_mean','risk_vol']:
            risk_scores.append(dict(horizon=h,model=m,MAE=float(mean_absolute_error(abs(g.gross_return),g[m]))))
        selected=[];last_exit=''
        for row in g.itertuples():
            if row.date>last_exit:selected.append(row.Index);last_exit=row.exit_date
        ng=g.loc[selected]
        for m in methods:nonoverlap.append(dict(horizon=h,model=m,**metrics(ng.y,ng[m])))
        rng=np.random.default_rng(40);n=len(g)
        for base in ['fixed_0.5','train_prevalence','logistic_regression_raw','xgboost_raw','lightgbm_raw','random_forest_raw','four_ensemble_raw']:
            dif=(g.sun_raw-g.y)**2-(g[base]-g.y)**2;d=dif.to_numpy();boot=[]
            for _ in range(1000):
                ix=np.concatenate([np.arange(s,s+10)%n for s in rng.integers(n,size=(n+9)//10)])[:n];boot.append(d[ix].mean())
            ci.append(dict(horizon=h,comparison='sun_raw_minus_'+base,delta_brier=float(d.mean()),ci_low=float(np.quantile(boot,.025)),ci_high=float(np.quantile(boot,.975)),exploratory=True))
    for fn,rows in [('PRIMARY_METRICS.csv',primary),('YEAR_REGIME_METRICS.csv',groups),('RISK_METRICS.csv',risk_scores),('NONOVERLAP_METRICS.csv',nonoverlap),('PAIRED_BRIER_BOOTSTRAP.csv',ci)]:pd.DataFrame(rows).to_csv(out/fn,index=False)
    versions={p:importlib.metadata.version(p) for p in ['numpy','pandas','scipy','scikit-learn','xgboost','lightgbm','exchange_calendars','joblib']}
    (out/'ENVIRONMENT.json').write_text(json.dumps({'python':platform.python_version(),'platform':platform.platform(),'versions':versions,'seed':40},indent=2))
    print(pd.DataFrame(primary).query("model in ['sun_raw','sun_calibrated','four_ensemble_raw','train_prevalence']").to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--panel',required=True);p.add_argument('--out',required=True);a=p.parse_args();run(a.panel,a.out)
