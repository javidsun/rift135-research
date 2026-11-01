#!/usr/bin/env python3
"""Authenticated evidence ingester. Never guesses macro release times, consensus, or NBBO fills.
Usage:
  python fetch_evidence.py alfred --out DIR --start 2018-01-01 --end 2026-09-30
  python fetch_evidence.py quotes --out DIR --symbol QQQ --start 2024-01-03T14:30:00Z --end 2024-01-03T15:00:00Z --feed sip
Needs FRED_API_KEY or APCA_API_KEY_ID and APCA_API_SECRET_KEY in environment.
Requires working HTTPS DNS in executing environment. Keeps source responses as byte-identical JSON receipts.
ALFRED output_type=1 (rows with date/value/realtime_start/realtime_end); exported as PIT-quarantined.
"""
import os,sys,json,csv,hashlib,argparse,urllib.parse,urllib.request,datetime,pathlib,time

class Blocked(Exception): pass

def utc(s):
    try:
        d=datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
        if d.tzinfo is None: raise ValueError('timestamp missing timezone')
        return d.astimezone(datetime.timezone.utc)
    except Exception as e: raise ValueError(f'invalid UTC timestamp: {s}: {e}') from e

def get_json(url, headers=None, attempts=3):
    request=urllib.request.Request(url,headers={'User-Agent':'RIFT135-research-audit/0.36 (research evidence collector)',**(headers or {})})
    for i in range(attempts):
        try:
            with urllib.request.urlopen(request,timeout=30) as response:
                data=response.read(); value=json.loads(data)
            if not isinstance(value,dict): raise ValueError('not JSON object')
            return data,value
        except Exception:
            if i==attempts-1: raise
            time.sleep(1+i)

