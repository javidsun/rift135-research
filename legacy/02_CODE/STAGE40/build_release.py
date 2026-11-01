"""Append-only consolidated ZIP build; preserve compressed bytes of every parent member."""
import argparse,hashlib,json,shutil,struct,zipfile
from pathlib import Path

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def compressed_digest(path,info):
    with open(path,'rb') as f:
        f.seek(info.header_offset);head=f.read(30);v=struct.unpack('<IHHHHHIIIHH',head);assert v[0]==0x04034b50
        f.seek(info.header_offset+30+v[-2]+v[-1]);remain=info.compress_size;h=hashlib.sha256()
        while remain:
            b=f.read(min(remain,1048576));assert b;h.update(b);remain-=len(b)
        return h.hexdigest()
def build(parent,additions,output,expected,version):
    parent=Path(parent);root=Path(additions);output=Path(output)
    assert digest(parent)==expected,'parent SHA mismatch'
    assert not output.exists(),'never overwrite a release'
    files=sorted(p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and '.pytest_cache' not in p.parts and p.suffix!='.pyc')
    with zipfile.ZipFile(parent) as z:
        names=z.namelist();assert len(names)==len(set(names));old=set(names)
    added={str(p.relative_to(root)):digest(p) for p in files};assert not (old&set(added))
    manifest={'release':version,'parent_sha256':expected,'parent_members':len(old),'added_sha256':added,'preservation':'all parent compressed bytes and metadata preserved; no removals or overwrites','mode':'SHADOW_ONLY','ensemble_weight':0,'scientific_direction_gate':'NOT_PASSED','historical_pit':'NOT_FULLY_VERIFIED'}
    manifest_name=f'BUILD_MANIFEST_STAGE40_{version}.json';assert manifest_name not in old and manifest_name not in added
    output.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(parent,output)
    with zipfile.ZipFile(output,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files:z.write(p,str(p.relative_to(root)))
        z.writestr(manifest_name,json.dumps(manifest,indent=2))
    with zipfile.ZipFile(parent) as a,zipfile.ZipFile(output) as b:
        assert len(b.namelist())==len(set(b.namelist()))
        for x in a.infolist():
            y=b.getinfo(x.filename)
            fields=['CRC','file_size','compress_size','compress_type','header_offset','date_time','external_attr','extra','comment']
            assert all(getattr(x,k)==getattr(y,k) for k in fields),x.filename
            assert compressed_digest(parent,x)==compressed_digest(output,y),x.filename
        for name,h in added.items():assert hashlib.sha256(b.read(name)).hexdigest()==h
        b.read(manifest_name)
        assert len(b.infolist())==len(old)+len(added)+1
    assert digest(parent)==expected
    receipt={'release':version,'file':output.name,'sha256':digest(output),'bytes':output.stat().st_size,'parent_sha256':expected,'original_members_preserved':len(old),'original_modified_or_deleted':0,'added_members_including_manifest':len(added)+1,'total_members':len(old)+len(added)+1,'parent_compressed_bytes_and_metadata':'PASS','new_member_sha256_and_CRC':'PASS','parent_source_unchanged':'PASS','software_qa':'PASS_SCOPED','research_directional_advantage':'NOT_DEMONSTRATED','historical_PIT':'BLOCKED','mode':'SHADOW_ONLY'}
    return receipt
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--parent',required=True);p.add_argument('--additions',required=True);p.add_argument('--output',required=True);p.add_argument('--expected-sha',required=True);p.add_argument('--version',required=True);p.add_argument('--receipt',required=True);a=p.parse_args()
    r=build(a.parent,a.additions,a.output,a.expected_sha,a.version);Path(a.receipt).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
