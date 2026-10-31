"""RIFT-135 v0.41 additive, audited ZIP release. No earlier member re-compressed."""
import json,hashlib,zipfile,shutil,os,sys
from pathlib import Path
P=Path('/mnt/data/rift_v041_work'); A=P/'artifacts'
PARENT=P/'RIFT135_Independent_Research_Master_v0.40_2026-10-27.zip'
CHILD=Path('/mnt/data/RIFT135_Independent_Research_Master_v0.41_2026-10-27.zip')
RECEIPT=Path('/mnt/data/RIFT135_v0.41_MASTER_BUILD_RECEIPT.json')
SHA_040='3c56d9697d5ee7e39c5e294d6037e163358a8522600c656aa5bf39deb3d45d4e'
def sha_file(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for x in iter(lambda:f.read(2**20),b''):h.update(x)
 return h.hexdigest()
def sha_prefix(p,n):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  while n:
   b=f.read(min(2**20,n));assert b;h.update(b);n-=len(b)
 return h.hexdigest()

old_map={
 '00_START_HERE/CURRENT_RELEASE_v0.41_FA.md':A/'STAGE35_REPORT_FA.md',
 '02_CODE/STAGE35/holdout_v041.py':A/'holdout_v041.py',
 '02_CODE/STAGE35/test_stage35.py':A/'test_stage35.py',
 '02_CODE/STAGE35/create_release_docs.py':A/'create_release_docs.py',
 '02_CODE/STAGE35/build_master_v041.py':A/'build_master_v041.py',
 '06_RESEARCH/41_STAGE35_HOLDOUT/PREREGISTRATION_ORIGINAL.yaml':A/'PREREGISTRATION_HOLDOUT_v041.yaml',
 '06_RESEARCH/41_STAGE35_HOLDOUT/PREREGISTRATION_AMENDED_BEFORE_SCORE.yaml':A/'PREREGISTRATION_HOLDOUT_v041_AMENDED.yaml',
 '06_RESEARCH/41_STAGE35_HOLDOUT/POST_ACCESS_QA_AMENDMENT.md':A/'POST_ACCESS_QA_AMENDMENT.md',
 '06_RESEARCH/41_STAGE35_HOLDOUT/SHA_CORRECTION_NOTE.md':A/'SHA_CORRECTION_NOTE.md',
 '06_RESEARCH/41_STAGE35_HOLDOUT/REPORT_FA.md':A/'STAGE35_REPORT_FA.md',
 '06_RESEARCH/41_STAGE35_HOLDOUT/LEARNINGS_FA.md':A/'LEARNINGS_FA.md',
 '06_RESEARCH/41_STAGE35_HOLDOUT/DECISION_LOG.yaml':A/'DECISION_LOG_v041.yaml',
 '06_RESEARCH/41_STAGE35_HOLDOUT/REPRODUCE.md':A/'REPRODUCE.md',
 'project/rules/RIFT135_HOLDOUT_CONSUMPTION_RULES_v041.md':A/'RULES_v041.md',
 'project/rules/RIFT135_HOLDOUT_CONSUMPTION_RULES_v041.yaml':A/'RULES_v041.yaml',
 'docs/adrs/ADR-0041-holdout-consumption-and-early-close.md':A/'ADR-0041.md',
 'docs/rfcs/RFC-0041-forward-risk-and-execution.md':A/'RFC-0041.md',
 '05_LOGS/STAGE35/HOLDOUT_FIRST_ATTEMPT_SOURCE_GATE_FAILED.log':A/'holdout_run.log',
 '05_LOGS/STAGE35/HOLDOUT_FIRST_SCORE_UNCORRECTED.log':A/'holdout_run_corrected.log',
 '05_LOGS/STAGE35/STAGE35_TESTS_PASS.log':A/'stage35_tests.log',
 '05_LOGS/STAGE35/STAGE35_TESTS_PARENT_HASH_EXPECTATION_FIXED.log':A/'stage35_tests_pre_fix.log',
 '09_CHARTS/STAGE35/DEV_VS_HOLDOUT.png':A/'RIFT135_v041_DEV_VS_HOLDOUT.png',
 '09_CHARTS/STAGE35/TURNOVER.png':A/'RIFT135_v041_TURNOVER.png',
 '08_DERIVED/STAGE35/QA_PRE_CORRECTION_PRIMARY_SCORECARD.csv':A/'PRE_CORRECTION_PRIMARY_SCORECARD.csv',
 '08_DERIVED/STAGE35/QA_PRE_CORRECTION_EXECUTION_RECEIPT.json':A/'PRE_CORRECTION_EXECUTION_RECEIPT.json',
 '08_DERIVED/STAGE35/RAW_VS_DERIVED_DISCREPANCIES_FIRST_SCORE.csv':A/'RAW_VS_DERIVED_DISCREPANCIES.csv',
}
# include actual complete first score with explicit prefixes, plus complete corrected artifacts
for p in sorted((A/'results_first_score').glob('*')):
 if p.is_file():old_map[f'08_DERIVED/STAGE35/FIRST_SCORE_UNCORRECTED/{p.name}']=p
for p in sorted((A/'results').glob('*')):
 if p.is_file():old_map[f'08_DERIVED/STAGE35/FINAL_CORRECTED/{p.name}']=p

# source availability gate: no credentials recorded
source_status=A/'SOURCE_ACCESS_GATE_v041.json'
source_status.write_text(json.dumps({'version':'v0.41','SIP_original_minutes':'21 monthly CSV receipts verified original 2025 and 2026',
 'historical_bidask_quotes_fetched':0,'api_credentials_env':'NOT_SET_NO_SECRETS_RECORDED',
 'cash_dividends_complete':False,'ALFRED_PIT_qualified_rows':0,
 'NET_ALPHA':'NOT_PROVEN','GO_LIVE':'NO_GO'},indent=2)+'\n')
old_map['06_RESEARCH/41_STAGE35_HOLDOUT/SOURCE_ACCESS_GATE_v041.json']=source_status

assert not CHILD.exists() and PARENT.exists()
assert sha_file(PARENT)==SHA_040,'Parent master does not match actual library receipt'
assert all(p.is_file() for p in old_map.values())
with zipfile.ZipFile(PARENT) as parent:
 old=parent.namelist();assert len(old)==656 and len(set(old))==656
 assert not set(old_map).intersection(old)
 starts=parent.start_dir
 original_infos={n:parent.getinfo(n) for n in old}
 prefix_before=sha_prefix(PARENT,starts)

manifest={'schema_version':1,'project':'RIFT-135','version':'v0.41','parent':'v0.40',
 'parent_sha256':SHA_040,'parent_members':len(old),'old_local_compressed_prefix_length':starts,
 'old_local_compressed_prefix_sha256':prefix_before,'holdout_2025plus_consumed':True,
 'first_score_early_close_issue_disclosed':True,
 'model_tuned_on_holdout':False,'trade_approval':'NO_GO',
 'new_files':[{'path':k,'size':p.stat().st_size,'sha256':sha_file(p)} for k,p in sorted(old_map.items())]}
mp=A/'ADDITIVE_MANIFEST_v041.json';mp.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
old_map['06_RESEARCH/41_STAGE35_HOLDOUT/ADDITIVE_MANIFEST_v041.json']=mp
shutil.copyfile(PARENT,CHILD)
with zipfile.ZipFile(CHILD,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n,p in sorted(old_map.items()):z.write(p,arcname=n)
print('ZIP complete, performing member integrity QA...',flush=True)
with zipfile.ZipFile(CHILD) as child,zipfile.ZipFile(PARENT) as parent:
 names=child.namelist()
 assert len(names)==len(old)+len(old_map) and len(names)==len(set(names))
 assert set(old).issubset(names)
 for n in old:
  x,y=parent.getinfo(n),child.getinfo(n)
  assert (x.CRC,x.file_size,x.compress_size,x.compress_type,x.flag_bits,x.header_offset,x.external_attr,x.date_time)==(y.CRC,y.file_size,y.compress_size,y.compress_type,y.flag_bits,y.header_offset,y.external_attr,y.date_time)
 assert sha_prefix(CHILD,starts)==prefix_before,'Compressed old content changed'
 for n,p in old_map.items():
  assert hashlib.sha256(child.read(n)).hexdigest()==sha_file(p),f'new file hash failed {n}'
 print('Scanning every ZIP member CRC (now that 2025+ is authorized/consumed)...',flush=True)
 bad=child.testzip()
 assert bad is None, f'CRC failure {bad}'

meta={'project':'RIFT-135','release':'v0.41','date':'2026-10-27',
 'parent_master':'v0.40','parent_sha256':SHA_040,'parent_members':656,
 'new_members':len(old_map),'total_members':len(old)+len(old_map),
 'old_members_modified_or_deleted':0,'old_member_metadata_identical':True,
 'old_member_compressed_bytes_identical':True,'all_members_CRC':'PASS',
 'new_file_sha256':'PASS','new_stage35_tests':'21_PASS',
 'prior_legacy_tests_not_rerun':'v0.40 prior receipt says 57 PASS; this run separate dev reproduction and 21 new tests',
 'raw_market_2025plus_receipts':'21_verified_3823388_original_minute_rows',
 'holdout_data_decoded':True,'holdout_consumed':True,
 'primary_risk_horizons_passed':[1,3], '5d':'SECONDARY_ONLY',
 'calibration_after_holdout':False, 'post_score_data_integrity_calendar_amendment':True,
 'net_tradable_alpha':'NOT_PROVEN','real_trade':'NO_GO',
 'archive_sha256':sha_file(CHILD),'archive_size_bytes':CHILD.stat().st_size,
 'archive_path':str(CHILD)}
RECEIPT.write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(meta,indent=2),flush=True)
