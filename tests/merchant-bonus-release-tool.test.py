"""Merchant bonus release boundary checks; offline only."""
import hashlib,importlib.util,io,subprocess,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(name,p):
 s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
R=load('merchant_bonus_release',ROOT/'scripts/release-merchant-chest-bonus.py')
class Helper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
def zipped(files):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for name,data in files.items():z.writestr(name,data)
 return b.getvalue()
def old(file):return subprocess.check_output(['git','show','cf62e8599b229275d15836ab2833f8a5cf991bcf:'+file],cwd=ROOT)
def synthetic():
 # Pinned replacement contexts plus an unrelated file exercise exact bounded edits.
 return {**{f:'\n// separator\n'.join(p['before'] for p in chunks).encode() for f,chunks in R.SPEC['patches'].items()},'keep.cjs':b'preserve-live-card-stone-and-other-services'}
class BonusRelease(unittest.TestCase):
 def test_targets_and_scope(self):
  self.assertEqual(R.TARGETS,[('asia-east1','gameOpsFarmTransaction'),('asia-east1','gameOpsAdmin')]);self.assertEqual(R.PLAYER_BASE,'39e87e20fe994897dfc925b8116384d76614cd37')
  self.assertEqual(set(R.SPEC['newFiles']),{'merchant-chest-bonus.cjs'});self.assertEqual(R.SPEC['newFiles']['merchant-chest-bonus.cjs'],(ROOT/'game-admin/functions/merchant-chest-bonus.cjs').read_text())
 def test_archive_bounds(self):
  files=synthetic();new,manifest=R.patch_archive(zipped(files),R.SPEC['patches'],Helper,'gameOpsFarmTransaction')
  self.assertEqual(set(manifest),set(files)|{'merchant-chest-bonus.cjs'})
  with zipfile.ZipFile(io.BytesIO(new)) as z:
   self.assertEqual(z.read('keep.cjs'),files['keep.cjs'])
   for name in R.SPEC['patches']:
    expected=files[name].decode()
    for p in R.SPEC['patches'][name]:expected=expected.replace(p['before'],p['after'],1)
    self.assertEqual(z.read(name),expected.encode())
 def test_old_merchant_preserved_except_bonus(self):
  files=synthetic();files['merchant-orders.cjs']=old('game-admin/functions/merchant-orders.cjs');new,_=R.patch_archive(zipped(files),R.SPEC['patches'],Helper,'gameOpsAdmin')
  with zipfile.ZipFile(io.BytesIO(new)) as z:self.assertEqual(z.read('merchant-orders.cjs'),(ROOT/'game-admin/functions/merchant-orders.cjs').read_bytes())
 def test_admin_does_not_replace_unused_gameplay_modules(self):
  files=synthetic();files['chests.cjs']=b'live Admin legacy chest source, intentionally preserved';files['farm-transactions.cjs']=b'live Admin unused transaction source'
  new,_=R.patch_archive(zipped(files),R.SPEC['patches'],Helper,'gameOpsAdmin')
  with zipfile.ZipFile(io.BytesIO(new)) as z:
   for name in ['chests.cjs','farm-transactions.cjs']:self.assertEqual(z.read(name),files[name])
  self.assertEqual(R.SPEC['targetFiles']['gameOpsAdmin'],['management.cjs','merchant-orders.cjs'])
 def test_unknown_source_stops(self):
  files=synthetic();files['chests.cjs']=b'unreviewed source'
  with self.assertRaisesRegex(R.Stop,'UNREVIEWED_SOURCE_CONTEXT'):R.patch_archive(zipped(files),R.SPEC['patches'],Helper,'gameOpsFarmTransaction')
 def test_duplicate_submission_stops(self):
  new,_=R.patch_archive(zipped(synthetic()),R.SPEC['patches'],Helper,'gameOpsAdmin')
  with self.assertRaisesRegex(R.Stop,'ALREADY_EXISTS'):R.patch_archive(new,R.SPEC['patches'],Helper,'gameOpsAdmin')
 def test_admin_exact_overlay(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'h.py';p.write_text(R.HOSTING_SOURCE.replace('__MERCHANT_CANDIDATE__','a'*40));h=load('bonus_hosting_test',p)
   self.assertEqual(h.apply_patch('management.js',old('game-admin/site/management.js')),(ROOT/'game-admin/site/management.js').read_bytes())
   self.assertIn(b'merchant-chest-bonus-v1',h.apply_patch('app.js',b"import { createManagementUI } from './management.js?v=old';"))
   self.assertIn(b'merchant-chest-bonus-v1',h.apply_patch('index.html',b'<script type="module" src="app.js"></script>'))
   with self.assertRaisesRegex(h.Stop,'HOSTING_SCOPE'):h.apply_patch('other.js',b'unchanged')
 def test_no_player_publish_or_config_write(self):
  src=(ROOT/'scripts/release-merchant-chest-bonus.py').read_text()
  self.assertNotIn('def publish_player',src);self.assertNotIn('commit-tree',src);self.assertNotIn("'push',REMOTE",src)
  self.assertIn('.nexus-merchant-bonus-v1-attempt.json',src);self.assertIn('.nexus-merchant-bonus-hosting-v1-attempt.json',R.HOSTING_SOURCE)
  self.assertIn('merchant-chest-bonus.test.cjs',src);self.assertIn("MERCHANT_REPO_ROOT",src)
if __name__=='__main__':unittest.main()
