"""Lossless append-only canonical Master v0.38 builder. Runs in isolated working directory."""
from __future__ import annotations
import argparse, hashlib, json, shutil, zipfile, os
from pathlib import Path

EXPECTED_PARENT_SHA="26f772f966e804fb75d7238a04ecbb24d0cee10e7c8132a404a80591a1a860e9"
ROOT_DIRS={
    "PREREGISTRATION.yaml":"06_RESEARCH/38_STAGE32_MULTITRACK/PREREGISTRATION_DIRECTIONAL.yaml",
    "PREREGISTRATION_RISK.yaml":"06_RESEARCH/38_STAGE32_MULTITRACK/PREREGISTRATION_RISK.yaml",
    "PREREGISTRATION_RISK_ROBUSTNESS.yaml":"06_RESEARCH/38_STAGE32_MULTITRACK/PREREGISTRATION_RISK_ROBUSTNESS.yaml",
    "REPORT_FA.md":"06_RESEARCH/38_STAGE32_MULTITRACK/REPORT_FA.md",
    "REPRODUCE.md":"06_RESEARCH/38_STAGE32_MULTITRACK/REPRODUCE.md",
    "SOURCE_ACCESS_STATUS.yaml":"06_RESEARCH/38_STAGE32_MULTITRACK/SOURCE_ACCESS_STATUS.yaml",
    "AGENTS_STAGE32.md":"06_RESEARCH/38_STAGE32_MULTITRACK/AGENTS_STAGE32.md",
    "RULES.md":"project/rules/RIFT135_DEV_RISK_RULES_v038.md",
    "RULES.yaml":"project/rules/RIFT135_DEV_RISK_RULES_v038.yaml",
    "ADR-0038-risk-magnitude-dev-evidence.md":"docs/adrs/ADR-0038-risk-magnitude-dev-evidence.md",
    "RFC-0038-multi-track-falsifiable-experiments.md":"docs/rfcs/RFC-0038-multi-track-falsifiable-experiments.md",
    "stage32_experiment.py":"02_CODE/STAGE32/stage32_experiment.py",
    "stage32_risk_experiment.py":"02_CODE/STAGE32/stage32_risk_experiment.py",
    "stage32_risk_robustness.py":"02_CODE/STAGE32/stage32_risk_robustness.py",
    "test_stage32.py":"02_CODE/STAGE32/test_stage32.py",
    "build_master_v038.py":"02_CODE/STAGE32/build_master_v038.py",
    "TEST_OUTPUT.txt":"05_LOGS/STAGE32/TEST_OUTPUT.txt",
}
RESULT_PREFIX="08_DERIVED/STAGE32/"
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(4*1024*1024),b""):h.update(b)
    return h.hexdigest()

def hash_prefix(path,end):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        n=end
        while n:
            b=f.read(min(4*1024*1024,n))
            if not b:raise IOError("short prefix")
            h.update(b);n-=len(b)
    return h.hexdigest()

def build(parent:Path,stage:Path,target:Path):
    if sha(parent)!=EXPECTED_PARENT_SHA:raise ValueError("Input Master SHA mismatch")
    with zipfile.ZipFile(parent) as zin:
        old={x.filename:x for x in zin.infolist()}
        if len(old)!=565 or len(old)!=len(zin.namelist()):raise ValueError("Unexpected old members")
        start=zin.start_dir
        old_member_meta={name:(i.CRC,i.file_size,i.compress_size,i.compress_type,i.header_offset) for name,i in old.items()}
    new_paths={}
    for basename,dest in ROOT_DIRS.items():
        f=stage/basename
        if not f.is_file():raise FileNotFoundError(f)
        new_paths[dest]=f
    for f in sorted((stage/"results").iterdir()):
        if f.is_file():new_paths[RESULT_PREFIX+f.name]=f
    new_paths["00_START_HERE/CURRENT_RELEASE_v0.38_FA.md"]=stage/"REPORT_FA.md"
    if set(new_paths).intersection(old):raise ValueError("Nonadditive collision")
    manifest={
     "project":"RIFT-135","release":"v0.38","parent":"v0.37",
     "parent_sha256":EXPECTED_PARENT_SHA,"parent_members":len(old),
     "all_old_members_preserved":True,"new_members":len(new_paths)+1,
     "new_files":[{"path":n,"size":f.stat().st_size,"sha256":sha(f)} for n,f in sorted(new_paths.items())],
     "no_2025_plus_prices_used":True,"quarantined_alfred_not_for_model":True,
     "directional_alpha":"NO_PROVEN_ALPHA","risk_forecast":"DEV_RESEARCH_POSITIVE_NOT_TRADABLE",
     "trading":"NO_GO"
    }
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():raise FileExistsError(f"Refusing to overwrite {target}")
    shutil.copyfile(parent,target)
    with zipfile.ZipFile(target,"a",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as zout:
        for dest,f in sorted(new_paths.items()):
            zout.write(f,dest,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
        zout.writestr("06_RESEARCH/38_STAGE32_MULTITRACK/ADDITIVE_SHA256_MANIFEST.json",
                     json.dumps(manifest,indent=2,ensure_ascii=False).encode()+b"\n")
    with zipfile.ZipFile(target) as z2:
        children={x.filename:x for x in z2.infolist()}
        if not set(old).issubset(children):raise AssertionError("old member disappeared")
        for n,m in old_member_meta.items():
            i=children[n]
            if (i.CRC,i.file_size,i.compress_size,i.compress_type,i.header_offset)!=m:
                raise AssertionError(f"old content metadata changed: {n}")
        if len(children)!=565+len(new_paths)+1:raise AssertionError("member count differs")
        if len(children)!=len(z2.infolist()):raise AssertionError("duplicate members")
        if hash_prefix(parent,start)!=hash_prefix(target,start):
            raise AssertionError("old compressed ZIP byte stream changed")
        bad=z2.testzip()
        if bad:raise AssertionError(f"CRC failed: {bad}")
    receipt={"project":"RIFT-135","version":"v0.38","input_parent":parent.name,
        "parent_sha256":EXPECTED_PARENT_SHA,"parent_members_preserved":565,
        "old_compressed_stream_prefix_bytes":start,
        "old_compressed_prefix_sha256":hash_prefix(target,start),
        "old_deleted":0,"old_modified":0,"new_files":len(new_paths)+1,
        "total_files":565+len(new_paths)+1,"CRC":"PASS",
        "all_member_original_metadata":"IDENTICAL","source_hash_manifest":manifest,
        "archive_size_bytes":target.stat().st_size,"archive_sha256":sha(target),
        "experiment_status":"DEV_RISK_POSITIVE_NO_NET_ALPHA","market_status":"NO_GO"}
    (target.parent/"RIFT135_v038_MASTER_BUILD_RECEIPT.json").write_text(
        json.dumps(receipt,ensure_ascii=False,indent=2)+"\n")
    return receipt

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--parent",type=Path,required=True)
    parser.add_argument("--stage",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    print(json.dumps(build(a.parent,a.stage,a.output),indent=2))
