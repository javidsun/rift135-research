#!/usr/bin/env python3
"""Reproduce RIFT-135 Stage23 from one authoritative Master archive. Run locally (offline).
Usage: python run_from_master.py --master /path/RIFT135_Master_v0.29.zip --workspace /tmp/rift_reproduce
Requires numpy,pandas,scipy,statsmodels,scikit-learn,pyyaml (only for doc building).
"""
from pathlib import Path
import argparse, zipfile, subprocess,sys,hashlib
SOURCE={
'08_DERIVED/DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv':'DAILY_SPLIT_ONLY_SESSION_PANEL_2018_2026.csv',
'08_DERIVED/WALK_FORWARD_PREDICTIONS.csv':'WALK_FORWARD_PREDICTIONS.csv',
'08_DERIVED/STAGE21/NONOVERLAP_LONG_ONLY_TRADE_LEDGER.csv':'NONOVERLAP_LONG_ONLY_TRADE_LEDGER.csv',
'08_DERIVED/STAGE22/CROSS_SECTION_SCORECARD.csv':'CROSS_SECTION_SCORECARD.csv',
'02_CODE/STAGE18_TO_20/SPLIT_ISSUER_REGISTRY.csv':'SPLIT_ISSUER_REGISTRY.csv',
'06_RESEARCH/10_EVENT_EVIDENCE_LEDGER/EVENT_EVIDENCE_LEDGER_v0_7.csv':'EVENT_EVIDENCE_LEDGER_v0_7.csv',
'08_DERIVED/STAGE21/EVENT_GRAPH_GATE.csv':'EVENT_GRAPH_GATE.csv'
}
SCRIPTS=['research_stage23.py','corrected_predictions.py','repair_and_test.py','beta_regression_stage23.py','fast_placebo.py']
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--master',required=True);ap.add_argument('--workspace',required=True);args=ap.parse_args()
 master=Path(args.master);workspace=Path(args.workspace);workspace.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(master) as z:
  for src,dest in SOURCE.items():
   p=workspace/dest;p.write_bytes(z.read(src))
  for s in SCRIPTS:(workspace/s).write_bytes(z.read('02_CODE/STAGE23/'+s))
 def run(args):
  cmd=[sys.executable,str(workspace/args[0])]+args[1:]
  print('RUN',*cmd,flush=True);subprocess.run(cmd,cwd=workspace,check=True)
 run(['research_stage23.py'])
 for h in [1,3,5]:run(['corrected_predictions.py','--h',str(h)])
 import pandas as pd
 out=workspace/'outputs'
 a=pd.concat([pd.read_csv(out/f'EXANTE_UNIVERSE_PREDICTIONS_{h}D.csv') for h in (1,3,5)],ignore_index=True)
 a.to_csv(out/'EXANTE_UNIVERSE_PREDICTIONS_ALL.csv',index=False)
 run(['repair_and_test.py']);run(['beta_regression_stage23.py']);run(['fast_placebo.py'])
 print('ALL REQUIRED STAGE23 TESTS RAN. Compare SHA256/row counts with release receipts. All p-values exploratory.')
