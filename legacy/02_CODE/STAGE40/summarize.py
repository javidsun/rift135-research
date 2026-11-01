import json
from pathlib import Path
import numpy as np
import pandas as pd

def run(out):
    p=Path(out);d=pd.read_csv(p/'ALL_PREDICTIONS.csv');v=d[d.role=='validation'];bins=[]
    for (h,fold),g in v.groupby(['horizon','fold']):
        for m in [c for c in d if c.endswith(('_raw','_calibrated'))]:
            b=np.minimum((g[m]*10).astype(int),9)
            for i in range(10):
                z=g[b==i]
                if len(z):bins.append(dict(horizon=h,fold=fold,model=m,bin_left=i/10,n=len(z),mean_probability=z[m].mean(),observed_frequency=z.y.mean()))
    pd.DataFrame(bins).to_csv(p/'RELIABILITY_BINS.csv',index=False)
    scores=pd.read_csv(p/'FOLD_METRICS.csv');raw=scores[(scores.model=='sun_raw')&(scores.fold!='final_2024')]
    gap=raw.pivot(index=['fold','horizon'],columns='role',values=['brier','log_loss','auc']);gap.columns=['_'.join(x) for x in gap.columns];gap['brier_validation_minus_train']=gap.brier_validation-gap.brier_train;gap.to_csv(p/'TRAIN_VALIDATION_GAP.csv')
    d.groupby(['fold','role','horizon']).y.agg(['count','sum','mean']).to_csv(p/'LABEL_DISTRIBUTION.csv')
    # Risk results by year/regime; no significance or efficacy claim.
    risk=[]
    for (h,fold,regime),g in v.groupby(['horizon','fold','regime']):
        for m in ['risk_sun','risk_mean','risk_vol']:
            e=g[m]-abs(g.gross_return);risk.append(dict(horizon=h,fold=fold,regime=regime,model=m,n=len(g),mae=abs(e).mean(),mse=(e**2).mean(),bias=e.mean()))
    pd.DataFrame(risk).to_csv(p/'RISK_YEAR_REGIME.csv',index=False)
    risk_ci=[]
    for h,g in v.groupby('horizon'):
        g=g.sort_values('date');n=len(g);rng=np.random.default_rng(40)
        for base in ['risk_mean','risk_vol']:
            a=(abs(g.risk_sun-abs(g.gross_return))-abs(g[base]-abs(g.gross_return))).to_numpy();boot=[]
            for _ in range(1000):
                ix=np.concatenate([np.arange(s,s+10)%n for s in rng.integers(n,size=(n+9)//10)])[:n];boot.append(a[ix].mean())
            risk_ci.append(dict(horizon=h,baseline=base,delta_mae=a.mean(),ci_low=np.quantile(boot,.025),ci_high=np.quantile(boot,.975),status='EXPLORATORY_REUSED_DEV_NO_PROMOTION'))
    pd.DataFrame(risk_ci).to_csv(p/'RISK_PAIRED_BOOTSTRAP.csv',index=False)
    report={'primary_hypothesis':'SUN market-only direction improves fixed baselines','outcome':'NOT_SUPPORTED_REJECT_PROMOTION','direction_brier_vs_fixed_0_5':'WORSE_ALL_THREE_HORIZONS','raw_auc':'BELOW_0_5_ALL_THREE_POOLED_HORIZONS','calibration':'Brier improves h1,h3; h5 worsens slightly; no calibrator promotion','risk':'lower pooled MAE vs mean and Vol20; exploratory only, no prior Ridge matched-target comparison','control':'permuted SUN lower Brier than genuine SUN in all horizons; no robust directional learning evidence','multiple_testing':'all contrasts descriptive/exploratory; no significant-alpha claim','heldout':'2025+ excluded from features training and scoring; no independent fresh holdout','historical_PIT':'BLOCKED_RAW_RETRIEVED_2026_NO_VINTAGE_ARRIVAL_HISTORY','trading':'NO_GO'}
    (p/'RESEARCH_DECISION.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--out',required=True);args=a.parse_args();run(args.out)
