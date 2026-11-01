"""Stage31 audit tests: these read ONLY Stage31 2020..2024 derived data."""
from pathlib import Path
import hashlib, importlib.util, json
import numpy as np
import pandas as pd
import pytest
import yaml
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'08_DERIVED/STAGE31'
PRE=ROOT/'06_RESEARCH/37_STAGE31_DEV_ONLY_EXPERIMENTS/PREREGISTRATION.yaml'
spec=importlib.util.spec_from_file_location('stage31',Path(__file__).with_name('dev_only_experiment.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

@pytest.fixture(scope='module')
def data():
    return (pd.read_csv(OUT/'DEV_TRADE_LEDGER.csv'),pd.read_csv(OUT/'DEV_PRIMARY_SCORECARD.csv'),pd.read_csv(OUT/'DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv'))

def test_prereg_is_fixed_and_hash_matches_receipt():
    r=json.loads((OUT/'DEV_EXECUTION_RECEIPT.json').read_text())
    assert hashlib.sha256(PRE.read_bytes()).hexdigest()==r['prereg_sha256']
    assert yaml.safe_load(PRE.read_text())['status']=='PREREGISTERED_BEFORE_RESULTS'

def test_no_holdout_in_derived_data(data):
    trades,score,daily=data
    assert daily.date.max()=='2024-12-31' and daily.date.min()=='2020-01-02'
    assert trades.date.max()<='2024-12-31'
    assert not any(int(x)>2024 for x in daily.date.str[:4].astype(int).unique())

def test_raw_receipts_60_months_and_hashes():
    d=pd.read_csv(OUT/'DEV_60_RAW_RECEIPTS.csv')
    assert len(d)==60 and set(d.year)=={2020,2021,2022,2023,2024}
    assert d.sha256.str.fullmatch('[0-9a-f]{64}').all()
    assert d.rows.sum()==8995613

def test_all_11_symbols_and_daily_key_unique(data):
    _,_,d=data
    assert d.symbol.nunique()==11 and 'QQQ' in set(d.symbol)
    assert not d.duplicated(['symbol','date']).any()
    assert (d.minutes>=180).all()

def test_only_1_3_5_horizons_and_years(data):
    trades,score,_=data
    assert set(trades.horizon)=={1,3,5}
    assert set(trades.year)=={2022,2023,2024}
    assert set(score.horizon)=={1,3,5}

def test_every_selection_has_two_distinct_non_qqq_symbols(data):
    trades,_,_=data
    assert trades.symbols.apply(lambda s:len(set(s.split('|')))==2 and 'QQQ' not in s.split('|')).all()
    assert trades.n_universe.ge(8).all()

def test_folds_end_before_2025_and_year_labels(data):
    trades,_,_=data
    assert (pd.to_datetime(trades.date).dt.year==trades.year).all()
    for year in (2022,2023,2024):
        for h in (1,3,5):
            g=trades[(trades.year==year)&(trades.horizon==h)]
            assert len(g)>0 and g.date.nunique()>200

def test_cost_sensitivity_monotonic_and_exact(data):
    trades,_,_=data
    assert np.allclose(trades.gross-trades.net_5bps,.001)
    assert np.allclose(trades.gross-trades.net_10bps,.002)
    assert np.allclose(trades.gross-trades.net_25bps,.005)
    assert (trades.net_5bps>trades.net_10bps).all()

def test_primary_family_is_12_and_none_significant(data):
    _,score,_=data
    primary=score[score.method.isin(['MOM20_TOP2','REV5_TOP2','VOL_SCALED_MOM20_TOP2','RIDGE_TOP2'])]
    assert len(primary)==12
    assert primary.q_primary_BH_12.notna().all()
    assert (primary.q_primary_BH_12>=primary.primary_p-1e-12).all()
    assert not (primary.q_primary_BH_12<.05).any()

def test_scorecard_reproduced_from_trades(data):
    trades,score,_=data
    for row in score.itertuples():
        d=trades[(trades.horizon==row.horizon)&(trades.method==row.method)].sort_values('date')
        assert len(d)==row.primary_n
        assert abs(d.excess_vs_equal_universe.mean()-row.primary_mean)<1e-12
        assert abs(m.hac(d.excess_vs_equal_universe,max(5,row.horizon))['p']-row.primary_p)<1e-10

def test_split_adjustment_keeps_price_ratio_invariant():
    # Verify split effective date scaling from issuer registry, not future-label training.
    d=pd.DataFrame({'symbol':['AAPL','AAPL'],'date':['2020-08-28','2020-08-31'],'open':[500.,125.],'close':[500.,125.],'high':[501.,126.],'low':[499.,124.],'volume':[1.,1.],'minutes':[390,390]})
    p=m.make_panel(d)
    assert np.isclose(p.loc[p.date==pd.Timestamp('2020-08-28'),'adj_close'].iloc[0],125.)
    assert np.isclose(p.loc[p.date==pd.Timestamp('2020-08-31'),'adj_close'].iloc[0],125.)

def test_negative_control_excluded_from_primary_fdr(data):
    _,score,_=data
    control=score[score.method=='RANDOM_TOP2_NEGATIVE_CONTROL']
    assert len(control)==3 and control.q_primary_BH_12.isna().all()

def test_rest_subset_is_not_claimed_as_rankable():
    d=pd.read_csv(OUT/'DEV_SYMBOL_SUBSETS.csv')
    assert set(d.group)=={'HIGH_BETA','MEGACAP'}
    assert len(d)>1000

def test_spf_calendar_is_not_macro_training_feature():
    d=pd.read_csv(OUT/'DEV_SPF_CALENDAR_PLACEBO.csv')
    assert set(d.spf_next_session)=={0,1}
    assert d[d.spf_next_session==1].n.max()<30
    code=Path(__file__).with_name('dev_only_experiment.py').read_text()
    assert "outer.read(path)" in code
    assert "range(2020,2025)" in code
    assert "2025" not in str(pd.read_csv(OUT/'DEV_60_RAW_RECEIPTS.csv').year.unique())

def test_report_blocks_real_trading():
    r=json.loads((OUT/'DEV_EXECUTION_RECEIPT.json').read_text())
    assert not r['go_live'] and not r['verified_cost_model'] and not r['macro_for_model']
    assert r['primary_q_significant_count']==0 and r['scope']=='DEV_ONLY_NOT_HOLDOUT'
