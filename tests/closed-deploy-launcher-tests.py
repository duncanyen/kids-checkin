import contextlib, importlib.util, io, json, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('launch',root/'scripts/deploy-reviewed-closed-compat.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Tests(unittest.TestCase):
    def fixture(self,folder):
        folder=Path(folder);(folder/'checkout').mkdir()
        checks=[{'function':f,'region':r,'revision':'old-'+f+'-'+r} for f in M.FUNCTIONS for r in M.REGIONS]
        summary={'status':'READY_FOR_CLOSED_DEPLOY_REVIEW','project':'homebasedb','candidateCommit':M.COMMIT,'liveChecksCompleted':8,'deploymentExecuted':False,'sixNewDefaultsClosed':True,'existingBackendParamsRetained':True,'candidatePreparedLocally':True,'scope':{'functions':list(M.FUNCTIONS),'regions':list(M.REGIONS)},'checks':checks}
        cmd={'cwd':str(folder/'checkout'),'firebaseBinary':'/bin/true','nodeBinary':'/bin/true','arguments':['/bin/true','deploy','--project','homebasedb','--config','game-admin/firebase.json','--only',M.SELECTORS,'--non-interactive'],'pathForApprovedDeployment':'/bin'}
        M.save_new(folder/'summary.json',summary);M.save_new(folder/'deploy-command-after-approval.json',cmd)
        for c in checks:M.save_new(folder/(c['region']+'-'+c['function']+'-invoker-policy.json'),{'bindings':[{'role':'roles/run.invoker','members':['allUsers']}]})
        return folder,summary,cmd
    def raw(self,f='gameOpsAdmin',r='asia-east1'):return {'name':'projects/homebasedb/locations/'+r+'/functions/'+f,'state':'ACTIVE','buildConfig':{'runtime':'nodejs22','entryPoint':f,'environmentVariables':{'GOOGLE_NODE_RUN_SCRIPTS':''}},'serviceConfig':{'revision':'old-'+f+'-'+r,'service':'projects/homebasedb/locations/'+r+'/services/'+f.lower(),'environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','FUNCTION_TARGET':f}}}
    def fake_run(self,args,*a,**kw):
        if args[-1]=='process.versions.node.split(".")[0]':return '22'
        if args[-1]=='--version':return '14.18.0'
        if args[:3]==['gcloud','services','list']:return json.dumps([{'config':{'name':x}} for x in M.REQUIRED_APIS])
        if args[:3]==['gcloud','functions','describe']:
            region=next(x.split('=',1)[1] for x in args if x.startswith('--region='));return json.dumps(self.raw(args[3],region))
        if args[:4]==['gcloud','run','services','get-iam-policy']:return json.dumps({'bindings':[{'role':'roles/run.invoker','members':['allUsers']}]})
        return '{}'
    def test_valid_context_accepts_new_human_approval_without_forging_old_summary(self):
        with tempfile.TemporaryDirectory() as t:
            p,s,c=self.fixture(t);s['deploymentAuthorized']=False;(p/'summary.json').write_text(json.dumps(s));self.assertEqual(M.load_context(p)[1],c)
    def test_wildcard_or_extra_scope_command_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p,s,c=self.fixture(t);c['arguments'][c['arguments'].index(M.SELECTORS)]='functions:nexus-ops';(p/'deploy-command-after-approval.json').write_text(json.dumps(c))
            with self.assertRaises(ValueError):M.load_context(p)
    def test_wrong_commit_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p,s,c=self.fixture(t);s['candidateCommit']='other';(p/'summary.json').write_text(json.dumps(s))
            with self.assertRaises(ValueError):M.load_context(p)
    def test_open_or_unverified_defaults_are_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p,s,c=self.fixture(t);s['sixNewDefaultsClosed']=False;(p/'summary.json').write_text(json.dumps(s))
            with self.assertRaises(ValueError):M.load_context(p)
    def test_policy_member_order_ignored_but_new_grants_not_ignored(self):
        a={'etag':'old','bindings':[{'role':'r','members':['a','b']}]};b={'etag':'new','bindings':[{'role':'r','members':['b','a']}]}
        self.assertEqual(M.policy_signature(a),M.policy_signature(b));b['bindings'][0]['members'].append('c');self.assertNotEqual(M.policy_signature(a),M.policy_signature(b))
    def test_revision_drift_stops(self):
        r=self.raw();r['serviceConfig']['revision']='different'
        with self.assertRaises(ValueError):M.check_live(r,{'function':'gameOpsAdmin','region':'asia-east1','revision':'old-gameOpsAdmin-asia-east1'})
    def test_live_project_or_gate_change_stops(self):
        for kind in ['project','gate']:
            r=self.raw()
            if kind=='project':r['name']=r['name'].replace('homebasedb','other')
            else:r['serviceConfig']['environmentVariables']['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED']='true'
            with self.assertRaises(ValueError):M.check_live(r,{'function':'gameOpsAdmin','region':'asia-east1','revision':'old-gameOpsAdmin-asia-east1'})
    def test_attempt_journal_is_exclusive(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'attempt.json';M.save_new(p,{'first':True})
            with self.assertRaises(FileExistsError):M.save_new(p,{'second':True})
            self.assertEqual(M.read(p),{'first':True})
    def test_default_mode_never_invokes_deploy(self):
        with tempfile.TemporaryDirectory() as t:
            p,s,c=self.fixture(t)
            with patch.dict(M.os.environ,{},clear=True),patch.object(M,'run',side_effect=self.fake_run),patch.object(M.shutil,'disk_usage',return_value=SimpleNamespace(free=1024**3)),patch.object(M.subprocess,'run') as deploy,patch.object(sys,'argv',['x','--prepared-dir',str(p)]),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(M.main(),0);deploy.assert_not_called();self.assertFalse((p/'deployment-attempt.json').exists())
    def test_apply_launches_exactly_once_and_requires_postcheck(self):
        with tempfile.TemporaryDirectory() as t:
            p,s,c=self.fixture(t)
            with patch.dict(M.os.environ,{},clear=True),patch.object(M,'run',side_effect=self.fake_run),patch.object(M.shutil,'disk_usage',return_value=SimpleNamespace(free=1024**3)),patch.object(M.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as deploy,patch.object(sys,'argv',['x','--prepared-dir',str(p),'--apply']),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(M.main(),0);deploy.assert_called_once();self.assertEqual(deploy.call_args.args[0],c['arguments'])
                self.assertFalse(M.read(p/'deployment-result.json')['allFunctionsVerified'])
                with self.assertRaises(ValueError):M.main()
                self.assertEqual(deploy.call_count,1)
    def test_failed_cli_does_not_auto_retry(self):
        with tempfile.TemporaryDirectory() as t:
            p,s,c=self.fixture(t)
            with patch.dict(M.os.environ,{},clear=True),patch.object(M,'run',side_effect=self.fake_run),patch.object(M.shutil,'disk_usage',return_value=SimpleNamespace(free=1024**3)),patch.object(M.subprocess,'run',return_value=SimpleNamespace(returncode=1)) as deploy,patch.object(sys,'argv',['x','--prepared-dir',str(p),'--apply']),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(M.main(),2);self.assertEqual(M.read(p/'deployment-result.json')['status'],'CLI_FAILED_OR_PARTIAL_POSTCHECK_REQUIRED');deploy.assert_called_once()
if __name__=='__main__':unittest.main()
