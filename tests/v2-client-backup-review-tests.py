import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('review',ROOT/'scripts/review-v2-client-backup-readonly.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def test_pinned_public_hashes_and_selected_artifacts(self):
  def fetch(url):
   self.assertTrue(url.startswith(m.PUBLIC));name=url[len(m.PUBLIC):].split('?')[0]
   return subprocess.check_output(['git','show',m.CANDIDATE+':'+name],cwd=ROOT)
  r=m.public_audit(fetch);self.assertEqual(r['status'],'SELECTED_PUBLIC_ARTIFACTS_MATCH');self.assertEqual(r['mismatchCount'],0)
 def test_public_stale_and_network_fail_do_not_pass(self):
  r=m.public_audit(lambda url:b'stale');self.assertEqual(r['status'],'LIVE_V2_ARTIFACTS_NOT_VERIFIED')
  def fail(url):raise OSError('fixture offline')
  self.assertEqual(m.public_audit(fail)['mismatchCount'],len(m.FILES))
 def test_backups_never_approved_to_overwrite_even_if_matching(self):
  r=m.backup_diff({'battleaxe':1},{'battleaxe':1});self.assertEqual(r['changedFields'],[])
  self.assertFalse(r['restoreIsSafeToOverwriteProduction']);self.assertFalse(r['fullFarmCompared'])
 def test_asset_and_balance_differences_visible(self):
  r=m.backup_diff({'battleaxe':1,'coins':20},{'battleaxe':0,'coins':10})
  self.assertEqual(r['changedFields'],['battleaxe','coins']);self.assertEqual(r['status'],'OLD_BACKUP_DIFFERS_FROM_REVIEWED_ASSETS')
  with self.assertRaises(ValueError):m.backup_diff({},None)
 def test_backup_age_exact(self):self.assertAlmostEqual(m.time_gap('2026-11-29T13:26:32.153856Z'),53132.153856)
 def test_cloud_urls_cannot_read_production_player_data(self):
  with patch.object(m.subprocess,'run') as auth:
   auth.return_value.returncode=0;auth.return_value.stdout='fixture-token'
   r=m.Reader('groups/g/users/a')
   self.assertIn('/projects/'+m.RESTORE+'/',r.urls['restoreFarm']);self.assertIn('mask.fieldPaths=farm.',r.urls['restoreFarm'])
   self.assertEqual(set(r.urls),{'export','import','object','restoreFarm'})
   self.assertNotIn('fixture-token',str(r.urls))
 def test_no_arbitrary_profile_or_group_path(self):
  with self.assertRaises(ValueError):m.scope({'uid':'u','groupId':'g/other','accountId':'a'})
if __name__=='__main__':unittest.main()
