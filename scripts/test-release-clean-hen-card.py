import hashlib,io,json,runpy,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];R=runpy.run_path(str(ROOT/'scripts/release-clean-hen-card.py'))
class Archive:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data))as z:return{n:hashlib.sha256(z.read(n)).hexdigest()for n in z.namelist()}
def bundle(drift=False):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w')as z:
  for name,chunks in R['SPEC']['patches'].items():z.writestr(name,''.join(c['before']for c in chunks)+('\n//drift' if drift and name=='cards.cjs' else ''))
  z.writestr('index.cjs','unchanged handler');z.writestr('game/combat-rules.js','unchanged combat values')
 return b.getvalue()
class Tests(unittest.TestCase):
 def test_scope_and_pinned_files(self):
  self.assertEqual(len(R['TARGETS']),8);self.assertEqual(len(R['PLAYER_FILES']),13)
  self.assertEqual(set(R['SPEC']['patches']),{'cards.cjs','game/card-catalog.js','game/poultry.js','farm-transactions.cjs'})
  for name,digest in R['PLAYER_FILES'].items():self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest)
 def test_archive_preserves_unrelated_combat_and_handler(self):
  for name in ['gameOpsFarmTransaction','gameOpsAdmin','gameOpsRedeem','gameOpsDailyChallenges']:
   result,_=R['patch_archive'](bundle(),R['SPEC']['patches'],Archive,name)
   with zipfile.ZipFile(io.BytesIO(result))as z:
    self.assertEqual(z.read('index.cjs'),b'unchanged handler');self.assertEqual(z.read('game/combat-rules.js'),b'unchanged combat values')
    for file,chunks in R['SPEC']['patches'].items():self.assertIn(chunks[0]['after'].encode(),z.read(file))
 def test_missing_old_context_stops(self):
  with zipfile.ZipFile(io.BytesIO(bundle()))as z:files={n:z.read(n)for n in z.namelist()}
  files['cards.cjs']=b'unexpected newer live card service'
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w')as z:
   for n,v in files.items():z.writestr(n,v)
  with self.assertRaisesRegex(R['Stop'],'UNREVIEWED_SOURCE_CONTEXT'):R['patch_archive'](b.getvalue(),R['SPEC']['patches'],Archive,'gameOpsAdmin')
 def test_hosting_patch_is_bounded_and_handles_current_reports(self):
  h={'__name__':'hosting_test','__file__':'hosting_test.py'};exec(R['HOSTING_SOURCE'],h)
  patch=json.loads((ROOT/'scripts/clean-card-admin-patch.json').read_text())['management.js']
  before=('// unrelated latest report\n'+patch['before']+'// keep newest reporting columns\n').encode();after=h['apply_patch']('management.js',before)
  self.assertEqual(after,('// unrelated latest report\n'+patch['after']+'// keep newest reporting columns\n').encode())
  self.assertIn(b'20261208-clean-card',h['apply_patch']('app.js',b"import {createManagementUI} from './management.js?v=old';\n// keep report sort"))
  self.assertIn(b'20261208-clean-card',h['apply_patch']('index.html',b'<script src="app.js?v=old"></script>'))
  with self.assertRaisesRegex(h['Stop'],'LIVE_CARD_EDITOR_CONTEXT_CHANGED'):h['apply_patch']('management.js',b'changed editor')
  self.assertNotIn('.nexus-card-admin-a8d89c5-attempt.json',R['HOSTING_SOURCE'])
 def test_drop_config_is_read_only_and_closed_pool_is_not_silently_activated(self):
  status=R['card_status'].__code__.co_names
  self.assertNotIn('write',status)
  source=(ROOT/'scripts/release-clean-hen-card.py').read_text();self.assertIn('CARD_CONFIG_CHANGED_DURING_DEPLOYMENT',source)
  self.assertIn('APPROVE_CLEAN_CARD_EIGHT_FUNCTIONS_ADMIN_THEN_PLAYER_FILES',source)
if __name__=='__main__':unittest.main()
