"""Dev-only independent test against static ticker risk rank; no 2025+ decode."""
import argparse,zipfile,io,hashlib,json
from pathlib import Path
import pandas as pd,numpy as np,yaml
from stage36_rank_calibration import corr,hac
SOURCE='08_DERIVED/STAGE32/RISK_PREDICTIONS_AND_ERRORS.csv'

def run(master,prereg,out):
    reg=yaml.safe_load(Path(prereg).read_bytes())
    assert reg['status']=='PREREGISTERED_BEFORE_SCORING' and reg['source_member']==SOURCE
    with zipfile.ZipFile(master) as z:b=z.read(SOURCE)
    d=pd.read_csv(io.BytesIO(b),parse_dates=['date'])
    assert d.date.max()<pd.Timestamp('2025-01-01')
    d=d[d.method=='RIDGE_VOL20_RANGE5'].copy()
    assert len(d)==24552 and not d.duplicated(['date','symbol','horizon']).any()
    rows=[]
    for (h,dt),g in d.groupby(['horizon','date'],sort=True):
        if len(g)<8:continue
        y=g.realized_abs.to_numpy();a=corr(g.predicted_abs.to_numpy(),y);c=corr(g.baseline_symbol_mean.to_numpy(),y)
        if np.isfinite(a) and np.isfinite(c):rows.append({'date':dt.date().isoformat(),'year':int(dt.year),'horizon':int(h),'ridge_corr':a,'symbol_prior_corr':c,'paired_delta':a-c})
    daily=pd.DataFrame(rows)
    res=[];annual=[]
    for h,g in daily.groupby('horizon'):
        t=hac(g.paired_delta)
        res.append({'horizon':h,'ridge_mean':float(g.ridge_corr.mean()),'static_symbol_prior_mean':float(g.symbol_prior_corr.mean()),**t})
        for year,x in g.groupby('year'):annual.append({'horizon':h,'year':year,'n_days':len(x),'paired_delta_mean':float(x.paired_delta.mean())})
    score=pd.DataFrame(res)
    # BH across exactly three primary horizon tests.
    ps=score.p_two_sided.to_numpy();idx=np.argsort(ps);q=np.ones(3);best=1.
    for k in range(2,-1,-1):
        i=idx[k];best=min(best,float(ps[i])*3/(k+1));q[i]=best
    score['q_BH3']=q
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    for name,frame in [('DEV_STATIC_PRIOR_DAILY.csv',daily),('DEV_STATIC_PRIOR_PRIMARY.csv',score),('DEV_STATIC_PRIOR_ANNUAL.csv',pd.DataFrame(annual))]:frame.to_csv(out/name,index=False,float_format='%.12g')
    receipt={'source_sha256':hashlib.sha256(b).hexdigest(),'prereg_sha256':hashlib.sha256(Path(prereg).read_bytes()).hexdigest(),'dev_rows':len(d),'max_date':str(d.date.max().date()),'primary_tests':3,'q_lt_05':int((q<.05).sum()),'holdout_decoded':False,'trading':'NO_GO'}
    (out/'DEV_STATIC_PRIOR_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(score.to_string(index=False));print(pd.DataFrame(annual).to_string(index=False));return receipt
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--prereg',required=True);p.add_argument('--out',required=True);a=p.parse_args();run(a.master,a.prereg,a.out)
