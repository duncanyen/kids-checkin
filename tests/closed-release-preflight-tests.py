import importlib.util, json, hashlib, tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('closed',root/'scripts/check-closed-release.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Tests(unittest.TestCase):
    def fixture(self,t):
        folder=Path(t);p=folder/'game-admin/functions';p.mkdir(parents=True)
        s='\n'.join('const '+k+'=false;' for k in M.FLAGS);f=p/'weapon-instance-config.cjs';f.write_text(s)
        manifest={'sourceCommit':'candidate','files':{'game-admin/functions/weapon-instance-config.cjs':hashlib.sha256(f.read_bytes()).hexdigest()},'requiredDeploymentParameters':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'false'}}
        return folder,manifest
    def test_closed_source_passes_without_credentials(self):
        with tempfile.TemporaryDirectory() as t,patch.object(M.subprocess,'check_output',return_value='candidate\n'):
            folder,m=self.fixture(t);self.assertFalse(M.verify(folder,m)['deploymentAuthorized'])
    def test_different_commit_is_rejected(self):
        with tempfile.TemporaryDirectory() as t,patch.object(M.subprocess,'check_output',return_value='other\n'):
            folder,m=self.fixture(t)
            with self.assertRaises(ValueError):M.verify(folder,m)
    def test_changed_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as t,patch.object(M.subprocess,'check_output',return_value='candidate\n'):
            folder,m=self.fixture(t);(folder/'game-admin/functions/weapon-instance-config.cjs').write_text('modified')
            with self.assertRaises(ValueError):M.verify(folder,m)
    def test_reviewed_environment_passes(self):
        with tempfile.TemporaryDirectory() as t,patch.object(M.subprocess,'check_output',return_value='candidate\n'):
            folder,m=self.fixture(t);(folder/'game-admin/functions/.env.homebasedb').write_text('\n'.join(k+'='+v for k,v in m['requiredDeploymentParameters'].items()))
            self.assertTrue(M.verify(folder,m,True)['deploymentEnvChecked'])
    def test_enabled_new_gate_or_disabled_old_backend_rejected(self):
        for key,value in [('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','true'),('NEXUS_FARM_BACKEND_ENABLED','false')]:
            with tempfile.TemporaryDirectory() as t,patch.object(M.subprocess,'check_output',return_value='candidate\n'):
                folder,m=self.fixture(t);values={**m['requiredDeploymentParameters'],key:value};(folder/'game-admin/functions/.env.homebasedb').write_text('\n'.join(k+'='+v for k,v in values.items()))
                with self.assertRaises(ValueError):M.verify(folder,m,True)
    def test_other_env_or_duplicate_parameter_rejected(self):
        for extra in ['file','duplicate']:
            with tempfile.TemporaryDirectory() as t,patch.object(M.subprocess,'check_output',return_value='candidate\n'):
                folder,m=self.fixture(t);p=folder/'game-admin/functions';(p/'.env.homebasedb').write_text('\n'.join(k+'='+v for k,v in m['requiredDeploymentParameters'].items())+ ('\nNEXUS_FARM_BACKEND_ENABLED=true' if extra=='duplicate' else ''))
                if extra=='file':(p/'.env').write_text('UNKNOWN=true')
                with self.assertRaises(ValueError):M.verify(folder,m,True)
if __name__=='__main__':unittest.main()
