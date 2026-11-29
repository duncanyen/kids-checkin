import copy
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('b2',ROOT/'scripts/deploy-approved-b2-closed.py')
b2=importlib.util.module_from_spec(spec);spec.loader.exec_module(b2)
RAW=(ROOT/'docs/weapon-refinement/evidence/b2-b3-approval-2026-11-29/b2-manifest.json').read_bytes()
MANIFEST=json.loads(RAW)
def git_download(url):
    path=url.split('/'+b2.CANDIDATE+'/')[1]
    return subprocess.run(['git','show',b2.CANDIDATE+':'+path],cwd=ROOT,capture_output=True,check=True).stdout
def archive(manifest=MANIFEST,corrupt=False):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z,patch.object(b2,'fetch_public',side_effect=git_download):
        for rel in manifest:
            if rel.startswith('functions/') and rel.endswith(('.js','.cjs','.json')):
                data=b2.artifact_bytes(rel)
                if corrupt and rel.endswith('statistics-errors.cjs'):data+=b'changed'
                z.writestr(rel.removeprefix('functions/'),data)
    return buf.getvalue()
def row(name):
    return {'name':'projects/homebasedb/locations/asia-east1/functions/'+name,'state':'ACTIVE',
      'updateTime':'2026-11-29T04:00:00Z','buildConfig':{'runtime':'nodejs22','entryPoint':name,
        'source':{'storageSource':{'bucket':'gcf-v2-sources-test','object':'src.zip','generation':'123'}}},
      'serviceConfig':{'maxInstanceCount':3,'revision':'new','serviceAccountEmail':'476832900272-compute@developer.gserviceaccount.com',
        'environmentVariables':{**b2.PARAMS,'FUNCTION_TARGET':name}},
      'eventTrigger':{'eventType':'google.cloud.firestore.document.v1.written','triggerRegion':'asia-east1',
        'retryPolicy':'RETRY_POLICY_RETRY','trigger':'projects/homebasedb/locations/asia-east1/triggers/one',
        'eventFilters':[{'attribute':'database','value':'(default)'},{'attribute':'document','operator':'match-path-pattern','value':b2.DOCUMENTS[name]}]}}
class FakeCloud:
    def __init__(self,data):self.data=data;self.archiveReads=0
    def functions(self):return {r['name']:r for r in [row(n) for n in b2.DOCUMENTS]}
    def request(self,url,body=None,binary=False):
        if binary:self.archiveReads+=1;return self.data
        return {}

