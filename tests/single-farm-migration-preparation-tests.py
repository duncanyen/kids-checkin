import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('prep',ROOT/'scripts/prepare-single-farm-migration.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
NODE='/workspace/.kids-checkin-tools/node_modules/node/bin/node'
class Tests(unittest.TestCase):
 def test_python_and_node_exact_reviewed_bindings_agree(self):
  js="process.stdout.write(JSON.stringify(require('./scripts/lib/single-farm-migration-guard.cjs').EXPECTED))"
  expected=json.loads(subprocess.check_output([NODE,'-e',js],cwd=ROOT,text=True))
  self.assertEqual((m.SCOPE,m.PLAN,m.FINGERPRINT,m.SNAPSHOT,m.PUBLICATION),(expected['scopeHash'],expected['planHash'],expected['fingerprint'],expected['snapshotSha256'],expected['publicationCommit']))
 def test_original_review_and_fixed_sdk_loader_packages(self):
  m.load(ROOT/'scripts/review-weapon-migration-readonly.py')
  for name,h in m.EXTRA.items():
   data=subprocess.check_output(['git','show',m.CANDIDATE+':'+name],cwd=ROOT);self.assertEqual(hashlib.sha256(data).hexdigest(),h)
 def test_changed_or_missing_tool_rejected_before_loading_sdk(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'review.py';p.write_text('raise AssertionError("must not load")')
   with self.assertRaises(ValueError):m.load(p)
 def test_existing_sdk_reused_with_recorded_entry_hashes_without_install(self):
  with tempfile.TemporaryDirectory() as d:
   home=Path(d);root=home/'kids-checkin/functions';root.mkdir(parents=True)
   (root/'node_modules').symlink_to(ROOT/'functions/node_modules',target_is_directory=True)
   with patch.object(m.Path,'home',return_value=home):sdk,version,entries=m.sdk_modules(NODE)
   self.assertTrue(version.startswith('13.'));self.assertTrue(entries)
   for name,h in entries.items():self.assertEqual(m.sha(Path(name)),h)
 def test_wrong_refreshed_summary_stops_before_output_or_sdk(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);refresh=root/'refresh';refresh.mkdir();(refresh/'summary.json').write_text('{}');(refresh/'scope-backup-manifest.json').write_text('{}')
   args=argparse.Namespace(original_review=ROOT/'scripts/review-weapon-migration-readonly.py',refresh_dir=refresh,output=root/'out',publication_dir=root/'publication')
   with patch.object(m,'sdk_modules',side_effect=AssertionError('must not load SDK')):
    with self.assertRaises(ValueError):m.prepare(args)
   self.assertFalse(args.output.exists())
 def test_invalid_operation_flags_are_not_preparation_options(self):
  for option in ['--apply','--migrate','--approve']:
   r=subprocess.run(['python3',str(ROOT/'scripts/prepare-single-farm-migration.py'),option],capture_output=True,text=True);self.assertEqual(r.returncode,2)
if __name__=='__main__':unittest.main()