def receipt(path, raw, url, metadata=None):
    p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(raw)
    meta={'source_url':url,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'fetched_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'metadata':metadata or {}}
    p.with_suffix(p.suffix+'.receipt.json').write_text(json.dumps(meta,indent=2)+'\n')
    return meta

def ingest_alfred(args):
    api_key=os.getenv('FRED_API_KEY','').strip()
    if not api_key:raise Blocked('FRED_API_KEY not provided; official ALFRED API needs a registered key')
    if len(api_key)!=32 or not api_key.isalnum():raise Blocked('FRED_API_KEY not plausible; refusing request')
    out=pathlib.Path(args.out);out.mkdir(parents=True,exist_ok=True)
    total=0
    for sid in ('CPIAUCSL','CPIAUCNS','PAYEMS','UNRATE','FEDFUNDS'):
        rows=[];offset=0;page=0
        while True:
            params={'series_id':sid,'api_key':api_key,'file_type':'json','output_type':1,'realtime_start':args.start,'realtime_end':args.end,'observation_start':'2017-01-01','observation_end':args.end,'limit':100000,'offset':offset}
            url='https://api.stlouisfed.org/fred/series/observations?'+urllib.parse.urlencode(params)
            raw,data=get_json(url)
            if 'error_code' in data:raise Blocked(f'ALFRED returned error: {data.get("error_message")}; no outputs promoted')
            source_url=url.replace(api_key,'<REDACTED_KEY>')
            receipt(out/'raw'/f'{sid}_page_{page:03d}.json',raw,source_url)
            if data.get('output_type') != 1:raise ValueError('ALFRED output_type must be 1')
            if data.get('realtime_start') != args.start or data.get('realtime_end') != args.end:raise ValueError('ALFRED realtime window mismatch')
            if data.get('offset') != offset:raise ValueError('ALFRED pagination offset mismatch')
            if 'count' not in data or not isinstance(data.get('count'),int):raise ValueError('ALFRED missing count')
            batch=data.get('observations')
            if not isinstance(batch,list):raise ValueError('missing observations array')
            if offset+len(batch)>data['count']:raise ValueError('ALFRED count overrun')
            if not batch and offset<data['count']:raise ValueError('ALFRED truncated pagination')
            for o in batch:
                v=o.get('value');start=o.get('realtime_start');end=o.get('realtime_end');period=o.get('date')
                if not all([start,end,period]) or str(v) in ('','None'):
                    raise ValueError('missing required vintage fields')
                if not (start<=args.end and end>=args.start):raise ValueError('vintage interval outside requested window')
                try: val=float(v) if v!='.' else None
                except ValueError:raise ValueError(f'non-numeric value {sid} {period}')
                rows.append({'series_id':sid,'observation_period':period,'vintage_start_date':start,'vintage_end_date':end,'value':val,'value_missing':val is None,'known_at_time_status':'UNKNOWN_QUARANTINED','source':'FRED_ALFRED','for_model':False})
            offset+=len(batch);page+=1
            if len(batch)==0 or offset>=int(data.get('count',len(batch))):break
        if not rows:raise Blocked(f'{sid}: 0 ALFRED rows; no empty CSV promoted')
        rows.sort(key=lambda r:(r['vintage_start_date'],r['observation_period']))
        if len(set((r['vintage_start_date'],r['observation_period']) for r in rows))!=len(rows):
            raise ValueError('duplicate vintage/observation pairs')
        with (out/f'{sid}_vintage_revisions_QUARANTINED.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['series_id','observation_period','vintage_start_date','vintage_end_date','value','value_missing','known_at_time_status','source','for_model'])
            w.writeheader();w.writerows(rows)
        print(f'{sid}: {len(rows)} revision records; embargo pending verified release time')
        total+=len(rows)
    print('total ALFRED revision records',total)

def ingest_quotes(args):
    key=os.getenv('APCA_API_KEY_ID','').strip();secret=os.getenv('APCA_API_SECRET_KEY','').strip()
    if not key or not secret:raise Blocked('Alpaca credentials not supplied; use APCA_API_KEY_ID and APCA_API_SECRET_KEY')
    if not utc(args.start)<utc(args.end):raise ValueError('start must precede end')
    if args.feed not in ('sip','iex'):raise ValueError('invalid quote feed')
    if args.symbol not in ('QQQ','AAPL','AMD','AMZN','AVGO','GOOGL','META','MSFT','NFLX','NVDA','TSLA'):raise ValueError('unexpected symbol')
    out=pathlib.Path(args.out);out.mkdir(parents=True,exist_ok=True)
    params={'start':args.start,'end':args.end,'feed':args.feed,'limit':10000,'sort':'asc'}; token=None;page=0;count=0;last=None
    while True:
        if token:params['page_token']=token
        url=f'https://data.alpaca.markets/v2/stocks/{args.symbol}/quotes?'+urllib.parse.urlencode(params)
        raw,data=get_json(url,headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret})
        if 'code' in data and 'message' in data:raise Blocked(f'Alpaca API: {data["message"]}')
        quotes=data.get('quotes',[])
        if not isinstance(quotes,list):raise ValueError('missing quotes array')
        for q in quotes:
            ts=utc(q['t']);bp=float(q['bp']);ap=float(q['ap'])
            if bp<=0 or ap<=0 or bp>ap:raise ValueError('invalid bid/ask quote')
            if not utc(args.start)<=ts<=utc(args.end):raise ValueError('quote outside requested time')
            if last and ts<last:raise ValueError('quote timestamps not ordered')
            last=ts;count+=1
        receipt(out/'raw'/f'{args.symbol}_{args.feed}_page_{page:04d}.json',raw,url,{'symbol':args.symbol,'feed':args.feed,'count':len(quotes)})
        token=data.get('next_page_token');page+=1
        if not token:break
        if page>=args.max_pages:raise Blocked('pagination cap; partial evidence only, not full coverage')
    print(f'validated {count} {args.feed} quotes, {page} pages; no executable fills claimed')

def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='mode',required=True)
    a=s.add_parser('alfred');a.add_argument('--out',required=True);a.add_argument('--start',default='2018-01-01');a.add_argument('--end',default='2026-09-30')
    q=s.add_parser('quotes');q.add_argument('--out',required=True);q.add_argument('--symbol',default='QQQ');q.add_argument('--feed',default='sip');q.add_argument('--start',required=True);q.add_argument('--end',required=True);q.add_argument('--max-pages',type=int,default=2000)
    args=p.parse_args()
    try:
        (ingest_alfred if args.mode=='alfred' else ingest_quotes)(args)
    except Blocked as e: print('BLOCKED: '+str(e),file=sys.stderr);return 2
    except Exception as e: print('ERROR: '+str(e),file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
