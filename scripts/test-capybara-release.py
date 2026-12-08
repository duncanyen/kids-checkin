"""Offline scope and source preservation checks. No cloud access."""
import importlib.util,unittest,io,zipfile,hashlib,copy
from pathlib import Path
p=Path(__file__).with_name('release-capybara.py')
s=importlib.util.spec_from_file_location('capy_release',p);R=importlib.util.module_from_spec(s);s.loader.exec_module(R)
class ZipHelper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
class Checks(unittest.TestCase):
 def test_player_hashes_and_scope(self):
  root=p.parent.parent
  self.assertEqual(len(R.TARGETS),8)
  for f,h in R.PLAYER_FILES.items():
   self.assertTrue(f.startswith(('assets/farm/','js/farm/')))
   self.assertEqual(R.sha((root/f).read_bytes()),h)
  self.assertNotIn('game/cards.cjs',R.SPEC['patches'])
  self.assertNotIn('game/poultry-core.js',R.SPEC['patches'])
 def test_live_source_patch_and_unrelated_preservation(self):
  # Full known backend baseline, not a synthetic concatenation of patch contexts.
  baseline=Path('/workspace/kids-checkin-card-development/game-admin/functions')
  if not baseline.exists():self.skipTest('Local backend baseline unavailable')
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for f in R.SPEC['patches']:z.writestr(f,(baseline/f).read_bytes())
   z.writestr('unrelated.txt',b'preserve unrelated source and assets')
  for _,name in R.TARGETS:
   new,manifest=R.patch_archive(b.getvalue(),R.SPEC['patches'],ZipHelper,name)
   with zipfile.ZipFile(io.BytesIO(new)) as z:
    self.assertEqual(z.read('unrelated.txt'),b'preserve unrelated source and assets')
    self.assertIn(b'kingbow',z.read('game/combat-rules.js'))
    self.assertIn(b'capybara',z.read('game/combat-rules.js'))
   with self.assertRaises(R.Stop):R.patch_archive(new,R.SPEC['patches'],ZipHelper,name)
 def test_overrides(self):
  R.validate_overrides({})
  R.validate_overrides({'ops_game_config/chests':{'monsters':{'capybara':{'dropRate':5}}}})
  with self.assertRaises(R.Stop):R.validate_overrides({'ops_game_config/chests':{'monsters':{'capybara':{'dropRate':0}}}})
  R.validate_overrides({'ops_game_config/combat':{'monsters':{'capybara':{'hp':70000}}}})
  with self.assertRaises(R.Stop):R.validate_overrides({'ops_game_config/combat':{'monsters':{'capybara':{'hp':1}}}})
  with self.assertRaises(R.Stop):R.validate_overrides({'ops_game_config/encounters':{'monsters':{'raven':{'home':{'rate':100}}}}})
  with self.assertRaises(R.Stop):R.validate_overrides({'ops_game_config/encounters':{'monsters':{'capybara':{'enabled':False}}}})
if __name__=='__main__':unittest.main()
