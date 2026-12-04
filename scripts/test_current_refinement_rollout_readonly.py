import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location('rollout', Path(__file__).with_name('review-current-refinement-rollout-readonly.py'))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def value(v):
    if v is None:
        return {'nullValue': None}
    if isinstance(v, bool):
        return {'booleanValue': v}
    if isinstance(v, int):
        return {'integerValue': str(v)}
    if isinstance(v, str):
        return {'stringValue': v}
    if isinstance(v, list):
        return {'arrayValue': {'values': [value(x) for x in v]}}
    return {'mapValue': {'fields': {k: value(x) for k, x in v.items()}}}


def doc(path, fields):
    return {'name': 'projects/homebasedb/databases/(default)/documents/' + path,
            'fields': {k: value(v) for k, v in fields.items()}}


def fixture():
    farms, owners, journals, plans = [], [], {}, []
    for i in range(5):
        actor = {'uid': 'p' + str(i), 'groupId': 'g', 'accountId': 'a' + str(i)}
        sh = M.scope(actor)
        farm = {k: 0 for k in M.WEAPONS}
        farm.update(weaponSchemaVersion=2, weaponMigrationState='complete', weaponGeneration='gen' + str(i),
                    weaponInstanceRevision=12, equippedWeapon='katana', equippedBow=None, katana=1)
        owner = {'ownerId': sh, 'profileId': actor['uid'], 'groupId': 'g', 'accountId': actor['accountId'],
                 'status': 'active', 'generation': farm['weaponGeneration'], 'revision': 12,
                 'counts': {k: farm[k] for k in M.WEAPONS}, 'equippedWeapon': 'katana', 'equippedBow': None}
        journal = {'generation': farm['weaponGeneration'], 'counts': {k: 0 for k in M.WEAPONS}}
        farms += [doc('users/' + actor['uid'], {'accountId': actor['accountId']}),
                  doc('groups/g/users/' + actor['accountId'], {'farm': farm})]
        owners.append(doc('ops_weapon_owners/' + sh, owner))
        journals['ops_refining_migrations/' + sh] = journal
        plans.append({'actor': actor, 'scopeHash': sh, 'farmPath': 'groups/g/users/' + actor['accountId'],
                      'generation': farm['weaponGeneration']})
    config = {'schemaVersion': 1, 'flags': {'instances': True, 'combat': True, 'refinement': False,
                                         'stoneSources': True, 'reset': False}, 'allowlist': [plans[0]['actor']]}
    release = {**config, 'version': 'release-new', 'revision': 9, 'contentHash': M.digest(config)}

    class FakeReader:
        read_time = '2026-12-05T01:00:00Z'

        def __init__(self):
            self.receipts = [doc('ops_weapon_migration_batch_runs/' + M.SECOND_BATCH,
                                 {'planHash': M.SECOND_PLAN, 'mode': 'migrate', 'status': 'complete'})]

        def query(self, collection, *args, **kwargs):
            return {'ops_refinement_release': [], 'users': farms, 'ops_weapon_owners': owners,
                    'ops_weapon_migration_batch_runs': self.receipts}[collection]

        def get(self, paths):
            data = {**journals, 'ops_refinement_release/current': release}
            return {p: data.get(p) for p in paths}

    return FakeReader(), {'plan': {'farms': plans}}, farms, owners


