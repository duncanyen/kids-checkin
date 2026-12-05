"""Offline checks for the source-only reporting rollout; no production calls."""
import copy
import importlib.util
import io
import subprocess
import unittest
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
M=module('raven_release',ROOT/'scripts/release-raven-report.py')
W=module('helper',ROOT/'scripts/release-weekly-rankings-20261130.py')
class Tests(unittest.TestCase):
 def test_only_report_module_changes_and_repeat_is_rejected(self):
  old=subprocess.check_output(['git','show',M.COMMIT+'^:game-admin/functions/reporting.cjs'],cwd=ROOT)
  new=(ROOT/'game-admin/functions/reporting.cjs').read_bytes();stream=io.BytesIO()
  with zipfile.ZipFile(stream,'w') as z:
   z.writestr('reporting.cjs',old);z.writestr('domain.cjs',b'preserve live domain');z.writestr('package.json',b'{"name":"existing"}')
  result,manifest=M.patch_archive(stream.getvalue(),new,W)
  with zipfile.ZipFile(io.BytesIO(result)) as z:
   self.assertEqual(z.read('domain.cjs'),b'preserve live domain');self.assertEqual(z.read('reporting.cjs'),new)
  self.assertEqual(manifest['reporting.cjs'],M.NEW_SHA)
  with self.assertRaisesRegex(M.Stop,'LIVE_REPORT_MODULE_CHANGED'):M.patch_archive(result,new,W)
 def row(self,name='gameOpsAdmin'):
  return {'name':'projects/homebasedb/locations/asia-southeast1/functions/'+name,'state':'ACTIVE','environment':'GEN_2','buildConfig':{'runtime':'nodejs22','entryPoint':name},'serviceConfig':{'environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false'}}}
 def test_admin_existing_master_gate_is_preserved(self):
  row=self.row();before=copy.deepcopy(row);M.target(row,'asia-southeast1','gameOpsAdmin',W);self.assertEqual(row,before)
 def test_capture_requires_exact_existing_document_filter(self):
  row=self.row('gameOpsFarmReportCapture');row['eventTrigger']={'eventType':'google.cloud.firestore.document.v1.written','eventFilters':[{'attribute':'document','value':'groups/{groupId}/users/{accountId}','operator':'match-path-pattern'},{'attribute':'database','value':'(default)'}],'retryPolicy':'RETRY_POLICY_RETRY'}
  M.target(row,'asia-southeast1','gameOpsFarmReportCapture',W)
  original=M.stable(row,W);row['eventTrigger']['retryPolicy']='RETRY_POLICY_DO_NOT_RETRY';self.assertNotEqual(M.stable(row,W),original)
  row['eventTrigger']['eventFilters'][0]['value']='users/{id}'
  with self.assertRaisesRegex(M.Stop,'TRIGGER_NOT_VERIFIED'):M.target(row,'asia-southeast1','gameOpsFarmReportCapture',W)
 def test_scope_has_only_three_functions_and_no_farm_transaction(self):
  self.assertEqual(len(M.TARGETS),3);self.assertNotIn('gameOpsFarmTransaction',[n for _,n in M.TARGETS])
  self.assertEqual(M.sha((ROOT/'scripts/release-weekly-rankings-20261130.py').read_bytes()),M.HELPER_SHA)
 def test_unknown_or_modified_source_is_refused(self):
  data=io.BytesIO()
  with zipfile.ZipFile(data,'w') as z:z.writestr('reporting.cjs',b'unknown live source')
  with self.assertRaisesRegex(M.Stop,'LIVE_REPORT_MODULE_CHANGED'):M.patch_archive(data.getvalue(),(ROOT/'game-admin/functions/reporting.cjs').read_bytes(),W)
if __name__=='__main__':unittest.main()
