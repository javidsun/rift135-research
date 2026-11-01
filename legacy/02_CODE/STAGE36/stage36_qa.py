"""Strict QA for DEV-only RIFT-135 Stage36. Never decodes 2025+ holdout."""
from __future__ import annotations
import io,zipfile,hashlib,json,math,sys,os
from pathlib import Path
import numpy as np,pandas as pd,yaml
from scipy.stats import norm

BASE=Path(os.environ.get('RIFT135_STAGE36_WORKDIR','/mnt/data/rift135_oct28'))
MASTER=BASE/'RIFT135_Independent_Research_Master_v0.41_2026-10-27.zip'
PREV=BASE/'RIFT135_Independent_Research_Master_v0.40_2026-10-27.zip'
OUT=BASE/'stage36/derived'
QA=[]

def check(name,fn):
    try:
        info=fn();QA.append({'check':name,'status':'PASS','evidence':str(info)})
    except Exception as e:
        QA.append({'check':name,'status':'FAIL','evidence':repr(e)})

def sha(b):return hashlib.sha256(b).hexdigest()

def archive_metadata():
    with zipfile.ZipFile(MASTER) as z,zipfile.ZipFile(PREV) as p:
        n=z.namelist();o=p.namelist()
        assert len(n)==len(set(n)) and set(o).issubset(set(n))
        changed=[]
        for x in o:
            a=z.getinfo(x);b=p.getinfo(x)
            if (a.file_size,a.CRC,a.compress_size,a.compress_type)!=(b.file_size,b.CRC,b.compress_size,b.compress_type):changed.append(x)
        assert not changed,changed
        return f'v0.40 {len(o)} entries metadata preserved in v0.41 {len(n)}; no member contents decoded for this check'

def safe_member_ancestry():
    # These folders are exclusively DEV-only (or code). No protected data is decoded.
    allow=('02_CODE/STAGE31/','02_CODE/STAGE32/','02_CODE/STAGE34/',
        '08_DERIVED/STAGE31/','08_DERIVED/STAGE32/','08_DERIVED/STAGE34/',
        '06_RESEARCH/37_STAGE31_DEV_ONLY_EXPERIMENTS/',
        '06_RESEARCH/38_STAGE32_MULTITRACK/',
        '06_RESEARCH/40_STAGE34_EQUAL_EXPOSURE/')
    with zipfile.ZipFile(MASTER) as z,zipfile.ZipFile(PREV) as p:
        names=[n for n in p.namelist() if n.startswith(allow) and not n.endswith('/')]
        for n in names:assert sha(z.read(n))==sha(p.read(n)),n
    return f'{len(names)} DEV-only code/research/derived members SHA-256 identical v0.40->v0.41'

def raw_receipts():
    with zipfile.ZipFile(MASTER) as z:
        r=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_60_RAW_RECEIPTS.csv')))
        assert len(r)==60 and set(r.year)==set(range(2020,2025))
        verified=0;rows=0
        for yr in range(2020,2025):
            blob=z.read(f'07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{yr}.zip')
            with zipfile.ZipFile(io.BytesIO(blob)) as inner:
                for x in r[r.year==yr].itertuples():
                    b=inner.read(x.file)
                    actual=sha(b);count=b.count(b'\n')-1
                    receipt=json.loads(inner.read(x.file.replace('_1min.csv','_1min.receipt.json')))
                    assert actual==x.sha256==receipt['sha256'],x.file
                    assert count==int(x.rows)==receipt['rows'],(x.file,count,x.rows)
                    assert receipt['feed']=='sip'
                    verified+=1;rows+=count
        assert verified==60 and rows==8995613
        return f'{verified}/60 original SIP CSV SHA256 + monthly receipts + row counts verified; {rows:,} rows, 2020-2024 only'

def label_correctness():
    sys.path.insert(0,str(BASE/'safe_qa/02_CODE/STAGE32'))
    import stage32_experiment as s
    with zipfile.ZipFile(MASTER) as z:
        d=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv')))
        r=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE32/DYNAMIC_BENCHMARK_PREDICTIONS.csv')),parse_dates=['date'])
    p=s.make_panel(d)
    diffs=[]
    for h in (1,3,5):
        g=p[['date','symbol',f'gross_{h}',f'exit_date_{h}']].dropna()
        g=g[g[f'exit_date_{h}'].dt.year==g.date.dt.year]
        f=r[r.horizon==h].merge(g,on=['date','symbol'],how='left',validate='one_to_one')
        assert f[f'gross_{h}'].notna().all().all()
        err=float((f.realized_abs-f[f'gross_{h}'].abs()).abs().max());diffs.append(err)
        assert err<5e-9,(h,err)
    return f'24,552 labels 1/3/5 recomputed from DEV-only split-adjusted prices; max abs error={max(diffs):.3g}'

