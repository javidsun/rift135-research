from pathlib import Path
import zipfile,shutil,hashlib,json,os
BASE=Path('/mnt/data')
OLD=BASE/'RIFT135_Independent_Research_Master_v0.29_2026-10-26.zip'
NEW=BASE/'RIFT135_Independent_Research_Master_v0.30_2026-10-26.zip'
SRC=BASE/'rift_stage24'
entries={
 '00_START_HERE/CURRENT_STATE_v0.30_FA.md':SRC/'docs/CURRENT_STATE_v0.30_FA.md',
 '00_START_HERE/RELEASE_CHANGELOG_v0.30.md':SRC/'docs/RELEASE_CHANGELOG_v0.30.md',
 '06_RESEARCH/32_STAGE24_PARALLEL_MATH_TECH_FUND/REPORT_FA.md':SRC/'reports/REPORT_FA.md',
 '06_RESEARCH/32_STAGE24_PARALLEL_MATH_TECH_FUND/SOURCES.json':SRC/'docs/SOURCES.json',
 '06_RESEARCH/32_STAGE24_PARALLEL_MATH_TECH_FUND/REPRODUCE.md':SRC/'docs/REPRODUCE.md',
 '06_RESEARCH/32_STAGE24_PARALLEL_MATH_TECH_FUND/SOURCE_RECEIPT_v0.30.json':SRC/'docs/SOURCE_RECEIPT_v0.30.json',
 '06_RESEARCH/32_STAGE24_PARALLEL_MATH_TECH_FUND/AGENTS_STAGE24.md':SRC/'docs/AGENTS_STAGE24.md',
 'project/rules/RESEARCH_RULES_v0.30.yaml':SRC/'docs/RESEARCH_RULES_v0.30.yaml',
 'docs/adrs/ADR-0030-parallel-technical-and-pit-fundamental.md':SRC/'docs/ADR-0030-parallel-technical-and-pit-fundamental.md',
 'docs/rfcs/RFC-0030-dual-track-research-protocol.md':SRC/'docs/RFC-0030-dual-track-research-protocol.md',
 '02_CODE/STAGE24/stage24_parallel_research.py':SRC/'code/stage24_parallel_research.py',
 '02_CODE/STAGE24/pattern_event_study.py':SRC/'code/pattern_event_study.py',
 '02_CODE/STAGE24/build_master_v030.py':SRC/'code/build_master_v030.py',
 '02_CODE/STAGE24/tests/test_stage24.py':SRC/'tests/test_stage24.py',
 '05_LOGS/STAGE24/main_ablation.log':SRC/'reports/run.log',
 '05_LOGS/STAGE24/pattern_tests.log':SRC/'reports/patterns.log',
 '05_LOGS/STAGE24/pytest.log':SRC/'reports/pytest.log',
}
for p in (SRC/'outputs').glob('*'):
 if p.is_file():entries[f'08_DERIVED/STAGE24/{p.name}']=p
with zipfile.ZipFile(OLD) as z:
 original=z.namelist()
 assert len(original)==len(set(original)), 'prior archive contains duplicate names'
 assert not(set(original)&set(entries)), 'would overwrite old ZIP members'
 print('old entries',len(original),'new entries',len(entries),flush=True)
shutil.copyfile(OLD,NEW)
with zipfile.ZipFile(NEW,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
 for arc,p in entries.items():
  z.write(p,arc)
  print('added',arc,flush=True)
# check entire ZIP CRC, old member content identical sha, and manifest.
with zipfile.ZipFile(OLD) as a,zipfile.ZipFile(NEW) as b:
 assert not b.testzip(), 'crc failed'
 assert len(b.namelist())==len(original)+len(entries)
 mismatch=[]
 for i,name in enumerate(original):
  if hashlib.sha256(a.read(name)).digest()!=hashlib.sha256(b.read(name)).digest():mismatch.append(name)
 assert not mismatch,mismatch
for arc,p in entries.items():
 with zipfile.ZipFile(NEW) as b:
  if hashlib.sha256(b.read(arc)).digest()!=hashlib.sha256(p.read_bytes()).digest():raise ValueError(arc)
receipt={'date_utc':'2026-10-26','release':'v0.30','archive':NEW.name,'size_bytes':NEW.stat().st_size,'sha256':hashlib.sha256(NEW.read_bytes()).hexdigest(),
 'old_file_members_preserved_sha256':len(original),'new_members':len(entries),'total_members':len(original)+len(entries),'zip_crc':'PASS',
 'tests':'12 passing pytest; 5 mathematical kernel identities included in script',
 'qualification':'EXPLORATORY_NO_FRESH_HOLDOUT_NO_PIT_FUNDAMENTAL_FUSION_NO_EXECUTABLE_ALPHA'}
(BASE/'RIFT135_Master_v0.30_BUILD_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
