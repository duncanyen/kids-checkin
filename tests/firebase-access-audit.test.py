import importlib.util,io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];s=importlib.util.spec_from_file_location('audit',ROOT/'scripts/audit-firebase-access.py');A=importlib.util.module_from_spec(s);s.loader.exec_module(A)
class AuditTests(unittest.TestCase):
 def test_unknown_host_rejected_before_auth(self):
  with self.assertRaisesRegex(A.EvidenceError,'UNEXPECTED_READ_HOST'):A.Reader().get('https://untrusted.example.test/')
 def test_function_metadata_never_retains_secrets(self):
  row={'name':'target','serviceConfig':{'environmentVariables':{'PASSWORD':'secret-must-not-leak','NEXUS_PRIVATE_IDENTITY_ENABLED':'true'}}}
  result=A.function_summary(row);self.assertNotIn('secret-must-not-leak',json.dumps(result));self.assertEqual(result['flags']['NEXUS_PRIVATE_IDENTITY_ENABLED'],'true')
 def test_collector_is_get_only_and_redacts_before_persistence(self):
  calls=[]
  class Reader:
   def get(self,url,*args,**kwargs):
    calls.append(url)
    if 'cloudfunctions' in url:return {'functions':[{'name':'projects/homebasedb/locations/asia-east1/functions/gameOpsAdmin','serviceConfig':{'environmentVariables':{'PASSWORD':'secret-must-not-leak'}}}]}
    if 'firebaserules' in url:return {'releases':[]}
    if 'firebaseappcheck' in url:raise A.EvidenceError('HTTP_403')
    return {}
  with tempfile.TemporaryDirectory() as d,patch.object(A,'Reader',Reader),patch('builtins.print'):
   out=Path(d);A.collect(out);blob=''.join(p.read_text() for p in out.rglob('*.json'));self.assertNotIn('secret-must-not-leak',blob);summary=json.loads((out/'summary.json').read_text());self.assertEqual(summary['sections']['appcheck-services']['status'],'UNKNOWN');self.assertFalse(summary['cloudWrites']);self.assertFalse(summary['playerDataReads'])
  self.assertTrue(all('groups/' not in u and 'users/' not in u for u in calls))
 def test_source_collection_selects_modules_without_unpacking_unrelated_files(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:z.writestr('callables.cjs','enforceAppCheck:false');z.writestr('private.env','secret');z.writestr('node_modules/x/index.cjs','ignore')
  class Reader:
   def get(self,*args):return b.getvalue()
  with tempfile.TemporaryDirectory() as d:
   out=Path(d);r=A.source_evidence(Reader(),{'buildConfig':{'source':{'storageSource':{'bucket':'b','object':'x.zip'}}}},out);self.assertEqual(set(r['modules']),{'callables.cjs'});self.assertEqual(sorted(p.name for p in out.iterdir()),['callables.cjs'])
if __name__=='__main__':unittest.main()
