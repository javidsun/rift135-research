"""Independent static-prior baseline invariants; DEV-only and no holdout."""
import sys,os
from pathlib import Path
import numpy as np,pandas as pd,yaml
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from stage36_static_prior import run

def test_prereg_scope_and_static_prior_source():
    p=Path(os.environ.get('RIFT135_STAGE36_PREREG_STATIC','/mnt/data/rift135_oct28/stage36/research/PREREGISTRATION_STATIC_BASELINE.yaml'))
    r=yaml.safe_load(p.read_bytes())
    assert r['status']=='PREREGISTERED_BEFORE_SCORING' and r['no_2025_plus_access']
    assert r['horizons']==[1,3,5]

def test_static_prior_primary_reproducible():
    out=Path(os.environ.get('RIFT135_STAGE36_OUTPUT','/mnt/data/rift135_oct28/stage36/derived'))
    a=pd.read_csv(out/'DEV_STATIC_PRIOR_PRIMARY.csv')
    b=pd.read_csv(out/'DEV_STATIC_PRIOR_DAILY.csv')
    assert len(a)==3 and set(a.horizon)=={1,3,5}
    assert b.date.max()<'2025-01-01'
    for row in a.itertuples():
        f=b[b.horizon==row.horizon]
        assert abs(f.paired_delta.mean()-row.mean_delta)<1e-10

def test_static_prior_bh_three_and_annual_scope():
    out=Path(os.environ.get('RIFT135_STAGE36_OUTPUT','/mnt/data/rift135_oct28/stage36/derived'))
    a=pd.read_csv(out/'DEV_STATIC_PRIOR_PRIMARY.csv')
    y=pd.read_csv(out/'DEV_STATIC_PRIOR_ANNUAL.csv')
    assert len(y)==9 and set(y.year)=={2022,2023,2024}
    assert np.all(a.q_BH3.to_numpy()>=a.p_two_sided.to_numpy()-1e-12)
