import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from data_pipeline import FEATURES,HORIZONS,features,make_panel
from sun_model import SUN
from train import partition,metrics
HERE=Path(__file__).resolve().parents[2]/'08_DERIVED'/'STAGE40'
# 02_CODE/STAGE40 -> release root is parents[2]
def daily():
    d=pd.read_csv(HERE/'QQQ_DAILY.csv',index_col='date')
    d['close_at']=pd.to_datetime(d.close_at,utc=True);d['decision_at']=pd.to_datetime(d.decision_at,utc=True)
    return d

def test_gradient_all_parameters():
    rng=np.random.default_rng(40);m=SUN();x=rng.normal(size=(9,12));y=rng.integers(2,size=(9,3));r=rng.uniform(size=(9,3))
    _,g=m.loss_grad(x,y,r)
    for k in m.w:
        for idx in np.ndindex(m.w[k].shape):
            old=m.w[k][idx];eps=1e-6;m.w[k][idx]=old+eps;a=m.loss_grad(x,y,r)[0];m.w[k][idx]=old-eps;b=m.loss_grad(x,y,r)[0];m.w[k][idx]=old
            assert np.isclose((a-b)/(2*eps),g[k][idx],atol=1e-8,rtol=1e-5),(k,idx)
def test_future_perturbation_cannot_change_features():
    d=daily();original=features(d);changed=d.copy();changed.loc[changed.index>='2023-01-03',['open','high','low','close','volume']]*=3
    new=features(changed);pd.testing.assert_frame_equal(original.loc[:'2023-01-03'],new.loc[:'2023-01-03'])
def test_target_independent_reconstruction():
    d=daily();f=pd.read_csv(HERE/'FEATURE_LABEL_PANEL.csv');idx=list(d.index)
    for row in f.itertuples():
        i=idx.index(row.date)
        for h in HORIZONS:
            end=idx[i+h-1];r=d.loc[end,'close']/d.loc[row.date,'entry0935']-1
            assert abs(r-getattr(row,f'return_{h}'))<1e-12
            assert end==getattr(row,f'exit_date_{h}')
            assert int(r>0)==getattr(row,f'y_{h}')
@pytest.mark.parametrize('year',[2022,2023,2024])
def test_purging(year):
    f=pd.read_csv(HERE/'FEATURE_LABEL_PANEL.csv');tr,ca,te=partition(f,f'wf{year}')
    assert tr.exit_date_5.max()<ca.date.min()<te.date.min()
    assert ca.exit_date_5.max()<te.date.min()
    assert not set(tr.date)&set(ca.date) and not set(ca.date)&set(te.date)
def test_no_disallowed_data():
    f=pd.read_csv(HERE/'FEATURE_LABEL_PANEL.csv');r=pd.read_csv(HERE/'RAW_RECEIPTS.csv')
    assert f.date.min()>='2020-01-01' and f.date.max()<'2025-01-01'
    assert len(r)==60 and set(r.year)==set(range(2020,2025))
    assert sum(r.rows)==8995613
    assert len(FEATURES)==12 and not any('text' in x or 'graph' in x for x in FEATURES)
def test_calendar_early_close():
    d=daily();assert d.loc['2024-11-29','expected_minutes']==210
    assert pd.Timestamp(d.loc['2024-11-29','close_at']).tz_convert('America/New_York').hour==13
    assert '2024-12-25' not in d.index

def test_scaler_only_train_and_reload(tmp_path):
    r=np.random.default_rng(40);X=r.normal(size=(25,12));y=r.integers(2,size=(25,3));risk=r.uniform(0,.02,size=(25,3));m=SUN().fit(X,y,risk,epochs=10)
    assert np.array_equal(m.mean,X.mean(0))
    p=tmp_path/'weights.npz';m.save(p);a=SUN.load(p);assert np.array_equal(m.predict(X)[0],a.predict(X)[0])
    assert np.isfinite(m.predict(X)[1]).all() and (m.predict(X)[1]>=0).all()

def test_inference_rejects_future_or_missing():
    m=SUN();record=dict.fromkeys(FEATURES,0)
    with pytest.raises(ValueError):m.infer(record,'2024-01-02T09:35:00-05:00','2024-01-02T09:35:00-05:00')
    with pytest.raises(ValueError):m.infer({},'2024-01-02T09:35:00-05:00','2024-01-01T16:00:00-05:00')

def test_metrics_known_values():
    s=metrics([0,1],[.5,.5]);assert s['auc']==.5 and s['brier']==.25 and s['ece']==0
    assert abs(s['log_loss']-np.log(2))<1e-12

def test_reproducibility_and_shadow_registry():
    p=HERE/'MODEL_REGISTRY.json'
    if not p.exists():pytest.skip('training not yet run')
    r=json.loads(p.read_text());assert len(r['records'])==4
    assert all(x['retrain_bitwise_equal'] and x['reload_predictions_equal'] for x in r['reproducibility'])
    assert all(x['mode']=='SHADOW_ONLY' and x['ensemble_weight']==0 for x in r['records'])

def test_prediction_matrix_and_ensemble():
    p=HERE/'ALL_PREDICTIONS.csv'
    if not p.exists():pytest.skip('training not yet run')
    d=pd.read_csv(p);b=['logistic_regression','xgboost','lightgbm','random_forest']
    assert set(d.horizon)=={1,3,5}
    for v in ['raw','calibrated']:
        assert np.allclose(d['four_ensemble_'+v],d[[m+'_'+v for m in b]].mean(axis=1))
        assert d[[m+'_'+v for m in b]+['sun_'+v]].notna().all().all()
    assert not d.duplicated(['fold','role','date','horizon']).any()

def test_unverified_text_graph_blocked():
    from contracts import validate_event,validate_graph_edge,admit_modalities
    with pytest.raises(ValueError):validate_event({},'2024-01-02T00:00:00Z')
    with pytest.raises(ValueError):validate_graph_edge({},'2024-01-02T00:00:00Z')
    with pytest.raises(ValueError):admit_modalities(text=[])
    assert admit_modalities()

def test_calibration_parameters_reproducible():
    p=HERE/'ALL_PREDICTIONS.csv'
    if not p.exists():pytest.skip('training not yet run')
    from scipy.special import expit,logit
    from sklearn.linear_model import LogisticRegression
    d=pd.read_csv(p);c=pd.read_csv(HERE/'CALIBRATORS.csv')
    for row in c.itertuples():
        g=d[(d.fold==row.fold)&(d.horizon==row.horizon)&(d.role=='calibration')]
        fit=LogisticRegression(C=1,max_iter=2000).fit(logit(np.clip(g[row.model+'_raw'].to_numpy(),1e-6,1-1e-6)).reshape(-1,1),g.y)
        assert abs(fit.coef_[0,0]-row.coef)<1e-10
        v=d[(d.fold==row.fold)&(d.horizon==row.horizon)]
        expected=expit(logit(np.clip(v[row.model+'_raw'],1e-6,1-1e-6))*row.coef+row.intercept)
        assert np.allclose(expected,v[row.model+'_calibrated'],atol=1e-12)
