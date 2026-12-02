"""Offline source-only release guard checks; never access cloud credentials."""
import hashlib,importlib.util,io,subprocess,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,file):
 spec=importlib.util.spec_from_file_location(name,ROOT/file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
R=module('stone_compat_release','scripts/deploy-stone-config-compat.py')
W=module('stone_compat_helper','scripts/release-weekly-rankings-20261130.py')
class ReleaseGuards(unittest.TestCase):
 def archive(self,files):
  out=io.BytesIO()
  with zipfile.ZipFile(out,'w') as z:
   for name,data in files.items():z.writestr(name,data)
  return out.getvalue()
 def setUp(self):
  self.name='refinement-stone-rewards.cjs';source,old,new=R.FILES[self.name]
  self.old=subprocess.check_output(['git','show',R.COMMIT+'^:'+source],cwd=ROOT)
  self.new=subprocess.check_output(['git','show',R.COMMIT+':'+source],cwd=ROOT)
  self.assertEqual(R.sha(self.old),old);self.assertEqual(R.sha(self.new),new)
 def test_only_one_module_changes_and_raven_sources_remain_untouched(self):
  extras={name:subprocess.check_output(['git','show',R.COMMIT+':'+file],cwd=ROOT) for name,file in {'game/raven-core.js':'js/farm/raven-core.js','farm-combat.cjs':'game-admin/functions/farm-combat.cjs'}.items()}
  old=self.archive({self.name:self.old,**extras,'env-marker':b'feature flags stay unchanged'})
  a,manifest=R.patch_archive(old,{self.name:self.new},W)
  with patch('zipfile.time.localtime',return_value=(2027,1,1,0,0,0,4,1,0)):b,_=R.patch_archive(old,{self.name:self.new},W)
  self.assertEqual(a,b)
  self.assertEqual(set(manifest),set(W.archive_map(old)))
  self.assertEqual({name for name in manifest if manifest[name]!=W.archive_map(old)[name]},{self.name})
 def test_unknown_current_source_and_tampered_replacement_reject(self):
  with self.assertRaisesRegex(R.Stop,'CURRENT_SOURCE_BASE_NOT_REVIEWED'):R.patch_archive(self.archive({self.name:b'unknown live source'}),{self.name:self.new},W)
  with self.assertRaisesRegex(R.Stop,'REPLACEMENT_SOURCE_HASH_MISMATCH'):R.patch_archive(self.archive({self.name:self.old}),{self.name:b'tampered'},W)
 def test_four_target_identities_and_existing_runtime_flags_preserved(self):
  self.assertEqual(R.TARGETS,[(r,n) for r in ('asia-east1','asia-southeast1') for n in ('gameOpsAdmin','gameOpsFarmTransaction')])
  row={'serviceConfig':{'environmentVariables':{'NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false'}}}
  for region,name in R.TARGETS:
   with patch.object(W,'closed') as closed:self.assertIs(R.target(row,region,name,W),row)
   closed.assert_called_once();args=closed.call_args.args;self.assertEqual(args[1:],(name,region));self.assertEqual(args[0]['serviceConfig']['environmentVariables']['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED'],'false')
  self.assertEqual(row['serviceConfig']['environmentVariables']['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED'],'true')
  self.assertEqual(R.sha((ROOT/'scripts/release-weekly-rankings-20261130.py').read_bytes()),R.HELPER_SHA)
if __name__=='__main__':unittest.main()
