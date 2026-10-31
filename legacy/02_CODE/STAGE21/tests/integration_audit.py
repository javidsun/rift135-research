"""Stage 21 end-to-end invariant verification of saved outputs."""
import csv, json, sys
from pathlib import Path
root=next(x for x in Path(__file__).resolve().parents if (x/'08_DERIVED/SEVEN_GRAPH_EDGE_QUARANTINE.csv').exists())
r=root/'08_DERIVED/STAGE21' if (root/'08_DERIVED/STAGE21/STAGE21_AUDIT.json').exists() else Path(__file__).resolve().parents[1]/'output'
summary=json.loads((r/'STAGE21_AUDIT.json').read_text())
checks=[]
with (r/'NONOVERLAP_LONG_ONLY_TRADE_LEDGER.csv').open() as f: tr=list(csv.DictReader(f))
with (r/'COST_SCENARIO_SCORECARD.csv').open() as f: scores=list(csv.DictReader(f))
with (r/'EVENT_GRAPH_GATE.csv').open() as f: ev=list(csv.DictReader(f))
checks.append(('trade_count_manifest',len(tr)==summary['trades_all_scenarios']==46285))
checks.append(('event_count_gate',len(ev)==17 and all(v['model_eligible']=='False' for v in ev)))
checks.append(('cost_score_nonempty',len(scores)>0))
checks.append(('no_same_day_fill',all(v['signal_date']<v['entry_date']<v['exit_date'] for v in tr)))
checks.append(('no_symbol_qqq_traded',all(v['ticker']!='QQQ' for v in tr)))
checks.append(('only_expected_horizons',set(v['horizon'] for v in tr)=={'1','3','5'}))
checks.append(('only_approved_methods',set(v['method'] for v in tr)=={'RF_SHALLOW','LOGISTIC_L2','TRAIN_PREVALENCE'}))
checks.append(('net_monotone_decreases_with_cost',all(float(v['net_return_25bps_side'])<=float(v['net_return_10bps_side'])<=float(v['net_return_5bps_side'])<=float(v['net_return_2bps_side'])<=float(v['net_return_0bps_side']) for v in tr)))
for key,grp in __import__('itertools').groupby(sorted(tr,key=lambda x:(x['method'],x['horizon'],x['threshold'],x['ticker'],x['entry_date'])),key=lambda x:(x['method'],x['horizon'],x['threshold'],x['ticker'])):
 ls=list(grp)
 if any(ls[i]['entry_date']<=ls[i-1]['exit_date'] for i in range(1,len(ls))):checks.append(('nonoverlap_'+str(key),False));break
else:checks.append(('nonoverlap_all',True))
assert all(flag for _,flag in checks),checks
print(json.dumps({'results':checks,'passed':len(checks),'trades':len(tr),'score_rows':len(scores)},indent=2))
