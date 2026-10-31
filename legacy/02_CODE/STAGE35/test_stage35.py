"""RIFT-135 Stage35 QA: fixed holdout, historical reproduction, provenance and blocked trading claims."""
import io,zipfile,hashlib,json,sys
from pathlib import Path
import numpy as np,pandas as pd,pytest,yaml
ROOT=Path(__file__).resolve().parent
R=ROOT/'results'
MASTER=ROOT.parent/'RIFT135_Independent_Research_Master_v0.40_2026-10-27.zip'
sys.path.insert(0,str(ROOT))
import holdout_v041 as stage35

@pytest.fixture(scope='module')
def preds():return pd.read_csv(R/'FROZEN_HOLDOUT_RISK_PREDICTIONS.csv',parse_dates=['date'])
@pytest.fixture(scope='module')
def led():return pd.read_csv(R/'FROZEN_HOLDOUT_EQUAL_NOTIONAL_LEDGER.csv',parse_dates=['date'])
@pytest.fixture(scope='module')
def score():return pd.read_csv(R/'PRIMARY_HOLDOUT_SCORECARD.csv')


def test_prereg_hash_before_decode():
 x=ROOT/'PREREGISTRATION_HOLDOUT_v041_AMENDED.yaml'
 assert hashlib.sha256(x.read_bytes()).hexdigest()=='61e3ccd2b2d7e09b340c21c986dd47f2639082f6496521de28ea652016670a9c'
 assert yaml.safe_load(x.read_text())['primary']['horizons']==[1,3]

def test_parent_archive_hash():
 assert hashlib.file_digest(open(MASTER,'rb'),'sha256').hexdigest()=='3c56d9697d5ee7e39c5e294d6037e163358a8522600c656aa5bf39deb3d45d4e'

def test_historical_dev_model_reproduction():
 import stage32_experiment as base,stage32_risk_experiment as risk
 with zipfile.ZipFile(MASTER) as z:
  d=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv')))
  old=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE32/RISK_PREDICTIONS_AND_ERRORS.csv')))
 p=base.make_panel(d);a=risk.select_inputs(p,1)
 tr=a[(a.date.dt.year<2024)&(a.exit_date_1.dt.year<2024)]
 te=a[(a.date.dt.year==2024)&(a.exit_date_1.dt.year==2024)]
 yy=risk.fit_predict(tr,te,('vol20','range5'),sorted(d.symbol.unique()))
 w=te[['date','symbol']].copy();w['date']=w.date.dt.strftime('%Y-%m-%d');w['yhat']=yy
 ref=old[(old.year==2024)&(old.horizon==1)&(old.method=='RIDGE_VOL20_RANGE5')]
 j=w.merge(ref[['date','symbol','predicted_abs']],on=['date','symbol'],validate='one_to_one')
 assert len(j)==len(ref)==2761
 np.testing.assert_allclose(j.yhat,j.predicted_abs,atol=1e-10)

def test_21_original_receipts_and_no_unauthorized_data():
 d=pd.read_csv(R/'RAW_2025_2026_VERIFIED_RECEIPTS.csv')
 assert len(d)==21 and d.rows.sum()==3823388 and d.receipt_verified.all()
 assert set(d.year)=={2025,2026}

def test_close_reference_fixed():
 r=json.loads((R/'HOLDOUT_EXECUTION_RECEIPT.json').read_text())
 assert r['input_quality']['raw_reference_discrepancy_counts']=={'open':0,'close':0}
 assert r['input_quality']['adjusted_close_max_abs_error']<1e-10
 assert r['input_quality']['quality_gate_days']==4765

def test_both_preregs_preserved_and_late_qafix_reported():
 assert (ROOT/'PREREGISTRATION_HOLDOUT_v041.yaml').exists()
 txt=(ROOT/'POST_ACCESS_QA_AMENDMENT.md').read_text()
 assert 'AFTER an initial holdout score' in txt and '2025-07-03' in txt

def test_forecast_targets_match_signed_proxy(preds):
 assert np.max(abs(preds.realized_abs-abs(preds.signed_gross_proxy)))<1e-12
 assert len(preds)==13536

def test_no_2025_training(preds):
 r=json.loads((R/'HOLDOUT_EXECUTION_RECEIPT.json').read_text())
 assert r['postholdout_retraining'] is False
 assert all(int(x['training_end'][:4])<=2024 for x in r['train_and_test'])
 assert preds.date.min().year==2025 and preds.date.max().year==2026

def test_no_duplicate_pred_horizons(preds):
 assert set(preds.horizon)=={1,3,5}
 assert not preds.duplicated(['date','symbol','horizon']).any()

def test_matched_exposure_all_dates(led):
 assert led.exposure_gap.max()<1e-9
 a=led.groupby(['date','horizon']).agg(r=('w_ridge','sum'),b=('w_calvol','sum'))
 assert abs(a.r-a.b).max()<1e-9

def test_weights_caps(led):
 for col in ['w_ridge','w_calvol']:
  assert led[col].between(.5-1e-12,1.5+1e-12).all()

def test_brier_not_pnl_claim(led):
 assert (led.ridge_risk_loss>=0).all() and (led.baseline_risk_loss>=0).all()
 assert 'true_bid_ask' not in led.columns

def test_primary_only_one_and_three(score):
 assert score.horizon.tolist()==[1,3,5]
 assert score.loc[score.horizon==5,'q_bh2_primary'].isna().all()
 assert score.loc[score.horizon==5,'preregistered_holdout_pass'].eq(False).all()

def test_primary_exact_math(score,led):
 from stage34_exposure_match import hac,bh
 qlist=[]
 for h in (1,3):
  g=led[led.horizon==h]
  s=score[score.horizon==h].iloc[0]
  d=g.groupby('date').paired_delta.mean().to_numpy()
  x=hac(d,10)
  assert abs(float(s.p_two_sided)-float(x['p_two_sided']))<1e-8
  qlist.append(x['p_two_sided'])
 np.testing.assert_allclose(bh(qlist),score[score.horizon.isin([1,3])].q_bh2_primary,atol=1e-8)

def test_both_years_positive(score):
 p=score[score.horizon.isin([1,3])]
 assert p.improve_year_2025_pct.gt(0).all() and p.improve_year_2026_pct.gt(0).all()

def test_no_trading_promotion():
 r=json.loads((R/'HOLDOUT_EXECUTION_RECEIPT.json').read_text())
 assert not r['trading_live_approval'] and not r['dividend_adjusted_total_return']
 assert r['historical_verified_bidask_rows']==0 and r['macro_model_rows']==0

def test_all_three_horizons_covered(led):
 assert set(led.horizon)=={1,3,5} and led.date.max()<=pd.Timestamp('2026-09-30')

def test_2026_is_partial_year(led):
 assert led[led.date.dt.year==2026].date.max()<=pd.Timestamp('2026-09-30')

def test_original_unchanged_preregistered_loss_formula():
 reg=yaml.safe_load((ROOT/'PREREGISTRATION_HOLDOUT_v041_AMENDED.yaml').read_text())
 assert '(w * abs(next_open_to_h_close_return)' in reg['primary']['loss']
 assert reg['primary']['multiplicity']=='Benjamini-Hochberg across the two primary horizon tests'

def test_no_total_return_or_alfred_leak(preds):
 assert not any('alfred' in x.lower() or 'dividend' in x.lower() for x in preds.columns)

def test_calendar_early_close_gate_in_script():
 t=(ROOT/'holdout_v041.py').read_text()
 assert "EARLY_2025={'2025-07-03','2025-11-28','2025-12-24'}" in t
 assert "'13:00'" in t
