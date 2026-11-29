import importlib.util,sys,unittest
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('archive',root/'scripts/archive-closed-function-sources.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Tests(unittest.TestCase):
    def raw(self):return {'name':'projects/homebasedb/locations/asia-east1/functions/gameOpsAdmin','state':'ACTIVE','buildConfig':{'runtime':'nodejs22','source':{'storageSource':{'bucket':'gcf-source-test','object':'function-source.zip','generation':'123'}}},'serviceConfig':{'environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true'}}}
    def test_eight_explicit_function_region_pairs(self):
        calls=[M.describe_args(f,r) for f in M.FUNCTIONS for r in M.REGIONS];self.assertEqual(len(calls),8);self.assertTrue(all('describe' in x and '--project=homebasedb' in x for x in calls))
    def test_no_other_function_or_region_allowed(self):
        for f,r in [('gameOpsGuardDog','asia-east1'),('gameOpsAdmin','us-central1')]:
            with self.assertRaises(ValueError):M.describe_args(f,r)
    def test_source_generation_pinned_and_existing_flags_preserved(self):
        safe,uri=M.prepare_metadata(self.raw(),'gameOpsAdmin','asia-east1');self.assertEqual(uri,'gs://gcf-source-test/function-source.zip#123');self.assertEqual(safe['gaps'],[])
    def test_resolved_provenance_and_numeric_project_supported(self):
        raw=self.raw();raw['name']=raw['name'].replace('homebasedb','476832900272')
        raw['buildConfig']['sourceProvenance']={'resolvedStorageSource':{**raw['buildConfig']['source']['storageSource'],'generation':'456'}}
        del raw['buildConfig']['source']['storageSource']['generation']
        safe,uri=M.prepare_metadata(raw,'gameOpsAdmin','asia-east1');self.assertTrue(uri.endswith('#456'))
    def test_missing_generation_stops(self):
        raw=self.raw();del raw['buildConfig']['source']['storageSource']['generation']
        with self.assertRaises(ValueError):M.prepare_metadata(raw,'gameOpsAdmin','asia-east1')
    def test_secret_values_not_saved_and_missing_config_is_flagged(self):
        raw=self.raw();raw['serviceConfig']['environmentVariables']['SECRET']='private-secret';raw['buildConfig']['environmentVariables']={'API_TOKEN':'private-secret'}
        safe,_=M.prepare_metadata(raw,'gameOpsAdmin','asia-east1');self.assertNotIn('private-secret',str(safe));self.assertIn('OTHER_ENVIRONMENT_VALUES_REQUIRE_PRIVATE_REVIEW',safe['gaps'])
    def test_wrong_project_or_inactive_rejected(self):
        for key,value in [('name','projects/other/locations/asia-east1/functions/gameOpsAdmin'),('state','FAILED')]:
            raw=self.raw();raw[key]=value
            with self.assertRaises(ValueError):M.prepare_metadata(raw,'gameOpsAdmin','asia-east1')
    def test_open_gate_is_not_silently_accepted(self):
        raw=self.raw();raw['serviceConfig']['environmentVariables']['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED']='true';safe,_=M.prepare_metadata(raw,'gameOpsAdmin','asia-east1');self.assertIn('REFINEMENT_RELEASE_GATE_NOT_CONFIRMED_CLOSED',safe['gaps'])
if __name__=='__main__':unittest.main()