class ReviewTests(unittest.TestCase):
    def test_invalid_legacy_counts_and_equipment_are_not_clean(self):
        with self.assertRaisesRegex(ValueError, 'INVALID_WEAPON_COUNTS'):
            M.weapon_projection({'katana': -1})
        with self.assertRaisesRegex(ValueError, 'INVALID_WEAPON_EQUIPMENT'):
            M.weapon_projection({'katana': 1, 'equippedBow': 'katana'})

    def test_typed_values_preserve_zero_false_empty_and_large_integer(self):
        raw = {'n': 9007199254740991, 'zero': 0, 'flag': False, 'array': [], 'map': {}, 'none': None}
        self.assertEqual(M.document(doc('x/y', raw)), raw)

    def test_write_endpoints_rejected_before_credentials(self):
        reader = M.Reader()
        with mock.patch.object(M.subprocess, 'run') as login:
            for endpoint in [':commit', ':beginTransaction', '/users/p', ':importDocuments']:
                with self.assertRaisesRegex(ValueError, 'READ_ONLY_ENDPOINT_REQUIRED'):
                    reader.request(M.BASE + endpoint, {})
            login.assert_not_called()

    def test_later_legitimate_purchase_and_revision_not_corruption(self):
        reader, design, _, _ = fixture()
        result, private = M.review(reader, design)
        self.assertTrue(result['secondBatch']['receiptAndCurrentProjectionChecksPassed'])
        self.assertEqual(result['farmsWithProjectionIssues'], 0)
        self.assertEqual(result['currentRelease']['revision'], 9)
        self.assertTrue(result['currentRelease']['contentHashMatches'])
        self.assertFalse(result['migrationAuthorized'])
        self.assertEqual(private['farms'][0]['owner']['revision'], 12)

    def test_completed_receipt_cannot_hide_inconsistent_counts(self):
        reader, design, _, owners = fixture()
        owners[0]['fields']['counts'] = value({k: 0 for k in M.WEAPONS})
        result, _ = M.review(reader, design)
        self.assertFalse(result['secondBatch']['receiptAndCurrentProjectionChecksPassed'])
        self.assertIn('CURRENT_COUNTS_MISMATCH', result['secondBatch']['farms'][0]['projectionIssues'])

    def test_absent_receipt_is_not_inferred_from_schema(self):
        reader, design, _, _ = fixture()
        reader.receipts = []
        result, _ = M.review(reader, design)
        self.assertEqual(result['bySchema']['v2'], 5)
        self.assertFalse(result['secondBatch']['receiptAndCurrentProjectionChecksPassed'])
        self.assertIsNone(result['secondBatch']['receiptStatus'])

    def test_first_receipt_must_match_original_plan_and_current_assets(self):
        reader, design, _, _ = fixture()
        receipt = {'planHash': M.FIRST_PLAN, 'mode': 'migrate', 'status': 'complete'}
        reader.receipts.append(doc('ops_weapon_migration_batch_runs/' + M.FIRST_BATCH, receipt))
        result, _ = M.review(reader, design, design['plan']['farms'])
        self.assertTrue(result['firstBatch']['receiptAndCurrentProjectionChecksPassed'])
        reader.receipts[-1]['fields']['planHash'] = value('wrong-plan')
        result, _ = M.review(reader, design, design['plan']['farms'])
        self.assertFalse(result['firstBatch']['receiptAndCurrentProjectionChecksPassed'])

    def test_staging_and_missing_farm_reported_separately(self):
        reader, design, farms, _ = fixture()
        farms[1]['fields']['farm']['mapValue']['fields']['weaponMigrationState'] = value('staging')
        farms.pop()
        result, _ = M.review(reader, design)
        self.assertEqual(result['stagingFarms'], 1)
        self.assertEqual(result['secondBatch']['farms'][4]['schema'], 'missing')
        self.assertEqual(result['ownerDocumentsWithoutObservedFarm'], 1)
        self.assertFalse(result['secondBatch']['receiptAndCurrentProjectionChecksPassed'])

    def test_design_requires_exact_hashes_and_actor_bindings(self):
        _, design, _, _ = fixture()
        plan = {**design['plan'], 'expiresAt': 0}
        batch = {'farms': [r['scopeHash'] for r in plan['farms']]}
        wrapped = {'plan': plan, 'planHash': M.digest(plan),
                   'batch': {**batch, 'batchPlanHash': M.digest(batch)}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'design.private.json'
            path.write_text(json.dumps(wrapped))
            with mock.patch.object(M, 'SECOND_PLAN', wrapped['planHash']), mock.patch.object(M, 'SECOND_BATCH', M.digest(batch)):
                self.assertEqual(M.load_second(Path(directory)), wrapped)
                altered = copy.deepcopy(wrapped)
                altered['plan']['farms'][0]['actor']['accountId'] = 'different'
                path.write_text(json.dumps(altered))
                with self.assertRaisesRegex(ValueError, 'BINDING_MISMATCH'):
                    M.load_second(Path(directory))

    def test_query_caps_fail_closed(self):
        reader = M.Reader()
        with mock.patch.object(reader, 'request', return_value=[{
                'readTime': '2026-12-05T01:00:00Z', 'document': doc('users/a', {})}]):
            with self.assertRaisesRegex(ValueError, 'QUERY_LIMIT_REACHED'):
                reader.query('users', limit=1)


if __name__ == '__main__':
    unittest.main()
