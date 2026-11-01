"""Append-only v0.37 builder, verifying all v0.36 inherited compressed bytes.

Never decompresses or interprets the 2025+ holdout in ancestry checks.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,zipfile

EXPECTED_PARENT_SHA='9b5a5c5f0ebe35235df83951c84c2c6f08535e62a10c31b6fdd92c458b0dee81'

def sha(path,limit=None):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        remaining=limit
        while True:
            n=(1<<20) if remaining is None else min(1<<20,remaining)
            if not n:break
            data=f.read(n)
            if not data:break
            h.update(data)
            if remaining is not None:remaining-=len(data)
    return h.hexdigest()

def build(parent,root,dest,receipt):
    assert sha(parent)==EXPECTED_PARENT_SHA, 'wrong parent archive'
    with zipfile.ZipFile(parent) as old:
        old_info={i.filename:i for i in old.infolist()}
        old_prefix_len=old.start_dir
        assert len(old_info)==535 and len(old.infolist())==535
    parent_prefix_sha=sha(parent,old_prefix_len)
    files=[]
    for p in sorted(root.rglob('*')):
        if not p.is_file() or '/__pycache__/' in str(p) or '/.pytest_cache/' in str(p) or p.suffix=='.pyc':continue
        name=p.relative_to(root).as_posix()
        if name.startswith(('02_CODE/INGEST/','02_CODE/AUTO_QA/','12_STAGE30_REAL_ALFRED_VINTAGES/')):continue
        if name in old_info:raise AssertionError(f'old name conflict: {name}')
        files.append((name,p))
    shutil.copyfile(parent,dest)
    with zipfile.ZipFile(dest,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as out:
        for name,p in files:out.write(p,arcname=name)
    assert sha(dest,old_prefix_len)==parent_prefix_sha, 'parent compressed member prefix modified'
    with zipfile.ZipFile(dest) as child:
        new_info={i.filename:i for i in child.infolist()}
        assert len(new_info)==len(old_info)+len(files)
        assert len(child.infolist())==len(new_info)
        for name,a in old_info.items():
            b=new_info[name]
            for attr in ['CRC','file_size','compress_size','header_offset','compress_type','flag_bits']:
                assert getattr(a,attr)==getattr(b,attr),(name,attr)
        for name,p in files:
            assert child.read(name)==p.read_bytes(),name
        bad=child.testzip()
        assert bad is None,f'CRC failed: {bad}'
    data={'version':'v0.37','date':'2026-10-27','input_master':'v0.36','input_sha256':EXPECTED_PARENT_SHA,'input_member_count':len(old_info),'input_prefix_len':old_prefix_len,'input_prefix_sha256':parent_prefix_sha,'child_prefix_sha256':sha(dest,old_prefix_len),'old_members_compressed_bytes_identical':len(old_info),'old_member_metadata_identical':len(old_info),'old_members_deleted_or_modified':0,'new_members':len(files),'new_member_paths':[n for n,_ in files],'total_members':len(old_info)+len(files),'zip_crc':'PASS','archive_sha256':sha(dest),'archive_bytes':dest.stat().st_size,'experiment_id':'RIFT135-DEV-20261027-01','research_status':'DEV_ONLY_NO_PROVEN_ALPHA','2025_plus_market_holdout_decoded_for_experiments':False,'market_trading':'NO_GO'}
    receipt.write_text(json.dumps(data,indent=2,ensure_ascii=False))
    print(json.dumps({k:v for k,v in data.items() if k!='new_member_paths'},indent=2))

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--parent',type=Path,required=True);a.add_argument('--root',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--receipt',type=Path,required=True);x=a.parse_args();build(x.parent,x.root,x.out,x.receipt)
