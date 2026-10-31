#!/usr/bin/env python3
"""Non-causal 10-event exploratory correlation, expressly NOT point-in-time valid.
No prediction, no alpha claim; test all 1/3/5 horizons without winner selection.
"""
from pathlib import Path
import zipfile,io,csv,json,argparse
import numpy as np
from scipy.stats import spearmanr,pearsonr

def run(master,study,outdir):
 with zipfile.ZipFile(master) as z:
  content=z.read('06_RESEARCH/11_STAGE07_EXPECTATIONS_RECOVERY/HISTORICAL_EXPECTATIONS_LEDGER_v0_8.csv').decode('utf8')
 previews={r['event_id']:r for r in csv.DictReader(io.StringIO(content))}
 with open(study,encoding='utf8') as f: events=list(csv.DictReader(f))
 results=[]
 for k in (1,3,5):
  tuples=[]
  for ev in events:
   actual=previews[ev['event_id']].get('reported_estimate_deviation_pct')
   excess=ev[f'simple_excess_{k}d']
   if actual and excess:
    tuples.append((ev['event_id'],float(actual),float(excess)))
  x=np.array([r[1] for r in tuples]); y=np.array([r[2] for r in tuples]);n=len(x)
  pr,pp=pearsonr(x,y) if n>=3 else (None,None)
  sr,sp=spearmanr(x,y) if n>=3 else (None,None)
  # Null relabeling: shuffling historical 'surprise' on all events, not model training.
  rng=np.random.default_rng(20261026+k)
  if n>=3:
   perms=10000
   greater=0
   for _ in range(perms):
    yy=rng.permutation(y)
    r=np.corrcoef(x,yy)[0,1]
    if abs(r)>=abs(pr):greater+=1
   perm_p=(greater+1)/(perms+1)
  else:perm_p=None
  results.append({'horizon_days':k,'n_events':n,
   'pearson_r':None if pr is None else round(float(pr),6),
   'pearson_asymptotic_p':None if pp is None else round(float(pp),6),
   'spearman_rho':None if sr is None else round(float(sr),6),
   'spearman_asymptotic_p':None if sp is None else round(float(sp),6),
   'two_sided_permutation_p_10k':None if perm_p is None else round(float(perm_p),6),
   'exploratory_not_point_in_time':True,
   'selected_retrospectively':True})
 result={'scores':results,'interpretation':'DESCRIPTIVE_EXPLORATORY_ONLY; 10 earnings examples not randomly chosen. Consensus newspaper preview not immutable vendor historical vintage. SEC filing accepted is not first public release. Overlapping events. No causal inference or tradable alpha. p-values not corrected for hypotheses/multiple comparisons.',
  'events':len(events),'three_horizons_predeclared':True}
 out=Path(outdir)/'NONPIT_SURPRISE_VS_FORWARD_EXCESS_RESEARCH_ONLY.json'
 out.write_text(json.dumps(result,indent=2))
 print(json.dumps(result,indent=2))
 return result

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--event-study',required=True);p.add_argument('--output',required=True)
 a=p.parse_args();run(a.master,a.event_study,a.output)
