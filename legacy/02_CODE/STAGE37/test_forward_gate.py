import unittest
from forward_gate import check, audit
import json, tempfile, pathlib

def sample():
 return {'observation_id':'sample-01','symbol':'QQQ','horizon_days':1,
 'decision_at':'2026-10-30T09:35:00-04:00',
 'prediction_recorded_at':'2026-10-30T09:34:59-04:00',
 'feature_cutoff_at':'2026-10-30T09:34:00-04:00',
 'market_observed_at':'2026-10-30T09:34:30-04:00',
 'quote_at':'2026-10-30T09:34:58-04:00','bid':400.00,'ask':400.02,
 'dividend_verified':True,'cost_verified':True,'fill_verified':True,
 'outcome_at':'2026-11-02T09:35:00-05:00','outcome_recorded_at':'2026-11-02T09:36:00-05:00',
 'realized_return':0.01,'model_version':'frozen-v1','source_receipt_sha256':'a'*64}
class TestGate(unittest.TestCase):
 def test_valid_schema(self):self.assertEqual(check(sample()),[])
 def test_feature_leak(self):
  x=sample();x['feature_cutoff_at']='2026-10-30T09:35:01-04:00';self.assertIn('feature_future_leakage',check(x))
 def test_prediction_late(self):
  x=sample();x['prediction_recorded_at']='2026-10-30T09:35:01-04:00';self.assertIn('prediction_not_committed_before_decision',check(x))
 def test_quote_future(self):
  x=sample();x['quote_at']='2026-10-30T09:35:01-04:00';self.assertIn('quote_future_leakage',check(x))
 def test_crossed_quote(self):
  x=sample();x['bid']=401;self.assertIn('crossed_or_nonpositive_quote',check(x))
 def test_no_fake_fill(self):
  x=sample();x['fill_verified']=False;self.assertIn('fill_verified_missing',check(x))
 def test_naive_timestamp(self):
  x=sample();x['decision_at']='2026-10-30T09:35:00';self.assertTrue(any('invalid_timestamp' in v for v in check(x)))
 def test_invalid_horizon(self):
  x=sample();x['horizon_days']=2;self.assertIn('invalid_horizon',check(x))
 def test_duplicate(self):
  x=sample()
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'rows.jsonl';p.write_text(json.dumps(x)+'\n'+json.dumps(x)+'\n')
   r=audit(p);self.assertEqual(r['accepted_for_evidence_intake'],1);self.assertEqual(r['rejected'],1)
 def test_no_approval(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'empty.jsonl';p.write_text('')
   r=audit(p);self.assertEqual(r['trading'],'NO_GO');self.assertEqual(r['independent_forward_test'],'NOT_PERFORMED')
if __name__=='__main__':unittest.main()
