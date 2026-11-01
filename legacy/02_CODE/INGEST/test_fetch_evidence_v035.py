import sys,unittest,datetime,os,tempfile,argparse
sys.path.insert(0,os.path.dirname(__file__))
import fetch_evidence as m
from unittest.mock import patch
class Tests(unittest.TestCase):
 def test_utc(self):
  self.assertEqual(m.utc('2024-01-01T00:00:00Z'),datetime.datetime(2024,1,1,tzinfo=datetime.timezone.utc))
 def test_naive_fails(self):
  with self.assertRaises(ValueError):m.utc('2024-01-01T00:00:00')
 def test_alfred_no_key_fails_without_files(self):
  with tempfile.TemporaryDirectory() as d:
   with patch.dict(os.environ,{'FRED_API_KEY':''}):
    with self.assertRaises(m.Blocked):m.ingest_alfred(argparse.Namespace(out=d,start='2018-01-01',end='2026-09-30'))
   self.assertFalse(list(__import__('pathlib').Path(d).iterdir()))
 def test_alpaca_no_key_fails_without_files(self):
  with tempfile.TemporaryDirectory() as d:
   with patch.dict(os.environ,{'APCA_API_KEY_ID':'','APCA_API_SECRET_KEY':''}):
    with self.assertRaises(m.Blocked):m.ingest_quotes(argparse.Namespace(out=d,start='2024-01-01T00:00:00Z',end='2024-01-02T00:00:00Z',symbol='QQQ',feed='sip',max_pages=1))
   self.assertFalse(list(__import__('pathlib').Path(d).iterdir()))
 def test_good_quote_mock(self):
  import json,pathlib
  with tempfile.TemporaryDirectory() as d:
   obj={'quotes':[{'t':'2024-01-03T14:35:00Z','bp':400.01,'ap':400.03}], 'next_page_token':None}
   with patch.dict(os.environ,{'APCA_API_KEY_ID':'dummy','APCA_API_SECRET_KEY':'dummy'}),patch.object(m,'get_json',return_value=(json.dumps(obj).encode(),obj)):
    m.ingest_quotes(argparse.Namespace(out=d,start='2024-01-03T14:30:00Z',end='2024-01-03T15:00:00Z',symbol='QQQ',feed='sip',max_pages=1))
   self.assertEqual(len(list(pathlib.Path(d).glob('raw/*.json'))),2)
 def test_crossed_quote_rejected(self):
  import json
  with tempfile.TemporaryDirectory() as d:
   obj={'quotes':[{'t':'2024-01-03T14:35:00Z','bp':401,'ap':400}], 'next_page_token':None}
   with patch.dict(os.environ,{'APCA_API_KEY_ID':'dummy','APCA_API_SECRET_KEY':'dummy'}),patch.object(m,'get_json',return_value=(json.dumps(obj).encode(),obj)):
    with self.assertRaises(ValueError):m.ingest_quotes(argparse.Namespace(out=d,start='2024-01-03T14:30:00Z',end='2024-01-03T15:00:00Z',symbol='QQQ',feed='sip',max_pages=1))
if __name__=='__main__':unittest.main()
