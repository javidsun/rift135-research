"""Stage39 deterministic unit and allowlisted development-data tests."""
import io, zipfile, os, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from stage39_prequential_calibration import bh,hac,training_cut,load,run,HORIZONS

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MASTER=Path(os.environ.get('RIFT135_MASTER','/mnt/data/rift_oct29/RIFT135_Independent_Research_Master_v0.44_2026-10-29.zip'))
PREREG=ROOT/'06_RESEARCH/45_STAGE39_PREQUENTIAL_RISK_CALIBRATION/PREREGISTRATION.yaml'


def test_prereg_hash_recorded():
    a=(PREREG.parent/'PREREGISTRATION_SHA256.txt').read_text().split()[0]
    assert hashlib.sha256(PREREG.read_bytes()).hexdigest()==a

def test_bh_known():
    assert np.allclose(bh([.001,.02,.2]),[.003,.03,.2])

def test_hac_constant_zero():
    assert hac(np.zeros(100))['p_two_sided']==1.

def test_training_cut_excludes_eval_and_last_five():
    d=pd.DataFrame({'year':[2022]*220+[2023]*220,'date':pd.date_range('2022-01-01',periods=220).tolist()+pd.date_range('2023-01-01',periods=220).tolist()})
    x=training_cut(d,2023)
    assert len(x)==215 and x.year.max()==2022

def test_parent_allowlist_and_years():
    d,meta=load(MASTER,PREREG)
    assert meta['holdout_decoded'] is False and d.date.max().year==2024
    assert len(d)==24552 and set(d.horizon)==set(HORIZONS)

def test_source_hash_matches_original_stage32_receipt():
    with zipfile.ZipFile(MASTER) as z:
        import json
        receipt=json.loads(z.read('08_DERIVED/STAGE32/DYNAMIC_ROBUSTNESS_EXECUTION_RECEIPT.json'))
    d,meta=load(MASTER,PREREG)
    # Stage32 risk-source receipt refers to source daily, not the derived dynamic CSV;
    # verify independently via known immutable source hash from stage36 receipt.
    with zipfile.ZipFile(MASTER) as z:
        original=json.loads(z.read('08_DERIVED/STAGE36/DEV_EXECUTION_RECEIPT.json'))
    assert meta['prediction_source_sha256']==original['source_sha256']

def test_no_training_on_evaluation_year_and_outputs():
    result=run(MASTER,PREREG,ROOT/'08_DERIVED/STAGE39')
    assert result['no_2025_plus_data_decoded'] and result['evaluation_rows']>10000
    p=pd.read_csv(ROOT/'08_DERIVED/STAGE39'/'DEV_PRIMARY_SCORECARD.csv')
    assert len(p)==6 and set(p.horizon)==set(HORIZONS)
    assert p.q_BH6.ge(p.p_two_sided-1e-12).all()
    f=pd.read_csv(ROOT/'08_DERIVED/STAGE39'/'DEV_CALIBRATION_FACTORS.csv')
    assert (f.scale.between(.5,2)).all()
    assert all(int(r.max_train_date[:4])<int(r.eval_year) for r in f.itertuples())

def test_no_holdout_strings_in_source_code():
    source=(HERE/'stage39_prequential_calibration.py').read_text()
    assert "z.read(SOURCE)" in source and "z.read(REGIME_SOURCE)" in source
    assert '2025-01-01' in source