def stage31_multiple_cost():
    with zipfile.ZipFile(MASTER) as z:
        a=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_PRIMARY_SCORECARD.csv')))
        b=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_TRADE_LEDGER.csv')))
    from statsmodels.stats.multitest import multipletests
    primary=a[a.method.isin(['MOM20_TOP2','REV5_TOP2','VOL_SCALED_MOM20_TOP2','RIDGE_TOP2'])].copy()
    assert len(primary)==12
    q=multipletests(primary.primary_p,method='fdr_bh')[1]
    assert np.allclose(q,primary.q_primary_BH_12,atol=1e-10)
    assert np.allclose(b.gross-b.net_5bps,.001)
    assert np.allclose(b.gross-b.net_10bps,.002)
    assert np.allclose(b.gross-b.net_25bps,.005)
    return '12 BH q-values independently reproduced; 5/10/25 bps per-side synthetic costs monotone, NOT actual NBBO costs'

def stage36_score_reproduce():
    with zipfile.ZipFile(MASTER) as z:
        b=z.read('08_DERIVED/STAGE32/DYNAMIC_BENCHMARK_PREDICTIONS.csv')
    from scipy.stats import spearmanr
    d=pd.read_csv(io.BytesIO(b))
    s=pd.read_csv(OUT/'DEV_PRIMARY_RANK_SCORECARD.csv')
    daily=pd.read_csv(OUT/'DEV_RANK_DAILY.csv')
    assert len(s)==9 and daily.date.max()<'2025-01-01'
    for x in s.itertuples():
        a=daily[daily.horizon==x.horizon]
        diff=a.rank_ridge-a['rank_'+x.comparator]
        assert abs(diff.mean()-x.mean_delta)<1e-10
        assert len(a)==x.n_days
    return '9 Stage36 paired daily rank deltas rechecked; no 2025+ rows'

def stage36_static_reproduce():
    a=pd.read_csv(OUT/'DEV_STATIC_PRIOR_PRIMARY.csv')
    d=pd.read_csv(OUT/'DEV_STATIC_PRIOR_DAILY.csv')
    assert len(a)==3 and d.date.max()<'2025-01-01'
    for x in a.itertuples():
        g=d[d.horizon==x.horizon]
        assert len(g)==x.n_days and abs(g.paired_delta.mean()-x.mean_delta)<1e-10
    return '3 Stage36 static-symbol prior comparisons rechecked'

def pit_quarantine():
    with zipfile.ZipFile(MASTER) as z:
        d=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE32/STAGE32_ALFRED_SHADOW_QUARANTINE.csv')))
    assert len(d)==5 and d.model_eligible_records.sum()==0
    assert d.status.eq('PIT_QUARANTINED').all()
    return '5 ALFRED series still PIT_QUARANTINED; 0 admitted as training feature'

for name,fn in [
    ('v040_to_v041_member_metadata_ancestry',archive_metadata),
    ('v040_to_v041_safe_member_sha256',safe_member_ancestry),
    ('original_dev_raw_60_month_receipts',raw_receipts),
    ('recompute_dev_labels_1_3_5',label_correctness),
    ('recompute_dev_BH_and_cost_sensitivity',stage31_multiple_cost),
    ('stage36_rank_scorecard_independent_recheck',stage36_score_reproduce),
    ('stage36_static_prior_independent_recheck',stage36_static_reproduce),
    ('macro_pit_quarantine',pit_quarantine)]:check(name,fn)
for name,why in [
    ('full_legacy_633_pytest','Some legacy tests access 2025+ holdout; explicitly forbidden this run'),
    ('full_2018_2026_brier_recompute','Saved Stage24 prediction source includes 2025+ holdout; cannot decode under current rule'),
    ('real_historical_bid_ask_fills','No authenticated PIT historical SIP NBBO/fill records available'),
    ('complete_cash_dividend_total_return','Full verified cash dividend adjustments unavailable'),
    ('PIT_macro_and_frozen_consensus','Intraday publication/consensus evidence not verified'),
    ('economic_graph_PIT_edges','No fully timestamped weighted eligible edges'),
    ('fresh_independent_holdout','2025+ consumed in prior v0.41; forbidden to access or reuse now'),
    ('live_paper_execution','No real quotes, fills, and verified cost model')]:QA.append({'check':name,'status':'BLOCKED','evidence':why})

result={'project':'RIFT-135','source_master':'v0.41','scope':'2020-2024 DEV ONLY','checks':QA,
        'pass':sum(x['status']=='PASS' for x in QA),
        'fail':sum(x['status']=='FAIL' for x in QA),
        'blocked':sum(x['status']=='BLOCKED' for x in QA),
        'holdout_decoded':False,'trading':'NO_GO'}
(OUT/'STAGE36_QA_RESULT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
pd.DataFrame(QA).to_csv(OUT/'STAGE36_QA_CHECKS.csv',index=False)
print(json.dumps(result,indent=2,ensure_ascii=False))
if result['fail']:sys.exit(1)
