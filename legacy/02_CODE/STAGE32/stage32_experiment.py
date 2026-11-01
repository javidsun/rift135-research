"""RIFT-135 Stage32 prespecified DEV-only evaluation. No 2025+ read.

Run: python stage32_experiment.py --master MASTER_v037.zip --out /some/path
"""
from __future__ import annotations
import argparse, hashlib, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

SOURCE="08_DERIVED/STAGE31/DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv"
PARENT_RECEIPT="08_DERIVED/STAGE31/DEV_EXECUTION_RECEIPT.json"
RAW_RECEIPTS="08_DERIVED/STAGE31/DEV_60_RAW_RECEIPTS.csv"
PREREG_NAME="PREREGISTRATION.yaml"
SPLITS={
 'AAPL':[('2020-08-31',4)], 'TSLA':[('2020-08-31',5),('2022-08-25',3)],
 'NVDA':[('2021-07-20',4),('2024-06-10',10)], 'AMZN':[('2022-06-06',20)],
 'GOOGL':[('2022-07-18',20)], 'AVGO':[('2024-07-15',10)]
}
METHODS=("REV1_TOP2","GAP_REV_TOP2","LOW_VOL20_TOP2","MOM5_DIV_VOL20_TOP2")
HORIZONS=(1,3,5)
YEARS=(2022,2023,2024)

def hac_t(x,lags):
    x=np.asarray(x,dtype=float)
    if len(x)<30 or not np.isfinite(x).all():raise ValueError("insufficient clean days")
    n=len(x);mean=float(np.mean(x)); u=x-mean
    lr=float(np.dot(u,u)/n)
    for k in range(1,min(n-1,lags)+1):
        lr+=2*(1-k/(lags+1))*float(np.dot(u[k:],u[:-k])/n)
    se=float(np.sqrt(max(0,lr)/n))
    p=float(2*norm.sf(abs(mean/se))) if se>0 else 1.
    return {"n":n,"mean":mean,"se":se,"t":mean/se if se else None,"p":p}

def bh_adjust(ps):
    ps=np.asarray(ps,dtype=float)
    assert len(ps)==12 and np.isfinite(ps).all()
    m=len(ps); idx=np.argsort(ps); out=np.ones(m); best=1.
    for rank in range(m-1,-1,-1):
        i=idx[rank];best=min(best,ps[i]*m/(rank+1));out[i]=best
    return out

def load_source(master):
    with zipfile.ZipFile(master) as z:
        raw=z.read(SOURCE)
        rec=json.loads(z.read(PARENT_RECEIPT))
        receipts=pd.read_csv(io.BytesIO(z.read(RAW_RECEIPTS)))
        assert rec['scope']=="DEV_ONLY_NOT_HOLDOUT" and rec["2025_plus_opened"] is False
        assert rec["raw_rows_verified"]==8995613 and len(receipts)==60
        assert sum(receipts.rows)==8995613
        assert set(receipts.year)==set(range(2020,2025))
    d=pd.read_csv(io.BytesIO(raw))
    assert len(d)==13838 and len(d.symbol.unique())==11
    assert d.date.min()=="2020-01-02" and d.date.max()=="2024-12-31"
    assert (d.date.str[:4].astype(int)<=2024).all()
    assert not d.duplicated(["date","symbol"]).any()
    assert (d.minutes>=180).all() and d[["open","close","high","low","volume"]].notna().all().all()
    assert (d[["open","close","high","low","volume"]]>0).all().all()
    return d,{"source_path":SOURCE,"source_sha256":hashlib.sha256(raw).hexdigest(),
        "source_rows":len(d),"parent_raw_receipts":len(receipts),"parent_raw_market_rows":int(sum(receipts.rows))}

def make_panel(d):
    d=d.copy()
    d["date"]=pd.to_datetime(d.date)
    d.sort_values(["symbol","date"],inplace=True)
    for col in ("open","close","high","low"):
        d["adj_"+col]=d[col].astype(float)
    for sym,events in SPLITS.items():
        for effective,ratio in events:
            mask=(d.symbol==sym)&(d.date<pd.Timestamp(effective))
            for col in ("open","close","high","low"):
                d.loc[mask,"adj_"+col]/=ratio
    parts=[]
    for sym,g in d.groupby("symbol",sort=False):
        g=g.copy().sort_values("date")
        g["r1"]=g.adj_close.pct_change(fill_method=None)
        g["gap"]=g.adj_open/g.adj_close.shift(1)-1
        g["mom5"]=g.adj_close.pct_change(5,fill_method=None)
        g["vol20"]=g.r1.rolling(20,min_periods=20).std()
        g["range5"]=((g.adj_high-g.adj_low)/g.adj_close).rolling(5,min_periods=5).mean()
        g["next_open"]=g.adj_open.shift(-1)
        for h in HORIZONS:
            g[f"exit_date_{h}"]=g.date.shift(-h)
            g[f"gross_{h}"]=g.adj_close.shift(-h)/g.next_open-1
        parts.append(g)
    return pd.concat(parts,ignore_index=True)

