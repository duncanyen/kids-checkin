import hashlib,importlib.util,json,sys,tempfile,unittest,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('post',root/'scripts/check-closed-deploy-result.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Tests(unittest.TestCase):
    def raw(self):return {'name':'projects/homebasedb/locations/asia-east1/functions/gameOpsAdmin','state':'ACTIVE','updateTime':'2026-11-29T03:00:00Z','buildConfig':{'runtime':'nodejs22','entryPoint':'gameOpsAdmin','source':{'storageSource':{'bucket':'gcf-source-test','object':'function-source.zip','generation':'123'}}},'serviceConfig':{'revision':'new','service':'projects/homebasedb/locations/asia-east1/services/gameopsadmin','environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'false','FUNCTION_TARGET':'gameOpsAdmin'}}}
    def check(self,raw):return M.check_metadata(raw,{'function':'gameOpsAdmin','region':'asia-east1','revision':'old'},'2026-11-29T10:30:00+08:00')
    def zip_fixture(self,path,open_flag=False,prefix=''):
        flags='\n'.join('const '+k+'='+('true' if open_flag and k==M.FLAGS[0] else 'false')+';' for k in M.FLAGS).encode();files={'weapon-instance-config.cjs':flags,'service.cjs':b'const sample=1;'}
        with zipfile.ZipFile(path,'w') as z:
            for k,v in files.items():z.writestr(prefix+k,v)
        return {k:M.sha(v) for k,v in files.items()}
    def test_active_new_revision_and_closed_live_parameters(self):
        row,service,uri=self.check(self.raw());self.assertEqual(row['newRevision'],'new');self.assertEqual(row['parameters']['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED'],'false');self.assertTrue(uri.endswith('#123'))
    def test_old_revision_or_time_rejected(self):
        for kind in ['revision','time']:
            r=self.raw()
            if kind=='revision':r['serviceConfig']['revision']='old'
            else:r['updateTime']='2026-11-29T02:00:00Z'
            with self.assertRaises(ValueError):self.check(r)
    def test_open_live_gate_or_wrong_project_rejected(self):
        for kind in ['gate','project']:
            r=self.raw()
            if kind=='gate':r['serviceConfig']['environmentVariables']['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED']='true'
            else:r['name']=r['name'].replace('homebasedb','other')
            with self.assertRaises(ValueError):self.check(r)
    def test_correct_packaged_source_matches(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'s.zip';e=self.zip_fixture(p);r=M.check_zip(p,e);self.assertTrue(r['candidateSourceMatched']);self.assertTrue(r['sixPackagedDefaultsClosed'])
    def test_wrapped_source_root_supported(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'s.zip';e=self.zip_fixture(p,prefix='functions/');self.assertTrue(M.check_zip(p,e)['candidateSourceMatched'])
    def test_hash_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'s.zip';e=self.zip_fixture(p);e['service.cjs']=M.sha(b'different')
            with self.assertRaises(ValueError):M.check_zip(p,e)
    def test_open_packaged_default_not_hidden_by_live_gate(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'s.zip';e=self.zip_fixture(p,True)
            with self.assertRaises(ValueError):M.check_zip(p,e)
    def test_unsafe_zip_path_rejected_without_extracting(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'s.zip';e=self.zip_fixture(p)
            with zipfile.ZipFile(p,'a') as z:z.writestr('../unsafe',b'x')
            with self.assertRaises(ValueError):M.check_zip(p,e)
    def test_pinned_manifest_has_sixty_application_entries(self):
        m=json.loads((root/'docs/weapon-refinement/closed-release-manifest.json').read_text());e=M.expected_sources(m);self.assertEqual(len(e),60);self.assertNotIn('.gitignore',e);self.assertIn('game/verified-combat.js',e);self.assertIn('identity-domain.cjs',e)
    def test_invoker_changes_not_ignored(self):
        a={'bindings':[{'role':'roles/run.invoker','members':['allUsers']}]};b={'bindings':[{'role':'roles/run.invoker','members':['private']}]};self.assertNotEqual(M.policy_signature(a),M.policy_signature(b))
if __name__=='__main__':unittest.main()
