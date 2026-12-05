import copy
import importlib.util
from pathlib import Path
import unittest
from unittest import mock

repo = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('selected_review', repo / 'scripts/review-selected-third-cohort-readonly.py')
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
T, M = S.helpers()


def doc(path, data):
    return {'name': 'projects/homebasedb/databases/(default)/documents/' + path,
            'fields': {k: {'stringValue': v} for k, v in data.items()}}


def fixture():
    farms, actors, identities = [], {}, {}
    profiles = []
    for request in S.REQUESTED:
        account, group = request['accountId'], request['groupId']
        a = {'uid': 'profile-' + account, 'groupId': group, 'accountId': account}
        actors[account] = a
        profiles.append(doc('users/' + a['uid'], {'accountId': account}))
        identities['users/' + a['uid']] = {'accountId': account}
        identities.setdefault('groups/' + group, {'members': []})['members'].append(account)
        farm = {k: 0 for k in M.WEAPONS}
        farm.update(katana=1, equippedWeapon='katana', equippedBow=None)
        version = 'v2' if account in ['cindy', 'Nick'] else 'legacy'
        if version == 'v2':
            farm.update(weaponSchemaVersion=2, weaponMigrationState='complete', weaponGeneration='generation-' + account)
        farms.append({'actor': a, 'scopeHash': M.scope(a), 'farmPath': f'groups/{group}/users/{account}', 'farm': farm, 'schema': version})
    def planned(a):
        return {'actor': a, 'scopeHash': M.scope(a), 'farmPath': f"groups/{a['groupId']}/users/{a['accountId']}", 'sourceFingerprint': 'historical-source'}
    # Nelson in the other group was already migrated; the requested group must remain legacy.
    other_nelson = {**actors['nelson'], 'groupId': 'TTPx9Qan5Gdyha92nFc2'}
    first = [planned(actors['Nick']), planned(other_nelson)] + [planned({'uid': 'old'+str(i), 'groupId': 'other', 'accountId': 'old'+str(i)}) for i in range(3)]
    second = [planned(actors['cindy'])] + [planned({'uid': 'old'+str(i), 'groupId': 'other', 'accountId': 'old'+str(i)}) for i in range(3, 7)]
    prior = [{'scopeHash': r['scopeHash'], 'issues': [], 'currentCounts': {'katana': 1}} for r in first + second]
    first_receipt = {'status': 'complete', 'mode': 'migrate', 'planHash': M.FIRST_PLAN}
    second_receipt = {'status': 'complete', 'mode': 'migrate', 'planHash': T.SECOND_PLAN, 'batchPlanHash': T.SECOND_BATCH,
                      'attemptId': 'second-v2-' + T.SECOND_BATCH}
    original_actor = {'uid': 'original', 'groupId': 'original', 'accountId': 'original'}
    flags = {'instances': True, 'refinement': True, 'combat': True, 'reset': False, 'stoneSources': True}
    release = {'version': 'release', 'revision': 4, 'flags': flags, 'allowlist': [original_actor]}
    inventory = {'farmDocuments': 28, 'bySchema': {'legacy': 17, 'v2': 11}, 'remainingLegacyFarms': 17,
                 'firstBatch': {'receiptAndCurrentProjectionChecksPassed': True},
                 'secondBatch': {'receiptAndCurrentProjectionChecksPassed': True},
                 'currentRelease': {'contentHashMatches': True}, 'unknownUserDocuments': 0,
                 'stagingFarms': 0, 'ownerDocumentsWithoutObservedFarm': 0}
    private = {'farms': farms, 'release': release, 'allBatchReceipts': {M.FIRST_BATCH: first_receipt, T.SECOND_BATCH: second_receipt}}
    original_rows = first + second + [planned(actors[a]) for a in ['duncan', 'ethan', 'nelson', 'mama', 'papa']]
    local = {'first': first, 'second': {'plan': {'farms': second, 'parentRebasedBatchPlanHash': 'parent',
                                               'previousBatchReceiptHash': M.digest(first_receipt)}},
             'secondReceiptHash': M.digest(second_receipt), 'original': {'plan': {'farms': original_rows,
                 'requiredRelease': {k: release[k] for k in ['version', 'revision', 'flags']},
                 'originalFarmExcluded': M.scope(original_actor)}}}
    runtime = [{'function': 'gameOpsFarmTransaction', 'state': 'ACTIVE', 'releaseControl': 'true'} for _ in range(4)] + [
        {'function': 'gameOpsRefinementReceipt', 'state': 'ACTIVE', 'statistics': 'false'} for _ in range(8)]

    class Reader:
        read_time = '2026-12-05T02:00:00Z'
        def __init__(self):
            self.profiles = profiles
            self.identities = identities
            self.points = {'ops_weapon_migration_rollout_slots/second-parent': {
                k: second_receipt[k] for k in ['planHash', 'batchPlanHash', 'attemptId']}}
            self.owners = [doc('ops_weapon_owners/'+M.scope(actors[a]), {
                'ownerId': M.scope(actors[a]), 'profileId': actors[a]['uid'],
                'groupId': actors[a]['groupId'], 'accountId': a}) for a in ['cindy', 'Nick']]
        def query(self, collection, *args, **kwargs):
            if collection == 'users':
                return self.profiles
            if collection == 'ops_weapon_owners':
                return self.owners
            return []
        def get(self, paths, mask=None):
            return {p: self.identities.get(p, self.points.get(p)) for p in paths}

    return Reader(), local, inventory, private, prior, runtime


