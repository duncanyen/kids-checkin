"""Bounded v2 release tests; no cloud API calls or production writes."""
import hashlib,importlib.util,io,subprocess,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(name,p):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
R=load('merchant_tuning_release',ROOT/'scripts/release-egg-merchants-tuning.py')
V1='63fbccc434731b956f61931899c0a0eb168b41ba'
V2='cf62e8599b229275d15836ab2833f8a5cf991bcf'
def v2(file):return subprocess.check_output(['git','show',V2+':'+file],cwd=ROOT)
def old(file):return subprocess.check_output(['git','show',V1+':'+file],cwd=ROOT)
def baseline():return {'merchant-orders.cjs':old('game-admin/functions/merchant-orders.cjs'),'game/merchant-core.js':old('js/farm/merchant-core.js'),'preserve-other-policy.cjs':b'module.exports={preserveExistingEconomy:true};'}
def zipped(files):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for name,data in files.items():z.writestr(name,data)
 return b.getvalue()
class Helper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
class TuningRelease(unittest.TestCase):
 def test_targets_and_parent(self):
  self.assertEqual(R.PLAYER_BASE,'539a04eaf4b995347d76c00555b033fc268abe05');self.assertEqual(R.TARGETS,[('asia-east1','gameOpsFarmTransaction'),('asia-east1','gameOpsAdmin')]);self.assertEqual(R.SPEC['newFiles'],{})
 def test_source_scope_and_output(self):
  before=baseline();after,manifest=R.patch_archive(zipped(before),R.SPEC['patches'],Helper,'gameOpsFarmTransaction')
  self.assertEqual(set(before),set(manifest))
  with zipfile.ZipFile(io.BytesIO(after)) as z:
   self.assertEqual(z.read('merchant-orders.cjs'),v2('game-admin/functions/merchant-orders.cjs'));self.assertEqual(z.read('game/merchant-core.js'),v2('js/farm/merchant-core.js'));self.assertEqual(z.read('preserve-other-policy.cjs'),before['preserve-other-policy.cjs'])
 def test_unknown_source_stops(self):
  files=baseline();files['merchant-orders.cjs']=files['merchant-orders.cjs'].replace(b'quantity:3',b'quantity:7')
  with self.assertRaisesRegex(R.Stop,'UNREVIEWED_SOURCE_CONTEXT'):R.patch_archive(zipped(files),R.SPEC['patches'],Helper,'gameOpsAdmin')
 def test_already_patched_stops(self):
  after,_=R.patch_archive(zipped(baseline()),R.SPEC['patches'],Helper,'gameOpsAdmin')
  with self.assertRaisesRegex(R.Stop,'UNREVIEWED_SOURCE_CONTEXT'):R.patch_archive(after,R.SPEC['patches'],Helper,'gameOpsAdmin')
 def test_four_pinned_player_files(self):
  self.assertEqual(set(R.PLAYER_FILES),{'js/farm/merchant-core.js','js/farm/merchant-ui.js','js/farm/merchant-npc.js','js/farm/client-release.js'})
  for name,digest in R.PLAYER_FILES.items():self.assertEqual(hashlib.sha256(v2(name)).hexdigest(),digest)
 def test_bounded_hosting_and_new_cache_key(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'hosting.py';p.write_text(R.HOSTING_SOURCE.replace('__MERCHANT_CANDIDATE__','b'*40));h=load('tuning_hosting_test',p)
   self.assertEqual(h.apply_patch('management.js',old('game-admin/site/management.js')),v2('game-admin/site/management.js'))
   self.assertIn(b'egg-merchants-tuning-v2',h.apply_patch('app.js',b"import {createManagementUI} from './management.js?v=old';"))
   self.assertIn(b'egg-merchants-tuning-v2',h.apply_patch('index.html',b'<script type="module" src="app.js?v=old"></script>'))
 def test_v1_attempt_markers_do_not_block_v2(self):
  source=(ROOT/'scripts/release-egg-merchants-tuning.py').read_text()
  self.assertIn('.nexus-egg-merchants-tuning-v2-attempt.json',source);self.assertNotIn('.nexus-egg-merchants-v1-attempt.json',source);self.assertIn('.nexus-egg-merchants-tuning-hosting-v2-attempt.json',R.HOSTING_SOURCE);self.assertNotIn('.nexus-egg-merchants-hosting-v1-attempt.json',R.HOSTING_SOURCE)
if __name__=='__main__':unittest.main()
