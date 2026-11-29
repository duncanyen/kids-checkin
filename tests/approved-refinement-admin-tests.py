import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('grant', ROOT / 'scripts/apply-approved-refinement-admin.py')
grant = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grant)
UID = 'isolated-fake-admin'

class FakeAuth:
    def __init__(self, claims=None, mode='ok'):
        self.claims = claims or {'role': 'admin', 'unrelated': {'preserve': 3}}
        self.mode, self.writes, self.reads = mode, 0, 0
    def lookup(self, uid):
        self.reads += 1
        if self.mode == 'race' and self.reads == 2:
            self.claims['concurrent'] = True
        return {'localId': uid, 'customAttributes': json.dumps(self.claims), 'disabled': self.mode == 'disabled'}
    def update(self, uid, claims):
        self.writes += 1
        if self.mode != 'timeout-not-applied':
            self.claims = copy.deepcopy(claims)
        if self.mode.startswith('timeout'):
            raise TimeoutError('simulated ambiguous response')

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.uid_patch = patch.object(grant, 'AUTHORIZED_UID_SHA256', hashlib.sha256(UID.encode()).hexdigest())
        self.uid_patch.start()
    def tearDown(self):
        self.uid_patch.stop()
        self.tmp.cleanup()
    def test_only_exact_authorized_uid(self):
        with self.assertRaises(ValueError):
            grant.apply_claims(FakeAuth(), 'other-user', self.out, True)
        self.assertEqual(list(self.out.iterdir()), [])
    def test_merge_preserves_claims_and_existing_unrestricted_legacy(self):
        before = {'role': 'admin', 'unrelated': {'x': [1, 2]}, 'opsLegacyAccess': False}
        after = grant.merge_claims(before)
        self.assertEqual(after['unrelated'], before['unrelated'])
        self.assertEqual(after['role'], 'admin')
        self.assertTrue(after['opsLegacyAccess'])
        self.assertNotIn('refinementPermissions', before)
    def test_restricted_operator_not_given_legacy_access(self):
        before = {'role': 'admin', 'refinementPermissions': ['future', 'read'], 'opsLegacyAccess': False}
        after = grant.merge_claims(before)
        self.assertEqual(after['refinementPermissions'], ['future', 'read', 'edit', 'publish', 'risk'])
        self.assertFalse(after['opsLegacyAccess'])
    def test_bad_permissions_or_oversize_stop(self):
        for claims in ({'role': 'admin', 'refinementPermissions': 'unexpected'},
                       {'role': 'admin', 'refinementPermissions': [123]},
                       {'role': 'admin', 'large': '漢' * 400}):
            with self.assertRaises(ValueError):
                grant.merge_claims(claims)
    def test_apply_backups_then_one_update_and_readback(self):
        auth = FakeAuth()
        result = grant.apply_claims(auth, UID, self.out, True)
        self.assertTrue(result['readbackVerified'])
        self.assertEqual(auth.writes, 1)
        self.assertEqual(auth.claims['unrelated'], {'preserve': 3})
        backup = self.out / 'claims-before.private.json'
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(backup.read_text())['claims']['role'], 'admin')
        self.assertNotIn(UID, json.dumps(result))
    def test_resume_never_resends(self):
        auth = FakeAuth()
        grant.apply_claims(auth, UID, self.out, True)
        result = grant.apply_claims(auth, UID, self.out, True)
        self.assertEqual(auth.writes, 1)
        self.assertEqual(result['status'], 'READBACK_VERIFIED_NO_RESEND')
    def test_already_applied_new_operation_does_not_write(self):
        auth = FakeAuth(grant.merge_claims({'role': 'admin'}))
        result = grant.apply_claims(auth, UID, self.out, True)
        self.assertEqual(result['status'], 'ALREADY_MATCHED_NO_WRITE')
        self.assertEqual(auth.writes, 0)
    def test_timeout_after_commit_resolved_by_readback(self):
        auth = FakeAuth(mode='timeout-applied')
        result = grant.apply_claims(auth, UID, self.out, True)
        self.assertTrue(result['readbackVerified'])
        self.assertEqual(auth.writes, 1)
    def test_unknown_result_never_automatically_retries(self):
        auth = FakeAuth(mode='timeout-not-applied')
        first = grant.apply_claims(auth, UID, self.out, True)
        self.assertFalse(first['readbackVerified'])
        second = grant.apply_claims(auth, UID, self.out, True)
        self.assertEqual(second['status'], 'RESULT_UNCONFIRMED_NO_RESEND')
        self.assertEqual(auth.writes, 1)
    def test_claims_drift_aborts_before_update(self):
        auth = FakeAuth(mode='race')
        with self.assertRaises(ValueError):
            grant.apply_claims(auth, UID, self.out, True)
        self.assertEqual(auth.writes, 0)
    def test_disabled_or_no_longer_admin_not_granted(self):
        for auth in (FakeAuth(mode='disabled'), FakeAuth({'role': 'member'})):
            with self.assertRaises(ValueError):
                grant.apply_claims(auth, UID, self.out, True)
            self.assertEqual(auth.writes, 0)
    def test_dry_run_only_reads(self):
        auth = FakeAuth()
        result = grant.apply_claims(auth, UID, self.out, False)
        self.assertEqual(result['status'], 'DRY_RUN')
        self.assertEqual(auth.writes, 0)
    def test_new_hosting_directory_matches_frozen_files_and_has_no_functions(self):
        target = Path(grant.prepare_hosting(self.out, lambda p: (ROOT / p).read_bytes()))
        grant.verify_hosting(target)
        config = json.loads((target / 'firebase.json').read_text())
        self.assertEqual(set(config), {'hosting'})
        self.assertEqual(len(list((target / 'site').iterdir())), 10)
        self.assertFalse((target / 'functions').exists())
    def test_wrong_asset_hash_stops_before_auth_mutation(self):
        with self.assertRaises(ValueError):
            grant.prepare_hosting(self.out, lambda p: b'changed')
    def test_auth_transport_cannot_update_password_or_enumerate_users(self):
        auth = grant.Auth('fake-token')
        for action, body in [('update', {'localId': UID, 'password': 'forbidden'}),
                             ('lookup', {'localId': [UID, 'other']}), ('delete', {})]:
            with self.assertRaises(ValueError):
                auth.post(action, body)

if __name__ == '__main__':
    unittest.main()
