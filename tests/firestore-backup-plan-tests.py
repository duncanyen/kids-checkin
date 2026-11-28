import datetime as D, importlib.util, sys, unittest
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('plan',root/'scripts/plan-firestore-backup.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
class Tests(unittest.TestCase):
    def db(self):return {'name':'projects/homebasedb/databases/(default)','locationId':'asia-east1','type':'FIRESTORE_NATIVE','pointInTimeRecoveryEnablement':'POINT_IN_TIME_RECOVERY_ENABLED','earliestVersionTime':'2026-11-28T00:00:00Z'}
    def now(self):return M.timestamp('2026-11-28T22:50:37Z')
    def test_minute_utc_and_taipei(self):
        r=M.make_plan(self.db(),self.now());self.assertEqual(r['snapshotTimeUtc'],'2026-11-28T22:45:00Z');self.assertEqual(r['snapshotTimeTaipei'],'2026-11-29T06:45:00+08:00')
    def test_known_private_destination_and_closed_scope(self):
        r=M.make_plan(self.db(),self.now());self.assertTrue(r['backupUri'].startswith(M.BUCKET+'/refinement-release-'));self.assertFalse(r['exportExecuted']);self.assertEqual(r['playerDocumentReads'],0);self.assertIn('--billing-project=homebasedb',r['exportCommandArguments']);self.assertNotIn('--collection-ids',r['exportCommandAfterApproval'])
    def test_wrong_project_region_type_rejected(self):
        for k,v in [('name','projects/other/databases/(default)'),('locationId','asia-southeast1'),('type','DATASTORE_MODE')]:
            with self.assertRaises(ValueError):M.make_plan({**self.db(),k:v},self.now())
    def test_disabled_or_missing_pitr_rejected(self):
        for v in [None,'POINT_IN_TIME_RECOVERY_DISABLED']:
            with self.assertRaises(ValueError):M.make_plan({**self.db(),'pointInTimeRecoveryEnablement':v},self.now())
    def test_expired_snapshot_rejected(self):
        with self.assertRaises(ValueError):M.make_plan({**self.db(),'earliestVersionTime':'2026-11-28T22:49:00Z'},self.now())
    def test_recovery_time_cap(self):
        r=M.make_plan({**self.db(),'latestRecoveryTime':'2026-11-28T22:40:50Z'},self.now());self.assertEqual(r['snapshotTimeUtc'],'2026-11-28T22:40:00Z')
    def test_timezone_missing_rejected(self):
        with self.assertRaises(ValueError):M.timestamp('2026-11-28T22:45:00')
if __name__=='__main__':unittest.main()