def eligible_date_panel(panel,h):
    a=panel[(panel.symbol!="QQQ")&(panel.date.dt.year.isin(YEARS))].copy()
    a=a[a[f"exit_date_{h}"].dt.year==a.date.dt.year]
    a=a[a[["r1","gap","mom5","vol20","range5",f"gross_{h}"]].notna().all(axis=1)]
    a=a[(a.vol20>0)&(a.next_open>0)]
    return a

def score(panel):
    results=[];trade_rows=[];regimes=[];concentration=[]
    q=panel[panel.symbol=="QQQ"].copy()
    q["qvol20"]=q.vol20
    q=q[["date","qvol20"]]
    for h in HORIZONS:
        a=eligible_date_panel(panel,h).merge(q,on="date",how="left",validate="many_to_one")
        for date,g in a.groupby("date"):
            if len(g)<8 or g.qvol20.isna().any():continue
            year=int(date.year)
            bench=float(g[f"gross_{h}"].mean())
            rankings={
                "REV1_TOP2":g.r1.mul(-1),
                "GAP_REV_TOP2":g.gap.mul(-1),
                "LOW_VOL20_TOP2":g.vol20.mul(-1),
                "MOM5_DIV_VOL20_TOP2":g.mom5/g.vol20,
            }
            for method,sc in rankings.items():
                b=g.assign(rank=sc).sort_values(["rank","symbol"],ascending=[False,True]).head(2)
                gross=float(b[f"gross_{h}"].mean())
                trade_rows.append({"horizon":h,"date":date.date().isoformat(),"year":year,"method":method,
                    "selected":"|".join(b.symbol),"eligible":len(g),
                    "selected_gross":gross,"eligible_equal_gross":bench,
                    "excess_gross":gross-bench,"net_excess_5bps":gross-bench-.001,"net_excess_10bps":gross-bench-.002,"net_excess_25bps":gross-bench-.005,"net_5bps":gross-.001,
                    "net_10bps":gross-.002,"net_25bps":gross-.005,"qvol20":float(g.qvol20.iloc[0])})
    trades=pd.DataFrame(trade_rows)
    assert len(trades)>0
    assert not trades.duplicated(["horizon","date","method"]).any()
    for (h,method),g in trades.groupby(["horizon","method"],sort=True):
        g=g.sort_values("date")
        t=hac_t(g.excess_gross,max(5,h))
        y=g.groupby("year").excess_gross.mean().to_dict()
        results.append({"horizon":h,"method":method,"n_days":t["n"],"mean_excess_gross":t["mean"],
            "nw_se":t["se"],"nw_t":t["t"],"p_two_sided":t["p"],
            "mean_gross":g.selected_gross.mean(),"mean_benchmark_gross":g.eligible_equal_gross.mean(),
            "positive_years":sum(val>0 for val in y.values()),
            "dev_2022":y.get(2022),"dev_2023":y.get(2023),"dev_2024":y.get(2024),
            "avg_net_5bps":g.net_5bps.mean(),"avg_net_10bps":g.net_10bps.mean(),
            "avg_net_25bps":g.net_25bps.mean()})
        for sym in set("|".join(g.selected).split("|")):
            concentration.append({"horizon":h,"method":method,"symbol":sym,
                "fraction_of_two_selections":sum(sym in z.split("|") for z in g.selected)/len(g)/2})
        # Regime boundary is learned solely from the TRAIN fold (all prior observed QQQ qvol20).
        for year,fold in g.groupby("year"):
            training=q[(q.date.dt.year<year)&(q.date.dt.year>=2020)].qvol20.dropna()
            median=float(training.median())
            for side,subset in (("LOW_QQQ_VOL",fold[fold.qvol20<=median]),("HIGH_QQQ_VOL",fold[fold.qvol20>median])):
                regimes.append({"horizon":h,"method":method,"year":year,"regime":side,
                    "training_median_qqq_vol20":median,"n":len(subset),
                    "mean_excess":subset.excess_gross.mean() if len(subset) else None})
    scorecard=pd.DataFrame(results).sort_values(["horizon","method"]).reset_index(drop=True)
    scorecard["q_BH_12"]=bh_adjust(scorecard.p_two_sided.to_numpy())
    scorecard["passed_FDR_5pct"]=scorecard.q_BH_12<.05
    scorecard["passed_all_three_years"]=scorecard.positive_years==3
    scorecard["promotable"]=False  # No licensed NBBO/fills, verified cost, independent holdout.
    assert len(scorecard)==12
    return scorecard,trades,pd.DataFrame(regimes),pd.DataFrame(concentration)

