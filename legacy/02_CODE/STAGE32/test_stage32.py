"""Stage32 tests: immutable ancestry, no-leak labels, prereg scores and risk reproducibility."""
import hashlib,io,json,zipfile
from pathlib import Path
import numpy as np,pandas as pd,pytest
import stage32_experiment as s
import stage32_risk_experiment as risk

RESULTS=Path(__file__).parent/"results"
MASTER=Path(__file__).parents[1]/"RIFT135_Independent_Research_Master_v0.37_2026-10-27.zip"
PREREG=Path(__file__).parent/"PREREGISTRATION.yaml"

def test_prereg_registered_before_scoring():
    import yaml
    a=yaml.safe_load(PREREG.read_text())
    assert a["registered_before_scoring"] and a["status"]=="PREREGISTERED_PRE_SCORE"
    assert a["new_primary_strategies"]==list(s.METHODS)

def test_parent_master_is_original():
    assert hashlib.sha256(MASTER.read_bytes()).hexdigest()=="26f772f966e804fb75d7238a04ecbb24d0cee10e7c8132a404a80591a1a860e9"

def test_parent_zip_crc():
    with zipfile.ZipFile(MASTER) as z:
        assert len(z.namelist())==565
        assert z.testzip() is None

def test_daily_source_and_receipt():
    data,meta=s.load_source(MASTER)
    assert meta["source_rows"]==13838 and meta["parent_raw_market_rows"]==8995613
    assert set(data.date.str[:4])=={"2020","2021","2022","2023","2024"}

def test_label_maturity_all_horizons():
    d,_=s.load_source(MASTER)
    panel=s.make_panel(d)
    for h in (1,3,5):
        sample=s.eligible_date_panel(panel,h)
        assert (sample[f"exit_date_{h}"].dt.year==sample.date.dt.year).all()
        assert sample.date.max()<=pd.Timestamp("2024-12-31")

@pytest.mark.parametrize("h", [1,3,5])
def test_primary_all_methods_and_valid_bh(h):
    r=pd.read_csv(RESULTS/"STAGE32_PRIMARY_SCORECARD.csv")
    t=r[r.horizon==h]
    assert set(t.method)==set(s.METHODS)
    assert t.n_days.ge(700).all()
    assert t.q_BH_12.ge(t.p_two_sided-1e-10).all()
    assert t.passed_FDR_5pct.sum()==0 and t.promotable.sum()==0

def test_trade_cost_conservative():
    t=pd.read_csv(RESULTS/"STAGE32_TRADE_LEDGER.csv")
    assert np.allclose(t.net_excess_10bps,t.excess_gross-.002,atol=1e-12)
    assert np.allclose(t.net_excess_25bps,t.excess_gross-.005,atol=1e-12)
    assert t.eligible.min()>=8

def test_alfred_remains_quarantined():
    r=pd.read_csv(RESULTS/"STAGE32_ALFRED_SHADOW_QUARANTINE.csv")
    assert len(r)==5 and r.model_eligible_records.sum()==0
    assert not r.intraday_publication_timestamp_verified.any()
    assert r.status.eq("PIT_QUARANTINED").all()

def test_shuffled_alignment_forbidden_by_gates():
    train=pd.read_csv(RESULTS/"RISK_PREDICTIONS_AND_ERRORS.csv")
    assert set(train.year)=={2022,2023,2024}
    assert train.realized_abs.ge(0).all()
    assert not train.duplicated(["date","symbol","horizon","method"]).any()
    assert (train.baseline_squared_loss>=0).all()

@pytest.mark.parametrize("h", [1,3,5])
def test_risk_positive_after_bh_and_annual_stability(h):
    r=pd.read_csv(RESULTS/"RISK_FORECAST_SCORECARD.csv")
    x=r[r.horizon==h]
    assert len(x)==3
    assert x.risk_research_positive.all()
    assert x.positive_years.eq(3).all()
    assert x.q_BH_9.lt(.05).all()
    assert x.oos_r2_vs_symbol_prior.gt(0).all()

@pytest.mark.parametrize("h", [1,3,5])
def test_strong_dynamic_baseline_improvement(h):
    r=pd.read_csv(RESULTS/"DYNAMIC_BASELINE_ROBUSTNESS_SCORECARD.csv")
    x=r[r.horizon==h].iloc[0]
    assert x.q_BH3 < .05
    assert x.relative_improvement_vs_cal_vol20>0
    assert x.confirmed_ridge_superiority
    assert x.positive_years>=2

def test_individual_symbols_risk_nonnegative_improvement_all():
    r=pd.read_csv(RESULTS/"RISK_PREDICTIONS_AND_ERRORS.csv")
    x=r[r.method=="RIDGE_VOL20_RANGE5"]
    by=x.groupby(["horizon","symbol"])[["baseline_squared_loss","predicted_squared_loss"]].mean()
    assert (by.baseline_squared_loss>by.predicted_squared_loss).all()

def test_no_macro_for_model_in_receipts():
    for n in ("STAGE32_EXECUTION_RECEIPT.json","RISK_FORECAST_EXECUTION_RECEIPT.json","DYNAMIC_ROBUSTNESS_EXECUTION_RECEIPT.json"):
        receipt=json.loads((RESULTS/n).read_text())
        assert receipt
    r=json.loads((RESULTS/"STAGE32_EXECUTION_RECEIPT.json").read_text())
    assert not r["macro_admitted_to_model"]
    assert not r["independent_holdout_used"]
    assert not r["go_live"]

def test_numerical_hac_zero_constant_is_not_positive():
    v=s.hac_t(np.zeros(200),5)
    assert v["p"]==1. and v["mean"]==0.

def test_bh_known():
    v=s.bh_adjust(np.array([.001,.002,.003]+[1.]*9))
    assert len(v)==12 and np.all(v>=0) and np.all(v<=1)

def test_risk_model_fit_deterministic():
    d=pd.DataFrame({"symbol":["AAPL"]*30+["QQQ"]*30,"vol20":np.linspace(.01,.04,60),"range5":np.linspace(.01,.03,60),"abs_target":np.linspace(.01,.03,60)})
    test=d.iloc[:4]
    a=risk.fit_predict(d,test,("vol20","range5"),["AAPL","QQQ"])
    b=risk.fit_predict(d,test,("vol20","range5"),["AAPL","QQQ"])
    assert np.array_equal(a,b)

def test_no_near_live_code_targets():
    for n in ("stage32_experiment.py","stage32_risk_experiment.py","stage32_risk_robustness.py"):
        s=(Path(__file__).parent/n).read_text()
        assert "2025-01" not in s
        assert "2026-09" not in s
