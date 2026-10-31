#!/usr/bin/env python3
"""Rerun event audit without rereading the 15.9m minute bars, from verified panel."""
import argparse,csv,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pipeline import calendar_schedule, build_event_study
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--panel',required=True);p.add_argument('--sec-times',required=True);p.add_argument('--output',required=True)
 args=p.parse_args()
 with open(args.panel,encoding='utf8') as f:
  rows=list(csv.DictReader(f))
 build_event_study(args.master,rows,calendar_schedule('2018-01-01','2026-09-30'),args.output,args.sec_times)
