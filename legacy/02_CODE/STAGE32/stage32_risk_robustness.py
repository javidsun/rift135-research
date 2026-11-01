"""RIFT-135 strong dynamic risk baselines preregistered before scoring."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
import stage32_experiment as base
import stage32_risk_experiment as risk

def main(argv=None):
 p=argparse.ArgumentParser()
 p.add_argument("--master",required=True);p.add_argument("--riskpred",required=True)
 p.add_argument("--out",required=True);p.add_argument("--prereg",required=True)
 a=p.parse_args(argv);import yaml
 prereg=yaml.safe_load(Path(a.prereg).read_text())
 assert prereg["status"]=="PREREGISTERED_PRE_SCORE"
 daily,source=base.load_source(Path(a.master))
 panel=base.make_panel(daily)
 parts=[]
 for sym,g in panel.groupby("symbol"):
  g=g.sort_values("date").copy()
  g["ewma_abs_r1_20"]=g.r1.abs().ewm(span=20,adjust=False,min_periods=20).mean()
  parts.append(g)
 panel=pd.concat(parts,ignore_index=True)
 old=pd.read_csv(a.riskpred)
 ridge=old[old.method=="RIDGE_VOL20_RANGE5"][["date","symbol","year","horizon","realized_abs","predicted_abs"]].copy()
 ridge.date=pd.to_datetime(ridge.date)
 rows=[]
 for h in (1,3,5):
  cand=risk.select_inputs(panel,h).merge(
   panel[["symbol","date","ewma_abs_r1_20"]],
   on=["symbol","date"],how="left",validate="one_to_one").dropna(subset=["ewma_abs_r1_20"])
  for year in (2022,2023,2024):
   train=cand[(cand.date.dt.year<year)&(cand[f"exit_date_{h}"].dt.year<year)]
   test=cand[(cand.date.dt.year==year)&(cand[f"exit_date_{h}"].dt.year==year)].copy()
   z=ridge[(ridge.horizon==h)&(ridge.year==year)]
   test=test.merge(z[["date","symbol","predicted_abs"]],on=["date","symbol"],how="inner",validate="one_to_one")
   assert len(test)>1200
   for f in ("vol20","range5","ewma_abs_r1_20"):
    ratio=(train.groupby("symbol").abs_target.sum() / train.groupby("symbol")[f].sum()).to_dict()
    test["bench_"+f]=np.maximum(0,test[f] * test.symbol.map(ratio))
   for r in test.itertuples():
    rows.append({"date":r.date,"symbol":r.symbol,"year":year,"horizon":h,"realized_abs":r.abs_target,
       "ridge":r.predicted_abs,"cal_vol20":r.bench_vol20,
       "cal_range5":r.bench_range5,"cal_ewma20":r.bench_ewma_abs_r1_20})
 preds=pd.DataFrame(rows)
 summary=[]
 for h,g in preds.groupby("horizon"):
  mse=lambda col:np.mean((g[col]-g.realized_abs)**2)
  loss=(g.ridge-g.realized_abs)**2-(g.cal_vol20-g.realized_abs)**2
  d=g[["date"]].copy();d["loss_diff"]=loss
  hac=risk.hac_dates(d)
  years={int(year):float(1-np.mean((k.ridge-k.realized_abs)**2)/np.mean((k.cal_vol20-k.realized_abs)**2)) for year,k in g.groupby("year")}
  summary.append({"horizon":h,"n_rows":len(g),"days":hac["daily_N"],
   "mse_cal_vol20":mse("cal_vol20"),"mse_cal_range5":mse("cal_range5"),"mse_cal_ewma20":mse("cal_ewma20"),
   "mse_ridge_combined":mse("ridge"),"relative_improvement_vs_cal_vol20":1-mse("ridge")/mse("cal_vol20"),
   "delta_loss_mean_daily":hac["mean_date_diff"],"p_two_sided":hac["p"],
   "ci95_lo":hac["ci_lo"],"ci95_hi":hac["ci_hi"],
   "positive_years":sum(v>0 for v in years.values()),
   **{f"improvement_{k}":v for k,v in years.items()}})
 scores=pd.DataFrame(summary).sort_values("horizon")
 # Exact Benjamini-Hochberg adjustment for the preregistered three-test family.
 ps=scores.p_two_sided.to_numpy()
 order=np.argsort(ps);adjusted=np.ones(3);minimum=1.0
 for pos in range(2,-1,-1):
  j=order[pos];minimum=min(minimum,float(ps[j])*3/(pos+1));adjusted[j]=minimum
 scores["q_BH3"]=adjusted
 scores["confirmed_ridge_superiority"]=(scores.q_BH3<.05)&(scores.positive_years>=2)&(scores.relative_improvement_vs_cal_vol20>0)
 od=Path(a.out);od.mkdir(parents=True,exist_ok=True)
 preds.to_csv(od/"DYNAMIC_BENCHMARK_PREDICTIONS.csv",index=False)
 scores.to_csv(od/"DYNAMIC_BASELINE_ROBUSTNESS_SCORECARD.csv",index=False)
 receipt={"experiment_id":prereg["experiment_id"],"prereg_sha256":hashlib.sha256(Path(a.prereg).read_bytes()).hexdigest(),
   "risksource_sha256":hashlib.sha256(Path(a.riskpred).read_bytes()).hexdigest(),
   "source":source,"holdout_2025_plus_used":False,"confirmed_superiority_count":int(scores.confirmed_ridge_superiority.sum()),
   "scope":"DEV_ONLY_RISK_NOT_TRADING_ALPHA"}
 (od/"DYNAMIC_ROBUSTNESS_EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
 return receipt,scores

if __name__=="__main__":
 r,s=main()
 print(json.dumps(r,indent=2))
 print(s.to_string(index=False))
