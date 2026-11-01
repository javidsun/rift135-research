from pathlib import Path
import sys, csv
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pipeline import load_splits,product_splits,adjusted_return,calendar_schedule

S=load_splits(Path(__file__).resolve().parents[1]/'src'/'SPLIT_ISSUER_REGISTRY.csv')

def test_issuer_split_number():
 assert sum(len(x) for x in S.values())==9
 assert product_splits(S,'NVDA','2021-07-19','2021-07-20')==4
 assert product_splits(S,'NVDA','2024-06-07','2024-06-10')==10
 assert product_splits(S,'NVDA','2021-07-19','2024-06-10')==40
 assert product_splits(S,'NFLX','2025-11-14','2025-11-17')==10

def test_split_neutral_return():
 assert adjusted_return(100,25,'NVDA','2021-07-19','2021-07-20',S)==0
 assert adjusted_return(100,20,'TSLA','2020-08-28','2020-08-31',S)==0
 assert adjusted_return(100,10,'AVGO','2024-07-12','2024-07-15',S)==0

def test_split_corrected_return_positive():
 assert abs(adjusted_return(100,25.5,'NVDA','2021-07-19','2021-07-20',S)-.02)<1e-10

def test_future_splits_do_not_change_historical_lags():
 # A split in 2024 may not change an NVDA 2018-2020 feature.
 assert product_splits(S,'NVDA','2019-05-01','2020-05-01')==1
 assert adjusted_return(100,110,'NVDA','2019-05-01','2020-05-01',S)==.1 or abs(adjusted_return(100,110,'NVDA','2019-05-01','2020-05-01',S)-.1)<1e-12

def test_calendar_early_close_and_holiday():
 x=calendar_schedule('2021-11-24','2021-11-29')
 assert '2021-11-25' not in x
 assert '2021-11-26' in x
 assert int((x['2021-11-26'][1]-x['2021-11-26'][0]).total_seconds()/60)==210

def test_unrecognized_symbol_has_no_invented_actions():
 assert product_splits(S,'QQQ','2018-01-01','2026-09-30')==1

def test_panel_presence_and_nonlookahead_if_generated():
 base=Path(__file__).resolve().parents[1]/'output'
 f=base/'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv'
 if not f.exists():return
 from collections import defaultdict
 rows=defaultdict(list)
 with f.open() as stream:
  for r in csv.DictReader(stream):
   rows[r['symbol']].append(r)
 assert len(rows)==11
 for sym,series in rows.items():
  assert len(series)>2000
  for i,r in enumerate(series):
   if i+1<len(series) and r['forward_1d_split_only']!='':
    assert series[i+1]['session_date']>r['session_date']
   if i+5>=len(series):
    assert r['forward_5d_split_only']==''
   assert r['dividend_adjustment']=='NOT_APPLIED'

def test_issuer_registry_against_real_split_transitions():
 import csv
 p=Path(__file__).resolve().parents[1]/'output'/'SPLIT_TRANSITION_QC.csv'
 assert p.exists()
 with p.open() as f: rows=list(csv.DictReader(f))
 assert len(rows)==9
 for r in rows:
  assert float(r['naive_return'])<-.6
  assert abs(float(r['split_only_return']))<.2
  assert r['qc_flag']=='PLAUSIBLE_NOT_VENDOR_CERTIFIED'

def test_source_and_panel_qc_reconciles():
 import json
 p=Path(__file__).resolve().parents[1]/'output'/'PANEL_QC.json'
 j=json.loads(p.read_text())
 assert j['source_months']==105
 assert j['source_raw_bars']==15899465
 assert j['source_rth_bars']==9364068
 assert j['daily_panel_rows']==11*j['calendar_sessions']==24178
 assert j['observed_rth_minutes']+29712==j['expected_rth_minutes']
 assert j['eligible_complete_135_labels']>20000
 assert j['session_rows_missing_last_minute']==0
 assert j['tradable_strategy_status']=='NO_GO'

def test_event_gate_never_promotes_sec_time_to_first_news():
 import csv
 root=Path(__file__).resolve().parents[1]
 with (root/'output/EARNINGS_2024_SEC_TIMESTAMP_RESEARCH_ONLY.csv').open() as f:
  rows=list(csv.DictReader(f))
 assert len(rows)==10
 for e in rows:
  assert e['sec_acceptance_utc'].endswith('Z')
  assert e['sec_filing_url'].startswith('https://www.sec.gov/')
  assert e['eligibility']=='SEC_ACCEPTANCE_ONLY_EXPLORATORY'
  assert e['is_verified_first_public']=='NO'
  assert e['analyst_consensus_pit']=='NOT_VERIFIED'
  assert e['graph_feature']=='NOT_APPROVED'

def test_oos_folds_embargo_and_all_methods_not_cherrypicked():
 import csv
 p=Path(__file__).resolve().parents[1]/'output/WALK_FORWARD_SCORECARD.csv'
 with p.open() as f: rows=list(csv.DictReader(f))
 assert len(rows)==45
 assert {(int(r['horizon']),r['method']) for r in rows}=={(h,m) for h in (1,3,5) for m in ('TRAIN_PREVALENCE','LOGISTIC_L2','RF_SHALLOW')}
 assert all(int(r['embargo_sessions_min'])>=5 for r in rows)
 assert all(r['not_tradable']=='True' for r in rows)
