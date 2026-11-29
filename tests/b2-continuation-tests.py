import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('resume',ROOT/'scripts/continue-approved-b2.py')
resume=importlib.util.module_from_spec(spec);spec.loader.exec_module(resume)
core=resume.load_core(ROOT/'scripts/deploy-approved-b2-closed.py')

def old_row():
    return {'name':'projects/homebasedb/locations/asia-east1/functions/gameOpsAnnouncementVersion',
            'state':'ACTIVE','updateTime':'2026-11-22T17:33:02Z','serviceConfig':{'revision':'old-revision'},
            'labels':{'firebase-functions-codebase':'nexus-ops'},
            'eventTrigger':{'eventType':'google.cloud.firestore.document.v1.written',
                'eventFilters':[{'attribute':'database','value':'(default)'},
                                {'attribute':'document','value':'ops_announcements/{id}','operator':'match-path-pattern'}]}}
class FakeCloud:
    def __init__(self,row,second=None):self.row=row;self.second=second;self.reads=0
    def functions(self):
        self.reads+=1
        r=self.second if self.second is not None and self.reads>1 else self.row
        return {r['name']:copy.deepcopy(r)}
    def request(self,url,body=None):return {}

class Tests(unittest.TestCase):
    def baseline(self,path,row):
        core.save(path/'baseline.json',{'protected':{row['name']:{'metadataHash':core.digest(row),'runPolicyHash':None}},'projectIamHash':core.policy_hash({}),'hostingLive':{}})
    def test_core_file_must_match_fixed_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'changed.py';p.write_bytes(b'raise AssertionError("must not execute")')
            with self.assertRaises(ValueError):resume.load_core(p)
    def test_raw_hash_recovered_by_filter_order_only(self):
        old=old_row();current=copy.deepcopy(old);current['eventTrigger']['eventFilters'].reverse()
        self.assertNotEqual(core.digest(old),core.digest(current))
        self.assertEqual(core.prove_legacy_filter_order(current,core.digest(old)),'EXACT_RAW_HASH_RECOVERED_BY_FILTER_PERMUTATION')
        self.assertEqual(core.canonical_metadata(old),core.canonical_metadata(current))
    def test_changed_revision_filter_or_other_array_cannot_be_ignored(self):
        old=old_row()
        for mutate in (lambda r:r['serviceConfig'].update(revision='new'),
                       lambda r:r['eventTrigger']['eventFilters'][0].update(value='other-db'),
                       lambda r:r.update(secretBindings=['different'])):
            row=copy.deepcopy(old);mutate(row)
            self.assertIsNone(core.prove_legacy_filter_order(row,core.digest(old)))
    def test_duplicate_or_added_filters_not_dropped(self):
        old=old_row();row=copy.deepcopy(old);row['eventTrigger']['eventFilters'].append(row['eventTrigger']['eventFilters'][0])
        self.assertIsNone(core.prove_legacy_filter_order(row,core.digest(old)))
    def test_permutation_search_is_bounded(self):
        old=old_row();old['eventTrigger']['eventFilters']=[{'attribute':str(n)} for n in range(7)]
        changed=copy.deepcopy(old);changed['eventTrigger']['eventFilters'].reverse()
        self.assertIsNone(core.prove_legacy_filter_order(changed,core.digest(old)))
    def test_bridge_preserves_original_and_proves_order_not_baseline_reset(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);old=old_row();self.baseline(path,old);before=(path/'baseline.json').read_bytes()
            now=copy.deepcopy(old);now['eventTrigger']['eventFilters'].reverse()
            result,proof=resume.bridge(core,FakeCloud(now,old),path)
            self.assertEqual(result['metadataHashMode'],resume.MODE)
            self.assertTrue(proof['twoReadSemanticMetadataStable'])
            self.assertEqual((path/'baseline.json').read_bytes(),before)
    def test_bridge_rejects_real_drift_on_second_read(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);old=old_row();self.baseline(path,old);new=copy.deepcopy(old);new['updateTime']='2026-11-29T05:00:00Z'
            with self.assertRaisesRegex(core.Stop,'REAL_METADATA_DRIFT'):
                resume.bridge(core,FakeCloud(old,new),path)
    def test_bridge_rejects_existing_targets_and_iam_changes(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);old=old_row();self.baseline(path,old)
            target=copy.deepcopy(old);target['name']='projects/homebasedb/locations/asia-east1/functions/'+next(iter(core.DOCUMENTS))
            with self.assertRaisesRegex(core.Stop,'TARGET_PRESENT'):
                resume.bridge(core,FakeCloud(target),path)
            data=json.loads((path/'baseline.json').read_text());data['projectIamHash']='changed';core.save(path/'baseline.json',data)
            with self.assertRaisesRegex(core.Stop,'PROJECT_IAM_OR_HOSTING_CHANGED'):
                resume.bridge(core,FakeCloud(old),path)
    def test_same_codebase_service_required_to_avoid_cli_iam_grant(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);row=old_row();row['labels']['firebase-functions-codebase']='other';self.baseline(path,row)
            with self.assertRaisesRegex(core.Stop,'SAME_CODEBASE_EVENT_SERVICE_NOT_CONFIRMED'):
                resume.bridge(core,FakeCloud(row),path)
    def test_interactive_command_removes_only_noninteractive_never_adds_force(self):
        args=resume.interactive_command(core,'node22','firebase14',Path('/tmp/new'))
        self.assertNotIn('--non-interactive',args)
        self.assertNotIn('--force',args)
        self.assertEqual([a for a in args if a.startswith('--only=')][0].count('functions:nexus-ops:'),8)
    def test_continuation_slot_never_retries_or_changes_original_attempt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);new=root/'retry';new.mkdir();(root/'attempt.json').write_text('original')
            resume.reserve(core,root,new,{'project':core.PROJECT})
            with self.assertRaises(core.Stop):resume.reserve(core,root,new,{})
            self.assertEqual((root/'attempt.json').read_text(),'original')
    def test_non_tty_refuses_before_cloud_access(self):
        with tempfile.TemporaryDirectory() as d,patch.object(resume.sys.stdin,'isatty',return_value=False),patch.object(core,'Cloud',side_effect=AssertionError('no cloud')):
            with self.assertRaisesRegex(core.Stop,'INTERACTIVE_TERMINAL'):
                resume.continue_once(core,Path(d))
    def test_only_exact_known_prompt_abort_can_continue(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            core.save(path/'attempt.json',{'project':core.PROJECT,'candidate':core.CANDIDATE,'functions':list(core.DOCUMENTS)})
            core.save(path/'cli-result.json',{'exitCode':1})
            (path/'manifest.json').write_bytes((ROOT/'docs/weapon-refinement/evidence/b2-b3-approval-2026-11-29/b2-manifest.json').read_bytes())
            (path/'firebase.log').write_text('Error: Pass the --force option to deploy functions with a failure policy')
            self.assertEqual(resume.require_known_abort(core,path)[0]['candidate'],core.CANDIDATE)
            (path/'firebase.log').write_text('functions: creating Node.js 22\nError: Pass the --force option to deploy functions with a failure policy')
            with self.assertRaises(core.Stop):resume.require_known_abort(core,path)
    def test_semantic_postcheck_accepts_order_only_and_still_rejects_real_change(self):
        fixture_spec=importlib.util.spec_from_file_location('fixture_tests',ROOT/'tests/b2-closed-deploy-tests.py')
        fixtures=importlib.util.module_from_spec(fixture_spec);fixture_spec.loader.exec_module(fixtures)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);old=old_row();self.baseline(root,old)
            current=copy.deepcopy(old);current['eventTrigger']['eventFilters'].reverse()
            baseline,_=resume.bridge(core,FakeCloud(current,old),root)
            evidence=root/'retry';evidence.mkdir();core.save(evidence/'baseline.json',baseline)
            (evidence/'manifest.json').write_bytes(fixtures.RAW)
            core.save(evidence/'attempt.json',{'project':core.PROJECT,'candidate':core.CANDIDATE,'functions':list(core.DOCUMENTS),'startedAt':'2026-11-29T03:00:00+00:00'})
            core.save(evidence/'cli-result.json',{'exitCode':0})
            cloud=fixtures.FakeCloud(fixtures.archive());original=cloud.functions
            cloud.functions=lambda:{**original(),current['name']:current}
            policy=lambda r:None if r['name']==old['name'] else {}
            with patch.object(core,'run_policy',side_effect=policy),patch('builtins.print'):
                self.assertTrue(core.postcheck(cloud,evidence))
                current['serviceConfig']['revision']='real-change'
                self.assertFalse(core.postcheck(cloud,evidence))
            result=json.loads((evidence/'postcheck.json').read_text())
            self.assertEqual(result['verifiedFunctions'],8)
            self.assertFalse(result['protectedServicesProjectIamHostingUnchanged'])

if __name__=='__main__':unittest.main()
