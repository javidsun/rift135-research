#!/usr/bin/env python3
"""Market beta and alpha regression, HAC(15), existing repaired backtest outcomes only.
Alpha is an intercept in a reused exploratory sample, NOT validated tradable alpha.
"""
from pathlib import Path
import pandas as pd,numpy as np,statsmodels.api as sm,json
R=Path(__file__).parent;O=R/'outputs';O.mkdir(exist_ok=True)
a=pd.read_csv(O/'REPAIRED_SELECTION_DAILY.csv');a=a[a.status=='OBSERVED'];factor=[]
for (h,m),g in a.groupby(['horizon','method']):
 fit=sm.OLS(g.MODEL_GROSS.to_numpy(float),sm.add_constant(g.QQQ_GROSS.to_numpy(float))).fit(cov_type='HAC',cov_kwds={'maxlags':15})
 conf=fit.conf_int();byyear=[{'year':int(y),'n':len(v),'mean_excess_qqq':float((v.MODEL_GROSS-v.QQQ_GROSS).mean()),'mean_excess_momentum':float((v.MODEL_GROSS-v.MOMENTUM_GROSS).mean())} for y,v in g.groupby('year')]
 factor.append(dict(horizon=h,method=m,n=len(g),alpha_per_cycle=float(fit.params[0]),alpha_ci_low=float(conf[0,0]),alpha_ci_high=float(conf[0,1]),alpha_p=float(fit.pvalues[0]),beta_qqq=float(fit.params[1]),beta_ci_low=float(conf[1,0]),beta_ci_high=float(conf[1,1]),r_squared=float(fit.rsquared),positive_excess_qqq_years=sum(x['mean_excess_qqq']>0 for x in byyear),all_years=len(byyear),by_year=json.dumps(byyear)))
a=pd.DataFrame(factor);a.to_csv(O/'BETA_ADJUSTED_ALPHA_HAC.csv',index=False)
checks={'rows_expected_6':len(a)==6,'all_5_years':(a.all_years==5).all(),'n_large':(a.n>100).all(),'no_negative_p':a.alpha_p.between(0,1).all()}
(O/'BETA_TESTS.json').write_text(json.dumps(checks,indent=2,default=lambda x:bool(x))+'\n')
print(a.drop(columns='by_year').to_string(index=False));print('tests',checks)
if not all(checks.values()):raise RuntimeError('tests failed')
