"""RIFT-135 Stage32 risk forecasting: preregistered, DEV-only, no trading claims."""
from __future__ import annotations
import argparse, hashlib, json, zipfile, io
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import norm
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
import stage32_experiment as base
MODELS={"RIDGE_VOL20":("vol20",),
        "RIDGE_RANGE5":("range5",),
        "RIDGE_VOL20_RANGE5":("vol20","range5")}
H=(1,3,5)
YEARS=(2022,2023,2024)

def select_inputs(p,h):
    d=p[["symbol","date","vol20","range5","next_open",f"exit_date_{h}",f"gross_{h}"]].copy()
    d=d.replace([np.inf,-np.inf],np.nan)
    d=d.dropna(subset=["vol20","range5",f"gross_{h}"])
    d=d[(d.vol20>0)&(d.range5>0)&(d.next_open>0)]
    d["abs_target"]=d[f"gross_{h}"].abs()
    return d

def fit_predict(train,test,columns,symbols):
    cont=list(columns)
    means=train[cont].mean().to_numpy()
    sd=train[cont].std(ddof=0).replace(0,1).to_numpy()
    mat=lambda d: np.concatenate([
        np.clip((d[cont].to_numpy()-means)/sd,-5,5),
        np.column_stack([(d.symbol==s).astype(float).to_numpy() for s in symbols])
    ],axis=1)
    # Fit fixed ridge penalty, train only.
    model=Ridge(alpha=10.0,fit_intercept=True,solver="lsqr",tol=1e-8)
    model.fit(mat(train),train.abs_target.to_numpy())
    return np.maximum(0,model.predict(mat(test)))

def hac_dates(frame):
    g=frame.groupby("date").loss_diff.mean().to_numpy()
    assert len(g)>=30
    m=float(g.mean());u=g-m;n=len(g);L=10
    v=float(np.dot(u,u)/n)
    for lag in range(1,min(L,n-1)+1):
        v+=2*(1-lag/(L+1))*float(np.dot(u[lag:],u[:-lag])/n)
    se=float(np.sqrt(max(0,v)/n))
    return {"mean_date_diff":m,"daily_N":n,"se":se,"p":float(2*norm.sf(abs(m/se))) if se>0 else 1.,
            "ci_lo":m-1.96*se,"ci_hi":m+1.96*se}

def bh9(values):
    arr=np.asarray(values);assert len(arr)==9
    ix=np.argsort(arr);q=np.ones(9);smallest=1.
    for k in range(8,-1,-1):
        i=ix[k];smallest=min(smallest,float(arr[i])*9/(k+1));q[i]=smallest
    return q

def main(argv=None):
    ap=argparse.ArgumentParser();ap.add_argument("--master",required=True);ap.add_argument("--out",required=True);ap.add_argument("--prereg",required=True)
    args=ap.parse_args(argv)
    import yaml
    yaml_obj=yaml.safe_load(Path(args.prereg).read_text())
    assert yaml_obj["status"]=="PREREGISTERED_PRE_SCORE"
    assert set(yaml_obj["three_fixed_models"])==set(MODELS)
    d,source=base.load_source(Path(args.master))
    p=base.make_panel(d)
    symbols=sorted(d.symbol.unique())
    ledger=[]
    for h in H:
        candidates=select_inputs(p,h)
        for year in YEARS:
            train=candidates[(candidates.date.dt.year<year)&(candidates[f"exit_date_{h}"].dt.year<year)]
            test=candidates[(candidates.date.dt.year==year)&(candidates[f"exit_date_{h}"].dt.year==year)]
            assert not train.empty and not test.empty
            prior=train.groupby("symbol").abs_target.mean()
            assert test.symbol.isin(prior.index).all()
            b=test.symbol.map(prior).to_numpy()
            ys=test.abs_target.to_numpy()
            for method,cols in MODELS.items():
                yh=fit_predict(train,test,cols,symbols)
                for dt,sym,y,pred0,pred1 in zip(test.date,test.symbol,ys,b,yh):
                    ledger.append({"date":dt,"symbol":sym,"year":year,"horizon":h,"method":method,
                        "realized_abs":float(y),"baseline_symbol_mean":float(pred0),"predicted_abs":float(pred1),
                        "baseline_squared_loss":float((y-pred0)**2),"predicted_squared_loss":float((y-pred1)**2),
                        "loss_diff":float((y-pred1)**2-(y-pred0)**2),
                        "baseline_absolute_loss":float(abs(y-pred0)),"predicted_absolute_loss":float(abs(y-pred1))})
    df=pd.DataFrame(ledger)
    stats=[]
    for (h,m),g in df.groupby(["horizon","method"]):
        t=hac_dates(g)
        mse0=g.baseline_squared_loss.mean();mse1=g.predicted_squared_loss.mean()
        year_rows={year: float(1-f.predicted_squared_loss.mean()/f.baseline_squared_loss.mean()) for year,f in g.groupby("year")}
        stats.append({"horizon":h,"method":m,"n_rows":len(g),"n_days":t["daily_N"],
                      "mse_baseline":mse0,"mse_candidate":mse1,
                      "oos_r2_vs_symbol_prior":1-mse1/mse0,
                      "mae_baseline":g.baseline_absolute_loss.mean(),"mae_candidate":g.predicted_absolute_loss.mean(),
                      "loss_delta_date_mean":t["mean_date_diff"],"loss_delta_se":t["se"],
                      "p_two_sided":t["p"],"ci95_lo":t["ci_lo"],"ci95_hi":t["ci_hi"],
                      "positive_years":sum(v>0 for v in year_rows.values()),
                      **{f"oos_r2_{year}":year_rows[year] for year in YEARS}})
    out=pd.DataFrame(stats).sort_values(["horizon","method"]).reset_index(drop=True)
    out["q_BH_9"]=bh9(out.p_two_sided.to_numpy())
    out["risk_research_positive"]=(out.q_BH_9<.05)&(out.positive_years>=2)&(out.oos_r2_vs_symbol_prior>0)
    assert len(out)==9
    od=Path(args.out);od.mkdir(parents=True,exist_ok=True)
    df.to_csv(od/"RISK_PREDICTIONS_AND_ERRORS.csv",index=False)
    out.to_csv(od/"RISK_FORECAST_SCORECARD.csv",index=False)
    receipt={"experiment_id":yaml_obj["experiment_id"],"preregistration_sha256":hashlib.sha256(Path(args.prereg).read_bytes()).hexdigest(),
     "raw_market_source":source,"tested_years":list(YEARS),"horizons":list(H),
     "primary_tests":9,"bh_positive_count":int(out.risk_research_positive.sum()),
     "all_2025_plus_holdout_unused":True,"pre2025_only":True,
     "source_market_data_altered":False,"trading_alpha_claim":False,
     "risk_results_not_trading_approval":True}
    (od/"RISK_FORECAST_EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
    return receipt,out

if __name__=="__main__":
    receipt,out=main()
    print(json.dumps(receipt,indent=2))
    print(out[["horizon","method","oos_r2_vs_symbol_prior","mae_baseline","mae_candidate","p_two_sided","q_BH_9","positive_years","risk_research_positive"]].to_string(index=False))
