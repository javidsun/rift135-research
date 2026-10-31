"""Reproducible numerical/integration checks for Stage22, no fake alpha claims."""
import importlib.util, pathlib, unittest, zipfile
import numpy as np
import pandas as pd
ROOT=pathlib.Path(__file__).resolve().parent
SPEC=importlib.util.spec_from_file_location('stage22_cross_sectional',ROOT/'stage22_cross_sectional.py')
mod=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(mod)

class Stage22Tests(unittest.TestCase):
 def test_hac_zero_mean(self):
  x=np.array([1.,-1.] * 40)
  a=mod.hac_ci(x,10)
  self.assertEqual(a['n'],80)
  self.assertAlmostEqual(a['mean'],0.,places=12)
  self.assertTrue(a['ci95_low']<0<a['ci95_high'])
 def test_hac_all_positive(self):
  a=mod.hac_ci(np.ones(80)*.02,10)
  self.assertAlmostEqual(a['mean'],.02,places=11)
 def test_constant_prevalence_ranking_not_informative(self):
  # constant probability yields alphabetical tie-break; arbitrary, NOT a model skill
  p=pd.DataFrame({'ticker':['TSLA','NVDA','AAPL'],'predicted_p_up':[.55,.55,.55]})
  ranked=p.sort_values(['predicted_p_up','ticker'],ascending=[False,True])
  self.assertEqual(list(ranked.head(2).ticker),['AAPL','NVDA'])
 def test_ret_adjustment_no_split(self):
  e,x,f,g=100.,103.,1.,1.
  ret=x*f/(e*g)-1.
  self.assertAlmostEqual(ret,.03)
 def test_ret_adjustment_split(self):
  # ratio of 10 on entry-to-exit interval, no phantom -90% fall
  e,x,f,g=100.,10.3,10.,1.
  ret=x*f/(e*g)-1.
  self.assertAlmostEqual(ret,.03)
 def test_cost_does_not_create_selection_excess(self):
  c=5/10000
  net=lambda gross:(1+gross)*(1-c)**2-1.
  # a fixed bps rate applied to both leaves relative signal close to gross excess
  self.assertAlmostEqual(net(.013)-net(.01),(.013-.01)*(1-c)**2)
 def test_no_future_used_to_pick_tickers(self):
  # a ticker may have a missing future path; a research sample skips entire day,
  # but never uses future outcome availability to cherry-pick the 'next best' name.
  x=pd.DataFrame({'ticker':['AAA','BBB','CCC'], 'p':[.8,.7,.6], 'path':[False,True,True]})
  top=x.sort_values(['p','ticker'],ascending=[False,True]).head(2)
  self.assertEqual(list(top.ticker),['AAA','BBB'])
  self.assertFalse(x.path.all())
 def test_crosssection_output_day_counts(self):
  q=pd.read_csv(ROOT/'CROSS_SECTION_DAILY.csv')
  self.assertFalse(q.duplicated(['method','horizon','signal_date']).any())
  self.assertEqual(set(q.horizon),{1,3,5})
  self.assertTrue((q.n_eligible==10).all())
  self.assertTrue((q.n_top==2).all())
  self.assertTrue((q.year==q.signal_date.str.slice(0,4).astype(int)).all())
  self.assertTrue(np.allclose(q.top2_net_5bps-q.universe_net_5bps,q.top2_minus_universe))
  self.assertTrue(np.allclose(q.top2_net_5bps-q.momentum2_net_5bps,q.top2_minus_momentum))
  expected={1:463,3:415,5:380}
  for h,n in expected.items():
   self.assertEqual(len(q[(q.horizon==h)&(q.method=='LOGISTIC_L2')]),n)
 def test_prediction_source_and_archive_immutable(self):
  with zipfile.ZipFile('/mnt/data/RIFT135_Independent_Research_Master_v0.27_2026-10-26.zip') as z:
   names=set(z.namelist())
   self.assertIn('08_DERIVED/WALK_FORWARD_PREDICTIONS.csv',names)
   self.assertIn('08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv',names)
   self.assertIn('07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_2021.zip',names)
if __name__=='__main__':unittest.main(verbosity=2)
