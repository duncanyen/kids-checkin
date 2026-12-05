import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

repo = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('third_review', repo / 'scripts/review-third-farm-batch-readonly.py')
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
M = T.helper()


def fixture():
    actor = {'uid': 'profile', 'groupId': 'group', 'accountId': 'player'}
    scope, generation = M.scope(actor), 'migrate-' + 'a' * 64
    farm = {k: int(k in ['ironhammer', 'paladinbow']) for k in M.WEAPONS}
    farm.update(equippedWeapon='ironhammer', equippedBow='paladinbow')
    projected = M.weapon_projection(farm)
    row = {'actor': actor, 'scopeHash': scope, 'farmPath': 'groups/group/users/player', 'generation': generation,
           'sourceFingerprint': projected['sourceFingerprint'], 'expectedCounts': projected['counts']}
    h = {'schemaVersion': 2, 'instanceIdVersion': 2, 'ownerId': scope, 'profileId': actor['uid'], 'groupId': actor['groupId'],
         'accountId': actor['accountId'], 'counts': copy.deepcopy(projected['counts']), 'revision': 0,
         'createdAt': 1700000000000, 'status': 'active', 'generation': generation, 'equippedWeapon': 'ironhammer',
         'equippedBow': 'paladinbow'}
    allocations = []
    for weapon in ['ironhammer', 'paladinbow']:
        key = M.digest([scope, generation, 'migration', weapon, 0])
        allocations.append({'id': key, 'documentId': key, 'ownerId': scope, 'generation': generation, 'source': 'migration',
                            'weaponId': weapon, 'quantity': 1, 'removed': [], 'createdAt': h['createdAt'], 'schemaVersion': 2})
    h['equippedMeleeInstanceId'], h['equippedBowInstanceId'] = [a['id'] + '_0' for a in allocations]
    farm.update(weaponSchemaVersion=2, weaponMigrationState='complete', weaponGeneration=generation, weaponInstanceRevision=0)
    j = {'generation': generation, 'fingerprint': projected['sourceFingerprint'], 'status': 'active', 'counts': copy.deepcopy(projected['counts']),
         'validatedCounts': copy.deepcopy(projected['counts']), 'completed': 2, 'allocationCount': 2, 'instanceIdVersion': 2}
    return row, farm, h, j, allocations


def purchase(f):
    row, farm, h, j, allocations = f
    source = 'b' * 64
    key = M.digest([row['scopeHash'], row['generation'], source, 'katana', 0])
    allocations.append({'id': key, 'documentId': key, 'ownerId': row['scopeHash'], 'generation': row['generation'],
                        'source': source, 'weaponId': 'katana', 'quantity': 1, 'removed': [], 'createdAt': 1700000000100, 'schemaVersion': 2})
    farm.update(katana=1, equippedWeapon='katana', weaponInstanceRevision=1)
    h.update(equippedWeapon='katana', equippedMeleeInstanceId=key + '_0', revision=1)
    h['counts']['katana'] = 1
    return {source: {**row['actor'], 'response': {'transactionId': source, 'action': 'buyWeapon'}}}


