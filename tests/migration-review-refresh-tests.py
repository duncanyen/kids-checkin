import copy
import datetime as dt
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('refresh',ROOT/'scripts/refresh-migration-review-readonly.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
m=r.load(ROOT/'scripts/review-weapon-migration-readonly.py')
A={'uid':'synthetic-profile','groupId':'synthetic-group','accountId':'synthetic-account'}
STAMP='2026-11-29T14:00:00.123456Z'
PROJECTED={'battleaxe':1,'huntingbow':1,'coins':1234,'equippedWeapon':'battleaxe','equippedBow':'huntingbow'}
def rows():
 fields={k:({'integerValue':str(v)} if isinstance(v,int) else {'stringValue':v}) for k,v in PROJECTED.items()}
 fields['unselectedField']={'bytesValue':'AQID'}
 return [{'found':{'name':m.BASE+m.paths(A)[0],'fields':{'farm':{'mapValue':{'fields':fields}}}},'readTime':STAMP}]
class Tests(unittest.TestCase):
 def test_tool_and_backend_helper_pin(self):
  r.fixed(ROOT/'scripts/review-v2-client-backup-readonly.py',r.BACKUP_REVIEW_SHA)
  spec=importlib.util.spec_from_file_location('commands',ROOT/'scripts/prepare-player-compat-commands.py')
  p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
  self.assertEqual(r.hashlib.sha256(p.BACKEND_CHECK.encode()).hexdigest(),r.BACKEND_HELPER_SHA)
 def test_freshness_bounds_and_timezone(self):
  now=dt.datetime.fromisoformat(STAMP.replace('Z','+00:00'))
  self.assertEqual(r.age(STAMP,now),0)
  with self.assertRaises(ValueError):r.age(STAMP,now+dt.timedelta(seconds=601))
  with self.assertRaises(ValueError):r.age(STAMP,now-dt.timedelta(seconds=61))
  with self.assertRaises(ValueError):r.age('2026-11-29T14:00:00',now)
 def test_same_snapshot_full_raw_value_types_retained_without_overwrite_authority(self):
  raw=rows();b=r.check_full(m,A,STAMP,PROJECTED,raw)
  self.assertEqual(b['document'],raw[0]['found'])
  self.assertIn('bytesValue',b['document']['fields']['farm']['mapValue']['fields']['unselectedField'])
  self.assertFalse(b['independentlyRestoredVerified']);self.assertFalse(b['wholeFarmOverwriteAuthorized'])
 def test_scope_time_fields_and_projection_mismatch_rejected(self):
  cases=[]
  bad=rows();bad[0]['readTime']='different';cases.append(bad)
  bad=rows();bad[0]['found']['name']=m.BASE+'groups/other/users/other';cases.append(bad)
  bad=rows();bad[0]['found']['fields']['password']={'stringValue':'must not retain'};cases.append(bad)
  bad=rows();bad[0]['found']['fields']['farm']['mapValue']['fields']['coins']={'integerValue':'999'};cases.append(bad)
  cases.extend([[],rows()+rows()])
  for bad in cases:
   with self.assertRaises(ValueError):r.check_full(m,A,STAMP,PROJECTED,bad)
 def test_transport_exact_single_farm_read_only_at_fixed_time(self):
  class Response:
   def __enter__(self):return self
   def __exit__(self,*a):pass
   def read(self,limit):return json.dumps(rows()).encode()
  class Opener:
   def open(self,request,timeout):self.request=request;return Response()
  class Cloud:pass
  c=Cloud();c.allowed={m.BASE+m.paths(A)[0]};c.token='fake-not-logged';c.opener=Opener()
  with patch.object(r,'SCOPE',m.scope(A)),patch.object(r,'age',return_value=0):
   r.full_backup(m,c,A,STAMP,PROJECTED)
   self.assertEqual(c.opener.request.full_url,m.ENDPOINT)
   self.assertEqual(json.loads(c.opener.request.data),{'documents':[m.BASE+m.paths(A)[0]],'mask':{'fieldPaths':['farm']},'readTime':STAMP})
   c.allowed.add(m.BASE+'users/foreign')
   with self.assertRaises(ValueError):r.full_backup(m,c,A,STAMP,PROJECTED)
 def test_private_snapshot_integrity_modification_detected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'backup';p.write_bytes(b'original');s=r.hashlib.sha256(p.read_bytes()).hexdigest();r.verify_file(p,s)
   p.write_bytes(b'changed')
   with self.assertRaises(ValueError):r.verify_file(p,s)
 def test_no_apply_migration_or_missing_acceptance_path(self):
  for flag in ['--apply','--migrate']:
   p=subprocess.run(['python3',str(ROOT/'scripts/refresh-migration-review-readonly.py'),flag],capture_output=True,text=True)
   self.assertEqual(p.returncode,2)
if __name__=='__main__':unittest.main()
