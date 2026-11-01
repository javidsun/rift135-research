#!/usr/bin/env python3
"""RIFT-135 Stage21 research-only, OOS-prediction based, nonoverlapping open-to-open long-only paper diagnostics.
Prices: original Alpaca SIP 1-min first RTH bar, corporate-action split-only, NOT executable quotes.
Signals: prior after-close day, next session first minute open; exit open h sessions thereafter.
Do not use this as a backtested, deployable trading strategy or independent holdout evaluation.
"""
import argparse,csv,hashlib,json,math,statistics
from collections import defaultdict,Counter
from datetime import datetime,timezone
from pathlib import Path
import pandas as pd

H=(1,3,5)
THRESHOLDS=(0.50,0.55,0.60)
COST_BPS_SIDE=(0,2,5,10,25)
METHODS=('TRAIN_PREVALENCE','LOGISTIC_L2','RF_SHALLOW')
MIN_COVERAGE=0.98
SOURCE_DOCS={
 'alpaca_bars':'https://docs.alpaca.markets/us/reference/stockbars',
 'alpaca_quotes':'https://docs.alpaca.markets/us/reference/stockquotes-1',
 'sec_api':'https://www.sec.gov/search-filings/edgar-application-programming-interfaces',
 'alfred_vintages':'https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html'}

