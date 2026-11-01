#!/usr/bin/env python3
"""RIFT-135: deterministic, auditable minute->session price-only research pipeline.
No trading orders or total-return assertions; no zero-fill of missing bars.
"""
from __future__ import annotations
import csv,io,zipfile,hashlib,json,math,sys,argparse
from pathlib import Path
from datetime import datetime,timedelta,timezone
from collections import defaultdict,Counter
from zoneinfo import ZoneInfo
import exchange_calendars as xc
import pandas as pd

SYMS=('AAPL','AMD','AMZN','AVGO','GOOGL','META','MSFT','NFLX','NVDA','QQQ','TSLA')
ORIGINAL_PREFIX='07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/'
STAGE='stage18-19-v0.26'

def sha256_stream(stream):
 h=hashlib.sha256()
 for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()

def load_splits(path):
 with open(path,encoding='utf8') as f: items=list(csv.DictReader(f))
 out=defaultdict(list)
 for row in items:
  assert row['ticker'] in SYMS and float(row['ratio_new_for_old'])>1 and row['effective_first_split_trading_date']
  out[row['ticker']].append((row['effective_first_split_trading_date'],float(row['ratio_new_for_old']),row['issuer_source_url']))
 for k in out:out[k].sort()
 return out

def product_splits(splits,sym,after_date,through_date):
 # Trading returns between two sessions only; never pre-multiply old feature by future splits.
 f=1.0
 for date,ratio,_ in splits.get(sym,[]):
  if after_date<date<=through_date:f*=ratio
 return f

def adjusted_return(prev_close,curr_close,sym,prev_date,curr_date,splits):
 if not (prev_close>0 and curr_close>0):return None
 return curr_close*product_splits(splits,sym,prev_date,curr_date)/prev_close-1

def calendar_schedule(start,end):
 cal=xc.get_calendar('XNYS')
 df=cal.schedule.loc[start:end]
 return {d.strftime('%Y-%m-%d'):(r['open'].to_pydatetime(),r['close'].to_pydatetime()) for d,r in df.iterrows()}

def new_agg():
 return dict(n=0,first_t=None,last_t=None,op=None,close=None,high=None,low=None,vol=0,trades=0,t935=False,minute_coverage_warn=False)

def consume_bar(a,dt,o,h,l,c,v,tr,opening):
 if a['first_t'] is None or dt<a['first_t']:
  a['first_t']=dt;a['op']=o
 if a['last_t'] is None or dt>a['last_t']:
  a['last_t']=dt;a['close']=c
 a['high']=h if a['high'] is None else max(h,a['high'])
 a['low']=l if a['low'] is None else min(l,a['low'])
 a['vol']+=v;a['trades']+=tr;a['n']+=1
 if dt==opening+timedelta(minutes=5):a['t935']=True

def iter_original_months(master):
 with zipfile.ZipFile(master) as outer:
  for year in range(2018,2027):
   arch=ORIGINAL_PREFIX+f'RIFT135_Alpaca_SIP_{year}.zip'
   data=outer.read(arch)
   with zipfile.ZipFile(io.BytesIO(data)) as inner:
    monthnames=sorted(x for x in inner.namelist() if x.endswith('_1min.csv'))
    for name in monthnames:
     rname=name[:-4]+'.receipt.json'
     receipt=json.loads(inner.read(rname))
     yield year,inner,name,receipt,arch

