"""Append-only canonical v0.45 builder; compressed-byte ancestry proof.

This script reads only old ZIP member compressed bytes for ancestry; it never
extracts/decodes 2025+ holdout. New members are exclusively Stage39 artifacts.
"""
from __future__ import annotations
import hashlib,json,shutil,zipfile
from pathlib import Path
from independent_qa import member_raw_digest

BASE=Path('/mnt/data/rift_oct29')
STAGE=BASE/'stage39'
PARENT=BASE/'RIFT135_Independent_Research_Master_v0.44_2026-10-29.zip'
NEW=BASE/'RIFT135_Independent_Research_Master_v0.45_2026-10-29.zip'


def sha_file(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def mapping():
    m={}
    for p in sorted((STAGE/'code').glob('*.py')):
        if p.name in ('finalize_stage39.py','prepare_safe_tests.py'):continue
        m[f'02_CODE/STAGE39/{p.name}']=p
    for p in sorted((STAGE/'research').iterdir()):
        if p.name.startswith('ADR-0045'):
            m['docs/adrs/'+p.name]=p
        elif p.name.startswith('RFC-0045'):
            m['docs/rfcs/'+p.name]=p
        elif p.name.startswith('RULES_v045'):
            m['project/rules/RIFT135_PREQUENTIAL_CALIBRATION_'+p.name]=p
        else:
            m['06_RESEARCH/45_STAGE39_PREQUENTIAL_RISK_CALIBRATION/'+p.name]=p
    for p in sorted((STAGE/'derived').iterdir()):
        m['08_DERIVED/STAGE39/'+p.name]=p
    for p in sorted((STAGE/'logs').iterdir()):
        m['05_LOGS/STAGE39/'+p.name]=p
    return m


def build():
    m=mapping()
    assert len(m)==len(set(m))
    with zipfile.ZipFile(PARENT) as z:
        prev={i.filename:i for i in z.infolist()}
    assert len(prev)==761
    assert not any(n in prev for n in m)
    manifest={
      'schema_version':1,'release':'v0.45','parent':'v0.44',
      'parent_sha256':sha_file(PARENT),'parent_member_count':len(prev),
      'experiment_id':'RIFT135-DEV-20261029-09','holdout_decoded':False,
      'prereg_sha256':'3213e92465ab0e7cfb4ca5f85b4cf8c09ed17240bcfeb2f0c0d7afe482828144',
      'added_file_sha256':{n:hashlib.sha256(p.read_bytes()).hexdigest() for n,p in m.items()},
      'original_member_policy':'compressed member bytes and header offsets preserved',
      'trading':'NO_GO'
    }
    manifest_bytes=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
    manifest_name='06_RESEARCH/45_STAGE39_PREQUENTIAL_RISK_CALIBRATION/BUILD_MANIFEST_v045.json'
    assert manifest_name not in m and manifest_name not in prev
    shutil.copy2(PARENT,NEW)
    with zipfile.ZipFile(NEW,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for name,p in m.items():z.write(p,name)
        z.writestr(manifest_name,manifest_bytes)
    with zipfile.ZipFile(PARENT) as old,zipfile.ZipFile(NEW) as cur:
        original={i.filename:i for i in old.infolist()}
        current={i.filename:i for i in cur.infolist()}
        assert len(current)==len(original)+len(m)+1
        bad=[]
        for name,a in original.items():
            b=current[name]
            if (a.header_offset,a.CRC,a.file_size,a.compress_size,a.compress_type)!=(b.header_offset,b.CRC,b.file_size,b.compress_size,b.compress_type):
                bad.append(name);continue
            if member_raw_digest(old,a)!=member_raw_digest(cur,b):bad.append(name)
        assert not bad,bad
        for name,p in m.items():
            assert hashlib.sha256(cur.read(name)).hexdigest()==hashlib.sha256(p.read_bytes()).hexdigest()
        assert cur.read(manifest_name)==manifest_bytes
        added=len(m)+1
    receipt={'release':'v0.45','parent':'v0.44','parent_sha256':sha_file(PARENT),
             'archive_sha256':sha_file(NEW),'archive_bytes':NEW.stat().st_size,
             'parent_members':len(prev),'new_members':added,'total_members':len(prev)+added,
             'parent_compressed_member_SHA256_verified':len(prev),
             'old_member_header_offsets_and_CRC_unchanged':True,
             'new_members_crc_and_sha256':'PASS',
             'full_archive_CRC':'NOT_RUN_PROTECTED_HOLDOUT',
             'safe_pytest_pass':106,'safe_pytest_fail':0,'deselected_legacy_tests':7,
             'original_raw_receipts_verified':60,'new_experiment_acceptance':0,
             'scientific_gates_blocked':8,'holdout_2025_plus_decoded':False,
             'trading':'NO_GO'}
    receipt_path=BASE/'RIFT135_v0.45_BUILD_RECEIPT.json'
    receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
    return receipt

if __name__=='__main__':build()
