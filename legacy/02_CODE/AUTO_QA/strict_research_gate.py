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

    def split_and_forward_label_reproduction():
        d=pd.read_csv(root/'08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv')
        factor=d['split_factor_to_2026_09'];raw=d['raw_close_last_rth_bar'];adj=d['split_only_close_ref_2026_09']
        good=raw.notna() & adj.notna() & factor.notna()
        require(good.any() and factor[good].gt(0).all(), 'no valid split inputs or nonpositive split factor')
        max_split_err=float((adj[good]-raw[good]/factor[good]).abs().max())
        require(max_split_err<1e-6,f'split adjustment mismatch {max_split_err}')
        computed={}
        for h in sorted(HORIZONS):
            label=f'forward_{h}d_split_only'
            expected=d.groupby('symbol',sort=False)[adj.name].shift(-h)/adj-1
            observed=d[label];valid=observed.notna()
            require((valid & expected.isna()).sum()==0, f'{h}d labels require unavailable future price')
            error=float((observed[valid]-expected[valid]).abs().max())
            require(error<1e-7, f'{h}D label algebra mismatch {error}')
            computed[h]={'observed':int(valid.sum()),'max_abs_error':error}
        return json.dumps({'split_adjustment_max_err':max_split_err,'forward_horizon':computed})
    check('reproduce_all_1_3_5_day_returns_from_prices',split_and_forward_label_reproduction,'label_correctness')

    def brier_independent_recalculation():
        probs=pd.read_csv(root/'08_DERIVED/STAGE24/EXANTE_TECHNICAL_OOS_PREDICTIONS.csv')
        scores=pd.read_csv(root/'08_DERIVED/STAGE24/GLOBAL_BRIER_SCORECARD.csv')
        require(not probs[['symbol','session_date','horizon','method']].duplicated().any(),'duplicate predictions')
        matched=0; max_diff=0.0
        for (h,method), g in probs.groupby(['horizon','method']):
            known=g[g.label_known.astype(bool) & g.y.notna()]
            require(len(known)>0,f'no known outcomes {h} {method}')
            require(known.y.isin([0,1]).all(), 'outcomes not binary')
            expected=float(np.square(known.prob-known.y).mean())
            row=scores.loc[(scores.horizon==h)&(scores.method==method)]
            require(len(row)==1, f'no unique score row {h} {method}')
            require(int(row.priced_n.iloc[0])==len(known),f'priced count mismatch {h} {method}')
            require(int(row.prediction_n.iloc[0])==len(g),'prediction count mismatch')
            diff=abs(float(row.brier.iloc[0])-expected);max_diff=max(max_diff,diff)
            require(diff<1e-11,f'Brier score not reproducible: {h} {method}: {diff}')
            matched+=1
        require(matched==len(scores),'unverified scorecard rows')
        return f'{matched} model/horizon Brier scores independently reproduced; max error={max_diff:.2g}'
    check('reproduce_all_brier_scores_from_saved_oos_predictions',brier_independent_recalculation,'predictive_evidence')

    def technical_rule_statistical_honesty():
        s=pd.read_csv(root/'08_DERIVED/STAGE24/RULE_PATTERN_SCORECARD.csv')
        require(len(s)==24, f'expected 24 registered rule/horizon tests, received {len(s)}')
        require(s[['horizon','rule']].duplicated().sum()==0,'duplicate rule/horizon')
        require(s.p_exploratory.between(0,1).all() and s.q_bh_24.between(0,1).all(),'invalid p or q')
        require((s.q_bh_24+1e-12>=s.p_exploratory).all(),'FDR-adjusted q < p')
        require(s.signal_reuse_lookahead.eq(False).all(),'explicit lookahead flag set')
        require(s.cost_not_applied.eq(True).all(),'gross-rule tests mislabeled net')
        return f'24 tests q-values valid; {int((s.q_bh_24<.05).sum())}/24 FDR-significant; returns explicitly gross'
    check('technical_24_rules_multiple_testing_and_gross_scope',technical_rule_statistical_honesty,'multiple_testing')

    def rth_market_data_consistency():
        d=pd.read_csv(root/'08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv')
        require(d['expected_rth_minutes'].isin([210,390]).all(),'invalid US session minutes: half day should be 210')
        require((d.observed_rth_minutes.between(0,d.expected_rth_minutes)).all(),'observed minutes exceed market session')
        require(np.allclose(d.rth_coverage,d.observed_rth_minutes/d.expected_rth_minutes,rtol=0,atol=1e-6),'coverage ratio not reproducible')
        require(d.rth_volume.ge(0).all() and d.rth_trades.ge(0).all(),'negative market volume/trades')
        require(d.session_date.min()=='2018-01-02' and d.session_date.max()=='2026-09-30','changed panel date bounds')
        return f'24,178 rows RTH calendar/half-days, minute ratios, nonnegative volume checked'
    check('rth_calendar_and_coverage_invariants',rth_market_data_consistency,'data_quality')

    def historical_model_no_proven_gain():
        s=pd.read_csv(root/'08_DERIVED/STAGE24/GLOBAL_BRIER_SCORECARD.csv')
        bad=[]
        for h,g in s.groupby('horizon'):
            base=float(g.loc[g.method=='PREVALENCE','brier'].iloc[0])
            best=float(g.loc[g.method!='PREVALENCE','brier'].min())
            if best < base: bad.append({'horizon':int(h),'gain':base-best})
        # A gain here would trigger a review, not immediately certify alpha.
        return json.dumps({'horizons_with_raw_brier_improvement':bad,'significant_oos_alpha_claim':'NOT_ESTABLISHED'})
    check('automated_predictive_research_findings_report',historical_model_no_proven_gain,'predictive_evidence')

    def archive_previous_bytes():
        manifest=root/'02_CODE/AUTO_QA/ANCESTRY_v030_SHA256.json'
        if not manifest.is_file():
            raise FileNotFoundError('v0.30 ancestry SHA256 manifest is required')
        expected=json.loads(manifest.read_text(encoding='utf-8'))['files']
        mismatch=[]
        for n,digest in expected.items():
            p=root/n
            if not p.is_file(): mismatch.append(n+' missing'); continue
            h=hashlib.sha256()
            with p.open('rb') as f:
                for b in iter(lambda:f.read(2*1024*1024),b''):h.update(b)
            if h.hexdigest()!=digest:mismatch.append(n+' SHA256')
        require(not mismatch, f'{len(mismatch)} historical members changed: {mismatch[:3]}')
        if original_zip is not None:
            require(original_zip.is_file(), 'provided previous Master ZIP does not exist')
            with zipfile.ZipFile(original_zip) as z:
                require({n for n in z.namelist() if not n.endswith('/')}==set(expected),'prior ZIP and saved ancestry manifest disagree')
        return f'{len(expected)} previous Master files SHA256 verified against immutable v0.30 manifest'
    check('master_v030_ancestry_unchanged',archive_previous_bytes,'archive_integrity')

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
    started=time.monotonic()
    try:
        proc=subprocess.run(args,cwd=root,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout_seconds)
        log.parent.mkdir(parents=True,exist_ok=True);log.write_text(proc.stdout,encoding='utf-8')
        m=re.search(r'(\d+) passed(?:, (\d+) failed)?(?:, (\d+) skipped)? in [\d.]+s',proc.stdout)
        return {'status':'PASS' if proc.returncode==0 else 'FAIL','seconds':round(time.monotonic()-started,2),'discovered_test_modules':len(tests),'summary':m.group(0) if m else proc.stdout[-700:],'returncode':proc.returncode,'log_path':log.name}
    except subprocess.TimeoutExpired as exc:
        log.write_text(str(exc),encoding='utf-8')
        return {'status':'FAIL','seconds':timeout_seconds,'summary':'TIMEOUT','returncode':124,'discovered_test_modules':len(tests),'log_path':log.name}
    finally:
        for p in created:p.unlink()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT_DEFAULT);ap.add_argument('--prior-zip',type=Path);ap.add_argument('--out',type=Path,default=Path('AUTO_QA_RESULT'));ap.add_argument('--pytest-timeout',type=int,default=180); a=ap.parse_args()
    root=a.root.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    suite=pytest_suite(root,out/'pytest_all.log',a.pytest_timeout)
    checks=run_checks(root,a.prior_zip)
    summary={'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(),'input_master_release':'v0.30','runner_release':'v0.31','scope':'11 symbols, 1/3/5 trading sessions','software_suite':suite,'checks':checks,'check_counts':dict(collections.Counter(c['status'] for c in checks)),'gate_counts':{'hard_failures':sum(c['status']=='FAIL' for c in checks)+(suite['status']!='PASS'),'external_evidence_blockers':sum(c['status']=='BLOCKED' for c in checks)},'trading_alpha_approved':False,'research_result':'NO_GO_FOR_LIVE_TRADING'}
    (out/'AUTO_QA_RESULT.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    with (out/'AUTO_QA_CHECKS.csv').open('w',newline='',encoding='utf-8') as f:
        dw=csv.DictWriter(f,fieldnames=['name','domain','status','detail','seconds']);dw.writeheader();dw.writerows(checks)
    print(json.dumps({'software_suite':suite,'check_counts':summary['check_counts'],'trading_alpha_approved':False},ensure_ascii=False,indent=2))
    return 1 if summary['gate_counts']['hard_failures'] else 0

if __name__=='__main__':sys.exit(main())