def build_sessions(master,splitfile,outdir):
 outdir=Path(outdir);outdir.mkdir(parents=True,exist_ok=True)
 splits=load_splits(splitfile)
 schedule=calendar_schedule('2018-01-01','2026-09-30')
 agg=defaultdict(new_agg)
 stats=Counter(); yearly=defaultdict(Counter); source_receipts=[]
 openstr={d:op.strftime('%Y-%m-%dT%H:%M:%S') for d,(op,cl) in schedule.items()}
 closestr={d:cl.strftime('%Y-%m-%dT%H:%M:%S') for d,(op,cl) in schedule.items()}
 five={d:(op+timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M') for d,(op,cl) in schedule.items()}
 for year,inner,member,receipt,archive in iter_original_months(master):
  with inner.open(member) as raw:digest=sha256_stream(raw)
  if digest!=receipt['sha256'] or receipt['feed']!='sip':raise ValueError('bad receipt '+member)
  with inner.open(member) as file:
   df=pd.read_csv(file,usecols=['symbol','timestamp_utc','open','high','low','close','volume','trades'])
  n=len(df)
  if n!=int(receipt['rows']):raise ValueError(f'rows mismatch {member}: {n} {receipt["rows"]}')
  stats['raw_bars']+=n;yearly[year]['raw_bars']+=n
  source_receipts.append({'year':year,'name':member,'rows':n,'sha256':digest,'source_annual_zip_member':archive})
  df['day']=df['timestamp_utc'].str.slice(0,10)
  df=df[df['day'].isin(schedule)]
  df=df[(df['timestamp_utc'].str.slice(0,19)>=df['day'].map(openstr)) &
        (df['timestamp_utc'].str.slice(0,19)<df['day'].map(closestr))]
  df=df.sort_values('timestamp_utc')
  n_rth=len(df);stats['rth_bars']+=n_rth;yearly[year]['rth_bars']+=n_rth
  df['t935']=df['timestamp_utc'].str.slice(0,16)==df['day'].map(five)
  group=df.groupby(['symbol','day'],sort=False).agg(n=('close','size'),
       first_t=('timestamp_utc','first'),last_t=('timestamp_utc','last'),
       op=('open','first'),close=('close','last'),high=('high','max'),low=('low','min'),
       vol=('volume','sum'),trades=('trades','sum'),t935=('t935','any'))
  for (sym,day),g in group.iterrows():
   key=(sym,day)
   if key in agg:raise ValueError('Duplicate symbol-day monthly boundary at RTH '+repr(key))
   agg[key]={'n':int(g['n']),'first_t':datetime.fromisoformat(g['first_t'].replace('Z','+00:00')),
      'last_t':datetime.fromisoformat(g['last_t'].replace('Z','+00:00')),
      'op':float(g['op']),'close':float(g['close']),'high':float(g['high']),'low':float(g['low']),
      'vol':int(g['vol']),'trades':int(g['trades']),'t935':bool(g['t935'])}
  del df,group
  if len(source_receipts)%12==0:print('verified months:',len(source_receipts), 'raw:',stats['raw_bars'],flush=True)
 print('VERIFIED_MONTHS',len(source_receipts),'RAW_ROWS',stats['raw_bars'],'RTH_ROWS',stats['rth_bars'],flush=True)
 if len(source_receipts)!=105 or stats['raw_bars']!=15899465 or stats['rth_bars']!=9364068:
  raise ValueError('Source raw/RTH totals diverge from audited Master')
 rows=[]
 # Important: all sessions are generated from exchange calendar, including symbols with no bars.
 for d,(openutc,closeutc) in sorted(schedule.items()):
  expected=int((closeutc-openutc).total_seconds()/60)
  for sym in SYMS:
   a=agg.get((sym,d),new_agg())
   close_present=(a['last_t']==closeutc-timedelta(minutes=1))
   session_first_present=(a['first_t']==openutc)
   qual='OK' if a['n']/expected >=.98 and close_present else 'REVIEW'
   sf=product_splits(splits,sym,d,'2026-09-30')
   rows.append({'symbol':sym,'session_date':d,'decision_after_utc':closeutc.isoformat(),
    'raw_open_rth':a['op'] if a['op'] is not None else '',
    'raw_close_last_rth_bar':a['close'] if a['close'] is not None else '',
    'split_only_close_ref_2026_09':round(a['close']/sf,8) if a['close'] else '',
    'split_factor_to_2026_09':sf,'rth_volume':a['vol'],'rth_trades':a['trades'],
    'rth_range_pct':round(a['high']/a['low']-1,9) if a['low'] else '',
    'observed_rth_minutes':a['n'],'expected_rth_minutes':expected,
    'rth_coverage':round(a['n']/expected,7),'rth_open_minute_exists':session_first_present,
    'rth_last_minute_exists':close_present,'has_0935_bar':a['t935'],
    'quality':qual,'dividend_adjustment':'NOT_APPLIED',
    'historical_ticker_note':'FB pre-2022 mapped by Alpaca to META' if sym=='META' and d<'2022-06-09' else '',
    'lag_1d_split_only':'','lag_3d_split_only':'','lag_5d_split_only':'',
    'forward_1d_split_only':'','forward_3d_split_only':'','forward_5d_split_only':'',
    'label_status':'NOT_READY','split_adjustment_validated':'ISSUER_REGISTRY_NOT_VENDOR_CROSSCHECKED'})
 data={(r['symbol'],r['session_date']):r for r in rows}
 by_sym=defaultdict(list)
 for r in rows:by_sym[r['symbol']].append(r)
 for sym,series in by_sym.items():
  for i,r in enumerate(series):
   for k in (1,3,5):
    if i>=k:
     prev=series[i-k]
     if r['quality']=='OK' and prev['quality']=='OK' and r['raw_close_last_rth_bar'] and prev['raw_close_last_rth_bar']:
      rr=adjusted_return(float(prev['raw_close_last_rth_bar']),float(r['raw_close_last_rth_bar']),sym,prev['session_date'],r['session_date'],splits)
      r[f'lag_{k}d_split_only']=round(rr,9)
    if i+k<len(series):
     nxt=series[i+k]
     if r['quality']=='OK' and nxt['quality']=='OK' and r['raw_close_last_rth_bar'] and nxt['raw_close_last_rth_bar']:
      rr=adjusted_return(float(r['raw_close_last_rth_bar']),float(nxt['raw_close_last_rth_bar']),sym,r['session_date'],nxt['session_date'],splits)
      r[f'forward_{k}d_split_only']=round(rr,9)
   r['label_status']='ALL_3_SPLIT_ONLY_AVAILABLE' if all(r[f'forward_{k}d_split_only']!='' for k in (1,3,5)) else 'INCOMPLETE_OR_GATED'
 path=outdir/'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv'
 with path.open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 qc={'version':STAGE,'source_master':Path(master).name,'source_months':len(source_receipts),
     'source_raw_bars':stats['raw_bars'],'source_rth_bars':stats['rth_bars'],'calendar_sessions':len(schedule),
     'daily_panel_rows':len(rows),'symbols':list(SYMS),
     'expected_rth_minutes':sum(r['expected_rth_minutes'] for r in rows),
     'observed_rth_minutes':sum(r['observed_rth_minutes'] for r in rows),
     'session_rows_coverage_under_98pct':sum(r['rth_coverage']<.98 for r in rows),
     'session_rows_missing_last_minute':sum(not r['rth_last_minute_exists'] for r in rows),
     'eligible_complete_135_labels':sum(r['label_status']=='ALL_3_SPLIT_ONLY_AVAILABLE' for r in rows),
     'by_year':{str(y):dict(q) for y,q in sorted(yearly.items())},
     'panel_sha256':sha256_stream(path.open('rb')),
     'fundamental_data_status':'NOT_INGESTED','dividend_status':'NOT_APPLIED','tradable_strategy_status':'NO_GO',
     'daily_labels_are_close_to_close_not_next_open_executable':True,
     'retrospective_split_reference_price_not_point_in_time_feature':True}
 (outdir/'PANEL_QC.json').write_text(json.dumps(qc,ensure_ascii=False,indent=2))
 (outdir/'ORIGINAL_105_MONTH_RECEIPTS.json').write_text(json.dumps(source_receipts,indent=2))
 # Empirical split transition check for each issuer-sourced action
 splitcheck=[]
 for sym,events in splits.items():
  for date,ratio,url in events:
   before=[r for r in by_sym[sym] if r['session_date']<date and r['raw_close_last_rth_bar']]
   after=[r for r in by_sym[sym] if r['session_date']>=date and r['raw_close_last_rth_bar']]
   if before and after:
    a,b=before[-1],after[0]
    naive=b['raw_close_last_rth_bar']/a['raw_close_last_rth_bar']-1
    corr=adjusted_return(a['raw_close_last_rth_bar'],b['raw_close_last_rth_bar'],sym,a['session_date'],b['session_date'],splits)
    flag='REVIEW' if abs(corr)>.25 else 'PLAUSIBLE_NOT_VENDOR_CERTIFIED'
    splitcheck.append({'symbol':sym,'effective_session':date,'ratio':ratio,
       'close_prev_raw':a['raw_close_last_rth_bar'],'close_ex_raw':b['raw_close_last_rth_bar'],
       'naive_return':round(naive,8),'split_only_return':round(corr,8),
       'qc_flag':flag,'issuer_source_url':url})
 with (outdir/'SPLIT_TRANSITION_QC.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(splitcheck[0]));w.writeheader();w.writerows(splitcheck)
 print(json.dumps({'panel_rows':len(rows),'qc':qc,'split_tests':splitcheck},ensure_ascii=False,indent=2),flush=True)
 return rows,qc,schedule

def build_event_study(master,rows,schedule,outdir,sec_timestamps_path=None):
 outdir=Path(outdir)
 with zipfile.ZipFile(master) as z:
  source=z.read('06_RESEARCH/10_EVENT_EVIDENCE_LEDGER/EVENT_EVIDENCE_LEDGER_v0_7.csv').decode('utf8')
  events=list(csv.DictReader(io.StringIO(source)))
  edges=list(csv.DictReader(io.StringIO(z.read('06_RESEARCH/15_STAGE09_DATA_ACQUISITION/PRIMARY_SEC_SUPPLIER_RELATIONSHIPS_v0_12.csv').decode('utf8'))))
 external={}
 if sec_timestamps_path:
  with open(sec_timestamps_path,encoding='utf8') as f:
   external={r['event_id']:r for r in csv.DictReader(f)}
 sessions=sorted(schedule)
 by={(r['symbol'],r['session_date']):r for r in rows}
 result=[]
 for e in events:
  ticker=e['company_id'];ext=external.get(e['event_id'],{})
  sec=ext.get('accepted_utc') or e['sec_filing_accepted_at_utc'];reason=''
  if ext and e['sec_filing_accepted_at_utc'] and sec!=e['sec_filing_accepted_at_utc']:
   raise ValueError('Existing SEC timestamp inconsistent with newly independently researched index')
  if not sec:reason='EXCLUDED_NO_SEC_ACCEPTANCE_TIME';d=None
  else:
   t=datetime.fromisoformat(sec.replace('Z','+00:00'))
   admissible=[d for d in sessions if schedule[d][1]>t] # first session that will close after accepted
   d=admissible[0] if admissible else None
   if d is None:reason='EXCLUDED_OUT_OF_MARKET_SAMPLE'
  rec={'event_id':e['event_id'],'ticker':ticker,'issuer_release_date':e['release_date_on_issuer_document'],
       'sec_acceptance_utc':sec,'sec_filing_url':ext.get('sec_filing_index_url',''),'sec_verification_tier':ext.get('verification_tier','PRIOR_MASTER_ONLY'),'first_public_at_utc':e['first_public_at_utc'],
       'decision_session_after_sec_filing':d or '',
       'is_verified_first_public':'NO','eligibility':'SEC_ACCEPTANCE_ONLY_EXPLORATORY' if d else reason,
       'analyst_consensus_pit':'NOT_VERIFIED','graph_feature':'NOT_APPROVED','not_event_alpha_evidence':True}
  for k in (1,3,5):
   r=by.get((ticker,d)) if d else None; q=by.get(('QQQ',d)) if d else None
   stock=r[f'forward_{k}d_split_only'] if r else ''
   bench=q[f'forward_{k}d_split_only'] if q else ''
   rec[f'stock_forward_{k}d_split_only']=stock
   rec[f'qqq_forward_{k}d_split_only']=bench
   rec[f'simple_excess_{k}d']=round(float(stock)-float(bench),9) if stock!='' and bench!='' else ''
  result.append(rec)
 with (outdir/'EARNINGS_2024_SEC_TIMESTAMP_RESEARCH_ONLY.csv').open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
 with (outdir/'SEVEN_GRAPH_EDGE_QUARANTINE.csv').open('w',newline='',encoding='utf8') as f:
  heads=list(edges[0])+['policy_status']
  w=csv.DictWriter(f,fieldnames=heads);w.writeheader()
  for ed in edges:w.writerow({**ed,'policy_status':'HISTORICAL_SOURCE_ONLY_NOT_MODEL_FEATURE'})
 stats={'events_total':len(result),'sec_accepted_only':sum(r['eligibility']=='SEC_ACCEPTANCE_ONLY_EXPLORATORY' for r in result),
 'pit_event_trading_eligible':0,'graph_edges':len(edges),'approved_graph_features':0,
 'source_event_path':'06_RESEARCH/10_EVENT_EVIDENCE_LEDGER/EVENT_EVIDENCE_LEDGER_v0_7.csv',
 'caveat':'SEC acceptance is not true first earnings release. Sample selected retrospectively and not independent. Future close-to-close label describes subsequent price only, not actionable profit.'}
 (outdir/'EVENT_INTELLIGENCE_QC.json').write_text(json.dumps(stats,indent=2))
 print('EVENT_QC',stats,flush=True)
 return result,stats

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--split-registry',required=True);p.add_argument('--output',required=True);p.add_argument('--sec-times',default=None)
 args=p.parse_args();a,b,s=build_sessions(args.master,args.split_registry,args.output);build_event_study(args.master,a,s,args.output,args.sec_times)