def sha256(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()

def valid_quality(row):
 return row is not None and row['quality']=='OK' and row['rth_open_minute_exists'] and float(row['rth_coverage'])>=MIN_COVERAGE and pd.notna(row['raw_open_rth']) and float(row['raw_open_rth'])>0

def gross_split_only_open_return(entry, exit):
 """Assumes split_factor_to_2026_09 = product of post-entry splits; no cash dividends."""
 p1=float(entry['raw_open_rth']);p2=float(exit['raw_open_rth'])
 f1=float(entry['split_factor_to_2026_09']);f2=float(exit['split_factor_to_2026_09'])
 if min(p1,p2,f1,f2)<=0: raise ValueError('invalid price or split factor')
 return p2*f1/(p1*f2)-1.

def net_return(gross,cost_bps_side):
 """Illustrative fixed per-side friction, no real bid-ask quote, no fees/market impact."""
 cost=cost_bps_side/10000.
 return (1+gross)*(1-cost)**2-1

def index_panel(panel):
 d=pd.read_csv(panel,low_memory=False)
 expected={'symbol','session_date','raw_open_rth','split_factor_to_2026_09','rth_open_minute_exists','rth_coverage','quality'}
 assert expected.issubset(d.columns), expected-set(d.columns)
 assert not d.duplicated(['symbol','session_date']).any()
 dates=sorted(d.session_date.unique()); pos={x:i for i,x in enumerate(dates)}
 rows={(r.symbol,r.session_date):r._asdict() for r in d.itertuples(index=False)}
 return rows,dates,pos

def make_trade(rows,dates,pos,ticker,signal_date,horizon,threshold,prob,method,year,exclude_qqq=True):
 if exclude_qqq and ticker=='QQQ': return None,'INSTRUMENT_QQQ_IS_BENCHMARK'
 if prob <= threshold: return None,'BELOW_LONG_THRESHOLD'
 ix=pos[signal_date];a=ix+1;b=a+horizon
 if b>=len(dates):return None,'INSUFFICIENT_FUTURE_SESSIONS'
 entry=rows.get((ticker,dates[a]));exit=rows.get((ticker,dates[b]))
 if not valid_quality(entry) or not valid_quality(exit):return None,'INVALID_OPEN_ENDPOINT'
 for j in range(a,b+1):
  if not valid_quality(rows.get((ticker,dates[j]))):return None,'INTERMEDIATE_DAY_QUALITY_FAIL'
 # Only labels and executed outcome refer to future. Never determine decision by realized return.
 r=gross_split_only_open_return(entry,exit)
 q_entry=rows.get(('QQQ',dates[a]));q_exit=rows.get(('QQQ',dates[b]))
 qb=None
 if valid_quality(q_entry) and valid_quality(q_exit):qb=gross_split_only_open_return(q_entry,q_exit)
 return dict(method=method,horizon=horizon,test_year=year,ticker=ticker,signal_date=signal_date,
  available_after_utc=rows[(ticker,signal_date)]['decision_after_utc'],
  entry_date=dates[a],exit_date=dates[b],predicted_p_up=prob,threshold=threshold,
  gross_split_only_return=r,qqq_matched_gross=qb,qqq_matched_excess=(r-qb if qb is not None else None),
  entry_raw_open=float(entry['raw_open_rth']),exit_raw_open=float(exit['raw_open_rth']),
  entry_split_factor=float(entry['split_factor_to_2026_09']),exit_split_factor=float(exit['split_factor_to_2026_09'])), 'ACCEPT'

def trading_diag(panel,predictions,graph_csv,events_csv,out):
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 rows,dates,pos=index_panel(panel)
 p=pd.read_csv(predictions)
 assert {'horizon','method','ticker','session_date','predicted_p_up','test_year'}.issubset(p.columns)
 assert not p.duplicated(['horizon','method','ticker','session_date']).any()
 assert set(p.method)==set(METHODS)
 graph=pd.read_csv(graph_csv).fillna('')
 events=pd.read_csv(events_csv).fillna('')
 # Critical: don't promote historical supplier links or SEC acceptance to earliest public news.
 graph_gated=graph['approved_point_in_time_trading_feature'].astype(str).str.lower().isin(('true','1','yes'))
 events_gated=events['eligibility'].astype(str).eq('PIT_APPROVED_EXECUTABLE') & events['is_verified_first_public'].astype(str).eq('YES') & events['analyst_consensus_pit'].astype(str).eq('VERIFIED')
 if graph_gated.any() or events_gated.any():raise RuntimeError('UNEXPECTED_APPROVED_EVENTS: re-audit before use')
 with (out/'EVENT_GRAPH_GATE.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['item_type','item_id','original_source_timestamp','model_eligible','reason'])
  w.writeheader()
  for r in graph.itertuples(index=False):w.writerow(dict(item_type='SUPPLIER_EDGE',item_id=r.edge_id,original_source_timestamp=r.sec_accepted_at_et,model_eligible=False,reason='MISSING_ENTITY_EFFECTIVE_UNTIL_MAGNITUDE_OR_RAW_PIT_PROOF'))
  for r in events.itertuples(index=False):w.writerow(dict(item_type='EARNINGS_EVENT',item_id=r.event_id,original_source_timestamp=r.sec_acceptance_utc,model_eligible=False,reason='SEC_ACCEPTANCE_NOT_FIRST_PUBLIC_AND_NO_CONSENSUS_VINTAGE'))
 # Fixed policies; output every method/horizon/threshold rather than posthoc cherry-pick.
 trade_rows=[];counts=Counter(); eligible_counts=Counter();selection_key_counts=Counter()
 for (h,m,threshold,ticker),group in p.assign(threshold=0).groupby(['horizon','method','threshold','ticker']):
  for threshold in THRESHOLDS:
   last_exit_idx=-1
   for r in group.sort_values('session_date').itertuples(index=False):
    k=(h,m,threshold)
    if r.session_date not in pos:counts[(k,'MISSING_SIGNAL_DATE')]+=1;continue
    # We require decision date already has enough quality and panel availability.
    today=rows.get((ticker,r.session_date))
    if not valid_quality(today):counts[(k,'INVALID_DECISION_SESSION')]+=1;continue
    entry_idx=pos[r.session_date]+1
    if entry_idx<=last_exit_idx:counts[(k,'OVERLAPPING_IGNORED')]+=1;continue
    if r.test_year!=int(r.session_date[:4]):raise AssertionError('mismatched year')
    if not (0<=r.predicted_p_up<=1):raise AssertionError('bad probability')
    trade,reason=make_trade(rows,dates,pos,ticker,r.session_date,int(h),threshold,float(r.predicted_p_up),m,int(r.test_year))
    counts[(k,reason)]+=1
    if trade is not None:
     last_exit_idx=pos[trade['exit_date']]
     trade_rows.append(trade)
 for t in trade_rows:
  for c in COST_BPS_SIDE:t[f'net_return_{c}bps_side']=net_return(t['gross_split_only_return'],c)
 trade_fields=['method','horizon','test_year','ticker','signal_date','available_after_utc','entry_date','exit_date','predicted_p_up','threshold','gross_split_only_return','qqq_matched_gross','qqq_matched_excess','entry_raw_open','exit_raw_open','entry_split_factor','exit_split_factor']+[f'net_return_{c}bps_side' for c in COST_BPS_SIDE]
 with (out/'NONOVERLAP_LONG_ONLY_TRADE_LEDGER.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=trade_fields);w.writeheader();w.writerows(trade_rows)
 # Vectorized aggregation avoids scanning the full trade ledger per score row.
 tdf=pd.DataFrame(trade_rows)
 score=[]
 groups=tdf.groupby(['horizon','method','threshold'],sort=True)
 for (h,m,threshold),g in groups:
  for c in COST_BPS_SIDE:
   v=g[f'net_return_{c}bps_side']
   yg=g.groupby('test_year')[f'net_return_{c}bps_side'].mean()
   excess=g['qqq_matched_excess'].dropna()
   score.append(dict(horizon=int(h),method=m,threshold=float(threshold),cost_bps_per_side=c,trades=int(len(g)),
    mean_net_trade_return=float(v.mean()),median_net_trade_return=float(v.median()),
    pct_profitable_net=float((v>0).mean()),mean_gross_trade_return=float(g['gross_split_only_return'].mean()),
    mean_matched_qqq_excess=float(excess.mean()) if len(excess) else None,benchmarked_trades=int(len(excess)),
    positive_years=int((yg>0).sum()),year_count=int(len(yg)),
    not_tradeable_without_quotes_dividends=True,no_fresh_holdout=True))
 if score:
  with (out/'COST_SCENARIO_SCORECARD.csv').open('w',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(score[0]));w.writeheader();w.writerows(score)
 peryear=[]
 for (h,m,threshold,year),g in tdf.groupby(['horizon','method','threshold','test_year'],sort=True):
  peryear.append(dict(horizon=int(h),method=m,threshold=float(threshold),test_year=int(year),trades=int(len(g)),
   mean_net_5bps_side=float(g['net_return_5bps_side'].mean()),
   mean_gross=float(g['gross_split_only_return'].mean())))
 with (out/'YEARLY_DIAGNOSTICS.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['horizon','method','threshold','test_year','trades','mean_net_5bps_side','mean_gross']);w.writeheader();w.writerows(peryear)
 summary={'status':'RESEARCH_ONLY_NO_GO','stage':21,'symbols':11,'horizons':list(H),
 'input_predictions_rows':len(p),'source_panel_rows':len(rows),
 'trades_all_scenarios':len(trade_rows), 'trades_distinct_methods_horizons_thresholds':True,
 'policies':{'long_only':True,'thresholds':THRESHOLDS,'nonoverlapping_per_symbol_horizon_method_threshold':True,'per_side_cost_bps':COST_BPS_SIDE,
  'entry':'NEXT_SESSION_FIRST_RTH_1MIN_BAR_OPEN_PROXY','exit':'ENTRY_PLUS_H_SESSIONS_FIRST_RTH_1MIN_BAR_OPEN_PROXY',
  'signal':'AFTER_CURRENT_RTH_CLOSE','split_only':True,'dividend_applied':False,'quote_validated':False,
  'borrow_fees':'N/A_LONG_ONLY','fees_and_market_impact':'NOT_OBSERVED','matched_qqq_not_factor_adjusted':True,
  'prediction_training_and_test':'ALREADY_EXPOSED_IN_MASTER_V0.26'},
 'events_total':len(events),'events_eligible':int(events_gated.sum()),'supplier_edges_total':len(graph),'supplier_edges_eligible':int(graph_gated.sum()),
 'zero_event_features_approved':True,'no_external_download_claimed':True,
 'input_sha256':{str(Path(panel).name):sha256(panel),str(Path(predictions).name):sha256(predictions),str(Path(graph_csv).name):sha256(graph_csv),str(Path(events_csv).name):sha256(events_csv)},
 'source_docs':SOURCE_DOCS,
 'gate':'NO_GO_FOR_ALPHA_OR_LIVE_TRADING',
 'limits':['PREDICTIONS_TARGET_CLOSE_TO_CLOSE_NOT_EXECUTED_OPEN_TO_OPEN','MINUTE_OPEN_IS_NOT_FILL_PRICE','SIP_QUOTE_SPREAD_UNAVAILABLE','DIVIDEND_AND_SPINOFF_MISSING','NO_NEW_UNTOUCHED_HOLDOUT','PIT_EVENT_FEEDS_NOT_AVAILABLE','NO_PNL_OR_PORTFOLIO_CAPITAL_RECONCILIATION']}
 (out/'STAGE21_AUDIT.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
 with (out/'SKIP_REASON_COUNTS.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['horizon','method','threshold','reason','count'])
  for ((h,m,t),reason),n in sorted(counts.items()):w.writerow([h,m,t,reason,n])
 return summary

if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--panel',required=True);a.add_argument('--pred',required=True);a.add_argument('--graph',required=True);a.add_argument('--events',required=True);a.add_argument('--output',required=True);d=a.parse_args()
 print(json.dumps(trading_diag(d.panel,d.pred,d.graph,d.events,d.output),indent=2,ensure_ascii=False))
