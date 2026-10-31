#!/usr/bin/env python3
"""Predefined transparent technical rule tests; paired same-day alternative; event availability registry.
Exploratory, not traded, no bid-ask/spread; all inference rules use only same/past date data.
"""
import argparse,zipfile,json,hashlib
from pathlib import Path
from datetime import datetime,timezone
import numpy as np,pandas as pd
from statsmodels.stats.multitest import multipletests
from stage24_parallel_research import make,hac_mean,HORIZONS
RULES={
 'RSI_OVERSOLD':lambda d:d.rsi14<-20, # classic RSI 30 after centering by 50
 'BOLLINGER_LOWER':lambda d:d.boll_z20 < -2,
 'BREAKOUT_CLOSE20':lambda d:d.close_breakout20>0,
 'MACD_POSITIVE':lambda d:d.macd_hist>0,
 'BIG_DOWN_REVERSAL':lambda d:d.lag_1d_split_only<-0.02,
 'HIGH_VOLUME_GREEN_BODY':lambda d:(d.volume_z20>1.5)&(d.day_body>0),
 'MOM20_TREND':lambda d:d.mom20>0,
 'MARKET_REL_STRENGTH_5D':lambda d:(d.mom5-d.groupby('session_date')['mom5'].transform('mean'))>0.015
}

def audit(m,master,out):
 d,_=make(pd.read_csv(m))
 # no QQQ in individual-equity rank universe
 d=d[(d.symbol!='QQQ') & d.exante_eligible & d.year.between(2022,2026)].copy()
 reg=sorted(d.session_date.unique())
 res=[];perday=[]
 for h in HORIZONS:
  col=f'forward_{h}d_split_only'
  for name,fn in RULES.items():
   mask=fn(d).astype(bool)
   sel=d[mask].copy()
   agg=sel.groupby('session_date').agg(n=('symbol','size'),priced=('symbol',lambda x:0),mean=('symbol',lambda x:0))
   # Compare selected against matched *same-day* 10-symbol exante universe.
   day_control=d.groupby('session_date')[col].agg(['mean','count']).rename(columns={'mean':'control_mean','count':'control_priced'})
   days=sel.groupby('session_date')[col].agg(['mean','count','size']).rename(columns={'mean':'selected_mean','count':'selected_priced','size':'selected_n'}).join(day_control)
   days['priceable']=days.selected_n.eq(days.selected_priced)&days.control_priced.ge(2)
   days['excess']=(days.selected_mean-days.control_mean).where(days.priceable)
   known=days.loc[days.priceable,'excess']
   st=hac_mean(known.values,lags=h+5)
   res.append({'horizon':h,'rule':name,'trigger_symbol_days':int(mask.sum()),'trigger_days':len(days),'observed_days':len(known),
    'unpriced_trigger_days':len(days)-len(known),'mean_relative_gross_return':st['mean'],'ci_low':st['lo'],'ci_high':st['hi'],'p_exploratory':st['p'],
    'cost_not_applied':True,'signal_reuse_lookahead':False})
   for dt,r in days.iterrows():perday.append({'session_date':dt,'horizon':h,'rule':name,'selected_n':int(r.selected_n),'selected_priced':int(r.selected_priced),'mean_relative_gross_return':float(r.excess) if np.isfinite(r.excess) else np.nan})
 score=pd.DataFrame(res); valid=score.p_exploratory.notna();score['q_bh_24']=np.nan
 if valid.any():score.loc[valid,'q_bh_24']=multipletests(score.loc[valid,'p_exploratory'].to_numpy(float),method='fdr_bh')[1]
 score.to_csv(out/'RULE_PATTERN_SCORECARD.csv',index=False)
 pd.DataFrame(perday).to_csv(out/'RULE_PATTERN_DAILY.csv',index=False)
 # 10 event SEC accepted-after timestamp: first strictly subsequent decision closing timestamp; feature gating independent.
 with zipfile.ZipFile(master) as z:
  e=pd.read_csv(z.open('08_DERIVED/STAGE21/EVENT_GRAPH_GATE.csv'))
  original=pd.read_csv(z.open('06_RESEARCH/10_EVENT_EVIDENCE_LEDGER/EVENT_EVIDENCE_LEDGER_v0_7.csv'))
 info=original[['event_id','company_id','consensus_value_pre_event','first_public_at_utc','normalized_surprise']].copy()
 e=e[e.item_type=='EARNINGS_EVENT'].merge(info,left_on='item_id',right_on='event_id',how='left')
 dct=pd.read_csv(m)
 closes=dct[['symbol','session_date','decision_after_utc']].copy()
 closes['decision']=pd.to_datetime(closes.decision_after_utc,utc=True)
 events=[]
 for row in e.itertuples(index=False):
  release=pd.to_datetime(row.original_source_timestamp,utc=True)
  cand=closes[(closes.symbol==row.company_id)&(closes.decision>=release)].sort_values('decision')
  first=cand.iloc[0] if len(cand) else None
  events.append({'event_id':row.item_id,'symbol':row.company_id,'sec_accepted_utc':release.isoformat(),
    'earliest_safe_CLOSE_session':first.session_date if first is not None else '',
    'first_public_utc_verified':bool(pd.notna(row.first_public_at_utc) and str(row.first_public_at_utc).strip()),
    'analyst_consensus_vintage_verified':bool(pd.notna(row.consensus_value_pre_event) and str(row.consensus_value_pre_event).strip()),
    'normalized_surprise_asof_verified':bool(pd.notna(row.normalized_surprise) and str(row.normalized_surprise).strip()),
    'permitted_technical_feature':'SEC_FILING_EXISTS_AS_OF_DECISION',
    'qualified_economic_surprise':False,
    'model_ready':False,'reason':'NO_FIRST_PUBLIC_OR_CONSENSUS_VINTAGE;TIMESTAMP_SEC_ONLY'})
 pd.DataFrame(events).to_csv(out/'FUNDAMENTAL_PARALLEL_EVENT_GATE.csv',index=False)
 print('PATTERNS\n',score.to_string(index=False))
 print('EVENT GATE',len(events),'qual economic',sum(i['model_ready'] for i in events))
 return score
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--input',required=True);p.add_argument('--master',required=True);p.add_argument('--out',required=True)
 a=p.parse_args();audit(a.input,a.master,Path(a.out))