class SelectedTests(unittest.TestCase):
    def run_review(self, f):
        reader, local, inventory, private, prior, runtime = f
        with mock.patch.object(M, 'review', return_value=(inventory, private)), mock.patch.object(M, 'runtime', return_value=runtime), \
             mock.patch.object(T, 'review_prior_assets', return_value=prior):
            return S.review(T, M, reader, local)

    def test_exact_seven_requested_farms_and_case_are_preserved(self):
        self.assertEqual([r['accountId'] for r in S.REQUESTED], ['cindy', 'duncan', 'ethan', 'nelson', 'Nick', 'mama', 'papa'])
        self.assertEqual(len({(r['groupId'], r['accountId']) for r in S.REQUESTED}), 7)
        self.assertEqual(len({r['groupId'] for r in S.REQUESTED}), 2)

    def test_already_migrated_farms_are_excluded_from_writes_and_same_account_other_group_is_distinct(self):
        summary, evidence, plan = self.run_review(fixture())
        self.assertEqual(summary['status'], 'SELECTED_THIRD_COHORT_REVIEW_PASSED_NOT_AUTHORIZED')
        self.assertEqual(summary['alreadyMigratedVerifiedCount'], 2)
        self.assertEqual(summary['migrationCandidateCount'], 5)
        self.assertEqual([r['actor']['accountId'] for r in plan['migrationFarms']], ['duncan', 'ethan', 'nelson', 'mama', 'papa'])
        self.assertEqual(len(plan['requestedOpeningScopes']), 7)
        self.assertEqual(len(plan['alreadyMigratedVerifiedScopes']), 2)
        self.assertTrue(all(r['expectedCounts']['katana'] == 1 for r in plan['migrationFarms']))
        self.assertFalse(plan['migrationAuthorized'])
        self.assertFalse(plan['admissionAuthorized'])
        self.assertFalse(summary['featureActivation'])
        self.assertEqual(summary['newlyAllowlisted'], 0)

    def test_ambiguous_profile_is_not_guessed_or_replaced_with_auth_uid(self):
        f = fixture()
        f[0].profiles.append(doc('users/duplicate', {'accountId': 'duncan'}))
        summary, _, plan = self.run_review(f)
        self.assertIsNone(plan)
        row = next(r for r in summary['selectedFarms'] if r['accountId'] == 'duncan')
        self.assertIn('PROFILE_MAPPING_AMBIGUOUS_OR_MISSING', row['issues'])

    def test_missing_farm_membership_active_battle_or_other_owner_block_selection(self):
        for kind in ['missing', 'membership', 'battle', 'owner']:
            f = fixture()
            reader, local, inventory, private, prior, runtime = f
            row = next(r for r in private['farms'] if r['actor']['accountId'] == 'papa')
            if kind == 'missing':
                private['farms'].remove(row)
            if kind == 'membership':
                reader.identities['groups/'+row['actor']['groupId']]['members'].remove('papa')
            if kind == 'battle':
                reader.points['ops_farm_active/'+S.hashlib.sha256((row['actor']['uid']+':'+row['actor']['groupId']).encode()).hexdigest()] = {}
            if kind == 'owner':
                reader.owners.append(doc('ops_weapon_owners/'+'a'*64, {'ownerId': 'a'*64, 'profileId': 'other',
                    'groupId': row['actor']['groupId'], 'accountId': 'papa'}))
            summary, _, plan = self.run_review(f)
            self.assertIsNone(plan, kind)
            self.assertTrue(next(r for r in summary['selectedFarms'] if r['accountId'] == 'papa')['issues'], kind)

    def test_new_selected_farm_can_be_reviewed_without_silently_adding_other_farms(self):
        f = fixture()
        f[1]['original']['plan']['farms'] = [r for r in f[1]['original']['plan']['farms'] if r['actor']['accountId'] != 'ethan']
        summary, _, plan = self.run_review(f)
        row = next(r for r in summary['selectedFarms'] if r['accountId'] == 'ethan')
        self.assertFalse(row['hasOriginal26FarmBaseline'])
        self.assertEqual(len(plan['migrationFarms']), 5)
        self.assertTrue(plan['freshFullSnapshotsRequiredForMigration'])

    def test_existing_v2_without_completed_batch_proof_is_not_remigrated(self):
        f = fixture()
        next(r for r in f[3]['farms'] if r['actor']['accountId'] == 'ethan')['schema'] = 'v2'
        summary, _, plan = self.run_review(f)
        self.assertIsNone(plan)
        row = next(r for r in summary['selectedFarms'] if r['accountId'] == 'ethan')
        self.assertIn('EXISTING_V2_MIGRATION_PROOF_REQUIRES_REVIEW', row['issues'])
        self.assertNotEqual(row['readiness'], 'MIGRATION_REQUIRED')


if __name__ == '__main__':
    unittest.main()
