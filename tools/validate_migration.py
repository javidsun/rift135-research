"""Fail closed on tracked artifacts and verify every imported legacy byte."""
import hashlib,json,re,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'manifests/SOURCE_MIGRATION.json').read_text())
assert manifest['status']=='SOURCE_ONLY_MIGRATED'
files=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
allowed={'.py','.md','.json','.yaml','.yml','.txt','.sh','.gitignore'}
secret=re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}')
for name in filter(None,files):
 p=root/name
 assert not p.is_symlink(),name
 assert p.suffix.lower() in allowed or p.name=='.gitignore',name
 assert not any(x in {'.git','07_DATA','08_DERIVED','checkpoints','secrets','credentials'} for x in Path(name).parts),name
 assert not p.name.startswith('.env'),name
 data=p.read_bytes();data.decode('utf8')
 assert not data.startswith((b'PK\x03\x04',b'\x1f\x8b')),name
 assert not secret.search(data),f'Credential pattern in {name}'
 if p.suffix=='.py':compile(data,name,'exec')
 if p.suffix=='.sh':subprocess.run(['bash','-n',str(p)],check=True)
for row in manifest['records']:
 data=(root/row['destination']).read_bytes()
 assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'],row['destination']
assert len(manifest['records'])==manifest['migrated']
assert {n for n in files if n.startswith('legacy/')}=={x['destination'] for x in manifest['records']}
m=json.loads((root/'manifests/MASTER_RELEASES.json').read_text())
assert m['sun']['mode']=='SHADOW_ONLY' and m['sun']['ensemble_weight']==0
print(f"PASS tracked-file safety, syntax and byte identity: {manifest['migrated']} legacy files")
