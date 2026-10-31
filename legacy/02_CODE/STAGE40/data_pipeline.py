"""QQQ-only, prior-session features; raw source checks precede training."""
import hashlib, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import exchange_calendars as xc
FEATURES=['ret1','ret5','ret20','vol5','vol20','range1','range5','intraday','gap','volume_z20','close_location','trend20']
HORIZONS=(1,3,5)
def sha(b): return hashlib.sha256(b).hexdigest()
def read_market(master, out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    cal=xc.get_calendar('XNYS',start='2020-01-01',end='2024-12-31').schedule
    cal.index=cal.index.strftime('%Y-%m-%d')
    close_time=cal.close.dt.tz_convert('America/New_York').dt.strftime('%H:%M').to_dict()
    parts=[];receipts=[]
    with zipfile.ZipFile(master) as z:
        for y in range(2020,2025):
            member=f'07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{y}.zip'
            annual=z.read(member)
            with zipfile.ZipFile(io.BytesIO(annual)) as a:
                names=sorted(n for n in a.namelist() if n.endswith('_1min.csv'))
                assert len(names)==12
                for n in names:
                    b=a.read(n);r=json.loads(a.read(n.replace('.csv','.receipt.json')))
                    assert sha(b)==r['sha256'] and r['feed']=='sip' and r['query_without_secrets']['adjustment']=='raw'
                    df=pd.read_csv(io.BytesIO(b),usecols=['symbol','timestamp_ny','open','high','low','close','volume','feed'])
                    assert len(df)==r['rows']
                    receipts.append(dict(year=y,member=n,sha256=sha(b),rows=len(df),annual_sha256=sha(annual),retrieved_at=r['retrieved_at_utc']))
                    q=df[df.symbol=='QQQ'].copy()
                    q['date']=q.timestamp_ny.str[:10];q['time']=q.timestamp_ny.str[11:16]
                    q=q[(q.date.str[:4]==str(y)) & q.date.isin(cal.index)]
                    q=q[(q.time>='09:30') & (q.time<q.date.map(close_time))]
                    assert (q.feed=='sip').all();parts.append(q)
            print('raw_verified',y,flush=True)
    q=pd.concat(parts).sort_values('timestamp_ny',kind='stable')
    assert not q.duplicated('timestamp_ny').any()
    assert (q[['open','high','low','close']]>0).all().all()
    assert (q.high>=q[['open','close','low']].max(axis=1)).all()
    assert (q.low<=q[['open','close','high']].min(axis=1)).all()
    daily=q.groupby('date').agg(open=('open','first'),high=('high','max'),low=('low','min'),close=('close','last'),volume=('volume','sum'),minutes=('close','size'),first=('time','first'),last=('time','last'))
    entry=q[q.time=='09:35'].set_index('date').open
    daily['entry0935']=entry
    daily=daily.reindex(cal.index)
    daily['close_at']=cal.close
    daily['decision_at']=pd.to_datetime(daily.index+' 09:35').tz_localize('America/New_York')
    expected_last=(cal.close-pd.Timedelta(minutes=1)).dt.tz_convert('America/New_York').dt.strftime('%H:%M')
    expected_minutes=(cal.close-cal.open).dt.total_seconds()/60
    daily['expected_minutes']=expected_minutes
    daily['valid_session']=(daily['first']=='09:30')&(daily['last']==expected_last)&(daily.minutes==expected_minutes)&daily.entry0935.notna()
    invalid=daily[~daily.valid_session]
    invalid.to_csv(out/'INVALID_SESSIONS.csv')
    # Fail-closed on incomplete bars; calendar index is retained, no horizon compression.
    daily.loc[~daily.valid_session,['open','high','low','close','volume','entry0935']]=np.nan
    daily.to_csv(out/'QQQ_DAILY.csv',index_label='date')
    pd.DataFrame(receipts).to_csv(out/'RAW_RECEIPTS.csv',index=False)
    cal.to_csv(out/'EXCHANGE_CALENDAR.csv',index_label='date')
    audit={'raw_months':len(receipts),'all_symbol_raw_rows_verified':sum(x['rows'] for x in receipts),'QQQ_regular_minute_rows':len(q),'calendar_sessions':len(daily),'invalid_sessions':len(invalid),'2025_plus_scored':False,'source_availability':'RECONSTRUCTED_NOT_HISTORICAL_VINTAGE_PROVEN','source_master_sha256':sha(Path(master).read_bytes())}
    (out/'DATA_AUDIT.json').write_text(json.dumps(audit,indent=2))
    return daily

def features(d):
    c=d.close; r=c.pct_change(fill_method=None); f=pd.DataFrame(index=d.index)
    f['ret1']=r;f['ret5']=c.pct_change(5,fill_method=None);f['ret20']=c.pct_change(20,fill_method=None)
    f['vol5']=r.rolling(5).std();f['vol20']=r.rolling(20).std();f['range1']=(d.high-d.low)/c;f['range5']=f.range1.rolling(5).mean()
    f['intraday']=c/d.open-1;f['gap']=d.open/c.shift()-1
    v=np.log1p(d.volume);f['volume_z20']=(v-v.rolling(20).mean())/v.rolling(20).std()
    f['close_location']=(c-d.low)/(d.high-d.low).replace(0,np.nan);f['trend20']=c/c.rolling(20).mean()-1
    return f.shift(1) # today's minute values never enter today's features

def make_panel(d):
    f=features(d)
    f['decision_at']=d.decision_at.astype(str);f['feature_cutoff_at']=d.close_at.shift(1).astype(str)
    for h in HORIZONS:
        valid=pd.concat([d.valid_session.shift(-k) for k in range(h)],axis=1).fillna(False).all(axis=1)
        ret=(d.close.shift(-(h-1))/d.entry0935-1).where(valid)
        f[f'return_{h}']=ret;f[f'y_{h}']=np.where(ret.notna(),(ret>0).astype(float),np.nan)
        f[f'exit_date_{h}']=pd.Series(d.index,index=d.index).shift(-(h-1))
        f[f'maturity_at_{h}']=d.close_at.shift(-(h-1)).astype(str)
    f['date']=f.index
    f=f.dropna(subset=FEATURES+[f'return_{h}' for h in HORIZONS]).reset_index(drop=True)
    assert f.date.max()<'2025-01-01'
    assert (pd.to_datetime(f.feature_cutoff_at,utc=True)<pd.to_datetime(f.decision_at,utc=True)).all()
    return f
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    d=read_market(a.master,a.out);f=make_panel(d);f.to_csv(Path(a.out)/'FEATURE_LABEL_PANEL.csv',index=False);print('panel',len(f),f.date.min(),f.date.max())
