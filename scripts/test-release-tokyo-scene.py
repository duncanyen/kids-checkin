import importlib.util,io,hashlib,json,subprocess,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('tokyo_release',ROOT/'scripts/release-tokyo-scene.py');R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
class Archive:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
def archive(source):
 buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w')as z:z.writestr('game/farm-scenes-core.js',source);z.writestr('index.cjs','keep me');z.writestr('game/combat-rules.js','keep prices and combat')
 return buf.getvalue()
class Tests(unittest.TestCase):
 def test_source_hashes_and_scope(self):
  self.assertEqual(len(R.PLAYER_FILES),13)
  for file,h in R.PLAYER_FILES.items():self.assertEqual(R.sha((ROOT/file).read_bytes()),h)
  self.assertEqual(R.TARGETS,[(r,n)for r in ('asia-east1','asia-southeast1')for n in ('gameOpsFarmTransaction','gameOpsAdmin')])
  self.assertEqual(set(R.FILES),{'game/farm-scenes-core.js'})
 def test_patch_preserves_other_source_and_rejects_drift(self):
  old=subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':js/farm/farm-scenes-core.js'])
  replacements={'game/farm-scenes-core.js':(ROOT/'js/farm/farm-scenes-core.js').read_bytes()}
  result,_=R.patch_archive(archive(old),replacements,Archive)
  with zipfile.ZipFile(io.BytesIO(result)) as z:self.assertEqual(z.read('index.cjs'),b'keep me');self.assertEqual(z.read('game/combat-rules.js'),b'keep prices and combat')
  with self.assertRaisesRegex(R.Stop,'CURRENT_SOURCE_BASE_NOT_REVIEWED'):R.patch_archive(archive(old+b'\n// changed live source'),replacements,Archive)
 def test_no_execute_without_explicit_scope_and_valid_bindings(self):
  text=(ROOT/'scripts/release-tokyo-scene.py').read_text()
  self.assertIn('updateMask=buildConfig.source',text);self.assertIn('APPROVE_TOKYO_FOUR_FUNCTIONS_THEN_PLAYER_FILES',text)
  self.assertNotIn('deploy --only',text);self.assertNotIn('firestore import',text)
if __name__=='__main__':unittest.main()
