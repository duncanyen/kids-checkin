import importlib.util
import re
import posixpath
from pathlib import Path
import tempfile
import unittest
ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('builder',ROOT/'scripts/build-player-compat-review.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def test_fixed_player_patch_scope_and_live_old_hashes(self):
  with tempfile.TemporaryDirectory() as d:
   report=m.build(Path(d)/'review')
   self.assertEqual(report['fileCount'],38);self.assertFalse(report['applied']);self.assertFalse(report['mainChanged'])
   self.assertEqual(report['approvalStatus'],'NOT_GRANTED_PLAYER_FRONTEND')
   for f in report['files']:
    self.assertNotIn('functions/',f['path']);self.assertNotIn('game-admin/',f['path']);self.assertNotIn('rules/',f['path'])
    self.assertEqual(m.sha((Path(d)/'review/candidate-files'/f['path']).read_bytes()),f['candidateSha256'])
   for p,h in m.LIVE_OLD.items():self.assertEqual(m.sha(m.blob(m.BASE,p)),h)
 def test_merged_artifact_local_literal_dependencies_and_critical_files_complete(self):
  with tempfile.TemporaryDirectory() as d:
   report=m.build(Path(d)/'review');changed={f['path'] for f in report['files']}
   def merged(p):return m.blob(m.CANDIDATE if p in changed else m.BASE,p)
   queue=['js/farm/main.js','js/farm/entry.js'];seen=set()
   while queue:
    p=queue.pop()
    if p in seen:continue
    seen.add(p);data=merged(p);self.assertIsNotNone(data,p)
    refs=re.findall(r'''(?:from\s*|import\s*\(\s*|import\s*)['"]([^'"]+)['"]''',data.decode())
    for ref in refs:
     if ref.startswith('.'):
      dep=posixpath.normpath(posixpath.join(posixpath.dirname(p),ref.split('?')[0]));self.assertIsNotNone(merged(dep),p+' -> '+dep);queue.append(dep)
   for p in ['js/farm/weapon-instance-client.js','js/farm/safety-runtime.js','js/farm/weapon-instance-ui.js']:
    self.assertIn(p,seen);self.assertEqual(merged(p),m.blob(m.CANDIDATE,p))
   for p in ['css/farm-chest.css','css/farm-daily.css','assets/farm/refinement/v1/refinement_stone.png']:
    self.assertIn(p,changed)
 def test_does_not_overwrite_prior_review(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(FileExistsError):m.build(Path(d))
if __name__=='__main__':unittest.main()
