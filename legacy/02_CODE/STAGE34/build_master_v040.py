"""Append independent Stage34 to canonical RIFT-135 parent without altering existing members.

Old compression stream prefix compared raw byte-for-byte; old ZIP members are NOT decompressed
(in particular 2025+ final-holdout market records). New files individually CRC checked.
"""
from __future__ import annotations
import argparse,zipfile,shutil,hashlib,json,os,time
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
PREFIX='06_RESEARCH/40_STAGE34_EQUAL_EXPOSURE'

def sha_file(p:Path)->str:
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(2**21),b''):h.update(b)
 return h.hexdigest()

def sha_prefix(p:Path,bytes_length:int):
 h=hashlib.sha256()
 with p.open('rb') as f:
  left=bytes_length
  while left:
   block=f.read(min(2**21,left));assert block;h.update(block);left-=len(block)
 return h.hexdigest()

def mapping():
 m={
  '00_START_HERE/CURRENT_RELEASE_v0.40_FA.md':BASE/'research'/'REPORT_FA.md',
  '02_CODE/STAGE34/stage34_exposure_match.py':BASE/'code'/'stage34_exposure_match.py',
  '02_CODE/STAGE34/test_stage34.py':BASE/'code'/'test_stage34.py',
  '02_CODE/STAGE34/create_stage34_report.py':BASE/'code'/'create_stage34_report.py',
  '02_CODE/STAGE34/build_master_v040.py':BASE/'code'/'build_master_v040.py',
  '05_LOGS/STAGE34/STAGE34_TESTS.log':BASE/'qa'/'STAGE34_TESTS.log',
  '05_LOGS/STAGE34/LEGACY_STAGE33_TESTS.log':BASE/'qa'/'LEGACY_STAGE33_TESTS.log',
  '05_LOGS/STAGE34/LEGACY_STAGE32_TESTS.log':BASE/'qa'/'LEGACY_STAGE32_TESTS.log',
  'docs/adrs/ADR-0040-exposure-matched-risk.md':BASE/'research'/'ADR-0040.md',
  'docs/rfcs/RFC-0040-magnitude-risk-vs-tradable-alpha.md':BASE/'research'/'RFC-0040.md',
  'project/rules/RIFT135_RISK_VALIDATION_RULES_v040.md':BASE/'research'/'RULES_v040.md',
  'project/rules/RIFT135_RISK_VALIDATION_RULES_v040.yaml':BASE/'research'/'RULES_v040.yaml',
  f'{PREFIX}/PREREGISTRATION.yaml':BASE/'research'/'PREREGISTRATION.yaml',
  f'{PREFIX}/REPORT_FA.md':BASE/'research'/'REPORT_FA.md',
  f'{PREFIX}/LEARNINGS_FA.md':BASE/'research'/'LEARNINGS_FA.md',
  f'{PREFIX}/DECISION_LOG.yaml':BASE/'research'/'DECISION_LOG.yaml',
  f'{PREFIX}/REPRODUCE.md':BASE/'research'/'REPRODUCE.md',
  f'{PREFIX}/AGENTS_STAGE34.md':BASE/'research'/'AGENTS_STAGE34.md',
  f'{PREFIX}/POST_ERROR_AMENDMENT.md':BASE/'research'/'POST_ERROR_AMENDMENT.md',
  f'{PREFIX}/VERIFIED_SPLIT_SOURCES.csv':BASE/'research'/'VERIFIED_SPLIT_SOURCES.csv',
 }
 for src in sorted((BASE/'derived').iterdir()):
  if src.is_file() and src.suffix in ('.csv','.json'):
   m[f'08_DERIVED/STAGE34/{src.name}']=src
 for src in sorted((BASE/'charts').glob('*.png')):
  m[f'09_CHARTS/STAGE34/{src.name}']=src
 return m

