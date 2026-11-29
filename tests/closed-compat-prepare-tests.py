import contextlib, errno, io, importlib.util,sys,unittest
from unittest.mock import patch
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('prep',root/'scripts/prepare-closed-compat-deploy.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Tests(unittest.TestCase):
    def raw(self):return {'name':'projects/homebasedb/locations/asia-east1/functions/gameOpsAdmin','state':'ACTIVE','buildConfig':{'entryPoint':'gameOpsAdmin','environmentVariables':{'GOOGLE_NODE_RUN_SCRIPTS':''}},'serviceConfig':{'revision':'old-revision','service':'projects/homebasedb/locations/asia-east1/services/gameopsadmin','environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','FUNCTION_TARGET':'gameOpsAdmin','FUNCTION_SIGNATURE_TYPE':'http'}}}
    def check(self,raw):return M.validate_platform(raw,'gameOpsAdmin','asia-east1',{'serviceRevision':'old-revision'})
    def test_platform_defaults_and_existing_params_accepted(self):
        row,service=self.check(self.raw());self.assertTrue(row['newRefinementGateClosed']);self.assertEqual(service,'gameopsadmin')
    def test_wrong_function_target_or_entrypoint_rejected(self):
        for kind in ['runtime','build']:
            r=self.raw()
            if kind=='runtime':r['serviceConfig']['environmentVariables']['FUNCTION_TARGET']='other'
            else:r['buildConfig']['entryPoint']='other'
            with self.assertRaises(ValueError):self.check(r)
    def test_non_http_or_nonempty_build_script_stops(self):
        r=self.raw();r['serviceConfig']['environmentVariables']['FUNCTION_SIGNATURE_TYPE']='cloudevent'
        with self.assertRaises(ValueError):self.check(r)
        r=self.raw();r['buildConfig']['environmentVariables']['GOOGLE_NODE_RUN_SCRIPTS']='build'
        with self.assertRaises(ValueError):self.check(r)
    def test_old_revision_drift_stops(self):
        r=self.raw();r['serviceConfig']['revision']='new-revision'
        with self.assertRaises(ValueError):self.check(r)
    def test_custom_env_and_secret_mounts_not_silently_dropped(self):
        for kind in ['env','secret']:
            r=self.raw()
            if kind=='env':r['serviceConfig']['environmentVariables']['CUSTOM_SETTING']='private'
            else:r['serviceConfig']['secretVolumes']=[{'secret':'private'}]
            with self.assertRaises(ValueError):self.check(r)
    def test_enabled_new_gate_or_disabled_existing_backend_stops(self):
        for k,v in [('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','true'),('NEXUS_FARM_BACKEND_ENABLED','false')]:
            r=self.raw();r['serviceConfig']['environmentVariables'][k]=v
            with self.assertRaises(ValueError):self.check(r)
    def test_private_or_conditional_invoker_not_broadened(self):
        self.assertFalse(M.public_invoker({'bindings':[{'role':'roles/run.invoker','members':['user:private']}] }))
        self.assertFalse(M.public_invoker({'bindings':[{'role':'roles/run.invoker','members':['allUsers'],'condition':{'expression':'false'}}]}))
        self.assertTrue(M.public_invoker({'bindings':[{'role':'roles/run.invoker','members':['allUsers']}]}))
    def test_exact_four_functions_and_two_regions(self):
        self.assertEqual(len(M.FUNCTIONS)*len(M.REGIONS),8);self.assertNotIn('gameOpsRefinementReceipt',M.SELECTORS);self.assertNotIn('hosting',M.SELECTORS)
    def test_existing_cli_bin_paths_are_searched(self):
        paths=list(M.tool_search_paths(Path('/test-home'),'/usr/bin'))
        self.assertTrue(any('/test-home/gugu-full-review.2FKOds/tools/node_modules/.bin' in x for x in paths))
        self.assertTrue(any('/test-home/.nexus-test-tools/node_modules/.bin' in x for x in paths))
    def test_existing_toolchain_does_not_reinstall(self):
        with patch.dict(M.os.environ,{'PATH':'/usr/bin'},clear=True),patch.object(M,'pinned_tools',return_value=True),patch.object(M,'execute') as run,contextlib.redirect_stdout(io.StringIO()):
            M.tools(Path('/not-written'));run.assert_not_called()
    def test_insufficient_space_stops_before_npm_install(self):
        with patch.dict(M.os.environ,{'PATH':'/usr/bin'},clear=True),patch.object(M,'pinned_tools',return_value=False),patch.object(M,'require_space',side_effect=ValueError('space')),patch.object(M,'execute') as run:
            with self.assertRaises(ValueError):M.tools(Path('/not-written'))
            run.assert_not_called()
    def test_disk_full_still_prints_incomplete_summary(self):
        r={'status':'READY_FOR_CLOSED_DEPLOY_REVIEW'};buffer=io.StringIO()
        with patch.object(M,'save',side_effect=OSError(errno.ENOSPC,'full')),contextlib.redirect_stdout(buffer):M.print_report(Path('/not-written'),r)
        self.assertEqual(r['status'],'INCOMPLETE');self.assertFalse(r['summaryFileSaved']);self.assertIn('INCOMPLETE',buffer.getvalue())
    def test_wrong_project_state_service_rejected(self):
        for key in ['project','state','service']:
            r=self.raw()
            if key=='project':r['name']=r['name'].replace('homebasedb','other')
            elif key=='state':r['state']='FAILED'
            else:r['serviceConfig']['service']='projects/other/locations/asia-east1/services/gameopsadmin'
            with self.assertRaises(ValueError):self.check(r)
if __name__=='__main__':unittest.main()
