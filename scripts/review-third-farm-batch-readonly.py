#!/usr/bin/env python3
"""Current rollout inventory, prior-batch asset review and third-batch candidate plan.

Read-only REST requests only. No full snapshots, upload, migration or approval.
The candidate is NOT a production write entry. Keep private outputs outside Git.
"""
import argparse
import collections
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess

HELPER_SHA256 = '5e89db395fea26880579f9c5b59b5cf12b56d02303f05f0ff8ef35a4e043a4d0'
SECOND_PLAN = '173fe47cab3a1277463f6a85da5121d71fa502eea1ef8aadb7018a4f8a713cc8'
SECOND_BATCH = 'aaf88d3107f3f4c7e0b078ad3bb7f84ba7be5e42143861d8e1f88178380c54a0'
SECOND_ENTRY = 'a7a950e55ab6e3c987500e7980f90cfcd7247117c11e31fbdf3c45ace9587f51'
SECOND_SOURCE = '36226cd0f03b6f55f51b2b00fbc5efe9ef34f57e80f099b726112b969f5336e0'
POSTCHECK = 'postcheck-1796432565880-5595'


def helper():
    file = Path(__file__).with_name('review-current-refinement-rollout-readonly.py')
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 1024 * 1024 or hashlib.sha256(file.read_bytes()).hexdigest() != HELPER_SHA256:
        raise ValueError('PINNED_READ_ONLY_HELPER_CHANGED')
    spec = importlib.util.spec_from_file_location('current_rollout', file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(file):
    if file.is_symlink() or not file.is_file() or file.stat().st_size > 16 * 1024 * 1024:
        raise ValueError('BOUNDED_REGULAR_PRIVATE_FILE_REQUIRED')
    return json.loads(file.read_text())


def inputs(M, original_dir, second_dir):
    first = M.load_original(original_dir)
    original = read_json(original_dir / 'design.private.json')
    if len(original['plan']['farms']) != 26 or len(original['batches']) != 6:
        raise ValueError('EXACT_ORIGINAL_26_FARMS_REQUIRED')
    third = original['batches'][2]
    body = {k: v for k, v in third.items() if k != 'batchPlanHash'}
    selected = original['plan']['farms'][10:15]
    expected = [{k: row[k] for k in ['scopeHash', 'farmPlanHash', 'generation']} for row in selected]
    if (third.get('batchNumber') != 3 or third.get('authorized') is not False or
            third.get('designPlanHash') != M.FIRST_PLAN or M.digest(body) != third.get('batchPlanHash') or
            third['farms'] != expected or len({r['scopeHash'] for r in selected}) != 5 or
            any(M.scope(r['actor']) != r['scopeHash'] for r in selected)):
        raise ValueError('EXACT_ORIGINAL_THIRD_FIVE_REQUIRED')
    second = M.load_second(second_dir, SECOND_PLAN, SECOND_BATCH)
    spec, reviewed = read_json(second_dir / 'operation.private.json'), read_json(second_dir / 'entry-review.private.json')
    if (spec.get('mode') != 'REFRESHED_SECOND_WRITE_KIT' or spec.get('project') != 'homebasedb' or
            spec.get('database') != '(default)' or spec.get('planHash') != SECOND_PLAN or
            spec.get('batchPlanHash') != SECOND_BATCH or M.digest(spec['sourceSha256']) != SECOND_SOURCE or
            M.digest(second['plan']['sourceHashes']) != SECOND_SOURCE or
            reviewed.get('entryBindingHash') != SECOND_ENTRY or M.digest(reviewed['binding']) != SECOND_ENTRY or
            reviewed.get('blockers') != [] or reviewed['binding'].get('operationSpecHash') != M.digest(spec)):
        raise ValueError('COMPLETED_SECOND_ENTRY_BINDING_MISMATCH')
    prior = read_json(second_dir / 'runs' / POSTCHECK / 'postcheck.private.json')
    claim = prior.get('claim')
    if (not claim or claim.get('planHash') != SECOND_PLAN or claim.get('batchPlanHash') != SECOND_BATCH or
            claim.get('attemptId') != 'second-v2-' + SECOND_BATCH or claim.get('mode') != 'migrate' or
            claim.get('status') != 'complete' or prior.get('result', {}).get('complete') is not True):
        raise ValueError('SECOND_SUCCESSFUL_POSTCHECK_RECEIPT_REQUIRED')
    scopes = {r['scopeHash'] for r in first + second['plan']['farms']}
    if len(scopes) != 10 or any(r['scopeHash'] in scopes for r in selected):
        raise ValueError('THIRD_OVERLAPS_COMPLETED_BATCH')
    return {'original': original, 'first': first, 'second': second, 'third': selected,
            'thirdHistoricalBatchHash': third['batchPlanHash'], 'secondReceiptHash': M.digest(claim)}


def allocations_check(M, row, farm, owner, journal, allocations, states, purchases):
    """Current live assets may differ from original migrated counts after normal trades."""
    issues = M.check_projection(farm, owner, journal, row['actor'])
    if not owner or not journal:
        return issues
    scope = row['scopeHash']
    if (farm.get('weaponSchemaVersion') != 2 or owner.get('schemaVersion') != 2 or owner.get('instanceIdVersion') != 2 or
            owner.get('generation') != row['generation'] or journal.get('status') != 'active' or
            journal.get('fingerprint') != row['sourceFingerprint'] or journal.get('counts') != row['expectedCounts']):
        issues.append('ORIGINAL_MIGRATION_BINDING_MISMATCH')
    revision = owner.get('revision')
    if type(revision) is not int or revision < 0 or type(farm.get('weaponInstanceRevision')) is not int or farm.get('weaponInstanceRevision') != revision:
        issues.append('CURRENT_REVISION_MISMATCH')
    if states or owner.get('hasRefinementStates'):
        issues.append('REFINEMENT_STATE_REQUIRES_SEPARATE_REVIEW')
    expected = {}
    for weapon in M.WEAPONS:
        quantity = row['expectedCounts'][weapon]
        for chunk, start in enumerate(range(0, quantity, 1000)):
            key = M.digest([scope, row['generation'], 'migration', weapon, chunk])
            expected[key] = {'id': key, 'ownerId': scope, 'generation': row['generation'],
                             'weaponId': weapon, 'quantity': min(1000, quantity - start),
                             'schemaVersion': 2, 'createdAt': owner.get('createdAt'), 'source': 'migration'}
    if (journal.get('instanceIdVersion') != 2 or type(journal.get('completed')) is not int or journal.get('completed') != len(expected) or
            journal.get('allocationCount') != len(expected) or journal.get('validatedCounts') != row['expectedCounts']):
        issues.append('ORIGINAL_JOURNAL_PROGRESS_MISMATCH')
    by_id, totals = {}, {k: 0 for k in M.WEAPONS}
    for a in allocations:
        key, count, removed = a.get('documentId'), a.get('quantity'), a.get('removed')
        if (not isinstance(key, str) or not re.fullmatch('[a-f0-9]{64}', key) or key != a.get('id') or
                key in by_id or a.get('ownerId') != scope or a.get('generation') != row['generation'] or
                a.get('schemaVersion') != 2 or a.get('weaponId') not in M.WEAPONS or
                type(count) is not int or not 1 <= count <= 1000 or not isinstance(removed, list) or
                any(type(n) is not int or n < 0 or n >= count for n in removed) or len(set(removed)) != len(removed)):
            issues.append('INVALID_OR_DUPLICATE_ALLOCATION')
            continue
        by_id[key] = a
        totals[a['weaponId']] += count - len(removed)
        source = a.get('source')
        if source == 'migration':
            if key not in expected or any(a.get(k) != v for k, v in expected[key].items()):
                issues.append('ORIGINAL_ALLOCATION_CHANGED')
        elif isinstance(source, str) and re.fullmatch('[a-f0-9]{64}', source):
            receipt = purchases.get(source) or {}
            if (any(receipt.get(k) != row['actor'][k] for k in ['uid', 'groupId', 'accountId']) or
                    receipt.get('response', {}).get('transactionId') != source or
                    receipt.get('response', {}).get('action') != 'buyWeapon'):
                issues.append('PURCHASE_RECEIPT_NOT_VERIFIED')
        else:
            issues.append('UNKNOWN_ALLOCATION_SOURCE')
    if any(k not in by_id for k in expected):
        issues.append('ORIGINAL_ALLOCATION_MISSING')
    if totals != owner.get('counts'):
        issues.append('LIVE_ALLOCATION_COUNTS_MISMATCH')

    def equipped(instance, weapon, ranged):
        if instance == 'club_' + scope:
            return weapon == 'club' and not ranged
        if instance is None:
            return weapon is None and ranged
        match = re.fullmatch(r'([a-f0-9]{64})_(0|[1-9][0-9]{0,2})', str(instance))
        if not match:
            return False
        a, index = by_id.get(match[1]), int(match[2])
        return bool(a and a['weaponId'] == weapon and index < a['quantity'] and index not in a['removed'] and
                    (weapon in M.WEAPONS[4:]) == ranged)

    if not (equipped(owner.get('equippedMeleeInstanceId'), owner.get('equippedWeapon'), False) and
            equipped(owner.get('equippedBowInstanceId'), owner.get('equippedBow'), True)):
        issues.append('CURRENT_EQUIPPED_INSTANCE_INVALID')
    return sorted(set(issues))


def review_prior_assets(M, reader, planned, farm_map, identities):
    results = []
    for row in planned:
        actor, scope = row['actor'], row['scopeHash']
        farm = (farm_map.get(row['farmPath']) or {}).get('farm') or {}
        point = reader.get(['ops_weapon_owners/' + scope, 'ops_refining_migrations/' + scope])
        owner, journal = point['ops_weapon_owners/' + scope], point['ops_refining_migrations/' + scope]
        raw = reader.query('allocations', parent='ops_weapon_owners/' + scope)
        allocations = [{**M.document(a), 'documentId': a['name'].rsplit('/', 1)[1]} for a in raw]
        states = reader.query('states', ['instanceId'], parent='ops_weapon_owners/' + scope, limit=2)
        sources = {a['source'] for a in allocations if isinstance(a.get('source'), str) and re.fullmatch('[a-f0-9]{64}', a['source'])}
        if len(sources) > 50:
            raise ValueError('PURCHASE_RECEIPT_BUDGET_EXCEEDED')
        receipts = reader.get(['ops_farm_transactions/' + source for source in sorted(sources)],
                              mask=['uid', 'groupId', 'accountId', 'response.transactionId', 'response.action'])
        purchases = {k.rsplit('/', 1)[1]: v for k, v in receipts.items()}
        issues = allocations_check(M, row, farm, owner, journal, allocations, states, purchases)
        issues += membership_issues(actor, identities)
        results.append({'scopeHash': scope, 'issues': sorted(set(issues)), 'ownerRevision': (owner or {}).get('revision'),
                        'currentCounts': (owner or {}).get('counts'), 'allocationDocuments': len(allocations),
                        'purchaseReceiptsChecked': len(purchases), 'sourceChangedSinceMigration':
                        M.weapon_projection(farm)['sourceFingerprint'] != row['sourceFingerprint'] if farm else None})
    return results


def membership_issues(actor, identities):
    profile = identities.get('users/' + actor['uid']) or {}
    group = identities.get('groups/' + actor['groupId']) or {}
    return [] if (profile.get('accountId') == actor['accountId'] and profile.get('role') != 'removed' and
                  actor['accountId'] in group.get('members', [])) else ['CURRENT_MEMBERSHIP_CHANGED']


def third_rows(M, reader, selected, farm_map, identities):
    result = []
    for i, old in enumerate(selected, 1):
        actor, scope = old['actor'], old['scopeHash']
        current = farm_map.get(old['farmPath'])
        issues = membership_issues(actor, identities)
        if not current or current.get('actor') != actor:
            issues.append('CURRENT_PROFILE_OR_FARM_MISMATCH')
        farm = (current or {}).get('farm') or {}
        if (not current or current.get('schema') != 'legacy' or not isinstance(current.get('farm'), dict) or
                M.classify(farm) != 'legacy' or farm.get('weaponGeneration') or farm.get('weaponMigrationState') == 'staging'):
            issues.append('CURRENT_FARM_NOT_CLEAN_LEGACY')
        try:
            projection = M.weapon_projection(farm)
        except ValueError as exc:
            projection = None
            issues.append(str(exc))
        point = reader.get(['ops_weapon_owners/' + scope, 'ops_refining_migrations/' + scope,
                            'ops_farm_active/' + hashlib.sha256((actor['uid'] + ':' + actor['groupId']).encode()).hexdigest()],
                           mask=['ownerId', 'generation', 'status', 'result.outcome'])
        if point['ops_weapon_owners/' + scope] is not None or point['ops_refining_migrations/' + scope] is not None:
            issues.append('LEGACY_WITH_OWNER_OR_JOURNAL')
        battle = next(v for k, v in point.items() if k.startswith('ops_farm_active/'))
        if battle is not None and not battle.get('result', {}).get('outcome'):
            issues.append('BATTLE_IN_PROGRESS_OR_UNPROVEN_SETTLEMENT')
        for collection in ['allocations', 'states']:
            # Presence query is deliberately limited to 2: one result proves residuals, two stop the audit.
            if reader.query(collection, ['ownerId'], parent='ops_weapon_owners/' + scope, limit=2):
                issues.append('LEGACY_HAS_ORPHAN_' + collection.upper())
        result.append({'farmNumber': i, 'actor': actor, 'scopeHash': scope, 'farmPath': old['farmPath'],
                       'readTime': reader.read_time,
                       'sourceFingerprint': (projection or {}).get('sourceFingerprint'),
                       'expectedCounts': (projection or {}).get('counts'),
                       'expectedPaidWeapons': sum(projection['counts'].values()) if projection else None,
                       'expectedAllocationCount': sum((n + 999) // 1000 for n in projection['counts'].values()) if projection else None,
                       'equippedWeapon': farm.get('equippedWeapon') or 'club', 'equippedBow': farm.get('equippedBow') or None,
                       'sourceChangedSinceOriginalPlan': bool(projection and projection['sourceFingerprint'] != old['sourceFingerprint']),
                       'issues': sorted(set(issues))})
    return result


def run(M, reader, local):
    inventory, private = M.review(reader, local['second'], local['first'])
    runtime = M.runtime(reader)
    farm_map = {r['farmPath']: r for r in private['farms']}
    planned = local['first'] + local['second']['plan']['farms'] + local['third']
    identities = reader.get([p for row in planned for p in ['users/' + row['actor']['uid'], 'groups/' + row['actor']['groupId']]],
                            mask=['accountId', 'role', 'members'])
    prior = review_prior_assets(M, reader, planned[:10], farm_map, identities)
    third = third_rows(M, reader, local['third'], farm_map, identities)
    receipts = private['allBatchReceipts']
    first, second = receipts.get(M.FIRST_BATCH), receipts.get(SECOND_BATCH)
    second_slot_path = 'ops_weapon_migration_rollout_slots/second-' + local['second']['plan']['parentRebasedBatchPlanHash']
    third_slot_path = 'ops_weapon_migration_rollout_slots/third-' + local['thirdHistoricalBatchHash']
    slots = reader.get([second_slot_path, third_slot_path], mask=['planHash', 'batchPlanHash', 'attemptId'])
    second_slot = slots[second_slot_path] or {}
    blockers = []
    if not inventory['firstBatch']['receiptAndCurrentProjectionChecksPassed'] or not inventory['secondBatch']['receiptAndCurrentProjectionChecksPassed']:
        blockers.append('PRIOR_BATCH_RECEIPT_OR_PROJECTION_NOT_VERIFIED')
    if M.digest(first) != local['second']['plan']['previousBatchReceiptHash'] or M.digest(second) != local['secondReceiptHash']:
        blockers.append('COMPLETED_BATCH_RECEIPT_CHANGED')
    if (second_slot.get('planHash') != SECOND_PLAN or second_slot.get('batchPlanHash') != SECOND_BATCH or
            second_slot.get('attemptId') != (second or {}).get('attemptId')):
        blockers.append('SECOND_BATCH_SLOT_NOT_BOUND_TO_COMPLETED_RECEIPT')
    if slots[third_slot_path] is not None:
        blockers.append('THIRD_BATCH_SLOT_ALREADY_BOUND_POSTCHECK_REQUIRED')
    if any(r['issues'] for r in prior):
        blockers.append('PRIOR_BATCH_CURRENT_ASSETS_REQUIRE_REVIEW')
    if any(r['issues'] for r in third):
        blockers.append('THIRD_BATCH_FARMS_CHANGED_OR_BLOCKED')
    if any(k not in [M.FIRST_BATCH, SECOND_BATCH] for k in receipts):
        blockers.append('OTHER_BATCH_ATTEMPT_POSTCHECK_REQUIRED')
    release = private['release']
    required = local['original']['plan']['requiredRelease']
    if (not inventory['currentRelease']['contentHashMatches'] or release.get('version') != required['version'] or
            release.get('revision') != required['revision'] or release.get('flags') != required['flags'] or
            len(release.get('allowlist', [])) != 1 or M.scope(release['allowlist'][0]) != local['original']['plan']['originalFarmExcluded']):
        blockers.append('LIVE_ADMISSION_CHANGED')
    if len(runtime) != 12 or any(r.get('error') or r.get('state') != 'ACTIVE' or
                               (r.get('statistics') != 'false' if r['function'].startswith('gameOpsRefinement') else r.get('releaseControl') != 'true') for r in runtime):
        blockers.append('CURRENT_RUNTIME_GATES_NOT_VERIFIED')
    if inventory['unknownUserDocuments'] or inventory['stagingFarms'] or inventory['ownerDocumentsWithoutObservedFarm']:
        blockers.append('GLOBAL_INVENTORY_REQUIRES_REVIEW')
    old_paths = {r['farmPath'] for r in local['original']['plan']['farms']}
    new_rows = [r for r in private['farms'] if r['farmPath'] not in old_paths and r['scopeHash'] != local['original']['plan']['originalFarmExcluded']]
    plan = None
    if not blockers:
        plan = {'schema': 1, 'kind': 'third-batch-read-only-candidate', 'project': 'homebasedb', 'database': '(default)', 'batchNumber': 3,
                'readTime': reader.read_time, 'historicalPlanHash': M.FIRST_PLAN, 'historicalThirdBatchHash': local['thirdHistoricalBatchHash'],
                'previousBatchReceiptHashes': {M.FIRST_BATCH: M.digest(first), SECOND_BATCH: M.digest(second)},
                'currentRelease': inventory['currentRelease'], 'runtimeMetadataHash': M.digest(runtime),
                'sourceAuditSha256': M.digest({'prior': prior, 'third': third, 'inventoryEvidence': private}), 'farms': third,
                'writeExecutorPrepared': False, 'migrationAuthorized': False, 'freshFullSnapshotsRequired': True,
                'offMachineFreshSnapshotsRequired': True, 'separateWriteEntryAndApprovalRequired': True}
    summary = {'status': 'THIRD_BATCH_CANDIDATE_PLAN_PREPARED_NOT_AUTHORIZED' if plan else 'THIRD_BATCH_READ_ONLY_REVIEW_REQUIRED',
               'project': 'homebasedb', 'readTime': reader.read_time, 'farmDocuments': inventory['farmDocuments'],
               'bySchema': inventory['bySchema'], 'remainingLegacyFarms': inventory['remainingLegacyFarms'],
               'farmProjectionIssues': inventory.get('farmsWithProjectionIssues'),
               'stagingFarms': inventory['stagingFarms'], 'unknownUserDocuments': inventory['unknownUserDocuments'],
               'unplannedFarmCount': len(new_rows), 'unplannedLegacyFarmCount': sum(r['schema'] == 'legacy' for r in new_rows),
               'firstBatchReceiptAndProjectionVerified': inventory['firstBatch']['receiptAndCurrentProjectionChecksPassed'],
               'secondBatchReceiptAndProjectionVerified': inventory['secondBatch']['receiptAndCurrentProjectionChecksPassed'],
               'priorBatchFarmsChecked': len(prior), 'priorBatchFarmsWithIssues': sum(bool(r['issues']) for r in prior),
               'thirdBatchFarmCount': 5, 'thirdBatchCleanFarms': sum(not r['issues'] for r in third), 'blockers': blockers,
               'thirdBatchExpectedPaidWeapons': sum(r['expectedPaidWeapons'] for r in third) if all(r['expectedPaidWeapons'] is not None for r in third) else None,
               'candidatePlanHash': M.digest(plan) if plan else None,
               'thirdBatchFarms': [{k: v for k, v in r.items() if k in ['farmNumber', 'expectedCounts', 'equippedWeapon', 'equippedBow', 'sourceChangedSinceOriginalPlan', 'issues']}
                                  | {'accountId': r['actor']['accountId'], 'groupId': r['actor']['groupId']} for r in third],
               'currentRelease': inventory['currentRelease'], 'publishedConfigurations': inventory.get('publishedConfigurations'),
               'runtimeFunctions': runtime,
               'productionWrites': False, 'migrationExecuted': False, 'featureActivation': False, 'deploymentExecuted': False,
               'cloudUploadExecuted': False, 'freshSnapshotsCreated': False, 'writeExecutorPrepared': False, 'releaseApproval': False,
               'limitations': ['projected farm inventory; no complete financial history or full database equality audit',
                               'prior allocations and purchase receipts checked; any refinement states require separate review',
                               'Auth disabled status, installed PWA and per-channel configuration semantic validation not checked',
                               'no new full snapshots or backups; candidate is not a production write entry'],
               'nextGate': 'review third candidate, prepare and isolate-test third write entry; then fresh full snapshots/off-machine verification and separate approval'}
    return summary, {'inventory': private, 'priorBatchAssets': prior, 'thirdBatchReview': third,
                     'identities': identities, 'slots': slots, 'originalThirdHistoricalBatchHash': local['thirdHistoricalBatchHash']}, plan


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-design-dir', type=Path, required=True)
    parser.add_argument('--completed-second-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get('FIRESTORE_EMULATOR_HOST'):
        raise ValueError('PRODUCTION_REVIEW_REJECTS_EMULATOR')
    out = args.output.resolve()
    if out.exists() or any((p / '.git').exists() for p in [out, *out.parents]):
        raise ValueError('NEW_PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED')
    M = helper()
    local = inputs(M, args.original_design_dir, args.completed_second_dir)
    out.mkdir(parents=True, mode=0o700)
    reader = M.Reader()
    summary, private, plan = run(M, reader, local)
    M.save(out, 'review.private.json', private)
    if plan:
        M.save(out, 'candidate-plan.private.json', {'plan': plan, 'planHash': M.digest(plan)})
    summary['apiRequests'] = reader.requests
    summary['documentReadsRequestedOrReturned'] = reader.documents
    summary['privateEvidenceSha256'] = M.digest(private)
    M.save(out, 'summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('私人報告目錄：' + str(out))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('第三批唯讀審查停止；未移轉、未上傳：' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
        raise SystemExit(2)
