"""Independent RIFT-135 QA. Never decompresses any 2025+ holdout member.

All previous ZIP member bytes are compared in their compressed representation,
which is integrity-only and not access to decoded market observations.
"""
from __future__ import annotations
import csv, hashlib, io, json, os, struct, zipfile
from pathlib import Path
import numpy as np
import pandas as pd

PARENT='RIFT135_Independent_Research_Master_v0.43_2026-10-29.zip'
CURRENT='RIFT135_Independent_Research_Master_v0.44_2026-10-29.zip'
SPLITS={'AAPL':[('2020-08-31',4)],'TSLA':[('2020-08-31',5),('2022-08-25',3)],
        'NVDA':[('2021-07-20',4),('2024-06-10',10)],'AMZN':[('2022-06-06',20)],
        'GOOGL':[('2022-07-18',20)],'AVGO':[('2024-07-15',10)]}

def sha(b):return hashlib.sha256(b).hexdigest()

def member_raw_digest(z, info):
    # SHA of the exact compressed member bytes, not of decompressed content.
    with open(z.filename,'rb') as f:
        f.seek(info.header_offset)
        header=f.read(30)
        assert len(header)==30
        v=struct.unpack('<IHHHHHIIIHH',header)
        assert v[0]==0x04034b50
        name_len,extra_len=v[-2:]
        f.seek(info.header_offset+30+name_len+extra_len)
        h=hashlib.sha256(); remaining=info.compress_size
        while remaining:
            b=f.read(min(1024*1024,remaining))
            assert b
            h.update(b);remaining-=len(b)
        return h.hexdigest()

def parent_integrity(parent, master):
    with zipfile.ZipFile(parent) as p,zipfile.ZipFile(master) as m:
        a={i.filename:i for i in p.infolist()}
        b={i.filename:i for i in m.infolist()}
        assert len(a)==754 and len(b)==761
        assert set(a).issubset(b)
        bad=[]
        for name,pi in a.items():
            mi=b[name]
            if (pi.CRC,pi.file_size,pi.compress_size,pi.compress_type,pi.header_offset)!=(mi.CRC,mi.file_size,mi.compress_size,mi.compress_type,mi.header_offset):
                bad.append(name);continue
            if member_raw_digest(p,pi)!=member_raw_digest(m,mi):bad.append(name)
        new=sorted(set(b)-set(a))
        for name in new:
            assert not any(y in name for y in ('2025','2026')) or 'STAGE38' in name or 'STAGE37' in name or 'v044' in name
            m.read(name) # only newly added code/docs, no market data
        return {'parent_members':len(a),'current_members':len(b),'new_members':len(new),
                'new_member_names':new,'compressed_bytes_sha256_match':len(a)-len(bad),'mismatch':bad,
                'new_member_crc':'PASS'}

def original_raw_receipts(master, raw_dir):
    with zipfile.ZipFile(master) as z:
        r=list(csv.DictReader(io.StringIO(z.read('08_DERIVED/STAGE31/DEV_60_RAW_RECEIPTS.csv').decode())))
        assert len(r)==60
        hashes=[];total=0
        for year in range(2020,2025):
            f=Path(raw_dir)/f'RIFT135_Alpaca_SIP_{year}.zip'
            # Verify external raw annual archive is the exact same byte sequence as nested source.
            nested=f'07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{year}.zip'
            assert sha(f.read_bytes())==sha(z.read(nested))
            with zipfile.ZipFile(f) as yr:
                for row in (v for v in r if int(v['year'])==year):
                    name=row['file'];expect=row['sha256'];expected_rows=int(row['rows'])
                    h=hashlib.sha256();lines=0
                    with yr.open(name) as src:
                        for chunk in iter(lambda:src.read(1024*1024),b''):
                            h.update(chunk);lines+=chunk.count(b'\n')
                    assert h.hexdigest()==expect,(year,name,'hash mismatch')
                    assert lines-1==expected_rows,(year,name,lines,expected_rows)
                    receipt=json.loads(yr.read(name.replace('.csv','.receipt.json')))
                    assert receipt['sha256']==expect and int(receipt['rows'])==expected_rows
                    total+=expected_rows;hashes.append(dict(year=year,name=name,rows=expected_rows,sha256=expect))
        assert total==8995613,(total,'expected 8995613')
        return {'verified_monthly_files':len(hashes),'raw_rows':total,'years':[2020,2021,2022,2023,2024],
                'raw_nested_archives_byte_identical':5}

