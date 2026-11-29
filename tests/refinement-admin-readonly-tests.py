import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('review', Path(__file__).parents[1] / 'scripts/check-refinement-admin-readonly.py')
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)

class Tests(unittest.TestCase):
    def test_operator_requires_live_admin_and_explicit_permissions(self):
        row = {'localId': 'one', 'email': 'not-saved@example.test', 'passwordHash': 'never-print',
               'customAttributes': json.dumps({'role': 'admin', 'refinementPermissions': ['read']})}
        out = review.operator_summary([row], 'one')
        self.assertTrue(out['canView'])
        self.assertFalse(out['canEdit'])
        self.assertFalse(out['canPublish'])
        self.assertNotIn('never-print', str(out))
        self.assertNotIn('example.test', str(out))
        row['disabled'] = True
        self.assertFalse(review.operator_summary([row], 'one')['canView'])
    def test_wrong_or_multiple_accounts_never_accepted(self):
        self.assertFalse(review.operator_summary([{'localId': 'other'}], 'one')['verified'])
        self.assertFalse(review.operator_summary([{'localId': 'one'}, {'localId': 'two'}], 'one')['verified'])
    def test_granular_publish_and_risk_without_granting_edit(self):
        row = {'localId': 'one', 'customAttributes': json.dumps({'role': 'admin', 'refinementPermissions': ['read', 'publish', 'risk']})}
        result = review.operator_summary([row], 'one')
        self.assertTrue(result['canPublishRisk'])
        self.assertFalse(result['canEdit'])
        self.assertFalse(result['allFourVerified'])
    def test_effective_rc_is_config_directory_not_root(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'game-admin').mkdir()
            (root / 'game-admin/firebase.json').write_text(json.dumps({'hosting': {'target': 'nexus-game-admin', 'public': 'site'}}))
            rc = {'targets': {'homebasedb': {'hosting': {'nexus-game-admin': ['homebasedb']}}}}
            (root / '.firebaserc').write_text(json.dumps(rc))
            self.assertFalse(review.local_target(root)['verified'])
            (root / 'game-admin/.firebaserc').write_text(json.dumps(rc))
            self.assertTrue(review.local_target(root)['verified'])
            rc['targets']['homebasedb']['hosting']['nexus-game-admin'] = ['other-site']
            (root / 'game-admin/.firebaserc').write_text(json.dumps(rc))
            self.assertFalse(review.local_target(root)['verified'])
    def test_no_write_endpoint_allowed(self):
        for url, body in [('https://identitytoolkit.googleapis.com/v1/projects/homebasedb/accounts:update', {}),
                          (review.HOST + 'sites/homebasedb/releases', {}),
                          ('https://example.test', None)]:
            with self.assertRaises(ValueError):
                review.fetch('fake-token', url, body)

if __name__ == '__main__':
    unittest.main()
