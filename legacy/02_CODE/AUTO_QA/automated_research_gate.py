#!/usr/bin/env python3
"""RIFT-135 v0.31, fail-closed automated tests against an extracted Master.
Never equate software tests passing with validated market alpha.
Stdlib + pandas/numpy/pytest installed in the local research environment.
"""
from __future__ import annotations
import argparse, collections, contextlib, csv, hashlib, json, os, re, subprocess, sys, tempfile, time, zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT_DEFAULT=Path(__file__).resolve().parents[2]
SYMBOLS={'AAPL','AMD','AMZN','AVGO','GOOGL','META','MSFT','NFLX','NVDA','QQQ','TSLA'}
HORIZONS={1,3,5}

def sha_stream(stream):
    h=hashlib.sha256(); rows=0; first=True
    for b in iter(lambda:stream.read(2*1024*1024), b''):
        h.update(b)
        rows+=b.count(b'\n')
    return h.hexdigest(),rows-1

def run_checks(root:Path, original_zip:Path | None = None):
    import numpy as np
    import pandas as pd
    results=[]
    def check(name, fn, domain):
        start=time.monotonic()
        print('CHECK START:', name, flush=True)
        try:
            detail=fn();status='PASS'
        except Exception as exc:
            detail=f'{type(exc).__name__}: {exc}';status='FAIL'
        results.append({'name':name,'domain':domain,'status':status,'detail':str(detail),'seconds':round(time.monotonic()-start,3)})
        print('CHECK END:', name, status, round(time.monotonic()-start,2), str(detail)[:110], flush=True)
    def require(cond,msg):
        if not cond: raise AssertionError(msg)

    def raw_archives():
        folder=root/'07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES'
        counts=collections.Counter(); total=0; months=0
        for year in range(2018,2027):
            p=folder/f'RIFT135_Alpaca_SIP_{year}.zip'
            require(p.is_file(),f'missing annual source {p.name}')
            with zipfile.ZipFile(p) as z:
                # ZipExtFile validates CRC as each monthly file is streamed; no separate full decompression.
                names=z.namelist(); records=[n for n in names if n.endswith('_1min.csv')]
                expected=9 if year==2026 else 12
                require(len(records)==expected, f'{year} had {len(records)} months, want {expected}')
                for n in records:
                    receipt=n.removesuffix('.csv')+'.receipt.json'
                    require(receipt in names, 'missing receipt: '+n)
                    metadata=json.loads(z.read(receipt))
                    with z.open(n) as stream:
                        digest,lines=sha_stream(stream)
                    require(digest==metadata['sha256'], f'SHA mismatch: {n}')
                    require(lines==int(metadata['rows']), f'row mismatch {n}: {lines} vs {metadata["rows"]}')
                    require(metadata['feed']=='sip' and metadata['query_without_secrets']['adjustment']=='raw',f'provenance mismatch {n}')
                    months+=1;total+=lines;counts[str(year)]+=lines
        require(months==105,f'month count {months}')
        require(total==15899465, f'raw row count {total}')
        return f'105/105 receipt hashes and row counts verified; {total:,} raw bars; years={dict(counts)}'
    check('raw_105_month_sha256_receipts_and_crc',raw_archives,'archive_integrity')

    def panel_structure():
        d=pd.read_csv(root/'08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv')
        require(len(d)==24178,f'expected 24178 daily rows, got {len(d)}')
        require(set(d.symbol)==SYMBOLS, f'unexpected symbol set: {set(d.symbol)^SYMBOLS}')
        require(not d.duplicated(['symbol','session_date']).any(),'duplicate symbol-date')
        require(d.groupby('session_date').symbol.nunique().eq(11).all(), 'some sessions miss tickers')
        require(len(d.session_date.unique())==2198,'session count incorrect')
        require(d.groupby('symbol').session_date.is_monotonic_increasing.all(),'not chronologically sorted')
        require(d['quality'].notna().all(),'null quality statuses')
        return '24,178 rows; 2,198 sessions; 11 tickers each session; unique and ordered'
    check('daily_panel_cardinality_and_uniqueness',panel_structure,'derived_data')

    def forward_label_edge():
        d=pd.read_csv(root/'08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv')
        for h in HORIZONS:
            col=f'forward_{h}d_split_only'
            require(col in d.columns, f'missing {col}')
            last=d.groupby('symbol').tail(h)
            require(last[col].isna().all(), f'future {h}D labels at end of history!')
        require(set(d.dividend_adjustment.unique())=={'NOT_APPLIED'},'dividend status unexpectedly changed')
        return 'all terminal 1/3/5D labels withheld; split-only not mislabeled total return'
    check('forward_horizon_boundaries_and_dividend_scope',forward_label_edge,'causality')

    def exante_repair():
        d=pd.read_csv(root/'08_DERIVED/STAGE23/EXANTE_UNIVERSE_PREDICTIONS_ALL.csv')
        require(len(d)==110889,f'prediction count incorrect {len(d)}')
        require(set(d.horizon)==HORIZONS,'incorrect prediction horizons')
        require(not d.duplicated(['ticker','session_date','horizon','method']).any(),'duplicate prediction key')
        require((~d.label_observed.astype(bool)).sum()==933,f'wrong unknown label count {(~d.label_observed.astype(bool)).sum()}')
        require(d.predicted_p_up.between(0,1).all(),'probabilities outside [0,1]')
        return '110,889 ex-ante predictions, 933 unlabeled rows retained'
    check('exante_predictions_not_filtered_by_future_label',exante_repair,'causality')

    def technical_inference():
        p=pd.read_csv(root/'08_DERIVED/STAGE24/EXANTE_TECHNICAL_OOS_PREDICTIONS.csv')
        require(set(p.horizon)==HORIZONS,'bad horizons')
        require(p.prob.between(0,1).all(),'probabilities invalid')
        require((~p.label_known.astype(bool)).any(),'known-label filter leaked into inference universe')
        s=p.groupby(['method','horizon']).size(); require(s.nunique()==1,'inconsistent inference universe')
        require(p[['symbol','session_date','horizon','method']].duplicated().sum()==0,'duplicate technical predictions')
        return f'{len(p):,} technical predictions; same inference universe across methods'
    check('technical_prediction_inference_universe',technical_inference,'causality')

    def brier_gate():
        s=pd.read_csv(root/'08_DERIVED/STAGE24/GLOBAL_BRIER_SCORECARD.csv')
        require(set(s.horizon)==HORIZONS,'missing horizon in stage24')
        for h,g in s.groupby('horizon'):
            require((g.priced_n>0).all(),'zero sample in '+str(h))
            baseline=g.loc[g.method=='PREVALENCE','brier']
            require(len(baseline)==1,'baseline missing')
        improvement=[]
        for h,g in s.groupby('horizon'):
            baseline=float(g.loc[g.method=='PREVALENCE','brier'].iloc[0]);alt=g[g.method!='PREVALENCE']
            improvement.append({'horizon':int(h),'baseline_brier':baseline,'best_alternative_brier':float(alt.brier.min()),'alternative_beats_baseline':bool((alt.brier<baseline).any())})
        return json.dumps({'status':'NO_PROVEN_PREDICTIVE_GAIN','evidence':improvement})
    check('prediction_skill_gate_report_no_go_not_test_failure',brier_gate,'predictive_evidence')

    def event_quarantine():
        a=pd.read_csv(root/'08_DERIVED/STAGE24/FUNDAMENTAL_PARALLEL_EVENT_GATE.csv')
        b=pd.read_csv(root/'08_DERIVED/SEVEN_GRAPH_EDGE_QUARANTINE.csv')
        require(len(a)==10 and not a.model_ready.any(),'unsafe event included')
        require(len(b)==7,'expected seven graph edges')
        require(not b.approved_point_in_time_trading_feature.astype(bool).any() if b.approved_point_in_time_trading_feature.dtype==bool else all(str(x).lower()=='false' for x in b.approved_point_in_time_trading_feature),'unsafe graph edge promoted')
        return '10/10 event records and 7/7 graph edges remain PIT-quarantined'
    check('fundamental_pit_quarantine',event_quarantine,'fundamental_evidence')

    def cost_monotonicity():
        d=pd.read_csv(root/'08_DERIVED/STAGE23/REPAIRED_CAPITAL_SENSITIVITY.csv')
        require({0,5,10,25}<=set(d.per_side_bps),'missing cost scenarios')
        for _,g in d.groupby(['horizon','method']):
            g=g.sort_values('per_side_bps')
            vals=g.model_capital_10000_proxy.values
            require(np.all(np.diff(vals)<=1e-5),'cost increases capital for fixed trade sequence')
        return '5/10/25bps per-side sensitivity monotone for all evaluated series'
    check('simulated_cost_sensitivity_monotone',cost_monotonicity,'execution_proxy')

    def archive_previous_bytes():
        if original_zip is None or not original_zip.is_file():
            raise FileNotFoundError('Previous v0.30 ZIP not supplied; ancestry check cannot be completed')
        with zipfile.ZipFile(original_zip) as z:
            names=[i.filename for i in z.infolist() if not i.is_dir()]
            mismatch=[]
            for n in names:
                p=root/n
                if not p.is_file() or hashlib.sha256(p.read_bytes()).digest()!=hashlib.sha256(z.read(n)).digest():mismatch.append(n)
            require(not mismatch, f'{len(mismatch)} historical members changed: {mismatch[:3]}')
        return f'{len(names)} previous Master files content SHA match'
    if original_zip is not None and original_zip.is_file():
        check('master_v030_ancestry_unchanged',archive_previous_bytes,'archive_integrity')
    else:
        results.append({'name':'master_v030_ancestry_unchanged','domain':'archive_integrity','status':'BLOCKED','detail':'Need --prior-zip path to v0.30; never infer unchanged ancestry without both ZIPs','seconds':0})

    for name,domain,details in [
      ('real_sip_bid_ask_quotes','execution_evidence','No complete PIT historical NBBO quote set or authenticated fill model in Master'),
      ('full_cash_dividends_and_corporate_actions','corporate_actions','Only split-only returns verified; historical dividend total-return sequence not validated'),
      ('first_public_news_and_analyst_vintage','fundamental_evidence','Missing verified public-time earnings news and analyst consensus as-of vintages'),
      ('time_varying_supplier_graph_pit','fundamental_evidence','Supplier link weights effective as-of time and sources not verified'),
      ('independent_untouched_external_holdout','statistical_confirmation','Existing 2022-2026 experiments repeatedly inspected; no untouched out-of-sample confirmation'),
      ('live_paper_execution_and_net_alpha','trading_readiness','No independently reproducible actual fills or live paper-trading record')
    ]:
        results.append({'name':name,'domain':domain,'status':'BLOCKED','detail':details,'seconds':0})
    return results