def independent_dev_labels(z):
    d=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_2020_2024_DAILY_FROM_ORIGINAL_SIP.csv')),parse_dates=['date'])
    f=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_FEATURE_LABEL_AUDIT.csv')),parse_dates=['date'])
    assert d.date.max()<pd.Timestamp('2025-01-01') and f.date.max()<pd.Timestamp('2025-01-01')
    d['adj_close']=d.close.astype(float);d['adj_open']=d.open.astype(float)
    for s,evs in SPLITS.items():
        for dt,ratio in evs:
            ix=(d.symbol==s)&(d.date<pd.Timestamp(dt))
            d.loc[ix,['adj_close','adj_open']]/=ratio
    d=d.sort_values(['symbol','date'])
    result=d[['symbol','date']].copy()
    for h in (1,3,5):
        nextopen=d.groupby('symbol').adj_open.shift(-1)
        exitclose=d.groupby('symbol').adj_close.shift(-h)
        d[f'calc_ret_{h}']=exitclose/nextopen-1
        q=d.loc[d.symbol=='QQQ',['date',f'calc_ret_{h}']].rename(columns={f'calc_ret_{h}':f'qqq_{h}'})
        d=d.merge(q,on='date',how='left',validate='many_to_one')
        d[f'calc_excess_{h}']=d[f'calc_ret_{h}']-d[f'qqq_{h}']
    x=f.merge(d[['symbol','date']+[f'calc_excess_{h}' for h in (1,3,5)]],on=['symbol','date'],validate='one_to_one')
    out={}
    for h in (1,3,5):
        a=x[f'excess_{h}'];b=x[f'calc_excess_{h}'];valid=a.notna()&b.notna()
        maxerr=float((a[valid]-b[valid]).abs().max())
        assert maxerr<1e-8,(h,maxerr)
        assert (a.notna()==b.notna()).all()
        out[str(h)]={'labels_checked':int(valid.sum()),'max_abs_error':maxerr}
    return out

def stats_and_cost(z):
    # Stage31 multiple testing and conservative gross-to-net algebra.
    s=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_PRIMARY_SCORECARD.csv')))
    ledger=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE31/DEV_TRADE_LEDGER.csv')))
    p=s[s.method.isin(['MOM20_TOP2','REV5_TOP2','VOL_SCALED_MOM20_TOP2','RIDGE_TOP2'])].copy()
    assert len(p)==12
    order=np.argsort(p.primary_p.to_numpy()); ps=p.primary_p.to_numpy(); q=np.ones(len(ps));v=1.
    for k in range(len(ps)-1,-1,-1):
        j=order[k];v=min(v,float(ps[j])*len(ps)/(k+1));q[j]=v
    assert np.allclose(q,p.q_primary_BH_12.to_numpy(),atol=1e-8)
    for cost,bps in [('net_5bps',.001),('net_10bps',.002),('net_25bps',.005)]:
        assert np.allclose(ledger.gross-ledger[cost],bps,atol=1e-10)
    assert (ledger.net_5bps>=ledger.net_10bps).all() and (ledger.net_10bps>=ledger.net_25bps).all()
    pit=pd.read_csv(io.BytesIO(z.read('08_DERIVED/STAGE32/STAGE32_ALFRED_SHADOW_QUARANTINE.csv')))
    assert (pit.status=='PIT_QUARANTINED').all() and pit.model_eligible_records.sum()==0
    return {'primary_tests_BH_verified':12,'dev_q_below_005':int((q<.05).sum()),
            'cost_sensitivity_rows':len(ledger),'cost_assumptions':'5/10/25bps per side hypothetical',
            'ALFRED_quarantined_rows':len(pit),'PIT_admitted':0}

def run(master,parent,raw_dir,out):
    master=Path(master);parent=Path(parent);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    sha_parent=sha(parent.read_bytes());sha_master=sha(master.read_bytes())
    integrity=parent_integrity(parent,master)
    with zipfile.ZipFile(master) as z:
        labels=independent_dev_labels(z)
        stats=stats_and_cost(z)
    receipts=original_raw_receipts(master,raw_dir)
    r={'qa_scope':'v0.44, development-only 2020-24, no decoded 2025+ holdout',
       'parent_sha256':sha_parent,'master_sha256':sha_master,'archive':integrity,
       'original_raw_receipts':receipts,'dev_1_3_5_labels':labels,'stats_cost_PIT':stats,
       'blocked':[
           '2025+ historical holdout is already consumed and forbidden for fresh evaluation',
           'Historical OOS Brier predictions contain 2025+; not decoded under strict holdout rule',
           'No verified PIT fundamental economic surprise/analyst consensus',
           'No PIT economic graph weights',
           'No verified SIP NBBO execution quotes and authenticated fills',
           'No full dividends/corporate-actions total-return ledger',
           'No independent sealed forward cohort',
           'No supported real logged RL trajectories/behavior propensities'],
       'trading':'NO_GO','no_holdout_decoded':True}
    (out/'INDEPENDENT_QA_RESULT.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(r,indent=2,ensure_ascii=False))
    return r

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--parent',required=True)
    p.add_argument('--raw-dir',required=True);p.add_argument('--out',required=True)
    a=p.parse_args();run(a.master,a.parent,a.raw_dir,a.out)
