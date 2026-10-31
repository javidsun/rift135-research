"""Losslessly append Stage33 content to RIFT-135 canonical Master v0.38.

Never writes into parent Master. Parent old local ZIP compressed byte payload
and metadata are verified unchanged; only new named files are appended.
"""
from __future__ import annotations
import hashlib, json, shutil, zipfile, io, os
from pathlib import Path

EXPECTED_PARENT_SHA='cff7ab43728c362b53ac5e1d1a224f419b37e3bc8ba1d42f8adb170c6b6182d0'
ROOT=Path(__file__).resolve().parents[1]
FILE_MAP={
 '02_CODE/STAGE33/stage33_risk_budget.py':'code/stage33_risk_budget.py',
 '02_CODE/STAGE33/test_stage33.py':'code/test_stage33.py',
 '02_CODE/STAGE33/create_figures_and_report.py':'code/create_figures_and_report.py',
 '02_CODE/STAGE33/build_master_v039.py':'code/build_master_v039.py',
 '05_LOGS/STAGE33/stage33_experiment.log':'qa/run.log',
 '05_LOGS/STAGE33/stage33_pytest.log':'qa/pytest.log',
 '06_RESEARCH/39_STAGE33_RISK_UTILITY/PREREGISTRATION.yaml':'research/PREREGISTRATION.yaml',
 '06_RESEARCH/39_STAGE33_RISK_UTILITY/REPORT_FA.md':'research/REPORT_FA.md',
 '06_RESEARCH/39_STAGE33_RISK_UTILITY/LEARNINGS_FA.md':'research/LEARNINGS_FA.md',
 '06_RESEARCH/39_STAGE33_RISK_UTILITY/DECISION_LOG.yaml':'research/DECISION_LOG.yaml',
 '06_RESEARCH/39_STAGE33_RISK_UTILITY/REPRODUCE.md':'research/REPRODUCE.md',
 '06_RESEARCH/39_STAGE33_RISK_UTILITY/AGENTS_STAGE33.md':'research/AGENTS_STAGE33.md',
 '06_RESEARCH/39_STAGE33_RISK_UTILITY/PIPELINE_PROGRESS.mmd':'research/PIPELINE_PROGRESS.mmd',
 '08_DERIVED/STAGE33/RISK_BUDGET_LEDGER.csv':'derived/RISK_BUDGET_LEDGER.csv',
 '08_DERIVED/STAGE33/RISK_BUDGET_PRIMARY_SCORECARD.csv':'derived/RISK_BUDGET_PRIMARY_SCORECARD.csv',
 '08_DERIVED/STAGE33/RISK_BUDGET_BY_YEAR.csv':'derived/RISK_BUDGET_BY_YEAR.csv',
 '08_DERIVED/STAGE33/RISK_BUDGET_LAG_PLACEBO.csv':'derived/RISK_BUDGET_LAG_PLACEBO.csv',
 '08_DERIVED/STAGE33/RISK_FORECAST_CALIBRATION_QUINTILES.csv':'derived/RISK_FORECAST_CALIBRATION_QUINTILES.csv',
 '08_DERIVED/STAGE33/EXECUTION_RECEIPT.json':'derived/EXECUTION_RECEIPT.json',
 '08_DERIVED/STAGE33/RIFT135_RISK_PROGRESS_v039.png':'charts/RIFT135_RISK_PROGRESS_v039.png',
 '08_DERIVED/STAGE33/RIFT135_EXPOSURE_TRADEOFF_v039.png':'charts/RIFT135_EXPOSURE_TRADEOFF_v039.png',
 'docs/rfcs/RFC-0039-risk-budget-utility.md':'research/RFC-0039.md',
 'docs/adrs/ADR-0039-no-deployment-without-exposure-fairness.md':'research/ADR-0039.md',
 'project/rules/RIFT135_RISK_UTILITY_RULES_v039.md':'research/RULES_v039.md',
 'project/rules/RIFT135_RISK_UTILITY_RULES_v039.yaml':'research/RULES_v039.yaml',
 '00_START_HERE/CURRENT_RELEASE_v0.39_FA.md':'research/CURRENT_RELEASE_FA.md',
}

