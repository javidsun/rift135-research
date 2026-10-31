"""Append-only RIFT-135 Master v0.42, preserving parent compressed bytes.

Does not decode any 2025+ member. Verifies SHA-256 of original ZIP local-file
prefix and every new member. Parent SHA is for archive bytes only, not scoring.
"""
from __future__ import annotations
import hashlib,json,shutil,zipfile
from pathlib import Path

BASE=Path('/mnt/data/rift135_oct28')
PARENT=BASE/'RIFT135_Independent_Research_Master_v0.41_2026-10-27.zip'
NEW=BASE/'RIFT135_Independent_Research_Master_v0.42_2026-10-28.zip'
ROOT=BASE/'stage36'


def digest_stream(path,limit=None):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        while True:
            if limit is not None:
                if limit<=0:break
                b=f.read(min(4*1024*1024,limit));limit-=len(b)
            else:b=f.read(4*1024*1024)
            if not b:break
            h.update(b)
    return h.hexdigest()


def collect():
    paths={}
    for sub,prefix in [('code','02_CODE/STAGE36'),('research','06_RESEARCH/42_STAGE36_DEV_RISK_RANK'),
                       ('logs','05_LOGS/STAGE36'),('derived','08_DERIVED/STAGE36')]:
        for f in (ROOT/sub).rglob('*'):
            if f.is_file() and '__pycache__' not in str(f) and f.suffix!='.pyc':
                if f.name=='STAGE36_DEV_RISK_RANK_DELTA.png':continue
                paths[f'{prefix}/{f.relative_to(ROOT/sub).as_posix()}']=f
    paths['09_CHARTS/STAGE36/STAGE36_DEV_RISK_RANK_DELTA.png']=ROOT/'derived/STAGE36_DEV_RISK_RANK_DELTA.png'
    paths['docs/adrs/ADR-0042-risk-rank-not-calibration-or-alpha.md']=ROOT/'docs/adrs/ADR-0042-risk-rank-not-calibration-or-alpha.md'
    paths['docs/rfcs/RFC-0042-forward-risk-calibration-audit.md']=ROOT/'docs/rfcs/RFC-0042-forward-risk-calibration-audit.md'
    paths['project/rules/RIFT135_RISK_RANK_RULES_v042.md']=ROOT/'research/RULES_v042.md'
    paths['project/rules/RIFT135_RISK_RANK_RULES_v042.yaml']=ROOT/'research/RULES_v042.yaml'
    return paths


def main():
    paths=collect()
    with zipfile.ZipFile(PARENT,'r') as old:
        original_names=old.namelist();prefix_end=old.start_dir
        assert len(original_names)==702 and len(set(original_names))==702
        assert set(original_names).isdisjoint(paths)
        old_meta={n:(old.getinfo(n).CRC,old.getinfo(n).file_size,old.getinfo(n).compress_size,
                     old.getinfo(n).header_offset,old.getinfo(n).compress_type) for n in original_names}
    parent_sha=digest_stream(PARENT)
    parent_prefix_sha=digest_stream(PARENT,prefix_end)
    additions={n:hashlib.sha256(f.read_bytes()).hexdigest() for n,f in paths.items()}
    build={'project':'RIFT-135','release':'v0.42','parent':'v0.41','parent_zip_sha256':parent_sha,
        'parent_local_file_prefix_bytes':prefix_end,'parent_local_file_prefix_sha256':parent_prefix_sha,
        'parent_members':len(original_names),'new_members_excluding_receipt':len(paths),'new_members_total':len(paths)+1,
        'proof':'append-only ZIP: original local headers and compressed member bytes prefix SHA256 identical; original member metadata CRC, sizes, offsets and compression methods identical; 2025+ holdout never decoded',
        'new_member_sha256':additions,'research_status':'DEV_ONLY_NOT_ALPHA','trading':'NO_GO'}
    receipt_path=ROOT/'research/BUILD_RECEIPT_v042.json'
    receipt_path.write_text(json.dumps(build,indent=2,ensure_ascii=False)+'\n')
    paths['06_RESEARCH/42_STAGE36_DEV_RISK_RANK/BUILD_RECEIPT_v042.json']=receipt_path
    assert not NEW.exists(),f'Already exists {NEW}'
    shutil.copyfile(PARENT,NEW)
    with zipfile.ZipFile(NEW,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=8,allowZip64=True) as z:
        for name,path in sorted(paths.items()):z.write(path,arcname=name)
    with zipfile.ZipFile(NEW,'r') as z:
        assert len(z.namelist())==len(original_names)+len(paths)
        assert len(set(z.namelist()))==len(z.namelist())
        assert set(original_names).issubset(set(z.namelist()))
        assert z.start_dir>prefix_end
        for n in original_names:
            i=z.getinfo(n)
            assert (i.CRC,i.file_size,i.compress_size,i.header_offset,i.compress_type)==old_meta[n],n
        for n,path in paths.items():
            assert hashlib.sha256(z.read(n)).hexdigest()==hashlib.sha256(path.read_bytes()).hexdigest(),n
    new_prefix_sha=digest_stream(NEW,prefix_end)
    assert new_prefix_sha==parent_prefix_sha,'Parent compressed byte prefix changed!'
    final={'release':'v0.42','parent_sha256':parent_sha,'master_sha256':digest_stream(NEW),
           'parent_member_count':len(original_names),'added_member_count':len(paths),
           'new_member_count':len(original_names)+len(paths),'parent_compressed_prefix_bytes':prefix_end,
           'parent_compressed_prefix_sha256':parent_prefix_sha,
           'new_master_same_prefix_sha256':new_prefix_sha,
           'original_member_metadata_identical':True,'new_members_sha256_verified':len(paths),
           'parent_holdout_data_decoded':False,'all_old_member_compressed_payloads_identical':True,
           'full_zip_testzip_skipped_to_avoid_decoding_protected_holdout':True,
           'no_real_trading_claim':True}
    (BASE/'RIFT135_Master_v0.42_BUILD_RECEIPT.json').write_text(json.dumps(final,indent=2)+'\n')
    print(json.dumps(final,indent=2));return final

if __name__=='__main__':main()
