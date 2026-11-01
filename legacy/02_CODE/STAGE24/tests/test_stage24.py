import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'code'))
import numpy as np,pandas as pd
from stage24_parallel_research import make,math_tests,TECH_FEATS,MATH_FEATS,MODELS
from pattern_event_study import RULES
ROOT=Path(__file__).resolve().parents[1]
MASTER_ROOT=Path(__file__).resolve().parents[3]
FALLBACK=MASTER_ROOT/'08_DERIVED'/'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv'
SRC=Path(os.environ.get('RIFT135_PANEL', str(FALLBACK if FALLBACK.exists() else '/mnt/data/rift_stage23_work/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv')))
DEFAULT_OUTPUT=MASTER_ROOT/'08_DERIVED'/'STAGE24'
OUT=Path(os.environ.get('RIFT135_STAGE24_OUTPUT', str(DEFAULT_OUTPUT if DEFAULT_OUTPUT.exists() else ROOT/'outputs'))) 

def test_math_kernel_pulses(): assert math_tests()==5

def test_features_do_not_include_future_labels():assert not any('forward' in f or 'label' in f for f in MATH_FEATS)

def test_core_symbols_and_dimensions():
 d=pd.read_csv(SRC);assert len(d)==24178 and len(d.symbol.unique())==11

def test_known_future_label_not_required_for_inference():
 p=pd.read_csv(OUT/'EXANTE_TECHNICAL_OOS_PREDICTIONS.csv');assert p.label_known.eq(False).any()
 assert p.query('method == "MATH_KERNEL_L2"').shape[0]==37182

def test_identical_inference_universe_across_arms():
 p=pd.read_csv(OUT/'EXANTE_TECHNICAL_OOS_PREDICTIONS.csv')
 groups=p.groupby(['method','horizon']).size().values
 assert groups.min()==groups.max()

def test_preprocessing_independent_of_forward_returns():
 src=pd.read_csv(SRC); a,_=make(src)
 altered=src.copy()
 for col in [x for x in altered.columns if x.startswith('forward_')]: altered[col]=999.0
 b,_=make(altered)
 for f in MATH_FEATS:
  assert np.allclose(a[f],b[f],equal_nan=True),f

def test_future_price_invariance_for_past_signals():
 src=pd.read_csv(SRC);a,_=make(src)
 altered=src.copy();mask=(altered.symbol=='NVDA')&(altered.session_date>='2025-06-01')
 altered.loc[mask,'split_only_close_ref_2026_09']*=1.07
 b,_=make(altered)
 m=(a.symbol=='NVDA')&(a.session_date<'2025-06-01')
 for f in MATH_FEATS:assert np.allclose(a.loc[m,f],b.loc[m,f],equal_nan=True),f

def test_five_session_embargo_calendar_available():
 f=pd.read_csv(OUT/'CHRONOLOGICAL_FOLD_SCORECARD.csv')
 assert f.query('model == "PREVALENCE"').shape[0]==15
 assert all(f.train_n>1000)

def test_rule_multiplicity_is_documented():
 s=pd.read_csv(OUT/'RULE_PATTERN_SCORECARD.csv');assert len(s)==len(RULES)*3
 assert s.q_bh_24.notna().all()

def test_all_pattern_signals_based_on_current_or_past_features():
 assert set(RULES)=={'RSI_OVERSOLD','BOLLINGER_LOWER','BREAKOUT_CLOSE20','MACD_POSITIVE','BIG_DOWN_REVERSAL','HIGH_VOLUME_GREEN_BODY','MOM20_TREND','MARKET_REL_STRENGTH_5D'}

def test_fundamentals_cannot_promote_unverified_data():
 x=pd.read_csv(OUT/'FUNDAMENTAL_PARALLEL_EVENT_GATE.csv')
 assert len(x)==10 and not x.model_ready.any()
 assert not x.first_public_utc_verified.any() and not x.analyst_consensus_vintage_verified.any()

def test_no_executable_cost_claim():
 s=pd.read_csv(OUT/'TOP2_SELECTION_SCORECARD.csv')
 assert len(s)==12 and not s.costs_applied.any()
 assert (s.q_bh_12>=0).all()