class ThirdTests(unittest.TestCase):
    def test_python_scope_fingerprint_and_allocation_ids_match_real_server_modules(self):
        row, farm, h, j, allocations = fixture()
        code = """const W=require('./game-admin/functions/weapon-repository.cjs');
const x=JSON.parse(process.argv[1]);
console.log(JSON.stringify({scope:W.scope(x.actor),fingerprint:W.signature(x.farm),
 allocations:['ironhammer','paladinbow'].flatMap(id=>W.allocations(x.actor,x.h,'migration',id,1,x.h.createdAt))}));"""
        result = json.loads(subprocess.check_output(['node', '-e', code, json.dumps({'actor': row['actor'], 'farm': farm, 'h': h})], cwd=repo, text=True))
        self.assertEqual(result['scope'], row['scopeHash'])
        self.assertEqual(result['fingerprint'], row['sourceFingerprint'])
        self.assertEqual([a['id'] for a in result['allocations']], [a['id'] for a in allocations])

    def test_current_allocations_and_original_journal_pass(self):
        f = fixture()
        self.assertEqual(T.allocations_check(M, *f, [], {}), [])

    def test_legitimate_later_purchase_and_sale_do_not_reset_assets_or_flag_corruption(self):
        f = fixture()
        receipts = purchase(f)
        f[4][0]['removed'] = [0]
        f[1]['ironhammer'] = 0
        f[2]['counts']['ironhammer'] = 0
        self.assertEqual(T.allocations_check(M, *f, [], receipts), [])
        self.assertEqual(f[1]['katana'], 1)

    def test_missing_or_foreign_purchase_receipt_blocks_review(self):
        f = fixture()
        receipts = purchase(f)
        self.assertIn('PURCHASE_RECEIPT_NOT_VERIFIED', T.allocations_check(M, *f, [], {}))
        next(iter(receipts.values()))['groupId'] = 'other'
        self.assertIn('PURCHASE_RECEIPT_NOT_VERIFIED', T.allocations_check(M, *f, [], receipts))

    def test_duplicate_removed_equipped_or_original_modified_allocation_is_blocked(self):
        for mutation, issue in [
                (lambda f: f[4].append(copy.deepcopy(f[4][0])), 'INVALID_OR_DUPLICATE_ALLOCATION'),
                (lambda f: f[4][0].update(removed=[0]), 'CURRENT_EQUIPPED_INSTANCE_INVALID'),
                (lambda f: f[4][0].update(createdAt=1), 'ORIGINAL_ALLOCATION_CHANGED'),
                (lambda f: f[3].update(completed=False), 'ORIGINAL_JOURNAL_PROGRESS_MISMATCH'),
                (lambda f: f[1].update(weaponInstanceRevision=True), 'CURRENT_REVISION_MISMATCH')]:
            f = fixture()
            mutation(f)
            self.assertIn(issue, T.allocations_check(M, *f, [], {}))

    def test_refinement_states_need_separate_review(self):
        self.assertIn('REFINEMENT_STATE_REQUIRES_SEPARATE_REVIEW', T.allocations_check(M, *fixture(), [{'instanceId': 'one'}], {}))

    def third_fixture(self):
        selected, farm_map, identities = [], {}, {'groups/group': {'members': []}}
        for i in range(5):
            actor = {'uid': 'p' + str(i), 'groupId': 'group', 'accountId': 'a' + str(i)}
            path = 'groups/group/users/' + actor['accountId']
            farm = {k: 0 for k in M.WEAPONS}
            farm.update(katana=1, equippedWeapon='katana', equippedBow=None)
            selected.append({'actor': actor, 'farmPath': path, 'scopeHash': M.scope(actor), 'sourceFingerprint': 'old'})
            farm_map[path] = {'actor': actor, 'farm': farm, 'schema': 'legacy'}
            identities['users/' + actor['uid']] = {'accountId': actor['accountId']}
            identities['groups/group']['members'].append(actor['accountId'])

        class Reader:
            read_time = '2026-12-05T01:00:00Z'
            points = {}
            def get(self, paths, mask=None):
                return {p: self.points.get(p) for p in paths}
            def query(self, *args, **kwargs):
                return []
        return Reader(), selected, farm_map, identities

    def test_third_candidate_keeps_newly_bought_weapons_instead_of_historical_counts(self):
        reader, rows, farms, identities = self.third_fixture()
        result = T.third_rows(M, reader, rows, farms, identities)
        self.assertEqual(len(result), 5)
        self.assertTrue(all(not r['issues'] for r in result))
        self.assertTrue(all(r['expectedCounts']['katana'] == 1 and r['sourceChangedSinceOriginalPlan'] for r in result))

    def test_active_battle_residual_owner_missing_farm_and_removed_profile_block_third(self):
        for kind in ['battle', 'owner', 'farm', 'profile']:
            reader, rows, farms, identities = self.third_fixture()
            row = rows[0]
            if kind == 'battle':
                reader.points['ops_farm_active/' + T.hashlib.sha256((row['actor']['uid'] + ':group').encode()).hexdigest()] = {}
            if kind == 'owner':
                reader.points['ops_weapon_owners/' + row['scopeHash']] = {}
            if kind == 'farm':
                del farms[row['farmPath']]
            if kind == 'profile':
                identities['users/' + row['actor']['uid']]['role'] = 'removed'
            result = T.third_rows(M, reader, rows, farms, identities)
            self.assertTrue(result[0]['issues'])
            self.assertTrue(all(not r['issues'] for r in result[1:]))

    def test_rest_child_query_and_masks_are_read_only_and_bounded(self):
        reader = M.Reader()
        reader.read_time = '2026-12-05T01:00:00Z'
        with mock.patch.object(reader, 'request', return_value=[{'readTime': reader.read_time}]) as request:
            reader.query('allocations', ['ownerId'], parent='ops_weapon_owners/' + 'a' * 64)
            url, body = request.call_args.args
            self.assertTrue(url.endswith('/ops_weapon_owners/' + 'a' * 64 + ':runQuery'))
            self.assertEqual(body['readTime'], reader.read_time)
            self.assertEqual(body['structuredQuery']['limit'], 501)
            with self.assertRaisesRegex(ValueError, 'OWNER_QUERY_PARENT_REQUIRED'):
                reader.query('allocations', parent='users/not-an-owner')
        with mock.patch.object(M.subprocess, 'run') as credentials:
            for suffix in [':commit', ':batchWrite', '/allocations/a']:
                with self.assertRaisesRegex(ValueError, 'READ_ONLY_ENDPOINT_REQUIRED'):
                    reader.request(M.BASE + '/ops_weapon_owners/' + 'a' * 64 + suffix, {})
            credentials.assert_not_called()

    def test_candidate_requires_both_receipts_assets_memberships_and_unchanged_admission(self):
        for condition in ['clean', 'receipt', 'runtime', 'assets', 'admission', 'slot']:
            reader, selected, farms, identities = self.third_fixture()
            original_actor = {'uid': 'original', 'groupId': 'original', 'accountId': 'original'}
            flags = {'instances': True, 'refinement': True, 'combat': True, 'reset': False, 'stoneSources': True}
            release = {'version': 'release', 'revision': 4, 'flags': flags, 'allowlist': [original_actor]}
            first_receipt = {'planHash': M.FIRST_PLAN, 'status': 'complete', 'mode': 'migrate'}
            second_receipt = {'planHash': T.SECOND_PLAN, 'batchPlanHash': T.SECOND_BATCH, 'status': 'complete',
                              'mode': 'migrate', 'attemptId': 'second-v2-' + T.SECOND_BATCH}
            slot = {k: second_receipt[k] for k in ['planHash', 'batchPlanHash', 'attemptId']}
            reader.points = {**identities, 'ops_weapon_migration_rollout_slots/second-parent': slot}
            inventory = {'firstBatch': {'receiptAndCurrentProjectionChecksPassed': True},
                         'secondBatch': {'receiptAndCurrentProjectionChecksPassed': True},
                         'currentRelease': {'contentHashMatches': True}, 'farmDocuments': 28,
                         'bySchema': {'legacy': 17, 'v2': 11}, 'remainingLegacyFarms': 17,
                         'unknownUserDocuments': 0, 'stagingFarms': 0, 'ownerDocumentsWithoutObservedFarm': 0}
            private = {'farms': [{**v, 'farmPath': k, 'scopeHash': M.scope(v['actor'])} for k, v in farms.items()],
                       'allBatchReceipts': {M.FIRST_BATCH: first_receipt, T.SECOND_BATCH: second_receipt}, 'release': release}
            local = {'original': {'plan': {'farms': selected, 'requiredRelease': {k: release[k] for k in ['version', 'revision', 'flags']},
                                                  'originalFarmExcluded': M.scope(original_actor)}},
                     'first': selected, 'second': {'plan': {'farms': selected, 'previousBatchReceiptHash': M.digest(first_receipt),
                                                         'parentRebasedBatchPlanHash': 'parent'}},
                     'third': selected, 'thirdHistoricalBatchHash': 'third', 'secondReceiptHash': M.digest(second_receipt)}
            runtime = [{'function': 'gameOpsFarmTransaction', 'state': 'ACTIVE', 'releaseControl': 'true'} for _ in range(4)] + [
                {'function': 'gameOpsRefinementReceipt', 'state': 'ACTIVE', 'statistics': 'false'} for _ in range(8)]
            prior = [{'issues': []} for _ in range(10)]
            if condition == 'receipt':
                second_receipt['status'] = 'running'
            if condition == 'runtime':
                runtime[-1]['statistics'] = 'true'
            if condition == 'assets':
                prior[-1]['issues'] = ['INVALID_ALLOCATION']
            if condition == 'admission':
                private['release']['revision'] = 5
            if condition == 'slot':
                reader.points['ops_weapon_migration_rollout_slots/third-third'] = {}
            with mock.patch.object(M, 'review', return_value=(inventory, private)), mock.patch.object(M, 'runtime', return_value=runtime), mock.patch.object(T, 'review_prior_assets', return_value=prior):
                summary, evidence, plan = T.run(M, reader, local)
            if condition == 'clean':
                self.assertEqual(summary['status'], 'THIRD_BATCH_CANDIDATE_PLAN_PREPARED_NOT_AUTHORIZED')
                self.assertEqual(summary['remainingLegacyFarms'], 17)
                self.assertEqual(len(plan['farms']), 5)
                self.assertFalse(plan['writeExecutorPrepared'])
            else:
                self.assertTrue(summary['blockers'], condition)
                self.assertIsNone(plan, condition)
            self.assertFalse(summary['productionWrites'])
            self.assertFalse(summary['freshSnapshotsCreated'])

    def test_original_third_batch_cannot_be_substituted_even_with_rehashed_batch_wrapper(self):
        def save(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            farms = []
            for i in range(26):
                actor = {'uid': 'p'+str(i), 'groupId': 'g', 'accountId': 'a'+str(i)}
                farms.append({'actor': actor, 'scopeHash': M.scope(actor), 'farmPath': 'groups/g/users/'+actor['accountId'],
                              'farmPlanHash': 'farm'+str(i), 'generation': 'generation'+str(i)})
            plan = {'farms': farms}
            original_hash = M.digest(plan)
            batches = []
            for i, start in enumerate(range(0, 26, 5), 1):
                body = {'designPlanHash': original_hash, 'batchNumber': i, 'authorized': False,
                        'farms': [{k: r[k] for k in ['scopeHash', 'farmPlanHash', 'generation']} for r in farms[start:start+5]]}
                batches.append({**body, 'batchPlanHash': M.digest(body)})
            original = {'plan': plan, 'planHash': original_hash, 'batches': batches}
            sources = {'source': 'hash'}
            second_plan = {'farms': farms[5:10], 'sourceHashes': sources}
            second_hash = M.digest(second_plan)
            second_body = {'designPlanHash': second_hash, 'batchNumber': 2, 'authorized': False}
            second_batch = M.digest(second_body)
            second = {'plan': second_plan, 'planHash': second_hash, 'batch': {**second_body, 'batchPlanHash': second_batch}}
            op = {'mode': 'REFRESHED_SECOND_WRITE_KIT', 'project': 'homebasedb', 'database': '(default)',
                  'planHash': second_hash, 'batchPlanHash': second_batch, 'sourceSha256': sources}
            binding = {'operationSpecHash': M.digest(op)}
            entry_hash = M.digest(binding)
            postcheck = {'result': {'complete': True}, 'claim': {'planHash': second_hash, 'batchPlanHash': second_batch,
                         'attemptId': 'second-v2-'+second_batch, 'mode': 'migrate', 'status': 'complete'}}
            original_dir, second_dir = root/'original', root/'second'
            save(original_dir/'design.private.json', original)
            save(second_dir/'design.private.json', second)
            save(second_dir/'operation.private.json', op)
            save(second_dir/'entry-review.private.json', {'entryBindingHash': entry_hash, 'binding': binding, 'blockers': []})
            save(second_dir/'runs'/T.POSTCHECK/'postcheck.private.json', postcheck)
            with mock.patch.object(M, 'FIRST_PLAN', original_hash), mock.patch.object(M, 'FIRST_BATCH', batches[0]['batchPlanHash']), \
                 mock.patch.object(T, 'SECOND_PLAN', second_hash), mock.patch.object(T, 'SECOND_BATCH', second_batch), \
                 mock.patch.object(T, 'SECOND_ENTRY', entry_hash), mock.patch.object(T, 'SECOND_SOURCE', M.digest(sources)):
                self.assertEqual(len(T.inputs(M, original_dir, second_dir)['third']), 5)
                original['batches'][2]['farms'].reverse()
                original['batches'][2]['batchPlanHash'] = M.digest({k: v for k, v in original['batches'][2].items() if k != 'batchPlanHash'})
                save(original_dir/'design.private.json', original)
                with self.assertRaisesRegex(ValueError, 'EXACT_ORIGINAL_THIRD_FIVE_REQUIRED'):
                    T.inputs(M, original_dir, second_dir)


if __name__ == '__main__':
    unittest.main()
