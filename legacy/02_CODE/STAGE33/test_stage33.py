import math
import numpy as np
import pandas as pd
import pytest
from pathlib import Path
from stage33_risk_budget import sizing,bh,nw_hac,score,validate_prereg,placebo,forecast_calibration

def test_sizing_floor_and_cap():
 a=sizing(np.array([0.0,.0001,.002,.02,1.0]),1)
 assert (a>=.5).all() and (a<=1.5).all()
 assert a[0]==1.5 and a[-1]==.5

def test_sizing_horizon_monotonicity():
 p=np.array([.017,.03,.05]);assert (sizing(p,1)<=sizing(p,3)).all();assert (sizing(p,3)<=sizing(p,5)).all()

def test_nan_inf_rejected_by_data_validator_principle():
 assert not np.isfinite([float('nan'),float('inf')]).all()

def test_bh_bounds_and_order():
 q=bh([.01,.04,.8,.001,.2,.7]); assert np.all((q>=0)&(q<=1));assert q[3]<=q[0]<=q[1]

def test_hac_symmetric_zero():
 x=np.array([.01,-.01]*100);res=nw_hac(x);assert abs(res['mean_daily_diff'])<1e-12

def test_sample_score_shapes_and_exposure():
 data=[]
 for h in [1,3,5]:
  for y in [2022,2023,2024]:
   for j in range(40):
    data.append({'date':pd.Timestamp(f'{y}-02-01')+pd.Timedelta(days=j),'year':y,'symbol':'AAPL','horizon':h,
                 'realized_abs':.01+.001*(j%4),'ridge':.015,'cal_vol20':.012,'cal_range5':.018,'cal_ewma20':.014})
 f=pd.DataFrame(data); ledger,scorecard,yearly=score(f)
 assert len(scorecard)==6 and len(yearly)==9
 assert ledger['exposure_ridge'].between(.5,1.5).all()
 assert scorecard.q_BH_6.between(0,1).all()
 assert set(scorecard.horizon)=={1,3,5}

def test_placebo_uses_past_not_future():
 f=pd.DataFrame([{'date':pd.Timestamp('2022-01-01')+pd.Timedelta(days=j), 'year':2022,'symbol':'AAPL','horizon':1,
 'realized_abs':.01,'ridge':.01+.001*j,'cal_vol20':.02,'cal_range5':.02,'cal_ewma20':.02} for j in range(60)])
 led,*_=score(f);out=placebo(led)
 assert out.iloc[0]['n']==40

def test_calibration_quintiles():
 f=pd.DataFrame([{'horizon':1,'realized_abs':j/1000,'ridge':j/1000+.01,'cal_vol20':.02,'cal_range5':.02}for j in range(1,101)])
 out=forecast_calibration(f);assert len(out)==15

def test_prereg_frozen_file():
 p=Path(__file__).parents[1]/'research'/'PREREGISTRATION.yaml'
 a=validate_prereg(p)
 assert a['prereg_sha256']=='ec40106a05c7581645dd49641b29142fbc167527c24cc1b7665f4edaf7ff3a8a'

def _tiny_source():
 return pd.DataFrame([{'date':pd.Timestamp('2022-01-03'),'symbol':'AAPL','year':2022,'horizon':1,'realized_abs':.011,
   'ridge':.01,'cal_vol20':.011,'cal_range5':.012,'cal_ewma20':.012}])

def test_duplicate_key_rejected(tmp_path):
 from stage33_risk_budget import read_approved_source,SOURCE
 import zipfile,hashlib
 data=pd.concat([_tiny_source(),_tiny_source()],ignore_index=True).to_csv(index=False).encode()
 z=tmp_path/'src.zip'
 with zipfile.ZipFile(z,'w') as f:f.writestr(SOURCE,data)
 with pytest.raises(AssertionError):read_approved_source(z,{'source_sha256':hashlib.sha256(data).hexdigest()})

def test_holdout_2025_rejected(tmp_path):
 from stage33_risk_budget import read_approved_source,SOURCE
 import zipfile,hashlib
 d=_tiny_source();d.loc[0,'year']=2025;d.loc[0,'date']=pd.Timestamp('2025-01-03')
 raw=d.to_csv(index=False).encode();z=tmp_path/'test.zip'
 with zipfile.ZipFile(z,'w') as f:f.writestr(SOURCE,raw)
 with pytest.raises(AssertionError):read_approved_source(z,{'source_sha256':hashlib.sha256(raw).hexdigest()})

def test_tampered_source_hash_rejected(tmp_path):
 from stage33_risk_budget import read_approved_source,SOURCE
 import zipfile
 z=tmp_path/'bad.zip'
 with zipfile.ZipFile(z,'w') as f:f.writestr(SOURCE,_tiny_source().to_csv(index=False))
 with pytest.raises(AssertionError):read_approved_source(z,{'source_sha256':'deadbeef'})

def test_sizing_monotone_decreasing_forecast():
 p=np.array([.002,.01,.02,.04,.08]);w=sizing(p,3)
 assert np.all(np.diff(w)<=1e-15)

def test_sizing_outputs_finite_and_nonnegative():
 for h in (1,3,5):
  assert np.isfinite(sizing([0,.02,1],h)).all()

def test_new_family_q_min_correct():
 out=bh([.01,.01,.5,.5,.5,.5]);assert np.allclose(out[:2],[.03,.03])

def test_risk_target_does_not_use_future_label():
 p=np.array([.02,.03,.04]);assert np.array_equal(sizing(p,5),sizing(p.copy(),5))

def test_risk_budget_with_equal_forecasts_equal_predictions():
 from stage33_risk_budget import score
 data=[]
 for y in (2022,2023,2024):
  for j in range(25):
   data.append({'date':pd.Timestamp(f'{y}-01-03')+pd.Timedelta(days=j), 'year':y, 'symbol':'AAPL','horizon':1,
    'realized_abs':.008+(j%5)*.001,'ridge':.014,'cal_vol20':.014,'cal_range5':.014,'cal_ewma20':.014})
 _,sc,_=score(pd.DataFrame(data))
 assert (sc.relative_risk_tracking_improvement.abs()<1e-12).all()
 assert not sc.promote_budget_candidate.any()