def sha(path:Path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(8<<20),b''):h.update(b)
 return h.hexdigest()

def hash_first(path:Path,n:int):
 h=hashlib.sha256()
 with path.open('rb') as f:
  while n:
   b=f.read(min(n,8<<20));assert b;n-=len(b);h.update(b)
 return h.hexdigest()

def main(parent:Path,out:Path):
 assert parent.exists();parent_sha=sha(parent);assert parent_sha==EXPECTED_PARENT_SHA,(parent_sha,EXPECTED_PARENT_SHA)
 with zipfile.ZipFile(parent) as z:
  inherited={a.filename:(a.CRC,a.file_size,a.compress_size,a.header_offset,a.compress_type,a.flag_bits,a.date_time,a.external_attr) for a in z.infolist()}
  assert len(inherited)==596 and len(z.namelist())==596
  prefix=z.start_dir;old_prefix_hash=hash_first(parent,prefix)
 assert len(FILE_MAP)==len(set(FILE_MAP)) and not set(FILE_MAP).intersection(inherited)
 new=[]
 for name,rel in FILE_MAP.items():
  source=ROOT/rel;assert source.exists(),str(source)
  new.append({'path':name,'sha256':sha(source),'bytes':source.stat().st_size})
 pre={'release':'v0.39','input_parent':'v0.38','parent_archive_sha256':parent_sha,'inherited_members':596,
  'inherited_compressed_prefix_len':prefix,'inherited_prefix_sha256':old_prefix_hash,
  'experiment_id':'RIFT135-DEV-20261027-05','new_file_manifest':new,
  '2025_plus_market_data_decoded_for_experiment':False,'ALFRED_feature_approved':False,
  'live_trading':'NO_GO','research_risk_budget_promoted':False}
 manifest=ROOT/'qa'/'STAGE33_ADDITIVE_MANIFEST.json';manifest.write_text(json.dumps(pre,ensure_ascii=False,indent=2)+'\n')
 all_add={**FILE_MAP, '06_RESEARCH/39_STAGE33_RISK_UTILITY/STAGE33_ADDITIVE_MANIFEST.json':'qa/STAGE33_ADDITIVE_MANIFEST.json'}
 out.parent.mkdir(parents=True,exist_ok=True)
 assert not out.exists(), f'do not overwrite existing canonical release: {out}'
 shutil.copyfile(parent,out)
 with zipfile.ZipFile(out,mode='a',compression=zipfile.ZIP_DEFLATED,compresslevel=7,allowZip64=True) as z:
  for key,rel in all_add.items():z.write(ROOT/rel,arcname=key)
 # Inherited entry compression bytes are untouched in archive body;
 # central directory rewritten only to add new names.
 assert hash_first(out,prefix)==old_prefix_hash
 with zipfile.ZipFile(out) as z:
  assert len(z.namelist())==len(inherited)+len(all_add)
  assert len(set(z.namelist()))==len(z.namelist())
  for old,fields in inherited.items():
   a=z.getinfo(old)
   assert (a.CRC,a.file_size,a.compress_size,a.header_offset,a.compress_type,a.flag_bits,a.date_time,a.external_attr)==fields,old
  for key,rel in all_add.items():
   assert z.read(key)==(ROOT/rel).read_bytes(),key
  validated_new_crc=all(z.getinfo(k).CRC==__import__('zlib').crc32(z.read(k))&0xffffffff for k in all_add)
  assert validated_new_crc
 receipt={**pre,'old_members_deleted_or_modified':0,'new_members':len(all_add),'total_members':len(inherited)+len(all_add),
 'new_members_crc_passed':validated_new_crc,'old_compressed_payload_sha_match':True,'old_member_metadata_identical':True,
 'archive_bytes':out.stat().st_size,'archive_sha256':sha(out),
 'full_old_members_crc_rerun':False,'old_crc_inherited_from_unchanged_parent_metadata':True}
 receipt_file=ROOT/'qa'/'MASTER_v039_BUILD_RECEIPT.json';receipt_file.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
 return receipt

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--parent',required=True);p.add_argument('--out',required=True)
 a=p.parse_args();print(json.dumps(main(Path(a.parent),Path(a.out)),ensure_ascii=False,indent=2))
