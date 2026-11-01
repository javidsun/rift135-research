import csv,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from stage21 import gross_split_only_open_return,net_return,make_trade,valid_quality

def row(date,p,fac=1,q='OK',coverage=1):
 return {'raw_open_rth':p,'split_factor_to_2026_09':fac,'quality':q,'rth_open_minute_exists':True,'rth_coverage':coverage,'decision_after_utc':date+'T21:00:00+00:00'}
class Stage21Tests(unittest.TestCase):
 def test_split_crossing(self):self.assertAlmostEqual(gross_split_only_open_return(row('',1000,10),row('',101,1)),0.01)
 def test_no_split(self):self.assertAlmostEqual(gross_split_only_open_return(row('',100,1),row('',102,1)),0.02)
 def test_roundtrip_cost(self):self.assertAlmostEqual(net_return(0,10),(0.999)**2-1)
 def test_zero_bps(self):self.assertAlmostEqual(net_return(.02,0),.02)
 def test_malformed_factor_rejected(self):
  with self.assertRaises(ValueError):gross_split_only_open_return(row('',100,0),row('',101))
 def test_quality_gate(self):self.assertFalse(valid_quality(row('',101,1,'REVIEW')))
 def test_coverage_gate(self):self.assertFalse(valid_quality(row('',101,1,coverage=.9)))
 def test_no_same_day_fill(self):
  dates=['2024-01-02','2024-01-03','2024-01-04','2024-01-05']
  rows={(s,d):row(d,100+i) for s in ['AAPL','QQQ'] for i,d in enumerate(dates)}
  trade,status=make_trade(rows,dates,{d:i for i,d in enumerate(dates)},'AAPL',dates[0],1,.50,.6,'M',2024)
  self.assertEqual(trade['entry_date'],dates[1]);self.assertEqual(trade['exit_date'],dates[2]);self.assertEqual(status,'ACCEPT')
 def test_no_trade_from_threshold(self):
  dates=['2024-01-02','2024-01-03','2024-01-04']
  rows={(s,d):row(d,100+i) for s in ['AAPL','QQQ'] for i,d in enumerate(dates)}
  t,why=make_trade(rows,dates,{d:i for i,d in enumerate(dates)},'AAPL',dates[0],1,.55,.55,'M',2024)
  self.assertIsNone(t);self.assertEqual(why,'BELOW_LONG_THRESHOLD')
 def test_no_trade_if_future_unknown(self):
  dates=['2024-01-02','2024-01-03']
  rows={(s,d):row(d,100+i) for s in ['AAPL','QQQ'] for i,d in enumerate(dates)}
  t,why=make_trade(rows,dates,{d:i for i,d in enumerate(dates)},'AAPL',dates[0],1,.5,.6,'M',2024)
  self.assertIsNone(t);self.assertEqual(why,'INSUFFICIENT_FUTURE_SESSIONS')
 def test_qqq_ineligible_as_target(self):
  t,why=make_trade({},[],{},'QQQ','2024-01-02',1,.5,.6,'M',2024)
  self.assertIsNone(t)
 def test_bad_open_blocks(self):
  dates=['2024-01-02','2024-01-03','2024-01-04']
  rows={(s,d):row(d,100+i) for s in ['AAPL','QQQ'] for i,d in enumerate(dates)}
  rows['AAPL',dates[1]]['rth_coverage']=.9
  t,why=make_trade(rows,dates,{d:i for i,d in enumerate(dates)},'AAPL',dates[0],1,.5,.6,'M',2024)
  self.assertIsNone(t);self.assertEqual(why,'INVALID_OPEN_ENDPOINT')
 def test_no_pit_unsafe_edge_promoted(self):
  root=next(x for x in Path(__file__).resolve().parents if (x/'08_DERIVED/SEVEN_GRAPH_EDGE_QUARANTINE.csv').exists())
  p=root/'08_DERIVED/SEVEN_GRAPH_EDGE_QUARANTINE.csv'
  with open(p) as f:
   a=list(csv.DictReader(f))
  self.assertEqual(len(a),7)
  self.assertTrue(all(x['approved_point_in_time_trading_feature'].lower()=='false' for x in a))
if __name__=='__main__':unittest.main()