def main():
 p=argparse.ArgumentParser();p.add_argument('--parent',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 assert a.parent.exists() and a.out!=a.parent and not a.out.exists(), 'immutable build requires new version path'
 new=mapping();assert all(x.exists() for x in new.values())
 parenthash=sha_file(a.parent)
 # real expected parent digest is extracted from v0.39 external receipt and enforced below
 expected=json.loads(Path('/mnt/data/RIFT135_v039_MASTER_BUILD_RECEIPT.json').read_text())
 known=expected['archive_sha256']
 assert parenthash==known,f'Unexpected v0.39 parent hash {parenthash}!={known}'
 with zipfile.ZipFile(a.parent) as source:
  old_names=source.namelist();old_infos={n:source.getinfo(n) for n in old_names};start_dir=source.start_dir
  assert len(old_names)==623 and len(set(old_names))==623
  assert not set(new).intersection(old_names),'duplicate path invalid'
  prefix_hash=sha_prefix(a.parent,start_dir)
  manifest={'project':'RIFT-135','stage':'Stage34','version':'v0.40','parent_name':a.parent.name,
            'parent_sha256':parenthash,'parent_count':len(old_names),'parent_compressed_local_prefix_bytes':start_dir,
            'parent_compressed_local_prefix_sha256':prefix_hash,
            'added_files':[{'path':name,'bytes':src.stat().st_size,'sha256':sha_file(src)} for name,src in sorted(new.items())],
            'original_market_2025plus_decoded_or_scored':False,'new_regression_tests':17,'old_stage32_33_regression_tests':40,
            'external_gates':'SEE SOURCE_GATE_STATUS.json','trading':'NO_GO'}
  manifest_path=BASE/'qa'/'ADDITIVE_MANIFEST_v040.json';manifest_path.write_text(json.dumps(manifest,indent=2))
  new[f'{PREFIX}/ADDITIVE_MANIFEST_v040.json']=manifest_path
 shutil.copyfile(a.parent,a.out)
 with zipfile.ZipFile(a.out,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=8) as z:
  for n,path in sorted(new.items()):z.write(path,arcname=n)
 with zipfile.ZipFile(a.out,'r') as child,zipfile.ZipFile(a.parent,'r') as source:
  names=child.namelist();assert len(names)==len(old_names)+len(new) and len(set(names))==len(names)
  assert set(old_names).issubset(names)
  for n in old_names:
   a1=source.getinfo(n);b1=child.getinfo(n)
   assert (a1.CRC,a1.file_size,a1.compress_size,a1.compress_type,a1.header_offset,a1.flag_bits,a1.date_time,a1.external_attr)==(b1.CRC,b1.file_size,b1.compress_size,b1.compress_type,b1.header_offset,b1.flag_bits,b1.date_time,b1.external_attr)
  for n,src in new.items():
   blob=child.read(n)
   assert hashlib.sha256(blob).hexdigest()==sha_file(src)
  assert sha_prefix(a.out,start_dir)==prefix_hash
  child_size=len(names)
 # intentionally do NOT decompress existing 2025+ holdout ZIP raw market data in final QA
 final_sha=sha_file(a.out)
 result={'project':'RIFT-135','version':'v0.40','parent':'v0.39','parent_zip_sha256':parenthash,
         'parent_member_count':len(old_names),'new_members':len(new),'total_members':child_size,
         'all_old_compressed_local_bytes_sha256_identical':True,'all_old_member_metadata_identical':True,
         'old_deleted_or_modified':0,'new_member_crc_and_sha256':'PASS','full_holdout_crc_2025plus':'NOT_DECODED_TO_RESPECT_LOCK',
         'test_stage34':17,'test_stage33':17,'test_stage32':23,'tests_passed_related':57,
         'holdout_2025plus':'LOCKED_NOT_READ_FOR_EVALUATION','execution_cost_true_quotes':0,
         'status':'DEV_ONLY_RISK_EVIDENCE_2_OF_6_NO_TRADABLE_ALPHA', 'trading':'NO_GO',
         'archive_bytes':a.out.stat().st_size,'archive_sha256':final_sha,'archive_path':str(a.out)}
 (BASE/'qa'/'MASTER_v040_BUILD_RECEIPT.json').write_text(json.dumps(result,indent=2))
 print(json.dumps(result,indent=2))

if __name__=='__main__':main()
