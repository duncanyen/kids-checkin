"""Offline release boundaries; no calls to Google Cloud or live player data."""
import copy,hashlib,importlib.util,io,json,subprocess,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value
R=module('merchant_release',ROOT/'scripts/release-egg-merchants.py')
V1='63fbccc434731b956f61931899c0a0eb168b41ba'
def v1(file):return subprocess.check_output(['git','show',V1+':'+file],cwd=ROOT)
class Helper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return{n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if not n.endswith('/')}
def baseline():
 files={name:subprocess.check_output(['git','show',R.PLAYER_BASE+':game-admin/functions/'+name],cwd=ROOT) for name in R.SPEC['patches']}
 files['preserve-runtime.cjs']=b'module.exports={existingCardAndCombatPolicy:true};\n'
 return files
def archive(files):
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w') as z:
  for n,v in files.items():z.writestr(n,v)
 return out.getvalue()
class ReleaseBoundaries(unittest.TestCase):
 def test_taiwan_scope(self):self.assertEqual(R.TARGETS,[('asia-east1','gameOpsFarmTransaction'),('asia-east1','gameOpsAdmin')])
 def test_zip_scope_and_preservation(self):
  old=baseline();new,_=R.patch_archive(archive(old),R.SPEC['patches'],Helper,'gameOpsFarmTransaction')
  with zipfile.ZipFile(io.BytesIO(new)) as z:
   self.assertEqual(z.read('preserve-runtime.cjs'),old['preserve-runtime.cjs'])
   for name in R.SPEC['patches']:self.assertEqual(z.read(name),v1('game-admin/functions/'+name))
   for name,text in R.SPEC['newFiles'].items():self.assertEqual(z.read(name),text.encode())
 def test_unknown_context_stops(self):
  old=baseline();old['farm-transactions.cjs']=old['farm-transactions.cjs'].replace(b'const mailWrites=[];',b'const differentWrites=[];')
  with self.assertRaisesRegex(R.Stop,'UNREVIEWED_SOURCE_CONTEXT'):R.patch_archive(archive(old),R.SPEC['patches'],Helper,'gameOpsAdmin')
 def test_existing_module_stops(self):
  old=baseline();old['merchant-orders.cjs']=b'previous deployment'
  with self.assertRaisesRegex(R.Stop,'MODULE_ALREADY_EXISTS'):R.patch_archive(archive(old),R.SPEC['patches'],Helper,'gameOpsAdmin')
 def test_player_hashes(self):
  for name,digest in R.PLAYER_FILES.items():self.assertEqual(hashlib.sha256(v1(name)).hexdigest(),digest,name)
 def test_hosting_bounded_overlay(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'hosting.py';p.write_text(R.HOSTING_SOURCE.replace('__MERCHANT_CANDIDATE__','a'*40));h=module('merchant_hosting_test',p)
   old=subprocess.check_output(['git','show',R.PLAYER_BASE+':game-admin/site/management.js'],cwd=ROOT)
   self.assertEqual(h.apply_patch('management.js',old),v1('game-admin/site/management.js'))
   app=b"// keep existing authentication\nimport {createManagementUI} from './management.js?v=old';\n// keep cards\n"
   self.assertIn(b'keep existing authentication',h.apply_patch('app.js',app));self.assertIn(b'20261211-egg-merchants-v1',h.apply_patch('app.js',app))
   with self.assertRaisesRegex(h.Stop,'HOSTING_SCOPE_INVALID'):h.apply_patch('unrelated.js',b'keep')
   self.assertNotIn('gcloud firestore',R.HOSTING_SOURCE)
if __name__=='__main__':unittest.main()
