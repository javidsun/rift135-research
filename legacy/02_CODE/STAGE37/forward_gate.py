"""RIFT-135 Stage37: conservative forward evidence intake gate (stdlib only).

No network access, no broker execution, no historical holdout scoring.
Input: JSONL records, one prospective observation per line. All timestamps ISO8601
with explicit UTC offsets. Gate denies promotion unless timestamps, realized
inputs and quote/fill evidence satisfy conservative temporal and integrity checks.
"""
import argparse
import datetime as dt
import json
from collections import Counter
from pathlib import Path

UTC = dt.timezone.utc
REQUIRED = {'observation_id','symbol','horizon_days','decision_at','prediction_recorded_at',
 'feature_cutoff_at','market_observed_at','quote_at','ask','bid','dividend_verified',
 'cost_verified','fill_verified','outcome_at','outcome_recorded_at','realized_return',
 'model_version','source_receipt_sha256'}

def timestamp(value):
    if not isinstance(value,str): raise ValueError('non-string timestamp')
    x=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    if x.tzinfo is None or x.utcoffset() is None: raise ValueError('timezone missing')
    return x.astimezone(UTC)

def check(x):
    errors=[]
    missing=REQUIRED-set(x)
    if missing:return ['missing_fields:'+','.join(sorted(missing))]
    try:
        times={k:timestamp(x[k]) for k in ('decision_at','prediction_recorded_at','feature_cutoff_at','market_observed_at','quote_at','outcome_at','outcome_recorded_at')}
        if times['feature_cutoff_at']>times['decision_at']:errors.append('feature_future_leakage')
        if times['market_observed_at']>times['decision_at']:errors.append('market_future_leakage')
        if times['prediction_recorded_at']>times['decision_at']:errors.append('prediction_not_committed_before_decision')
        if times['quote_at']>times['decision_at']:errors.append('quote_future_leakage')
        if times['outcome_at']<=times['decision_at']:errors.append('outcome_not_after_decision')
        if times['outcome_recorded_at']<times['outcome_at']:errors.append('outcome_recorded_before_observed')
    except (ValueError,TypeError) as e:errors.append('invalid_timestamp:'+str(e))
    if type(x['horizon_days']) is not int or x['horizon_days'] not in (1,3,5):errors.append('invalid_horizon')
    if not isinstance(x['symbol'],str) or not x['symbol'].strip():errors.append('invalid_symbol')
    if not isinstance(x['observation_id'],str) or not x['observation_id'].strip():errors.append('invalid_id')
    for k in ('ask','bid','realized_return'):
        if type(x[k]) not in (float,int) or not (-1e12<float(x[k])<1e12):errors.append('invalid_numeric:'+k)
    if type(x['bid']) in (int,float) and type(x['ask']) in (int,float):
        if x['bid']<=0 or x['ask']<x['bid']:errors.append('crossed_or_nonpositive_quote')
    for k in ('dividend_verified','cost_verified','fill_verified'):
        if x[k] is not True:errors.append(k+'_missing')
    if not isinstance(x['source_receipt_sha256'],str) or len(x['source_receipt_sha256'])!=64 or any(c not in '0123456789abcdef' for c in x['source_receipt_sha256']):errors.append('invalid_receipt_hash')
    if not isinstance(x['model_version'],str) or not x['model_version'].strip():errors.append('model_version_missing')
    return errors

def audit(path):
    reasons=Counter();seen=set();total=accepted=0
    for lineno,line in enumerate(Path(path).read_text().splitlines(),1):
        if not line.strip():continue
        total+=1
        try:
            x=json.loads(line)
            if not isinstance(x,dict):raise ValueError('not an object')
            failures=check(x)
            if x.get('observation_id') in seen:failures.append('duplicate_observation_id')
            seen.add(x.get('observation_id'))
        except (ValueError,TypeError) as e:failures=['invalid_json:'+str(e)]
        if failures:reasons.update(set(failures))
        else:accepted+=1
    return {'status':'RESEARCH_INTAKE_ONLY_NO_TRADING_APPROVAL','total':total,'accepted_for_evidence_intake':accepted,
            'rejected':total-accepted,'rejection_reasons':dict(sorted(reasons.items())),
            'trading':'NO_GO','independent_forward_test':'NOT_PERFORMED',
            'note':'Pass validates fields and timing only; receipts and broker authenticity require external verification.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('records');p.add_argument('--output');a=p.parse_args();result=audit(a.records)
    out=json.dumps(result,indent=2,ensure_ascii=False)
    if a.output:Path(a.output).write_text(out+'\n')
    print(out)
