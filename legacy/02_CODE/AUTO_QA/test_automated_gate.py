"""Mutation checks: the automated checksum gate must detect corrupted input."""
import hashlib
import io
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from automated_research_gate import sha_stream

def test_sha_count_one_record():
    raw=b'symbol,time,open\nNVDA,2024-05-01,1.2\n'
    digest,n=sha_stream(io.BytesIO(raw))
    assert digest==hashlib.sha256(raw).hexdigest() and n==1

def test_sha_rejects_mutation():
    a=b'symbol,time\nAAPL,2022-01-01\n'
    b=b'symbol,time\nAAPL,2022-01-02\n'
    assert sha_stream(io.BytesIO(a))[0] != sha_stream(io.BytesIO(b))[0]

def test_sha_count_truncated():
    raw=b'symbol,time\nAAPL,2022-01-01\n'
    truncated=raw[:-1]
    assert sha_stream(io.BytesIO(truncated))[0]!=sha_stream(io.BytesIO(raw))[0]