def pytest_suite(root:Path, log:Path, timeout_seconds=180):
    # Historical tests need their original relative paths; adapt *only execution environment*.
    symlinks=[('02_CODE/STAGE18_TO_20/src','.'),('02_CODE/STAGE18_TO_20/output','../../08_DERIVED'),('02_CODE/STAGE22/CROSS_SECTION_DAILY.csv','../../08_DERIVED/STAGE22/CROSS_SECTION_DAILY.csv')]
    created=[]
    for rel,dst in symlinks:
        p=root/rel
        if not p.exists() and not p.is_symlink():
            p.symlink_to(dst,target_is_directory=rel.endswith('/src') or rel.endswith('/output'))
            created.append(p)
    tests=sorted(root.rglob('test_*.py'))
    paths=set(str(p.parent.resolve()) for p in tests)
    paths|={str(root/q) for q in ['02_CODE/STAGE18_TO_20','02_CODE/STAGE21','02_CODE/STAGE22','02_CODE/STAGE24']}
    env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',RIFT135_PANEL=str(root/'08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv'),RIFT135_STAGE24_OUTPUT=str(root/'08_DERIVED/STAGE24'),PYTHONPATH=os.pathsep.join(sorted(paths)))
    args=[sys.executable,'-m','pytest','-q','-ra','-p','no:cacheprovider','--disable-warnings','--tb=short']
    legacy_blockers=[]
    if not Path('/mnt/data/RIFT135_Independent_Research_Master_v0.27_2026-10-26.zip').is_file():
        args.append('--deselect=02_CODE/STAGE22/test_stage22.py::Stage22Tests::test_prediction_source_and_archive_immutable')
        legacy_blockers.append('Stage22 historical absolute /mnt/data/v0.27 ZIP dependency unavailable; legacy test deselected explicitly')
    started=time.monotonic()
    try:
        proc=subprocess.run(args,cwd=root,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout_seconds)
        log.parent.mkdir(parents=True,exist_ok=True);log.write_text(proc.stdout,encoding='utf-8')
        m=re.search(r'(\d+) passed(?:, (\d+) failed)?(?:, (\d+) skipped)? in [\d.]+s',proc.stdout)
        return {'status':'PASS' if proc.returncode==0 else 'FAIL','seconds':round(time.monotonic()-started,2),'discovered_test_modules':len(tests),'legacy_env_blockers':legacy_blockers,'summary':m.group(0) if m else proc.stdout[-700:],'returncode':proc.returncode,'log_path':str(log)}
    except subprocess.TimeoutExpired as exc:
        log.write_text(str(exc),encoding='utf-8')
        return {'status':'FAIL','seconds':timeout_seconds,'summary':'TIMEOUT','returncode':124,'discovered_test_modules':len(tests),'legacy_env_blockers':legacy_blockers,'log_path':str(log)}
    finally:
        for p in created:p.unlink()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT_DEFAULT);ap.add_argument('--prior-zip',type=Path);ap.add_argument('--out',type=Path,default=Path('AUTO_QA_RESULT'));ap.add_argument('--pytest-timeout',type=int,default=180); a=ap.parse_args()
    root=a.root.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    checks=run_checks(root,a.prior_zip)
    suite=pytest_suite(root,out/'pytest_all.log',a.pytest_timeout)
    summary={'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(),'input_master_release':'v0.30','scope':'11 symbols, 1/3/5 trading sessions','software_suite':suite,'checks':checks,'check_counts':dict(collections.Counter(c['status'] for c in checks)),'gate_counts':{'hard_failures':sum(c['status']=='FAIL' for c in checks)+(suite['status']!='PASS'),'external_evidence_blockers':sum(c['status']=='BLOCKED' for c in checks)},'trading_alpha_approved':False,'research_result':'NO_GO_FOR_LIVE_TRADING'}
    (out/'AUTO_QA_RESULT.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    with (out/'AUTO_QA_CHECKS.csv').open('w',newline='',encoding='utf-8') as f:
        dw=csv.DictWriter(f,fieldnames=['name','domain','status','detail','seconds']);dw.writeheader();dw.writerows(checks)
    print(json.dumps({'software_suite':suite,'check_counts':summary['check_counts'],'trading_alpha_approved':False},ensure_ascii=False,indent=2),flush=True)
    return 1 if summary['gate_counts']['hard_failures'] else 0

if __name__=='__main__':sys.exit(main())