def shadow_vintage_qa(master,dates):
    # Date-only ALFRED vintage evidence is NOT a release timestamp.
    # This builds a separate restricted research diagnostic, never input to strategies.
    series=("CPIAUCSL","CPIAUCNS","PAYEMS","UNRATE","FEDFUNDS")
    out=[];end=max(dates)
    with zipfile.ZipFile(master) as z:
        for sym in series:
            name=f"12_STAGE30_REAL_ALFRED_VINTAGES/UPLOADED_DATA/data/alfred_full/{sym}_vintage_revisions_QUARANTINED.csv"
            df=pd.read_csv(io.BytesIO(z.read(name)),parse_dates=["observation_period","vintage_start_date","vintage_end_date"])
            assert df["known_at_time_status"].eq("UNKNOWN_QUARANTINED").all()
            assert df["for_model"].astype(str).str.lower().eq("false").all()
            assert not df.duplicated(["observation_period","vintage_start_date"]).any()
            eligible=df[(df.vintage_start_date<=end)&(df.vintage_start_date>=pd.Timestamp("2018-01-01"))]
            # Date-only overlaps can be understood; they cannot authorize a historical bar-level join.
            out.append({"series":sym,"raw_rows":len(df),"date_only_vintage_rows_through_dev":len(eligible),
                "distinct_vintage_dates_through_dev":eligible.vintage_start_date.nunique(),
                "intraday_publication_timestamp_verified":False,
                "model_eligible_records":0,"status":"PIT_QUARANTINED",
                "earliest_vintage_start":str(df.vintage_start_date.min().date())})
    return pd.DataFrame(out)

def main(argv=None):
    parser=argparse.ArgumentParser()
    parser.add_argument("--master",required=True)
    parser.add_argument("--out",required=True)
    parser.add_argument("--prereg",required=True)
    args=parser.parse_args(argv)
    import yaml
    p=Path(args.prereg)
    prereg=yaml.safe_load(p.read_text())
    assert prereg["status"]=="PREREGISTERED_PRE_SCORE" and prereg["registered_before_scoring"]
    assert prereg["new_primary_strategies"]==list(METHODS)
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    daily,source=load_source(Path(args.master))
    panel=make_panel(daily)
    scores,trades,regimes,concentration=score(panel)
    shadow=shadow_vintage_qa(Path(args.master),panel.date.unique())
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    scores.to_csv(out/"STAGE32_PRIMARY_SCORECARD.csv",index=False)
    trades.to_csv(out/"STAGE32_TRADE_LEDGER.csv",index=False)
    regimes.to_csv(out/"STAGE32_VOL_REGIME_SECONDARY.csv",index=False)
    concentration.to_csv(out/"STAGE32_SELECTION_CONCENTRATION.csv",index=False)
    shadow.to_csv(out/"STAGE32_ALFRED_SHADOW_QUARANTINE.csv",index=False)
    receipt={"experiment_id":prereg["experiment_id"],"preregistration_sha256":sha,
        "source":source,"scored_days_per_horizon":{str(h):int(scores[scores.horizon==h].n_days.min()) for h in HORIZONS},
        "primary_tests":12,"fdr_approved_count":int(scores.passed_FDR_5pct.sum()),
        "macro_admitted_to_model":False,"independent_holdout_used":False,
        "live_realistic_quotes_available":False,"verified_execution_costs":False,"go_live":False,
        "read_data_min_date":"2020-01-02","read_data_max_date":"2024-12-31",
        "outcome":"NO_GO" if not scores.passed_FDR_5pct.any() else "STILL_NO_GO_PENDING_REAL_EXECUTION"}
    (out/"STAGE32_EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
    return receipt,scores

if __name__=="__main__":
    r,s=main()
    print(json.dumps(r,indent=2))
    print(s[["horizon","method","n_days","mean_excess_gross","p_two_sided","q_BH_12","positive_years","avg_net_10bps"]].to_string(index=False))
