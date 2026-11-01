#!/usr/bin/env python3
"""Regression tests against v0.35 ALFRED schema mismatch and data integrity gates."""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlparse, parse_qs

SRC = pathlib.Path(__file__).with_name('fetch_evidence_v036.py')
spec=importlib.util.spec_from_file_location('rift135_fetch_evidence_v036',SRC)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
SERIES=['CPIAUCSL','CPIAUCNS','PAYEMS','UNRATE','FEDFUNDS']
KEY='a'*32

def observation(start='2017-12-15',end='2018-01-02',value='17.3'):
    return {'realtime_start':start,'realtime_end':end,'date':'2017-12-01','value':value}

def payload(obs=None,count=None,offset=0):
    obs=[observation()] if obs is None else obs
    return {'realtime_start':'2018-01-01','realtime_end':'2018-01-02',
            'output_type':1,'offset':offset,'count':len(obs) if count is None else count,
            'observations':obs}

class Tests(unittest.TestCase):
    def test_utc(self):
        self.assertEqual(m.utc('2024-01-01T00:00:00Z'),datetime.datetime(2024,1,1,tzinfo=datetime.timezone.utc))
    def test_naive_fails(self):
        with self.assertRaises(ValueError):m.utc('2024-01-01T00:00:00')
    def test_no_key_blocks_without_files(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':''}):
            with self.assertRaises(m.Blocked):m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
            self.assertEqual(list(pathlib.Path(d).iterdir()),[])
    def test_bad_key_blocks(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':'not-a-fred-key'}):
            with self.assertRaises(m.Blocked):m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
    def test_api_uses_output_type_1_and_vintage_overlaps_start(self):
        queries=[]
        def fake_request(url,headers=None,attempts=3):
            qs=parse_qs(urlparse(url).query)
            queries.append(qs)
            response=payload()
            return json.dumps(response).encode(),response
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':KEY}),patch.object(m,'get_json',side_effect=fake_request):
            m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
            self.assertEqual(len(queries),5)
            self.assertTrue(all(q['output_type']==['1'] for q in queries))
            for sid in SERIES:
                csvp=pathlib.Path(d)/f'{sid}_vintage_revisions_QUARANTINED.csv'
                self.assertIn('2017-12-15,2018-01-02',csvp.read_text())
                self.assertIn('UNKNOWN_QUARANTINED',csvp.read_text())
                receipt=json.loads((pathlib.Path(d)/'raw'/f'{sid}_page_000.json.receipt.json').read_text())
                self.assertIn('api_key=<REDACTED_KEY>',receipt['source_url'])
                self.assertNotIn(KEY,receipt['source_url'])
    def test_missing_vintage_fields_rejected(self):
        broken=payload([{'date':'2017-12-01','value':'9.1'}])
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':KEY}),patch.object(m,'get_json',return_value=(json.dumps(broken).encode(),broken)):
            with self.assertRaisesRegex(ValueError,'missing required vintage fields'):
                m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
    def test_wrong_output_type_rejected(self):
        broken=payload();broken['output_type']=3
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':KEY}),patch.object(m,'get_json',return_value=(json.dumps(broken).encode(),broken)):
            with self.assertRaisesRegex(ValueError,'output_type must be 1'):
                m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
    def test_truncated_pagination_rejected(self):
        broken=payload(count=4)
        def get_page(url,headers=None,attempts=3):
            offset=int(parse_qs(urlparse(url).query)['offset'][0])
            p=broken if offset==0 else payload(obs=[],count=4,offset=1)
            return json.dumps(p).encode(),p
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':KEY}),patch.object(m,'get_json',side_effect=get_page):
            with self.assertRaisesRegex(ValueError,'truncated pagination'):
                m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
    def test_duplicate_vintage_observation_rejected(self):
        duplicate=payload([observation(),observation()])
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':KEY}),patch.object(m,'get_json',return_value=(json.dumps(duplicate).encode(),duplicate)):
            with self.assertRaisesRegex(ValueError,'duplicate vintage'):
                m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
    def test_outside_window_rejected(self):
        broken=payload([observation(start='2017-01-01',end='2017-12-31')])
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'FRED_API_KEY':KEY}),patch.object(m,'get_json',return_value=(json.dumps(broken).encode(),broken)):
            with self.assertRaisesRegex(ValueError,'outside requested window'):
                m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2018-01-02'))
    def test_alpaca_no_key(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'APCA_API_KEY_ID':'','APCA_API_SECRET_KEY':''}):
            with self.assertRaises(m.Blocked):m.ingest_quotes(argparse.Namespace(out=d,start='2024-01-01T00:00:00Z',end='2024-01-02T00:00:00Z',symbol='QQQ',feed='sip',max_pages=1))
    def test_mock_good_quote(self):
        p={'quotes':[{'t':'2024-01-03T14:35:00Z','bp':400.01,'ap':400.03}], 'next_page_token':None}
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'APCA_API_KEY_ID':'dummy','APCA_API_SECRET_KEY':'dummy'}),patch.object(m,'get_json',return_value=(json.dumps(p).encode(),p)):
            m.ingest_quotes(argparse.Namespace(out=d,start='2024-01-03T14:30:00Z',end='2024-01-03T15:00:00Z',symbol='QQQ',feed='sip',max_pages=1))
    def test_mock_crossed_quote(self):
        p={'quotes':[{'t':'2024-01-03T14:35:00Z','bp':401,'ap':400}], 'next_page_token':None}
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'APCA_API_KEY_ID':'dummy','APCA_API_SECRET_KEY':'dummy'}),patch.object(m,'get_json',return_value=(json.dumps(p).encode(),p)):
            with self.assertRaises(ValueError):m.ingest_quotes(argparse.Namespace(out=d,start='2024-01-03T14:30:00Z',end='2024-01-03T15:00:00Z',symbol='QQQ',feed='sip',max_pages=1))

if __name__=='__main__':unittest.main()
