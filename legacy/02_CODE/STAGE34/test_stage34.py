"""Stage34 regression, safety and no-future-label tests."""
import io, zipfile, hashlib, os
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from stage34_exposure_match import equal_total_exposure,orig_weights,hac,bh,read_inputs,add_signed_proxy

HERE=Path(__file__).resolve().parents[1]
PARENT=Path(os.environ.get('RIFT135_PARENT_MASTER','/mnt/data/RIFT135_Independent_Research_Master_v0.39_2026-10-27.zip'))
REG=HERE/'research'/'PREREGISTRATION.yaml'
OUT=HERE/'derived'

@pytest.mark.parametrize('h',[1,3,5])
def test_weights_always_bounded(h):
    r=orig_weights(np.array([1e-10,.001,.01,1.,2.]),h)
    assert np.isfinite(r).all() and (r>=.5).all() and (r<=1.5).all()

def test_match_sum_exact():
    a=np.array([.5,.75,1.4,1.5,1.2]);b=np.array([1.,1.5,.5,1.4,.7]);m=equal_total_exposure(a,b)
    assert abs(m.sum()-b.sum())<1e-9 and (m>=.5).all() and (m<=1.5).all()

def test_match_same_day_only_and_permutation():
    a=np.array([.55,1.4,.9,.9]);b=np.array([1.,.7,1.2,1.3]);p=np.array([2,0,3,1]);
    x=equal_total_exposure(a,b);y=equal_total_exposure(a[p],b[p]);np.testing.assert_allclose(x[p],y,atol=1e-11)

def test_match_no_outcome_dependency():
    a=np.array([.55,1.4,.9,.9]);b=np.array([1.,.7,1.2,1.3]);
    x=equal_total_exposure(a,b)
    # Only forecast-based weights accepted: no realized return parameter exists.
    assert 'realized_abs' not in equal_total_exposure.__code__.co_varnames
    assert np.allclose(x,equal_total_exposure(a,b))

def test_invalid_exposure_rejected():
    for a,b in [([np.nan,1],[1,1]),([0.,1.],[1.,1.]),([1.,1.],[0.,2.])]:
        with pytest.raises(ValueError):equal_total_exposure(a,b)

def test_fdr_known_math():
    q=bh([.001,.02,.20]);np.testing.assert_allclose(q,[.003,.03,.2])

def test_hac_needs_enough_days():
    with pytest.raises(AssertionError):hac(np.arange(12,dtype=float))

def test_expected_source_hash_and_no_holdout():
    data,daily,reg,metadata=read_inputs(PARENT,REG)
    assert len(data)==24552 and len(daily)==13838
    assert metadata['source_prediction_sha256']==reg['source_pred_sha256']
    assert data.date.max().year==2024 and daily.date.max().year==2024
    assert set(data.year)=={2022,2023,2024}

def test_scorecard_six_and_no_false_trading_claim():
    df=pd.read_csv(OUT/'EXPOSURE_MATCHED_SCORECARD.csv')
    assert len(df)==6 and set(df.horizon)=={1,3,5}
    assert df.max_daily_total_exposure_gap.max()<1e-9
    assert df.promote.sum()==2 # development-only, not trading approval
    assert df.promote.ne(True).sum()==4

def test_promotion_disallows_unstable_sign():
    df=pd.read_csv(OUT/'EXPOSURE_MATCHED_SCORECARD.csv')
    assert all(df.loc[df.promote,['improvement_2022','improvement_2023','improvement_2024']].gt(0).all(axis=1))

def test_report_is_explicitly_development_only():
    text=(OUT/'EXECUTION_RECEIPT.json').read_text()
    assert 'LOCKED_NOT_READ' in text and 'NO_TRADING_CLAIM' in text

def test_corporate_action_all_repaired():
    v=pd.read_csv(OUT/'VERIFIED_SPLIT_CROSSING_LABEL_FIXES.csv')
    assert len(v)==60 and len(v.drop_duplicates(['symbol','date','horizon']))==30
    assert set(v.symbol)=={'AMZN','GOOGL','TSLA','NVDA','AVGO'}
    assert set(v.split_ratio_applied)=={3,10,20}
    assert np.allclose(abs(v.signed_proxy),v.realized_abs,atol=5e-9)

def test_proxy_not_pnl_claim():
    d=pd.read_csv(OUT/'SIGNED_PNL_OHLC_PROXY.csv')
    assert len(d)==6 and d.can_claim_tradable_profit.eq(False).all()
    assert (d.p_two_sided>.05).all()

def test_no_dividends_or_quote_fill_claim():
    s=(HERE/'research'/'PREREGISTRATION.yaml').read_text()
    assert 'claim_true_profitability_without_dividends_fills_and_costs' in s
    assert '2025+ LOCKED' in s

def test_original_archive_not_mutated():
    with zipfile.ZipFile(PARENT) as z:
        assert len(z.namelist())==623
        assert z.read('06_RESEARCH/39_STAGE33_RISK_UTILITY/PREREGISTRATION.yaml').startswith(b'schema_version: 1')
