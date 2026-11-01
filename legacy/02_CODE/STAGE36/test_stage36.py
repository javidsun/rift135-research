"""Independent invariants for Stage36; never decode protected holdout."""
import sys,os
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from stage36_rank_calibration import bh,corr,hac,read_dev,daily_ranks,score

def test_bh_nine_monotone():
    a=np.array([.001,.002,.01,.02,.04,.2,.3,.5,.9]);q=bh(a)
    assert np.all(q>=a-1e-12) and np.all(np.diff(q)>=-1e-12)

def test_spearman_identity_and_inverse():
    assert corr([1,2,3,4],[1,2,3,4])==pytest.approx(1.)
    assert corr([1,2,3,4],[4,3,2,1])==pytest.approx(-1.)

def test_hac_zero_constant():
    v=hac(np.zeros(40));assert v['p_two_sided']==1 and v['mean_delta']==0

def test_daily_rank_permutation_invariant_except_placebo():
    d=pd.DataFrame({'horizon':[1]*11,'date':pd.to_datetime(['2022-01-03']*11),'symbol':[str(i) for i in range(11)],
      'realized_abs':np.arange(1,12)/1000.,'ridge':np.arange(1,12)/1000.,
      'cal_vol20':np.arange(11,0,-1)/1000.,'cal_range5':np.arange(1,12)/1000.,'cal_ewma20':np.arange(1,12)/1000.})
    d=pd.concat([d.assign(horizon=h) for h in (1,3,5)],ignore_index=True)
    x,_=daily_ranks(d);y,_=daily_ranks(d.sample(frac=1,random_state=11))
    assert x.rank_ridge.iloc[0]==pytest.approx(y.rank_ridge.iloc[0])
    assert x.rank_cal_vol20.iloc[0]==pytest.approx(-1.)

def test_no_lookahead_data_columns_in_script():
    s=(HERE/'stage36_rank_calibration.py').read_text()
    assert "z.read(SOURCE)" in s
    assert "2025-01-01" in s
    assert 'np.roll' in s

def test_frozen_data_preconditions(master,prereg):
    d,m=read_dev(master,prereg)
    assert len(d)==24552 and d.date.max().year==2024
    assert m['source_rows']==24552

@pytest.fixture(scope='module')
def master():
    return Path(os.environ.get('RIFT135_STAGE36_MASTER','/mnt/data/rift135_oct28/RIFT135_Independent_Research_Master_v0.41_2026-10-27.zip'))

@pytest.fixture(scope='module')
def prereg():
    return Path(os.environ.get('RIFT135_STAGE36_PREREG','/mnt/data/rift135_oct28/stage36/research/PREREGISTRATION.yaml'))
