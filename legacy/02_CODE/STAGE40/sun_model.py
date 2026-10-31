"""SUN Market-Only v0.1: small shared encoder, separate direction/risk heads.
No claim of a novel mathematical architecture. All inference is research shadow.
"""
import hashlib, json
from pathlib import Path
import numpy as np
from scipy.special import expit
from data_pipeline import FEATURES,HORIZONS
class SUN:
    def __init__(self,seed=40):
        r=np.random.default_rng(seed)
        self.w={'W':r.normal(0,1/np.sqrt(12),(12,8)), 'b':np.zeros(8),
                'D':r.normal(0,.05,(8,3)), 'd':np.zeros(3),
                'R':r.normal(0,.05,(8,3)), 'r':np.zeros(3)}
    def transform(self,X):return np.clip((np.asarray(X,dtype=float)-self.mean)/self.std,-5,5)
    def forward(self,x):
        z=np.tanh(x@self.w['W']+self.w['b']);l=z@self.w['D']+self.w['d'];v=z@self.w['R']+self.w['r']
        return z,l,v,np.logaddexp(0,v)
    def loss_grad(self,x,y,risk):
        z,l,v,a=self.forward(x);n=y.size
        loss=np.mean(np.logaddexp(0,l)-y*l)+.1*np.mean((a-risk)**2)+.005*sum((self.w[k]**2).sum() for k in ('W','D','R'))
        dl=(expit(l)-y)/n;dv=.2*(a-risk)*expit(v)/n
        dz=(dl@self.w['D'].T+dv@self.w['R'].T)*(1-z*z)
        g={'D':z.T@dl+.01*self.w['D'],'d':dl.sum(0),'R':z.T@dv+.01*self.w['R'],'r':dv.sum(0),'W':x.T@dz+.01*self.w['W'],'b':dz.sum(0)}
        return float(loss),g
    def fit(self,X,y,risk,epochs=300):
        X=np.asarray(X,dtype=float);self.mean=X.mean(0);self.std=X.std(0);self.std[self.std<1e-12]=1
        x=self.transform(X);self.w['d']=np.log((y.mean(0)+1e-3)/(1-y.mean(0)+1e-3))
        m={k:np.zeros_like(v) for k,v in self.w.items()};v={k:np.zeros_like(v) for k,v in self.w.items()};self.trace=[]
        for t in range(1,epochs+1):
            loss,g=self.loss_grad(x,y,risk/.01)
            for k in self.w:
                m[k]=.9*m[k]+.1*g[k];v[k]=.999*v[k]+.001*g[k]**2
                self.w[k]-=.01*(m[k]/(1-.9**t))/(np.sqrt(v[k]/(1-.999**t))+1e-8)
            if t==1 or t%10==0:self.trace.append({'epoch':t,'training_objective':loss})
        return self
    def predict(self,X):
        _,l,_,a=self.forward(self.transform(X));return expit(l),a*.01
    def save(self,path):np.savez(path,**self.w,mean=self.mean,std=self.std,features=np.array(FEATURES),horizons=np.array(HORIZONS))
    @classmethod
    def load(cls,path):
        a=np.load(path,allow_pickle=False)
        if list(a['features'])!=FEATURES or tuple(a['horizons'])!=HORIZONS:raise ValueError('schema mismatch')
        s=cls();s.w={k:a[k] for k in s.w};s.mean=a['mean'];s.std=a['std'];return s
    def weights_digest(self):return hashlib.sha256(b''.join(self.w[k].tobytes() for k in sorted(self.w))+self.mean.tobytes()+self.std.tobytes()).hexdigest()
    def infer(self,feature_record,decision_at,feature_cutoff_at):
        import pandas as pd
        if set(feature_record)!=set(FEATURES):raise ValueError('exact feature schema required')
        if pd.Timestamp(feature_cutoff_at)>=pd.Timestamp(decision_at):raise ValueError('noncausal feature cutoff')
        x=np.array([[feature_record[k] for k in FEATURES]],dtype=float)
        if not np.isfinite(x).all():raise ValueError('nonfinite features')
        p,r=self.predict(x)
        return {'model':'SUN_MARKET_ONLY','version':'0.1','mode':'SHADOW_ONLY','ensemble_weight':0,'execution_eligible':False,'historical_availability_verified':False,'weights_sha256':self.weights_digest(),'decision_at':decision_at,'feature_cutoff_at':feature_cutoff_at,'target':'QQQ_0935_open_to_session_close_gross_price_direction','predictions':[{'horizon_sessions':h,'p_up_raw':float(p[0,i]),'expected_absolute_gross_return':float(r[0,i])} for i,h in enumerate(HORIZONS)]}
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--checkpoint',required=True);a.add_argument('--input',required=True);args=a.parse_args();d=json.loads(Path(args.input).read_text());print(json.dumps(SUN.load(args.checkpoint).infer(**d),indent=2))