class Tests(unittest.TestCase):
    def test_manifest_is_exact_approved_review(self):
        self.assertEqual(b2.sha(RAW),b2.MANIFEST_SHA)
        self.assertEqual(len(MANIFEST),65)  # functions63 + two outer configuration files
    def test_materialize_pinned_source_and_closed_env(self):
        with tempfile.TemporaryDirectory() as d,patch.object(b2,'fetch_public',side_effect=git_download):
            work=Path(d)/'new';b2.prepare(work,MANIFEST)
            self.assertTrue(all(b2.sha((work/p).read_bytes())==h for p,h in MANIFEST.items()))
            self.assertNotIn('hosting',json.loads((work/'firebase.json').read_text()))
            self.assertIn('NEXUS_REFINEMENT_STATISTICS_ENABLED=false',(work/'functions/.env.homebasedb').read_text())
    def test_source_download_corruption_stops(self):
        with tempfile.TemporaryDirectory() as d,patch.object(b2,'artifact_bytes',return_value=b'wrong'):
            with self.assertRaises(b2.Stop):b2.prepare(Path(d)/'new',MANIFEST)
    def test_no_old_directory_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'keep';p.write_text('keep')
            with self.assertRaises(b2.Stop):b2.prepare(Path(d),MANIFEST)
            self.assertEqual(p.read_text(),'keep')
    def test_only_eight_exact_filters_no_force_or_hosting(self):
        cmd=b2.deployment_command('/node22','/firebase14.js',Path('/new'))
        self.assertEqual(cmd[0],'/node22')
        self.assertEqual(cmd[-1],'--non-interactive')
        selectors=[s for s in cmd if s.startswith('--only=')][0]
        self.assertEqual(selectors.count('functions:nexus-ops:'),8)
        self.assertNotIn('gameOpsAdmin',selectors)
        self.assertNotIn('--force',cmd)
        self.assertNotIn('hosting',selectors)
    def test_target_metadata_accepts_only_closed_expected_identity(self):
        n=next(iter(b2.DOCUMENTS));r=row(n)
        self.assertEqual(b2.validate_target(r,n,'2026-11-29T03:00:00+00:00')['generation'],'123')
        changes=[lambda r:r['serviceConfig']['environmentVariables'].update(NEXUS_REFINEMENT_STATISTICS_ENABLED='true'),
                 lambda r:r['serviceConfig'].update(maxInstanceCount=4),
                 lambda r:r['eventTrigger'].update(triggerRegion='asia-southeast1'),
                 lambda r:r['serviceConfig'].update(serviceAccountEmail='other@developer.gserviceaccount.com')]
        for change in changes:
            altered=copy.deepcopy(r);change(altered)
            with self.assertRaises(b2.Stop):b2.validate_target(altered,n,'2026-11-29T03:00:00+00:00')
    def test_actual_archive_matching_and_corrupt_source_rejected(self):
        self.assertEqual(b2.check_zip(archive(),MANIFEST),62)
        with self.assertRaises(b2.Stop):b2.check_zip(archive(corrupt=True),MANIFEST)
    def test_archive_traversal_is_never_extracted(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:z.writestr('../outside','bad')
        with self.assertRaises(b2.Stop):b2.check_zip(buf.getvalue(),MANIFEST)
    def test_policy_order_and_etag_not_false_drift(self):
        a={'etag':'a','bindings':[{'role':'r','members':['b','a']}]}
        b={'etag':'b','bindings':[{'role':'r','members':['a','b']}]}
        self.assertEqual(b2.policy_hash(a),b2.policy_hash(b))
    def test_cloud_cannot_post_mutation_or_send_token_other_hosts(self):
        cloud=object.__new__(b2.Cloud)
        for url,body in [('https://example.test',None),('https://identitytoolkit.googleapis.com/v1/projects/homebasedb/accounts:update',{}),('https://cloudfunctions.googleapis.com/v2/projects/homebasedb/locations/asia-east1/functions',{})]:
            with self.assertRaises(b2.Stop):cloud.request(url,body)
    def test_existing_attempt_cannot_be_resubmitted(self):
        with tempfile.TemporaryDirectory() as d,patch.object(sys,'argv',['script','--evidence-dir',d,'--execute-approved-b2']),patch.object(b2,'tools',side_effect=AssertionError('must not reach tools')):
            (Path(d)/'attempt.json').write_text('{}')
            with self.assertRaises(b2.Stop):b2.main()
    def test_postcheck_verifies_eight_and_reuses_archive_without_deploy(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);(out/'manifest.json').write_bytes(RAW)
            b2.save(out/'baseline.json',{'protected':{},'projectIamHash':b2.policy_hash({}),'hostingLive':{}})
            b2.save(out/'attempt.json',{'project':b2.PROJECT,'candidate':b2.CANDIDATE,'functions':list(b2.DOCUMENTS),'startedAt':'2026-11-29T03:00:00+00:00'})
            b2.save(out/'cli-result.json',{'exitCode':0})
            cloud=FakeCloud(archive())
            with patch.object(b2,'run_policy',return_value={}),patch('builtins.print'):
                self.assertTrue(b2.postcheck(cloud,out))
            result=json.loads((out/'postcheck.json').read_text())
            self.assertEqual(result['status'],'B2_CLOSED_DEPLOYMENT_VERIFIED')
            self.assertEqual(result['verifiedFunctions'],8)
            self.assertEqual(cloud.archiveReads,1)
            self.assertFalse(result['actualEventDeliveryTested'])
    def test_cli_failure_does_not_hide_successful_resource_checks_or_retry(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);(out/'manifest.json').write_bytes(RAW)
            b2.save(out/'baseline.json',{'protected':{},'projectIamHash':b2.policy_hash({}),'hostingLive':{}})
            b2.save(out/'attempt.json',{'project':b2.PROJECT,'candidate':b2.CANDIDATE,'functions':list(b2.DOCUMENTS),'startedAt':'2026-11-29T03:00:00+00:00'})
            b2.save(out/'cli-result.json',{'exitCode':1})
            with patch.object(b2,'run_policy',return_value={}),patch('builtins.print'):
                self.assertTrue(b2.postcheck(FakeCloud(archive()),out))
            result=json.loads((out/'postcheck.json').read_text())
            self.assertEqual(result['status'],'B2_FUNCTIONS_VERIFIED_CLI_REVIEW_REQUIRED')
            self.assertFalse(result['deploymentResubmitted'])
    def test_global_attempt_slot_prevents_new_directory_resubmission(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'a';a.mkdir();other=root/'b';other.mkdir();slot=root/'global.json'
            attempt={'startedAt':'2026-11-29T03:00:00+00:00'}
            b2.record_attempt(a,attempt,slot)
            with self.assertRaises(b2.Stop):b2.record_attempt(other,attempt,slot)
            self.assertTrue((a/'attempt.json').exists())
            self.assertFalse((other/'attempt.json').exists())
            self.assertEqual(slot.stat().st_mode & 0o777,0o600)
    def test_protected_service_drift_blocks_completion_even_if_eight_new_functions_match(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);(out/'manifest.json').write_bytes(RAW)
            old={'name':'projects/homebasedb/locations/asia-east1/functions/gameOpsAdmin','state':'ACTIVE','updateTime':'old'}
            baseline={'protected':{old['name']:{'metadataHash':b2.digest(old),'runPolicyHash':b2.policy_hash({})}},'projectIamHash':b2.policy_hash({}),'hostingLive':{}}
            b2.save(out/'baseline.json',baseline)
            b2.save(out/'attempt.json',{'project':b2.PROJECT,'candidate':b2.CANDIDATE,'functions':list(b2.DOCUMENTS),'startedAt':'2026-11-29T03:00:00+00:00'})
            b2.save(out/'cli-result.json',{'exitCode':0})
            cloud=FakeCloud(archive());original=cloud.functions
            cloud.functions=lambda:{**original(),old['name']:{**old,'updateTime':'changed'}}
            with patch.object(b2,'run_policy',return_value={}),patch('builtins.print'):
                self.assertFalse(b2.postcheck(cloud,out))
            result=json.loads((out/'postcheck.json').read_text())
            self.assertEqual(result['verifiedFunctions'],8)
            self.assertFalse(result['protectedServicesProjectIamHostingUnchanged'])
            self.assertEqual(result['status'],'POSTCHECK_REQUIRED_NO_RESUBMIT')
    def test_retry_prompt_abort_is_classified_as_zero_targets_not_bad_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);(out/'manifest.json').write_bytes(RAW)
            b2.save(out/'baseline.json',{'protected':{},'projectIamHash':b2.policy_hash({}),'hostingLive':{}})
            b2.save(out/'attempt.json',{'project':b2.PROJECT,'candidate':b2.CANDIDATE,'functions':list(b2.DOCUMENTS),'startedAt':'2026-11-29T03:00:00+00:00'})
            b2.save(out/'cli-result.json',{'exitCode':1})
            (out/'firebase.log').write_text('Error: Pass the --force option to deploy functions with a failure policy')
            cloud=FakeCloud(b'');cloud.functions=lambda:{}
            with patch.object(b2,'run_policy',return_value={}),patch('builtins.print'):
                self.assertFalse(b2.postcheck(cloud,out))
            result=json.loads((out/'postcheck.json').read_text())
            self.assertEqual(result['expectedTargetsPresent'],0)
            self.assertTrue(result['cliFailure']['retryPolicyConfirmationRequired'])
            self.assertTrue(all(c['error']=='TARGET_NOT_IN_COMPLETE_INVENTORY' for c in result['checks']))
            self.assertFalse(result['protectedDiff']['projectIamChanged'])
            self.assertEqual(cloud.archiveReads,0)
    def test_component_diff_distinguishes_functions_iam_and_hosting(self):
        before={'protected':{'old':{'metadataHash':'a','runPolicyHash':'p'}},'projectIamHash':'old','hostingLive':{'id':'same'}}
        after={'protected':{'old':{'metadataHash':'b','runPolicyHash':'p'}},'projectIamHash':'new','hostingLive':{'id':'same'}}
        result=b2.snapshot_diff(before,after)
        self.assertEqual(result['protectedFunctionMetadataChanged'],['old'])
        self.assertEqual(result['protectedRunIamChanged'],[])
        self.assertTrue(result['projectIamChanged'])
        self.assertFalse(result['hostingReleaseChanged'])
    def test_iam_audit_is_bounded_read_and_redacts_principal_members(self):
        rows=[{'timestamp':'2026-11-29T03:00:01Z','protoPayload':{'methodName':'SetIamPolicy','resourceName':'projects/homebasedb','authenticationInfo':{'principalEmail':'private@example.test'},'serviceData':{'policyDelta':{'bindingDeltas':[{'action':'ADD','role':'roles/eventarc.serviceAgent','member':'serviceAccount:private@example.test'}]}}}}]
        with patch.object(b2,'command',return_value=json.dumps(rows)) as query:
            result=b2.iam_audit_notes('2026-11-29T03:00:00+00:00')
        self.assertNotIn('private@example.test',json.dumps(result))
        self.assertIn('--limit=20',query.call_args.args[0])
        self.assertIn('cloudresourcemanager.googleapis.com',query.call_args.args[0][3])
    def test_diagnostic_revision_disables_old_noninteractive_deploy_path(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d,patch.object(b2,'tools',side_effect=AssertionError('no deploy')):
            with self.assertRaisesRegex(b2.Stop,'NONINTERACTIVE_RETRY_POLICY_DEPLOY_PATH_DISABLED'):
                b2.execute(SimpleNamespace(postcheck_only=False),Path(d))

if __name__=='__main__':unittest.main()
